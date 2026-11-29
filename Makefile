PY = uv run python -m

.PHONY: all ingest build models figures app report test clean pages

all: ingest build models figures app report test

ingest:
	$(PY) fcl.ingest.geo
	$(PY) fcl.ingest.qcew
	-$(PY) fcl.ingest.laus  # needs BLS_API_KEY in .env; pipeline runs without it
	$(PY) fcl.ingest.ces
	$(PY) fcl.ingest.opm
	$(PY) fcl.ingest.ucfe
	$(PY) fcl.ingest.usaspending
	$(PY) fcl.ingest.housing
	-$(PY) fcl.ingest.trade  # needs CENSUS_API_KEY in .env; tariff control skipped without it

build:
	$(PY) fcl.build.timeline
	$(PY) fcl.build.exposure
	$(PY) fcl.build.outcomes
	$(PY) fcl.build.agency_state

models:
	$(PY) fcl.models.event_study
	$(PY) fcl.models.shift_share_iv
	$(PY) fcl.models.synth_dc
	$(PY) fcl.models.robustness
	$(PY) fcl.models.heterogeneity
	$(PY) fcl.models.contracts
	$(PY) fcl.models.ssiv_validity
	$(PY) fcl.models.synth_variants
	$(PY) fcl.models.seasonal_check

figures:
	$(PY) fcl.viz.figures
	$(PY) fcl.viz.maps

app:
	$(PY) fcl.viz.explorer

report:
	$(PY) fcl.viz.report_tables
	cd report && quarto render index.qmd

test:
	uv run pytest -q

clean:
	rm -rf data/processed/* figures/*

# GitHub Pages site (docs/): report as the home page, explorer under /explorer/.
pages: report app
	rm -rf docs && mkdir -p docs/explorer
	cp report/index.html docs/index.html
	cp -R app/. docs/explorer/
	touch docs/.nojekyll
