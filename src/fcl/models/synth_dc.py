"""Synthetic control for the Washington DC metro (CBSA 47900) vs other large metros.

Outcome paths are metro-level, seasonally adjusted and relative to 2024Q4 (build/seasonal.py):
  employment (QCEW total & private, % ), unemployment rate (LAUS, pp, if available),
  home values (county ZHVI weighted by 2024 employment, %).
Weights: non-negative, sum to one, minimise pre-period (2023-01..2024-12) MSE.
Inference: in-space placebos (each donor treated in turn); p-value = rank of post/pre RMSPE ratio.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from fcl.build.seasonal import deseason
from fcl.paths import PROCESSED

DC = "47900"
PRE_END = "2024-12-01"
MIN_EMP = 700_000  # donor pool: metros with >= 700k covered jobs in 2024 (~40 metros)


def metro_sum(p: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Sum county values to metro x month. Missing is not zero: a metro-month is NaN unless every county that
    belongs to the metro (in the panel) is observed, so a suppressed county cannot create a fake drop."""
    n_members = p.groupby("cbsa").fips.nunique()
    g = p.groupby(["cbsa", "cbsa_title", "date"])
    out = {}
    for c in cols:
        tot = g[c].sum(min_count=1)
        cnt = g[c].count()
        full = cnt.values == n_members.reindex(cnt.index.get_level_values("cbsa")).values
        out[c] = tot.where(full)
    return pd.concat(out, axis=1).reset_index()


def metro_panel() -> pd.DataFrame:
    p = pd.read_parquet(PROCESSED / "panel_county_month.parquet")
    cb = pd.read_parquet(PROCESSED / "geo_cbsa.parquet")
    cb = cb[cb.cbsa_type.str.startswith("Metropolitan")]
    p = p.merge(cb[["fips", "cbsa", "cbsa_title"]], on="fips")
    agg = {"emp_total": "sum", "emp_private": "sum", "emp_fed_xusps": "sum"}
    if "labor_force" in p:
        agg.update(labor_force="sum", unemployed="sum")
    p["w_zhvi"] = p.zhvi * p.emp_total_b
    p["w"] = p.emp_total_b.where(p.zhvi.notna())
    agg.update(w_zhvi="sum", w="sum")
    m = metro_sum(p, list(agg))
    m["zhvi"] = m.w_zhvi / m.w
    if "labor_force" in m:
        m["urate"] = 100 * m.unemployed / m.labor_force
    m = m.sort_values(["cbsa", "date"]).reset_index(drop=True)
    for c, log in [("emp_total", True), ("emp_private", True), ("zhvi", True), ("urate", False)]:
        if c in m:
            m[f"y_{c}"] = deseason(m, "cbsa", c, log=log)
    size = m[m.date.dt.year == 2024].groupby("cbsa").emp_total.mean()
    big = size[size >= MIN_EMP].index
    return m[m.cbsa.isin(big)]


def fit_weights(y_pre_t: np.ndarray, Y_pre_d: np.ndarray) -> np.ndarray:
    n = Y_pre_d.shape[1]
    obj = lambda w: np.mean((y_pre_t - Y_pre_d @ w) ** 2)
    res = minimize(obj, np.full(n, 1 / n), method="SLSQP", bounds=[(0, 1)] * n,
                   constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], options={"maxiter": 500})
    return res.x


def _matrix(m: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """Dates where the DC metro is observed, then metros complete on those dates."""
    Y = m.pivot(index="date", columns="cbsa", values=outcome)
    Y = Y[Y[DC].notna()] if DC in Y else Y.dropna(how="all")
    return Y.dropna(axis=1)


def synth(m: pd.DataFrame, outcome: str, treated: str = DC) -> dict:
    Y = _matrix(m, outcome)
    if treated not in Y:
        raise ValueError(f"{treated} missing for {outcome}")
    pre = Y.index <= PRE_END
    donors = [c for c in Y.columns if c != treated]
    w = fit_weights(Y.loc[pre, treated].values, Y.loc[pre, donors].values)
    sc = Y[donors].values @ w
    gap = Y[treated].values - sc
    rmspe = lambda g: np.sqrt(np.mean(g ** 2))
    ratio = rmspe(gap[~pre]) / max(rmspe(gap[pre]), 1e-9)
    return {"Y": Y, "w": pd.Series(w, index=donors), "synthetic": pd.Series(sc, index=Y.index),
            "gap": pd.Series(gap, index=Y.index), "ratio": ratio, "pre_rmspe": rmspe(gap[pre])}


def placebo(m: pd.DataFrame, outcome: str) -> pd.DataFrame:
    Y = _matrix(m, outcome)
    rows = []
    for c in Y.columns:
        r = synth(m, outcome, treated=c)
        rows.append({"cbsa": c, "ratio": r["ratio"], "pre_rmspe": r["pre_rmspe"],
                     "post_gap": r["gap"][r["gap"].index > PRE_END].mean()})
        rows[-1]["gaps"] = r["gap"]
    return pd.DataFrame(rows)


def main():
    m = metro_panel()
    titles = m.drop_duplicates("cbsa").set_index("cbsa").cbsa_title
    out_paths, summary, gaps = [], [], []
    for outcome in [c for c in ["y_emp_total", "y_emp_private", "y_urate", "y_zhvi"] if c in m]:
        r = synth(m, outcome)
        pl = placebo(m, outcome)
        rank = (pl.ratio >= pl.set_index("cbsa").loc[DC, "ratio"]).sum()
        p = rank / len(pl)
        top = r["w"][r["w"] > 0.02].sort_values(ascending=False)
        summary.append({"outcome": outcome, "post_gap_mean": r["gap"][r["gap"].index >= "2025-10-01"].mean(),
                        "pre_rmspe": r["pre_rmspe"], "placebo_p": p, "n_metros": len(pl),
                        "donors": "; ".join(f"{titles[c].split(',')[0]} {v:.2f}" for c, v in top.items())})
        out_paths.append(pd.DataFrame({"date": r["Y"].index, "dc": r["Y"][DC].values,
                                       "synthetic": r["synthetic"].values, "outcome": outcome}))
        for _, row in pl.iterrows():
            g = row.gaps
            gaps.append(pd.DataFrame({"date": g.index, "gap": g.values, "cbsa": row.cbsa, "outcome": outcome,
                                      "pre_rmspe": row.pre_rmspe}))
    pd.concat(out_paths).to_parquet(PROCESSED / "synth_dc_paths.parquet", index=False)
    pd.concat(gaps).to_parquet(PROCESSED / "synth_placebo_gaps.parquet", index=False)
    s = pd.DataFrame(summary)
    s.to_parquet(PROCESSED / "synth_dc_summary.parquet", index=False)
    pd.set_option("display.max_colwidth", 120)
    print(s.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
