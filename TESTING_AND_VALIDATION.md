# Testing and validation

All results below come from commands actually run on 4 December 2026 (Windows 11, Python 3.14.7 in `.venv`, Chrome 158). Nothing is reported as passed unless it ran and passed.

## 1. Test suite

| File | Tests | Needs `data/` | What it covers |
|---|---:|---|---|
| `tests/unit/test_prediction_engine.py` | 43 | no (synthetic) | geometry (5), statistics helpers (3), forecasting (9), supply (3), gap properties (6), costing (2), requirements (3), planner (6), adversarial and I/O (6) |
| `tests/unit/test_prediction_integration.py` | 17 | yes | byte-identical rebuild, checksums, status/provenance/forbidden fields, input hashes, registration integrity, lineage and bounds, Karnataka-only, backtest folds and leakage, unit coverage, gap consistency, max rule, portfolio feasibility, pre-registration and verdict, national reconcile, `--check` entry point, frontend contract, headless-Chrome render |
| `tests/unit/test_doc_numbers.py` | 2 | outputs only | documentation drift gate (marked numbers = engine outputs) |
| `tests/unit/test_prediction_gap_closure.py` | 20 | no (synthetic) | capacity allocation and scenarios, evidence confidence, driver register, region thresholds, travel-time Dijkstra, preselected planning, intervention ladder, demand-evidence helpers (added 4 Dec 2026) |
| Pre-existing suites (`tests/unit`, `tests/maps`, `tests/validation`) | 253 | yes | earlier pipelines, maps, web export, VAHAN checks |

## 2. Commands

```sh
# engine: fast synthetic tests + documentation gate (seconds)
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_prediction_engine tests.unit.test_doc_numbers -v
# engine: integration, reproducibility, interface (~4 min; one full in-memory build)
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_prediction_integration -v
# reproducibility gate on its own
PYTHONPATH=src python -m evinfra.prediction.pipeline --check
# whole repository
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider -rfEs
# code quality
python -m ruff check src/evinfra/prediction tests/unit/test_prediction_engine.py tests/unit/test_prediction_integration.py tests/unit/test_doc_numbers.py scripts/serve_local.py
python -m ruff check src tests
```

## 3. Results

**Engine tests by category** (62 tests, final whole-repository run, all executed):

| Category | Tests | Executed | Passed | Failed | Skipped |
|---|---|---:|---:|---:|---:|
| Code quality | ruff on new code (0 findings); import of all 12 engine modules; `compileall`; `node --check src/modules/prediction-engine.js` | 4 checks | 4 | 0 | 0 |
| Unit | `SupplyTests` (3), `DocNumberTests` (2) | 5 | 5 | 0 | 0 |
| Integration | stage contracts, leakage, units, gaps, max rule, portfolio, pre-registration | 7 | 7 | 0 | 0 |
| Data integrity | inputs hashed, registrations, lineage and bounds, Karnataka-only, national reconcile, checksums | 6 | 6 | 0 | 0 |
| Mathematical | `StatsTests` (3), `CostingTests` (2), `RequirementTests` (3), `PlannerTests` (6) | 14 | 14 | 0 | 0 |
| ML / statistical | `ForecastTests` (9) | 9 | 9 | 0 | 0 |
| Geospatial | `GeoTests` (5), `GapTests` (6) | 11 | 11 | 0 | 0 |
| Adversarial | `AdversarialTests` (6) | 6 | 6 | 0 | 0 |
| End-to-end | byte-identical rebuild, `--check` entry point, frontend contract, headless render | 4 | 4 | 0 | 0 |

**Whole repository (latest run, after the gap-closure work):** `2 failed, 309 passed, 29 errors in 365.35s`. The integration file now has 22 tests, including 5 gap-closure checks.

**Whole repository (earlier run, before the gap-closure work):** `2 failed, 284 passed, 29 errors in 312.51s`.
- **Baseline before this work:** `2 failed, 222 passed, 29 errors`.
- **New tests:** the 62 new tests all pass (222 + 62 = 284).
- **Remaining failures:** the 2 failures and 29 errors are the same tests as at baseline (`test_web_export` ×2; `test_karnataka_charging_map`, `test_gap_analysis` and `test_day4_modules` errors). Each fails with `FileNotFoundError` for `data/raw/S13_ocm_karnataka_poi_polygon_2026-11-29.json` and related S13 interim/metadata files. Those files exist only in the recovery folder (`~/ev-infra-karnataka`), which is not on this machine. **NOT VERIFIED here**; no data were fabricated to make them pass.
- **Flaky test:** an intermediate whole-repository run also failed `tests/maps/test_karnataka_bee_map.py::test_browser_selftest`, because headless Chrome hung (300 s timeout). Rerun alone, the file passed 18/18, and it passed in the final run.

**Code quality, whole repository.** `ruff check src tests` reports 20 findings, all in pre-existing files this work did not edit:
- `src/maps/build_karnataka_bee_map.py` (4)
- `src/web_export/build_web_data.py` (3)
- `tests/maps/test_karnataka_bee_map.py` (7)
- `tests/maps/test_karnataka_charging_map.py` (6)

## 4. Analytical validation (results, not software tests)

| Check | Design | Result |
|---|---|---|
| Forecast selection | 13 rolling origins × 12 horizons, refit each origin, MASE | Selected model 0.635<!--n:forecast.mean_mase:f3--> against seasonal naive 1.065<!--n:forecast.seasonal_naive_mase:f3--> |
| Design doc test A | Fit to Dec 2024, predict 2025 | PASS (WAPE 0.102 against 0.195 and 0.144) |
| Design doc test B | Unit shares at h = 12 | Share method WAPE 0.245 against 0.321 for naive |
| Design doc test D | Drop 20% of sites, duplicate 10%, shift registrations ±20% | Jaccard 0.84<!--n:stress_test_d.0.jaccard_with_base:f2-->, 1.00<!--n:stress_test_d.1.jaccard_with_base:f2-->, 0.97<!--n:stress_test_d.2.jaccard_with_base:f2--> |
| Design doc test F | Nested P10–P90 coverage | **FAIL**: 67.5%<!--n:forecast.test_f_coverage:pct1--> (target 80%; 2026 regime shift) |
| Design doc test G | Selection frequency over 15 parameter variants | Median Jaccard 0.87<!--n:sensitivity_median_jaccard:f2--> |
| Rank stability | Spearman ρ across the gap-parameter grid | Median ρ 0.94–1.00 for all three families (ranks published) |
| Holdout backtest | Pre-registered, cluster-blocked, 5 seeds | **FAIL**<!--n:backtest.verdict:str-->: ratio 1.46<!--n:backtest.ratio_planner_to_random:f2--> (CI 1.40<!--n:backtest.bootstrap_95ci.0:f2-->–1.52<!--n:backtest.bootstrap_95ci.1:f2-->); secondary condition met (5/5) |
| Determinism | Rebuild in memory, compare bytes | 15 outputs identical (`--check`) |
| Rounds 1 tests C and E | Hand-labelled chargers; CEA energy | NOT VERIFIED: need manual labelling and CEA data |

## 5. Known failures and how to reproduce them

- **Test F and the holdout** fail by design of honest reporting. Their rules were fixed before the results were seen. Reproduce them with the pipeline command, then read `demand_forecast.json` → `statewide.range_honesty` and `planner_backtest.json`.
- **Pre-existing S13-dependent tests:** restore the recovery-folder files into `data/raw`, `data/interim` and `data/metadata`, then rerun `python -m pytest`.
- **Serving the interface:** use `python scripts/serve_local.py`. With `python -m http.server`, Chrome on Windows intermittently showed "Failed to fetch" for multi-MB JSON (`reports/ralph_loop_log.md` #12).
