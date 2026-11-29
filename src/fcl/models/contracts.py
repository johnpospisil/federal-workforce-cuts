"""P25: federal contract terminations and contractor dependence as treatments.

Do contract cuts add to the federal-employment effect? Every specification keeps the main federal exposure
(2024 federal ex-USPS share) and adds contract treatments, all as static county exposures interacted with
Jan-Sep 2025 and Oct 2025+ indicators (pre-2025 is the reference):

  T  terminations: FPDS E/F/N/X de-obligations >= $250k in 2025, $ per 2024 worker, winsorised at p99
     (alternative: 2025 minus 2024, "excess")
  O  net contract obligation change: (2025H2 + 2026H1) - 2024, $ per worker, winsorised p1/p99. Measured
     over the outcome window, so descriptive only.
  C  contractor dependence: 2024 private employment share in NAICS 5415/5416/5417
  x DC: T and C interacted with the Washington metro, where contractors are concentrated

Models (each in the four P22 specifications: unweighted/weighted x with/without treatment-specific trends):
  base     fed
  +T       fed + T
  +T+C     fed + T + C
  +DC      fed + T + C + T*DC + C*DC
  excess   fed + T_excess + C
  oblig    fed + O + C
Scales: fed per 10 pp; T per $100 terminated per worker; O per $1,000 per worker; C per 5 pp.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import pyfixest as pf

from fcl.models.event_study import EVENT, WEIGHTINGS, load_panel
from fcl.paths import PROCESSED

POST = "2025-10-01"
SCALES = {"fed": 10.0, "term": 100.0, "term_x": 100.0, "oblig": 1000.0, "contr": 5.0,
          "term_dc": 100.0, "contr_dc": 5.0}
LABELS = {"fed": "Federal share (per 10 pp)", "term": "Terminations (per $100/worker)",
          "term_x": "Excess terminations (per $100/worker)", "oblig": "Net obligation change (per $1k/worker)",
          "contr": "Contractor share (per 5 pp)", "term_dc": "Terminations x DC metro",
          "contr_dc": "Contractor share x DC metro"}
MODELS = {"base": ["fed"], "+T": ["fed", "term"], "+T+C": ["fed", "term", "contr"],
          "+DC": ["fed", "term", "contr", "term_dc", "contr_dc"], "excess": ["fed", "term_x", "contr"],
          "oblig": ["fed", "oblig", "contr"]}
OUTCOMES = {"chg_emp_contractor_pct_emp": "Contractor-industry jobs (% of county emp.)",
            "chg_emp_private_pct_emp": "Private jobs (% of county emp.)",
            "d_log_emp_total": "Total employment (%)", "d_urate": "Unemployment rate (pp)"}


def _wins(s: pd.Series, lo: float | None, hi: float) -> pd.Series:
    return s.clip(lower=s.quantile(lo) if lo is not None else None, upper=s.quantile(hi))


def exposures() -> pd.DataFrame:
    e = pd.read_parquet(PROCESSED / "exposure.parquet")
    x = pd.DataFrame({"fips": e.fips})
    x["X_fed"] = 100 * e.fed_xusps_share24                          # pp
    x["X_term"] = _wins(e.term_pw25.clip(lower=0), None, 0.99)       # $ per worker
    x["X_term_x"] = _wins(e.term_excess_pw, 0.01, 0.99)
    x["X_oblig"] = _wins(e.contract_chg_pw, 0.01, 0.99)
    x["X_contr"] = 100 * e.contractor_share24                       # pp
    dc = e.dc_metro.astype(float)
    x["X_term_dc"] = x.X_term * dc
    x["X_contr_dc"] = x.X_contr * dc
    return x


def panel() -> pd.DataFrame:
    return load_panel().merge(exposures(), on="fips")


def did_multi(p: pd.DataFrame, y: str, treats: list[str], weights: str | None, trend: bool) -> list[dict]:
    d = p.dropna(subset=[y]).copy()
    d = d[np.isfinite(d[y])]
    early = ((d.date >= EVENT) & (d.date < POST)).astype(float)
    post = (d.date >= POST).astype(float)
    rhs = []
    for t in treats:
        d[f"{t}_early"] = d[f"X_{t}"] * early
        d[f"{t}_post"] = d[f"X_{t}"] * post
        rhs += [f"{t}_early", f"{t}_post"]
        if trend:
            d[f"{t}_trend"] = d[f"X_{t}"] * d.rel / 12.0
            rhs.append(f"{t}_trend")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = pf.feols(f"{y} ~ {' + '.join(rhs)} | fips + state_month", data=d, vcov={"CRV1": "state_fips"},
                     weights=weights)
    tb = m.tidy()
    out = []
    for t in treats:
        k = SCALES[t]
        row = {"outcome": y, "treatment": t, "weighting": "weighted" if weights else "unweighted", "trend": trend,
               "nobs": m._N, "n_counties": d.fips.nunique()}
        for per in ("early", "post"):
            n = f"{t}_{per}"
            row[f"beta_{per}"] = k * tb.loc[n, "Estimate"] if n in tb.index else np.nan
            row[f"se_{per}"] = k * tb.loc[n, "Std. Error"] if n in tb.index else np.nan
        out.append(row)
    return out


def event_multi(p: pd.DataFrame, y: str, treats: list[str], ref: int = -1) -> pd.DataFrame:
    d = p.dropna(subset=[y]).copy()
    d = d[np.isfinite(d[y])]
    terms, cols = [], {}
    for k in sorted(d.rel.unique()):
        if k == ref:
            continue
        for t in treats:
            n = f"{t}_{'m' if k < 0 else 'p'}{abs(k)}"
            cols[n] = d[f"X_{t}"] * (d.rel == k)
            terms.append((t, k, n))
    d = pd.concat([d, pd.DataFrame(cols, index=d.index)], axis=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = pf.feols(f"{y} ~ {' + '.join(n for *_, n in terms)} | fips + state_month", data=d,
                     vcov={"CRV1": "state_fips"})
    tb = m.tidy()
    rows = [(t, k, SCALES[t] * tb.loc[n, "Estimate"], SCALES[t] * tb.loc[n, "Std. Error"])
            for t, k, n in terms if n in tb.index]
    rows += [(t, ref, 0.0, 0.0) for t in treats]
    r = pd.DataFrame(rows, columns=["treatment", "rel", "beta", "se"]).sort_values(["treatment", "rel"])
    r["lo"], r["hi"] = r.beta - 1.96 * r.se, r.beta + 1.96 * r.se
    r["date"] = [EVENT + pd.DateOffset(months=int(k)) for k in r.rel]
    r["outcome"] = y
    return r


def describe() -> pd.DataFrame:
    """Where the terminations landed: counts, dollars and overlap with federal and contractor exposure."""
    e = pd.read_parquet(PROCESSED / "exposure.parquet")
    t = pd.read_parquet(PROCESSED / "usaspending_large_deobligations.parquet")
    t = t[t.termination]
    rows = []
    for yr in ("2024", "2025"):
        s = t[t.period == yr]
        f = s.groupby("fips").amount.sum()
        dc = f[f.index.isin(e.fips[e.dc_metro])]
        rows.append({"year": yr, "n": len(s), "dollars_bn": -s.amount.sum() / 1e9, "counties": f.index.nunique(),
                     "dc_share": dc.sum() / f.sum(), "top10_share": f.nsmallest(10).sum() / f.sum(),
                     "dod_share": s[s.agency == "Department of Defense"].amount.sum() / s.amount.sum()})
    return pd.DataFrame(rows)


def contractor_index() -> pd.DataFrame:
    """Contractor-industry jobs (NSA), DC metro vs rest of US, 2024Q4 = 100. Balanced: counties observed every month."""
    p = pd.read_parquet(PROCESSED / "panel_county_month.parquet", columns=["fips", "date", "emp_contractor"])
    p = p[p.date <= p.dropna(subset=["emp_contractor"]).date.max()]
    full = p.groupby("fips").emp_contractor.transform(lambda s: s.notna().all())
    p = p[full]
    dc = pd.read_parquet(PROCESSED / "exposure.parquet", columns=["fips", "dc_metro"])
    p = p.merge(dc, on="fips")
    g = p.groupby(["date", "dc_metro"]).emp_contractor.sum().unstack().rename(columns={True: "dc", False: "rest"})
    base = g.loc["2024-10-01":"2024-12-01"].mean()
    out = (100 * g / base).reset_index()
    out.attrs["jobs_base"] = base.to_dict()
    return out


def main():
    p = panel()
    rows = []
    for wname, w in WEIGHTINGS.items():
        for trend in (False, True):
            for y in OUTCOMES:
                for mname, treats in MODELS.items():
                    rows += [dict(r, model=mname) for r in did_multi(p, y, treats, w, trend)]
    t = pd.DataFrame(rows)
    t.to_parquet(PROCESSED / "did_contracts.parquet", index=False)
    ev = pd.concat([event_multi(p, y, ["fed", "term", "contr"])
                    for y in ["chg_emp_contractor_pct_emp", "d_log_emp_total"]])
    ev.to_parquet(PROCESSED / "event_contracts.parquet", index=False)
    ci = contractor_index()
    ci.to_parquet(PROCESSED / "contractor_index.parquet", index=False)
    last = ci.iloc[-3:][["dc", "rest"]].mean()
    print(f"contractor-industry jobs, {ci.date.iloc[-3]:%b}-{ci.date.iloc[-1]:%b %Y} vs 2024Q4: "
          f"DC metro {last.dc - 100:+.1f}%, rest {last.rest - 100:+.1f}%; base jobs {ci.attrs['jobs_base']}")
    ds = describe()
    ds.to_parquet(PROCESSED / "terminations_summary.parquet", index=False)
    print(ds.round(3).to_string(index=False))

    t["cell"] = (t.beta_post.round(3).astype(str) + " (" + t.se_post.round(3).astype(str) + ")"
                 + np.where((t.beta_post / t.se_post).abs() > 1.96, "*", ""))
    pd.set_option("display.width", 250)
    for y in OUTCOMES:
        print(f"\n== {y}  (Oct 2025+)")
        print(t[t.outcome == y].pivot_table(index=["model", "treatment"], columns=["weighting", "trend"],
                                             values="cell", aggfunc="first").to_string())


if __name__ == "__main__":
    main()
