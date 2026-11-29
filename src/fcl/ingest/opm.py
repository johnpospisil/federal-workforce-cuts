"""OPM Federal Workforce Data (data.opm.gov, successor to FedScope).

API: https://data.opm.gov/api/v1/files/{dataset}/{yyyy}/{mm}/{version}/download (parquet, no auth).
Geography is duty-station *state* only (no county); some agencies' locations are REDACTED.

Outputs
- opm_employment_agency_state.parquet : snapshot x agency x state headcount (quarterly snapshots)
- opm_separations_agency_state.parquet: month x agency x state x separation category (2024-01..latest)
"""
import json

import pandas as pd

from fcl.ingest._http import fetch
from fcl.paths import PROCESSED

API = "https://data.opm.gov/api/v1/files"
EMP_SNAPSHOTS = ["202403", "202406", "202409", "202412", "202503", "202506", "202509", "202512",
                 "202603", "202606", "202609"]
KEYS = ["agency_code", "agency", "duty_station_state_abbreviation"]


def listing(dataset: str) -> dict[str, int]:
    try:
        p = fetch(f"{API}/{dataset}", "opm", f"{dataset}_list.json", refresh=True, retries=2, timeout=60)
    except Exception:  # noqa: BLE001 - offline rebuild: use the cached listing
        p = fetch(f"{API}/{dataset}", "opm", f"{dataset}_list.json")
    return {f["year"] + f["month"]: f["version"] for f in json.loads(p.read_text()) if f.get("current", True)}


def load(dataset: str, ym: str, ver: int, cols: list[str]) -> pd.DataFrame:
    p = fetch(f"{API}/{dataset}/{ym[:4]}/{ym[4:]}/{ver}/download", "opm", f"{dataset}_{ym}.parquet", timeout=600)
    d = pd.read_parquet(p, columns=cols + ["count"])
    d["count"] = pd.to_numeric(d["count"], errors="coerce").fillna(0)
    return d


def main():
    emp_v = listing("employment")
    frames = []
    for ym in EMP_SNAPSHOTS:
        if ym not in emp_v:
            continue
        d = load("employment", ym, emp_v[ym], KEYS)
        g = d.groupby(KEYS, dropna=False)["count"].sum().reset_index().assign(snapshot=ym)
        frames.append(g)
    emp = pd.concat(frames).rename(columns={"duty_station_state_abbreviation": "state", "count": "headcount"})
    emp["date"] = pd.to_datetime(emp.snapshot + "01")
    emp.to_parquet(PROCESSED / "opm_employment_agency_state.parquet", index=False)

    sep_v = listing("separations")
    frames = []
    for ym, v in sorted(sep_v.items()):
        if ym < "202401":
            continue
        d = load("separations", ym, v, KEYS + ["separation_category"])
        frames.append(d.groupby(KEYS + ["separation_category"], dropna=False)["count"].sum()
                      .reset_index().assign(month=ym))
    sep = pd.concat(frames).rename(columns={"duty_station_state_abbreviation": "state", "count": "separations"})
    sep["date"] = pd.to_datetime(sep.month + "01")
    sep.to_parquet(PROCESSED / "opm_separations_agency_state.parquet", index=False)

    tot = emp.groupby("snapshot").headcount.sum()
    print("OPM headcount by snapshot (k):", (tot / 1e3).round(0).to_dict())
    print("separations by year/category (k):")
    print((sep.assign(y=sep.month.str[:4]).groupby(["y", "separation_category"]).separations.sum() / 1e3)
          .round(1).unstack(0).to_string())


if __name__ == "__main__":
    main()
