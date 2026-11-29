"""P27: DC synthetic control under alternative designs.

Variants (each with in-space placebo inference over its own donor pool):
  main          donors = metros with >= 700k jobs, fit on 2023-24 outcome path (as in synth_dc)
  covariates    also match 2024 contractor-industry share, manufacturing share and log employment
                (standardised; together weighted like the 24 pre-period months)
  donors_1m     donors = metros with >= 1M jobs
  no_fed_heavy  drop donors in the top quarter of federal (ex-USPS) employment share, which were also treated
  pre_2024      fit on 2024 only
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from fcl.models.synth_dc import DC, _matrix, metro_panel
from fcl.paths import PROCESSED

POST = "2025-10-01"
OUTCOMES = ["y_emp_total", "y_emp_private", "y_urate", "y_zhvi"]
COVS = ["contractor_share", "mfg_share", "log_emp"]


def metro_covariates() -> pd.DataFrame:
    e = pd.read_parquet(PROCESSED / "exposure.parquet")
    e = e[e.cbsa.notna()]
    w = e.emp_total24
    g = e.assign(cs=e.contractor_share24 * w, mf=e.mfg_share24 * e.emp_private24, fx=e.fed_xusps_share24 * w,
                 priv=e.emp_private24).groupby("cbsa")
    s = g[["cs", "mf", "fx", "emp_total24", "priv"]].sum()
    return pd.DataFrame({"contractor_share": s.cs / s.emp_total24, "mfg_share": s.mf / s.priv,
                         "fed_share": s.fx / s.emp_total24, "log_emp": np.log(s.emp_total24)})


def fit(y_pre, Y_pre, x_t=None, X_d=None, cov_weight=0.0):
    n = Y_pre.shape[1]

    def obj(w):
        f = np.mean((y_pre - Y_pre @ w) ** 2)
        if cov_weight:
            f += cov_weight * np.mean((x_t - X_d @ w) ** 2)
        return f

    r = minimize(obj, np.full(n, 1 / n), method="SLSQP", bounds=[(0, 1)] * n,
                 constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], options={"maxiter": 500})
    return r.x


def run(Y: pd.DataFrame, treated: str, pre_start: str, pre_end: str, cov: pd.DataFrame | None) -> dict:
    pre = (Y.index >= pre_start) & (Y.index <= pre_end)
    donors = [c for c in Y.columns if c != treated]
    x_t = X_d = None
    cw = 0.0
    if cov is not None:
        z = cov.loc[Y.columns]
        z = (z - z.loc[donors].mean()) / z.loc[donors].std()
        x_t, X_d = z.loc[treated].values, z.loc[donors].values.T
        # Covariates jointly weighted like the pre-period path: scale by the outcome's pre-period variance.
        cw = float(np.var(Y.loc[pre, treated].values)) or 1.0
    w = fit(Y.loc[pre, treated].values, Y.loc[pre, donors].values, x_t, X_d, cw)
    sc = Y[donors].values @ w
    gap = pd.Series(Y[treated].values - sc, index=Y.index)
    rm = lambda g: float(np.sqrt(np.mean(g ** 2)))
    fit_win = gap[pre]
    post = gap[gap.index >= POST]
    return {"w": pd.Series(w, index=donors), "gap": gap, "pre_rmspe": rm(fit_win),
            "ratio": rm(gap[gap.index > pre_end]) / max(rm(fit_win), 1e-9), "post_gap": float(post.mean())}


VARIANTS = {
    "main": dict(min_emp=700_000, pre_start="2023-01-01", covs=False, drop_fed_heavy=False),
    "covariates": dict(min_emp=700_000, pre_start="2023-01-01", covs=True, drop_fed_heavy=False),
    "donors_1m": dict(min_emp=1_000_000, pre_start="2023-01-01", covs=False, drop_fed_heavy=False),
    "no_fed_heavy": dict(min_emp=700_000, pre_start="2023-01-01", covs=False, drop_fed_heavy=True),
    "pre_2024": dict(min_emp=700_000, pre_start="2024-01-01", covs=False, drop_fed_heavy=False),
}
LABELS = {"main": "Main (donors >= 700k jobs, fit 2023-24)", "covariates": "+ match industry mix and size",
          "donors_1m": "Donors >= 1M jobs", "no_fed_heavy": "Drop federally heavy donors",
          "pre_2024": "Fit on 2024 only"}


def main():
    m = metro_panel()
    size = m[m.date.dt.year == 2024].groupby("cbsa").emp_total.mean()
    cov = metro_covariates()
    titles = m.drop_duplicates("cbsa").set_index("cbsa").cbsa_title
    rows = []
    for vname, v in VARIANTS.items():
        keep = set(size[size >= v["min_emp"]].index)
        if v["drop_fed_heavy"]:
            fs = cov.fed_share.reindex(list(keep - {DC}))
            keep -= set(fs[fs >= fs.quantile(0.75)].index)
        keep.add(DC)
        mm = m[m.cbsa.isin(keep)]
        for o in OUTCOMES:
            Y = _matrix(mm, o)
            c = cov[COVS] if v["covs"] else None
            r = run(Y, DC, v["pre_start"], "2024-12-01", c)
            ratios = [run(Y, t, v["pre_start"], "2024-12-01", c)["ratio"] for t in Y.columns if t != DC]
            p = (1 + sum(x >= r["ratio"] for x in ratios)) / (1 + len(ratios))
            top = r["w"][r["w"] > 0.05].sort_values(ascending=False)
            rows.append({"variant": vname, "outcome": o, "post_gap": r["post_gap"], "pre_rmspe": r["pre_rmspe"],
                         "placebo_p": p, "n_donors": len(Y.columns) - 1,
                         "donors": "; ".join(f"{titles[k].split(',')[0].split('-')[0]} {x:.2f}" for k, x in top.items())})
    t = pd.DataFrame(rows)
    t.to_parquet(PROCESSED / "synth_variants.parquet", index=False)
    pd.set_option("display.width", 220, "display.max_colwidth", 70)
    print(t.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
