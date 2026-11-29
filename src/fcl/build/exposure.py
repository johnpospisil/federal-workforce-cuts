"""County exposure measures (pre-period, mostly 2024).

- fed_share24      : federal civilian share of total covered employment, 2024 average (QCEW)
- fed_xusps_share24: same excluding the Postal Service (largely untouched by the 2025 actions)
- fed_share23      : 2023 alternative
- bartik_fed       : predicted federal job change (% of total employment) = sum_k E_ck,2024 * g_k / E_c,
                     g_k = national federal growth by NAICS agency type 2024Q4 -> latest QCEW quarter
- contracts_pw24   : 2024 federal contract obligations per worker (USAspending, place of performance)
- contract_chg_pw  : change in contract obligations per worker, (2025H2+2026H1) - 2024
- tariff_exp24     : P27, county exposure to 2025 tariff increases = sum_k (2024 private employment in 3-digit
  goods NAICS k / total employment) x change in k's effective tariff rate 2024->2025 (pp; Census duties/imports)
- contractor_share24 : P25, 2024 private employment in NAICS 5415/5416/5417 as a share of total employment
  (suppressed cells count as 0, so the share is a lower bound in small counties)
- mfg_share24      : manufacturing share of private employment (tariff-exposure control)
"""
import pandas as pd

from fcl.ingest._http import fetch
from fcl.ingest.qcew import API, FED_GROUPS, FED_NAICS
from fcl.paths import PROCESSED

DC_CBSA = "47900"


def national_naics_growth(q0=(2024, 4), q1=None) -> pd.Series:
    if q1 is None:
        q = pd.read_parquet(PROCESSED / "qcew_county_quarter.parquet", columns=["year", "qtr"]).drop_duplicates()
        last = q.sort_values(["year", "qtr"]).iloc[-1]
        q1 = (int(last.year), int(last.qtr))
    out = {}
    for code in list(FED_NAICS) + ["10"]:
        emp = []
        for y, qq in (q0, q1):
            p = fetch(f"{API}/{y}/{qq}/industry/{code}.csv", "qcew", f"{y}q{qq}_{code}.csv")
            d = pd.read_csv(p, dtype={"area_fips": str}, low_memory=False)
            r = d[(d.area_fips == "US000") & (d.own_code == 1)]
            emp.append(r[["month1_emplvl", "month2_emplvl", "month3_emplvl"]].mean(axis=1).sum())
        out[code] = emp[1] / emp[0] - 1
    return pd.Series(out, name="g")


def manufacturing_share() -> pd.Series:
    p = fetch(f"{API}/2024/a/industry/31_33.csv", "qcew", "2024a_31_33.csv")
    d = pd.read_csv(p, dtype={"area_fips": str}, low_memory=False)
    return d[d.own_code == 5].set_index("area_fips").annual_avg_emplvl.rename("mfg_emp24")


def tariff_exposure(t: pd.DataFrame) -> pd.Series:
    """Sum over 3-digit goods NAICS of 2024 private county employment x tariff change (pp). Divide by total emp."""
    acc = None
    for r in t.itertuples():
        try:
            p = fetch(f"{API}/2024/a/industry/{r.naics}.csv", "qcew", f"2024a_{r.naics}.csv")
        except FileNotFoundError:
            continue
        d = pd.read_csv(p, dtype={"area_fips": str, "disclosure_code": str}, low_memory=False)
        d = d[(d.own_code == 5) & d.area_fips.str.fullmatch(r"\d{5}") & ~d.area_fips.str.endswith("000")]
        s = d.set_index("area_fips").annual_avg_emplvl.where(d.set_index("area_fips").disclosure_code.ne("N")).fillna(0)
        acc = s * r.d_rate if acc is None else acc.add(s * r.d_rate, fill_value=0)
    return acc


def build() -> pd.DataFrame:
    q = pd.read_parquet(PROCESSED / "qcew_county_quarter.parquet")
    base = (q[q.year.isin([2023, 2024])].groupby(["fips", "year", "series"]).emp.mean()
            .unstack(["series", "year"]))
    e = pd.DataFrame(index=base.index)
    for y in (2023, 2024):
        tot = base[("total", y)]
        e[f"emp_total{y % 100}"] = tot
        e[f"emp_fed{y % 100}"] = base[("federal", y)].fillna(0)
        e[f"emp_usps{y % 100}"] = base[("federal_usps", y)].fillna(0)
        e[f"fed_share{y % 100}"] = e[f"emp_fed{y % 100}"] / tot
        e[f"fed_xusps_share{y % 100}"] = (e[f"emp_fed{y % 100}"] - e[f"emp_usps{y % 100}"]).clip(lower=0) / tot
    e["emp_private24"] = base[("private", 2024)]

    # Agency-type composition and Bartik prediction.
    n = pd.read_parquet(PROCESSED / "qcew_fed_naics_annual.parquet")
    n = n[n.year == 2024].pivot_table(index="fips", columns="naics", values="emp", aggfunc="sum")
    n = n.reindex(e.index).fillna(0)
    g = national_naics_growth()
    other = (e.emp_fed24 - n.sum(axis=1)).clip(lower=0)
    # P26 fix: the instrument predicts federal ex-USPS change, so USPS (491110) is left out of the Bartik.
    nx = n.drop(columns="491110", errors="ignore")
    pred = (nx * g.reindex(nx.columns)).sum(axis=1)
    # Residual federal employment (NAICS not listed) gets the national residual ex-USPS growth rate.
    nat_fed = e.emp_fed24.sum() - e.emp_usps24.sum()
    nat_listed = nx.sum().sum()
    nat_change_total = g["10"] * e.emp_fed24.sum() - g["491110"] * e.emp_usps24.sum()
    nat_change_listed = (nx.sum() * g.reindex(nx.columns)).sum()
    g_resid = (nat_change_total - nat_change_listed) / max(nat_fed - nat_listed, 1)
    e["g_other"] = g_resid
    pred = pred + other * g_resid
    e["bartik_fed"] = 100 * pred / e.emp_total24
    for code, label in FED_NAICS.items():
        e[f"naics_{code}_share24"] = n[code] / e.emp_total24
    e["fed_other_share24"] = other / e.emp_total24
    # P23 agency-type exposures (shares of 2024 total employment). Civilian = remainder of federal ex-USPS.
    fed_x = (e.emp_fed24 - e.emp_usps24).clip(lower=0)
    grp = {g: n.reindex(columns=codes).fillna(0).sum(axis=1).clip(upper=fed_x) for g, codes in FED_GROUPS.items()}
    e["exp_defence24"] = grp["defence"] / e.emp_total24
    e["exp_health24"] = grp["health"] / e.emp_total24
    e["exp_civilian24"] = (fed_x - grp["defence"] - grp["health"]).clip(lower=0) / e.emp_total24

    # Contracts.
    u = pd.read_parquet(PROCESSED / "usaspending_county_halfyear.parquet")
    c = u[u.kind == "contracts"].pivot_table(index="fips", columns="period", values="obligations", aggfunc="sum")
    c = c.reindex(e.index).fillna(0)
    c24 = c[["2024h1", "2024h2"]].sum(axis=1)
    c25 = c[["2025h2", "2026h1"]].sum(axis=1)
    e["contracts_pw24"] = c24 / e.emp_total24
    e["contract_chg_pw"] = (c25 - c24) / e.emp_total24
    gr = u[u.kind == "grants"].pivot_table(index="fips", columns="period", values="obligations", aggfunc="sum")
    gr = gr.reindex(e.index).fillna(0)
    e["grants_chg_pw"] = (gr[["2025h2", "2026h1"]].sum(axis=1) - gr[["2024h1", "2024h2"]].sum(axis=1)) / e.emp_total24

    # Contract terminations (FPDS action types E/F/N/X, de-obligations >= $250k), 2025 vs same window 2024.
    tp = PROCESSED / "usaspending_large_deobligations.parquet"
    if tp.exists():
        t = pd.read_parquet(tp)
        t = t[t.termination].groupby(["fips", "period"]).amount.sum().unstack().reindex(e.index).fillna(0)
        for col in ("2024", "2025"):
            if col not in t:
                t[col] = 0.0
        e["term_pw25"] = -t["2025"] / e.emp_total24          # $ terminated per worker (positive = more)
        e["term_excess_pw"] = -(t["2025"] - t["2024"]) / e.emp_total24
    c = pd.read_parquet(PROCESSED / "qcew_contractor_county_month.parquet")
    c = c[c.date.dt.year == 2024].groupby(["fips", "naics"]).emp.mean().unstack().fillna(0).sum(axis=1)
    e["contractor_share24"] = (c.reindex(e.index).fillna(0) / e.emp_total24).clip(0, 1)
    tp = PROCESSED / "tariff_naics3.parquet"
    if tp.exists():
        e["tariff_exp24"] = tariff_exposure(pd.read_parquet(tp)).reindex(e.index).fillna(0) / e.emp_total24
    e["mfg_share24"] = (manufacturing_share().reindex(e.index).fillna(0) / e.emp_private24).clip(0, 1)

    # Geography.
    cb = pd.read_parquet(PROCESSED / "geo_cbsa.parquet").set_index("fips")
    e = e.join(cb)
    e["dc_metro"] = e.cbsa.eq(DC_CBSA)
    e["state_fips"] = e.index.str[:2]
    geo = pd.read_parquet(PROCESSED / "geo_counties.parquet", columns=["fips", "county_name", "state"]).set_index("fips")
    e = e.join(geo)
    e = e[e.emp_total24.notna() & (e.emp_total24 > 0) & ~e.state_fips.isin(["72", "78"]) & e.county_name.notna()]

    # Exposure groups (employment-weighted quantiles would put DC in a class of its own; use county quintiles).
    e["exp_quintile"] = pd.qcut(e.fed_xusps_share24.rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    e["exp_std"] = (e.fed_xusps_share24 - e.fed_xusps_share24.mean()) / e.fed_xusps_share24.std()
    return e.reset_index().rename(columns={"index": "fips"})


def main():
    e = build()
    e.to_parquet(PROCESSED / "exposure.parquet", index=False)
    print(f"counties={len(e):,}")
    cols = ["fed_share24", "fed_xusps_share24", "bartik_fed", "contracts_pw24", "mfg_share24"]
    print(e[cols].describe(percentiles=[.5, .9, .99]).T.round(4).to_string())
    print(e.groupby("exp_quintile").fed_xusps_share24.agg(["min", "max", "count"]).round(4))
    print(e.nlargest(12, "fed_xusps_share24")[["fips", "county_name", "state", "fed_xusps_share24", "emp_fed24"]]
          .round(3).to_string(index=False))


if __name__ == "__main__":
    main()
