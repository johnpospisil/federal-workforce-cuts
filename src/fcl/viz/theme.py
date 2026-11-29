"""Shared matplotlib theme (validated categorical slots; recessive chrome; system sans)."""
import matplotlib as mpl
import matplotlib.pyplot as plt

from fcl.paths import FIGURES

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIV_NEG, DIV_MID, DIV_POS = "#ec4647", "#efefef", "#257de0"
SHADE = "#f2f2f2"


def apply():
    mpl.rcParams.update({
        "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"],
        "font.size": 10, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 22,
        "axes.labelcolor": INK2, "axes.edgecolor": AXIS, "axes.linewidth": 0.8,
        "xtick.color": INK2, "ytick.color": INK2, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "lines.linewidth": 2, "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
        "legend.frameon": False, "legend.fontsize": 9, "text.color": INK,
    })


def subtitle(ax, text, y=1.015):
    ax.text(0, y, text, transform=ax.transAxes, color=INK2, fontsize=9.5, va="bottom")


def source(fig, text, width=None):
    if width is None:
        width = int(fig.get_figwidth() * 16)
    import textwrap
    text = "\n".join(textwrap.wrap(text, width))
    fig.text(0.01, -0.02, text, color=INK2, fontsize=7.5, ha="left", va="top")


def save(fig, name):
    for ext in ("png", "svg"):
        fig.savefig(FIGURES / f"{name}.{ext}")
    plt.close(fig)
    return FIGURES / f"{name}.png"


def spread(values, min_gap):
    """Nudge sorted label positions apart so adjacent labels are at least min_gap apart."""
    import numpy as np
    v = np.asarray(values, dtype=float)
    order = np.argsort(v)
    out = v[order].copy()
    for i in range(1, len(out)):
        out[i] = max(out[i], out[i - 1] + min_gap)
    shift = (out - v[order]).mean()
    out -= shift / 2
    res = np.empty_like(out)
    res[order] = out
    return res
