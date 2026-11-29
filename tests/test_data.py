"""Data validation: QCEW vs CES, suppression handling, panel integrity, exposure sanity."""
import numpy as np
import pandas as pd
import pytest

from fcl.paths import PROCESSED


def _need(name):
    p = PROCESSED / name
    if not p.exists():
        pytest.skip(f"{name} not built")
    return pd.read_parquet(p)


@pytest.fixture(scope="module")
def qm():
    return _need("qcew_county_month.parquet")


@pytest.fixture(scope="module")
def ces():
    return _need("ces_federal.parquet")


def test_qcew_federal_matches_ces_national(qm, ces):
    q = qm[qm.series == "federal"].groupby("date").emp.sum()
    c = ces[(ces.geo == "US") & (ces.series == "federal")].set_index("date").emp
    j = pd.concat([q.rename("q"), c.rename("c")], axis=1).dropna().loc["2024-01-01":]
    ratio = j.q / j.c
    # QCEW covers UI-covered federal civilians; CES includes some excluded agencies -> ~95-99%.
    assert ratio.between(0.93, 1.01).all(), ratio.describe()
    # Decline since Jan 2025: same direction, QCEW within 20% of CES (CES is SA and not yet
    # benchmarked for 2025; QCEW is the census count). Documented in DATA.md.
    dq = j.q.iloc[-1] - j.q.loc["2025-01-01"]
    dc = j.c.iloc[-1] - j.c.loc["2025-01-01"]
    assert dq < -150_000 and dc < -150_000
    assert abs(dq - dc) / abs(dc) < 0.20, (dq, dc)


def test_qcew_federal_state_correlates_with_ces(qm, ces):
    q = qm[(qm.series == "federal") & (qm.date == "2024-06-01")].copy()
    q["st"] = q.fips.str[:2]
    q = q.groupby("st").emp.sum()
    c = ces[(ces.geo != "US") & (ces.date == "2024-06-01")].set_index("geo").emp
    j = pd.concat([q, c], axis=1).dropna()
    assert np.corrcoef(j.iloc[:, 0], j.iloc[:, 1])[0, 1] > 0.99


def test_suppressed_cells_are_missing_not_zero():
    q = _need("qcew_county_quarter.parquet")
    s = q[q.suppressed]
    assert s.emp.isna().all()
    assert q.loc[q.series.isin(["total", "federal"]), "suppressed"].mean() < 0.01


def test_panel_keys_unique():
    p = _need("panel_county_month.parquet")
    assert not p.duplicated(["fips", "date"]).any()


def test_exposure_sane():
    e = _need("exposure.parquet")
    assert e.fips.is_unique
    assert e.fed_share24.between(0, 1).all()
    assert (e.fed_xusps_share24 <= e.fed_share24 + 1e-9).all()
    dc = e.set_index("fips").loc["11001"]
    assert 0.15 < dc.fed_share24 < 0.35
    # County federal employment sums to roughly national QCEW federal (~2.9M).
    assert 2.7e6 < e.emp_fed24.sum() < 3.1e6


def test_timeline_cited():
    t = pd.read_csv(PROCESSED.parent / "reference" / "workforce_actions.csv")
    assert t.source.str.startswith("http").all()


def test_timeline_all_verified():
    t = pd.read_csv(PROCESSED.parent / "reference" / "workforce_actions.csv")
    assert (t.verified == "yes").all(), t.loc[t.verified != "yes", "event"].tolist()


def test_agency_state_table():
    a = _need("agency_state_change.parquet")
    assert a.agency.nunique() == 17                       # 16 OPM agencies + QCEW defence
    assert "DEPARTMENT OF TREASURY" in set(a.agency)
    assert not a.agency.str.contains("HOMELAND|JUSTICE|ARMY|NAVY|AIR FORCE").any()
    assert a.state.isin(["DC", "TX", "CA"]).any() and (a.state.str.len() == 2).all()
    small = a.base < 50
    assert a.loc[small, "pct"].isna().all()


def test_stl_no_january_step():
    """STL adjustment of a trending series with a seasonal pattern leaves no January step."""
    import numpy as np
    from fcl.build.seasonal import deseason, deseason_stl
    dates = pd.date_range("2022-01-01", "2026-03-01", freq="MS")
    t = np.arange(len(dates))
    lvl = np.exp((5 + 0.002 * t + 0.03 * np.sin(2 * np.pi * dates.month / 12)))
    df = pd.DataFrame({"u": "a", "date": dates, "x": lvl})
    for f in (deseason, deseason_stl):
        adj = f(df, "u", "x", log=True).dropna()
        steps = adj.diff().dropna()
        jan = steps[df.loc[steps.index, "date"].dt.month == 1]
        assert (jan - steps.median()).abs().max() < 0.05, f.__name__


def test_metro_sum_missing_is_not_zero():
    """A metro-month with an unobserved member county must be missing, not a smaller total."""
    from fcl.models.synth_dc import metro_sum
    p = pd.DataFrame({"cbsa": ["1"] * 4, "cbsa_title": ["A"] * 4, "fips": ["a", "b", "a", "b"],
                      "date": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-02-01", "2024-02-01"]),
                      "emp": [100.0, 50.0, 100.0, np.nan]})
    m = metro_sum(p, ["emp"]).set_index("date").emp
    assert m.iloc[0] == 150 and np.isnan(m.iloc[1])


def test_bls_cache_rejects_mismatched_batch(tmp_path, monkeypatch):
    """A cached batch holding different series than requested is discarded, not silently reused."""
    import json
    import fcl.ingest.bls_api as B
    monkeypatch.setattr(B, "RAW", tmp_path)
    monkeypatch.setattr(B, "api_key", lambda: "x")
    f = tmp_path / "t" / "batch_2024_2024_00000.json"
    f.parent.mkdir()
    f.write_text(json.dumps({"Results": {"series": [{"seriesID": "OLD", "data": []}]}}))
    called = {}

    class R:
        def raise_for_status(self): ...
        def json(self): return {"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"seriesID": "NEW", "data": [
            {"year": "2024", "period": "M01", "value": "1", "footnotes": []}]}]}}

    monkeypatch.setattr(B.requests, "post", lambda *a, **k: called.setdefault("hit", R()))
    monkeypatch.setattr(B.time, "sleep", lambda *_: None)
    d = B.get_series(["NEW"], 2024, 2024, "t")
    assert called and list(d.series_id) == ["NEW"]
