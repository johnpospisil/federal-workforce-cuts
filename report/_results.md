### Table 1. Pooled difference-in-differences, Oct 2025 onward, per 10 pp of 2024 federal employment share

| Outcome | Typical county | Typical county, trend-adjusted | Typical worker | Typical worker, trend-adjusted |
|---|---|---|---|---|
| Unemployment rate (pp) | +0.02 (0.02) | +0.06** (0.03) | +0.09** (0.04) | +0.09** (0.05) |
| Labour force (%) | -0.37** (0.15) | -0.18 (0.19) | -0.56** (0.28) | +0.02 (0.23) |
| Resident employment, LAUS (%) | -0.39** (0.16) | -0.25 (0.20) | -0.65** (0.28) | -0.08 (0.24) |
| Federal jobs ex-USPS (pp of 2024 employment) | -0.69*** (0.13) | -0.89*** (0.18) | -0.76*** (0.08) | -1.04*** (0.10) |
| Private jobs (pp of 2024 employment) | -0.25 (0.39) | +0.02 (0.28) | -0.59** (0.25) | +0.19 (0.18) |
| Federal employment ex-USPS (%) | +4.15*** (1.60) | +4.63** (1.93) | +7.56*** (2.78) | +7.53*** (2.83) |
| Private employment (%) | -0.10 (0.68) | +0.15 (0.50) | -0.53* (0.31) | +0.22 (0.25) |
| Total employment (%) | -0.93*** (0.33) | -0.79*** (0.27) | -1.34*** (0.29) | -0.81*** (0.19) |
| Home values (%) | +0.01 (0.31) | -0.19 (0.34) | -0.03 (0.39) | +0.40 (0.44) |
| Active listings (%) | +0.66 (1.32) | +1.16 (3.49) | -1.55 (1.90) | -1.05 (4.19) |

*Typical county*: each county weighted equally. *Typical worker*: weighted by 2024 employment. *Trend-adjusted*: adds exposure × linear month trend estimated from the pre-period, so estimates measure departures from pre-existing trends. County and state × month fixed effects; standard errors clustered by state. \* p<0.10, \*\* p<0.05, \*\*\* p<0.01. Jan–Sep 2025 coefficients are estimated separately (in `did_main.parquet`).

### Table 2. Local multipliers (long differences, Oct 2025 – latest vs 2024Q4)

| Outcome | Estimator | Instrument | Controls / sample | Weights | Estimate (SE) | First-stage F | N |
|---|---|---|---|---|---|---|---|
| Private jobs | OLS | – | none | none | -0.01 (0.21) | – | 3,113 |
| Private jobs | 2SLS | 2024 federal share | none | none | +0.14 (0.33) | 24 | 3,113 |
| Private jobs | 2SLS | 2024 federal share | mfg_share24,contract_chg_pw_k | none | +0.10 (0.30) | 25 | 3,113 |
| Private jobs | 2SLS | 2024 federal share | none | 2024 employment | +0.23 (0.18) | 105 | 3,113 |
| Private jobs | 2SLS | Shift-share (agency mix) | none | none | +0.07 (0.29) | 46 | 3,113 |
| Private jobs | 2SLS | Shift-share (agency mix) | mfg_share24,contract_chg_pw_k | none | +0.05 (0.27) | 46 | 3,113 |
| Private jobs | 2SLS | Shift-share (agency mix) | none | 2024 employment | +0.28* (0.17) | 174 | 3,113 |
| Total jobs | OLS | – | none | none | +0.95*** (0.21) | – | 3,113 |
| Total jobs | 2SLS | 2024 federal share | none | none | +1.14*** (0.38) | 24 | 3,113 |
| Total jobs | 2SLS | 2024 federal share | mfg_share24,contract_chg_pw_k | none | +1.10*** (0.33) | 25 | 3,113 |
| Total jobs | 2SLS | 2024 federal share | none | 2024 employment | +1.22*** (0.20) | 105 | 3,113 |
| Total jobs | 2SLS | Shift-share (agency mix) | none | none | +0.99*** (0.29) | 46 | 3,113 |
| Total jobs | 2SLS | Shift-share (agency mix) | mfg_share24,contract_chg_pw_k | none | +0.98*** (0.27) | 46 | 3,113 |
| Total jobs | 2SLS | Shift-share (agency mix) | none | 2024 employment | +1.26*** (0.19) | 174 | 3,113 |
| Private jobs | 2SLS | 2024 federal share | excl. DC metro | none | +0.17 (0.34) | 22 | 3,090 |
| Total jobs | 2SLS | 2024 federal share | excl. DC metro | none | +1.17*** (0.39) | 22 | 3,090 |
| Private jobs | 2SLS | 2024 federal share | net of own 2022-24 trend | none | -0.22 (0.30) | 24 | 3,112 |
| Private jobs | 2SLS | Shift-share (agency mix) | net of own 2022-24 trend | none | -0.21 (0.32) | 46 | 3,112 |
| Total jobs | 2SLS | 2024 federal share | net of own 2022-24 trend | none | +0.76*** (0.28) | 24 | 3,112 |
| Total jobs | 2SLS | Shift-share (agency mix) | net of own 2022-24 trend | none | +0.74** (0.30) | 46 | 3,112 |
| Total jobs | 2SLS | Shift-share, federal share as control | agency-mix variation only | none | -0.01 (0.61); shock-level SE 0.40 | 8 | – |
| Private jobs | 2SLS | Shift-share, federal share as control | agency-mix variation only | none | -0.41 (0.62); shock-level SE 0.36 | 8 | – |

Estimate = jobs changed per federal job changed. State fixed effects; SEs clustered by state. 'Net of own 2022-24 trend' subtracts each county's 2022-24 job change, scaled to the post-period horizon. The last two rows identify the multiplier only from differences in national cuts across agency types (Borusyak, Hull & Jaravel 2022); shock-level SE follows Adão, Kolesár & Morales (2019).


### Table 2b. Shift-share instrument checks

| Check | Federal share | Shift-share (agency mix) | Shift-share, federal share as control |
|---|---|---|---|
| Largest Rotemberg weights (NAICS) | 928 58%; 622 9%; 924 9% | 928 54%; 924 14%; other 8% | – |
| First-stage F | 24 | 46 | 7.7 (effective shocks 7.8 of 20) |
| Weak-IV-robust 95% CI, total jobs (Anderson-Rubin) | [0.56, 2.25] | – | [-1.89, 1.48] |
| Weak-IV-robust 95% CI, private jobs (Anderson-Rubin) | [-0.39, 1.09] | – | [-1.84, 1.61] |
| Balance: private job change 2019-24 (SD per SD) | -0.04 (0.03) | +0.02 (0.02) | -0.03 (0.03) |
| Balance: total job change 2019-24 (SD per SD) | -0.03 (0.03) | +0.02 (0.02) | -0.03 (0.03) |
| Balance: federal job change 2019-24 (SD per SD) | +0.24*** (0.09) | -0.23*** (0.08) | +0.00 (0.11) |
| Balance: unemployment change 2019-24 (SD per SD) | -0.03* (0.02) | +0.06** (0.02) | +0.07*** (0.02) |
| Balance: contractor-industry share (SD per SD) | +0.17*** (0.06) | -0.17** (0.07) | -0.01 (0.03) |
| Balance: manufacturing share (SD per SD) | -0.11*** (0.01) | +0.12*** (0.02) | +0.03* (0.02) |
| Placebo: private job change 2022-24 (2SLS on post-2025 federal change) | +0.66 (0.54) | +0.52 (0.40) | -0.43 (0.88) |
| Placebo: total job change 2022-24 (2SLS on post-2025 federal change) | +0.70 (0.60) | +0.47 (0.44) | -1.06 (1.02) |

Balance rows: within-state regression of the standardised characteristic on the standardised instrument (third column: instrument residualised on the federal share). Placebo rows should be zero under a valid design.

### Table 3. Robustness: Oct 2025+ coefficient per 10 pp exposure

| Specification | Federal jobs ex-USPS (pp of 2024 employment) | Private jobs (pp of 2024 employment) | Total employment (%) | Unemployment rate (pp) | Labour force (%) | Resident employment, LAUS (%) | Home values (%) |
|---|---|---|---|---|---|---|---|
| Main | -0.69*** (0.13) | -0.25 (0.39) | -0.93*** (0.33) | +0.02 (0.02) | -0.37** (0.15) | -0.39** (0.16) | +0.01 (0.31) |
| Excl. DC metro | -0.68*** (0.13) | -0.29 (0.39) | -0.96*** (0.32) | +0.01 (0.02) | -0.36** (0.15) | -0.37** (0.16) | +0.01 (0.32) |
| 2023 exposure | -0.71*** (0.12) | -0.18 (0.39) | -0.87*** (0.33) | +0.01 (0.02) | -0.35** (0.15) | -0.37** (0.16) | +0.02 (0.31) |
| + tariff (mfg) & contract controls | -0.69*** (0.13) | -0.31 (0.37) | -0.99*** (0.28) | +0.01 (0.02) | -0.42*** (0.14) | -0.44*** (0.15) | +0.30 (0.30) |
| + contract terminations (2025 excess) | -0.69*** (0.13) | -0.25 (0.39) | -0.93*** (0.33) | +0.02 (0.02) | -0.37** (0.15) | -0.39** (0.16) | +0.00 (0.31) |
| + tariff exposure (Census duties) | -0.69*** (0.13) | -0.29 (0.39) | -0.96*** (0.32) | +0.02 (0.03) | -0.40*** (0.15) | -0.42*** (0.16) | +0.22 (0.30) |
| + tariff exposure & mfg share | -0.69*** (0.13) | -0.33 (0.38) | -1.00*** (0.31) | +0.02 (0.02) | -0.45*** (0.15) | -0.47*** (0.16) | +0.36 (0.30) |
| Employment-weighted | -0.76*** (0.08) | -0.59** (0.25) | -1.34*** (0.29) | +0.09** (0.04) | -0.56** (0.28) | -0.65** (0.28) | -0.03 (0.39) |
| Drop shutdown months | -0.73*** (0.14) | -0.25 (0.41) | -0.98*** (0.34) | +0.01 (0.03) | -0.40** (0.15) | -0.41** (0.16) | -0.04 (0.33) |
| Drop counties with reporting breaks | -0.76*** (0.10) | -0.10 (0.28) | -0.86*** (0.25) | +0.03 (0.02) | -0.48*** (0.17) | -0.50*** (0.17) | +0.05 (0.29) |
| Drop top 1% exposure | -0.76*** (0.08) | -0.44 (0.44) | -1.26*** (0.46) | +0.06* (0.03) | -0.66** (0.27) | -0.72** (0.28) | -0.21 (0.52) |
| Placebo event Jan 2024 | +0.18** (0.08) | -0.14 (0.26) | -0.02 (0.26) | -0.03* (0.02) | -0.03 (0.15) | -0.00 (0.15) | +0.18 (0.16) |

### Table 4. Washington DC metro synthetic control

| Outcome | DC minus synthetic, Oct 2025+ | Placebo p-value | Main donors (weight) |
|---|---|---|---|
| Total employment (%) | -2.25 | 0.12 (of 42 metros) | Columbus 0.27; Baltimore-Columbia-Towson 0.24; New York-Newark-Jersey City 0.20; Portland-Vancouver-Hillsboro 0.13; Seattle-Tacoma-Bellevue 0.08; Los Angeles-Long Beach-Anaheim 0.07 |
| Private employment (%) | -1.04 | 0.39 (of 41 metros) | New York-Newark-Jersey City 0.37; Columbus 0.17; Los Angeles-Long Beach-Anaheim 0.14; Portland-Vancouver-Hillsboro 0.11; Seattle-Tacoma-Bellevue 0.11; Baltimore-Columbia-Towson 0.10 |
| Unemployment rate (pp) | +0.52 | 0.12 (of 42 metros) | Baltimore-Columbia-Towson 0.20; Providence-Warwick 0.12; San Antonio-New Braunfels 0.12; Virginia Beach-Chesapeake-Norfolk 0.07; Minneapolis-St. Paul-Bloomington 0.07; Phoenix-Mesa-Chandler 0.05 |
| Home values (%) | -1.05 | 0.19 (of 42 metros) | Baltimore-Columbia-Towson 0.51; Seattle-Tacoma-Bellevue 0.17; Minneapolis-St. Paul-Bloomington 0.16; Virginia Beach-Chesapeake-Norfolk 0.13 |

### Table 4b. DC synthetic control under alternative designs (DC minus synthetic, Oct 2025+; placebo p)

| Design | Donors | Total employment (%) | Private employment (%) | Unemployment rate (pp) | Home values (%) |
|---|---|---|---|---|---|
| Main (donors >= 700k jobs, fit 2023-24) | 41 | -2.25 (p=0.12; pre-fit 0.06) | -1.04 (p=0.39; pre-fit 0.06) | +0.52 (p=0.12; pre-fit 0.01) | -1.05 (p=0.19; pre-fit 0.01) |
| + match industry mix and size | 41 | -3.50 (p=0.19; pre-fit 0.22) | -1.26 (p=0.54; pre-fit 0.19) | +0.67 (p=0.50; pre-fit 0.10) | -0.95 (p=0.81; pre-fit 0.46) |
| Donors >= 1M jobs | 35 | -2.24 (p=0.17; pre-fit 0.06) | -1.07 (p=0.34; pre-fit 0.06) | +0.38 (p=0.14; pre-fit 0.01) | -1.29 (p=0.14; pre-fit 0.01) |
| Drop federally heavy donors | 30 | -2.98 (p=0.10; pre-fit 0.07) | -1.04 (p=0.40; pre-fit 0.06) | +0.83 (p=0.06; pre-fit 0.02) | -2.43 (p=0.26; pre-fit 0.02) |
| Fit on 2024 only | 41 | -2.31 (p=0.26; pre-fit 0.06) | -1.20 (p=0.37; pre-fit 0.04) | +0.53 (p=0.10; pre-fit 0.01) | -1.15 (p=0.17; pre-fit 0.01) |

Pre-fit = root mean squared DC-minus-synthetic gap over the fitting window. Federally heavy donors = top quarter of donor metros by 2024 federal ex-USPS employment share.


### Table 8. Seasonal-adjustment cross-check: main method vs STL, Oct 2025 onward, per 10 pp

| Outcome | Method | Typical county | Typical county, trend-adj. | Typical worker | Typical worker, trend-adj. |
|---|---|---|---|---|---|
| Unemployment rate (pp) | Month effects + trend, 2023-24 | +0.02 (0.02) | +0.06** (0.03) | +0.09** (0.04) | +0.09** (0.05) |
| Unemployment rate (pp) | STL, 2022 onward | +0.02 (0.02) | +0.09*** (0.02) | +0.09** (0.04) | +0.09* (0.05) |
| Labour force (%) | Month effects + trend, 2023-24 | -0.37** (0.15) | -0.18 (0.19) | -0.56** (0.28) | +0.02 (0.23) |
| Labour force (%) | STL, 2022 onward | -0.33** (0.15) | -0.20 (0.18) | -0.57** (0.28) | -0.14 (0.20) |
| Federal jobs ex-USPS (pp of 2024 employment) | Month effects + trend, 2023-24 | -0.69*** (0.13) | -0.89*** (0.18) | -0.76*** (0.08) | -1.04*** (0.10) |
| Federal jobs ex-USPS (pp of 2024 employment) | STL, 2022 onward | -0.55*** (0.12) | -0.74*** (0.17) | -0.51*** (0.08) | -0.73*** (0.10) |
| Private jobs (pp of 2024 employment) | Month effects + trend, 2023-24 | -0.25 (0.39) | +0.02 (0.28) | -0.59** (0.25) | +0.19 (0.18) |
| Private jobs (pp of 2024 employment) | STL, 2022 onward | -0.25 (0.40) | -0.01 (0.25) | -0.60** (0.26) | -0.02 (0.18) |
| Total employment (%) | Month effects + trend, 2023-24 | -0.93*** (0.33) | -0.79*** (0.27) | -1.34*** (0.29) | -0.81*** (0.19) |
| Total employment (%) | STL, 2022 onward | -0.74** (0.35) | -0.56** (0.24) | -1.09*** (0.30) | -0.68*** (0.20) |

STL (robust, period 12) is fitted per county on the whole series, including post-2025 months.


### Table 6. Effects by type of federal job, Oct 2025 onward, per 10 pp of that type's 2024 employment share

| Outcome | Agency type (national change) | Typical county | Typical county, trend-adj. | Typical worker | Typical worker, trend-adj. |
|---|---|---|---|---|---|
| Federal jobs ex-USPS (pp of 2024 employment) | Defence (-10%) | -0.94*** (0.07) | -1.25*** (0.24) | -0.73*** (0.08) | -1.00*** (0.13) |
| Federal jobs ex-USPS (pp of 2024 employment) | Health (mostly VA) (-7%) | -0.36 (0.23) | -0.81** (0.33) | -0.47*** (0.16) | -0.99*** (0.15) |
| Federal jobs ex-USPS (pp of 2024 employment) | Civilian agencies (-15%) | -0.46* (0.27) | -0.40* (0.21) | -1.08*** (0.27) | -1.20*** (0.21) |
| Total employment (%) | Defence (-10%) | -0.80** (0.36) | -1.39*** (0.25) | -0.82*** (0.26) | -1.09*** (0.20) |
| Total employment (%) | Health (mostly VA) (-7%) | +0.25 (0.52) | -0.67 (0.51) | -1.74* (1.03) | +1.10 (0.99) |
| Total employment (%) | Civilian agencies (-15%) | -1.57*** (0.51) | +0.02 (0.68) | -2.94*** (0.64) | -1.06* (0.56) |
| Private jobs (pp of 2024 employment) | Defence (-10%) | +0.25 (0.30) | -0.10 (0.27) | -0.04 (0.23) | -0.07 (0.17) |
| Private jobs (pp of 2024 employment) | Health (mostly VA) (-7%) | +0.37 (0.48) | -0.03 (0.44) | -1.82* (0.94) | +1.93** (0.96) |
| Private jobs (pp of 2024 employment) | Civilian agencies (-15%) | -1.18** (0.60) | +0.24 (0.66) | -1.75*** (0.57) | -0.02 (0.56) |
| Unemployment rate (pp) | Defence (-10%) | +0.03* (0.02) | +0.11*** (0.04) | +0.04 (0.04) | +0.10* (0.06) |
| Unemployment rate (pp) | Health (mostly VA) (-7%) | +0.08 (0.05) | +0.01 (0.09) | +0.14 (0.10) | -0.05 (0.18) |
| Unemployment rate (pp) | Civilian agencies (-15%) | -0.03 (0.06) | +0.02 (0.06) | +0.21** (0.10) | +0.15 (0.14) |
| Labour force (%) | Defence (-10%) | -0.48** (0.22) | -0.66*** (0.17) | -0.31 (0.24) | -0.32** (0.16) |
| Labour force (%) | Health (mostly VA) (-7%) | +0.32 (0.39) | +0.46 (0.51) | -0.70 (0.80) | +1.75* (0.96) |
| Labour force (%) | Civilian agencies (-15%) | -0.48 (0.34) | +0.28 (0.57) | -1.33* (0.78) | +0.05 (0.71) |

All three exposures enter one regression. Defence = NAICS 928, 336, 455, 445, 713, 624, 611, 5413; health = 622, 621; civilian = remainder of federal ex-USPS. National change = 2024Q4 to 2026Q1 (QCEW).


### Table 7. Contract terminations and contractor dependence, Oct 2025 onward

| Outcome | Treatment | Typical county | Typical county, trend-adj. | Typical worker | Typical worker, trend-adj. |
|---|---|---|---|---|---|
| Contractor-industry jobs (pp of 2024 emp.) | Federal share, alone (per 10 pp) | -0.02 (0.11) | +0.03 (0.07) | -0.15*** (0.06) | -0.05 (0.07) |
| Contractor-industry jobs (pp of 2024 emp.) | Federal share, with contract measures (per 10 pp) | +0.05 (0.10) | +0.09 (0.07) | +0.00 (0.05) | +0.10 (0.10) |
| Contractor-industry jobs (pp of 2024 emp.) | 2025 terminations (per $100/worker) | -0.02 (0.03) | -0.06** (0.03) | -0.05*** (0.02) | -0.17* (0.09) |
| Contractor-industry jobs (pp of 2024 emp.) | Terminations above 2024 (per $100/worker) | -0.02 (0.03) | -0.02 (0.03) | -0.01 (0.05) | -0.02 (0.06) |
| Contractor-industry jobs (pp of 2024 emp.) | Net obligation change (per $1k/worker) | +0.00 (0.00) | -0.00 (0.01) | +0.01 (0.01) | +0.00 (0.00) |
| Contractor-industry jobs (pp of 2024 emp.) | Contractor-industry share (per 5 pp) | -0.23*** (0.04) | -0.16*** (0.04) | -0.30*** (0.08) | -0.11 (0.08) |
| Contractor-industry jobs (pp of 2024 emp.) | Terminations x DC metro | -0.02 (0.24) | +0.24** (0.11) | +0.06 (0.30) | +0.02 (0.11) |
| Contractor-industry jobs (pp of 2024 emp.) | Contractor share x DC metro | -0.20* (0.10) | -0.27*** (0.08) | -0.22 (0.14) | -0.04 (0.10) |
| Private jobs (pp of 2024 employment) | Federal share, alone (per 10 pp) | -0.25 (0.39) | +0.02 (0.28) | -0.59** (0.25) | +0.19 (0.18) |
| Private jobs (pp of 2024 employment) | Federal share, with contract measures (per 10 pp) | -0.39 (0.35) | -0.15 (0.31) | -0.36 (0.25) | +0.16 (0.16) |
| Private jobs (pp of 2024 employment) | 2025 terminations (per $100/worker) | +0.24 (0.29) | +0.58 (0.42) | -0.22 (0.15) | +0.01 (0.17) |
| Private jobs (pp of 2024 employment) | Terminations above 2024 (per $100/worker) | +0.16 (0.28) | +0.61 (0.50) | +0.06 (0.20) | -0.02 (0.17) |
| Private jobs (pp of 2024 employment) | Net obligation change (per $1k/worker) | -0.01 (0.03) | -0.05 (0.04) | -0.03 (0.03) | -0.00 (0.02) |
| Private jobs (pp of 2024 employment) | Contractor-industry share (per 5 pp) | +0.55 (0.35) | +0.39 (0.49) | -0.37 (0.24) | +0.67* (0.37) |
| Private jobs (pp of 2024 employment) | Terminations x DC metro | -1.49*** (0.28) | -3.01*** (1.05) | +0.77 (1.03) | -0.95** (0.43) |
| Private jobs (pp of 2024 employment) | Contractor share x DC metro | +1.25*** (0.41) | +1.90** (0.87) | -0.43 (0.58) | -0.25 (0.39) |
| Total employment (%) | Federal share, alone (per 10 pp) | -0.93*** (0.33) | -0.79*** (0.27) | -1.34*** (0.29) | -0.81*** (0.19) |
| Total employment (%) | Federal share, with contract measures (per 10 pp) | -1.03*** (0.28) | -0.89*** (0.28) | -1.02*** (0.27) | -0.82*** (0.19) |
| Total employment (%) | 2025 terminations (per $100/worker) | -0.15 (0.53) | +0.10 (0.57) | -0.30 (0.19) | -0.05 (0.19) |
| Total employment (%) | Terminations above 2024 (per $100/worker) | -0.22 (0.47) | +0.09 (0.60) | +0.03 (0.21) | -0.10 (0.19) |
| Total employment (%) | Net obligation change (per $1k/worker) | -0.01 (0.03) | -0.06 (0.04) | -0.04 (0.04) | +0.01 (0.02) |
| Total employment (%) | Contractor-industry share (per 5 pp) | +0.94** (0.40) | +0.64 (0.43) | -0.38 (0.26) | +0.76** (0.36) |
| Total employment (%) | Terminations x DC metro | -0.90* (0.53) | -2.20** (0.99) | +1.17 (1.19) | -0.62** (0.25) |
| Total employment (%) | Contractor share x DC metro | +0.40 (0.43) | +1.14 (0.76) | -0.93 (0.63) | -0.51 (0.36) |
| Unemployment rate (pp) | Federal share, alone (per 10 pp) | +0.02 (0.02) | +0.06** (0.03) | +0.09** (0.04) | +0.09** (0.05) |
| Unemployment rate (pp) | Federal share, with contract measures (per 10 pp) | +0.00 (0.02) | +0.06** (0.03) | +0.08** (0.03) | +0.07 (0.04) |
| Unemployment rate (pp) | 2025 terminations (per $100/worker) | +0.00 (0.01) | -0.00 (0.03) | -0.02 (0.03) | +0.02 (0.04) |
| Unemployment rate (pp) | Terminations above 2024 (per $100/worker) | -0.01 (0.01) | +0.00 (0.03) | -0.04 (0.04) | -0.01 (0.04) |
| Unemployment rate (pp) | Net obligation change (per $1k/worker) | +0.00 (0.00) | -0.00 (0.00) | +0.00 (0.00) | +0.00 (0.00) |
| Unemployment rate (pp) | Contractor-industry share (per 5 pp) | +0.08** (0.03) | +0.03 (0.05) | +0.03 (0.03) | -0.02 (0.05) |
| Unemployment rate (pp) | Terminations x DC metro | +0.01 (0.02) | -0.00 (0.04) | +0.03 (0.06) | +0.03 (0.05) |
| Unemployment rate (pp) | Contractor share x DC metro | -0.00 (0.04) | +0.09* (0.05) | +0.01 (0.05) | +0.06 (0.05) |

Terminations: FPDS E/F/N/X de-obligations of $250k or more; 950 actions ($2.7bn) in 2024 and 1,619 ($4.5bn) in 2025, 26% of 2025 dollars in the DC metro. Every row except 'alone' comes from a regression that also includes the federal share. Contractor-industry jobs: private NAICS 5415/5416/5417, counties with undisclosed cells excluded.


### Table 5. Largest agency headcount changes (OPM), Dec 2024 to latest snapshot

| Agency | Change | % |
|---|---|---|
| Department Of The Army | -42,614 | -19.1% |
| Department Of Treasury | -34,000 | -29.0% |
| Department Of Veterans Affairs | -31,225 | -6.5% |
| Department Of Defense | -23,123 | -14.5% |
| Department Of The Air Force | -22,964 | -13.2% |
| Department Of The Navy | -20,763 | -9.4% |
| Department Of Health And Human Services | -20,076 | -21.6% |
| Department Of Agriculture | -14,138 | -15.5% |
| Department Of Justice | -9,435 | -8.0% |
| Social Security Administration | -8,232 | -14.2% |
| Department Of Commerce | -7,504 | -15.4% |
| Department Of Homeland Security | -5,427 | -2.3% |
| General Services Administration | -5,169 | -38.6% |
| Department Of Transportation | -4,708 | -8.2% |
