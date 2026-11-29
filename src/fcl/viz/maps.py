"""County maps: 2024 federal dependence and federal job change since 2024Q4 (contiguous US + insets omitted)."""
import geopandas as gpd
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fcl.paths import PROCESSED
from fcl.viz import theme as T

EXCLUDE = {"02", "15", "72", "60", "66", "69", "78"}


def _geo():
    g = gpd.read_parquet(PROCESSED / "geo_counties.parquet")
    g = g[~g.STATEFP.isin(EXCLUDE)].to_crs(5070)
    s = gpd.read_parquet(PROCESSED / "geo_states.parquet")
    s = s[~s.STATEFP.isin(EXCLUDE)].to_crs(5070)
    return g, s


def map_share():
    g, s = _geo()
    e = pd.read_parquet(PROCESSED / "exposure.parquet")[["fips", "fed_xusps_share24"]]
    g = g.merge(e, on="fips", how="left")
    bins = [0, 0.005, 0.01, 0.02, 0.05, 0.10, 1]
    labels = ["<0.5%", "0.5-1%", "1-2%", "2-5%", "5-10%", "10%+"]
    cmap = mcolors.ListedColormap(T.SEQ[:6])
    norm = mcolors.BoundaryNorm(bins, cmap.N)
    T.apply()
    fig, ax = plt.subplots(figsize=(12, 7.5))
    g.plot(ax=ax, column="fed_xusps_share24", cmap=cmap, norm=norm, linewidth=0.05, edgecolor="white",
           missing_kwds={"color": "#e7e7e7"})
    s.boundary.plot(ax=ax, color="white", linewidth=0.7)
    ax.set_axis_off()
    handles = [plt.Rectangle((0, 0), 1, 1, color=T.SEQ[i]) for i in range(6)]
    ax.legend(handles, labels, title="Federal share of jobs, 2024", loc="lower left", ncol=6,
              bbox_to_anchor=(0.0, -0.06), fontsize=8.5, title_fontsize=9, handlelength=2.2)
    ax.set_title("Where federal civilian jobs are: share of county employment, 2024")
    T.subtitle(ax, "Federal civilian employment excluding the Postal Service; contiguous US")
    T.source(fig, "Source: BLS QCEW 2024 annual average (federal ownership minus NAICS 491110). Grey = no data.")
    return T.save(fig, "fig2a_map_federal_share")


def map_change():
    g, s = _geo()
    p = pd.read_parquet(PROCESSED / "long_diff.parquet").reset_index()[["fips", "dfed"]]
    g = g.merge(p, on="fips", how="left")
    bins = [-100, -2, -1, -0.5, -0.2, -0.05, 0.05, 100]
    labels = ["< -2", "-2 to -1", "-1 to -0.5", "-0.5 to -0.2", "-0.2 to -0.05", "about 0", "> +0.05"]
    cols = ["#9e1f20", "#c8302f", "#ec4647", "#f39494", "#f8c9c9", T.DIV_MID, "#9dc8f7"]
    cmap = mcolors.ListedColormap(cols)
    norm = mcolors.BoundaryNorm(bins, cmap.N)
    T.apply()
    fig, ax = plt.subplots(figsize=(12, 7.5))
    g.plot(ax=ax, column="dfed", cmap=cmap, norm=norm, linewidth=0.05, edgecolor="white",
           missing_kwds={"color": "white", "hatch": "////", "edgecolor": "#c2c2c2", "linewidth": 0.1})
    s.boundary.plot(ax=ax, color="white", linewidth=0.7)
    ax.set_axis_off()
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in cols]
    ax.legend(handles, labels, title="Federal job change, % of 2024 county employment", loc="lower left", ncol=7,
              bbox_to_anchor=(0.0, -0.06), fontsize=8.5, title_fontsize=9, handlelength=2.2)
    ax.set_title("Federal job losses as a share of local employment")
    T.subtitle(ax, "Seasonally adjusted change in federal (ex-USPS) jobs, average Oct 2025 - Mar 2026 vs 2024Q4")
    T.source(fig, "Source: BLS QCEW county x month; author's calculations. Hatched = no data or extreme small-county values trimmed.")
    return T.save(fig, "fig2b_map_federal_change")


def main():
    print(map_share())
    print(map_change())
    print(agency_tiles())



# --- P24: agency x state tile maps -----------------------------------------------------------------
TILES = {"AK": (0, 0), "ME": (0, 11), "VT": (1, 10), "NH": (1, 11),
         "WA": (2, 1), "ID": (2, 2), "MT": (2, 3), "ND": (2, 4), "MN": (2, 5), "IL": (2, 6), "WI": (2, 7),
         "MI": (2, 8), "NY": (2, 9), "RI": (2, 10), "MA": (2, 11),
         "OR": (3, 1), "NV": (3, 2), "WY": (3, 3), "SD": (3, 4), "IA": (3, 5), "IN": (3, 6), "OH": (3, 7),
         "PA": (3, 8), "NJ": (3, 9), "CT": (3, 10),
         "CA": (4, 1), "UT": (4, 2), "CO": (4, 3), "NE": (4, 4), "MO": (4, 5), "KY": (4, 6), "WV": (4, 7),
         "VA": (4, 8), "MD": (4, 9), "DE": (4, 10),
         "AZ": (5, 2), "NM": (5, 3), "KS": (5, 4), "AR": (5, 5), "TN": (5, 6), "NC": (5, 7), "SC": (5, 8),
         "DC": (5, 9),
         "OK": (6, 4), "LA": (6, 5), "MS": (6, 6), "AL": (6, 7), "GA": (6, 8),
         "HI": (7, 0), "TX": (7, 4), "FL": (7, 9)}
PCT_BINS = [-1000, -40, -25, -15, -5, 5, 1000]
PCT_LABELS = ["< −40%", "−40 to −25%", "−25 to −15%", "−15 to −5%", "−5 to +5%", "> +5%"]
PCT_COLORS = ["#9e1f20", "#c8302f", "#ec4647", "#f39494", "#efefef", "#9dc8f7"]
SHORT = {"DEFENCE (ALL COMPONENTS, QCEW)": "Defence (QCEW)",
         "DEPARTMENT OF VETERANS AFFAIRS": "Veterans Affairs", "DEPARTMENT OF TREASURY": "Treasury (mostly IRS)",
         "DEPARTMENT OF HEALTH AND HUMAN SERVICES": "Health & Human Services",
         "DEPARTMENT OF AGRICULTURE": "Agriculture", "DEPARTMENT OF INTERIOR": "Interior",
         "SOCIAL SECURITY ADMINISTRATION": "Social Security Admin.", "DEPARTMENT OF TRANSPORTATION": "Transportation",
         "DEPARTMENT OF COMMERCE": "Commerce", "NAT AERONAUTICS AND SPACE ADMINISTRATION": "NASA",
         "DEPARTMENT OF ENERGY": "Energy", "ENVIRONMENTAL PROTECTION AGENCY": "EPA", "DEPARTMENT OF LABOR": "Labor",
         "DEPARTMENT OF STATE": "State (domestic)", "GENERAL SERVICES ADMINISTRATION": "GSA",
         "SMALL BUSINESS ADMINISTRATION": "Small Business Admin.",
         "DEPARTMENT OF HOUSING AND URBAN DEVELOPM": "Housing & Urban Dev."}


def _bin_color(v):
    if pd.isna(v):
        return None
    for lo, hi, c in zip(PCT_BINS[:-1], PCT_BINS[1:], PCT_COLORS):
        if lo <= v < hi:
            return c
    return PCT_COLORS[-1]


def agency_tiles():
    d = pd.read_parquet(PROCESSED / "agency_state_change.parquet")
    nat = d.groupby("agency").agg(base=("base", "sum"), latest=("latest", "sum"), red=("redacted_share", "first"))
    nat["pct"] = 100 * (nat.latest / nat.base - 1)
    order = ["DEFENCE (ALL COMPONENTS, QCEW)"] + [a for a in nat.sort_values("base", ascending=False).index
                                                   if a != "DEFENCE (ALL COMPONENTS, QCEW)"]
    T.apply()
    ncol, nrow = 6, int(np.ceil((len(order) + 1) / 6))
    fig, axes = plt.subplots(nrow, ncol, figsize=(17, 2.55 * nrow + 1.2))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.05, wspace=0.08, hspace=0.32)
    for ax in axes.flat:
        ax.set_axis_off()
    for ax, a in zip(axes.flat, order):
        g = d[d.agency == a].set_index("state")
        for st, (r, c) in TILES.items():
            v = g.pct.get(st, np.nan) if st in g.index else np.nan
            col = _bin_color(v)
            small = col is None
            ax.add_patch(plt.Rectangle((c, -r), 0.92, 0.92, facecolor="white" if small else col,
                                       edgecolor="#c2c2c2" if small else "white", lw=0.6,
                                       hatch="////" if small else None))
            dark = col in PCT_COLORS[:3]
            ax.text(c + 0.46, -r + 0.46, st, ha="center", va="center", fontsize=5.6,
                    color="white" if dark else T.INK)
        ax.set_xlim(-0.2, 12.1)
        ax.set_ylim(-7.3, 1.1)
        ax.set_aspect("equal")
        n = nat.loc[a]
        note = f"; {n.red:.0%} unlocated" if n.red >= 0.10 else ""
        ax.set_title(f"{SHORT.get(a, a.title())}", fontsize=10, pad=14)
        ax.text(0, 1.25, f"{n.pct:+.0f}% across mapped states ({(n.latest - n.base) / 1e3:+.1f}k){note}", fontsize=7.8,
                color=T.INK2, va="bottom")
    lax = axes.flat[len(order)]
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor=c, edgecolor="white") for c in PCT_COLORS]
    handles.append(plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor="#c2c2c2", hatch="////"))
    lax.legend(handles, PCT_LABELS + [f"Fewer than 50 staff"], title="Change in staff", loc="center left",
               fontsize=8.5, title_fontsize=9, frameon=False)
    fig.suptitle("Where each agency's workforce changed, by state", x=0.01, ha="left", fontsize=15,
                 fontweight="bold", y=0.985)
    fig.text(0.01, 0.925, "Civilian staff on board, Dec 2024 to Sep 2026 (OPM), for 16 agencies whose duty-station state "
             "is published. Defence comes from QCEW (2024Q4 to latest quarter) because OPM redacts all\nDoD locations. "
             "Homeland Security (73% redacted) and Justice (65%) are not mapped.", fontsize=9, color=T.INK2, va="top")
    T.source(fig, "Sources: OPM Federal Workforce Data (data.opm.gov) employment snapshots; BLS QCEW federal ownership, "
                  "NAICS 928, 336, 455, 445, 713, 624, 611, 5413.")
    return T.save(fig, "fig10_agency_state_tiles")


if __name__ == "__main__":
    main()
