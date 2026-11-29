"""Robustness for the pooled DiD (exposure x post, county + state x month FE, state clusters)."""
import pandas as pd

from fcl.models.event_study import did, load_panel, run
from fcl.paths import PROCESSED

MAIN = ["chg_emp_fed_xusps_pct_emp", "chg_emp_private_pct_emp", "d_log_emp_total", "d_urate",
        "d_log_labor_force", "d_log_employed", "d_log_zhvi"]


def reporting_breaks(p: pd.DataFrame, threshold: float = 10.0) -> set[str]:
    """Counties whose seasonally adjusted total employment moves > threshold % in a single month: mostly QCEW
    reassignments of employers between counties, concentrated in January (P28)."""
    w = p.pivot_table(index="fips", columns="date", values="d_log_emp_total").sort_index(axis=1)
    return set(w.index[(w.diff(axis=1).abs() > threshold).any(axis=1)])


def main():
    p = load_panel()
    outcomes = [y for y in MAIN if y in p]
    p["exp23"] = 100 * p.fed_xusps_share23
    p["contract_chg_pw_k"] = p.contract_chg_pw / 1000
    p["contracts_pw24_k"] = p.contracts_pw24 / 1000
    p["term_excess_pw_k"] = p.term_excess_pw / 1000
    specs = {
        "Main": dict(),
        "Excl. DC metro": dict(data=p[~p.dc_metro]),
        "2023 exposure": dict(exp_col="exp23"),
        "+ tariff (mfg) & contract controls": dict(controls=["mfg_share24", "contract_chg_pw_k", "contracts_pw24_k"]),
        "+ contract terminations (2025 excess)": dict(controls=["term_excess_pw_k"]),
        **({"+ tariff exposure (Census duties)": dict(controls=["tariff_exp24"]),
            "+ tariff exposure & mfg share": dict(controls=["tariff_exp24", "mfg_share24"])}
           if "tariff_exp24" in p else {}),
        "Employment-weighted": dict(weights="emp_total24"),
        "Drop shutdown months": dict(data=p[~p.shutdown_month]),
        "Drop counties with reporting breaks": dict(data=p[~p.fips.isin(reporting_breaks(p))]),
        "Drop top 1% exposure": dict(data=p[p.exp < p.drop_duplicates("fips").exp.quantile(0.99)]),
    }
    rows = []
    for name, kw in specs.items():
        d = kw.pop("data", p)
        for y in outcomes:
            r = did(d, y, **kw)
            r["spec"] = name
            rows.append(r)
    # Placebo: pretend the event happened in Jan 2024, using only pre-2025 data (post = Jul-Dec 2024).
    pl = p[p.date < "2025-01-01"].copy()
    import fcl.models.event_study as es
    old = es.EVENT
    es.EVENT = pd.Timestamp("2024-01-01")
    try:
        for y in outcomes:
            r = did(pl, y, post_start="2024-07-01")
            r["spec"] = "Placebo event Jan 2024"
            rows.append(r)
    finally:
        es.EVENT = old
    t = pd.DataFrame(rows)
    t.to_parquet(PROCESSED / "robustness.parquet", index=False)
    piv = t.assign(cell=t.beta_post.round(3).astype(str) + " (" + t.se_post.round(3).astype(str) + ")")
    print(piv.pivot(index="spec", columns="outcome", values="cell").reindex(list(specs) + ["Placebo event Jan 2024"])
          .to_string())


if __name__ == "__main__":
    main()
