"""Per-unit seasonal adjustment that does not create January steps.

For each unit, fit on pre-period months (2023-01..2024-12):  x_t = a + b*t + sum_m s_m*1[month=m] + e
(month effects sum to zero). Return  x_t - s_{m(t)} - L,  where L is the unit's seasonally adjusted
2024Q4 average. For log=True, x = 100*log(level), so results read as % deviations from late 2024.
"""
import numpy as np
import pandas as pd

PRE = ("2023-01-01", "2024-12-31")


def deseason(df: pd.DataFrame, unit: str, col: str, log: bool = True, date: str = "date",
             pre: tuple[str, str] = PRE) -> pd.Series:
    x = 100 * np.log(df[col].where(df[col] > 0)) if log else df[col].astype(float)
    t = (df[date].dt.year - 2024) * 12 + df[date].dt.month - 1
    m = df[date].dt.month.values
    out = pd.Series(np.nan, index=df.index)
    pre_mask = (df[date] >= pre[0]) & (df[date] <= pre[1])
    for u, idx in df.groupby(unit).indices.items():
        xi, ti, mi, pi = x.values[idx], t.values[idx], m[idx], pre_mask.values[idx]
        ok = pi & np.isfinite(xi)
        if ok.sum() < 18 or len(np.unique(mi[ok])) < 12:
            continue
        D = np.zeros((ok.sum(), 13))
        D[:, 0] = 1
        D[:, 1] = ti[ok]
        # 11 month dummies with sum-to-zero (effects) coding: month 12 = -sum(others)
        mm = mi[ok]
        for k in range(1, 12):
            D[:, 1 + k] = (mm == k).astype(float) - (mm == 12).astype(float)
        D = D[:, :13]
        coef, *_ = np.linalg.lstsq(D, xi[ok], rcond=None)
        s = np.r_[coef[2:13], -coef[2:13].sum()]  # s_1..s_12
        adj = xi - s[mi - 1]
        q4 = pi & np.isin(mi, [10, 11, 12]) & (df[date].dt.year.values[idx] == 2024) & np.isfinite(adj)
        if not q4.any():
            continue
        out.iloc[idx] = adj - adj[q4].mean()
    return out


def deseason_stl(df: pd.DataFrame, unit: str, col: str, log: bool = True, date: str = "date",
                 start: str = "2022-01-01") -> pd.Series:
    """P27 cross-check: STL (Cleveland et al. 1990; statsmodels, period 12, robust) fitted per unit on the whole
    series from `start`, including post-2025 months. Single missing months are interpolated for the fit and
    stay missing in the output. Normalised to the unit's adjusted 2024Q4 average, like deseason()."""
    from statsmodels.tsa.seasonal import STL
    x = 100 * np.log(df[col].where(df[col] > 0)) if log else df[col].astype(float)
    out = pd.Series(np.nan, index=df.index)
    inwin = (df[date] >= start).values
    for u, idx in df.groupby(unit).indices.items():
        idx = idx[inwin[idx]]
        if len(idx) < 36:
            continue
        d = pd.Series(x.values[idx], index=pd.DatetimeIndex(df[date].values[idx])).sort_index()
        d = d.asfreq("MS")
        obs = d.notna()
        last = obs[obs].index.max()
        d = d.loc[:last]
        if obs.loc[:last].sum() < 36 or (~obs.loc[:last]).sum() > 3:
            continue
        filled = d.interpolate(limit_area="inside").bfill()
        res = STL(filled, period=12, robust=True).fit()
        adj = (d - res.seasonal)
        q4 = adj[(adj.index.year == 2024) & (adj.index.month >= 10)].dropna()
        if q4.empty:
            continue
        adj = adj - q4.mean()
        pos = pd.Series(idx, index=pd.DatetimeIndex(df[date].values[idx]))
        common = pos.index.intersection(adj.index)
        out.iloc[pos.loc[common].values] = adj.loc[common].values
    return out
