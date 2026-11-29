# Project 26: What Happened Where Federal Jobs Were Cut?

**Backlog ID:** PO-3 · **Difficulty:** Medium · **Data access:** Open · **Estimated time:** 6 weeks

**Working title:** *After the Cuts: Local Labour Markets and the 2025 Federal Workforce Reductions*

**One-sentence pitch:** Measure where federal civilian employment fell in 2025–26 and, using each county's pre-2025 dependence on federal jobs as the exposure, estimate the knock-on effects on local unemployment, private-sector jobs, wages and housing markets.

---

## 0. Day-one access check
- [ ] Download BLS QCEW county files (federal government ownership code) for 2023–latest; note the release lag (about 5–6 months).
- [ ] Download LAUS county unemployment rates (monthly).
- [ ] Check OPM workforce data: FedScope was replaced by a new OPM workforce data site in 2025. **Check what's published and at what geography.**
- [ ] Pull DOL weekly unemployment claims for former federal employees (UCFE) by state.
- [ ] Note gaps in federal statistics caused by the late-2025 government shutdown. **Check which releases were delayed or skipped.**

## 1. The question

**Primary:** In counties where federal jobs made up a larger share of employment in 2024, did total employment and unemployment change more after the 2025 federal workforce reductions than in less exposed counties?

**Secondary:**
- **Spillovers:** did private employment fall too (local multiplier effects), or did private employers absorb former federal workers?
- **Contractors:** did cancelled federal contracts (USAspending.gov) add to the effect, especially in the DC region?
- **Housing:** did home listings and prices change in highly exposed metros (DC suburbs and others)?
- **Which agencies, where:** a map of federal job changes by agency and location, beyond the DC area (federal jobs are mostly outside DC).

**A finding that would be wrong if:** exposed and less exposed counties show parallel employment and unemployment trends after 2025.

## 2. Why now
- The 2025 reductions (deferred resignations, reductions in force, probationary firings, hiring freezes) were the largest cuts to the federal civilian workforce in decades. **Check the latest official totals.**
- Most coverage focuses on DC; most federal workers are elsewhere (military bases, VA hospitals, IRS centres, national parks). A county-level picture is new.
- The method (shift-share exposure) is standard and credible, and the data is open.

## 3. Data sources

| Source | What it gives you | Grain | Where |
|---|---|---|---|
| **BLS QCEW** | Employment and wages by ownership (federal, state, local, private) and industry | county × quarter/month | bls.gov/cew (open) |
| **BLS LAUS** | Unemployment rate, labour force | county × month | bls.gov/lau |
| **BLS CES** | Federal employment nationally and by state | state × month | bls.gov/ces |
| **OPM workforce data** | Federal employees by agency, location, occupation | agency × location | OPM's workforce data site (check) |
| **DOL UCFE claims** | Unemployment claims by former federal employees | state × week | oui.doleta.gov |
| **USAspending.gov** | Federal contracts and grants by place of performance, including terminations | award | api.usaspending.gov (open) |
| **Realtor.com / Zillow** | Listings, prices | metro / county × month | Public research data |

## 4. Building the dataset

1. **Exposure:** county federal share of employment (QCEW 2024 average), also split by agency type where OPM data allows.
2. **Outcomes:** QCEW total, private and federal employment; LAUS unemployment; housing measures.
3. **Contract exposure:** contract dollars per worker in 2024 by place of performance; terminated contracts in 2025.
4. **Timeline:** cited dates of major workforce actions (deferred resignation offers, RIF notices, court injunctions, separation dates).
5. **Checks:** QCEW federal totals vs CES national; account for QCEW's disclosure suppression in small counties.

## 5. Method

- **Event study:** county outcomes on exposure × month relative to early 2025, with county and state × month fixed effects (so comparisons are within states).
- **Local multipliers:** regress private employment changes on federal employment changes, using exposure as an instrument (shift-share IV).
- **DC region:** synthetic control for the DC metro using other large metros.

### Robustness
- Controls for other 2025 shocks (tariff exposure by county industry mix, the government shutdown).
- Excluding the DC metro; different exposure definitions (2023 vs 2024).
- Placebo: pre-2025 "events".

### What you won't claim
A judgement on the policy. Measure economic effects; leave the value judgement to readers.

## 6. Charts

| # | Chart | Purpose |
|---|---|---|
| **Hero** | **Event study: unemployment in high- vs low-exposure counties, monthly 2024–today** | The headline |
| 2 | Map: county federal-job dependence and change | Where federal jobs are |
| 3 | Federal employment by agency (change), slope chart | Who cut most |
| 4 | Private vs federal job changes by county (scatter) | Spillovers |
| 5 | DC metro synthetic control | The regional story |

**Interactive:** pick a county and see its federal job share and trends.

## 7. Repo skeleton

```
federal-cuts-local/
  README.md, DATA.md, Makefile, pyproject.toml, uv.lock
  src/fcl/
    ingest/qcew.py, laus.py, ces.py, opm.py, ucfe.py, usaspending.py, housing.py
    build/exposure.py, outcomes.py, timeline.py
    models/event_study.py, shift_share_iv.py, synth_dc.py
    viz/theme.py, figures.py, maps.py
  data/reference/workforce_actions.csv (cited)
  tests/          # QCEW vs CES totals, suppression handling, pinned estimates
  report/index.qmd
  app/
```

## 8. Milestones

| Week | Deliverable |
|---|---|
| 1 | Data ingest; exposure measures |
| 2 | Outcomes panel; timeline |
| 3 | Event study; hero chart v1 |
| 4 | Multiplier IV; DC synthetic control |
| 5 | Robustness; article + county explorer |
| 6 | Review by a labour economist; publish |

## 9. Distribution
- Local reporters in exposed counties (bases, VA hubs, IRS centres), economics Twitter/Bluesky, r/fednews, r/economics, r/washingtondc.
- Non-partisan framing throughout.

## 10. Risks and mitigations

| Risk | Mitigation |
|---|---|
| QCEW lag | Use LAUS and UCFE for timely signals; update when QCEW arrives |
| Shutdown gaps in data | Document and mark affected months |
| Confounding shocks | State × month fixed effects; tariff exposure control |
| Politically charged topic | Neutral wording; publish code and data |

## 11. Stretch goals
- Effects on local government services (e.g. National Park visitation, Social Security field office wait times, where data exists).
- Migration out of the DC area (IRS migration data, USPS change-of-address where available).
- Monthly tracker.
