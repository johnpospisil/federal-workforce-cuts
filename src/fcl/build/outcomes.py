"""County x month outcomes panel.

Outcomes are seasonally adjusted per county (month effects estimated with a linear trend on 2023-24,
see build/seasonal.py) and expressed relative to the county's 2024Q4 level:
  d_log_<x>          ~ % deviation from 2024Q4
  d_urate            percentage-point deviation from 2024Q4
  chg_<x>_pct_emp    job change since 2024Q4 as % of 2024 total county employment
"""
import numpy as np
import pandas as pd

from fcl.build.seasonal import deseason
from fcl.paths import PROCESSED

START = "2023-01-01"
SHUTDOWN_MONTHS = ["2025-10-01", "2025-11-01"]


def contractor_jobs() -> pd.DataFrame:
    """P25: private jobs in NAICS 5415/5416/5417, summing per county only the industries never suppressed
    there since 2023, so the series does not jump when a cell moves in or out of disclosure."""
    c = pd.read_parquet(PROCESSED / "qcew_contractor_county_month.parquet")
    c = c[c.date >= "2023-01-01"]
    ok = ~c.groupby(["fips", "naics"]).emp.transform(lambda s: s.isna().any())
    return (c[ok].groupby(["fips", "date"]).emp.sum().rename("emp_contractor").reset_index())


def build(start: str = START, pre: tuple[str, str] | None = None) -> pd.DataFrame:
    """start = first month loaded (seasonal factors can use months before the 2023 estimation window);
    pre = window for fitting seasonal factors (default build/seasonal.PRE, 2023-24)."""
    from functools import partial
    import fcl.build.seasonal as S
    deseason = partial(S.deseason, pre=pre or S.PRE)
    m = pd.read_parquet(PROCESSED / "qcew_county_month.parquet")
    m = m[m.date >= start]
    w = m.pivot_table(index=["fips", "date"], columns="series", values="emp").reset_index()
    w.columns.name = None
    w = w.rename(columns={"total": "emp_total", "private": "emp_private", "federal": "emp_federal",
                          "federal_usps": "emp_usps", "state": "emp_state", "local": "emp_local"})
    w["emp_fed_xusps"] = (w.emp_federal - w.emp_usps.fillna(0)).clip(lower=0)

    laus_p = PROCESSED / "laus_county_month.parquet"
    if laus_p.exists():
        la = pd.read_parquet(laus_p)
        la = la[la.date >= start][["fips", "date", "urate", "labor_force", "unemployed", "employed"]]
        w = w.merge(la, on=["fips", "date"], how="outer")
    h = pd.read_parquet(PROCESSED / "housing_county_month.parquet")
    w = w.merge(h[h.date >= start], on=["fips", "date"], how="left")
    w = w.merge(contractor_jobs(), on=["fips", "date"], how="left")
    w = w.sort_values(["fips", "date"]).reset_index(drop=True)

    for col in ["emp_total", "emp_private", "emp_fed_xusps", "zhvi", "active_listings", "labor_force", "employed",
                "emp_contractor"]:
        if col in w:
            w[f"d_log_{col}"] = deseason(w, "fips", col, log=True)
    if "urate" in w:
        w["d_urate"] = deseason(w, "fips", "urate", log=False)
    # Federal job change in units of 2024 total employment (for the multiplier IV).
    base_tot = w[w.date.dt.year == 2024].groupby("fips").emp_total.mean().rename("emp_total_b")
    w = w.join(base_tot, on="fips")
    # Job changes in levels (seasonally adjusted, relative to 2024Q4) scaled by 2024 total employment.
    for col in ["emp_fed_xusps", "emp_private", "emp_total", "emp_contractor"]:
        w[f"chg_{col}_pct_emp"] = 100 * deseason(w, "fips", col, log=False) / w.emp_total_b
    w["shutdown_month"] = w.date.isin(pd.to_datetime(SHUTDOWN_MONTHS))
    w["state_fips"] = w.fips.str[:2]
    return w


def main():
    w = build()
    assert not w.duplicated(["fips", "date"]).any()
    w.to_parquet(PROCESSED / "panel_county_month.parquet", index=False)
    cov = w.groupby("date")[[c for c in ["emp_total", "emp_private", "urate", "zhvi"] if c in w]].count()
    print(f"panel rows={len(w):,} counties={w.fips.nunique():,} months={w.date.nunique()}")
    print(cov.iloc[[0, 12, 24, -12, -1]].to_string())


if __name__ == "__main__":
    main()
