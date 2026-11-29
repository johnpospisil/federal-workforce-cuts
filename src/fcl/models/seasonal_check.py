"""P27: are headline estimates sensitive to the seasonal-adjustment method?

Main method (build/seasonal.py): per-county month effects + linear trend fitted on 2023-24 only.
Cross-check: STL (robust, period 12) fitted per county on 2022 onward, including the post period.
Outcomes are rebuilt with STL from the raw QCEW/LAUS series and the pooled DiD is re-estimated in all
four P22 specifications.
"""
from __future__ import annotations

import pandas as pd

from fcl.build.seasonal import deseason_stl
from fcl.models.event_study import WEIGHTINGS, did, load_panel
from fcl.paths import PROCESSED

START = "2022-01-01"
OUTCOMES = ["chg_emp_fed_xusps_pct_emp", "d_log_emp_total", "chg_emp_private_pct_emp", "d_urate",
            "d_log_labor_force"]


def stl_outcomes() -> pd.DataFrame:
    m = pd.read_parquet(PROCESSED / "qcew_county_month.parquet")
    m = m[m.date >= START]
    w = m.pivot_table(index=["fips", "date"], columns="series", values="emp").reset_index()
    w.columns.name = None
    w["emp_fed_xusps"] = (w.federal - w.federal_usps.fillna(0)).clip(lower=0)
    la = pd.read_parquet(PROCESSED / "laus_county_month.parquet")
    w = w.merge(la[la.date >= START][["fips", "date", "urate", "labor_force"]], on=["fips", "date"], how="outer")
    w = w.sort_values(["fips", "date"]).reset_index(drop=True)
    base = w[w.date.dt.year == 2024].groupby("fips").total.mean().rename("tot_b")
    w = w.join(base, on="fips")
    o = w[["fips", "date"]].copy()
    o["d_log_emp_total"] = deseason_stl(w, "fips", "total", log=True)
    o["d_log_labor_force"] = deseason_stl(w, "fips", "labor_force", log=True)
    o["d_urate"] = deseason_stl(w, "fips", "urate", log=False)
    for c, nm in [("emp_fed_xusps", "chg_emp_fed_xusps_pct_emp"), ("private", "chg_emp_private_pct_emp")]:
        o[nm] = 100 * deseason_stl(w, "fips", c, log=False) / w.tot_b
    return o


def main():
    o = stl_outcomes()
    o.to_parquet(PROCESSED / "panel_stl.parquet", index=False)
    p = load_panel()
    p = p.drop(columns=[c for c in OUTCOMES if c in p]).merge(o, on=["fips", "date"], how="left")
    p = p[p.date >= "2023-01-01"]                     # same estimation window as the main panel
    rows = []
    for wname, wcol in WEIGHTINGS.items():
        for trend in (False, True):
            for y in OUTCOMES:
                rows.append(dict(did(p, y, weights=wcol, trend=trend), weighting=wname, trend=trend, method="STL"))
    t = pd.DataFrame(rows)
    main_ = pd.read_parquet(PROCESSED / "did_main.parquet").assign(method="Main")
    both = pd.concat([main_[main_.outcome.isin(OUTCOMES)], t], ignore_index=True)
    both.to_parquet(PROCESSED / "seasonal_check.parquet", index=False)
    both["cell"] = both.beta_post.round(2).astype(str) + " (" + both.se_post.round(2).astype(str) + ")"
    pd.set_option("display.width", 220)
    print(both.pivot_table(index=["outcome", "method"], columns=["weighting", "trend"], values="cell",
                           aggfunc="first").to_string())


if __name__ == "__main__":
    main()
