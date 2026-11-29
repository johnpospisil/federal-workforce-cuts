"""BLS CES federal employment: national (total, ex-USPS, USPS) and by state (SA), monthly."""
import pandas as pd

from fcl.ingest.bls_api import get_series
from fcl.paths import PROCESSED

NATIONAL = {"CES9091000001": "federal", "CES9091100001": "federal_ex_usps", "CES9091912001": "usps"}
STATES = ["01", "02", "04", "05", "06", "08", "09", "10", "11", "12", "13", "15", "16", "17", "18", "19",
          "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35",
          "36", "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48", "49", "50", "51", "53",
          "54", "55", "56"]


def main():
    state_ids = {f"SMS{s}000009091000001": s for s in STATES}
    d = get_series(list(NATIONAL) + list(state_ids), 2019, 2026, "ces")
    d["geo"] = d.series_id.map(lambda x: "US" if x in NATIONAL else state_ids[x])
    d["series"] = d.series_id.map(lambda x: NATIONAL.get(x, "federal"))
    d["emp"] = d.value * 1000
    d = d[["geo", "series", "date", "emp", "footnotes"]].sort_values(["geo", "series", "date"])
    d.to_parquet(PROCESSED / "ces_federal.parquet", index=False)
    us = d[(d.geo == "US")].pivot(index="date", columns="series", values="emp")
    print(us.loc["2024-12":].div(1e3).round(0).to_string())
    print("states:", d[d.geo != "US"].geo.nunique())


if __name__ == "__main__":
    main()
