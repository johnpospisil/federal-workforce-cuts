"""P24: federal job change by agency and state.

- OPM (data.opm.gov): agency x duty-station state headcount, Dec 2024 vs latest snapshot. Only agencies whose
  state is redacted for < 25% of Dec 2024 headcount are mapped. All DoD components are 100% redacted,
  DHS 72%, DOJ 64%, so they are excluded from OPM maps.
- QCEW: defence-industry federal employment (NAICS 928, 336, 455, 445, 713, 624, 611, 5413) by state,
  2024Q4 vs latest quarter, which fills the DoD gap with location data.
Output: agency_state_change.parquet (agency, state, base, latest, chg, pct, source, redacted_share).
"""
from __future__ import annotations

import pandas as pd

from fcl.ingest._http import fetch
from fcl.ingest.qcew import API, FED_GROUPS
from fcl.paths import PROCESSED

MAX_REDACTED = 0.25  # admits Treasury (20.7% redacted; IRS centres); DHS 73% and DOJ 65% stay out
N_AGENCIES = 16
MIN_BASE = 50  # states with fewer employees at baseline are shown as "small"
STATES = {"01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE",
          "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA",
          "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN",
          "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM",
          "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI",
          "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA",
          "54": "WV", "55": "WI", "56": "WY"}


def opm() -> tuple[pd.DataFrame, pd.DataFrame]:
    o = pd.read_parquet(PROCESSED / "opm_employment_agency_state.parquet")
    last = o.snapshot.max()
    o = o[o.snapshot.isin(["202412", last])].copy()
    o["redacted"] = ~o.state.isin(STATES.values())
    tot = o.groupby(["agency", "snapshot"]).headcount.sum().unstack()
    red = o[o.redacted].groupby(["agency", "snapshot"]).headcount.sum().unstack().reindex(tot.index).fillna(0)
    summ = pd.DataFrame({"base": tot["202412"], "latest": tot[last],
                         "redacted_share": red["202412"] / tot["202412"]}).dropna()
    summ["chg"] = summ.latest - summ.base
    summ["pct"] = 100 * summ.chg / summ.base
    mapped = summ[summ.redacted_share < MAX_REDACTED].nlargest(N_AGENCIES, "base")
    st = (o[~o.redacted & o.agency.isin(mapped.index)]
          .pivot_table(index=["agency", "state"], columns="snapshot", values="headcount", aggfunc="sum")
          .fillna(0).reset_index().rename(columns={"202412": "base", last: "latest"}))
    st["source"] = f"OPM Dec 2024 to {pd.Timestamp(last + '01'):%b %Y}"
    st["redacted_share"] = st.agency.map(mapped.redacted_share)
    summ["mapped"] = summ.index.isin(mapped.index)
    return st, summ.reset_index()


def qcew_defence() -> pd.DataFrame:
    q = pd.read_parquet(PROCESSED / "qcew_county_quarter.parquet", columns=["year", "qtr"]).drop_duplicates()
    ly, lq = q.sort_values(["year", "qtr"]).iloc[-1]
    frames = {}
    for tag, (y, qq) in {"base": (2024, 4), "latest": (int(ly), int(lq))}.items():
        parts = []
        for code in FED_GROUPS["defence"]:
            p = fetch(f"{API}/{y}/{qq}/industry/{code}.csv", "qcew", f"{y}q{qq}_{code}.csv")
            d = pd.read_csv(p, dtype={"area_fips": str}, low_memory=False)
            d = d[(d.own_code == 1) & d.area_fips.str.match(r"^\d{2}000$")]
            d = d.assign(emp=d[["month1_emplvl", "month2_emplvl", "month3_emplvl"]].mean(axis=1))
            parts.append(d[["area_fips", "emp"]])
        frames[tag] = pd.concat(parts).groupby("area_fips").emp.sum()
    df = pd.DataFrame(frames).reset_index()
    df["state"] = df.area_fips.str[:2].map(STATES)
    df = df.dropna(subset=["state"])
    df["agency"] = "DEFENCE (ALL COMPONENTS, QCEW)"
    df["source"] = f"QCEW 2024Q4 to {int(ly)}Q{int(lq)}"
    df["redacted_share"] = 0.0
    return df[["agency", "state", "base", "latest", "source", "redacted_share"]]


def main():
    st, summ = opm()
    d = pd.concat([st, qcew_defence()], ignore_index=True)
    d["chg"] = d.latest - d.base
    d["pct"] = 100 * d.chg / d.base.where(d.base >= MIN_BASE)
    d.to_parquet(PROCESSED / "agency_state_change.parquet", index=False)
    summ.to_parquet(PROCESSED / "agency_national_summary.parquet", index=False)
    print(summ[summ.mapped].sort_values("base", ascending=False)[["agency", "base", "pct", "redacted_share"]]
          .round(2).to_string(index=False))
    print(f"excluded large agencies (redaction >= {MAX_REDACTED:.0%}):",
          summ[(~summ.mapped) & (summ.base > 50_000)].agency.tolist())
    nat = d.groupby("agency")[["base", "latest"]].sum()
    print((100 * (nat.latest / nat.base - 1)).round(1).to_string())


if __name__ == "__main__":
    main()
