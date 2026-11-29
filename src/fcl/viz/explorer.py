"""Export data for the static county explorer (app/index.html reads app/data/*.json)."""
import json

import numpy as np
import pandas as pd

from fcl.paths import APP, PROCESSED

SERIES = {"d_log_emp_total": "total", "d_log_emp_private": "private", "chg_emp_fed_xusps_pct_emp": "fedpct",
          "d_urate": "urate", "d_log_zhvi": "zhvi"}


def _r(x, nd=2):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), nd)


def main():
    out = APP / "data"
    out.mkdir(parents=True, exist_ok=True)
    p = pd.read_parquet(PROCESSED / "panel_county_month.parquet")
    e = pd.read_parquet(PROCESSED / "exposure.parquet")
    ld = pd.read_parquet(PROCESSED / "long_diff.parquet")
    cols = [c for c in SERIES if c in p]
    p = p[p.fips.isin(e.fips)][["fips", "date"] + cols].copy()
    dates = sorted(p.date.unique())
    p["i"] = p.date.map({d: i for i, d in enumerate(dates)})

    e = e.merge(ld[["dfed", "dpriv", "dtot"]], left_on="fips", right_index=True, how="left")
    e["share_pctile"] = e.fed_xusps_share24.rank(pct=True)
    counties = {}
    for r in e.itertuples():
        counties[r.fips] = {
            "n": r.county_name, "s": r.state, "q": int(r.exp_quintile),
            "sh": _r(100 * r.fed_xusps_share24), "shu": _r(100 * r.fed_share24), "pct": _r(100 * r.share_pctile, 0),
            "fed": _r(r.emp_fed24 - r.emp_usps24, 0), "emp": _r(r.emp_total24, 0),
            "dfed": _r(r.dfed), "dpriv": _r(r.dpriv), "dtot": _r(r.dtot),
            "con": _r(r.contracts_pw24, 0), "dc": bool(r.dc_metro),
            "metro": r.cbsa_title if isinstance(r.cbsa_title, str) else None,
        }
    series = {}
    n = len(dates)
    for f, g in p.groupby("fips"):
        rec = {}
        for c in cols:
            arr = [None] * n
            for i, v in zip(g.i, g[c]):
                arr[i] = _r(v)
            rec[SERIES[c]] = arr
        series[f] = rec
    # Benchmarks: state averages and exposure-quintile averages (unweighted county means).
    pe = p.merge(e[["fips", "state", "exp_quintile"]], on="fips")
    bench = {"state": {}, "quintile": {}}
    for key, col in [("state", "state"), ("quintile", "exp_quintile")]:
        for k, g in pe.groupby(col):
            m = g.groupby("i")[cols].mean()
            bench[key][str(k)] = {SERIES[c]: [_r(m[c].get(i)) for i in range(n)] for c in cols}
    meta = {"dates": [pd.Timestamp(d).strftime("%Y-%m") for d in dates], "series": [SERIES[c] for c in cols],
            "has_urate": "d_urate" in cols, "built": pd.Timestamp.today().strftime("%Y-%m-%d")}
    (out / "counties.json").write_text(json.dumps({"meta": meta, "counties": counties}, separators=(",", ":"), allow_nan=False))
    (out / "series.json").write_text(json.dumps(series, separators=(",", ":"), allow_nan=False))
    (out / "bench.json").write_text(json.dumps(bench, separators=(",", ":"), allow_nan=False))
    # P24: agency x state change table for the selected county's state.
    from fcl.viz.maps import SHORT
    a = pd.read_parquet(PROCESSED / "agency_state_change.parquet")
    agency_state = {}
    for st, g in a.groupby("state"):
        g = g[g.base >= 1].sort_values("base", ascending=False)
        agency_state[st] = [{"a": SHORT.get(r.agency, r.agency.title()), "b": int(r.base), "l": int(r.latest),
                             "p": _r(r.pct, 1)} for r in g.itertuples()]
    src = {"opm": a[a.source.str.startswith("OPM")].source.iloc[0], "qcew": a[a.source.str.startswith("QCEW")].source.iloc[0]}
    (out / "agency_state.json").write_text(json.dumps({"src": src, "states": agency_state}, separators=(",", ":"),
                                                      allow_nan=False))
    sizes = {f.name: f"{f.stat().st_size / 1e6:.1f}MB" for f in out.glob("*.json")}
    print(f"explorer data: {len(counties):,} counties, {n} months, has_urate={meta['has_urate']}, {sizes}")


if __name__ == "__main__":
    main()
