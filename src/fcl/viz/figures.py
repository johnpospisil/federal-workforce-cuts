"""Static figures (PNG + SVG) for the report. Maps live in maps.py."""
from __future__ import annotations

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fcl.models.event_study import OUTCOMES, load_panel, raw_means
from fcl.paths import PROCESSED
from fcl.viz import theme as T

SRC_QCEW = "Source: BLS QCEW, county x month; author's calculations."
SHUTDOWN = (pd.Timestamp("2025-10-01"), pd.Timestamp("2025-11-12"))
DRP = pd.Timestamp("2025-09-30")


def _events(ax, label=True):
    ax.axvspan(*SHUTDOWN, color=T.SHADE, zorder=0, lw=0)
    ax.axvline(pd.Timestamp("2025-01-01"), color=T.AXIS, lw=1, ls="--", zorder=1)
    if label:
        y = ax.get_ylim()[1]
        ax.text(pd.Timestamp("2025-01-10"), y, "Jan 2025:\nhiring freeze,\nresignation offer", fontsize=7.5,
                color=T.INK2, va="top")
        ax.text(SHUTDOWN[0] + pd.Timedelta(days=4), y, "Shutdown", fontsize=7.5, color=T.INK2, va="top")


def _fmt_dates(ax):
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))


def event_panel(ax, res: pd.DataFrame, color=T.BLUE, ylabel=""):
    full = pd.date_range(res.date.min(), res.date.max(), freq="MS")
    res = res.set_index("date").reindex(full).rename_axis("date").reset_index()
    ax.fill_between(res.date, res.lo, res.hi, color=color, alpha=0.18, lw=0)
    ax.plot(res.date, res.beta, color=color, marker="o", ms=3)
    ax.axhline(0, color=T.AXIS, lw=0.8)
    ax.set_ylabel(ylabel)
    _fmt_dates(ax)


# Weightings get their own encodings so they never collide with group colours (blue/orange) in a figure.
WEIGHT_STYLE = {"unweighted": (T.INK, "Each county\ncounts equally"),
                "weighted": (T.AQUA, "Weighted by\nemployment")}


def two_way(ax, es: pd.DataFrame, outcome: str, labels: bool = True):
    """Overlay unweighted (county view) and employment-weighted (worker view) event-study paths."""
    ends = []
    for w, (c, nm) in WEIGHT_STYLE.items():
        r = es[(es.outcome == outcome) & (es.weighting == w)]
        if r.empty:
            continue
        full = pd.date_range(r.date.min(), r.date.max(), freq="MS")
        r = r.set_index("date").reindex(full).rename_axis("date").reset_index()
        ax.fill_between(r.date, r.lo, r.hi, color=c, alpha=0.10 if c == T.INK else 0.16, lw=0)
        ax.plot(r.date, r.beta, color=c, marker="o", ms=2.5, lw=1.8)
        last = r.dropna(subset=["beta"]).iloc[-1]
        ends.append((last.date, last.beta, nm))
    ax.axhline(0, color=T.AXIS, lw=0.8)
    _fmt_dates(ax)
    if labels and ends:
        y0, y1 = ax.get_ylim()
        ys = T.spread([e[1] for e in ends], (y1 - y0) * 0.14)
        for (d, _, nm), yl in zip(ends, ys):
            ax.annotate(nm, (d, yl), xytext=(6, 0), textcoords="offset points", fontsize=8, va="center")
        ax.set_xlim(ax.get_xlim()[0], mdates.date2num(ends[0][0]) + 150)


def hero(outcome: str = "d_urate"):
    es = pd.read_parquet(PROCESSED / "event_study.parquet")
    if outcome not in set(es.outcome):
        outcome = "d_log_emp_total"
    p = load_panel()
    rm = raw_means(p, outcome)
    rm = rm.reindex(pd.date_range(rm.index.min(), rm.index.max(), freq="MS"))
    unit = "pp" if outcome == "d_urate" else "%"
    lab = OUTCOMES[outcome]
    T.apply()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"wspace": 0.22})
    hi, lo = "Most exposed (top fifth)", "Least exposed (bottom three fifths)"
    a1.plot(rm.index, rm[lo], color=T.BLUE)
    a1.plot(rm.index, rm[hi], color=T.ORANGE)
    a1.axhline(0, color=T.AXIS, lw=0.8)
    last = rm.dropna().iloc[-1]
    span = np.nanmax(rm.values) - np.nanmin(rm.values)
    ys = T.spread([last[hi], last[lo]], span * 0.16)
    for (col, nm), yl in zip([(hi, "Most dependent\nfifth"), (lo, "Least dependent\n60%")], ys):
        a1.annotate(nm, (rm[col].dropna().index[-1], yl), xytext=(6, 0), textcoords="offset points",
                    color=T.INK, fontsize=8.5, va="center")
    a1.set_title(f"{lab.split(' (')[0]}, county average")
    T.subtitle(a1, f"Seasonally adjusted change since late 2024, {unit}")
    _fmt_dates(a1)
    _events(a1)
    a1.set_xlim(rm.index[0], rm.index[-1] + pd.Timedelta(days=150))

    two_way(a2, es, outcome)
    a2.set_title("Event study: effect of 10 pp more federal dependence")
    T.subtitle(a2, f"{unit}, 95% CI, relative to Dec 2024")
    _events(a2, label=False)
    dd = pd.read_parquet(PROCESSED / "did_main.parquet")
    dd = dd[dd.outcome == outcome]
    z = dd.beta_post / dd.se_post
    n_pos = int((z > 1.96).sum())          # of 4 specs: {unweighted, weighted} x {no trend, trend}
    if outcome == "d_urate":
        if n_pos == len(dd):
            title = "Unemployment rose more where federal jobs were concentrated"
        elif (dd.beta_post > 0).all() and n_pos >= 1:
            title = "Unemployment rose slightly, if at all, where federal jobs were concentrated"
        else:
            title = "Unemployment did not rise faster where federal jobs were concentrated"
    else:
        title = "Employment fell more where federal jobs were concentrated"
    fig.suptitle(title, x=0.01, ha="left", fontsize=15, fontweight="bold", y=1.06)
    T.source(fig, ("Source: BLS LAUS & QCEW. Exposure = 2024 federal civilian (ex-USPS) share of employment. Left: "
                   "group averages. Right: dark = each county counts equally, aqua = weighted by 2024 employment; "
                   "county and state x month fixed effects; SEs clustered by state." if outcome == "d_urate" else
                   SRC_QCEW + " Exposure = 2024 federal civilian (ex-USPS) share of employment. County and state x "
                   "month fixed effects; SEs clustered by state."))
    return T.save(fig, "fig1_hero_event_study")


def event_grid():
    es = pd.read_parquet(PROCESSED / "event_study.parquet")
    outs = [o for o in ["chg_emp_fed_xusps_pct_emp", "chg_emp_private_pct_emp", "d_log_emp_total", "d_urate",
                        "d_log_labor_force", "d_log_zhvi"] if o in set(es.outcome)]
    T.apply()
    n = len(outs)
    cols = 3
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(13, 3.6 * rows), squeeze=False,
                             gridspec_kw={"hspace": 0.55, "wspace": 0.25})
    for k, (ax, o) in enumerate(zip(axes.flat, outs)):
        two_way(ax, es, o, labels=False)
        _events(ax, label=False)
        short = {"chg_emp_fed_xusps_pct_emp": "Federal jobs ex-USPS (pp of 2024 emp.)",
                 "chg_emp_private_pct_emp": "Private jobs (pp of 2024 emp.)"}
        ax.set_title(short.get(o, OUTCOMES[o]), fontsize=10.5)
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    fig.suptitle("Event-study coefficients per 10 pp of 2024 federal employment share",
                 x=0.01, ha="left", fontsize=14, fontweight="bold", y=1.02)
    handles = [plt.Line2D([], [], color=c, marker="o", ms=4, lw=1.8) for c, _ in WEIGHT_STYLE.values()]
    fig.legend(handles, ["Each county counts equally (typical county)", "Weighted by 2024 employment (typical worker)"],
               loc="upper left", bbox_to_anchor=(0.01, 0.985), ncol=2, frameon=False, fontsize=9.5)
    T.source(fig, "Dark: each county counts equally (typical county). Aqua: weighted by 2024 employment (typical "
                  "worker). 95% CIs; county and state x month FE; SEs clustered by state. Grey band = Oct-Nov 2025 shutdown.")
    return T.save(fig, "fig_event_grid")


def agency_slope(top: int = 14):
    o = pd.read_parquet(PROCESSED / "opm_employment_agency_state.parquet")
    a = o.groupby(["agency", "snapshot"]).headcount.sum().unstack()
    first, last = "202412", max(a.columns)
    a = a[[first, last]].dropna()
    a["chg"] = a[last] - a[first]
    a["pct"] = 100 * a.chg / a[first]
    sel = a.reindex(a.chg.sort_values().index[:top])
    T.apply()
    fig, ax = plt.subplots(figsize=(8.5, 7.5))
    ys = T.spread(np.log10(sel[last] / 1e3).values, 0.045)
    for (name, r), yl in zip(sel.iterrows(), ys):
        ax.plot([0, 1], [r[first] / 1e3, r[last] / 1e3], color=T.BLUE, marker="o", ms=5, lw=1.6)
        short = name.title().replace("Department Of The ", "").replace("Department Of ", "").replace(
            "Agency", "Agcy").replace(" And ", " & ").replace("Administration", "Admin.")
        ax.text(1.04, 10 ** yl, f"{short}  {r.pct:+.0f}% ({r.chg / 1e3:+.1f}k)", va="center", fontsize=8.3)
    ax.set_xticks([0, 1], [f"Dec 2024", pd.to_datetime(last + "01").strftime("%b %Y")])
    ax.set_xlim(-0.15, 1.0)
    ax.grid(False)
    ax.spines["left"].set_visible(True)
    ax.set_ylabel("Civilian employees (thousands)")
    ax.set_yscale("log")
    ticks = [10, 20, 50, 100, 200, 500]
    ax.set_yticks(ticks, [str(t) for t in ticks])
    ax.minorticks_off()
    ax.set_title(f"The {top} agencies with the largest headcount losses")
    T.subtitle(ax, "Federal civilian employees on board, log scale; labels show change since Dec 2024")
    T.source(fig, "Source: OPM Federal Workforce Data (data.opm.gov), employment snapshots.")
    sel.to_csv(PROCESSED.parent / "processed" / "agency_change.csv")
    return T.save(fig, "fig3_agency_slope")


def spillover_scatter():
    d = pd.read_parquet(PROCESSED / "long_diff.parquet")
    iv = pd.read_parquet(PROCESSED / "iv_results.parquet")
    b = iv[(iv.y == "dpriv") & (iv.inst == "share") & (iv.controls == "none") & (iv.weights == "none")].iloc[0]
    T.apply()
    fig, ax = plt.subplots(figsize=(8.5, 6))
    s = np.clip(d.emp_total24 / 4000, 4, 300)
    other = d[~d.dc_metro]
    dc = d[d.dc_metro]
    ax.scatter(other.dfed, other.dpriv, s=s[~d.dc_metro], color=T.BLUE, alpha=0.35, lw=0.4, edgecolor="white")
    ax.scatter(dc.dfed, dc.dpriv, s=s[d.dc_metro], color=T.ORANGE, alpha=0.9, lw=0.6, edgecolor="white")
    xs = np.linspace(-4, 0.5, 50)
    yc = d.dpriv.median() - b.beta * d.dfed.median()
    ax.plot(xs, yc + b.beta * xs, color=T.INK, lw=1.4, ls="--")
    ax.text(-3.9, 6.5, f"Dashed line: IV slope = {b.beta:.2f} private jobs\nper federal job (SE {b.se:.2f})",
            fontsize=8.5, color=T.INK)
    ax.axhline(0, color=T.AXIS, lw=0.8)
    ax.axvline(0, color=T.AXIS, lw=0.8)
    ax.set_xlim(-4, 1)
    n_off = int((d.dfed < -4).sum())
    if n_off:
        ax.text(-3.95, ax.get_ylim()[0] if False else np.percentile(d.dpriv, 1) + 0.3,
                f"{n_off} counties with federal losses beyond -4% not shown (e.g. Martin County, IN: -9.8%)",
                fontsize=7.5, color=T.INK2)
    ax.set_ylim(np.percentile(d.dpriv, 1), np.percentile(d.dpriv, 99))
    ax.set_xlabel("Federal (ex-USPS) job change, % of 2024 county employment")
    ax.set_ylabel("Private job change, % of 2024 county employment")
    big = dc.nlargest(4, "emp_total24").index
    base_offs = [(8, -16), (14, -30), (6, 10), (6, -14)]
    for nm, off in zip(big, base_offs):
        if nm in d.index:
            r = d.loc[nm]
            ax.annotate(f"{r.county_name}, {r.state}", (r.dfed, r.dpriv), xytext=off, textcoords="offset points",
                        fontsize=7.5, color=T.INK, arrowprops=dict(arrowstyle="-", color=T.INK2, lw=0.5))
    ax.scatter([], [], color=T.ORANGE, label="Washington DC metro counties")
    ax.scatter([], [], color=T.BLUE, alpha=0.5, label="Other counties (size = employment)")
    ax.legend(loc="lower right")
    ax.set_title("Private-sector jobs vs federal job losses by county")
    T.subtitle(ax, "Average seasonally adjusted change, Oct 2025 - Mar 2026 vs 2024Q4")
    T.source(fig, SRC_QCEW + " IV instruments federal change with the 2024 federal share; state fixed effects.")
    return T.save(fig, "fig4_spillover_scatter")


def synth_figure():
    p = pd.read_parquet(PROCESSED / "synth_dc_paths.parquet")
    g = pd.read_parquet(PROCESSED / "synth_placebo_gaps.parquet")
    s = pd.read_parquet(PROCESSED / "synth_dc_summary.parquet").set_index("outcome")
    outs = list(dict.fromkeys(p.outcome))
    names = {"y_emp_total": "Total employment (%)", "y_emp_private": "Private employment (%)",
             "y_urate": "Unemployment rate (pp)", "y_zhvi": "Home values (%)"}
    T.apply()
    fig, axes = plt.subplots(2, len(outs), figsize=(4.3 * len(outs), 7.2), squeeze=False,
                             gridspec_kw={"hspace": 0.45, "wspace": 0.45})
    for j, o in enumerate(outs):
        a, b = axes[0, j], axes[1, j]
        q = p[p.outcome == o]
        a.plot(q.date, q.synthetic, color=T.BLUE, ls="--", lw=1.8)
        a.plot(q.date, q.dc, color=T.ORANGE)
        a.annotate("DC metro", (q.date.iloc[-1], q.dc.iloc[-1]), xytext=(4, -2), textcoords="offset points",
                   fontsize=8)
        a.annotate("Synthetic", (q.date.iloc[-1], q.synthetic.iloc[-1]), xytext=(4, 2), textcoords="offset points",
                   fontsize=8)
        a.set_title(names[o], fontsize=10.5)
        _fmt_dates(a)
        a.axvspan(*SHUTDOWN, color=T.SHADE, zorder=0, lw=0)
        a.axvline(pd.Timestamp("2025-01-01"), color=T.AXIS, ls="--", lw=1)
        gg = g[g.outcome == o]
        dc_pre = gg[gg.cbsa == "47900"].pre_rmspe.iloc[0]
        for c, h in gg.groupby("cbsa"):
            if c == "47900" or h.pre_rmspe.iloc[0] > 5 * dc_pre:
                continue
            b.plot(h.date, h.gap, color="#c9c9c9", lw=0.8)
        h = gg[gg.cbsa == "47900"]
        b.plot(h.date, h.gap, color=T.ORANGE, lw=2.2)
        b.axhline(0, color=T.AXIS, lw=0.8)
        b.axvline(pd.Timestamp("2025-01-01"), color=T.AXIS, ls="--", lw=1)
        b.set_title(f"Gap vs placebos (p = {s.loc[o, 'placebo_p']:.2f})", fontsize=10)
        _fmt_dates(b)
    fig.suptitle("Washington DC metro vs a synthetic comparison built from other large metros",
                 x=0.01, ha="left", fontsize=14, fontweight="bold", y=1.0)
    T.source(fig, "Top: DC metro (orange) and synthetic control (blue dashed), seasonally adjusted change since "
                  "2024Q4. Bottom: DC gap (orange) vs gaps when each donor metro is treated in turn (grey; poor "
                  "pre-fit placebos dropped). Sources: BLS QCEW/LAUS, Zillow ZHVI.")
    return T.save(fig, "fig5_synth_dc")


def ucfe_figure():
    u = pd.read_parquet(PROCESSED / "ucfe_state_week.parquet")
    n = u.groupby("week")[["ucfe_initial", "ucfe_continued"]].sum().loc["2023-01-01":]
    T.apply()
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True, gridspec_kw={"hspace": 0.35})
    a1.plot(n.index, n.ucfe_initial / 1e3, color=T.BLUE, lw=1.6)
    a1.set_title("Initial claims by former federal employees (UCFE), weekly")
    T.subtitle(a1, "Thousands, all states")
    a2.plot(n.index, n.ucfe_continued / 1e3, color=T.BLUE, lw=1.6)
    a2.set_title("Continued weeks claimed (UCFE)")
    T.subtitle(a2, "Thousands, all states")
    for a in (a1, a2):
        a.axvspan(*SHUTDOWN, color=T.SHADE, zorder=0, lw=0)
        a.axvline(pd.Timestamp("2025-01-20"), color=T.AXIS, ls="--", lw=1)
    a1.annotate("Shutdown: furloughed\nworkers eligible", (SHUTDOWN[0], n.ucfe_initial.max() / 1e3),
                xytext=(-110, -8), textcoords="offset points", fontsize=8, color=T.INK2, va="top")
    a1.annotate("Probationary\nterminations", (pd.Timestamp("2025-03-01"), n.loc["2025-02-15":"2025-03-31"]
                .ucfe_initial.max() / 1e3), xytext=(-75, 8), textcoords="offset points", fontsize=8, color=T.INK2)
    _fmt_dates(a2)
    T.source(fig, "Source: US DOL ETA-539 (ar539.csv), UCFE-no-UI initial claims (c4) and continued weeks (c9).")
    return T.save(fig, "fig6_ucfe_claims")


def federal_national():
    c = pd.read_parquet(PROCESSED / "ces_federal.parquet")
    us = c[c.geo == "US"].pivot(index="date", columns="series", values="emp").loc["2022-01-01":]
    q = pd.read_parquet(PROCESSED / "qcew_county_month.parquet")
    qq = q[q.series.isin(["federal", "federal_usps"])].groupby(["date", "series"]).emp.sum().unstack()
    qq = (qq.federal - qq.federal_usps).loc["2022-01-01":]
    T.apply()
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.plot(us.index, us.federal_ex_usps / 1e6, color=T.BLUE)
    ax.plot(qq.index, qq / 1e6, color=T.ORANGE, lw=1.6)
    ax.annotate("CES (survey, SA)", (us.index[-1], us.federal_ex_usps.iloc[-1] / 1e6), xytext=(5, 0),
                textcoords="offset points", fontsize=8.5, va="center")
    ax.annotate("QCEW (census, NSA)", (qq.index[-1], qq.iloc[-1] / 1e6), xytext=(5, 0),
                textcoords="offset points", fontsize=8.5, va="center")
    _events(ax)
    _fmt_dates(ax)
    ax.set_xlim(us.index[0], us.index[-1] + pd.Timedelta(days=150))
    ax.set_title("Federal civilian employment excluding the Postal Service")
    T.subtitle(ax, "Millions of jobs")
    T.source(fig, "Sources: BLS CES (CES9091100001) and QCEW (federal ownership minus NAICS 491110).")
    return T.save(fig, "fig0_federal_national")


def housing_figure():
    es = pd.read_parquet(PROCESSED / "event_study.parquet")
    p = load_panel()
    hi, lo = "Most exposed (top fifth)", "Least exposed (bottom three fifths)"
    T.apply()
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), gridspec_kw={"hspace": 0.55, "wspace": 0.38})
    for j, (y, ttl) in enumerate([("d_log_zhvi", "Home values (Zillow ZHVI)"),
                                  ("d_log_active_listings", "Active listings (Realtor.com)")]):
        rm = raw_means(p, y)
        rm = rm.reindex(pd.date_range(rm.index.min(), rm.index.max(), freq="MS"))
        a = axes[0, j]
        a.plot(rm.index, rm[lo], color=T.BLUE)
        a.plot(rm.index, rm[hi], color=T.ORANGE)
        a.axhline(0, color=T.AXIS, lw=0.8)
        last = rm.dropna().iloc[-1]
        span = np.nanmax(rm.values) - np.nanmin(rm.values)
        ys = T.spread([last[hi], last[lo]], span * 0.16)
        y0, y1 = a.get_ylim()
        ys = np.clip(ys - max(0, ys.max() - (y1 - 0.04 * (y1 - y0))), y0, y1)
        for (col, nm), yl in zip([(hi, "Most dependent\nfifth"), (lo, "Least dependent\n60%")], ys):
            a.annotate(nm, (rm[col].dropna().index[-1], yl), xytext=(6, 0), textcoords="offset points",
                       fontsize=8.5, va="center")
        a.set_xlim(rm.index[0], rm.index[-1] + pd.Timedelta(days=60))
        a.set_title(f"{ttl}, county average")
        T.subtitle(a, "Seasonally adjusted change since late 2024, %")
        _fmt_dates(a)
        _events(a, label=(j == 0))
        b = axes[1, j]
        two_way(b, es, y, labels=(j == 1))
        _events(b, label=False)
        b.set_title("Effect of 10 pp more federal dependence")
        T.subtitle(b, "%, 95% CI; county and state x month fixed effects")
    fig.suptitle("Housing markets in federally dependent counties", x=0.01, ha="left", fontsize=15,
                 fontweight="bold", y=1.01)
    T.source(fig, "Sources: Zillow ZHVI (typical home value, smoothed SA), Realtor.com county inventory; BLS QCEW for "
                  "exposure. Bottom: dark = counties weighted equally, aqua = weighted by employment. SEs clustered by state.")
    return T.save(fig, "fig7_housing")


TYPE_LABEL = {"defence": "Defence", "health": "Health (mostly VA)", "civilian": "Civilian agencies"}
TYPE_COLOR = {"defence": T.BLUE, "health": T.ORANGE, "civilian": T.AQUA}  # this figure only: agency types


def by_type_coefplot():
    t = pd.read_parquet(PROCESSED / "did_by_type.parquet")
    nt = pd.read_parquet(PROCESSED / "national_change_by_type.parquet").set_index("group")
    outs = [("chg_emp_fed_xusps_pct_emp", "Federal jobs\n(pp of 2024 emp.)"),
            ("d_log_emp_total", "Total employment\n(%)"),
            ("chg_emp_private_pct_emp", "Private jobs\n(pp of 2024 emp.)"),
            ("d_log_labor_force", "Labour force\n(%)"), ("d_urate", "Unemployment rate\n(pp)")]
    specs = [("unweighted", False, T.INK, "o", "Typical county"),
             ("unweighted", True, T.INK, "D", "Typical county, trend-adjusted"),
             ("weighted", False, T.AQUA, "o", "Typical worker"),
             ("weighted", True, T.AQUA, "D", "Typical worker, trend-adjusted")]
    groups = ["defence", "health", "civilian"]
    T.apply()
    fig, axes = plt.subplots(1, len(outs), figsize=(15, 5.4), sharey=True, gridspec_kw={"wspace": 0.12})
    fig.subplots_adjust(top=0.74)
    for ax, (o, ttl) in zip(axes, outs):
        for gi, g in enumerate(groups):
            for si, (w, tr, c, mk, _) in enumerate(specs):
                r = t[(t.outcome == o) & (t.group == g) & (t.weighting == w) & (t.trend == tr)]
                if r.empty:
                    continue
                r = r.iloc[0]
                yy = gi + (si - 1.5) * 0.16
                ax.plot([r.beta_post - 1.96 * r.se_post, r.beta_post + 1.96 * r.se_post], [yy, yy], color=c, lw=1.2)
                ax.plot(r.beta_post, yy, marker=mk, ms=6, color=c, mfc=c if not tr else "white", mew=1.4)
        ax.axvline(0, color=T.AXIS, lw=0.9)
        ax.set_title(ttl, fontsize=10.5)
        ax.grid(axis="x", color=T.GRID, lw=0.6)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(range(len(groups)),
                       [f"{TYPE_LABEL[g]}\n(national {nt.loc[g, 'pct']:+.0f}%)" for g in groups])
    axes[0].invert_yaxis()
    handles = [plt.Line2D([], [], color=c, marker=mk, ms=6, mfc=c if not tr else "white", lw=1.2)
               for _, tr, c, mk, _ in specs]
    fig.legend(handles, [sp[-1] for sp in specs], loc="upper left", bbox_to_anchor=(0.01, 0.925), ncol=4,
               frameon=False, fontsize=9)
    fig.suptitle("Effects by type of federal job: defence exposure gives the consistent results",
                 x=0.01, ha="left", fontsize=14, fontweight="bold", y=0.99)
    T.source(fig, "Coefficients from Oct 2025 onward per 10 pp of 2024 employment share in that agency type, all three "
                  "types in one regression; 95% CIs; county and state x month FE; SEs clustered by state. Hollow "
                  "diamonds add exposure-specific linear trends. National change = federal jobs 2024Q4 to 2026Q1 (QCEW).")
    return T.save(fig, "fig8_effects_by_type")


def event_by_type_figure():
    ev = pd.read_parquet(PROCESSED / "event_by_type.parquet")
    T.apply()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"wspace": 0.25})
    for ax, (o, ttl) in zip(axes, [("chg_emp_fed_xusps_pct_emp", "Federal jobs ex-USPS (pp of 2024 employment)"),
                                   ("d_log_emp_total", "Total employment (%)")]):
        ends = []
        for g, c in TYPE_COLOR.items():
            r = ev[(ev.outcome == o) & (ev.group == g)]
            full = pd.date_range(r.date.min(), r.date.max(), freq="MS")
            r = r.set_index("date").reindex(full).rename_axis("date").reset_index()
            ax.fill_between(r.date, r.lo, r.hi, color=c, alpha=0.12, lw=0)
            ax.plot(r.date, r.beta, color=c, lw=1.8)
            last = r.dropna(subset=["beta"]).iloc[-1]
            ends.append((last.date, last.beta, TYPE_LABEL[g]))
        ax.axhline(0, color=T.AXIS, lw=0.8)
        _fmt_dates(ax)
        _events(ax, label=False)
        y0, y1 = ax.get_ylim()
        for (d, _, nm), yl in zip(ends, T.spread([e[1] for e in ends], (y1 - y0) * 0.09)):
            ax.annotate(nm, (d, yl), xytext=(6, 0), textcoords="offset points", fontsize=8.5, va="center")
        ax.set_xlim(ax.get_xlim()[0], mdates.date2num(ends[0][0]) + 190)
        ax.set_title(ttl, fontsize=11)
        T.subtitle(ax, "Effect of 10 pp more employment share in each agency type; 95% CI")
    fig.suptitle("Event study by type of federal job (each county counts equally)", x=0.01, ha="left",
                 fontsize=14, fontweight="bold", y=1.04)
    T.source(fig, "All three exposures in one regression with county and state x month FE; SEs clustered by state. "
                  "Reference month Dec 2024. Source: BLS QCEW.")
    return T.save(fig, "fig9_event_by_type")


def contracts_figure():
    """P25: contractor-industry jobs in DC vs elsewhere, and whether contract measures add to the federal effect."""
    from fcl.models.contracts import LABELS
    ci = pd.read_parquet(PROCESSED / "contractor_index.parquet")
    t = pd.read_parquet(PROCESSED / "did_contracts.parquet")
    rows = [("base", "fed", "Federal share, alone\n(per 10 pp)"),
            ("+DC", "fed", "Federal share, with all\ncontract measures (per 10 pp)"),
            ("+DC", "term", "2025 terminations\n(per $100 per worker)"),
            ("excess", "term_x", "Terminations above 2024\n(per $100 per worker)"),
            ("+DC", "contr", "Contractor-industry share\n(per 5 pp)"),
            ("+DC", "term_dc", "Terminations x DC metro"),
            ("+DC", "contr_dc", "Contractor share x DC metro")]
    outs = [("chg_emp_contractor_pct_emp", "Contractor-industry jobs\n(pp of 2024 county emp.)"),
            ("d_log_emp_total", "Total employment (%)"), ("d_urate", "Unemployment rate (pp)")]
    specs = [("unweighted", False, T.INK, "o", "Typical county"),
             ("unweighted", True, T.INK, "D", "Typical county, trend-adjusted"),
             ("weighted", False, T.AQUA, "o", "Typical worker"),
             ("weighted", True, T.AQUA, "D", "Typical worker, trend-adjusted")]
    T.apply()
    fig = plt.figure(figsize=(14, 10.5))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.45], hspace=0.62, wspace=0.12, top=0.88, bottom=0.06)
    a0 = fig.add_subplot(gs[0, :2])
    ends = []
    for col, c, nm in [("rest", T.BLUE, "Rest of US"), ("dc", T.ORANGE, "Washington DC metro")]:
        a0.plot(ci.date, ci[col], color=c, lw=2)
        ends.append((ci.date.iloc[-1], ci[col].iloc[-1], f"{nm} {ci[col].iloc[-3:].mean() - 100:+.0f}%"))
    a0.axhline(100, color=T.AXIS, lw=0.8)
    _fmt_dates(a0)
    _events(a0, label=False)
    for d, v, nm in ends:
        a0.annotate(nm, (d, v), xytext=(6, 0), textcoords="offset points", fontsize=9, va="center")
    a0.set_xlim(a0.get_xlim()[0], mdates.date2num(ci.date.iloc[-1]) + 170)
    a0.set_title("Private jobs in contractor-heavy industries (index, 2024 Q4 = 100)", fontsize=11)
    T.subtitle(a0, "Computer systems design, management and technical consulting, scientific R&D (NAICS 5415-5417); "
                   "not seasonally adjusted")
    shared = None
    for j, (o, ttl) in enumerate(outs):
        ax = fig.add_subplot(gs[1, j], sharey=shared)
        shared = shared or ax
        for ri, (mdl, tr_name, _) in enumerate(rows):
            for si, (w, tr, c, mk, _) in enumerate(specs):
                r = t[(t.outcome == o) & (t.model == mdl) & (t.treatment == tr_name) & (t.weighting == w) & (t.trend == tr)]
                if r.empty:
                    continue
                r = r.iloc[0]
                yy = ri + (si - 1.5) * 0.16
                ax.plot([r.beta_post - 1.96 * r.se_post, r.beta_post + 1.96 * r.se_post], [yy, yy], color=c, lw=1.2)
                ax.plot(r.beta_post, yy, marker=mk, ms=5.5, color=c, mfc=c if not tr else "white", mew=1.3)
        ax.axvline(0, color=T.AXIS, lw=0.9)
        ax.set_title(ttl, fontsize=10.5, pad=8)
        ax.grid(axis="x", color=T.GRID, lw=0.6)
        ax.grid(axis="y", visible=False)
        if j == 0:
            ax.set_yticks(range(len(rows)), [r[2] for r in rows], fontsize=8.5)
            ax.invert_yaxis()
        else:
            plt.setp(ax.get_yticklabels(), visible=False)
            ax.tick_params(axis="y", length=0)
    handles = [plt.Line2D([], [], color=c, marker=mk, ms=6, mfc=c if not tr else "white", lw=1.2)
               for _, tr, c, mk, _ in specs]
    fig.legend(handles, [sp[-1] for sp in specs], loc="upper left", bbox_to_anchor=(0.01, 0.565), ncol=4,
               frameon=False, fontsize=9)
    fig.text(0.01, 0.575, "Effects from Oct 2025 onward (95% CI)", fontsize=11, fontweight="bold")
    fig.suptitle("Contract cuts hit contractor jobs around Washington but do not add to the federal-job effect",
                 x=0.01, ha="left", fontsize=14, fontweight="bold", y=0.97)
    T.source(fig, "Terminations: FPDS action types E/F/N/X with de-obligations of $250k or more (USAspending), per 2024 "
                  "worker, winsorised at the 99th percentile. Contractor share: 2024 private NAICS 5415-5417 employment "
                  "share (QCEW). Each row except 'alone' comes from one regression that also includes the federal share; "
                  "county and state x month FE; SEs clustered by state. Hollow diamonds add treatment-specific linear "
                  "trends.")
    return T.save(fig, "fig11_contracts")


def ssiv_figure():
    """P26: where the shift-share instruments get their identifying variation, and balance on pre-2025 data."""
    rot = pd.read_parquet(PROCESSED / "ssiv_rotemberg.parquet")
    bal = pd.read_parquet(PROCESSED / "ssiv_balance.parquet")
    r = rot[(rot.y == "dtot") & (rot.inst == "share")].sort_values("alpha", ascending=False)
    top = r.head(7)
    rest = r.iloc[7:]
    short = {"5413": "Engineering (Army Corps)", "928": "National security", "924": "Environmental programs",
             "622": "VA hospitals", "921": "Executive & general govt", "926": "Economic programs"}
    labs = [f"{short.get(k, l)} ({k})" if k != "other" else "Other federal (unclassified)"
            for l, k in zip(top.label, top.shock)] + [f"{len(rest)} other industries"]
    vals = list(top.alpha) + [rest.alpha.sum()]
    bks = list(top.beta_k) + [np.nan]
    T.apply()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5.8), gridspec_kw={"wspace": 0.6, "width_ratios": [1, 1]})
    y = np.arange(len(vals))
    a1.barh(y, vals, color=T.BLUE, height=0.62)
    for yi, v, b in zip(y, vals, bks):
        txt = f"{v:.0%}" + ("" if np.isnan(b) else f"   alone: {b:.2f}")
        a1.text(v + 0.01, yi, txt, va="center", fontsize=8.5, color=T.INK)
    a1.set_yticks(y, labs, fontsize=9)
    a1.invert_yaxis()
    a1.set_xlim(0, 0.9)
    a1.set_axisbelow(True)
    a1.grid(axis="x", color=T.GRID, lw=0.6)
    a1.grid(axis="y", visible=False)
    a1.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    a1.set_title("Rotemberg weights: which federal industries identify the multiplier", fontsize=11)
    T.subtitle(a1, "Share of the 2SLS total-jobs multiplier from each industry; 'alone' = multiplier using only that industry")

    names = {"pre_dpriv_2019": "Private job change 2019-24", "pre_dpriv_2022": "Private job change 2022-24",
             "pre_dtot_2019": "Total job change 2019-24", "pre_dtot_2022": "Total job change 2022-24",
             "pre_dfed_2019": "Federal job change 2019-24", "pre_durate_2019": "Unemployment rate change 2019-24",
             "log_emp24": "Log employment 2024", "x_mfg_share24": "Manufacturing share 2024",
             "x_contractor_share24": "Contractor-industry share 2024"}
    order = list(names)
    styles = [("share", T.INK, "o", "white", "Federal share"),
              ("bartik", T.AQUA, "o", T.AQUA, "Shift-share (agency mix)"),
              ("bartik_resid", T.AQUA, "D", "white", "Shift-share net of federal share")]
    styles[0] = ("share", T.INK, "o", T.INK, "Federal share")
    for si, (inst, c, mk, fc, _) in enumerate(styles):
        b = bal[bal.inst == inst].set_index("var").reindex(order)
        yy = np.arange(len(order)) + (si - 1) * 0.22
        a2.hlines(yy, b.coef_sd - 1.96 * b.se, b.coef_sd + 1.96 * b.se, color=c, lw=1.2)
        a2.plot(b.coef_sd, yy, mk, color=c, mfc=fc, mew=1.3, ms=6, ls="none")
    a2.axvline(0, color=T.AXIS, lw=0.9)
    a2.set_yticks(range(len(order)), [names[k] for k in order], fontsize=9)
    a2.invert_yaxis()
    a2.grid(axis="x", color=T.GRID, lw=0.6)
    a2.grid(axis="y", visible=False)
    a2.set_title("Balance: do the instruments predict pre-2025 conditions?", fontsize=11)
    T.subtitle(a2, "SD change in each characteristic per SD of the instrument, within state; 95% CI")
    handles = [plt.Line2D([], [], color=c, marker=mk, mfc=fc, ms=6, lw=1.2) for _, c, mk, fc, _ in styles]
    a2.legend(handles, [st[-1] for st in styles], loc="upper left", bbox_to_anchor=(0, -0.08), ncol=3,
              fontsize=8.5, frameon=False)
    fig.suptitle("Shift-share instrument checks: identification comes from defence-heavy counties, and pre-2025 job "
                 "growth is balanced", x=0.01, ha="left", fontsize=13.5, fontweight="bold", y=1.07)
    T.source(fig, "Long differences, 3,113 counties, state FE, SEs clustered by state. Rotemberg weights follow "
                  "Goldsmith-Pinkham, Sorkin & Swift (2020); all weights are positive. Federal industries are QCEW "
                  "federal-ownership NAICS codes; USPS excluded.")
    return T.save(fig, "fig12_ssiv_checks")


def main():
    out = [federal_national(), hero(), event_grid(), agency_slope(), spillover_scatter(), synth_figure(),
           ucfe_figure(), housing_figure(), by_type_coefplot(), event_by_type_figure(),
           contracts_figure(), ssiv_figure()]
    for o in out:
        print(o)


if __name__ == "__main__":
    main()
