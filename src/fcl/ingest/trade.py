"""P27: effective tariff rates by industry, from U.S. Census Bureau international trade data.

Source: Census International Trade API, imports by NAICS (timeseries/intltrade/imports/naics), all countries.
  effective rate_k,y = calculated duty / imports for consumption (CAL_DUT_YR / CON_VAL_YR, December YTD)
  tariff change_k    = rate_k,2025 - rate_k,2024 (percentage points)
for 3-digit NAICS goods industries (agriculture, mining, manufacturing). Needs CENSUS_API_KEY in .env (free).
Output: tariff_naics3.parquet (naics, desc, imports_2024, rate_2024, rate_2025, d_rate).
"""
from __future__ import annotations

import json

import pandas as pd

from fcl.ingest._http import env_value, fetch
from fcl.paths import PROCESSED

API = "https://api.census.gov/data/timeseries/intltrade/imports/naics"
YEARS = (2024, 2025)


def year_table(year: int) -> pd.DataFrame:
    key = env_value("CENSUS_API_KEY")
    if not key:
        raise RuntimeError("CENSUS_API_KEY missing: add it to .env (https://api.census.gov/data/key_signup.html)")
    url = (f"{API}?get=NAICS,NAICS_SDESC,CTY_CODE,CON_VAL_YR,CAL_DUT_YR&time={year}-12&COMM_LVL=NA3&key={key}")
    # Cache name excludes the key, so the key never lands on disk.
    try:
        p = fetch(url, "census_trade", f"imports_naics3_{year}12.json", allow_redirects=False)
    except Exception as e:  # noqa: BLE001 - re-raise without the URL, which contains the key
        raise RuntimeError(f"Census trade API request for {year} failed ({type(e).__name__})") from None
    try:
        rows = json.loads(p.read_text())
    except json.JSONDecodeError:
        p.unlink()  # an error page (e.g. invalid key) must not be cached as data
        raise RuntimeError(f"Census trade API returned no data for {year}; check CENSUS_API_KEY") from None
    d = pd.DataFrame(rows[1:], columns=rows[0])
    d = d[d.CTY_CODE.isin(["-", "0000", ""])] if (d.CTY_CODE == "-").any() else d
    d = d.drop_duplicates("NAICS")
    for c in ("CON_VAL_YR", "CAL_DUT_YR"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.rename(columns={"NAICS": "naics", "NAICS_SDESC": "desc"})[["naics", "desc", "CON_VAL_YR", "CAL_DUT_YR"]]


def build() -> pd.DataFrame:
    a, b = (year_table(y) for y in YEARS)
    t = a.merge(b, on=["naics"], suffixes=("_24", "_25"))
    t = t[t.naics.str[0].isin(["1", "2", "3"])]
    t["imports_2024"] = t.CON_VAL_YR_24
    t["rate_2024"] = 100 * t.CAL_DUT_YR_24 / t.CON_VAL_YR_24
    t["rate_2025"] = 100 * t.CAL_DUT_YR_25 / t.CON_VAL_YR_25
    t["d_rate"] = t.rate_2025 - t.rate_2024
    return t.rename(columns={"desc_24": "desc"})[["naics", "desc", "imports_2024", "rate_2024", "rate_2025", "d_rate"]]


def main():
    t = build()
    t.to_parquet(PROCESSED / "tariff_naics3.parquet", index=False)
    print(t.sort_values("imports_2024", ascending=False).round(2).to_string(index=False))
    w = t.imports_2024 / t.imports_2024.sum()
    print(f"import-weighted effective rate: 2024 {(w * t.rate_2024).sum():.2f}% -> 2025 {(w * t.rate_2025).sum():.2f}%")


if __name__ == "__main__":
    main()
