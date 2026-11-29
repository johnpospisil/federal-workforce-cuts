"""Official BLS Public Data API v2 client. Reads BLS_API_KEY from env or project .env."""
from __future__ import annotations

import json
import os
import time

import pandas as pd
import requests

from fcl.paths import RAW, ROOT

URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"


def api_key() -> str | None:
    if os.environ.get("BLS_API_KEY"):
        return os.environ["BLS_API_KEY"]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.strip().startswith("BLS_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"\'')
    return None


def get_series(ids: list[str], start: int, end: int, cache: str) -> pd.DataFrame:
    """Fetch series in batches (50 with key, 25 without); caches each batch as JSON."""
    key = api_key()
    size = 50 if key else 25
    rows = []
    for i in range(0, len(ids), size):
        batch = ids[i:i + size]
        out = RAW / cache / f"batch_{start}_{end}_{i:05d}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            cached = {x["seriesID"] for x in json.loads(out.read_text())["Results"]["series"]}
            if cached != set(batch):  # cache is keyed by position; refetch if the series list changed
                out.unlink()
        if not out.exists():
            body = {"seriesid": batch, "startyear": str(start), "endyear": str(end)}
            if key:
                body["registrationkey"] = key
            r = requests.post(URL, json=body, timeout=120)
            r.raise_for_status()
            js = r.json()
            if js.get("status") != "REQUEST_SUCCEEDED":
                raise RuntimeError(f"BLS API: {js.get('status')} {js.get('message')}")
            out.write_text(json.dumps(js))
            time.sleep(0.3)
        js = json.loads(out.read_text())
        for s in js["Results"]["series"]:
            for d in s["data"]:
                if not d["period"].startswith("M") or d["period"] == "M13":
                    continue
                v = d["value"].replace(",", "")
                rows.append((s["seriesID"], int(d["year"]), int(d["period"][1:]),
                             pd.to_numeric(v, errors="coerce"),
                             ";".join(f.get("code", "") for f in d.get("footnotes", []) if f)))
    df = pd.DataFrame(rows, columns=["series_id", "year", "month", "value", "footnotes"])
    df["date"] = pd.to_datetime(dict(year=df.year, month=df.month, day=1))
    return df.drop(columns=["year", "month"])
