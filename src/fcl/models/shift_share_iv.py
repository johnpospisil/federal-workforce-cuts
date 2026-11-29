"""Local multipliers via shift-share IV (long differences, county cross-section).

  dPriv_c = beta * dFed_c + state FE + controls + e_c,   dFed_c instrumented.

dX_c = mean over post months (Oct 2025 - latest QCEW) of (X_ct - X_c,2024 same month) / E_c,2024 * 100,
i.e. job changes as % of 2024 county employment. Instruments:
  - share : 2024 federal ex-USPS share of employment
  - bartik: predicted federal change from county NAICS agency-type mix x national NAICS growth
beta = private jobs gained/lost per federal job lost (multiplier on private employment); the total
employment version gives the total local multiplier (1 + private spillover).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from linearmodels.iv import IV2SLS

from fcl.paths import PROCESSED

POST = "2025-10-01"


def long_diff(post_start: str = POST, exclude_dc: bool = False) -> pd.DataFrame:
    p = pd.read_parquet(PROCESSED / "panel_county_month.parquet")
    e = pd.read_parquet(PROCESSED / "exposure.parquet")
    d = (p[p.date >= post_start].groupby("fips")
         [["chg_emp_fed_xusps_pct_emp", "chg_emp_private_pct_emp", "chg_emp_total_pct_emp"]].mean())
    d = d.join(e.set_index("fips")[["fed_xusps_share24", "bartik_fed", "mfg_share24", "contracts_pw24",
                                    "contract_chg_pw", "emp_total24", "state_fips", "dc_metro", "county_name",
                                    "state", "fed_share24"]], how="inner")
    d = d.rename(columns={"chg_emp_fed_xusps_pct_emp": "dfed", "chg_emp_private_pct_emp": "dpriv",
                          "chg_emp_total_pct_emp": "dtot"})
    d["share"] = 100 * d.fed_xusps_share24
    d["contract_chg_pw_k"] = d.contract_chg_pw / 1000
    d = d.replace([np.inf, -np.inf], np.nan).dropna(subset=["dfed", "dpriv", "dtot", "share", "bartik_fed"])
    # Winsorise the noisy outcomes (tiny counties) at 0.5/99.5 pct. The treatment (dfed) is NOT trimmed:
    # its tails are the most federally exposed counties, which the design needs.
    for c in ["dpriv", "dtot"]:
        lo, hi = d[c].quantile([0.005, 0.995])
        d[c] = d[c].clip(lo, hi)
    if exclude_dc:
        d = d[~d.dc_metro]
    return d


def iv(d: pd.DataFrame, y: str, inst: str, controls=(), weights: str | None = None) -> dict:
    st = pd.get_dummies(d.state_fips, prefix="st", drop_first=True, dtype=float)
    exog = pd.concat([pd.Series(1.0, index=d.index, name="const"), st, d[list(controls)]], axis=1)
    m = IV2SLS(d[y], exog, d["dfed"], d[[inst]], weights=d[weights] if weights else None)
    r = m.fit(cov_type="clustered", clusters=d.state_fips.astype("category").cat.codes)
    fs = r.first_stage.diagnostics
    return {"y": y, "inst": inst, "controls": ",".join(controls) or "none", "weights": weights or "none",
            "beta": r.params["dfed"], "se": r.std_errors["dfed"], "n": int(r.nobs),
            "first_stage_F": float(fs["f.stat"].iloc[0])}


def ols(d: pd.DataFrame, y: str) -> dict:
    st = pd.get_dummies(d.state_fips, prefix="st", drop_first=True, dtype=float)
    exog = pd.concat([pd.Series(1.0, index=d.index, name="const"), st, d[["dfed"]]], axis=1)
    r = IV2SLS(d[y], exog, None, None).fit(cov_type="clustered", clusters=d.state_fips.astype("category").cat.codes)
    return {"y": y, "inst": "OLS", "controls": "none", "weights": "none", "beta": r.params["dfed"],
            "se": r.std_errors["dfed"], "n": int(r.nobs), "first_stage_F": np.nan}


def main():
    d = long_diff()
    d.to_parquet(PROCESSED / "long_diff.parquet")
    rows = []
    for y in ["dpriv", "dtot"]:
        rows.append(ols(d, y))
        for inst in ["share", "bartik_fed"]:
            rows.append(iv(d, y, inst))
            rows.append(iv(d, y, inst, controls=("mfg_share24", "contract_chg_pw_k")))
            rows.append(iv(d, y, inst, weights="emp_total24"))
    dx = long_diff(exclude_dc=True)
    for y in ["dpriv", "dtot"]:
        r = iv(dx, y, "share")
        r["controls"] = "excl. DC metro"
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_parquet(PROCESSED / "iv_results.parquet", index=False)
    print(f"counties={len(d):,}")
    print(t.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
