"""USAspending.gov: federal contract and grant obligations by county of performance.

Uses /api/v2/search/spending_by_geography (transaction obligations, net of de-obligations), so a
fall in 2025-26 obligations vs 2024 captures cancelled/terminated awards and reduced new awards.
"""
import json
import time

import pandas as pd

from fcl.paths import PROCESSED, RAW
import requests

API = "https://api.usaspending.gov/api/v2/search/spending_by_geography/"
TYPES = {"contracts": ["A", "B", "C", "D"], "grants": ["02", "03", "04", "05"]}
# Half-year windows so 2026 (partial) can be compared like-for-like with earlier years.
PERIODS = [(f"{y}h{h}", f"{y}-{'01' if h == 1 else '07'}-01", f"{y}-{'06-30' if h == 1 else '12-31'}")
           for y in (2023, 2024, 2025, 2026) for h in (1, 2)]


def pull(kind: str, tag: str, start: str, end: str) -> pd.DataFrame:
    out = RAW / "usaspending" / f"{kind}_{tag}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        body = {"scope": "place_of_performance", "geo_layer": "county",
                "filters": {"time_period": [{"start_date": start, "end_date": end}],
                            "award_type_codes": TYPES[kind]}}
        r = requests.post(API, json=body, timeout=300)
        r.raise_for_status()
        out.write_text(r.text)
    res = json.loads(out.read_text())["results"]
    d = pd.DataFrame(res)
    if d.empty:
        return d
    return d.assign(kind=kind, period=tag)[["shape_code", "display_name", "aggregated_amount", "kind", "period"]]


def main():
    frames = []
    for kind in TYPES:
        for tag, s, e in PERIODS:
            if s > pd.Timestamp.today().strftime("%Y-%m-%d"):
                continue
            frames.append(pull(kind, tag, s, e))
    d = pd.concat(frames, ignore_index=True).rename(columns={"shape_code": "fips", "aggregated_amount": "obligations"})
    d = d[d.fips.str.fullmatch(r"\d{5}", na=False)]
    d.to_parquet(PROCESSED / "usaspending_county_halfyear.parquet", index=False)
    print(d.groupby(["kind", "period"]).obligations.agg(["count", "sum"]).assign(sum=lambda x: x["sum"] / 1e9).round(1))




# --- Contract terminations (P08) -------------------------------------------------------------
# The search API has no action-type filter, so we page transactions sorted by amount (most negative
# first) per state and period, keep everything down to a de-obligation threshold, and classify by
# FPDS action type: E = terminate for default, F = terminate for convenience, N = legal contract
# cancellation, X = terminate for cause. Other negative actions (C funding-only, K close-out, M admin,
# B/D in-scope changes) are de-obligations but not terminations.
TXN_API = "https://api.usaspending.gov/api/v2/search/spending_by_transaction/"
TERMINATION_CODES = {"E", "F", "N", "X"}
THRESHOLD = -250_000
TERM_PERIODS = {"2024": ("2024-01-20", "2024-12-31"), "2025": ("2025-01-20", "2025-12-31")}


def _state_pages(state: str, tag: str, start: str, end: str) -> list[dict]:
    out = RAW / "usaspending" / "txn" / f"{tag}_{state}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        return json.loads(out.read_text())
    rows, page = [], 1
    while True:
        body = {"filters": {"time_period": [{"start_date": start, "end_date": end}],
                            "award_type_codes": TYPES["contracts"],
                            "place_of_performance_locations": [{"country": "USA", "state": state}]},
                "fields": ["Award ID", "Transaction Amount", "Action Date", "Action Type", "Mod",
                           "Awarding Agency", "Primary Place of Performance"],
                "sort": "Transaction Amount", "order": "asc", "limit": 100, "page": page}
        for attempt in range(4):
            try:
                r = requests.post(TXN_API, json=body, timeout=120)
                r.raise_for_status()
                js = r.json()
                break
            except Exception:  # noqa: BLE001
                if attempt == 3:
                    raise
                time.sleep(3 * (attempt + 1))
        res = js.get("results", [])
        for x in res:
            pop = x.get("Primary Place of Performance") or {}
            rows.append({"award": x["Award ID"], "amount": x["Transaction Amount"], "date": x["Action Date"],
                         "action": x["Action Type"], "agency": x["Awarding Agency"],
                         "county3": pop.get("county_code"), "state": state})
        if not res or res[-1]["Transaction Amount"] > THRESHOLD or not js.get("page_metadata", {}).get("hasNext"):
            break
        page += 1
    out.write_text(json.dumps(rows))
    return rows


def terminations():
    st = pd.read_parquet(PROCESSED / "geo_states.parquet")[["state", "STATEFP"]]
    st = st[~st.STATEFP.isin(["60", "66", "69", "72", "78"])]
    rows = []
    for tag, (s, e) in TERM_PERIODS.items():
        for abbr in st.state:
            rows += [dict(r, period=tag) for r in _state_pages(abbr, tag, s, e)]
    t = pd.DataFrame(rows)
    t = t[t.amount <= THRESHOLD].merge(st, on="state")
    t["fips"] = t.STATEFP + t.county3.fillna("").str.zfill(3)
    t["termination"] = t.action.isin(TERMINATION_CODES)
    t.to_parquet(PROCESSED / "usaspending_large_deobligations.parquet", index=False)
    s = t.groupby(["period", "termination"]).agg(n=("amount", "size"), usd_bn=("amount", lambda x: x.sum() / 1e9))
    print(s.round(2))
    print(t[t.termination].groupby(["period", "action"]).amount.agg(["size", "sum"]).round(-6))


if __name__ == "__main__":
    import sys
    if "terminations" in sys.argv[1:]:
        terminations()
    else:
        main()
        terminations()
