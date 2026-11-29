"""Write report/_results.md (tables + key numbers) from model outputs so the report never hand-copies numbers."""
import pandas as pd

from fcl.paths import PROCESSED, ROOT

NAMES = {
    "chg_emp_fed_xusps_pct_emp": "Federal jobs ex-USPS (pp of 2024 employment)",
    "chg_emp_private_pct_emp": "Private jobs (pp of 2024 employment)",
    "d_log_emp_total": "Total employment (%)",
    "d_log_emp_private": "Private employment (%)",
    "d_log_emp_fed_xusps": "Federal employment ex-USPS (%)",
    "d_urate": "Unemployment rate (pp)",
    "d_log_labor_force": "Labour force (%)",
    "d_log_employed": "Resident employment, LAUS (%)",
    "d_log_zhvi": "Home values (%)",
    "d_log_active_listings": "Active listings (%)",
}


def cell(b, s):
    stars = "***" if abs(b / s) > 2.576 else "**" if abs(b / s) > 1.96 else "*" if abs(b / s) > 1.645 else ""
    return f"{b:+.2f}{stars} ({s:.2f})"


def main():
    out = []
    d = pd.read_parquet(PROCESSED / "did_main.parquet")
    specs = [("unweighted", False), ("unweighted", True), ("weighted", False), ("weighted", True)]
    out.append("### Table 1. Pooled difference-in-differences, Oct 2025 onward, per 10 pp of 2024 federal employment share\n")
    out.append("| Outcome | Typical county | Typical county, trend-adjusted | Typical worker | Typical worker, trend-adjusted |\n"
               "|---|---|---|---|---|")
    for o in dict.fromkeys(d.outcome):
        g = d[d.outcome == o].set_index(["weighting", "trend"])
        out.append(f"| {NAMES.get(o, o)} | " + " | ".join(cell(g.loc[k, 'beta_post'], g.loc[k, 'se_post'])
                                                          if k in g.index else "–" for k in specs) + " |")
    out.append("\n*Typical county*: each county weighted equally. *Typical worker*: weighted by 2024 employment. "
               "*Trend-adjusted*: adds exposure × linear month trend estimated from the pre-period, so estimates "
               "measure departures from pre-existing trends. County and state × month fixed effects; standard errors "
               "clustered by state. \\* p<0.10, \\*\\* p<0.05, \\*\\*\\* p<0.01. Jan–Sep 2025 coefficients are "
               "estimated separately (in `did_main.parquet`).\n")

    iv = pd.read_parquet(PROCESSED / "iv_results.parquet")
    out.append("### Table 2. Local multipliers (long differences, Oct 2025 – latest vs 2024Q4)\n")
    out.append("| Outcome | Estimator | Instrument | Controls / sample | Weights | Estimate (SE) | First-stage F | N |\n"
               "|---|---|---|---|---|---|---|---|")
    for r in iv.itertuples():
        est = "OLS" if r.inst == "OLS" else "2SLS"
        inst = {"share": "2024 federal share", "bartik_fed": "Shift-share (agency mix)", "OLS": "–"}[r.inst]
        y = {"dpriv": "Private jobs", "dtot": "Total jobs"}[r.y]
        f = "–" if pd.isna(r.first_stage_F) else f"{r.first_stage_F:.0f}"
        w = "2024 employment" if r.weights != "none" else "none"
        out.append(f"| {y} | {est} | {inst} | {r.controls} | {w} | {cell(r.beta, r.se)} | {f} | {r.n:,} |")
    ta = pd.read_parquet(PROCESSED / "ssiv_trend_adjusted.parquet")
    for r in ta.itertuples():
        y = {"dpriv": "Private jobs", "dtot": "Total jobs"}[r.y]
        inst = {"share": "2024 federal share", "bartik": "Shift-share (agency mix)"}[r.inst]
        out.append(f"| {y} | 2SLS | {inst} | net of own 2022-24 trend | none | {cell(r.beta, r.se)} | "
                   f"{r.first_stage_F:.0f} | {r.n:,} |")
    sl = pd.read_parquet(PROCESSED / "ssiv_shock_level.parquet")
    for r in sl.itertuples():
        y = {"dpriv": "Private jobs", "dtot": "Total jobs"}[r.y]
        out.append(f"| {y} | 2SLS | Shift-share, federal share as control | agency-mix variation only | none | "
                   f"{cell(r.beta, r.se_state)}; shock-level SE {r.se_akm:.2f} | {r.first_stage_F:.0f} | – |")
    out.append("\nEstimate = jobs changed per federal job changed. State fixed effects; SEs clustered by state. "
               "'Net of own 2022-24 trend' subtracts each county's 2022-24 job change, scaled to the post-period "
               "horizon. The last two rows identify the multiplier only from differences in national cuts across "
               "agency types (Borusyak, Hull & Jaravel 2022); shock-level SE follows Adão, Kolesár & Morales (2019).\n")

    rot = pd.read_parquet(PROCESSED / "ssiv_rotemberg.parquet")
    bal = pd.read_parquet(PROCESSED / "ssiv_balance.parquet")
    pl = pd.read_parquet(PROCESSED / "ssiv_placebo.parquet")
    out.append("\n### Table 2b. Shift-share instrument checks\n")
    out.append("| Check | Federal share | Shift-share (agency mix) | Shift-share, federal share as control |\n|---|---|---|---|")
    def top3(inst):
        r = rot[(rot.y == "dtot") & (rot.inst == inst)].nlargest(3, "alpha")
        return "; ".join(f"{k} {a:.0%}" for k, a in zip(r.shock, r.alpha))
    out.append(f"| Largest Rotemberg weights (NAICS) | {top3('share')} | {top3('bartik')} | – |")
    sr = sl.set_index("y")
    out.append(f"| First-stage F | {iv[(iv.inst == 'share') & (iv.controls == 'none') & (iv.weights == 'none')].first_stage_F.iloc[0]:.0f} | "
               f"{iv[(iv.inst == 'bartik_fed') & (iv.controls == 'none') & (iv.weights == 'none')].first_stage_F.iloc[0]:.0f} | "
               f"{sr.loc['dtot', 'first_stage_F']:.1f} (effective shocks {sr.loc['dtot', 'eff_shocks']:.1f} of {sr.loc['dtot', 'n_shocks']}) |")
    fmt_ci = lambda lo, hi: f"[{lo:.2f}, {hi:.2f}]"
    out.append(f"| Weak-IV-robust 95% CI, total jobs (Anderson-Rubin) | {fmt_ci(sr.loc['dtot', 'ar_share_lo'], sr.loc['dtot', 'ar_share_hi'])} | – | "
               f"{fmt_ci(sr.loc['dtot', 'ar_lo'], sr.loc['dtot', 'ar_hi'])} |")
    out.append(f"| Weak-IV-robust 95% CI, private jobs (Anderson-Rubin) | {fmt_ci(sr.loc['dpriv', 'ar_share_lo'], sr.loc['dpriv', 'ar_share_hi'])} | – | "
               f"{fmt_ci(sr.loc['dpriv', 'ar_lo'], sr.loc['dpriv', 'ar_hi'])} |")
    bnames = {"pre_dpriv_2019": "Balance: private job change 2019-24", "pre_dtot_2019": "Balance: total job change 2019-24",
              "pre_dfed_2019": "Balance: federal job change 2019-24", "pre_durate_2019": "Balance: unemployment change 2019-24",
              "x_contractor_share24": "Balance: contractor-industry share", "x_mfg_share24": "Balance: manufacturing share"}
    for v, nm in bnames.items():
        c = [cell(*bal[(bal.inst == i) & (bal["var"] == v)][["coef_sd", "se"]].iloc[0]) for i in ["share", "bartik", "bartik_resid"]]
        out.append(f"| {nm} (SD per SD) | " + " | ".join(c) + " |")
    for y, nm in [("pre_dpriv_2022", "Placebo: private job change 2022-24"), ("pre_dtot_2022", "Placebo: total job change 2022-24")]:
        c = [cell(*pl[(pl.y == y) & (pl.inst == i)][["beta", "se"]].iloc[0]) for i in ["share", "bartik", "bartik | share"]]
        out.append(f"| {nm} (2SLS on post-2025 federal change) | " + " | ".join(c) + " |")
    out.append("\nBalance rows: within-state regression of the standardised characteristic on the standardised instrument "
               "(third column: instrument residualised on the federal share). Placebo rows should be zero under a valid "
               "design.\n")

    rb = pd.read_parquet(PROCESSED / "robustness.parquet")
    outs = list(dict.fromkeys(rb.outcome))
    out.append("### Table 3. Robustness: Oct 2025+ coefficient per 10 pp exposure\n")
    out.append("| Specification | " + " | ".join(NAMES.get(o, o) for o in outs) + " |")
    out.append("|---|" + "---|" * len(outs))
    for spec, g in rb.groupby("spec", sort=False):
        g = g.set_index("outcome")
        out.append(f"| {spec} | " + " | ".join(cell(g.loc[o, 'beta_post'], g.loc[o, 'se_post']) if o in g.index
                                               else "–" for o in outs) + " |")

    s = pd.read_parquet(PROCESSED / "synth_dc_summary.parquet")
    nm = {"y_emp_total": "Total employment (%)", "y_emp_private": "Private employment (%)",
          "y_urate": "Unemployment rate (pp)", "y_zhvi": "Home values (%)"}
    out.append("\n### Table 4. Washington DC metro synthetic control\n")
    out.append("| Outcome | DC minus synthetic, Oct 2025+ | Placebo p-value | Main donors (weight) |\n|---|---|---|---|")
    for r in s.itertuples():
        out.append(f"| {nm[r.outcome]} | {r.post_gap_mean:+.2f} | {r.placebo_p:.2f} (of {r.n_metros} metros) | "
                   + "; ".join(d for d in r.donors.split("; ") if float(d.rsplit(" ", 1)[1]) >= 0.05) + " |")

    sv = pd.read_parquet(PROCESSED / "synth_variants.parquet")
    from fcl.models.synth_variants import LABELS as SVL
    out.append("\n### Table 4b. DC synthetic control under alternative designs (DC minus synthetic, Oct 2025+; placebo p)\n")
    souts = [o for o in ["y_emp_total", "y_emp_private", "y_urate", "y_zhvi"] if o in set(sv.outcome)]
    out.append("| Design | Donors | " + " | ".join(nm[o] for o in souts) + " |\n|---|---|" + "---|" * len(souts))
    for v in dict.fromkeys(sv.variant):
        x = sv[sv.variant == v].set_index("outcome")
        cells = [f"{x.loc[o, 'post_gap']:+.2f} (p={x.loc[o, 'placebo_p']:.2f}; pre-fit {x.loc[o, 'pre_rmspe']:.2f})"
                 for o in souts]
        out.append(f"| {SVL[v]} | {x.n_donors.iloc[0]} | " + " | ".join(cells) + " |")
    out.append("\nPre-fit = root mean squared DC-minus-synthetic gap over the fitting window. Federally heavy donors = "
               "top quarter of donor metros by 2024 federal ex-USPS employment share.\n")

    sc = pd.read_parquet(PROCESSED / "seasonal_check.parquet")
    out.append("\n### Table 8. Seasonal-adjustment cross-check: main method vs STL, Oct 2025 onward, per 10 pp\n")
    out.append("| Outcome | Method | Typical county | Typical county, trend-adj. | Typical worker | "
               "Typical worker, trend-adj. |\n|---|---|---|---|---|---|")
    for o in dict.fromkeys(sc.outcome):
        for meth in ["Main", "STL"]:
            x = sc[(sc.outcome == o) & (sc.method == meth)].set_index(["weighting", "trend"])
            cells = [cell(x.loc[k, "beta_post"], x.loc[k, "se_post"]) for k in
                     [("unweighted", False), ("unweighted", True), ("weighted", False), ("weighted", True)]]
            out.append(f"| {NAMES.get(o, o)} | {'Month effects + trend, 2023-24' if meth == 'Main' else 'STL, 2022 onward'} | "
                       + " | ".join(cells) + " |")
    out.append("\nSTL (robust, period 12) is fitted per county on the whole series, including post-2025 months.\n")

    bt = pd.read_parquet(PROCESSED / "did_by_type.parquet")
    nt = pd.read_parquet(PROCESSED / "national_change_by_type.parquet").set_index("group")
    tl = {"defence": "Defence", "health": "Health (mostly VA)", "civilian": "Civilian agencies"}
    out.append("\n### Table 6. Effects by type of federal job, Oct 2025 onward, per 10 pp of that type's 2024 employment share\n")
    out.append("| Outcome | Agency type (national change) | Typical county | Typical county, trend-adj. | Typical worker | "
               "Typical worker, trend-adj. |\n|---|---|---|---|---|---|")
    for o in dict.fromkeys(bt.outcome):
        for g in ["defence", "health", "civilian"]:
            x = bt[(bt.outcome == o) & (bt.group == g)].set_index(["weighting", "trend"])
            cells = [cell(x.loc[k, "beta_post"], x.loc[k, "se_post"]) for k in
                     [("unweighted", False), ("unweighted", True), ("weighted", False), ("weighted", True)]]
            out.append(f"| {NAMES.get(o, o)} | {tl[g]} ({nt.loc[g, 'pct']:+.0f}%) | " + " | ".join(cells) + " |")
    out.append("\nAll three exposures enter one regression. Defence = NAICS 928, 336, 455, 445, 713, 624, 611, 5413; "
               "health = 622, 621; civilian = remainder of federal ex-USPS. National change = 2024Q4 to 2026Q1 (QCEW).\n")

    ct = pd.read_parquet(PROCESSED / "did_contracts.parquet")
    ts = pd.read_parquet(PROCESSED / "terminations_summary.parquet").set_index("year")
    rows = [("base", "fed", "Federal share, alone (per 10 pp)"),
            ("+DC", "fed", "Federal share, with contract measures (per 10 pp)"),
            ("+DC", "term", "2025 terminations (per $100/worker)"),
            ("excess", "term_x", "Terminations above 2024 (per $100/worker)"),
            ("oblig", "oblig", "Net obligation change (per $1k/worker)"),
            ("+DC", "contr", "Contractor-industry share (per 5 pp)"),
            ("+DC", "term_dc", "Terminations x DC metro"),
            ("+DC", "contr_dc", "Contractor share x DC metro")]
    out.append("\n### Table 7. Contract terminations and contractor dependence, Oct 2025 onward\n")
    out.append("| Outcome | Treatment | Typical county | Typical county, trend-adj. | Typical worker | "
               "Typical worker, trend-adj. |\n|---|---|---|---|---|---|")
    onames = {"chg_emp_contractor_pct_emp": "Contractor-industry jobs (pp of 2024 emp.)"}
    for o in dict.fromkeys(ct.outcome):
        for mdl, tr, lab in rows:
            x = ct[(ct.outcome == o) & (ct.model == mdl) & (ct.treatment == tr)].set_index(["weighting", "trend"])
            cells = [cell(x.loc[k, "beta_post"], x.loc[k, "se_post"]) for k in
                     [("unweighted", False), ("unweighted", True), ("weighted", False), ("weighted", True)]]
            out.append(f"| {onames.get(o, NAMES.get(o, o))} | {lab} | " + " | ".join(cells) + " |")
    out.append(f"\nTerminations: FPDS E/F/N/X de-obligations of $250k or more; {ts.loc['2024', 'n']:,} actions "
               f"(${ts.loc['2024', 'dollars_bn']:.1f}bn) in 2024 and {ts.loc['2025', 'n']:,} (${ts.loc['2025', 'dollars_bn']:.1f}bn) "
               f"in 2025, {ts.loc['2025', 'dc_share']:.0%} of 2025 dollars in the DC metro. Every row except 'alone' "
               "comes from a regression that also includes the federal share. Contractor-industry jobs: private NAICS "
               "5415/5416/5417, counties with undisclosed cells excluded.\n")

    ag = pd.read_csv(PROCESSED / "agency_change.csv")
    out.append("\n### Table 5. Largest agency headcount changes (OPM), Dec 2024 to latest snapshot\n")
    out.append("| Agency | Change | % |\n|---|---|---|")
    for r in ag.itertuples():
        out.append(f"| {r.agency.title()} | {r.chg:+,.0f} | {r.pct:+.1f}% |")
    (ROOT / "report" / "_results.md").write_text("\n".join(out) + "\n")
    print("wrote report/_results.md")


if __name__ == "__main__":
    main()
