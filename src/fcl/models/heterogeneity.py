"""P23: which kind of federal job loss drives the effects?

County exposure is split into three agency types (shares of 2024 total employment, in pp):
  defence  = NAICS 928, 336, 455, 445, 713, 624, 611, 5413
  health   = NAICS 622, 621 (mostly VA)
  civilian = remainder of federal ex-USPS (921-927, 712, FAA, TVA, R&D, ...)
All three enter one regression:
  y_ct = sum_g [b_g^early * E_gc * 1(Jan-Sep25) + b_g^post * E_gc * 1(Oct25+)] (+ sum_g d_g * E_gc * t)
         + county FE + state x month FE
estimated under the four P22 specifications (unweighted/weighted x with/without exposure-specific trends).
Coefficients are per 10 pp of that type's employment share. An event study by type (unweighted) is also saved.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from fcl.models.event_study import EVENT, SCALE, WEIGHTINGS, load_panel
from fcl.paths import PROCESSED

GROUPS = {"defence": "exp_defence24", "health": "exp_health24", "civilian": "exp_civilian24"}
OUTCOMES = ["chg_emp_fed_xusps_pct_emp", "d_log_emp_total", "chg_emp_private_pct_emp", "d_urate",
            "d_log_labor_force"]
POST = "2025-10-01"


def _panel() -> pd.DataFrame:
    p = load_panel()
    e = pd.read_parquet(PROCESSED / "exposure.parquet")[["fips", *GROUPS.values()]]
    p = p.merge(e, on="fips")
    for g, c in GROUPS.items():
        p[f"E_{g}"] = 100 * p[c]
    return p


def did_by_type(p: pd.DataFrame, y: str, weights: str | None, trend: bool) -> list[dict]:
    d = p.dropna(subset=[y]).copy()
    d = d[np.isfinite(d[y])]
    early = (d.date >= EVENT) & (d.date < POST)
    post = d.date >= POST
    rhs = []
    for g in GROUPS:
        d[f"{g}_early"] = d[f"E_{g}"] * early
        d[f"{g}_post"] = d[f"E_{g}"] * post
        rhs += [f"{g}_early", f"{g}_post"]
        if trend:
            d[f"{g}_trend"] = d[f"E_{g}"] * d.rel / 12.0
            rhs.append(f"{g}_trend")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = pf.feols(f"{y} ~ {' + '.join(rhs)} | fips + state_month", data=d, vcov={"CRV1": "state_fips"},
                     weights=weights)
    t = m.tidy()
    wname = "weighted" if weights else "unweighted"
    out = []
    for g in GROUPS:
        out.append({"outcome": y, "group": g, "weighting": wname, "trend": trend,
                    "beta_post": SCALE * t.loc[f"{g}_post", "Estimate"],
                    "se_post": SCALE * t.loc[f"{g}_post", "Std. Error"],
                    "beta_early": SCALE * t.loc[f"{g}_early", "Estimate"],
                    "se_early": SCALE * t.loc[f"{g}_early", "Std. Error"], "nobs": m._N})
    return out


def event_by_type(p: pd.DataFrame, y: str, ref: int = -1) -> pd.DataFrame:
    d = p.dropna(subset=[y]).copy()
    d = d[np.isfinite(d[y])]
    terms, cols = [], {}
    for k in sorted(d.rel.unique()):
        if k == ref:
            continue
        for g in GROUPS:
            n = f"{g}_{'m' if k < 0 else 'p'}{abs(k)}"
            cols[n] = d[f"E_{g}"] * (d.rel == k)
            terms.append((g, k, n))
    d = pd.concat([d, pd.DataFrame(cols, index=d.index)], axis=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = pf.feols(f"{y} ~ {' + '.join(n for *_, n in terms)} | fips + state_month", data=d,
                     vcov={"CRV1": "state_fips"})
    t = m.tidy()
    rows = [(g, k, SCALE * t.loc[n, "Estimate"], SCALE * t.loc[n, "Std. Error"]) for g, k, n in terms if n in t.index]
    rows += [(g, ref, 0.0, 0.0) for g in GROUPS]
    r = pd.DataFrame(rows, columns=["group", "rel", "beta", "se"]).sort_values(["group", "rel"])
    r["lo"], r["hi"] = r.beta - 1.96 * r.se, r.beta + 1.96 * r.se
    r["date"] = [EVENT + pd.DateOffset(months=int(k)) for k in r.rel]
    r["outcome"] = y
    return r


def national_type_change() -> pd.DataFrame:
    """Federal job change by type between 2024Q4 and the latest QCEW quarter (county sums)."""
    from fcl.build.exposure import national_naics_growth
    from fcl.ingest.qcew import FED_GROUPS
    g = national_naics_growth()
    n = pd.read_parquet(PROCESSED / "qcew_fed_naics_annual.parquet")
    n = n[n.year == 2024].groupby("naics").emp.sum()
    e = pd.read_parquet(PROCESSED / "exposure.parquet")
    fed_x = (e.emp_fed24 - e.emp_usps24).clip(lower=0).sum()
    usps = e.emp_usps24.sum()
    total_chg = g["10"] * e.emp_fed24.sum() - g["491110"] * usps        # federal ex-USPS change
    rows = []
    for grp, codes in FED_GROUPS.items():
        base = n.reindex(codes).fillna(0)
        rows.append((grp, base.sum(), (base * g.reindex(codes).fillna(g["10"])).sum()))
    civ_emp = fed_x - sum(r[1] for r in rows)
    rows.append(("civilian", civ_emp, total_chg - sum(r[2] for r in rows)))
    return pd.DataFrame(rows, columns=["group", "emp24", "chg"]).assign(pct=lambda x: 100 * x.chg / x.emp24)


def main():
    p = _panel()
    rows = []
    for wname, w in WEIGHTINGS.items():
        for trend in (False, True):
            for y in OUTCOMES:
                if y in p:
                    rows += did_by_type(p, y, w, trend)
    t = pd.DataFrame(rows)
    t.to_parquet(PROCESSED / "did_by_type.parquet", index=False)
    ev = pd.concat([event_by_type(p, y) for y in ["chg_emp_fed_xusps_pct_emp", "d_log_emp_total"]])
    ev.to_parquet(PROCESSED / "event_by_type.parquet", index=False)
    t["cell"] = t.beta_post.round(2).astype(str) + " (" + t.se_post.round(2).astype(str) + ")"
    pd.set_option("display.width", 200)
    print(t.pivot_table(index=["outcome", "group"], columns=["weighting", "trend"], values="cell",
                        aggfunc="first").to_string())
    try:
        nt = national_type_change()
        nt.to_parquet(PROCESSED / "national_change_by_type.parquet", index=False)
        print(nt.round(1).to_string(index=False))
    except Exception as ex:  # noqa: BLE001
        print("national change by type unavailable:", ex)


if __name__ == "__main__":
    main()
