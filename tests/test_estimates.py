"""Pinned headline estimates: fail loudly if a code or data change moves them materially."""
import pandas as pd
import pytest

from fcl.paths import PROCESSED


def _load(name):
    p = PROCESSED / name
    if not p.exists():
        pytest.skip(f"{name} not built")
    return pd.read_parquet(p)


def test_first_stage_and_total_employment():
    d = _load("did_main.parquet")
    d = d[(d.weighting == "unweighted") & (~d.trend)].set_index("outcome")
    fed = d.loc["chg_emp_fed_xusps_pct_emp"]
    tot = d.loc["d_log_emp_total"]
    assert -0.9 < fed.beta_post < -0.5 and abs(fed.beta_post / fed.se_post) > 3
    assert -1.3 < tot.beta_post < -0.6 and abs(tot.beta_post / tot.se_post) > 1.96


def test_no_pre_trend_in_total_employment_placebo():
    r = _load("robustness.parquet")
    pl = r[(r.spec == "Placebo event Jan 2024") & (r.outcome == "d_log_emp_total")].iloc[0]
    assert abs(pl.beta_post / pl.se_post) < 1.96


def test_total_multiplier_near_one():
    iv = _load("iv_results.parquet")
    r = iv[(iv.y == "dtot") & (iv.inst == "share") & (iv.controls == "none") & (iv.weights == "none")].iloc[0]
    assert 0.7 < r.beta < 1.6 and r.first_stage_F > 10


def test_long_diff_keeps_most_exposed_counties():
    d = _load("long_diff.parquet")
    for fips in ["11001", "18101", "51099"]:  # DC, Martin IN, King George VA
        assert fips in d.index


def test_both_weightings_reported():
    d = _load("did_main.parquet")
    assert set(d.weighting) == {"unweighted", "weighted"}
    # Total employment effect survives every weighting x trend specification.
    t = d[d.outcome == "d_log_emp_total"]
    assert len(t) == 4 and (t.beta_post < 0).all() and ((t.beta_post / t.se_post).abs() > 1.96).all()


def test_defence_exposure_total_employment_robust():
    t = _load("did_by_type.parquet")
    d = t[(t.outcome == "d_log_emp_total") & (t.group == "defence")]
    assert len(d) == 4 and (d.beta_post < 0).all() and ((d.beta_post / d.se_post).abs() > 1.96).all()


def test_agency_types_partition_federal_exposure():
    e = _load("exposure.parquet")
    s = e[["exp_defence24", "exp_health24", "exp_civilian24"]].sum(axis=1)
    assert (s - e.fed_xusps_share24).abs().max() < 1e-9


def test_contract_measures_do_not_absorb_federal_effect():
    """P25: adding terminations and contractor share leaves the federal total-employment effect negative and
    significant in all four specifications."""
    t = _load("did_contracts.parquet")
    f = t[(t.outcome == "d_log_emp_total") & (t.model == "+DC") & (t.treatment == "fed")]
    assert len(f) == 4 and (f.beta_post < 0).all() and ((f.beta_post / f.se_post).abs() > 1.96).all()


def test_contractor_index_balanced():
    c = _load("contractor_index.parquet")
    base = c[(c.date >= "2024-10-01") & (c.date <= "2024-12-01")][["dc", "rest"]].mean()
    assert ((base - 100).abs() < 1e-9).all() and c[["dc", "rest"]].notna().all().all()


def test_rotemberg_decomposition_reproduces_2sls():
    """P26: sum_k alpha_k beta_k equals the 2SLS estimate; weights sum to one."""
    from fcl.models.ssiv_validity import iv_fit, sample
    r = _load("ssiv_rotemberg.parquet")
    d, _, _ = sample()
    for (y, inst), g in r.groupby(["y", "inst"]):
        assert abs(g.alpha.sum() - 1) < 1e-9
        assert abs(g.beta_total.iloc[0] - float(iv_fit(d, y, inst).params["dfed"])) < 1e-6


def test_shock_level_equivalence():
    """BHJ: the shock-level IV reproduces the county-level estimate with the federal share as control."""
    s = _load("ssiv_shock_level.parquet")
    assert ((s.beta - s.beta_shock).abs() < 1e-6).all()


def test_bartik_excludes_usps():
    """The ex-USPS Bartik must not move with USPS shares: rebuild from non-USPS shares and compare."""
    from fcl.models.ssiv_validity import shares_and_shocks
    e = _load("exposure.parquet").set_index("fips")
    Z, g = shares_and_shocks()
    assert "491110" not in Z.columns
    assert ((Z @ g / 100 - 100 * e.bartik_fed.reindex(Z.index) / 100).abs().max()) < 1e-6


def test_synth_main_variant_matches_synth_dc():
    v = _load("synth_variants.parquet")
    m = _load("synth_dc_summary.parquet").set_index("outcome")
    x = v[v.variant == "main"].set_index("outcome")
    for o in x.index:
        assert abs(x.loc[o, "post_gap"] - m.loc[o, "post_gap_mean"]) < 1e-3


def test_stl_cross_check_keeps_total_employment_result():
    """P27: total-employment effect negative and significant in all four specs under STL as well."""
    s = _load("seasonal_check.parquet")
    t = s[(s.method == "STL") & (s.outcome == "d_log_emp_total")]
    assert len(t) == 4 and (t.beta_post < 0).all() and ((t.beta_post / t.se_post).abs() > 1.96).all()


def test_tariff_control_leaves_total_employment_effect():
    r = _load("robustness.parquet")
    t = r[(r.spec == "+ tariff exposure (Census duties)") & (r.outcome == "d_log_emp_total")]
    if t.empty:
        pytest.skip("tariff exposure not built (no CENSUS_API_KEY)")
    assert t.beta_post.iloc[0] < 0 and abs(t.beta_post.iloc[0] / t.se_post.iloc[0]) > 1.96


def test_reporting_breaks_do_not_drive_total_employment():
    r = _load("robustness.parquet")
    t = r[(r.spec == "Drop counties with reporting breaks") & (r.outcome == "d_log_emp_total")]
    assert len(t) == 1 and t.beta_post.iloc[0] < 0 and abs(t.beta_post.iloc[0] / t.se_post.iloc[0]) > 1.96


def test_pinned_new_estimates():
    """Pins P25-P27 headline numbers so silent changes are caught (tolerances ~ 1/4 SE)."""
    c = _load("did_contracts.parquet")
    f = c[(c.outcome == "d_log_emp_total") & (c.model == "+DC") & (c.treatment == "fed") &
          (c.weighting == "unweighted") & (~c.trend)].beta_post.iloc[0]
    assert abs(f - (-1.026)) < 0.08
    s = _load("ssiv_trend_adjusted.parquet").set_index(["y", "inst"])
    assert abs(s.loc[("dtot", "share"), "beta"] - 0.762) < 0.07
    v = _load("synth_variants.parquet").set_index(["variant", "outcome"])
    assert abs(v.loc[("no_fed_heavy", "y_emp_total"), "post_gap"] - (-2.985)) < 0.2
