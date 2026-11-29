"""BLS LAUS county monthly (not seasonally adjusted) via the official API.

Series: LAUCN{fips}00000000{04 unemployed, 06 labour force}. Requires BLS_API_KEY (500 queries/day).
"""
import pandas as pd

from fcl.ingest.bls_api import api_key, get_series
from fcl.paths import PROCESSED

MEASURES = {"04": "unemployed", "06": "labor_force", "05": "employed"}


def counties() -> list[str]:
    q = pd.read_parquet(PROCESSED / "qcew_county_quarter.parquet", columns=["fips"])
    f = sorted(q.fips.unique())
    return [x for x in f if not x.startswith("72")]  # LAUS county series exist for PR too, but keep 50+DC


def main():
    if not api_key():
        raise SystemExit("BLS_API_KEY not set (env or .env). Register free at "
                         "https://data.bls.gov/registrationEngine/ then add BLS_API_KEY=... to .env")
    ids = [f"LAUCN{f}00000000{m}" for f in counties() for m in MEASURES]
    d = get_series(ids, 2019, 2026, "laus")
    d["fips"] = d.series_id.str[5:10]
    d["measure"] = d.series_id.str[-2:].map(MEASURES)
    w = d.pivot_table(index=["fips", "date"], columns="measure", values="value").reset_index()
    w["urate"] = 100 * w.unemployed / w.labor_force
    # Drop months where county estimates are not yet released (only a few county-equivalents present).
    cov = w.groupby("date").fips.transform("count")
    w = w[cov >= 0.9 * w.fips.nunique()]
    # Oct 2025: household survey not collected (lapse in appropriations), so no LAUS estimates exist.
    w.to_parquet(PROCESSED / "laus_county_month.parquet", index=False)
    months = w.groupby("date").fips.count()
    print(f"LAUS rows={len(w):,} counties={w.fips.nunique():,} latest={w.date.max().date()}")
    print("months with fewer than 3000 counties:", months[months < 3000].to_dict())


if __name__ == "__main__":
    main()
