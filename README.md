# After the Cuts

**Local labour markets and the 2025 federal workforce reductions.** This project measures where federal civilian employment fell in 2025–26. Using each county's 2024 dependence on federal jobs as the exposure, it estimates the knock-on effects on local employment, unemployment and housing.

## Headline results (payroll data through March 2026, unemployment through September 2026)
- **Scale:** federal civilian employment excluding USPS fell about 330k between January 2025 and October 2026 (CES). The largest drop, about 165k, came in October 2025, when deferred resignations took effect.
- **Jobs located in exposed counties fell (robust).** 10 pp more federal dependence means about **0.9–1.3% lower total payroll employment** from October 2025 than in other counties of the same state. This holds weighting counties equally or by employment, with or without adjusting for pre-existing trends.
- **The clean evidence comes from defence (base-town) exposure.** Splitting federal jobs into defence, health (VA) and civilian agencies, defence exposure gives consistent effects (total employment −0.8 to −1.5% per 10 pp in all four specifications). Civilian-agency effects are partly confounded by pre-2025 trends around DC and state capitals (significant in three of four).
- **No private-sector spillovers:** total jobs fell roughly one-for-one with federal jobs (multiplier ≈ 1.0–1.3; 0.75 net of each county's 2022–24 trend), and private employment shows no effect once pre-trends are allowed for. The instrument's identifying variation comes mostly from defence-heavy counties (58%), and it is balanced on 2019–24 job growth. Variation in national agency cuts alone is too weak to identify the multiplier.
- **Unemployment rose slightly:** about +0.09–0.11 pp per 10 pp in three of four specifications (p = 0.006–0.05); no change in the unadjusted typical-county view.
- **Labour-force decline is not robust:** an apparent 0.4–0.6% drop mostly continues a pre-2025 trend.
- **Washington DC metro** vs a synthetic comparison: employment −2.2%, unemployment +0.5 pp, home values −1.0%. All are suggestive but within the placebo range (p = 0.12–0.19). Excluding federally heavy donor metros (also treated) widens the gaps (−3.0%, +0.8 pp; p = 0.06–0.10).
- **Checks:** results hold with a Census-based 2025 tariff-exposure control and with STL seasonal adjustment (total-employment effect 15–20% smaller but significant in all four specifications).
- **Housing:** listings rose faster in exposed counties from March to September 2025, then the gap closed; there is no significant price effect.
- **Contract cuts:** large terminations (≥ $250k) rose from $2.7bn (2024) to $4.5bn (2025), a quarter of it in the DC metro. Jobs in contractor-heavy industries (NAICS 5415–5417) fell about 10% in the DC metro vs 3% elsewhere. County regressions do not separate a termination effect from pre-existing trends, and the federal-employment effect is unchanged when contract measures are added.

These are early estimates and have not yet had outside review. Every method choice, robustness result and open question is collected for reviewers in [METHODS.md](METHODS.md).

**Read the report:** https://johnpospisil.github.io/federal-workforce-cuts/ · **County explorer:** https://johnpospisil.github.io/federal-workforce-cuts/explorer/

Source: [report/index.qmd](report/index.qmd) and [app/](app/). `make pages` refreshes the published copy in `docs/`.

## Reproduce
```bash
uv sync
echo "BLS_API_KEY=your_key" > .env        # free: https://data.bls.gov/registrationEngine/ (LAUS)
echo "CENSUS_API_KEY=your_key" >> .env    # free: https://api.census.gov/data/key_signup.html (tariff control)
make all          # ingest -> build -> models -> figures -> app -> report -> tests
```
To view the explorer, run `cd app && python3 -m http.server` and open http://localhost:8000.

## Layout
```
src/fcl/ingest/   qcew, laus, ces, opm, ucfe, usaspending, housing, trade, geo   (cached downloads -> data/raw)
src/fcl/build/    exposure, outcomes (county x month panel), seasonal adjustment, timeline
src/fcl/models/   event_study, shift_share_iv, synth_dc, robustness, heterogeneity, contracts, ssiv_validity, synth_variants, seasonal_check
src/fcl/viz/      theme, figures, maps, explorer (JSON export), report_tables
data/reference/   workforce_actions.csv (cited timeline)
tests/            data checks (QCEW vs CES, suppression, seasonal steps, metro sums) and pinned estimates
report/           Quarto article;  app/  static county explorer
```
First run downloads ~1.1 GB (cached in `data/raw/`; the contract-termination pull takes ~25 min). Later runs reuse the cache. Sources, coverage and caveats are in [DATA.md](DATA.md). The project measures economic effects and takes no position on the policy.
