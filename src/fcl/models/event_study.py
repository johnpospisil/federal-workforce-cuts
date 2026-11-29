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


def pooled(d: pd.DataFrame, y: str, exps: dict[str, float], weights: str | None = None, trend: bool = False,
           post_start: str = "2025-10-01", extra_rhs: str = "") -> dict[str, dict]:
    """Pooled effects of one or more exposures for Jan-Sep 2025 ("early") and post_start onward ("post").

    exps maps exposure column -> scale. Without a trend: exposure x early and exposure x post dummies.
    With trend=True: exposure x linear month trend, with every 2025+ month given its own exposure x month
    coefficient, so the trend is identified only from 2023-24. Early/post effects are the averages of those
    monthly coefficients (SEs from the clustered covariance). This avoids the trend soaking up effects that
    grow after 2025.
    """
    d = d.copy()
    early = (d.date >= EVENT) & (d.date < post_start)
    post = d.date >= post_start
    rhs, groups = [], {}
    for j, (e, _) in enumerate(exps.items()):
        if not trend:
            d[f"x{j}_early"], d[f"x{j}_post"] = d[e] * early, d[e] * post
            rhs += [f"x{j}_early", f"x{j}_post"]
            groups[e] = {"early": [f"x{j}_early"], "post": [f"x{j}_post"]}
        else:
            d[f"x{j}_trend"] = d[e] * d.rel / 12.0
            rhs.append(f"x{j}_trend")
            groups[e] = {"early": [], "post": []}
            for k in sorted(d.rel[d.date >= EVENT].unique()):
                n = f"x{j}_k{k}"
                d[n] = d[e] * (d.rel == k)
                rhs.append(n)
                dt = EVENT + pd.DateOffset(months=int(k))
                groups[e]["early" if dt < pd.Timestamp(post_start) else "post"].append(n)
    fml = f"{y} ~ {' + '.join(rhs)}{(' + ' + extra_rhs) if extra_rhs else ''} | fips + state_month"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = pf.feols(fml, data=d, vcov={"CRV1": "state_fips"}, weights=weights)
    names = list(m._coefnames)
    b, V = np.asarray(m.coef()), np.asarray(m._vcov)
    out = {}
    for e, k in exps.items():
        r = {"nobs": m._N, "n_counties": d.fips.nunique()}
        for per in ("early", "post"):
            cols = [c for c in groups[e][per] if c in names]
            if not cols:
                r[f"beta_{per}"] = r[f"se_{per}"] = np.nan
                continue
            w = np.zeros(len(names))
            w[[names.index(c) for c in cols]] = 1 / len(cols)
            r[f"beta_{per}"] = k * float(w @ b)
            r[f"se_{per}"] = k * float(np.sqrt(w @ V @ w))
        out[e] = r
    return out


def did(p: pd.DataFrame, y: str, weights: str | None = None, controls: list[str] | None = None,
        exp_col: str = "exp", post_start: str = "2025-10-01", trend: bool = False) -> dict:
    """Pooled DiD for the main exposure (see pooled); controls enter as control x early/post shifts."""
    d = p.dropna(subset=[y, exp_col]).copy()
    d = d[np.isfinite(d[y])]
    extra = []
    for c in controls or []:
        d[f"{c}_early"] = d[c].fillna(0) * ((d.date >= EVENT) & (d.date < post_start))
        d[f"{c}_post"] = d[c].fillna(0) * (d.date >= post_start)
        extra += [f"{c}_early", f"{c}_post"]
    r = pooled(d, y, {exp_col: SCALE}, weights, trend, post_start, " + ".join(extra))[exp_col]
    return {"outcome": y, **r}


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
