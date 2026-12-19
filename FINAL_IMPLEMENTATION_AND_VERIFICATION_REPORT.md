# Final implementation and verification report: Karnataka prediction and decision engine

Date: 4 December 2026 · Branch: `feature/ka-ev-registrations` · Executed from `ins_pred.md`

**Superseded in part (4 December 2026):** the gap-closure work is reported in `PREDICTION_ENGINE_GAP_CLOSURE_REPORT.md`. Marked numbers below are kept current; unmarked counts (for example test totals) describe the earlier delivery.

Marked numbers (`<!--n:…-->`) are checked against `outputs/prediction/engine_summary.json` by `tests/unit/test_doc_numbers.py`. Methods and assumptions are in `MODEL_AND_METHODOLOGY.md`, and every defect found and fixed is in `reports/ralph_loop_log.md`.

## A. Executive summary

**What was implemented.** A nine-stage, standard-library prediction and decision engine (`src/evinfra/prediction/`), run by one command (`PYTHONPATH=src python -m evinfra.prediction.pipeline`). It covers:
- data audit;
- an evidence-graded unified charger supply layer (BEE + Open Charge Map + OSM);
- a backtested battery-EV registration forecast (statewide, by vehicle segment and for 29 official district units);
- MoP 2024 norm gaps (corridor, heavy-duty, urban grid), settlement access, resilience and reliability evidence gaps;
- charger requirements as max(norm, energy), region states and shortage dates;
- PM E-DRIVE category costing from the held S34 documents;
- a budgeted maximal-coverage site planner with five baselines, a budget curve, a sensitivity grid and stress test D;
- a pre-registered spatial holdout backtest;
- an all-India state indicator table;
- an interface module that shows all of it from the JSON outputs.

**What works end to end.**
- The pipeline runs from the processed register datasets to 15 outputs in about 90 seconds.
- It is byte-identical on rebuild (`--check`, and a test).
- The interface renders the outputs in headless Chrome, with all 7 modules loading.

**Headline results (4 Dec 2026 run).**
- **Forecast:** next 12 months 334,193<!--n:forecast.next_12_months.p50:int--> BEV registrations (P50). MASE 0.635<!--n:forecast.mean_mase:f3--> against 1.065<!--n:forecast.seasonal_naive_mase:f3--> for seasonal naive.
- **Supply:** 6,384<!--n:supply.sites:int--> listed sites.
- **Corridors:** DC compliance with the 20 km norm on 25,957<!--n:gaps.corridor_km:int--> NH/SH centreline km is 31.0%<!--n:gaps.dc_compliant_share:pct1-->.
- **Access:** 52.4%<!--n:gaps.car_access_beyond_10km_share:pct1--> of settlements are more than 10 km from a car-capable site.
- **Requirement:** 1,942<!--n:requirements.car_family.base.requirement_2027_12:int--> extra car sites by December 2027 in the base case, set by the coverage norm. The central range is 1,413<!--n:requirements.car_family.central_low.requirement_2027_12:int-->–3,495<!--n:requirements.car_family.central_high.requirement_2027_12:int-->. Capacity is now the layered model's practical capacity (`reports/CAPACITY_MODEL_REPORT.md`); the previous formula, which used observed utilisation as the limit, gave 5,183.
- **Portfolio:** 612<!--n:portfolio_efficiency.sites:int--> model-selected candidate sites for an illustrative INR 50 crore public budget.

**What remains incomplete or failed (published, not hidden).**
- **Range-honesty test F failed:** 67.5%<!--n:forecast.test_f_coverage:pct1--> coverage against the 80% target, because of a 2026 regime shift.
- **The pre-registered holdout backtest failed:** a planner/random ratio of 1.46<!--n:backtest.ratio_planner_to_random:f2--> against a required 1.5. The improvement is real (CI 1.40<!--n:backtest.bootstrap_95ci.0:f2-->–1.52<!--n:backtest.bootstrap_95ci.1:f2-->), but below the bar.
- **Not built:** the national map view, the outside-person acceptance test, hand-labelled charger checks (test C), the CEA energy check (test E), delivery tracking and live status.
- **Git:** the first commit attempt was blocked by the permission policy. Delivery went ahead after the owner chose "commit all and push" (section K).

**Overall: IMPLEMENTED WITH LIMITATIONS** (section L).

## B. Source alignment

| Source | Found | How it was followed |
|---|---|---|
| `deep-research-report-2.md` (primary) | Yes | Stale figures replaced with held, dated sources, and unverified national counts not used. Dedupe at 50–100 m (100 m mutual NN, with 25/50/100/150 m sensitivity). Connector compatibility enforced (legacy GB/T and CHAdeMO excluded from car capacity). Benchmark costs and categories A/B/C taken from S34. Out-of-sample validation with leakage tests. Data / algorithm / demo-ready gates run. Tests and data sanity checks added |
| original design document PDF | Yes (repo root) | Commitments mapped in section J. Its own equations (1)–(4), Table 3 segments, Table 4 region states, five gap types, efficiency and equity modes, and Table 10 tests A, B, D, F and G were implemented as written |
| Phase 1 plan | **Not found** in the repository. A Telegram download named "Phase 1 – Data Requirements Towerrunning.pdf" is outside the repo and its title does not match this project | Fallback: an earlier project note (not included in this repository) "Phase 1: national BEE layer" shaped the national table |
| Competitive analysis | `COMPETITIVE_ADVANTAGE_BLUEPRINT.md` found. The competitor folder `saanp/` is **not on this machine** | Adopted: BEE-led graded supply, MoP-norm gaps, settlement access, budgeted greedy with the ½(1−1/e) fallback, baselines, Jaccard sensitivity, cluster-blocked holdout (an improvement on row-level holdouts), PM E-DRIVE costing, doc-drift gate, national table. Rejected per the blueprint: LLM agent, capture-recapture, SARIMA on annual points, name-matched crosswalks, composite gap index |
| Repository spec `PREDICTION_ENGINE_SPEC (2).md` | Yes | Stage layout, model set, MASE selection, empirical intervals and pass-rule structure |

**Material deviations (evidence in `MODEL_AND_METHODOLOGY.md` §2):**
- S35 replaces S26 as the forecast input, because it is complete and carries vehicle class.
- The official RTO→district crosswalk (S30/S31) is used at unit level, labelled "registering office, estimate". CLAUDE.md still calls it "not recovered"; that statement predates commit `0cca042`.
- EVSE costs use BEE's **October 2025** benchmarks from the held S34 FAQ, not the August 2022 values cited in Design doc and the research report.
- GST on chargers was verified at 5% (GST Council) and replaced an 18% assumption.
- The NITI–WRI grid-cell method (Design doc §5, method 2) was not reproduced, because the handbook is not held. An amenity-density baseline stands in and is labelled as such.

## C. Final architecture

See `ARCHITECTURE.md`. In summary:

```
data/raw ─(existing builders)─► data/processed register datasets ─► engine stages 0-8 ─► outputs/prediction/*.json
                                                                                          └► index.html + prediction-engine.js
Stage 0 ingest/audit → 1 supply → 2 forecast → 3 gaps → 4 requirements → 5 costing → 6 planner → 7 backtest → 8 national
```

- **Configuration:** `configs/prediction_engine.json`. Every value carries a basis and source.
- **Pre-registration:** `configs/prediction_backtest_preregistration.json`.
- **Errors:** centralised in `pipeline.build`; a failing stage exits with code 2 and names the stage.

## D. Implementation inventory

| Component | Status | Files | Verification evidence |
|---|---|---|---|
| Data ingestion | VERIFIED | `prediction/ingest.py` (existing fetchers unchanged) | `data_audit.json`; `test_inputs_are_hashed_and_policy_pdfs_match_the_register`; `test_missing_input_file_is_a_clear_error` |
| Data processing | VERIFIED | `prediction/supply.py`, `forecast.monthly_series` | Lineage check (each of 6,056 + 386 + 67 records exactly once); `test_supply_lineage_counts_and_bounds`; `test_absent_s35_cells_are_published_zeros_not_missing` |
| Geospatial engine | VERIFIED | `prediction/geo.py`, `gaps.py` | k-d tree equals brute force; `max_km` regression; way-length check (29,203.9 km sampled = summed); 11 geospatial tests |
| Base prediction engine | VERIFIED | `prediction/forecast.py` | 936-row backtest table; leakage poisoning test; test A passed |
| Advanced forecasting | PARTIAL | `forecast.py` (segments, units, intervals, S-curve challenger) | Test B passed. Test F **failed** (published). Policy-switch dummies not implemented |
| Gap analysis | VERIFIED | `gaps.py` | Monotonicity property tests; ranks published only where median ρ ≥ 0.8 (all three pass); `test_gap_layers_are_consistent` |
| Charger requirements | VERIFIED (assumption-driven) | `requirements.py` | Hand-calculated formula tests; max-rule test; tornado. Demand factors from S46 (surveyed and certified). Charger side (S48): rated kW and Karnataka availability from evidence; hours an assumption |
| Site optimisation | VERIFIED | `planner.py` | Budget-feasibility, best-single, brute-force bound, tie-break and cap tests; beats random P95 at all 8 budgets; stress test D |
| Financial/policy analysis | VERIFIED | `costing.py` | Hand-calculated A/B/C splits; cap check; S34 clause references; GST verified |
| Interface | VERIFIED | `src/modules/prediction-engine.js`, `index.html`, `src/app.js`, `src/styles.css`, `scripts/serve_local.py` | Headless-Chrome render test: verdict, site list and 384 markers; all 7 modules load |
| Reporting | VERIFIED | `engine_summary.json`, documentation set, `test_doc_numbers.py` | Doc-drift gate passes |
| Holdout validation | VERIFIED (verdict FAIL) | `backtest.py` | Pre-registration hash receipt; leakage check per seed; verdict logic test |
| National layer | PARTIAL | `national.py` | Reconciles to 39,641 BEE rows; anomaly flag (HR207). No national map in the UI |

## E. Data audit

Full details are in `DATA_DICTIONARY.md` and `outputs/prediction/data_audit.json`.

**Datasets used.**
- S35 (VAHAN BEV by RTO × class × month, 14,445 cells, 57 months, complete).
- S26 (cross-check).
- Official crosswalk (67 RTOs → 29 units).
- S18/S19 (BEE: 8,246 rows, 8,232 with valid coordinates, 6,056 sites).
- S11 (OSM, 67), S13 (OCM, 386, via the Day 3 export).
- S23 (OSM roads, settlements, amenities, fuel, parking, power).
- S20 (Census 2011 polygons).
- S33/S34 (policy PDFs, hash-checked).
- S16/S24 (national).

**Quality findings.**
- No duplicate keys or negative values in S35. S35 − S26 = 783<!--n:data_audit_flags.s26_minus_s35_total:int--> registrations, explained by S24's 33 unpublished RTO-months.
- No BEE row has an operating status (0<!--n:data_audit_flags.bee_rows_with_operating_status:int-->).
- Six BEE rows have latitude = longitude and 8 fall outside the polygons. All are excluded and counted.
- Yadgir's OSM amenity density is a mapping artefact (handled; Ralph #3).
- S24 office HR207 is anomalous (flagged; Ralph #9).
- The raw S13 file is absent from this checkout. Its SHA-256 is recorded in the export it was read from.

**Provenance.** Every output embeds input SHA-256s and the config hash.

## F. Model and prediction results

| Model (statewide, 13 origins × 12 horizons) | Mean MASE | WAPE |
|---|---|---|
| M2 damped Holt-Winters (log) | 0.644 | 0.144 |
| M5 straight line | 0.747 | 0.168 |
| M3 log-linear + month dummies | 0.790 | 0.179 |
| M1 naive × YoY | 0.837 | 0.188 |
| M0 seasonal naive | 1.065<!--n:forecast.seasonal_naive_mase:f3--> | 0.238 |
| M4 logistic S-curve | 1.945 | 0.436 |
| **Selected: mean of M2 + M5** | **0.635**<!--n:forecast.mean_mase:f3--> | — |

**Tests.**
- **Test A** (fit to Dec 2024, predict 2025): PASS. WAPE 0.102 against 0.195 for repeat-last-year and 0.144 for the straight line.
- **Test B** (unit shares, h = 12): the share method's WAPE is 0.245, against 0.321 for unit seasonal naive.
- **Test F:** FAIL, 67.5%<!--n:forecast.test_f_coverage:pct1--> inside P10–P90.

**Uncertainty.** Empirical log-error quantiles per horizon. Validated to 12 months; beyond that, results are labelled `scenario_unvalidated`.

**Planner.**
- Objective 1.086<!--n:portfolio_efficiency.objective:f3-->, against a random mean of 0.417<!--n:portfolio_efficiency.random_mean_objective:f3--> and the best simple rule at 0.438<!--n:portfolio_efficiency.best_baseline_objective:f3-->. This is the engine's own objective.
- Sensitivity median Jaccard 0.87<!--n:sensitivity_median_jaccard:f2-->.
- Stress test D: dropping 20% of sites gives Jaccard 0.84<!--n:stress_test_d.0.jaccard_with_base:f2-->.

**Holdout (independent check).** FAIL<!--n:backtest.verdict:str-->. The planner found 727<!--n:backtest.planner_hits:int--> of 1,352<!--n:backtest.evaluated_sites:int--> hidden sites.

**Limitations.** No utilisation or status data. Demand is by registering office. Energy factors are assumptions. Regime shift in 2026.

## G. Testing and verification

Commands and full detail are in `TESTING_AND_VALIDATION.md`. Engine tests (62) by category, from the final run:

| Test category | Executed | Passed | Failed | Skipped | Status |
|---|---:|---:|---:|---:|---|
| Code quality (ruff on new code, import of 12 modules, compileall, `node --check`) | 4 | 4 | 0 | 0 | VERIFIED |
| Unit tests (supply transforms, doc gate) | 5 | 5 | 0 | 0 | VERIFIED |
| Integration tests (stage contracts, leakage, max rule, feasibility, pre-registration) | 7 | 7 | 0 | 0 | VERIFIED |
| Data integrity (inputs, lineage, bounds, Karnataka-only, national reconcile, checksums) | 6 | 6 | 0 | 0 | VERIFIED |
| Mathematical checks (OLS, quantiles, Spearman, costing, energy formulas, greedy bound) | 14 | 14 | 0 | 0 | VERIFIED |
| ML/statistical validation (forecast models, leakage, MASE, bands, history) | 9 | 9 | 0 | 0 | VERIFIED (analytical test F and holdout: FAIL, published) |
| Geospatial tests (haversine, k-d tree, sampling, grid, gap properties) | 11 | 11 | 0 | 0 | VERIFIED |
| Adversarial tests (missing columns/files, write guard, NaN, duplicates, extremes, aliases) | 6 | 6 | 0 | 0 | VERIFIED |
| End-to-end tests (byte-identical rebuild, `--check` entry point, frontend contract, headless render) | 4 | 4 | 0 | 0 | VERIFIED |

**Whole-repository pytest, final run:** see `TESTING_AND_VALIDATION.md` §3. The pre-existing failures need recovery-folder inputs that are absent from this checkout. They fail the same way as at the start of the task.

## H. Files created and modified

**Created.**
- `configs/prediction_engine.json`
- `configs/prediction_backtest_preregistration.json`
- `src/evinfra/prediction/` (13 modules)
- `src/modules/prediction-engine.js`
- `scripts/serve_local.py`
- Tests: `tests/unit/test_prediction_engine.py`, `tests/unit/test_prediction_integration.py`, `tests/unit/test_doc_numbers.py`
- `outputs/prediction/` (13 data files, plus `run_manifest.json`, `checksums_sha256.txt` and `backtest_preregistration_receipt.json`)
- Documentation: `ARCHITECTURE.md`, `DATA_DICTIONARY.md`, `MODEL_AND_METHODOLOGY.md`, `TESTING_AND_VALIDATION.md`, this report, `reports/ralph_loop_log.md`

**Modified.**
- `index.html`: engine section, and status of the three planned module cards.
- `src/app.js`: import, init and module labels.
- `src/styles.css`: appended `pe-*` styles.
- `README.md`: engine section and serve note.

**Deleted.** None.

**Not touched.** `data/raw`, `data/reference`, `data/processed`, and the existing outputs and builders.

## I. Remaining limitations

**Missing data.**
- Operating status, utilisation and uptime: no source holds them.
- Active fleet.
- EV × transport/owner type (S35 is class only).
- CEA ESCOM energy data, so test E is not done.
- Population raster.
- State-notified urban areas.
- PM E-DRIVE approvals for Karnataka.
- NITI–WRI handbook.
- Raw S13 OCM snapshot (the derived export was used).

**Unverified.**
- Demand factors (km/day, public share) come from a Bengaluru-only survey (S38), and kWh/km is certified, not real-world (S46). Charger hours are an assumption. Availability is Karnataka's reported station operating share, not uptime. Utilisation is corroborated only in aggregate by BESCOM metered energy (S48).
- The utilisation band is cited in Design doc but was not re-read. The old cab 200 km/day turned out to be an ICCT planning assumption (S42) and is replaced.
- The 2022 upstream benchmark stands in for the DISCOM demand note.
- Categories are modelled from OSM tags.

**Known defects and failures.**
- Test F fails, because of the 2026 regime shift.
- The holdout fails its pre-registered 1.5× bar.
- Two segment forecasts (2W-for-hire, 3W goods) have MASE > 1.

**Pre-existing test failures needing manual action.**
- Two web-export failures and 29 errors (map, gap-analysis and Day 4 suites) need `data/raw/S13_ocm_karnataka_poi_polygon_2026-11-29.json`, the S13 interim files and `data/metadata/checksums_sha256.txt` from the recovery folder (`~/ev-infra-karnataka`), which is not on this machine.
- One headless-Chrome BEE-map test hung once (300 s timeout) and then passed 18/18 on rerun. It is flaky, not broken.

**Manual steps still required.**
- Outside-person acceptance test (Design doc §3.5).
- Hand-labelled charger sample (test C).
- Field verification before any site is funded.

## J. Competition readiness: requirements-to-implementation matrix

| Submission requirement (Design doc) | Implementation | Evidence | Status |
|---|---|---|---|
| Functional prototype: working Karnataka planner (Table 12) | `evinfra.prediction.pipeline` + interface module | E2E tests; `--check` byte-identical; headless render | Verified |
| Interactive national GIS map with state indicators (Table 12) | `national.py` state table (36 states) | `national_indicators.json`; reconcile test | Partial: table only, no national map view |
| Analytical methodology document, updated with results | `MODEL_AND_METHODOLOGY.md` | Doc-drift gate | Verified |
| Requirements for 31 districts + budgeted portfolios (Table 12) | 29 official crosswalk units (combined units not split) + statewide; portfolios in efficiency and equity modes | `requirements.json`, `portfolio.json` | Partial: 29 units on a registering-office basis, not 31 districts |
| Decision-support dashboard passing the acceptance test | Engine module in `index.html` | Render test | Partial: the budget is changed in config and rerun, not in the UI; outside-person test not run |
| Demonstration: Bengaluru urban and Bengaluru–Mysuru corridor; video | Statewide run includes both; corridor table per NH/SH | `gap_layers.json` → `corridors` | Partial: no dedicated walkthrough or video |
| Evidence layer with lineage and confidence (§3.1) | Unified supply, grades A/B/C, lineage | Lineage test; radius sensitivity | Verified (grades are evidence, not working status) |
| Supply rules: GB/T and CHAdeMO excluded from car capacity (§3.1) | `legacy_dc` class | Class tests | Verified |
| Segments from VAHAN filters (Table 3) | 7 segments from S35 classes | `demand_forecast.json` → `segments` | Partial: class only (no transport/owner split) |
| Five gap types; gap only if it holds in both scenarios (§3.3) | G1–G5; "confirmed" versus "verify first" | `gap_layers.json` | Verified (reliability = evidence gap) |
| Eight region states (Table 4) | `requirements.py` | Region-state test | Verified as labelled estimates |
| Eq. (1)–(3) capacity and requirement | `requirements.py` | Hand-calculated tests | Verified |
| Eq. (4) shortage and decision dates | `requirements.py` | Output per unit | Verified as estimates |
| Fleet forecasting, S-curve, horizons 2027 and 2030 (§3.4) | 6 models incl. S-curve challenger; 2027-12 and 2030-12 | Backtest tables | Partial: S-curve lost the backtest; policy-switch dummies not built |
| Budgeted greedy, demand per rupee, efficiency and equity (§3.5) | `planner.py` | Planner tests; budget curve | Verified |
| PM E-DRIVE categories, cost split, Cat C rule (§3.5) | `costing.py`, Cat A cap enforced | Costing tests | Verified (updated to Oct 2025 benchmarks) |
| Site-card fields (§3.5) | `portfolio.json` → `sites` | Fields present | Partial: no per-site capacity range; access hours and grid risk unknown |
| Delivery tracking and live status (§3.5, Fig. 6) | Not built | — | Missing (needs operator feeds; simulated feed not built) |
| Validation: proportional, NITI–WRI, Mysuru run, PM E-DRIVE approvals, engine modes (§5) | Proportional, farthest-first (generalised Mysuru), amenity-density stand-in, random, substation; both modes | `portfolio.json` → `baselines` | Partial: NITI–WRI and approvals not available |
| Test A registration backtest | `forecast.test_a` | PASS | Verified |
| Test B spatial split | `forecast.unit_forecasts` | Share beats naive | Verified |
| Test C hand-labelled chargers | — | — | Missing (manual) |
| Test D data stress | `planner.run` stress | Jaccard 0.76/0.99/0.98 | Verified |
| Test E CEA energy consistency | — | CEA not held | Missing |
| Test F range honesty | `forecast.range_honesty` | 64.3% | Verified, result FAIL |
| Test G decision stability | Selection frequency over 11 variants | `stability_selection_frequency` | Verified |

**Readiness.**
- **Research report:** the data-validation, algorithm and demo-ready gates are met.
- **Design doc core analytics (§3.1–3.5 maths, tests A, B, D, F, G):** implemented and verified, with two published failures.
- **Product commitments:** the national map, acceptance test, corridor demo or video, delivery tracking and tests C and E remain open.

The project is **not** claimed to be fully competition-compliant.

## K. Git delivery

| Item | Value |
|---|---|
| Branch | `feature/ka-ev-registrations` |
| Remote | `origin` = `https://github.com/psdspace0073/planevo.git` |
| First attempt | A commit of the pre-registration file alone was refused by the Claude Code permission classifier ("Destructive or Unwanted Actions"). It was not retried or worked around. A SHA-256 receipt recorded before the first backtest run stood in. The owner then chose "commit all and push" |
| Commit 1 | `09c45bf`: a merge commit. The repository held an unfinished merge of `origin/main` (`1f31801`, "Sync Karnataka recovery rebuild"), staged before this session; this commit completes it. It also adds the untracked files the merged frontend and tests need (BEE map builder, module and tests; VAHAN validation checks; audits; source documents). Local inventory dumps and manual-inspection bundles are excluded |
| Commit 2 | `7098f16`: the prediction engine, outputs, tests, interface module, documentation and `.gitattributes` (LF for engine outputs) |
| Push status | **Pushed** on 4 Dec 2026: `git push origin feature/ka-ev-registrations` → `213cf95..7098f16` (fast-forward, no force). The branch was 0 behind and 0 ahead of the remote afterwards |
| Commit 3 | This report update (records the hashes above); pushed the same way |
| Not committed | `_project_files_clean.txt`, `_repo_file_inventory*.txt` (local inventory dumps) and `data/manual inspection reports/` (binary audit bundles), per the owner's choice |

## L. Final verdict

**IMPLEMENTED WITH LIMITATIONS.**

**What works:**
- The engine runs end to end from one command, reproducibly.
- Every stage is tested: 62 engine tests across 9 categories pass in the final run.
- The interface shows the real outputs.
- Every value carries its status and provenance.

**Material limitations:**
- **Validation:** two analytical validations fail their pre-set bars, and both are published: forecast range honesty, and the planner holdout at 1.26× random against 1.5× required.
- **Requirements:** they rest on Bengaluru survey and certified demand factors (S46), S48 charger evidence (rated kW, reported availability), survey-derived vehicle power and busy-hour peaks (S38), and an assumed service standard and hours.
- **Design doc product commitments still open:** the national map, the outside-person acceptance test, the corridor demo or video, tests C and E, and delivery tracking.
- **Delivery:** git delivery went ahead after the owner chose "commit all and push" (section K).

It is not "COMPLETE AND VERIFIED", because critical acceptance items remain open. It is not "PARTIALLY IMPLEMENTED", because the core engine is complete and verified.
