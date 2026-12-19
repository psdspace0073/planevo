# Final model validation report: Karnataka EV infrastructure engine

**Run date:** 9 December 2026 (Windows 11; tests run with the project `.venv`, Python 3.14.7, pytest 9.1.1; Node v26.10.0).
**Tree validated:** branch `feature/ka-ev-registrations`, HEAD `f3e0fad`, plus the uncommitted working-tree changes present at the start of the run (`git status` showed 80+ modified files). No code, data, configuration, parameter or model file was changed. The only file written in the project is this report. Scratch calculations were kept outside the project.

One side effect: some test subprocesses wrote Python bytecode caches (`__pycache__/*.cpython-314.pyc`) under `src/evinfra/ingestion`, `src/financial_model`, `src/gap_analysis`, `src/site_selection` and `src/web_export`. No output, data or configuration file changed: the file timestamps were checked after every batch.

**Data vintage:** VAHAN registrations through 2026-09; BEE list 2025-10-26; OCM snapshot 2026-11-29; OSM extract 2026-10-23 (`outputs/prediction/engine_summary.json`).

**How to read this report.** Every figure comes from a command run today, a current output file shown to be reproducible today (Section 2.3), or a calculation made today from those outputs. Figures from earlier reports appear only as reference points, labelled "previous", and each one is re-tested. There are four kinds of evidence, and they are kept apart:

- test correctness: software tests and parity checks;
- model accuracy: backtests against actual registrations;
- evidence quality: the sources behind the parameters;
- practical planning validity: holdout tests, sensitivity and physical plausibility.

---

## 1. Executive results

| Area | Measured result | Target or baseline | Status |
|---|---|---|---|
| Automated tests (33 files) | 386 of 419 passed (92.1%); 4 failed, 29 errors, 0 skipped | all pass | **31 of the 33 non-passes come from 3 missing data paths. 2 are real drift in the tree.** |
| Python/browser parity | 90 of 90 checks exact (100%); 0 needed a tolerance | 100% | met |
| Reproducibility (`--check` gates) | 10 of 14 gates match (71.4%). Engine (18 outputs), bundle, evidence builders and site reproduce. Capacity study and demand/supply comparisons differ; population comparison crashes (`unit_key = None`). | byte-identical | **4 gates fail** |
| Statewide forecast, 13 origins × 12 horizons | MAE 2,732, RMSE 3,742, WAPE 14.2%, bias −3.1% (n = 156) | repeat-last-year: MAE 4,577, WAPE 23.8% | beats persistence at **12 of 12** horizons |
| P10–P90 interval coverage (test F) | 64.3% (81/126); horizons 10–12: 1 of 18 | 80% target (code pass band 70–90%) | **not met** |
| Best recalibrated interval (A8 study) | 73.8% (conformal per horizon); 73.0% (chosen method) | register A8 target 75–85% | **not met** |
| Site-planner spatial holdout | planner/random recall ratio 1.2997, 95% CI 1.2312–1.3725 | ≥ 1.50 (pre-registered) | **FAIL** (secondary condition met: 5 of 5 seeds) |
| Duplicate matching (OCM, 100 m) | precision 0.729, recall 0.765, F1 0.746 | best of 8 tested radii | highest F1. Precision stays at or below 0.783 at every radius |
| Car public demand, 2026-09 | 146,925 kWh/day | previous 225,668 | reproduced |
| LEV public demand, 2026-09 | 303,080 kWh/day; 4.08 × operational capacity | previous 203,250 | reproduced. **Physically inconsistent with listed supply** (Section 15) |
| Car requirement, Dec 2027 | 1,942 (norm-bound; energy 202) | legacy formulation 5,183 | layered model |
| Upstream grid cost per site | Rs 8.265 lakh, of which Rs 3.397 lakh (41%) is the assumed 0.5 km line | previous placeholder Rs 14.8 lakh | reproduced |

**Short reading:**

- The software is largely correct where its inputs exist.
- Browser and Python agree exactly.
- The statewide registration forecast is more accurate than persistence at every horizon tested.
- Two documented numerical targets are missed: interval coverage and the planner holdout.
- The light-EV (LEV) supply–demand pairing is physically inconsistent at the unit level.
- Most parameters (47.8% of the tagged configuration entries) are still assumptions.

---

## 2. Complete automated test execution

### 2.1 Test suites

Each file ran in its own pytest process, in three batches, to avoid memory pressure. No run was interrupted. Command per file (from the project root, with `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src`):
`.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider -rfEs <file>`

| Suite group | File | Collected | Passed | Failed | Errors | Skipped | Wall time (s) |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 Core engine | `tests/unit/test_prediction_engine.py` | 43 | 43 | 0 | 0 | 0 | 2.5 |
| 1 Core engine | `tests/unit/test_prediction_gap_closure.py` | 21 | 21 | 0 | 0 | 0 | 0.6 |
| 1 Core engine | `tests/unit/test_doc_numbers.py` | 2 | 2 | 0 | 0 | 0 | 0.5 |
| 2 Demand evidence | `tests/unit/test_demand_evidence.py` | 11 | 11 | 0 | 0 | 0 | 1.1 |
| 3 Supply evidence | `tests/unit/test_supply_evidence.py` | 10 | 10 | 0 | 0 | 0 | 1.0 |
| 4 Population weighting | `tests/unit/test_population.py` | 11 | 11 | 0 | 0 | 0 | 3.4 |
| 5 Layered capacity | `tests/unit/test_capacity_model.py` | 11 | 11 | 0 | 0 | 0 | 0.5 |
| 6 Site building, planning | `tests/unit/test_geography_grid_evidence.py` | 8 | 8 | 0 | 0 | 0 | 0.4 |
| 6 Site building, planning | `tests/unit/test_planning_slice.py` | 9 | 8 | **1** | 0 | 0 | 11.5 |
| 6 Site building, planning | `tests/unit/test_day4_modules.py` | 6 | 0 | 0 | **6** | 0 | 0.8 |
| 7 Timing, regions | `tests/unit/test_timing_evidence.py` | 14 | 14 | 0 | 0 | 0 | 5.7 |
| 8 Financial (in day4 file) | (see `test_day4_modules.py`) | | | | | | |
| 9 Parity (Python side) | `tests/unit/test_dynamic_engine.py` | 7 | 7 | 0 | 0 | 0 | 9.5 |
| 10 Data pipeline | `tests/unit/test_gap_closure.py` (VAHAN ingestion) | 17 | 16 | **1** | 0 | 0 | 1.1 |
| 10 Data pipeline | `tests/unit/test_build_bee_inventory.py` | 14 | 14 | 0 | 0 | 0 | 1.2 |
| 10 Data pipeline | `tests/unit/test_build_charger_inventory.py` | 14 | 14 | 0 | 0 | 0 | 0.8 |
| 10 Data pipeline | `tests/unit/test_build_district_table.py` | 43 | 43 | 0 | 0 | 0 | 1.5 |
| 10 Data pipeline | `tests/unit/test_build_evidence_package.py` | 13 | 13 | 0 | 0 | 0 | 0.5 |
| 10 Data pipeline | `tests/unit/test_extract_bee_pcs.py` | 8 | 8 | 0 | 0 | 0 | 0.5 |
| 10 Data pipeline | `tests/unit/test_fetch_osm_chargers.py` | 4 | 4 | 0 | 0 | 0 | 0.5 |
| 10 Data pipeline | `tests/unit/test_ka_ev_analysis.py` | 9 | 9 | 0 | 0 | 0 | 0.6 |
| 10 Data pipeline | `tests/unit/test_ka_ev_registrations.py` | 9 | 9 | 0 | 0 | 0 | 0.7 |
| 10 Data pipeline | `tests/unit/test_osm_karnataka_extract.py` | 21 | 21 | 0 | 0 | 0 | 0.6 |
| 10 Data pipeline | `tests/unit/test_project.py` | 1 | 1 | 0 | 0 | 0 | 0.5 |
| 10 Data pipeline | `tests/unit/test_recreate_vahan.py` | 6 | 6 | 0 | 0 | 0 | 1.6 |
| 10 Data pipeline | `tests/unit/test_gap_analysis.py` | 8 | 0 | 0 | **8** | 0 | 0.8 |
| 10 Data pipeline | `tests/unit/test_web_export.py` | 6 | 4 | **2** | 0 | 0 | 11.2 |
| 10 Data pipeline | `tests/validation/test_data_validity.py` | 17 | 17 | 0 | 0 | 0 | 4.3 |
| 10 Data pipeline | `tests/validation/test_vahan_checks_unit.py` | 6 | 6 | 0 | 0 | 0 | 0.5 |
| 10 Data pipeline | `tests/validation/test_vahan_data.py` | 9 | 9 | 0 | 0 | 0 | 5.3 |
| 11 Integration, browser QA | `tests/unit/test_prediction_integration.py` (byte-identical rebuild, headless Chrome render) | 22 | 22 | 0 | 0 | 0 | 336.9 |
| 11 Integration, browser QA | `tests/unit/test_site_build.py` | 5 | 5 | 0 | 0 | 0 | 1.7 |
| 11 Integration, browser QA | `tests/maps/test_karnataka_bee_map.py` (incl. browser self-test) | 19 | 19 | 0 | 0 | 0 | 137.2 |
| 11 Integration, browser QA | `tests/maps/test_karnataka_charging_map.py` | 15 | 0 | 0 | **15** | 0 | 1.0 |
| **Total** | **33 files** | **419** | **386** | **4** | **29** | **0** | **546.5** |

Execution completed against the current working tree. Pass rate = 386 / 419 executed × 100 = **92.1%**. The previous whole-repository figure (4 Dec 2026) was 309 passed, 2 failed, 29 errors, out of 340 tests.

**Causes of the 33 non-passes (each one checked):**

| Tests | Count | Cause | Type |
|---|---:|---|---|
| `test_gap_analysis` (8 errors), `test_day4_modules` (6 errors) | 14 | `FileNotFoundError: data/metadata/checksums_sha256.txt`. The whole `data/metadata/` folder is absent from this machine. | environment (missing input) |
| `test_karnataka_charging_map` (15 errors) | 15 | `FileNotFoundError: data/interim/S13_ocm_karnataka_poi_flat.csv` | environment (missing input) |
| `test_web_export` (2 failures) | 2 | `FileNotFoundError: data/raw/S13_ocm_karnataka_poi_polygon_2026-11-29.json` | environment (missing input) |
| `test_gap_closure::test_tasks_cover_jobs` | 1 | `fetch_vahan_dashboard.tasks()` now returns 3-tuples `(office, year, class)`. The test unpacks 2-tuples (`ValueError: too many values to unpack`). | **confirmed test/interface drift** in the uncommitted tree |
| `test_planning_slice::test_build_is_deterministic_and_matches_tracked_outputs` | 1 | `configs/source_register.csv` grew from 35 to 85 rows. The recorded hash in `outputs/reports/planning_slice/inputs.csv` and `summary.json` no longer matches. Rebuilt in memory today, the other five slice outputs (`unit_screen.csv`, `rto_served_bev.csv`, `candidates.csv`, `proposal.csv`, `site_card.md`, `map.svg`) are byte-identical. | **confirmed provenance drift**, no computational change |

The 31 environment failures are **not passes**, and they are **not evidence of a model fault**. The code they cover was not exercised today.

The integrity command in CLAUDE.md (`grep -v '^#' data/metadata/checksums_sha256.txt | shasum -a 256 -c`) cannot run here, because `data/metadata/` is absent.

### 2.2 Python/browser parity

Command: `node tests/js/parity.mjs` (read-only; `--write` was not used, so `outputs/dynamic/parity_report.json` was not touched).

Parity = exact or tolerance-compliant comparisons / total × 100 = **90 / 90 = 100%**:

- **Exact comparisons:** 90 (`got` identical to `want`).
- **Tolerance-based comparisons:** 0.
- **Not checked:** 8 INFO items, the comparison of the place-type baseline with git `c7648ad`. The script marks these "baseline changed by S54-S61 evidence". For example, the efficiency site set Jaccard against `c7648ad` is 0.582.
- **Timing:** cold run 347–500 ms across three runs.

**Incremental recompute sets match the declared dependency graph.** Examples:

| Change | Nodes recomputed | Time |
|---|---|---:|
| Budget 7,500 | planner only | 32–45 ms |
| "Grade A only" | 11 nodes | 367–449 ms |

### 2.3 Reproducibility gates (`--check`: rebuild in memory and compare with the files on disk; nothing written)

Command runner: each gate as `.venv/Scripts/python.exe <args>` with `PYTHONPATH=src`, run one at a time.

| Gate | Exit | Wall time (s) | Result |
|---|---:|---:|---|
| `-m evinfra.prediction.pipeline --check` | 0 | 167.5 | **CHECK PASSED: 18 outputs byte-identical** (`outputs/prediction/` reproduces from current code and data) |
| `-m evinfra.prediction.dynamic_bundle --check` | 0 | 53.4 | **byte-identical** (`outputs/dynamic/engine_bundle.json`) |
| `-m evinfra.prediction.capacity_model_study --check` | 1 | 55.9 | **DIFFERS.** An in-memory diff found 3 of 1,637 values: `norm_sites_corridor_plus_urban` and `requirement_2027_12` at 1,938 in the file against 1,942 rebuilt. The stored study predates a norm-site change. |
| `-m evinfra.prediction.demand_evidence_comparison --check` | 1 | 606.0 | **DIFFERS** (content of the difference not itemised; CLAUDE.md records that this comparison predates the layered capacity model) |
| `-m evinfra.prediction.supply_evidence_comparison --check` | 1 | 622.1 | **DIFFERS** (as above) |
| `-m evinfra.prediction.population_comparison --check` | 1 | 442.9 | **CRASH**: `TypeError: '<' not supported between instances of 'NoneType' and 'str'` in `_unit_shift` (`population_comparison.py:67`). The current portfolio contains one site with `unit_key = None` (Section 8.4). The script cannot rebuild its output today. |
| `-m evinfra.prediction.timing_region_study --check` | 0 | 49.0 | unchanged |
| `-m evinfra.prediction.prediction_archive --check` | 0 | 0.3 | unchanged |
| `-m evinfra.analysis.build_demand_evidence --check` | 0 | 1.5 | unchanged (S46) |
| `-m evinfra.analysis.build_supply_evidence --check` | 0 | 3.7 | unchanged (S48) |
| `-m evinfra.analysis.build_planning_grid_evidence --check` | 0 | 4.6 | passed (S57; PDF transcriptions checked against `pdftotext`) |
| `-m evinfra.analysis.build_timing_evidence --check` | 0 | 4.3 | passed (S65) |
| `-m evinfra.analysis.build_kgis_screen --check` | 0 | 0.1 | unchanged (S67) |
| `scripts/build_site.py --check` | 0 | 0.6 | `dist/ is up to date` |

**Reproducibility rate** = gates matching / gates run = **10 / 14 = 71.4%**.

The core engine outputs, the browser bundle, all four evidence builders and the site reproduce. The four comparison and study files do not: three differ and one cannot run. Figures quoted from them in this report are labelled as coming from stored files; where the engine figure differs, the engine figure is given beside it.

---

## 3. Prediction accuracy metrics and baseline comparisons

### 3.1 Design

**Source.** These metrics were recalculated today with the engine's own functions: `forecast.rolling_backtest`, `forecast.select` and `forecast.range_honesty`, fed with `ingest.Inputs` and the current config.

**Backtest design:**

- Series: S35 Karnataka BEV registrations, 2022-01 to 2026-09.
- Origins: 13, from 2024-09 to 2025-09.
- Horizons: 1–12 months, refitted at each origin.
- Training never extends past the origin.

**Observations.** Each metric uses only actual observed registrations: 13 per segment per horizon, and 156 per segment in aggregate. No predicted value was used as an actual.

**Metrics:**

- MAE, RMSE and MAPE are computed over months with actual > 0; the n is shown.
- WAPE = Σ|e| / Σ actual × 100.
- Bias% = Σ(predicted − actual) / Σ actual × 100.
- Baseline improvement = (MAE of repeat-last-year M0 − model MAE) / M0 MAE.

### 3.2 Statewide BEV registrations, by horizon (selected model `ENS(M2+M5)`)

| h | n | MAE | RMSE | MAPE % | WAPE % | Bias % | M0 MAE | M0 RMSE | M0 WAPE % | Improvement vs M0 | MASE model / M0 | Test F inside / n |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 13 | 1,964 | 2,494 | 13.3 | 11.6 | +3.3 | 3,350 | 3,974 | 19.9 | +41.4% | 0.446 / 0.777 | 15/16 |
| 2 | 13 | 1,866 | 2,472 | 13.0 | 11.2 | +6.5 | 2,869 | 3,369 | 17.3 | +35.0% | 0.423 / 0.669 | 15/15 |
| 3 | 13 | 1,971 | 2,555 | 13.8 | 11.9 | +7.1 | 3,141 | 3,521 | 19.0 | +37.3% | 0.451 / 0.728 | 14/14 |
| 4 | 13 | 1,649 | 2,070 | 10.5 | 9.6 | +3.9 | 3,310 | 3,623 | 19.2 | +50.2% | 0.378 / 0.763 | 8/13 |
| 5 | 13 | 1,584 | 2,027 | 10.1 | 9.2 | +5.0 | 3,535 | 3,856 | 20.4 | +55.2% | 0.364 / 0.812 | 9/12 |
| 6 | 13 | 1,992 | 2,711 | 10.4 | 10.7 | +0.3 | 4,099 | 4,607 | 22.0 | +51.4% | 0.462 / 0.945 | 7/11 |
| 7 | 13 | 2,419 | 3,217 | 12.0 | 12.7 | −1.8 | 4,505 | 5,291 | 23.7 | +46.3% | 0.562 / 1.045 | 5/10 |
| 8 | 13 | 2,783 | 3,538 | 13.1 | 14.1 | −4.4 | 4,761 | 5,633 | 24.1 | +41.5% | 0.652 / 1.109 | 4/9 |
| 9 | 13 | 3,222 | 4,300 | 14.2 | 15.5 | −7.8 | 5,352 | 6,440 | 25.8 | +39.8% | 0.757 / 1.250 | 3/8 |
| 10 | 13 | 4,019 | 5,188 | 16.7 | 18.4 | −11.0 | 6,124 | 7,437 | 28.1 | +34.4% | 0.944 / 1.431 | 1/7 |
| 11 | 13 | 4,402 | 5,489 | 17.9 | 19.4 | −12.9 | 6,687 | 7,785 | 29.5 | +34.2% | 1.032 / 1.561 | 0/6 |
| 12 | 13 | 4,917 | 5,916 | 19.6 | 21.0 | −14.6 | 7,196 | 8,279 | 30.7 | +31.7% | 1.150 / 1.684 | 0/5 |
| **All** | **156** | **2,732** | **3,742** | **13.7** | **14.2** | **−3.1** | **4,577** | **5,586** | **23.8** | **+40.3%** | **0.635 / 1.065** | **81/126** |

**Mean prediction interval width (P90 − P10).** In registrations per month, from h1 to h12: 5,631; 5,069; 5,619; 4,585; 4,608; 5,052; 8,116; 8,911; 9,407; 11,624; 11,821; 12,542.

**Validity of the in-sample check.** These intervals are learned on the same 13 rows they cover, so their in-sample coverage is 9/13 = 69.2% at every horizon by construction. That is not a validation result. The valid out-of-sample coverage is test F (last column).

### 3.3 Re-test of previously established findings

| Previous finding | Re-tested today | Verdict |
|---|---|---|
| Interval coverage about 73% against an 80% target | Engine intervals (empirical q10–q90): **64.3%** (81/126). Recalibrated methods in the A8 study (`engine_bundle.json → interval_study`): 71.4%–73.8%. The method chosen for the browser, `conformal_pooled_sqrt_h`, reaches **73.0%** (92/126). | The 73% refers to the browser method, not to the engine's own bands. **80% target not met by any method**, and the register A8 band of 75–85% is not met either. |
| At 11–12 months, the forecast was worse than repeat-last-year | MAE at h11 is 4,402 against 6,687 for M0; at h12, 4,917 against 7,196. The model beats M0 at every horizon. | **Not reproduced on MAE.** The earlier statement (e.g. `reports/DYNAMIC_SCENARIO_ENGINE_REPORT.md`, "worse than naive beyond h = 10") matches MASE > 1 at h11 (1.032) and h12 (1.150). MASE is scaled by the *in-sample one-step seasonal-naive* error, not by M0's out-of-sample error. On the M0 forecasts actually issued, M0's MASE is 1.561 at h11 and 1.684 at h12. |
| Forecasts beyond 12 months not validated | The backtest horizons stop at 12. Every month after 2027-09 carries the status `scenario_unvalidated`. | **Confirmed**: there are 0 evaluations beyond h = 12. |
| Planner holdout about 1.26 against a 1.50 target | Current pre-registered run (`planner_backtest.json`): **1.2997**, bootstrap 95% CI 1.2312–1.3725. Pooled over 5 seeds: 635 planner hits against 488.58 random-mean hits, from 1,354 evaluated sites. | 1.26 is the place-type-weighted run (1.2587 in `population_weighting_comparison.json`). The current default (population weighting, S54–S61 inputs) gives 1.2997. **The 1.50 target is not met**: the CI upper bound of 1.3725 is below 1.50. The secondary condition is met (the planner beats amenity density in 5 of 5 seeds). The verdict is **FAIL**. |

### 3.4 Other existing forecast tests (current outputs)

| Test | Result | Rule | Outcome |
|---|---|---|---|
| A: fit to Dec 2024, predict 2025 (12 months, 1 fold) | selected monthly WAPE 0.102; M0 0.1953; M5 0.1444. Annual error: selected +5.05%, M0 −12.01% (actual 203,698). | beat M0 and M5 | PASS |
| B: unit shares at h = 12 (13 origins × 29 units) | share-method WAPE 0.2451, unit seasonal naive 0.321. Mean absolute share error 0.41 pp; maximum 8.90 pp. | share method beats naive | PASS |
| MASE < 1 (selection rule) | 0.635 | < 1 and < M0 (1.0645) | met |

---

## 4. Python/browser parity results

See Section 2.2. Summary:

- **Covered:** stage-3 gaps, demand D, capacity C, the counts n, nameplate, operational and practical capacity, bands, `n_viable` (car and LEV, 2027-12 and 2030-12), the central low/high requirement, unit bands, decision months, cost categories, planner sites/cost/objective (identical site sets for efficiency and equity), and the ladder.
- **Determinism:** cold-cache determinism checked.
- **Monotonicity:** 3 properties.
- **Graph structure:** 2 properties.
- **Result:** 90 of 90 exact.
- **Not checked:** the 8 comparisons against the historical `c7648ad` baseline. Reason given: the S54–S61 evidence changed that baseline.

---

## 5. Demand metrics by vehicle segment

### 5.1 Parameters (S46 evidence set; the engine default) and previous assumptions

Sources: `data/processed/S46_demand_parameters.csv`, `configs/prediction_engine.json` (tested equal to it).

| Segment | km/day low / base / high | Basis, sample, geography | kWh/km low / base / high | Basis, match | Public share low / base / high | Basis, n | Previous base (km, kWh/km, share) |
|---|---|---|---|---|---|---|---|
| Private 2W | 15.7 / 24.8 / 33.8 | surveyed, S38 Fig 52, Bengaluru 2023 | 0.0267 / 0.033 / 0.045 | certified S39, 88% of registrations matched | 0.354 / 0.42 / 0.489 | surveyed, n = 200 (printed), Wilson 95% | 30, 0.035, 0.05 (assumption) |
| Hire 2W | 49.6 / 64.5 / 79.4 | surveyed, S38 Fig 72, Bengaluru | 0.027 / 0.0304 / 0.045 | certified S39, 50% matched | 0.252 / 0.40 / 0.569 | surveyed, n = 33 (**approximated**) | 90, 0.035, 0.40 |
| E-3W (auto) | 70.1 / 85.05 / 100.0 | surveyed, S38 Fig 73, Bengaluru | 0.06 / 0.0693 / 0.10 | certified S39, 93% matched | 0.026 / 0.08 / 0.222 | surveyed, n = 33 (approximated) | 130, 0.08, 0.50 |
| Private car | 30.9 / 44.4 / 57.9 | surveyed, S38 Fig 53, Bengaluru | 0.1045 / 0.1045 / 0.18 | certified S40 WLTP, 99% matched | 0.327 / 0.414 / 0.507 | surveyed, n = 111 (printed) | 35, 0.15, 0.10 |
| Commercial car / cab | 79.7 / 95.0 / 110.3 | surveyed, S38 Fig 74, Bengaluru | 0.1024 / 0.1024 / 0.18 | certified S40 WLTP, 99% matched | 0.031 / 0.09 / 0.235 | surveyed, n = 33 (approximated) | 200, 0.15, 0.70 |

**Limits of these parameters:**

- **Daily km:** every km/day value is Bengaluru-only.
- **Energy use:** kWh/km values are certified test-cycle figures. Each high bound keeps the previous assumption, because no real-world consumption data were acquired.
- **Public share:** a *stated main charging location*, not metered energy. The tables below follow this definition and do not treat stated location as an energy share.
- **Other segments:** e-rickshaw, 3W goods, bus, goods and other are forecast, but `public_planning` excludes them from public demand.

### 5.2 Fleet, demand and contribution (base scenario; fleet = registered BEV stock 2003 onward, no retirement)

These figures were recalculated independently today as D = N × d × e × p from the fleet stored in `requirements.json` and the S46 base values. The recomputation reproduces the engine's family totals exactly at every horizon and scenario (2026-09, 2027-12 and 2030-12; P10, P50 and P90 fleet).

| Segment | Fleet 2026-09 | Fleet 2027-12 (P50) | Fleet 2030-12 (P50) | Total daily energy 2026-09 (kWh/day) | Public demand 2026-09 | 2027-12 | 2030-12 | Share of public demand 2026-09 / 2030-12 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Private 2W | 760,926 | 1,129,313 | 2,444,228 | 621,549 | 261,051 | 387,433 | 838,540 | 58.0% / 40.9% |
| Hire 2W | 38,377 | 92,158 | 289,439 | 75,250 | 30,100 | 72,281 | 227,013 | 6.7% / 11.1% |
| E-3W | 25,301 | 44,060 | 162,059 | 149,123 | 11,930 | 20,775 | 76,414 | 2.7% / 3.7% |
| Private car | 71,794 | 125,509 | 467,146 | 333,154 | 138,059 | 241,352 | 898,316 | 30.7% / 43.8% |
| Cab | 10,127 | 11,717 | 12,637 | 98,515 | 8,866 | 10,258 | 11,064 | 2.0% / 0.5% |
| **Car family** | | | | 431,669 | **146,925** | **251,611** | **909,380** | |
| **LEV family** | | | | 845,922 | **303,080** | **480,489** | **1,141,967** | |

**Public share of total daily energy (2026-09):**

| Family | Public share |
|---|---:|
| Car | 34.0% |
| LEV | 35.8% |
| All five segments | 35.2% |

These shares rest on stated main charging location, not metered energy.

**Demand growth between periods (base):**

| Family | 2026-09 → 2027-12 | 2027-12 → 2030-12 |
|---|---:|---:|
| Car | +71.2% | +261.4% |
| LEV | +58.5% | +137.7% |

**Low / base / high demand range** (fleet P10 / P50 / P90; the `central_low` / `base` / `central_high` scenarios):

| Family | 2027-12 (kWh/day) | 2030-12 (kWh/day) |
|---|---|---|
| Car | 235,960 / 251,611 / 291,253 | 735,959 / 909,380 / 1,444,053 |
| LEV | 418,135 / 480,489 / 539,325 | 687,712 / 1,141,967 / 1,629,906 |

The 2030 figures carry the status `scenario_unvalidated`.

**Demand by planning unit and concentration** (29 crosswalk units, base, 2026-09). The unit sums are below the statewide totals because 21,750 kWh/day is unallocated: pre-2022 stock is not attributed to units.

| Family | Unit total | Top unit | Top 3 | Top 5 | HHI | Median unit | Smallest |
|---|---:|---|---:|---:|---:|---:|---|
| Car | 143,582 | Bengaluru Urban 70.5% | 80.1% | 84.5% | 0.505 | 870 | Yadgir 152 |
| LEV | 301,053 | Bengaluru Urban 55.4% | 65.0% | 71.7% | 0.319 | 4,056 | Yadgir 600 |

These are registering-office estimates. An RTO is not where vehicles are used. A Bengaluru survey parameterises every unit.

### 5.3 Reproduction of the previously reported changes

Sources: `outputs/demand/demand_evidence_comparison.json`, `requirements.json`.

| Metric | Previous (reported) | Evidence-integrated (reported) | Reproduced today | Current engine (layered capacity) |
|---|---:|---:|---|---:|
| Car public demand, Sep 2026 | 225,668 kWh/day | 146,925 kWh/day | 225,667.6 / 146,925.4 | 146,925.4 (demand change −34.9%) |
| 2W/3W public demand, Sep 2026 | 203,250 kWh/day | 303,080 kWh/day | 203,250.1 / 303,080.3 | 303,080.3 (+49.1%) |
| Car chargers needed, Dec 2027 | 6,494 | 5,614 | 6,494 / 5,614 | **202** energy-based, requirement **1,942** (norm-bound) |
| Car chargers needed, Dec 2030 | 11,400 | 21,855 | 11,400 / 21,855 | **5,775** (energy-bound) |

The 6,494 / 5,614 and 11,400 / 21,855 figures come from the *previous* capacity model (C = P × H × u × a × confidence). The current engine uses the layered model (Section 7).

**Step-by-step attribution of the car demand change, 2026-09** (`attribution_observed_fleet`):

| Step | Car (kWh/day) | LEV (kWh/day) |
|---|---:|---:|
| Previous engine | 225,668 | 203,250 |
| + fleet registered from 2003 | 250,359 | 219,869 |
| + surveyed km/day | 148,838 | 153,689 |
| + certified kWh/km | 102,276 | 135,739 |
| + surveyed public share | 146,925 | 303,080 |

Two steps dominate:

- **Public share** is the largest single LEV step, ×2.23. It raises the private-2W share from 0.05 to 0.42.
- **Daily km** is the largest single car step, −40.6%.

**Sensitivity of the Dec 2027 requirement to the demand parameters.** Elasticity = %Δ output / %Δ parameter, measured over each parameter's recorded low/base/high range from `requirements.json` tornado runs:

| Family | Parameter | Sensitivity |
|---|---|---:|
| Car | private-car km/day | +10.1 (high side) |
| Car | private-car kWh/km | +10.1 |
| Car | private-car public share | +10.1 |
| Car | cab parameters | 0.22–0.25 |
| LEV | 2W km/day, kWh/km, public share | +0.88 each |
| LEV | hire-2W parameters | +0.16 |
| LEV | e-3W parameters | +0.01 |

The car elasticity of about 10 comes from the small residual: base demand exceeds practical capacity by only 202 chargers' worth. For demand (kWh/day) itself, the elasticity to each of d, e and p is exactly 1 by construction.

**Survey evidence for the public-share assumption.** Three segments use an approximated survey n of 33: hire 2W, e-3W and cab. Their 95% intervals span ×2.3 (hire 2W) to ×8.6 (e-3W, 0.026–0.222). The public share is the largest single driver of the LEV demand change, and it is a stated location, not a metered energy share.

---

## 6. Supply inventory: precision, recall and F1

### 6.1 Duplicate matching: link level (the existing validation method, `S48_match_validation.csv`)

| Source | Radius (m) | Links | Labelled same | Labelled different | Unclear | Precision | Records with a true match | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OCM | 10 | 24 | 18 | 5 | 1 | 0.783 | 102 | 0.176 | 0.288 |
| OCM | 25 | 59 | 41 | 14 | 4 | 0.746 | 102 | 0.402 | 0.522 |
| OCM | 50 | 95 | 63 | 20 | 12 | 0.759 | 102 | 0.618 | 0.681 |
| OCM | 75 | 115 | 74 | 26 | 15 | 0.740 | 102 | 0.725 | 0.733 |
| **OCM** | **100** | **127** | **78** | **29** | **20** | **0.729** | **102** | **0.765** | **0.746** |
| OCM | 150 | 147 | 79 | 35 | 33 | 0.693 | 102 | 0.775 | 0.732 |
| OCM | 200 | 159 | 81 | 40 | 38 | 0.669 | 102 | 0.794 | 0.726 |
| OCM | 300 | 182 | 85 | 45 | 52 | 0.654 | 102 | 0.833 | 0.733 |
| OSM | 100 | 15 | 6 | 2 | 7 | 0.750 | 7 | 0.857 | 0.800 |

**Previous references reproduced:**

- 1,359 candidate pairs;
- F1 0.746 at 100 m;
- precision about 0.73: 0.729 at 100 m, and between 0.654 and 0.783 across radii.

**Correction to the previous description.** The 1,359 pairs are not all hand-labelled. Labels are:

- 123 same, 225 different, 1,011 unclear;
- only 47 pairs carry a desk (manual) label;
- the rest come from automatic operator-evidence rules.

Where the automatic rule gave a decision, it agreed with the desk label in 42 of 43 desk-labelled pairs (97.7%).

### 6.2 Pair-level false-positive and false-negative rates (calculated today)

Scope: the 348 decisively labelled pairs. A pair counts as predicted positive when its distance is at or below the radius.

| Source | Radius | TP | FP | FN | TN | Precision | Recall | FPR = FP/(FP+TN) | FNR = FN/(TP+FN) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OCM | 50 | 74 | 26 | 42 | 176 | 0.740 | 0.638 | 0.129 | 0.362 |
| OCM | 100 | 97 | 46 | 19 | 156 | 0.678 | 0.836 | 0.228 | 0.164 |
| OCM | 150 | 102 | 63 | 14 | 139 | 0.618 | 0.879 | 0.312 | 0.121 |
| OSM | 100 | 6 | 3 | 1 | 20 | 0.667 | 0.857 | 0.130 | 0.143 |

These figures differ from 6.1, because 6.1 counts mutual-nearest links per record and 6.2 counts every labelled pair.

### 6.3 Inventory quality metrics

Sources: `S48_summary.json`, `engine_summary.json`.

| Metric | Calculation | Result |
|---|---|---|
| Inventory coverage by source | records | BEE 8,246 charger rows (8,232 valid; 6,056 sites); OCM 386 (127 linked to BEE at 100 m); OSM 67 (23 linked). Engine sites 6,359. |
| Charger counts by family (listed) | | DC car 1,255; AC car 1,683; LEV 5,832; legacy DC 125; unknown 14 |
| Counts by evidence tier | sites by grade | A 145, B 5,919, C 295. Mean confidence by grade 0.513 / 0.434 / 0.308. |
| Rating coverage | rows with a usable rating / valid rows | 8,074 / 8,232 = **98.1%** (158 class-kW fallbacks = 1.9%). BEE ratings have no stated unit. |
| Rating agreement, BEE vs OCM (within 10%) | | DC car 73/80 (91.3%); AC car 12/19 (63.2%); legacy DC 4/6 |
| Operating-status coverage | rows with a known status / total | BEE **0 / 8,246 (0%)**; OCM crowd status 386/386 (379 "Operational", 5 not operational, 2 temporarily unavailable) |
| Installed / operational / unverified / unknown | `status_ladder`, `lifecycle_counts` | 6,359 listed; commissioned and energised **unknown (null)**; verified working **0**; listed (unverified) 6,345; crowd-reported not operational 5; temporarily unavailable 2; restricted access 7 |
| Public-access coverage | records with a verified public-access classification / total | 0 field-verified. Access *listed* as public 6,352, restricted 7. |
| Evidence freshness | OCM status-update year | 2026: 28; 2025: 339; 2024: 4; 2018–2022: 15 (3.9% older than 2024) |
| Source overlap | BEE sites corroborated by OCM or OSM | 137 / 6,056 = 2.3% |
| Coordinate validity | BEE rows | valid 8,232; outside the Karnataka polygons 8; latitude = longitude 6 |
| Exact duplicates | rows in exact-duplicate groups | 2,377 BEE rows |
| Effect of excluding uncertain inventory (UJOY) | `lev_anomaly_inputs` | UJOY = 3,914 of 5,831 LEV rows (67.1%; area-only addresses). The capacity effect is not run as a separate engine scenario, so the requirement change is **not measured**. |

**Officially reported state counts** (programme level, not site level):

- OMC: 2,400 installed and 2,039 operator-reported operational (84.96%) on 1 Mar 2026;
- FAME-II: 788 installed;
- PM E-DRIVE: 1,571 allocated, 0 installed;
- BHEL registered: 6,805.

No listing is classified as operational.

---

## 7. Layered capacity metrics and legacy comparison

### 7.1 Five measures, statewide, central scenario

Sources: `requirements.json`, `capacity_model_study.json`. All values in kWh/day.

| Measure | Car 2026-09 | LEV 2026-09 | Car 2027-12 | LEV 2027-12 |
|---|---:|---:|---:|---:|
| Nameplate N = w·P·24 | 1,460,776 | 379,499 | 1,460,776 | 379,499 |
| Operational O = w·a·H·c·p | 423,387 | 74,322 | 419,953 | 74,526 |
| Practical Q (Erlang C, busy-hour standard) | 229,381 | 24,480 | 227,427 | 24,547 |
| Estimated throughput T = N × 0.0199 (BESCOM metered) | 29,069 | 7,552 | 29,069 | 7,552 |
| Demand D | 146,925 | 303,080 | 251,611 | 480,489 |
| D / N (implied utilisation of nameplate) | 0.101 | 0.799 | 0.172 | **1.266** |
| D / O (occupancy of operational) | 0.347 | **4.078** | 0.599 | **6.447** |
| D / T | 5.05 | 40.1 | 8.66 | 63.6 |
| Band | within practical | **exceeds operational** | above practical | **exceeds operational** |

**Capacity by scenario (practical Q):**

| Scenario | Car | LEV |
|---|---:|---:|
| Low | 126,475 | 19,379 |
| Central | 229,381 | 24,480 |
| High | 326,243 | 34,360 |

**Measured throughput vs physical capacity.** BESCOM FY24 metered LT EV-tariff energy is 24,767 kWh/day (LT + HT: 120,521) in BESCOM's 8 districts.

| Comparison | Value |
|---|---:|
| Metered LT ÷ car nameplate | 1.91% |
| Engine car demand ÷ metered LT | 1.101 |
| Layered practical ÷ metered LT | 6.91 |
| Previous central capacity ÷ metered LT | 0.614 (below the metered lower bound) |

### 7.2 Explicit checks

| Check | Evidence | Result |
|---|---|---|
| Current utilisation is not used as a physical ceiling | Q, O and N use a, H, c, p and Erlang ρ*. u_obs enters only T (diagnostic). | confirmed |
| Downtime is not counted twice | Availability a is applied once; w = existence × public. Under the previous model, working status sat in both a and the confidence (0.7 of 0.44). | confirmed (layered); the previous model double-counted |
| Location accuracy and data freshness do not reduce physical capacity | w = existence × public only | confirmed by the formula in `requirements.capacity_model` |
| Charger power above the vehicle's maximum draw adds no capacity | p = min(gun kW, vehicle kW). The `layered_no_vehicle_limit` variant raises car O to 493,876, against 423,387 with the limit. | confirmed |

### 7.3 Pooling, power and service standard

**Erlang C.** The maximum occupancy at P(wait) 0.3 rises with the number of guns c:

| Guns (c) | 1 | 2 | 4 | 8 |
|---|---:|---:|---:|---:|
| ρ* at P(wait) 0.3 | 0.300 | 0.470 | 0.610 | 0.718 |

At c = 1, P(wait) = ρ (M/M/1 check passes).

**Effect of removing pooling** (`layered_no_pooling`):

| Family | Practical capacity (kWh/day) | D/Q |
|---|---|---|
| Car | 229,381 → 136,269 | 1.08 |
| LEV | 24,480 → 18,082 | |

**Service standard.** The browser parity property gives the energy requirement at each level:

| Service standard | Low | Base | High |
|---|---:|---:|---:|
| Energy requirement | 783 | 202 | 0 |

### 7.4 Capacity classification counts (29 units)

| Band | Car | LEV |
|---|---:|---:|
| Exceeds operational capacity | 0 (0%) | 29 (100%) |
| Above practical capacity | 4 (13.8%) | 0 |
| Within practical capacity | 2 (6.9%) | 0 |
| Below viability utilisation | 23 (79.3%) | 0 |

**Unit-level checks:**

- LEV demand exceeds 24-hour nameplate (D/N > 1) in **27 of 29 units** (maximum 4.49). LEV D/O > 1 in 29 of 29 (maximum 23.8).
- Car: D/N ≤ 0.183 and D/O ≤ 0.57 in every unit.

### 7.5 Legacy comparison

| Metric | Legacy (reported) | Layered (reported) | Recalculated today |
|---|---:|---:|---|
| Car requirement, Dec 2027 | 5,183 | 1,938 | legacy 5,183 (`capacity_model_study`); **current engine 1,942** (norm-bound; energy 202) |
| Car requirement, Dec 2030 | 20,153 | 5,775 | 20,153 / 5,775 |
| Car units in first gap category ("short in all scenarios" + "verify first") | 27/29 | 4/29 | 27/29 / 4/29 |
| Central range, Dec 2027 (car) | 1,411–24,971 | 1,411–3,551 | layered current: 1,413–3,551 (`central_low` norm 1,413; `central_high` 3,551) |

**Small differences.** The 1,938 → 1,942 and 1,411 → 1,413 changes are norm-site counts: the current engine has 1,942 / 1,413 norm sites, against 1,938 in `capacity_model_study.json`. Section 2.3 shows whether that study file is still reproducible.

**Ten formulations at 2026-09** (`capacity_model_study.variants.observed`): demand/capacity and additional chargers (car / LEV).

| Formulation | Car D/C | LEV D/C | Car additional | LEV additional |
|---|---:|---:|---:|---:|
| previous | 6.151 | 48.62 | 2,801 | 33,779 |
| nameplate | 0.101 | 0.799 | 0 | 0 |
| operational | 0.347 | 4.078 | 0 | 14,715 |
| throughput (u_obs) | 5.054 | 40.13 | 4,113 | 51,565 |
| u = 0.10 | 1.648 | 13.09 | 658 | 15,927 |
| u = 0.20 | 0.824 | 6.54 | 0 | 7,305 |
| u = 0.30 | 0.549 | 4.36 | 0 | 4,431 |
| layered, no pooling | 1.078 | 16.76 | 88 | 75,352 |
| layered, no vehicle limit | 0.297 | 3.98 | 0 | 19,302 |
| **layered (selected)** | **0.641** | **12.38** | **0** | **73,661** |

**81-run sensitivity grid** (service × power × capacity scenario × hours, Dec 2027 additional chargers):

| | Car | LEV |
|---|---|---|
| Min / median / max | 0 / 0 / 2,985 | 16,313 / 108,811 / 372,230 |
| Bands | 45 within practical, 24 above, 12 exceed operational | 81 of 81 exceed operational |

**Largest swing by assumption:**

- Car: capacity scenario (823).
- LEV: vehicle power (126,303), then service standard (111,938).

**LEV demand / maximum listed LEV capacity.** The earlier figure was "4.1 times". It reproduces exactly as D/O = 4.078 at 2026-09 (operational capacity, central). At 2027-12 the ratio is 6.447. All 81 grid runs place LEV in "exceeds operational capacity".

**Not a build count.** A requirement derived by the model is not a construction target: the engine itself labels the LEV count "not a build count".

---

## 8. Geographic and accessibility metrics

Sources: `S56_summary.json`, `gap_layers.json`, `engine_summary.json`, `S57_summary.json`.

### 8.1 Detour ratio and road network

| Metric | Result | Previous reference |
|---|---|---|
| Routed / straight-line ratio, settlements 2–20 km from the nearest site (calibration set) | median **1.32**, P25 **1.20**, P75 **1.51**, n = 581 | 1.32 / 1.20 / 1.51: reproduced |
| Same ratio, all routed settlements | median 1.3545, P25 1.216, P75 1.563, P10 1.130, P90 1.998, n = 893 (2 of 895 not routable) | not reported earlier |
| By distance band (median) | 0.05–2 km 1.449 (n 294); 2–5 km 1.363 (190); 5–10 km 1.315 (235); 10–20 km 1.272 (156); 20–60 km 1.308 (18) | |
| Classifications unchanged, ×1.3 vs routed | 5 km 95.5%; 10 km 94.1%; 20 km 97.2% | "about 94–97%": reproduced |
| One-way length that is paired dual carriageway (engine corridors) | 6,935.9 of 7,137.1 km = **97.2%** | 97%: reproduced |
| Graph | 1,176,614 nodes; largest component 99.26% | |

### 8.2 Access thresholds (car-capable sites, all listings)

Shares are of 26,512 settlements:

| Detour factor | Beyond 5 km | Beyond 10 km | Beyond 20 km | Population share beyond 10 km (S37 WorldPop, estimate) |
|---|---|---|---|---:|
| 1.20 | 19,777 (74.6%) | 12,652 (47.7%) | 3,726 (14.1%) | 34.5% |
| **1.32 (engine)** | 20,424 (77.0%) | **13,885 (52.4%)** | 4,795 (18.1%) | **37.8%** |
| 1.51 | 21,287 (80.3%) | 15,506 (58.5%) | 6,477 (24.4%) | 42.2% |

**Population-weighted vs unweighted.** Beyond 10 km at ×1.32:

| Weighting | Share beyond 10 km |
|---|---:|
| Unweighted settlements | 52.4% |
| Place-type weighted | 50.2% |
| Population weighted | 37.8% |

**Underserved settlements by travel time** (posted speeds, not observed):

| Threshold | Settlements beyond | Share |
|---|---:|---:|
| 15 min | 18,301 | 69.0% |
| 30 min | 8,146 | 30.7% |
| 60 min | 738 | 2.8% |

**Rank changes under population weighting** (`population_weighting_comparison.json`; computed before the S54–S61 changes):

- planner efficiency Jaccard 0.903 between the population and place-type weightings;
- Spearman correlation of common-site ranks 0.953;
- median absolute rank shift 5.5;
- critical-site top-50 overlap 26 of 50.

### 8.3 Corridor coverage and gaps

| Measure | Result |
|---|---|
| Corridor length | 25,957 km |
| DC gap (S20 norm) | 17,911 km |
| Compliant share | 31.0% |
| Sites needed, one side | 1,224 |
| Heavy-duty NH compliant share | 1.07% |
| Urban proxy cells without a site | 718 of 1,493 (51.9% compliant) |
| Rank stability (median Spearman) | G1 0.997; G2 0.976; G3 0.931 |

### 8.4 Planned sites within each accessibility band (distance to the nearest listed car-capable site, 621 efficiency sites)

| Band | Sites |
|---|---:|
| ≤ 5 km | 390 |
| 5–10 km | 81 |
| 10–20 km | 116 |
| > 20 km | 34 |

**Candidate locations with usable coordinates:** 621 / 621 (100%) inside the Karnataka bounding box. One site (`KA-CAND-node-1384981733`, 14.2797 N, 74.4437 E) has `unit_key = None` and no census code.

### 8.5 RTO / district mapping coverage (reported separately)

**Crosswalk.** 67 RTO codes map to 29 units: 61 `verified_official` and 6 combined.

**Directory check (S54):**

- 67 directory codes = 67 crosswalk codes;
- 0 codes are missing on either side;
- 0 duplicates.

This is an office-code and office-address match. It does **not** establish jurisdiction (the taluks each office serves), so no jurisdiction accuracy is claimed.

**Registering-office totals.** S26 minus S35 totals = 783 registrations (`data_audit_flags`).

---

## 9. Site selection and planning metrics

### 9.1 Previous and current portfolios (5,000 lakh illustrative budget; efficiency mode, equity in brackets)

"Previous" = `outputs/prediction/portfolio.json` at git `c7648ad` / HEAD. "Current" = the working tree, reproduced by `pipeline --check`.

| Metric | Previous (HEAD) | Current |
|---|---:|---:|
| Candidates total | 4,372 | 4,372 |
| Excluded (within 100 m of an existing site; outside the boundary) | 914; 94 | 914; 94 |
| Candidates by category | A 1,067, B 793, C 2,512 | same |
| Selected sites | 383 (382) | **621 (623)** |
| Category mix A / B / C | 37 / 53 / 293 | 68 / 79 / 474 |
| Units with ≥ 1 site | 29 | 29 (+1 site without a unit) |
| Public cost (Rs lakh) | 4,997.1 | 4,993.5 |
| Total project cost (Rs lakh) | 7,583.4 | 9,231.2 |
| Public cost per selected site | 13.05 | **8.04** |
| Budget utilisation | 99.94% | 99.87% |
| Distance to the nearest listed car site: median, P25, P75, max (km) | 2.65, 1.28, 11.74, 54.0 | 2.42, 1.17, 9.70, 54.0 |
| Nearest OSM substation, median (km) | 1.76 | 1.85 |
| Under-served settlements reached (portfolio objective) | | 4,028 (4,001) |
| Corridor gap closed | | 7,550.7 km (42.2%) |
| Urban gap cells covered | | 340 (59.7%) |
| Category A share of subsidy (cap 20%) | | 19.81% |
| Objective vs random mean vs best baseline | | 1.385 vs 0.461 vs 0.670 |

**Population and settlements covered.** The per-site `covers.underserved_population` sum is 11,349,037, but this sum can double-count settlements shared by sites, so it is not a population-covered figure. The portfolio-level objective reports settlements: 4,028.

**Overlap between the previous and current portfolios:**

| Mode | Common sites | Jaccard | Removed | Added |
|---|---:|---:|---:|---:|
| Efficiency | 369 | **0.581** | 14 | 252 |
| Equity | 364 | 0.568 | 18 | 259 |

The change in site count is driven mainly by cost. The upstream cost per site fell from Rs 14.8 to 8.265 lakh (Section 10), and public cost per site fell 38%. That bought 238 more sites from a fixed budget.

### 9.2 Site-ranking stability and drivers of portfolio change

Current `sensitivity_efficiency` has 15 variants with a median Jaccard of **0.889** (HEAD: 0.804).

| Variant | Jaccard with the base portfolio |
|---|---:|
| Public cost × 0.7 | 0.717 (866 sites) |
| Settlement radius 5 km | 0.793 |
| Public cost × 1.3 | 0.796 (494 sites) |
| Budget × 0.8 | 0.826 |
| Settlement radius 20 km | 0.826 |
| Budget × 1.2 | 0.850 |
| Detour 1.51 | 0.874 |
| Detour 1.2 | 0.892 |
| Corridor weight × 2 | 0.902 |
| Settlement weight × 2 | 0.889 |
| Spatial prior: road | 0.899 |
| Spatial prior: activity | 0.918 |
| Urban weight × 2 | 0.936 |
| Spatial prior: place type | 0.944 |
| Spatial prior: population_raw | 1.000 |

- **Stability classes:** stable 567, moderately stable 48, sensitive 6. 410 sites are selected in every variant.
- **Efficiency vs equity Jaccard:** 0.932.

**Test D (stress):**

| Variant | Jaccard with base | Sites kept |
|---|---:|---:|
| Drop 20% of listed sites | 0.853 | 578 |
| Duplicate 10% of listed sites | 0.994 | 619 |
| Registrations × U(0.8, 1.2) per unit | 0.987 | 617 |

**Do configuration, cost, grid risk and population weighting change the portfolio?**

| Driver | Effect | Evidence |
|---|---|---|
| Cost assumption | **yes**, strongly | Jaccard 0.717–0.796 at ±30%. The HEAD → current change (upstream basis) gives Jaccard 0.58. |
| Population weighting | yes, moderately | place type → population 0.944 |
| Site configuration | yes, through cost | 84 kW configuration; the previous 72 kW is not run as a separate portfolio variant |
| Grid-risk bands | not tested as a separate variant | |

**Redundancy and spacing compliance.** The ladder plans 34 redundancy sites (Rs 264.5 lakh) and 92 field-verification sites (Rs 9.2 lakh). All selected sites respect the 100 m exclusion: excluded candidates = 914.

---

## 10. Cost and financial metrics

### 10.1 Per-site cost (PM E-DRIVE split, BESCOM Configuration 1: CCS2 60 + LEVDC 12 + LECCS 12 = 84 kW, 100 kVA)

Source: `pmedrive_costing.json`.

| Item | Rs lakh | Basis |
|---|---:|---|
| Charger hardware (EVSE incl. GST) | 6.60 (3.4 + 2 × 1.6); excl. GST 6.286 | S34 FAQ benchmark (officially published) |
| Upstream infrastructure (grid connection) | **8.265** | ESCOMs SR 2025-26 deposit contribution (officially published rates) **plus an assumed 0.5 km overhead 11 kV line** |
| – of which line extension 0.5 km | 3.397 (41.1% of upstream) | **assumption** (upstream at 0 km = 4.868) |
| Total project cost per site | 14.865 | derived |
| Cost per charger gun (3 guns) | 4.955 | derived |
| Public cost per site, Cat A / B / C | 14.551 / 11.012 / 6.612 | modelled subsidy rules |
| Operator contribution, Cat A / B / C | 0.314 / 3.853 / 8.253 | |
| Field verification | 0.10 per site (9.2 for 92 sites) | assumption |

**Grid-cost reference reproduced:**

- previous placeholder (BEE 2022) **Rs 14.8 lakh**;
- evidence-integrated estimate **Rs 8.265 lakh** (Rs 8.27 lakh rounded).

**Cost sensitivity** (public cost, Cat A / B / C):

| Variant | Cat A | Cat B | Cat C |
|---|---:|---:|---:|
| Line 0 km | 11.15 | 8.29 | 3.89 |
| Line 0.5 km (base) | 14.55 | 11.01 | 6.61 |
| Line 1 km | 17.95 | 13.73 | 9.33 |
| Line 2 km | 24.74 | 19.16 | 14.76 |
| Underground 0.5 km | 22.11 | 17.06 | 12.66 |
| Underground 2 km | 54.99 | 43.37 | 38.97 |
| BEE 2022 placeholder | 21.09 | 16.24 | 11.84 |

At Cat C, the line-extension assumption alone moves public cost by a factor of 3.8: from 3.89 (0 km) to 14.76 (2 km).

**Portfolio totals** (efficiency, current):

- total project cost Rs 9,231.2 lakh; public cost Rs 4,993.5 lakh (99.87% of the 5,000 budget);
- 621 sites affordable;
- in the intervention ladder, total public cost Rs 4,993.9 lakh: 589 new sites, 34 redundancy and 92 verification.

The budget itself is an illustrative planner input (no sanction found; S58 1,250 stations / Rs 777 crore is announced only).

### 10.2 KERC tariff check and its numerical effect

Sources: `scenario_model.json` vs `scenario_model.previous_2026-12-09.json`.

**Tariff values.** The current file uses Rs **4.50/kWh** energy and Rs **70/kW/month** fixed charge in every scenario. The previous file used illustrative Rs 10 / 9 / 8 per kWh with no fixed charge.

**Arithmetic check.** Fixed charge = 70 × connected kW × 12:

| Configuration | Connected kW | Fixed charge (Rs/yr) |
|---|---:|---:|
| DC 1-port | 60 | 50,400 |
| AC 2-port | 14.8 | 12,432 |
| Mixed | 74.8 | 62,832 |

All three match the file. Energy purchase halves (×4.5/9 at base): for example, DC base Rs 684,288 → 342,144.

**Numerical effect (base scenario):**

| Configuration | Annual operating margin, previous → current (Rs) | Break-even utilisation (before capex) | Simple payback (years) |
|---|---|---|---|
| DC 1-port | 123,256 → 415,000 | 0.1276 → 0.0901 | 36.51 → 10.84 |
| Mixed AC/DC | 255,792 → 619,500 | 0.1060 → 0.0763 | 20.72 → 8.56 |
| AC 2-port | −227,464 → −155,500 | 0.4026 → 0.2661 | negative margin in both |

All other numeric inputs in the calculator remain deliberately unsourced and illustrative. The outputs are arithmetic demonstrations, not forecasts.

### 10.3 Evidence-backed vs assumed cost components

| Component | Status |
|---|---|
| EVSE benchmarks | officially published (S34) |
| ESCOM SR rates and multipliers (1.58309 non-government) | officially published (S60) |
| KERC tariffs | officially published (S47) |
| 0.5 km line length | assumption |
| Field-verification cost | assumption |
| Budget | planner input |
| Category assignment | default C unless STU-operated, to verify |
| Lifecycle costs (F8) | blocked |

---

## 11. Timing and regional metrics

Sources: `requirements.json`, `timing_region_study.json`, `S65_*.csv`.

### 11.1 Lead time and decision dates

| Metric | Result |
|---|---|
| Lead-time distribution (selected `programme_evidence`) | 12 / 24 / 36 months (low / base / high). 12 = MHI plan; 36 = 71.2% of FAME-II stations operational after 35 months (6,645 of 9,332); 24 = provisional design choice. Previous 6 / 12 / 18. Reference "12/24/36" reproduced. |
| Unit-family decisions at base lead (24 months; 58 = 29 units × 2 families) | decide now (already short) 33 (car 4, LEV 29); decision date passed 10; decision date ahead 12; no shortage in horizon 3 |
| Decision dates passed, by lead time | 6 mo: 1; 12: 2; 18: 4; 24: 10; 36: 15 |

### 11.2 Grid connection deadline classifications (`S65_connection_deadlines.csv`, 21 rows)

| Instrument | Status | Rows | Deadlines |
|---|---|---:|---|
| Central rules (G.S.R. 125(E)) | in force | 6 | 3 / 7 / 15 days (maxima); 90 days for extension |
| KERC SoP Regulations 2022 | in force | 9 | 7 / 15 / 30 clear working days; extension LT 45, 11 kV 60, 33 kV 90, EHT 180; substation per DPR |
| KERC draft ESR 2026 | draft | 5 | |
| MoP draft 2026 | draft | 1 | |

The in-force KERC periods exceed the central maxima. Both rules are kept separate. No legal reconciliation is assumed.

### 11.3 Region states and threshold sensitivity

**Units in each regional state** (29 units):

| Family | Growth zone | Imminent risk | Critical shortage | Emerging shortage |
|---|---:|---:|---:|---:|
| Car | 15 | 10 | 4 | 0 |
| LEV | 0 | 0 | 14 | 15 |

Borderline classifications: car 2, LEV 5.

**Units changing state under threshold sensitivity:**

| Threshold varied | Value | Car | LEV |
|---|---|---:|---:|
| Pressure quantile | 0.25 | 7 | 7 |
| Pressure quantile | 0.40 | 3 | 3 |
| Pressure quantile | 0.60 | 2 | 2 |
| Pressure quantile | 0.75 | 7 | 7 |
| Rising ratio | 0.9 / 1.0 / 1.1 | 0 | 0 |
| Rising ratio | **1.2** | **29** | **29** |
| Minimum registrations | 500 | 2 | 1 |
| Minimum registrations | 1,000 | 3 | 3 |
| Capacity insufficient ratio | 0.8 | 1 | 0 |
| Capacity insufficient ratio | 1.25 | 2 | 0 |

The previous reference "7 per vehicle group at 0.25 or 0.75" is reproduced.

**Bulk/fleet flags.** The previous absolute rule gave 19 flags. Of these, 12 fell in statewide-surge months and 10 in the month before a gazetted policy break. The current `relative_to_state` rule **retains 7 and removes 12**. Confidence of the 19 classifications: high 10, medium 3, low 6. Registration totals are unchanged. The references "12 of 19" and "7 retained" are reproduced.

### 11.4 Agreement between office-level and statewide trends

- Test B share-method WAPE: 0.245 against naive 0.321.
- The sum of office-level S26 exceeds S35 by 783 registrations.
- Head-office outlier fences at 1.5 / 2 / 3 IQR flag 0 offices.

**Policy breaks.** 2024-04 is the only statewide level shift. 2023-06 is a pre-deadline spike (all-BEV pre-deadline ratio 1.526, at the 96th percentile). 2024-10 shows no statewide break.

---

## 12. Evidence coverage by category

### 12.1 Configuration entries (`configs/prediction_engine.json`)

**Scope.** 136 active `basis`-tagged entries. Six "see …" pointer entries are excluded, so nothing is counted twice. Categories are mapped from the config's own `basis` labels, with no relabelling. A file existing is not counted as evidence.

| Category | `basis` labels | Count | % of 136 | With a low/high range |
|---|---|---:|---:|---:|
| Directly measured | observed, measured, validated (desk-labelled sample) | 6 | 4.4% | 1 |
| Officially published | clause, officially_reported, official_specification, official_rate, reported, documented | 33 | 24.3% | 7 |
| Officially published (certified test-cycle) | certified | 5 | 3.7% | 5 |
| Survey-derived | surveyed | 11 | 8.1% | 11 |
| Derived | derived | 4 | 2.9% | 0 |
| Derived estimate | estimated, estimate | 3 | 2.2% | 2 |
| Proxy / cited, unverified | cited_unverified, secondary_report_unverified, cited, published_assumption | 9 | 6.6% | 5 |
| Assumptions | assumption, provisional_design_choice, provisional_unapproved, planner_input | 65 | 47.8% | 22 |

**Blocked or unavailable** (register): 14 of 82 entries are shown as `blocked` in the browser register (`src/engine/register-coverage.js`). In the config, 8 entries are `not_modelled` and 1 is `flagged_not_modelled`.

**Evidence coverage** = active parameters with usable supporting evidence / total active × 100. Measured + published + certified + surveyed + derived + estimate = 62 / 136 = **45.6%**.

These categories are not equal in strength:

- 6 entries (4.4%) are direct measurements;
- 23 of the 33 "officially published" entries are normative clauses (norms), not measurements of Karnataka conditions.

### 12.2 Other coverage measures

| Measure | Result |
|---|---|
| Entries with known uncertainty (low/high range) | 53 / 136 = 39.0% |
| Geographically limited sources | All 11 survey-derived entries are Bengaluru-only (S38, 2023), applied statewide. BESCOM utilisation (u_obs 0.0199) is BESCOM FY24 only. Availability shares are Bengaluru app check (0.5355) and OMC statewide (0.8496). |
| Parameter register status (82 entries, `PARAMETER_REGISTER.md`) | Implemented 36 (43.9%), Partial 24 (29.3%), Missing 22 (26.8%) |
| Browser register kinds (82) | control 45, output 14, blocked 14, read-only 9 |
| Acquired datasets with no file read by any code | S41–S45 (cross-checks / provenance of old values) |
| Acquired datasets read only through transcribed constants | S50, S51, S53 (in `build_supply_evidence.py`) |
| Acquired datasets not integrated into engine calculations | S67 K-GIS layers (only the K-GIS screen reads them; the BESCOM boundary is unused by the engine). The S37 1 km file is kept for comparison only. |
| Ground-truth samples | Test C: 180 BEE rows drawn, **0 labelled**. Desk-labelled match pairs: 47. Operating status of BEE rows: 0. |

---

## 13. Sensitivity and robustness results

Only the existing sensitivity configurations were run or read. No new ranges were introduced.

### 13.1 Minimum, base and maximum of key outputs

| Output | Minimum | Base | Maximum | Perturbation used |
|---|---:|---:|---:|---|
| Car additional chargers, Dec 2027 | 0 | 202 | 2,985 | 81-run grid (service, power, capacity scenario, hours at low/base/high) |
| LEV additional chargers, Dec 2027 | 16,313 | 120,219 (grid median 108,811) | 372,230 | same grid |
| Car requirement, Dec 2027 | 1,413 | 1,942 | 3,551 | `central_low` / `base` / `central_high` |
| Car energy requirement vs adoption ×0.6–1.6 | 0 | 202 | 730 | browser parity property |
| Car energy requirement vs service standard | 0 | 202 | 783 | high / base / low |
| Statewide cumulative registrations, Dec 2027 | 1,206,937 | 1,315,310 | 1,403,238 | P10 / P50 / P90 (scenario_unvalidated) |
| Practical capacity, car (kWh/day) | 126,475 | 229,381 | 326,243 | low / central / high |
| Practical capacity, LEV | 19,379 | 24,480 | 34,360 | low / central / high |
| Public cost per site, Cat C (Rs lakh) | 3.89 | 6.61 | 54.99 | line extension 0 km to underground 2 km |
| Portfolio sites | 494 | 621 | 866 | public cost ×1.3 / base / ×0.7 |

### 13.2 Classification changes, ranking changes and portfolio overlap

- **Region states:** 0–7 of 29 units change per family under the tested pressure quantiles. **29 of 29** change at rising ratio 1.2.
- **Capacity bands:** in the 81 runs, the car band is "within practical" in 45, "above practical" in 24 and "exceeds operational" in 12. The LEV band is the same in all 81.
- **Portfolio overlap:** median Jaccard 0.889 over 15 variants (minimum 0.717). Test D: 0.853–0.994.
- **Site rankings:** 6 "sensitive" and 48 "moderately stable" of 621 selected sites.

### 13.3 Segment-level forecast variation (P90 − P10) / P50 of cumulative registrations

| Segment | Dec 2027 | Dec 2030 |
|---|---:|---:|
| Statewide | 14.9% | 48.5% |
| Private 2W | 16.0% | 51.2% |
| Hire 2W | 84.0% | 214.2% |
| E-3W | 23.4% | 58.6% |
| Private car | 23.4% | 79.6% |
| Cab | 17.8% | 27.5% |
| Bus | 9.7% | 37.0% |
| Goods | 29.5% | 59.2% |
| Other | **825%** | **9,149%** |

**Forecast coherence.** The sum of the segment P50s exceeds the statewide P50:

| Date | Sum of segment P50 | Statewide P50 | Excess |
|---|---:|---:|---:|
| Dec 2027 | 1,366,755 | 1,315,310 | +3.9% |
| Dec 2030 | 3,363,901 | 2,940,682 | +14.4% |

### 13.4 Most influential parameters (absolute output swing, Dec 2027 requirement tornado)

**Car** (base 202):

| Rank | Parameter | Swing |
|---:|---|---:|
| 1 | Capacity scenario | 1,594 |
| 2 | Private-car kWh/km | 1,477 |
| 3 | Private-car km/day | 821 |
| 4 | Service standard | 783 |
| 5 | Private-car public share | 660 |
| 6 | Vehicle power | 202 |
| 7 | Hours | 168 |

**LEV** (base 120,219):

| Rank | Parameter | Swing |
|---:|---|---:|
| 1 | Vehicle power | 126,303 |
| 2 | Service standard | 111,938 |
| 3 | 2W km/day | 77,066 |
| 4 | Capacity scenario | 72,091 |
| 5 | 2W kWh/km | 58,384 |
| 6 | 2W public share | 33,991 |

Sensitivity to each continuous parameter is in Section 5.3:

| Family | Parameters | Sensitivity |
|---|---|---:|
| Car | private-car parameters | about +10 |
| LEV | 2W parameters | +0.88 |
| LEV | hire-2W parameters | +0.16 |
| LEV | e-3W parameters | +0.01 |

**Interaction.** Adoption × utilisation interaction is 1,429 chargers under the previous capacity model, so the effects are not additive.

---

## 14. Quantitative scorecard

The scorecard keeps the categories apart. No overall weighted score is given, because no documented project method defines weights.

| Category | Metric | Value | Documented target | Basis of the target |
|---|---|---:|---|---|
| Test correctness | Pass rate (passed / executed) | 92.1% (386/419) | all pass | test files |
| Test correctness | Failures + errors | 4 failures, 29 errors (31 missing inputs; 2 code/provenance drift) | 0 | |
| Parity | Exact | 90/90 = 100% | 100% | `parity.mjs` checks |
| Parity | Tolerance-based | 0/0 | | |
| Reproducibility | `--check` gates matching | 10/14 = 71.4% | byte-identical | builder `--check` contracts |
| Prediction accuracy (statewide, 156 obs) | MAE, RMSE, WAPE, bias | 2,732; 3,742; 14.2%; −3.1% | beat M0 (MAE 4,577; WAPE 23.8%) | selection rule |
| Prediction accuracy | MASE | 0.635 | < 1 and < M0 1.0645 | `selected_mase_below_1` |
| Prediction accuracy | Baseline improvement (MAE) | +40.3% (h1–h12 range +31.7% to +55.2%) | > 0 | |
| Prediction accuracy | Test A WAPE | 0.102 | < 0.1953 (M0) and < 0.1444 (M5) | Design doc Table 10 |
| Prediction accuracy | Test B WAPE | 0.2451 | < 0.321 | Design doc Table 10 |
| Interval calibration | Test F coverage | 64.3% (81/126) | 80% (pass band 70–90%) | `range_honesty.pass_rule` |
| Interval calibration | Recalibrated (chosen) | 73.0% (92/126) | 75–85% | register A8 |
| Planner validity | Holdout ratio | 1.2997 (CI 1.2312–1.3725) | ≥ 1.50 and CI lower bound > 1 | pre-registration |
| Planner validity | Secondary (beats amenity density) | 5/5 seeds | ≥ 4/5 | pre-registration |
| Inventory classification | Precision / recall / F1 (OCM 100 m, link) | 0.729 / 0.765 / 0.746 | highest F1 among tested radii | selection rule (no absolute target) |
| Evidence | Coverage | 45.6% (62/136); measured 4.4% | none documented | |
| Robustness | Portfolio median Jaccard | 0.889 | none (Design doc test D: no numeric rule) | |
| Robustness | Car capacity band stability | 45/81 runs in the base band | none | |

**Other explicit numerical targets found in code or documentation:**

- category A subsidy share ≤ 20% (current 19.81%: met);
- budget ≤ 5,000 lakh (4,993.5: met);
- viability utilisation 8–10% (cited);
- service standard P(wait) 0.2 / 0.3 / 0.5 (assumption).

---

## 15. Ranked weak-segment table

Ranking puts first the items that are failed tests or missed documented targets, then physically contradictory results, then large accuracy or stability weaknesses, then evidence gaps.

| Rank | Segment | Metric | Measured result | Target / baseline | Gap | Status |
|---:|---|---|---|---|---|---|
| 1 | Forecast intervals (statewide) | Test F coverage | 64.3% (81/126); h10–12: 1/18 | 80% (70–90% band) | −15.7 pp | **confirmed fail** |
| 2 | Site planner | Holdout recall ratio | 1.2997 (CI upper 1.3725) | 1.50 | −0.20 | **confirmed fail** |
| 3 | LEV supply–demand (units) | D / 24 h nameplate | > 1 in 27/29 units (max 4.49); D/O > 1 in 29/29 | ≤ 1 is physically possible | 27 units | **confirmed physically inconsistent** |
| 4 | Automated tests | Failures/errors | 2 drift failures; 31 missing-input errors | 0 | 33 | confirmed (2 code), environment (31) |
| 4a | Reproducibility of study/comparison outputs | `--check` gates | 10/14 match; capacity study, demand and supply comparisons DIFFER; population comparison CRASHES | byte-identical | 4 gates | **confirmed** |
| 5 | Segment intervals | Test F coverage per segment (engine function applied to segments) | 3W goods 23.8%, cab 38.9%, private car 40.5%, e-3W 42.1%, private 2W 48.4% | 80% | −31.6 to −56.2 pp | confirmed |
| 6 | Segment forecasts vs persistence | Horizons beating M0 | other 0/12; bus 6/12; 3W goods 9/12; e-rickshaw 11/12 | 12/12 | | confirmed |
| 7 | Segment interval width | (P90 − P10)/P50 | other: 825% (2027), 9,149% (2030) | | | confirmed implausible width |
| 8 | Car requirement | Sensitivity | ≈ +10 per private-car demand parameter; range 0–2,985 over 81 runs | | | confirmed high sensitivity |
| 9 | Region-state trend axis | Units changing at rising ratio 1.2 | 29/29 per family | | | confirmed unstable |
| 10 | Duplicate matching | Precision | ≤ 0.783 at every radius; 0.729 at 100 m | | | confirmed |
| 11 | Segment coherence | Σ segment P50 vs statewide P50 | +3.9% (2027), +14.4% (2030) | | | confirmed |
| 12 | Hire 2W, cab, e-3W demand | Survey n | approximated n = 33 per segment; public-share CI ×2.3–×8.6 | | | evidence gap |
| 13 | Supply status | Operating-status coverage | 0 / 8,246 BEE rows; 0 / 180 Test C labelled | | | evidence gap |
| 14 | Documentation consistency | A2 status | register-coverage.js "blocked, 43 of 68 offices" vs PARAMETER_REGISTER "Implemented … 67/67" | | | confirmed inconsistency (documentation only) |

---

## 16. Detailed investigation of weak segments only

**1. Forecast interval coverage.**

- **Issue:** engine P10–P90 bands cover 81 of 126 outcomes.
- **Coverage by horizon:**

| Horizon | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Inside / n | 15/16 | 15/15 | 14/14 | 8/13 | 9/12 | 7/11 | 5/10 | 4/9 | 3/8 | 1/7 | 0/6 | 0/5 |

- **Affected calculations:** P10/P90 of every forecast month; the cumulative fleet bands at 2027-12 and 2030-12; low/high scenarios downstream.
- **Root cause (established from the numbers):** bias turns negative from h7 (−1.8%) to h12 (−14.6%). The 2026 acceleration (2026 Jan–Sep observed 232,343, against 203,698 for all of 2025) reached the targets after all calibration errors were recorded. Long-horizon evaluations each need ≥ 6 earlier errors, so h12 has only 5 evaluations.
- **Numerical impact:** the chosen recalibration adds 8.7 pp (64.3% → 73.0%) and still falls 7.0 pp short of 80%.
- **Limitations:** only 13 origins, and methods compared on the same 126 evaluations (selection effect).

**2. Planner holdout.**

- **Issue:** the ratio is 1.2997; the bootstrap CI (1,000 resamples) excludes 1.50.
- **Per seed:** recall vs random mean.

| Seed | Planner recall | Random mean | Evaluated sites |
|---:|---:|---:|---:|
| 1 | 0.464 | 0.353 | 276 |
| 2 | 0.387 | 0.304 | 248 |
| 3 | 0.544 | 0.472 | 327 |
| 4 | 0.394 | 0.260 | 213 |
| 5 | 0.514 | 0.365 | 290 |

- **Affected calculations:** the claim that the planner locates sites like operators do.
- **Root cause:** not established. The test measures resemblance to operator listings, not need or optimality (the engine's own caveat).
- **Limitations:** hidden car-capable sites only; place-type pre-registration; the population-weighted run is post hoc.

**3. LEV supply–demand inconsistency.**

- **Issue:** at unit level, LEV public demand exceeds what listed LEV chargers could deliver at 100% use for 24 h in 27 of 29 units. Statewide D/O is 4.08 (2026-09).
- **Tests of explanations** (`supply_evidence_comparison.lev_anomaly`):

| Candidate explanation | Measurement | Verdict |
|---|---|---|
| Power ratings | demand is 0.596 of nameplate at BEE ratings, 0.18 at 12 kW for every row, against 2.0% metered | does not explain the gap |
| Listing coverage | | not testable |
| Battery swapping | | not testable |
| Private and host-connection charging | | not testable |

- **Root cause:** not established. Suspected drivers, by measured influence: the public share (stated main location 0.42 for private 2W, which raised LEV demand ×2.23 in the attribution) and vehicle power (LEV tornado swing 126,303).
- **Affected calculations:** the LEV requirement (120,219 at 2027-12), every LEV region state and band, and LEV parts of the shortage dates (29/29 "already short").
- **Status:** confirmed inconsistency; cause suspected.

**4. Failing tests.**

| Failure | Root cause | Model impact |
|---|---|---|
| (a) `test_tasks_cover_jobs` | interface change in `fetch_vahan_dashboard.tasks` (3-tuples) not reflected in the test | VAHAN fetch scheduling only, no model output |
| (b) Planning slice | provenance hash of `configs/source_register.csv` (35 → 85 rows) | other outputs byte-identical |
| (c) 31 errors/failures | `data/metadata/` and the S13 OCM raw/interim files are absent locally | coverage of the web export, gap analysis, day-4 and charging-map code is **untested today** |

All three causes are confirmed.

**4a. Reproducibility gates.**

| Gate | Issue | Root cause | Affected | Status |
|---|---|---|---|---|
| Capacity study | stale by 3 values: norm sites 1,938 → 1,942 | the study file predates the norm-site change | Section 7.5 quotes from it | confirmed |
| Demand and supply comparisons | differ; not itemised (each rebuild takes about 10 min) | per CLAUDE.md, both predate the layered capacity model | their charger counts (6,494 / 5,614; 11,400 / 21,855) belong to the previous capacity model | difference confirmed, content not itemised |
| Population comparison | `TypeError` | the current efficiency portfolio holds one site with `unit_key = None` and no census code: `KA-CAND-node-1384981733`, 14.2797 N, 74.4437 E. `_unit_shift` sorts unit keys, mixing `None` and strings. | the population-vs-place-type comparison (Section 8.2 figures and the 1.26 holdout reference) cannot be regenerated from current outputs | confirmed |

Why that site has no unit is not established. A plausible cause is that the point falls outside every Census 2011 polygon, but this was not tested.

**5–6. Segment forecasts.**

| Segment | Weakness | Measured result |
|---|---|---|
| Other | the selected model is M0 itself | 0 horizons better; MASE 8.11 |
| Bus | 6 of 12 horizons worse than M0 (h2–h7) | bias +171%; MAPE 973.5% over 137 non-zero months (19 zero-actual months excluded) |
| 3W goods | worse at h1–h3 | bias +29.6% |

- **Interval coverage:** below 50% for four of the five segments that feed public demand: cab 38.9%, private car 40.5%, e-3W 42.1% and private 2W 48.4%. Hire 2W reaches 69.0%.
- **Affected calculations:** segment fleets feed D (private 2W = 58% of public demand in 2026-09).
- **Limitations:** small monthly counts (bus 2,002 total, other 550), so percentage metrics are unstable. MASE uses per-origin in-sample scales.

**7. Segment interval width ("other").**

- **Issue:** P90 at 2030-12 is 408,883 against P50 4,448 (×92). That is physically implausible for a segment with 550 registrations since 2022.
- **Root cause:** M0 errors on a tiny series widened by √(h/12) beyond 12 months.
- **Impact on public demand:** none ("other" is not a public-planning segment). It does affect the segment coherence check (rank 11).

**8. Car requirement sensitivity.**

- **Issue:** the base requirement is a small residual. Energy demand of 251,611 kWh/day at 2027-12 exceeds practical capacity of 227,427 by about 24,000 kWh/day, so a ±30% change in one demand factor moves it by −100% / +306%.
- **Numerical impact:**
  - the requirement is held at 1,942 by the norm, so the reported 2027 figure is insensitive;
  - the energy part ranges 0–2,985 across the grid;
  - the 2030 figure (5,775) is energy-bound.

**9. Region-state trend axis.**

- **Issue:** the trend ratio (next-12 P50 / last-12) is 1.1694–1.1707 in all 29 units.
- **Root cause (confirmed from the output):** unit forecasts are trailing share × statewide forecast (the share method kept by test B). Every unit therefore inherits the statewide growth ratio.
- **Effect:** "rising" holds in 29/29 units at threshold 1.0, and the trend axis carries no unit-specific information. Moving the threshold to 1.2 flips all 29.

**10. Duplicate precision.**

- **Issue:** 27% of links at 100 m are labelled different operators. The pattern is co-located operators at malls and highway stops, which distance cannot separate.
- **Limitation:** of the 348 decisive labels, 301 are automatic, and only 47 desk labels exist. There is no field verification.

**11. Segment coherence.** Segments are forecast independently and not reconciled (by design). The +14.4% excess at 2030 is in `scenario_unvalidated` territory.

---

## 17. What works (numerical evidence)

- **Statewide registration forecast.**
  - 40.3% lower MAE than repeat-last-year over 156 out-of-sample evaluations.
  - Better at all 12 horizons; WAPE 14.2% vs 23.8%; MASE 0.635.
  - Test A WAPE 0.102 against 0.195 (M0) and 0.144 (M5).
- **Unit share allocation.** WAPE 0.245 against 0.321 for naive (377 unit-origin evaluations at h = 12).
- **Reproducibility.**
  - `pipeline --check` passed: outputs equal a fresh build.
  - Integration test byte-identical rebuild passed.
  - Python/browser parity 90/90 exact.
  - Cold-cache determinism holds.
- **Independent recomputation.**
  - D = N × d × e × p reproduces the engine's car and LEV demand exactly at 3 horizons × 3 fleet scenarios.
  - The KERC fixed-charge arithmetic matches for all 3 configurations.
- **Reproduction of earlier references.** Every earlier numerical reference checked in Sections 5–11 was reproduced: demand changes, legacy capacity figures, detour statistics, matching F1, grid cost, lead times, threshold changes and bulk flags. The two exceptions are the planner ratio (1.26 → 1.2997 under the current default weighting) and the "worse than repeat-last-year at h11–12" claim (not reproduced on MAE).
- **Car capacity is physically plausible.**
  - D/N ≤ 0.183 in every unit.
  - Layered practical capacity is above BESCOM metered energy, as a lower bound requires (6.9×); the previous model fell below it (0.61×).
- **Portfolio robustness to data stress.** Jaccard 0.987–0.994 for duplicates and ±20% registrations; 0.853 for dropping 20% of sites.
- **Detour calibration.** ×1.3 vs routed distance agrees on 94.1–97.2% of threshold classifications.

## 18. What fails or remains inconclusive (numerical evidence)

**Fails:**

- interval coverage 64.3% (and 73.0% after recalibration), against an 80% target;
- planner holdout 1.2997, against 1.50;
- 4 test failures and 29 errors (2 caused by drift in the working tree);
- 4 of 14 reproducibility gates (3 stale comparison/study files; 1 crash on a site without a unit).

**Physically inconsistent:** LEV demand exceeds 24 h nameplate in 27/29 units.

**Weak:**

- five public-demand segments have interval coverage of 38.9–69.0%;
- the bus and "other" forecasts are no better than persistence;
- the car requirement has about 10× sensitivity to each private-car demand factor;
- the region-state trend axis does not vary between units.

**Inconclusive:**

- **Effect of excluding UJOY listings:** not run as an engine scenario.
- **Grid-risk effect on the portfolio:** no variant.
- **Effect of site configuration (72 vs 84 kW) on portfolio composition:** no separate variant.
- **Population coverage of the portfolio:** only a per-site sum that may double count.
- **Comparison outputs predating the layered model:** the population, demand and supply comparisons. Their currency is reported in Section 2.3.

## 19. Missing ground truth and untestable metrics

| Metric | Why untestable | Missing ground truth |
|---|---|---|
| Accuracy of charger operational status, uptime, utilisation per site | no source records them | BEE status 0/8,246; Test C labels 0/180 |
| Realised and attempted public charging demand (A14/A15) | no session or energy data | CPO/OCPI sessions, ESCOM per-connection metering |
| Public charging share as energy | survey gives stated location | metered energy split home/public |
| Real-world kWh/km | certified values only | telematics |
| km/day outside Bengaluru | survey is Bengaluru-only | statewide travel survey |
| Active fleet (retirement) | deregistrations by fuel not published | VAHAN deregistrations |
| Forecasts beyond 12 months | no outcomes yet | first measurable after 2026-09 data accrue |
| Practical capacity / service standard | no queue or wait data | queue logs |
| Test E (energy consistency) | blocked | ESCOM EV-tariff energy by unit |
| Duplicate matching beyond 47 desk labels | 1,011 pairs unclear | field-verified pairs |
| RTO jurisdiction accuracy | directory gives addresses, not jurisdictions | taluk-level jurisdiction list |
| Grid headroom | no feeder, DT or substation loading published | ESCOM network data |
| Parcel availability (E2), lifecycle costs (F8), project milestones (G2–G4), shared cabinets (B8), status history (C10) | blocked register entries | as listed in the register |
| Comparisons with the NITI-WRI method and the Karnataka PM E-DRIVE approvals | method source / approvals not held | |
| Web export, gap analysis, day-4 modules, charging map (31 tests) | inputs absent on this machine (`data/metadata/`, S13 raw/interim) | restore the files to test |

## 20. Exact commands, output files and report artefacts

**Tests** (from `<repo>`; environment `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src`):

```
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider -rfEs <each file in Section 2.1>
node tests/js/parity.mjs
node tests/js/parity.mjs --json
```

**Reproducibility gates** (each `.venv/Scripts/python.exe <args>`; results in Section 2.3):

```
-m evinfra.prediction.pipeline --check
-m evinfra.prediction.dynamic_bundle --check
-m evinfra.prediction.capacity_model_study --check
-m evinfra.prediction.demand_evidence_comparison --check
-m evinfra.prediction.supply_evidence_comparison --check
-m evinfra.prediction.population_comparison --check
-m evinfra.prediction.timing_region_study --check
-m evinfra.prediction.prediction_archive --check
-m evinfra.analysis.build_demand_evidence --check
-m evinfra.analysis.build_supply_evidence --check
-m evinfra.analysis.build_planning_grid_evidence --check
-m evinfra.analysis.build_timing_evidence --check
-m evinfra.analysis.build_kgis_screen --check
scripts/build_site.py --check
```

**Not run** (resource-heavy, not required for the metrics above):

- `build_worldpop_population --check` (778 MB raster);
- `build_road_network_evidence --check` (documented at about 15 min).

**Not run because they overwrite existing files:**

- `node scripts/qa_scenario_workspace.mjs` and `node scripts/qa_site.mjs` (both rewrite the QA screenshots and reports);
- `node tests/js/parity.mjs --write`.

Browser QA evidence for today is therefore the headless-Chrome tests inside `test_prediction_integration.py` and `test_karnataka_bee_map.py` (both passed).

**Metrics calculated today** (in a scratch area outside the project; nothing written to the project):

- forecast MAE, RMSE, MAPE, WAPE, bias, interval width and per-segment test F (engine functions `rolling_backtest`, `select`, `error_quantiles`, `range_honesty` on `ingest.Inputs`);
- pair-level FPR/FNR from `data/processed/S48_match_pairs.csv`;
- D = N × d × e × p recomputation from `requirements.json` and `S46_demand_parameters.csv`;
- demand concentration across units;
- portfolio comparison against `git show HEAD:outputs/prediction/portfolio.json`;
- evidence-category counts from `configs/prediction_engine.json` `basis` tags;
- tornado sensitivity ratios;
- in-memory planning-slice rebuild and comparison.

**Output files read:**

- `outputs/prediction/`: `engine_summary`, `demand_forecast`, `requirements`, `portfolio`, `planner_backtest`, `pmedrive_costing`, `gap_layers`, `decision_support`;
- `outputs/dynamic/engine_bundle.json` (interval study);
- `outputs/capacity/capacity_model_study.json`;
- `outputs/demand/demand_evidence_comparison.json`;
- `outputs/supply/supply_evidence_comparison.json`;
- `outputs/population/population_weighting_comparison.json`;
- `outputs/timing/timing_region_study.json`;
- `outputs/financial_model/scenario_model.json` and `scenario_model.previous_2026-12-09.json`;
- `data/processed/`: `S46_demand_parameters.csv`, `S48_summary.json`, `S48_match_validation.csv`, `S48_match_pairs.csv`, `S56_summary.json`, `S57_summary.json`, `S65_connection_deadlines.csv`.

**Historical reports and outputs** were preserved. No previous comparison was overwritten.
