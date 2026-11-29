"""BLS QCEW ingest via the open data API (data.bls.gov/cew/data/api).

Outputs
- qcew_county_quarter.parquet : county x quarter x ownership (total, federal, state, local, private),
  plus federal USPS (NAICS 491110) so federal ex-postal can be computed.
- qcew_county_month.parquet   : same, reshaped to county x month employment.
- qcew_fed_naics_annual.parquet : county x NAICS federal annual employment (2023, 2024) for agency-type split.
- qcew_contractor_county_month.parquet : P25, private employment in federal-contractor-heavy industries
  (NAICS 5415 computer systems design, 5416 management/technical consulting, 5417 scientific R&D), county x month.
"""
from __future__ import annotations

import io

import pandas as pd

from fcl.ingest._http import fetch
from fcl.paths import PROCESSED

API = "https://data.bls.gov/cew/data/api"
OWN = {0: "total", 1: "federal", 2: "state", 3: "local", 5: "private"}
FIRST_YEAR = 2019
# Federal NAICS detail used to proxy agency type (own_code 1).
FED_NAICS = {
    "491110": "Postal Service",
    "622": "Hospitals (VA)",
    "921": "Executive & general government",
    "922": "Justice & public safety",
    "923": "Human resource programs",
    "924": "Environmental programs",
    "925": "Housing & community development",
    "926": "Economic programs",
    "927": "Space research",
    "928": "National security & intl affairs",
    "712": "Parks, museums & historical sites",
    "5417": "Scientific R&D",
    # Added for P23 (defence-related federal industries and federal ambulatory care):
    "336": "Shipyards & transportation equipment (Navy yards)",
    "455": "General merchandise retail (military exchanges)",
    "445": "Grocery retail (commissaries)",
    "713": "Recreation (base MWR)",
    "624": "Social assistance (military child care)",
    "611": "Education (DoD schools)",
    "5413": "Engineering services (Army Corps of Engineers)",
    "621": "Ambulatory health care (VA clinics)",
}

# P23: agency-type groups. "civilian" is defined as the remainder of federal ex-USPS employment, so every
# federal job lands in exactly one group even where small NAICS cells are suppressed.
FED_GROUPS = {
    "defence": ["928", "336", "455", "445", "713", "624", "611", "5413"],
    "health": ["622", "621"],
}


def _read(path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"area_fips": str, "industry_code": str, "disclosure_code": str}, low_memory=False)


def _is_county(fips: pd.Series) -> pd.Series:
    return fips.str.fullmatch(r"\d{5}") & ~fips.str.endswith("000") & ~fips.str.endswith("999")


def latest_quarters() -> list[tuple[int, int]]:
    out = []
    year = FIRST_YEAR
    while True:
        got = False
        for q in (1, 2, 3, 4):
            try:
                fetch(f"{API}/{year}/{q}/industry/10.csv", "qcew", f"{year}q{q}_ind10.csv")
                out.append((year, q))
                got = True
            except FileNotFoundError:
                return out
        if not got:
            return out
        year += 1


def quarterly() -> pd.DataFrame:
    frames = []
    for y, q in latest_quarters():
        for ind, tag in (("10", "ind10"), ("491110", "usps")):
            p = fetch(f"{API}/{y}/{q}/industry/{ind}.csv", "qcew", f"{y}q{q}_{tag}.csv")
            d = _read(p)
            d = d[_is_county(d.area_fips) & (d.size_code == 0)]
            if ind == "10":
                d = d[d.own_code.isin(OWN)]
                d["series"] = d.own_code.map(OWN)
            else:
                d = d[d.own_code == 1]
                d["series"] = "federal_usps"
            frames.append(d[["area_fips", "series", "year", "qtr", "disclosure_code", "qtrly_estabs",
                             "month1_emplvl", "month2_emplvl", "month3_emplvl",
                             "total_qtrly_wages", "avg_wkly_wage"]])
    df = pd.concat(frames, ignore_index=True).rename(columns={"area_fips": "fips"})
    df["qtr"] = df.qtr.astype(int)
    df["suppressed"] = df.disclosure_code.fillna("").eq("N")
    df["emp"] = df[["month1_emplvl", "month2_emplvl", "month3_emplvl"]].mean(axis=1)
    df.loc[df.suppressed, ["emp", "month1_emplvl", "month2_emplvl", "month3_emplvl",
                           "total_qtrly_wages", "avg_wkly_wage"]] = pd.NA
    return df.drop(columns="disclosure_code")


def to_monthly(qdf: pd.DataFrame) -> pd.DataFrame:
    m = qdf.drop(columns="emp").melt(id_vars=["fips", "series", "year", "qtr", "suppressed"],
                 value_vars=["month1_emplvl", "month2_emplvl", "month3_emplvl"],
                 var_name="m", value_name="emp")
    m["month"] = (m.qtr - 1) * 3 + m.m.str[5].astype(int)
    m["date"] = pd.to_datetime(dict(year=m.year, month=m.month, day=1))
    return m[["fips", "series", "date", "emp", "suppressed"]].sort_values(["fips", "series", "date"])


def federal_naics_annual(years=(2023, 2024)) -> pd.DataFrame:
    frames = []
    for y in years:
        for code, label in FED_NAICS.items():
            p = fetch(f"{API}/{y}/a/industry/{code}.csv", "qcew", f"{y}a_{code}.csv")
            d = _read(p)
            d = d[_is_county(d.area_fips) & (d.own_code == 1)]
            d = d.assign(naics=code, agency_type=label, year=y,
                         suppressed=d.disclosure_code.fillna("").eq("N"))
            d.loc[d.suppressed, "annual_avg_emplvl"] = pd.NA
            frames.append(d[["area_fips", "naics", "agency_type", "year", "annual_avg_emplvl", "suppressed"]])
    return pd.concat(frames, ignore_index=True).rename(columns={"area_fips": "fips", "annual_avg_emplvl": "emp"})


CONTRACTOR_NAICS = {"5415": "Computer systems design", "5416": "Management & technical consulting",
                    "5417": "Scientific R&D services"}
CONTRACTOR_START = 2023


def contractor_monthly() -> pd.DataFrame:
    """Private (own 5) county employment in contractor-heavy industries; suppressed cells stay missing."""
    frames = []
    for y, q in latest_quarters():
        if y < CONTRACTOR_START:
            continue
        for code in CONTRACTOR_NAICS:
            p = fetch(f"{API}/{y}/{q}/industry/{code}.csv", "qcew", f"{y}q{q}_{code}.csv")
            d = _read(p)
            d = d[_is_county(d.area_fips) & (d.own_code == 5) & (d.size_code == 0)].copy()
            d["suppressed"] = d.disclosure_code.fillna("").eq("N")
            d = d.assign(naics=code, year=y, qtr=q)
            frames.append(d[["area_fips", "naics", "year", "qtr", "suppressed",
                             "month1_emplvl", "month2_emplvl", "month3_emplvl"]])
    d = pd.concat(frames, ignore_index=True).rename(columns={"area_fips": "fips"})
    m = d.melt(id_vars=["fips", "naics", "year", "qtr", "suppressed"], var_name="m", value_name="emp")
    m["date"] = pd.to_datetime(dict(year=m.year, month=(m.qtr - 1) * 3 + m.m.str[5].astype(int), day=1))
    m.loc[m.suppressed, "emp"] = pd.NA
    return m[["fips", "naics", "date", "emp", "suppressed"]].sort_values(["fips", "naics", "date"])


def main():
    q = quarterly()
    q.to_parquet(PROCESSED / "qcew_county_quarter.parquet", index=False)
    m = to_monthly(q)
    m.to_parquet(PROCESSED / "qcew_county_month.parquet", index=False)
    n = federal_naics_annual()
    n.to_parquet(PROCESSED / "qcew_fed_naics_annual.parquet", index=False)
    last = q[["year", "qtr"]].drop_duplicates().sort_values(["year", "qtr"]).iloc[-1]
    print(f"QCEW quarterly rows={len(q):,} counties={q.fips.nunique():,} latest={last.year}Q{last.qtr}")
    print(f"federal NAICS rows={len(n):,}")
    c = contractor_monthly()
    c.to_parquet(PROCESSED / "qcew_contractor_county_month.parquet", index=False)
    print(f"contractor-industry rows={len(c):,}, suppressed share={c.suppressed.mean():.1%}")


if __name__ == "__main__":
    main()
