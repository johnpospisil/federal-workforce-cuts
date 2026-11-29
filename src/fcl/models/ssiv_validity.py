"""P26: validity of the shift-share instruments used for the local multipliers (Table 2).

The shift-share (Bartik) instrument is B_c = sum_k Z_ck g_k, where Z_ck is county c's 2024 federal employment in
federal NAICS k (k = 19 agency-type industries excluding USPS, plus a residual) as pp of total employment, and
g_k is national federal employment growth in k, 2024Q4 to the latest QCEW quarter. The plain "share"
instrument is sum_k Z_ck, the same thing with every g_k = 1.

1. Rotemberg weights (Goldsmith-Pinkham, Sorkin & Swift 2020). beta_bartik = sum_k a_k beta_k, where beta_k is
   the just-identified IV estimate using Z_k alone and a_k = g_k Z_k'Mx / sum_j g_j Z_j'Mx (M partials out state
   FE). Large-a_k industries are where identification comes from, so their shares are what must be exogenous.
2. Shock-level view (Borusyak, Hull & Jaravel 2022). Shares are incomplete (they sum to the federal share, not
   1), so identification from the shocks alone needs the federal share as a control. We estimate that
   specification, its exact shock-level equivalent (K shocks, weights s_k), the effective number of shocks
   1/sum s_k^2, and Adao-Kolesar-Morales (2019) shock-clustered standard errors.
3. Balance: 2019-24 county characteristics regressed on each instrument (state FE, SEs clustered by state).
4. Pre-trend placebo: 2SLS of pre-period (2022-24 and 2019-24) job changes on the post-2025 federal change.
   A valid design gives ~0.
All unweighted, state FE, standard errors clustered by state unless stated.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS

from fcl.build.exposure import national_naics_growth
from fcl.ingest.qcew import FED_NAICS
from fcl.models.shift_share_iv import long_diff
from fcl.paths import PROCESSED

SHOCKS = [k for k in FED_NAICS if k != "491110"] + ["other"]
LABELS = {**{k: v for k, v in FED_NAICS.items()}, "other": "Other federal (unclassified)"}


# ----------------------------------------------------------------------------------------------- data
def shares_and_shocks() -> tuple[pd.DataFrame, pd.Series]:
    e = pd.read_parquet(PROCESSED / "exposure.parquet").set_index("fips")
    Z = pd.DataFrame({k: 100 * e[f"naics_{k}_share24"] if k != "other" else 100 * e.fed_other_share24
                      for k in SHOCKS}).fillna(0)
    g = national_naics_growth().reindex(SHOCKS)
    g["other"] = e.g_other.iloc[0]
    return Z, 100 * g          # shocks in % so Bartik = predicted change in pp of employment * 100


def pre_period() -> pd.DataFrame:
    """2019-24 county characteristics used for balance and placebo tests."""
    q = pd.read_parquet(PROCESSED / "qcew_county_quarter.parquet")
    a = q.groupby(["fips", "year", "series"]).emp.mean().unstack(["series", "year"])
    tot24 = a[("total", 2024)]
    out = pd.DataFrame(index=a.index)
    for s, nm in [("private", "priv"), ("total", "tot")]:
        for y0 in (2019, 2022):
            out[f"pre_d{nm}_{y0}"] = 100 * (a[(s, 2024)] - a[(s, y0)]) / tot24
    fx = (a["federal"] - a["federal_usps"].fillna(0))
    out["pre_dfed_2019"] = 100 * (fx[2024] - fx[2019]) / tot24
    la = pd.read_parquet(PROCESSED / "laus_county_month.parquet")
    la = la.assign(year=la.date.dt.year).groupby(["fips", "year"]).urate.mean().unstack()
    out["pre_durate_2019"] = la[2024] - la[2019]
    out["log_emp24"] = np.log(tot24)
    e = pd.read_parquet(PROCESSED / "exposure.parquet").set_index("fips")
    out = out.join((e[["mfg_share24", "contractor_share24"]] * 100).add_prefix("x_"))
    return out.replace([np.inf, -np.inf], np.nan)


def sample() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    d = long_diff()
    Z, g = shares_and_shocks()
    Z = Z.reindex(d.index).fillna(0)
    d["bartik"] = Z @ g / 100          # predicted federal change, pp of 2024 employment
    d["share"] = Z.sum(axis=1)        # = federal ex-USPS share (pp), up to NAICS rounding
    return d, Z, g


def demean(df: pd.DataFrame | pd.Series, groups: pd.Series) -> pd.DataFrame | pd.Series:
    return df - df.groupby(groups).transform("mean")


def _partial(df, d, extra: pd.DataFrame | None = None):
    """Residualise on state FE (and optional extra controls, themselves state-demeaned)."""
    r = demean(df, d.state_fips)
    if extra is not None:
        X = demean(extra, d.state_fips).to_numpy()
        R = r.to_numpy()
        coef = np.linalg.lstsq(X, R, rcond=None)[0]
        r = pd.DataFrame(R - X @ coef, index=df.index, columns=getattr(df, "columns", None)) \
            if R.ndim == 2 else pd.Series(R - X @ coef, index=df.index)
    return r


# ------------------------------------------------------------------------------------- 1. Rotemberg
def rotemberg(d, Z, g, y: str, inst: str = "bartik") -> pd.DataFrame:
    gk = g if inst == "bartik" else pd.Series(1.0, index=g.index)
    Zt = _partial(Z, d)
    x = _partial(d.dfed, d)
    yy = _partial(d[y], d)
    zx = Zt.T @ x
    zy = Zt.T @ yy
    num = gk * zx
    a = num / num.sum()
    beta_k = zy / zx.replace(0, np.nan)
    # Per-industry first-stage F (state FE, clustered by state) for the just-identified IVs.
    F = {}
    for k in Z.columns:
        if Z[k].abs().sum() == 0:
            F[k] = np.nan
            continue
        st = pd.get_dummies(d.state_fips, prefix="st", drop_first=True, dtype=float)
        ex = pd.concat([pd.Series(1.0, index=d.index, name="const"), st], axis=1)
        r = IV2SLS(d.dfed, pd.concat([ex, Z[[k]]], axis=1), None, None).fit(
            cov_type="clustered", clusters=d.state_fips.astype("category").cat.codes)
        F[k] = float((r.params[k] / r.std_errors[k]) ** 2)
    out = pd.DataFrame({"shock": Z.columns, "label": [LABELS[k] for k in Z.columns], "g": g.values,
                        "share_mean": Z.mean().values, "alpha": a.values, "beta_k": beta_k.values,
                        "F_k": [F[k] for k in Z.columns]})
    out["y"], out["inst"] = y, inst
    out["beta_total"] = float((a * beta_k.fillna(0)).sum())   # = the 2SLS estimate (decomposition check)
    return out


# --------------------------------------------------------------------------------- 2. Shock level
def iv_fit(d, y, inst, controls=()):
    st = pd.get_dummies(d.state_fips, prefix="st", drop_first=True, dtype=float)
    ex = pd.concat([pd.Series(1.0, index=d.index, name="const"), st, d[list(controls)]], axis=1)
    return IV2SLS(d[y], ex, d.dfed, d[[inst]]).fit(cov_type="clustered",
                                                   clusters=d.state_fips.astype("category").cat.codes)


def shock_level(d, Z, g, y: str) -> dict:
    """BHJ specification (Bartik with the federal share as control) plus shock-level equivalent and AKM SE."""
    r = iv_fit(d, y, "bartik", controls=("share",))
    fs = r.first_stage.diagnostics
    beta = float(r.params["dfed"])
    # Residualise on state FE + share (the controls), then aggregate to shocks.
    ctrl = d[["share"]]
    yt, xt = _partial(d[y], d, ctrl), _partial(d.dfed, d, ctrl)
    s_k = Z.sum()                                     # exposure weights
    ybar = (Z.T @ yt) / s_k.replace(0, np.nan)
    xbar = (Z.T @ xt) / s_k.replace(0, np.nan)
    sk = s_k / s_k.sum()
    ok = sk > 0
    # Shock-level IV with constant (BHJ: the share control at county level <-> intercept at shock level).
    gk, w = g[ok], sk[ok]
    gc = gk - np.average(gk, weights=w)
    beta_shock = float(np.sum(w * gc * ybar[ok]) / np.sum(w * gc * xbar[ok]))
    eps = ybar[ok] - np.average(ybar[ok], weights=w) - beta_shock * (xbar[ok] - np.average(xbar[ok], weights=w))
    den = np.sum(w * gc * xbar[ok])
    se_shock_hc = float(np.sqrt(np.sum((w * gc * eps) ** 2)) / abs(den))
    # AKM: county residuals aggregated through partialled shares, shocks treated as the random component.
    e_c = yt - beta * xt
    Zt = _partial(Z, d, ctrl)
    R = Zt.T @ e_c
    B_t = Zt @ (g - np.average(g[ok], weights=w))
    akm_se = float(np.sqrt(np.sum(((g - np.average(g[ok], weights=w)) * R) ** 2)) / abs(B_t @ xt))
    return {"y": y, "beta": beta, "se_state": float(r.std_errors["dfed"]), "first_stage_F": float(fs["f.stat"].iloc[0]),
            "beta_shock": beta_shock, "se_shock_hc": se_shock_hc, "se_akm": akm_se,
            "n_shocks": int(ok.sum()), "eff_shocks": float(1 / np.sum(w ** 2)), "max_weight": float(w.max()),
            "max_weight_shock": LABELS[w.idxmax()]}


# ------------------------------------------------------------------------------------ 3. Balance
def balance(d, pre: pd.DataFrame) -> pd.DataFrame:
    d = d.join(pre, how="left")
    d["bartik_resid"] = _partial(d.bartik, d, d[["share"]])
    rows = []
    for inst in ["share", "bartik", "bartik_resid"]:
        for c in pre.columns:
            s = d.dropna(subset=[c])
            ys = (s[c] - s[c].mean()) / s[c].std()
            xs = (s[inst] - s[inst].mean()) / s[inst].std()
            st = pd.get_dummies(s.state_fips, prefix="st", drop_first=True, dtype=float)
            ex = pd.concat([pd.Series(1.0, index=s.index, name="const"), st, xs.rename("inst")], axis=1)
            r = IV2SLS(ys, ex, None, None).fit(cov_type="clustered", clusters=s.state_fips.astype("category").cat.codes)
            rows.append({"inst": inst, "var": c, "coef_sd": float(r.params["inst"]), "se": float(r.std_errors["inst"]),
                         "n": int(r.nobs)})
    return pd.DataFrame(rows)


def shock_balance(d, Z, g, pre: pd.DataFrame) -> pd.DataFrame:
    """BHJ shock-level balance: exposure-weighted shock averages of pre-period characteristics vs g_k."""
    d = d.join(pre, how="left")
    s_k = Z.sum()
    w = s_k / s_k.sum()
    rows = []
    for c in pre.columns:
        v = d[c].fillna(d[c].mean())
        vbar = (Z.T @ v) / s_k
        gc = g - np.average(g, weights=w)
        vc = vbar - np.average(vbar, weights=w)
        b = np.sum(w * gc * vc) / np.sum(w * gc ** 2)
        e = vc - b * gc
        se = np.sqrt(np.sum((w * gc * e) ** 2)) / np.sum(w * gc ** 2)
        rows.append({"var": c, "coef": float(b), "se": float(se)})
    return pd.DataFrame(rows)


# -------------------------------------------------------------------------------------- 4. Placebo
def placebo(d, pre: pd.DataFrame) -> pd.DataFrame:
    d = d.join(pre, how="left")
    rows = []
    for y in ["pre_dpriv_2022", "pre_dtot_2022", "pre_dpriv_2019", "pre_dtot_2019"]:
        s = d.dropna(subset=[y]).copy()
        lo, hi = s[y].quantile([0.005, 0.995])
        s[y] = s[y].clip(lo, hi)            # same winsorisation as the post-period outcomes
        for inst, ctrl in [("share", ()), ("bartik", ()), ("bartik", ("share",))]:
            r = iv_fit(s, y, inst, ctrl)
            rows.append({"y": y, "inst": inst + (" | share" if ctrl else ""), "beta": float(r.params["dfed"]),
                         "se": float(r.std_errors["dfed"]), "n": int(r.nobs)})
    return pd.DataFrame(rows)


def anderson_rubin(d, y, inst, controls=(), grid=np.linspace(-4, 5, 901)) -> tuple[float, float]:
    """95% AR confidence set (robust to weak instruments): b0 such that the instrument does not predict y - b0*x."""
    st = pd.get_dummies(d.state_fips, prefix="st", drop_first=True, dtype=float)
    ex = pd.concat([pd.Series(1.0, index=d.index, name="const"), st, d[list(controls)], d[[inst]]], axis=1)
    cl = d.state_fips.astype("category").cat.codes
    keep = []
    for b0 in grid:
        r = IV2SLS(d[y] - b0 * d.dfed, ex, None, None).fit(cov_type="clustered", clusters=cl)
        if abs(r.params[inst] / r.std_errors[inst]) < 1.96:
            keep.append(b0)
    if not keep:
        return (np.nan, np.nan)
    lo, hi = min(keep), max(keep)
    # Unbounded if the set touches the grid edge.
    return (-np.inf if lo <= grid[0] else lo, np.inf if hi >= grid[-1] else hi)


def horizon_years(d) -> float:
    """Years between the 2024 baseline midpoint and the midpoint of the post window used in long_diff."""
    p = pd.read_parquet(PROCESSED / "panel_county_month.parquet", columns=["date", "chg_emp_total_pct_emp"])
    last = p.dropna(subset=["chg_emp_total_pct_emp"]).date.max()
    mid = pd.Timestamp("2025-10-01") + (last - pd.Timestamp("2025-10-01")) / 2
    return (mid - pd.Timestamp("2024-11-15")).days / 365.25


def trend_adjusted_iv(d, pre) -> pd.DataFrame:
    """Long difference net of each county's own 2022-24 trend, extrapolated over the post horizon."""
    h = horizon_years(d)
    s = d.join(pre[["pre_dpriv_2022", "pre_dtot_2022"]], how="left").dropna(subset=["pre_dpriv_2022", "pre_dtot_2022"])
    rows = []
    for y, pr in [("dpriv", "pre_dpriv_2022"), ("dtot", "pre_dtot_2022")]:
        lo, hi = s[pr].quantile([0.005, 0.995])
        s[f"{y}_ta"] = s[y] - (h / 2) * s[pr].clip(lo, hi)
        for inst in ["share", "bartik"]:
            r = iv_fit(s, f"{y}_ta", inst)
            rows.append({"y": y, "inst": inst, "beta": float(r.params["dfed"]), "se": float(r.std_errors["dfed"]),
                         "first_stage_F": float(r.first_stage.diagnostics["f.stat"].iloc[0]), "n": int(r.nobs),
                         "horizon_years": h})
    return pd.DataFrame(rows)


def main():
    d, Z, g = sample()
    pre = pre_period()
    rot = pd.concat([rotemberg(d, Z, g, y, inst) for y in ["dtot", "dpriv"] for inst in ["bartik", "share"]])
    rot.to_parquet(PROCESSED / "ssiv_rotemberg.parquet", index=False)
    sl = pd.DataFrame([shock_level(d, Z, g, y) for y in ["dtot", "dpriv"]])
    ar = {y: anderson_rubin(d, y, "bartik", ("share",)) for y in ["dtot", "dpriv"]}
    sl["ar_lo"], sl["ar_hi"] = sl.y.map(lambda y: ar[y][0]), sl.y.map(lambda y: ar[y][1])
    ar_share = {y: anderson_rubin(d, y, "share") for y in ["dtot", "dpriv"]}
    sl["ar_share_lo"], sl["ar_share_hi"] = sl.y.map(lambda y: ar_share[y][0]), sl.y.map(lambda y: ar_share[y][1])
    sl.to_parquet(PROCESSED / "ssiv_shock_level.parquet", index=False)
    bal = balance(d, pre)
    bal.to_parquet(PROCESSED / "ssiv_balance.parquet", index=False)
    sb = shock_balance(d, Z, g, pre)
    sb.to_parquet(PROCESSED / "ssiv_shock_balance.parquet", index=False)
    pl = placebo(d, pre)
    pl.to_parquet(PROCESSED / "ssiv_placebo.parquet", index=False)
    ta = trend_adjusted_iv(d, pre)
    ta.to_parquet(PROCESSED / "ssiv_trend_adjusted.parquet", index=False)

    pd.set_option("display.width", 220)
    for (y, inst), r in rot.groupby(["y", "inst"]):
        r = r.sort_values("alpha", key=abs, ascending=False)
        print(f"\n== Rotemberg {y} / {inst}: top-5 |alpha| share = {r.alpha.abs().head(5).sum() / r.alpha.abs().sum():.0%}; "
              f"negative-weight mass = {-r.alpha[r.alpha < 0].sum():.2f}")
        print(f"   sum a_k*beta_k = {r.beta_total.iloc[0]:.3f}")
        print(r.head(8)[["label", "g", "share_mean", "alpha", "beta_k", "F_k"]].round(3).to_string(index=False))
    print("\n== Shock-level (BHJ, Bartik with share control)\n", sl.round(3).to_string(index=False))
    bal["c"] = bal.coef_sd.round(3).astype(str) + np.where((bal.coef_sd / bal.se).abs() > 1.96, "*", "")
    print("\n== Balance (SD of characteristic per SD of instrument)\n",
          bal.pivot(index="var", columns="inst", values="c").to_string())
    print("\n== Shock-level balance\n", sb.round(3).to_string(index=False))
    print("\n== Trend-adjusted long difference\n", ta.round(3).to_string(index=False))
    print("\n== Placebo 2SLS: pre-period change on post-period federal change\n", pl.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
