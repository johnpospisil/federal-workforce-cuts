"""Event study: county outcomes on pre-period federal exposure x month, relative to Dec 2024.

  y_ct = sum_{k != -1} beta_k * (Exposure_c x 1[t - Jan2025 = k]) + county FE + state x month FE + e_ct

Exposure is the 2024 federal (ex-USPS) share of employment in percentage points, so beta_k is the
effect of 10 pp more federal dependence when scaled by 10 (reported that way). SEs clustered by state.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from fcl.paths import PROCESSED

EVENT = pd.Timestamp("2025-01-01")
OUTCOMES = {
    "d_urate": "Unemployment rate (pp)",
    "d_log_labor_force": "Labour force (%)",
    "d_log_employed": "Resident employment, LAUS (%)",
    "chg_emp_fed_xusps_pct_emp": "Federal jobs ex-USPS (% of 2024 county employment)",
    "chg_emp_private_pct_emp": "Private jobs (% of 2024 county employment)",
    "d_log_emp_fed_xusps": "Federal employment ex-USPS (%)",
    "d_log_emp_private": "Private employment (%)",
    "d_log_emp_total": "Total employment (%)",
    "d_log_zhvi": "Home values, ZHVI (%)",
    "d_log_active_listings": "Active listings (%)",
}
SCALE = 10  # report per 10 pp of federal employment share
WEIGHTINGS = {"unweighted": None, "weighted": "emp_total24"}  # weighted = 2024 total employment


def load_panel(exposure: str = "fed_xusps_share24") -> pd.DataFrame:
    p = pd.read_parquet(PROCESSED / "panel_county_month.parquet")
    e = pd.read_parquet(PROCESSED / "exposure.parquet")
    keep = ["fips", exposure, "emp_total24", "dc_metro", "mfg_share24", "contracts_pw24", "contract_chg_pw",
            "exp_quintile", "cbsa", "bartik_fed", "fed_share23", "fed_xusps_share23", "term_excess_pw"]
    keep += [c for c in ["tariff_exp24"] if c in e]
    p = p.merge(e[list(dict.fromkeys(keep))], on="fips", how="inner")
    p["rel"] = (p.date.dt.year - EVENT.year) * 12 + (p.date.dt.month - EVENT.month)
    p["exp"] = 100 * p[exposure]
    p["state_month"] = p.state_fips + "_" + p.date.dt.strftime("%Y%m")
    return p


def run(p: pd.DataFrame, y: str, ref: int = -1, weights: str | None = None,
        controls: list[str] | None = None, exp_col: str = "exp") -> pd.DataFrame:
    d = p.dropna(subset=[y, exp_col]).copy()
    d = d[np.isfinite(d[y])]
    rels = sorted(d.rel.unique())
    terms = []
    for k in rels:
        if k == ref:
            continue
        name = f"ek_{'m' if k < 0 else 'p'}{abs(k)}"
        d[name] = d[exp_col] * (d.rel == k)
        terms.append((k, name))
    rhs = " + ".join(n for _, n in terms)
    if controls:
        # Controls enter interacted with month so they absorb their own time-varying effects.
        for c in controls:
            for k in rels:
                if k == ref:
                    continue
                cn = f"c_{c}_{'m' if k < 0 else 'p'}{abs(k)}"
                d[cn] = d[c].fillna(0) * (d.rel == k)
                rhs += f" + {cn}"
    fml = f"{y} ~ {rhs} | fips + state_month"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = pf.feols(fml, data=d, vcov={"CRV1": "state_fips"}, weights=weights)
    t = m.tidy()
    out = []
    for k, n in terms:
        if n in t.index:
            r = t.loc[n]
            out.append((k, SCALE * r["Estimate"], SCALE * r["Std. Error"]))
    out.append((ref, 0.0, 0.0))
    res = pd.DataFrame(out, columns=["rel", "beta", "se"]).sort_values("rel")
    res["lo"] = res.beta - 1.96 * res.se
    res["hi"] = res.beta + 1.96 * res.se
    res["date"] = [EVENT + pd.DateOffset(months=int(k)) for k in res.rel]
    res["outcome"] = y
    res.attrs["nobs"] = m._N
    return res


def did(p: pd.DataFrame, y: str, weights: str | None = None, controls: list[str] | None = None,
        exp_col: str = "exp", post_start: str = "2025-10-01", trend: bool = False) -> dict:
    """Pooled DiD: exposure x [Jan-Sep 2025] and exposure x [Oct 2025+], pre-2025 as reference.

    trend=True adds exposure x linear month trend, identified from the pre-period, so the post
    coefficients measure departures from each county's pre-existing exposure-related trend.
    """
    d = p.dropna(subset=[y, exp_col]).copy()
    d = d[np.isfinite(d[y])]
    d["x_early"] = d[exp_col] * ((d.date >= EVENT) & (d.date < post_start))
    d["x_post"] = d[exp_col] * (d.date >= post_start)
    rhs = "x_early + x_post"
    if trend:
        d["x_trend"] = d[exp_col] * d.rel / 12.0
        rhs += " + x_trend"
    for c in controls or []:
        d[f"{c}_early"] = d[c].fillna(0) * ((d.date >= EVENT) & (d.date < post_start))
        d[f"{c}_post"] = d[c].fillna(0) * (d.date >= post_start)
        rhs += f" + {c}_early + {c}_post"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = pf.feols(f"{y} ~ {rhs} | fips + state_month", data=d, vcov={"CRV1": "state_fips"}, weights=weights)
    t = m.tidy()
    return {"outcome": y, "beta_early": SCALE * t.loc["x_early", "Estimate"],
            "se_early": SCALE * t.loc["x_early", "Std. Error"],
            "beta_post": SCALE * t.loc["x_post", "Estimate"], "se_post": SCALE * t.loc["x_post", "Std. Error"],
            "nobs": m._N, "n_counties": d.fips.nunique()}


def raw_means(p: pd.DataFrame, y: str) -> pd.DataFrame:
    """Mean outcome by exposure group for the descriptive hero panel."""
    g = np.where(p.exp_quintile == 5, "Most exposed (top fifth)",
                 np.where(p.exp_quintile <= 3, "Least exposed (bottom three fifths)", None))
    d = p.assign(group=g).dropna(subset=["group", y])
    return d.groupby(["group", "date"])[y].mean().unstack("group")


def main():
    p = load_panel()
    # P22 decision: report unweighted (typical county) and employment-weighted (typical worker) side by side.
    allres, dids = [], []
    for wname, w in WEIGHTINGS.items():
        for y in OUTCOMES:
            if y not in p:
                print(f"skip {y} (not in panel)")
                continue
            r = run(p, y, weights=w).assign(weighting=wname)
            allres.append(r)
            dids.append(dict(did(p, y, weights=w), weighting=wname, trend=False))
            dids.append(dict(did(p, y, weights=w, trend=True), weighting=wname, trend=True))
    pd.concat(allres).to_parquet(PROCESSED / "event_study.parquet", index=False)
    dd = pd.DataFrame(dids)
    dd.to_parquet(PROCESSED / "did_main.parquet", index=False)
    dd["cell"] = dd.beta_post.round(2).astype(str) + " (" + dd.se_post.round(2).astype(str) + ")"
    print(dd.pivot_table(index="outcome", columns=["weighting", "trend"], values="cell", aggfunc="first").to_string())


if __name__ == "__main__":
    main()
