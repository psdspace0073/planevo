# Architecture: EV Infra Map India, Karnataka prediction and decision engine

## 1. System overview

The project has three layers. Each layer reads only what the layer below has written.

```
LAYER A: SOURCE DATA (data/raw, unchanged; gitignored)
  VAHAN dashboard exports (S29), India Data Portal VAHAN (S24, S27), BEE charger list PDF (S15),
  OSM extracts (S10, S21, S22), Census 2011 boundaries (S20), LGD codes (S06), Transport Dept
  annual report (S30), MoP EVCI guidelines 2024 (S33), PM E-DRIVE guidelines + FAQ (S34)
        │   src/evinfra/ingestion/*  (fetchers, PDF/PBF readers)
        │   src/evinfra/analysis/*   (builders: one script per register dataset)
        ▼
LAYER B: REGISTER DATASETS (data/processed, data/interim; gitignored; rebuilt by scripts)
  S35 BEV by RTO x class x month   S18/S19 BEE rows/sites   S11 OSM chargers   S23 OSM layers
  S26 VAHAN (S24) RTO x month      S09 district indicators  S16 all-India BEE rows
  configs/ka_rto_district_crosswalk.csv (official grouping, S30/S31)
  outputs/gap_analysis/charging_inventory.json (OCM S13 records, Day 3 export)
        │
        ▼   src/evinfra/prediction/pipeline.py   (this build: the prediction and decision engine)
LAYER C: ENGINE OUTPUTS (outputs/prediction/*.json, *.geojson; versioned)
        │
        ▼   index.html + src/app.js + src/modules/prediction-engine.js (static, no build step)
INTERFACE (python -m http.server; reads JSON only)
```

## 2. Engine stages (`src/evinfra/prediction/`)

The stages run in this order, and each one's outputs feed the next. They are standard-library Python only.

| Stage | Module | Reads | Produces | Status of values |
|---|---|---|---|---|
| 0 | `ingest.py` | every input in `configs/prediction_engine.json` | `data_audit.json` (schema, hashes, coverage, missingness, duplicates, coordinates, PDF hash check) | observed |
| 1 | `supply.py` | S18, S19, S11, S13 export, S20 | `supply_sites.json`, `supply_summary.json` (evidence-graded unified layer, radius sensitivity, lineage check) | derived |
| 2 | `forecast.py` | S35, crosswalk | `demand_forecast.json` (13-origin backtest of 6 models, selection, P10/P50/P90, segments, 29 district units, tests A/B/F) | modelled / scenario_unvalidated |
| 3 | `gaps.py` | stage 1, S23 roads/settlements/amenities, S20 | `gap_layers.json`, `gap_segments.geojson` (G1 corridor, G1-HD, G2 urban grid, G3 access, G4 resilience, G5 reliability, district roll-up, rank stability) | derived |
| 4 | `requirements.py` | stages 1–3 | `requirements.json` (norm and energy requirement, max rule, tornado, region states, shortage/decision dates) | modelled + assumption |
| 5 | `costing.py` | config (S34 values) | `pmedrive_costing.json` (category A/B/C cost split, sensitivity, superseded 2022 comparison) | modelled |
| 6 | `planner.py` | stages 1–5, S23 fuel/parking/amenities/power | `portfolio.json`, `portfolio_sites.geojson` (budgeted greedy, 5 baselines, budget curve, 11-variant sensitivity, site cards) | modelled |
| 7 | `backtest.py` | stages 1, 3, 6, pre-registration | `planner_backtest.json` (cluster-blocked holdout, pre-registered verdict) | derived |
| 8 | `national.py` | S16, S24 | `national_indicators.json` (state table, anomaly flag) | derived |
| — | `pipeline.py` | all of the above | `engine_summary.json`, `run_manifest.json`, `checksums_sha256.txt` | — |

Shared modules:
- `common.py`: paths, config loader, hashing, guarded deterministic writer, status vocabulary, statistics helpers (quantile, Spearman, Jaccard).
- `geo.py`:
  - haversine;
  - an exact k-d tree on unit-sphere coordinates for radius and nearest queries;
  - an equirectangular 1 km grid;
  - line sampling;
  - Census 2011 district assignment through the existing `build_district_table` point-in-polygon code.

## 3. Data flow and contracts

- **Configuration.** All parameters live in `configs/prediction_engine.json`. Each carries:
  - a `basis`: `clause`, `observed`, `cited_unverified`, `assumption` or `planner_input`;
  - a source, and for uncertain values a low/base/high range.

  Every output embeds the config's SHA-256.
- **Status tags.** Values are `observed`, `derived`, `modelled`, `assumption` or `scenario_unvalidated` (`common.STATUSES`). The pipeline refuses to write any output that contains a forbidden field (`operational_status_confirmed`, `uptime`, `utilisation_observed`, `is_operational`). No source supports those.
- **Provenance.** Each output carries `provenance.inputs_sha256` for every input file and `config_sha256`. `run_manifest.json` lists the output hashes, and `checksums_sha256.txt` can be checked with `sha256sum -c`.
- **Geography.**
  - Points are WGS84 (EPSG:4326).
  - Districts are the 30 Census 2011 polygons, plus "unassigned". Vijayanagar stays inside 2011 Ballari.
  - Registrations go to the 29 official crosswalk units. Combined units (Kolar + Chikkaballapura, Ballari + Vijayanagar) are never split.
  - An RTO is never placed as a point.
- **Missing is not zero.**
  - S26 blanks stay blank, and S28 (zero-filled) is never read.
  - S35 stores non-zero cells only: an absent S35 cell is a published zero in the VAHAN export (documented in `data_audit.json`).

## 4. Model flow

```
S35 monthly series ──► rolling-origin backtest (13 origins x 12 horizons, refit each origin)
                        │   M0 seasonal naive · M1 naive x YoY · M2 damped Holt-Winters (log)
                        │   M3 log-linear + month dummies · M4 logistic S-curve · M5 straight line
                        ▼
               lowest mean MASE (ensemble of top 2 only if it beats both)
                        ▼
      point forecast x empirical log-error quantiles per horizon ──► P10/P50/P90 (≤ 12 months validated)
                        ▼
   segment forecasts (6 public-planning segments + depot) and unit shares (29 crosswalk units)
                        ▼
  registered BEV stock (S46, 2003 onward) ──► energy demand D = N·d·e·p  vs  listed practical capacity Q (layered model)
                                                             ▼
                      requirement = max(norm sites from gaps, extra chargers from energy)
```

## 5. Decision flow

```
supply layer ─► G1 corridor / G2 urban / G3 settlement demand units (weights per family, normalised)
OSM premises ─► candidates (100 m exclusion, PM E-DRIVE category from tags, substation distance)
costing      ─► public cost per candidate (category share x benchmark)
            ─► lazy greedy gain/cost under the budget + best-single fallback (>= ½(1-1/e)·OPT)
            ─► baselines (random x100, amenity density, farthest-first, registration-proportional,
                nearest-substation) · budget curve · 11-variant Jaccard sensitivity
            ─► site cards (reason, cost split, rubric, stability, checks before building)
            ─► holdout backtest: hide 20% of 5 km blocks, rebuild, plan K, recall@r vs baselines
```

## 6. Integration points

- **Existing builders.** The engine consumes their outputs unchanged. It reuses:
  - `build_district_table.read_boundaries`/`assign_points` for point-in-polygon;
  - the verified crosswalk;
  - the Day 3 OCM export.
- **Frontend.** `src/modules/prediction-engine.js` reads:
  - `engine_summary.json`;
  - `portfolio_sites.geojson`;
  - the existing `outputs/site_selection/candidate_zones.geojson`, for district outlines only.

  It inserts all data with `textContent`, never `innerHTML`.
- **Tests.**
  - `tests/unit/test_prediction_engine.py` (synthetic, no data needed).
  - `tests/unit/test_prediction_integration.py` (real data, reproducibility, entry point, headless-browser render).
  - `tests/unit/test_doc_numbers.py` (documentation drift gate).

## 7. Error handling and reproducibility

- **Missing inputs.** A missing input raises `EngineError`, naming the file and the builder to rerun. Nothing is substituted.
- **Stage failures.** Any exception inside a stage is re-raised as `EngineError("stage <name> failed: ...")`, and the CLI exits with code 2.
- **Overwrites.** Writers refuse to replace a differing output unless `--force` is given. `--check` rebuilds in memory and compares bytes without writing.
- **Byte-identical outputs.** Outputs contain no timestamps or timings. Every random draw uses a fixed seed, and ties break on IDs.
- **Pre-registration.** The backtest refuses to run if `configs/prediction_backtest_preregistration.json` no longer matches the hash receipt recorded before its first run.
