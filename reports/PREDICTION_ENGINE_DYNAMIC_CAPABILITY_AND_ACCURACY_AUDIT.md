# Prediction Engine: Dynamic Capability, Adaptation and Accuracy Audit (Karnataka)

Audit date: 5 December 2026 · Branch `feature/ka-ev-registrations` at `c7648ad` · Instruction file: `CHECK_CAP (1).md`

**What this is.** A read-only audit and an implementation roadmap. No source code, dataset, configuration, generated output or Miro item was changed. This file is the only thing written.

**Sources, in order of authority used**

1. The Miro board `uXjVEGMgBeU=`. All 213 items were read, in four areas:
   - "PS 1 · Theme 1 — EV Infra Map India", the problem-statement map;
   - the stakeholder workflow and directive-generation flow;
   - "EV Infra Map India · Source of Truth", the Design doc methodology in eight panels;
   - "Design doc Submission · Eight-Phase Planning Flow" and "Planevo · Prediction Engine · Architecture & Build Flow".
2. The code in `src/evinfra/prediction/` (14 modules, about 4,900 lines) and `configs/prediction_engine.json` (1,277 lines).
3. The generated outputs in `outputs/prediction/` (19 files).
4. Documents:
   - `PREDICTION_ENGINE_SPEC (2).md`;
   - `PREDICTION_ENGINE_GAP_CLOSURE_REPORT.md`;
   - `FINAL_IMPLEMENTATION_AND_VERIFICATION_REPORT.md`;
   - `TESTING_AND_VALIDATION.md`;
   - `COMPETITIVE_ADVANTAGE_BLUEPRINT.md`;
   - `deep-research-report-2.md`;
   - `CLAUDE.md`;
   - `PROJECT_RULES.md`.
5. `reports/COMPLETE_DATA_INVENTORY.md`, the 824-file inventory, used as the file list.

Where the board and the code disagree, the code is reported as what exists. The board is reported as what was specified.

**Status vocabulary used throughout**

| Label | Meaning |
|---|---|
| IMPLEMENTED-VERIFIED | Code exists, runs, and an automated test or held-out check covers it |
| IMPLEMENTED-UNVERIFIED | Code exists and runs; there is no test of predictive accuracy (its arithmetic may be tested) |
| PARTIAL | Some of the specified behaviour exists; the missing part is named |
| SPECIFIED-ONLY | On the Miro board or in the spec, with no code |
| NOT-BUILT | Neither specified in detail nor coded |
| BLOCKED-DATA | Cannot be built or validated without data that is not held |

**Accuracy categories (CHECK_CAP §7)**

| Code | Category |
|---|---|
| M | Measured against real held-out observations |
| B | Backtested on historical observations with time-based evaluation |
| S | Synthetic test performance only |
| U | Unvalidated: an output exists, but its predictive accuracy has not been established |

---

## 1. Executive findings

1. **The engine is a deterministic batch pipeline, not a responsive engine.**
   - `python -m evinfra.prediction.pipeline` runs ten stages in a fixed order (`pipeline.py:167-177`) and writes 16 JSON/CSV files plus a manifest.
   - Nothing is cached or recomputed selectively. Every run recomputes every stage from scratch.
   - The only way to make a change is to edit `configs/prediction_engine.json` or a processed input file, then rerun the full pipeline.
   - There is no API and no scenario file. The CLI has no `--config` flag (`pipeline.py:224-232`). The interface (`src/modules/prediction-engine.js:2`) only *reads* the JSON: "No value is computed or invented here".
   - The only browser-side recalculation in the product is the illustrative financial calculator (`src/modules/financial-model.js:14`). It is not connected to the prediction engine.
2. **The methods are classical, and that is appropriate. None of them is ML.**

   | Method family | Where it is used |
   |---|---|
   | Statistical time series | Six classical forecasting models, chosen by rolling-origin backtest |
   | Deterministic formulas | Design doc equations (1)–(4); PM E-DRIVE cost split |
   | Rule systems | Charger classes, evidence grades, region states, the five-gap register, the intervention ladder |
   | Heuristic scores | Five-part evidence confidence |
   | Combinatorial optimisation | Lazy greedy budgeted maximum coverage |
   | Geospatial algorithms | k-d tree, Dijkstra, grid |

   There are no learned weights anywhere. Calling any part of it "AI" would be inaccurate.
3. **What happens under each of the four capabilities:**
   - **A. Dynamic recalculation: full rebuild only.** A rebuild takes about 90 s according to `FINAL_IMPLEMENTATION_AND_VERIFICATION_REPORT.md`; the engine build in §9.0 took 191 s on this machine. Propagation through the stages is complete for the parameters that are wired, but no wired parameter recomputes on its own. Several important inputs are not parameters at all: hypothetical chargers, road closures, a fleet-category uplift, policy dates, and the new-charger kW in the requirement formula (`requirements.py:56,172`).
   - **B. Adaptation: pre-enumerated sensitivity grids only.** Examples are spacing 15/20/25 km, five capacity/demand scenarios, the tornado, 13 planner variants and stress test D. The engine shows how outputs move across fixed grids. It does not change its own parameters in response to conditions.
   - **C. Learning: none.**
     - The forecast refits its models on whatever history it is given. That is re-estimation, not learning from errors.
     - The backtest origins are fixed in config: 2024-09 to 2025-09 (`prediction_engine.json:137-142`).
     - No earlier prediction is archived, so no prediction-versus-actual error is ever computed.
     - Rerunning with `--force` overwrites the previous outputs (`common.py:132-150`).
   - **D. Improvement: not demonstrated.** All validation comes from one snapshot. Nothing tracks accuracy over time.
4. **Measured accuracy exists for two things only.**

   | What | Result | Comparison | Outcome |
   |---|---|---|---|
   | Statewide monthly BEV registrations, rolling backtest (13 origins × 12 horizons) | MASE 0.635, WAPE 14.2% | Seasonal naive: MASE 1.065, WAPE 23.8% | Better than naive |
   | Design doc test A (fit to Dec 2024, predict 2025) | Monthly WAPE 10.2%; annual total +5.0% | Repeat last year 19.5%; straight line 14.4% | PASS |
   | Test B (registering-office shares, h = 12) | WAPE 24.5% | Per-unit naive 32.1% | PASS |
   | Test F (P10–P90 interval coverage) | 64.3% over 126 evaluations | Target 70–90% | FAIL |
   | Pre-registered spatial holdout of the planner | Ratio 1.26, 95% CI [1.19, 1.33] | Required ≥ 1.5 | FAIL |

   - Test F coverage falls with horizon: 98% at h = 1–3, but only 1 of 18 outcomes falls inside the interval at h = 10–12.
   - The spatial holdout tests resemblance to existing operator choices, not need.
   - Everything else is category U: energy requirement, capacity, region states, shortage and decision dates, evidence confidence, costs, access and gap layers.
5. **The planning horizons lie outside the validated range.**
   - The forecast is validated to 12 months, and the data end in 2026-09.
   - 2027-12 is horizon 15, so every 2027-12 and 2030-12 requirement, shortage date and cumulative fleet figure is `scenario_unvalidated` by the engine's own rule.
   - The requirement range for 2027-12 runs from 1,411 to 92,192 car-family chargers, a 65-fold spread across scenarios.
   - Charger utilisation alone moves the base requirement from 2,948 to 17,133.
6. **The three answers in brief:**
   - **Now:** a reproducible, evidence-labelled, full-rebuild scenario engine. It has one validated statewide 12-month forecast, distance-based norm-gap layers with rank-stability evidence, a budget-feasible portfolio, sensitivity and stress diagnostics, and honest failure reports.
   - **With existing data and reasonable engineering:**
     - a scenario-file mechanism with a baseline diff;
     - dependency-aware stage caching;
     - a hypothetical-charger overlay and a road-closure overlay (on the travel-time graph that already exists);
     - automatic rolling origins and a prediction archive;
     - recalibrated intervals;
     - a reconciled segment hierarchy;
     - an RTO × segment EV-share model from the partial S36 all-fuel exports (43 of 68 offices);
     - an optimality-gap bound for the planner.
   - **To build a continuously adaptive, learning, accuracy-validated engine:**
     - recurring, authorised feeds: VAHAN monthly, BEE/OCM/OSM snapshots, CEA ESCOM energy, OCPI/Unified Hub status, DISCOM connection records, PM E-DRIVE sanction lists;
     - hand labels for charger evidence (test C);
     - a model registry with champion/challenger promotion rules;
     - at least 12 more months of out-of-sample outcomes before any claim of improvement.

---

## 2. What the engine actually contains today

### 2.1 Pipeline, stage by stage

The entry point is `PYTHONPATH=src python -m evinfra.prediction.pipeline [--force|--check|--out DIR]` (`pipeline.py:1-10`). It uses only the standard library and is deterministic: reruns are byte-identical, and the outputs embed the configuration and input SHA-256 values (`common.py:221-232`).

| Stage | Module (lines) | Method class | Main inputs | Outputs |
|---|---|---|---|---|
| 0 ingest/audit | `ingest.py` (282) | validation rules | S35, S26, crosswalk, S09, S18, S19, S11, S13 export, S23 ×6, S20, S33/S34 hashes | `data_audit.json` |
| 1 supply | `supply.py` (489) | rules + mutual-nearest-neighbour matching + heuristic score | S18, S19, S13 export, S11, S20 | `supply_summary.json`, `supply_sites.json` |
| 2 forecast | `forecast.py` (716) | statistical (M0–M5), empirical-quantile intervals, share allocation | S35, S26 (EV-share denominator), S29 state class xlsx | `demand_forecast.json` |
| 3 gaps | `gaps.py` (620), `network.py` (139), `geo.py` (203) | deterministic geometry + Dijkstra | S23 roads, settlements, amenities; supply | `gap_layers.json`, `gap_segments.geojson` |
| 4 requirements | `requirements.py` (555) | deterministic formulas (Design doc eq. 1–4) + rules | stages 1–3, energy config | `requirements.json` |
| 5 costing | `costing.py` (123) | deterministic formula | S34 benchmarks in config | `pmedrive_costing.json` |
| 6 planner | `planner.py` (717) | combinatorial optimisation (lazy greedy, ½(1−1/e) bound) | stages 1–3, S23 fuel/parking/amenities/power | `portfolio.json`, `portfolio_sites.geojson` |
| 7 backtest | `backtest.py` (156) | spatial holdout validation | stages 1, 3, 6; pre-registration file | `planner_backtest.json` |
| 8 national | `national.py` (110) | aggregation | S16, S24 | `national_indicators.json` |
| 9 decision | `decision.py` (439) | rules + reuse of the planner | all of the above | `decision_support.json`, `proposal_export.csv`, `test_c_audit_sample.csv` |
| summary | `pipeline.py:62-146` | — | all | `engine_summary.json`, `run_manifest.json`, `checksums_sha256.txt` |

**What is not in the engine**

| Component | Location | Status |
|---|---|---|
| Illustrative financial calculator (browser-recalculated; unsourced defaults) | `src/financial_model/build_financial_model.py`, `src/modules/financial-model.js` | Not part of the engine |
| Day 4 candidate *zones* (qualitative district polygons; not suitability) | `src/site_selection/build_candidates.py` | Not part of the engine |
| Mysuru planning slice (e-4W, separate parameters and sensitivity) | `src/evinfra/scoring/build_karnataka_planning_slice.py` | Not part of the engine |
| Constellation demo ("contains no Karnataka observations") | `src/constellation.js`, `src/data/constellation-demo.js` | Conceptual only |
| Operational engine (hours to two weeks) | Miro "Two engines & scenario discipline" | NOT-BUILT |

### 2.2 Which method does what

| Role | Method actually used | Not used |
|---|---|---|
| Registration forecast | M0 seasonal naive; M1 naive × YoY growth; M2 damped Holt-Winters on log y (grid search); M3 OLS log-trend + month dummies; M4 logistic S-curve on cumulative (challenger); M5 linear trend. Selection by mean MASE; mean of the top two if it beats both (`forecast.py:300-318`). Statewide selection: `ENS(M2+M5)` | ARIMA, Bass (spec) — M4 is logistic, not Bass; ML |
| Intervals | Empirical horizon quantiles of log backtest errors, widened by √(h/12) beyond 12 months (`forecast.py:337-348`) | Recalibration over time |
| Spatial demand | Trailing-12-month share × statewide (`forecast.py:596-657`); place-type, activity or road priors spread within a unit (`planner.py:130-194`) | Any located demand |
| Supply | Rule-based class mapping from connector standard; 100 m mutual-NN matching; heuristic five-factor confidence product (`supply.py:92-131`) | Learned record matching (Miro "AI boundaries") |
| Gaps | Straight-line half-spacing test on 1 km road samples (`gaps.py:110-134`); 1 km grid occupancy; haversine × detour; Dijkstra travel time (`network.py`) | Chainage projection (spec G1); routing on closures |
| Requirements | D = N·d·e·p; C = P·H·u·a·c; n = R/C_new; max(norm, energy) | Calibration to observed energy (no CEA data) |
| Siting | Lazy greedy on gain per rupee + best-single fallback (`planner.py:253-316`); five baselines | Exact ILP; robust optimisation |
| Decisions | Fixed lookup tables: region states (`requirements.py:283-292`), severity bands, intervention ladder | Learned prioritisation |

### 2.3 Evidence base: the 824 inventoried files classified by predictive usefulness

**Independence rule.** Copies and derivations of one source count as a single piece of evidence. "Usable" means usable by a prediction task as observations, features, labels, parameters, geography or policy constraints.

| Family (inventory §) | Files | Independent sources | Role | Predictive usefulness | Used by engine? |
|---|---|---|---|---|---|
| S29 BEV class × month, 68 offices × 2022–26 (§ BEV class month) | 341 (340 xlsx + manifest) | 1 (VAHAN dashboard, BEV filter) | **Observations / labels** for the forecast; segment split | High: the only class-level EV time series. Collapses into S35 (14,445 rows, 57 months, 66 RTOs, 24 classes) | Yes, via S35 |
| `data/raw/vahan/...allfuel_class_month_2022-2026` ("proposed S36") | 216 (214 xlsx, manifest, provenance) | 1 (VAHAN, all fuels) | **Features** (denominators): all-fuel registrations by RTO × class × month | Medium: enables an EV-share-by-RTO × segment model. **Partial: 43 of 68 offices** (2026: 42) | **No** |
| S29 other folders (state class/fuel month; KA45/46/57 all-fuel) | 18 | same VAHAN source | Features / cross-checks | State class × month (2025–26) gives segment EV share; the rest is reconciliation | State class only |
| S25 monthly statements (42 PDFs + 42 manifests) | 84 | 1 (Transport Department) | **Independent ground truth** for statewide monthly totals | Medium: an independent check of VAHAN totals (S32 shows 0.05–2.42% agreement per Miro) | No (used by S32 only) |
| S24 / S26 / S28 / S01 / S27 | 5 raw + processed | 1 (VAHAN via IDP) for S24/S26/S28; S01 and S27 are VAHAN derivatives | Cross-check; EV-share denominator by RTO (S26 all-fuel); national table (S24) | S26 is a **derived copy** (labelled recreation); S28 is zero-filled and **must not be used**; S27 by class is unused (spec forbids S24 × S27) | S26 (denominator, cross-check); S24 (national) |
| BEE: S15 PDF → S16 (all-India rows) → S18 (Karnataka rows) → S19 (sites); stage 3 manual extraction | 1 raw + 3 processed + 1 manual | **1** | **Supply observations** (listing, connector standard, unitless rating, coordinates) | High for supply; **no operating status (0 of 8,246 rows)**, no install date → no supply-growth labels | Yes |
| OCM S13 | Raw snapshot **not present in this checkout**; read through `outputs/gap_analysis/charging_inventory.json` | 1 (crowd-sourced; may copy BEE) | Supply observations; 386 crowd statuses (379 Operational, 5 Not Operational, 2 Temporarily Unavailable) | Low–medium; statuses are too few and too unreliable to be labels | Yes (via derived export) |
| OSM chargers: S02, S10, S11, S23 charging | 4 copies of the same 67 elements | 1 | Supply observations | Low (67 records) | Yes (S11) |
| OSM extract S21 PBF → S23 layers (roads 82,920; settlements 27,881; amenities 46,729; fuel 2,273; parking 2,183; power lines 3,136; power points 9,194); S05 (superseded road centres); S22 Overpass cross-checks | 1 PBF + 11 processed + 6 raw | 1 (OSM, 23 Oct 2026 snapshot) | **Geographic inputs and candidate sites**; activity and road priors; substation proxy | High for geometry; population tags on only 360 of 27,881 settlements | Yes (S23) |
| Official counts: S03 MoP (6,097 state-wide), S17 PIB/MHI | 2 + manifests | 2 | Statewide totals (completeness checks) | Low (state totals, not site-level) | No |
| Administrative: S06 LGD (raw + reference copy), S20 Census 2011 polygons (raw + reference copy), S09 indicators, S04 Census, S30 annual report, S31 check, crosswalk config | ~9 | 4 | Geography; crosswalk (67 RTOs → 29 units, verified against S30) | High (geography); S04/S09 give district population (30–31 units only) | Yes (S20, S09, crosswalk) |
| District covariates: S07 NFHS, S08 Mission Antyodaya | 2 | 2 | Candidate features | Very low: about 31 units, cross-sectional, not EV-related | No |
| Policy: S33 MoP 2024 guidelines, S34 PM E-DRIVE guidelines + FAQ | 3 + manifests | 2 | **Parameters and constraints** (norms, connector standards, subsidy shares, benchmarks, Category A cap) | High (rule parameters) | Yes (hash-pinned; values in config) |
| `data/manual inspection reports/` | 18 | 0 new (audits of the same sources) | Evidence registers, reconciliations | Audit value only; **not independent evidence** | No |
| `data/interim/validation/` | 12 | 0 | Logs, checks | None for prediction | No |
| `outputs/prediction/` | 19 | 0 | Engine outputs | **Must never be used as observations or labels** (self-learning risk) | — |
| Other `outputs/`, `docs/submission/`, root PDFs, file listings | 38 | 0 | Generated artefacts | None as evidence | — |
| `configs/` | 6 | — | Parameters (most energy factors unsourced) | Parameter source; not evidence | Yes |

**Net independent evidence for prediction**

- **One** EV-registration time series by office × class, 57 months.
- One partial all-fuel denominator panel (43 of 68 offices).
- **One** official charger listing (no status, no install dates), plus two small crowd/open sources.
- One OSM geography snapshot.
- Two policy documents.
- One independent monthly-total check (S25).

There is **no label** for any of the following:
- charger working status, uptime or utilisation;
- energy delivered;
- trip or origin–destination flows;
- site suitability;
- delivery or commissioning outcomes.

### 2.4 Conflicts between the problem statement, Design doc/Miro, the specification, CLAUDE.md and the code

| # | Topic | Specified (where) | Implemented (code) | Consequence |
|---|---|---|---|---|
| K1 | Forecast input | Miro Planevo E1 and spec E1: S26 balanced panel, 57 months | S35 (`forecast.py:1-6`, `config inputs.S35`); S26 used only as a cross-check and EV-share denominator | S35 has no unpublished RTO-months and carries class. Total difference S35 − S26 = 783 registrations; largest monthly difference 124 (`data_audit.json`). The Miro architecture diagram is out of date |
| K2 | Sub-state adequacy | Miro Planevo E3: "statewide only; never district / RTO adequacy"; spec §3 E3; `CLAUDE.md` Day 3: "No RTO-to-district join, demand-to-charger ratio… implemented" | Demand/capacity ratios, capacity gaps, region states and shortage dates per **29 crosswalk units** (`requirements.py:413-517`), using `configs/ka_rto_district_crosswalk.csv` (61 `verified_official` + 6 `verified_official_combined`) | The Design doc board (Phase 4–5, Table 4) asks for region states, so the code follows Design doc and departs from the later spec. `CLAUDE.md` "Pending" still says S29–S36 and the crosswalk are unrecovered. **CLAUDE.md is stale.** The pairing of demand by registering office with capacity by location is labelled an estimate (`requirements.py:541`) |
| K3 | Fleet forecasting | Miro §3.4: S-curve per segment as the method; small offices pulled towards their share of all vehicles; dated policy switches | S-curve is challenger M4 only. It is worst statewide (MASE 1.945) but selected for `car_cab` and `three_wheeler_goods`. Unit shares are trailing 12-month shares with no shrinkage. Policy breaks are listed (`config demand_evidence.policy_breaks`) but **not modelled**; only PM E-DRIVE (2024-10) is dated | Policy switches are SPECIFIED-ONLY |
| K4 | Corridor method | Spec E2 G1: project sites onto chainage; inter-site intervals | Straight-line nearest site within S/2 of each 1 km sample (`gaps.py:110-134`); a lower bound on road distance | Different numbers from chainage; documented in the output (`gap_layers.json` method) |
| K5 | Challenger family | Spec E1: M4 Bass | M4 logistic | Naming only |
| K6 | Spec file names | `forecast_demand.py`, `build_gaps.py`, `adequacy.py`, `backtest_planner.py`, `build_unified_supply.py` | `forecast.py`, `gaps.py`, `requirements.py`, `backtest.py`, `supply.py` | Documentation drift |
| K7 | Responsiveness | Miro "Data governance & refresh": "Every parameter in one settings file; changes rerun affected steps and report which recommendations moved." Config `_about` (`prediction_engine.json:2`): "Changing a value reruns the affected stages" | Every stage reruns. Movement is reported only for pre-set sensitivity variants (Jaccard to base), never for a user's change against the previous run | **The central responsiveness claim is not implemented** |
| K8 | Delivery feedback (Phase 8) | Miro: delivery outcomes and operator status "feed the next planning cycle" | `decision.py:414-421`: data contract only, "no delivery or status feed is held"; `decision_log.entries = []` | SPECIFIED-ONLY |
| K9 | AI boundaries | Miro §3.6: learned record matching measured on a hand-labelled sample; ML RTO EV-share only if it beats the curve baseline; LLM-drafted site explanations | None implemented. Matching is a rule (mutual NN); explanations are templated (`planner.py:416-430`) | Correct restraint for now, but test C labels (needed to measure matching) are pending |
| K10 | Validation plan | Miro Table 10 A–G | A, B, F computed; D, G reported; C, E BLOCKED (`decision.py:317-347`) | — |
| K11 | Problem statement | PS "Data rule": synthetic data permitted if documented | No synthetic data in analysis. Synthetic data appear only in unit tests (43 + 20 synthetic tests) | Consistent with the Design doc statement "No synthetic data used in analysis" |
| K12 | Miro forecast description "57 months" vs data | — | S35: 57 months, 2022-01 to 2026-09 | Consistent |
| K13 | Required geography | Miro scope: "all 31 districts / RTOs" | 29 crosswalk units (combined units for Bengaluru Urban 5 RTOs etc.); 30 Census polygons for supply and gaps; Vijayanagar inside Ballari | Two geographies coexist; the unit ↔ polygon join goes through S09 (`ingest.py:113-115`) |

---

## 3. Current prediction capabilities by component

Each card gives: implementation · method · inputs · outputs · recalculation · adaptation · learning · validation · accuracy · limitations · status. "Rebuild" means a full pipeline run after editing config or data.

**C1 Data ingest and audit**
- **Implementation.** `ingest.Inputs` and `build_audit` (`ingest.py:32-282`).
- **Method.** Rules: column presence, duplicates, coordinates, hash pins.
- **Recalculation.** Every run; a failure stops the pipeline (`EngineError`).
- **Adaptation and learning.** None.
- **Validation.** Adversarial tests (missing columns or files).
- **Status.** IMPLEMENTED-VERIFIED (as a gate, not a predictor).

**C2 Unified charger supply and evidence confidence**
- **Implementation.** `supply.build_sites`, `evidence_confidence`, `supply_filter` (`supply.py:92-372`).
- **Method.** Rules plus 100 m mutual nearest neighbour. Confidence = existence × public × freshness (half-life 3 years) × working (prior 0.7; OCM status) × location.
- **Inputs.** S18 `charger_type`, `connector_count`, `coordinate_status`, `site_id`; S19; OCM `connectors`, `usage_type`, `reported_status`; S11 `compat_*`, `access_class`.
- **Outputs.** 6,359 sites (A 145 / B 5,919 / C 295); listed chargers dc_car 1,255, ac_car 1,683, lev 5,832, legacy_dc 125.
- **Recalculation.** Rebuild. Radius sensitivity 25/50/100/150 m is precomputed.
- **Adaptation.** Config weights (`supply.confidence.*`) and the `as_of` date (`prediction_engine.json:112`, fixed at 2026-12-04, so freshness does not decay unless edited).
- **Learning.** None.
- **Validation.** Lineage check: every source record appears exactly once (`supply.py:331-350`).
- **Accuracy.** **U.** Confidence scores are not probabilities, and their calibration needs test C labels (pending).
- **Limitations.** No operating status; OCM independence is unproven.
- **Status.** IMPLEMENTED-UNVERIFIED (predictively).

**C3 Statewide BEV registration forecast**
- **Implementation.** `forecast.forecast_series`, `rolling_backtest`, `select`, `band`, `test_a`, `range_honesty` (`forecast.py:235-593`).
- **Method.** Statistical model selection; ensemble `ENS(M2+M5)`.
- **Inputs.** S35 `month_end_date, rto_code, vehicle_class, bev_registrations` summed statewide.
- **Outputs.**
  - Monthly P10/P50/P90 to 2030-12.
  - Next 12 months P50 335,946 (P10 270,606, P90 406,391).
  - Cumulative since 2022-01: 1,315,310 at 2027-12 and 2,940,682 at 2030-12 (both `scenario_unvalidated`).
- **Recalculation.** Rebuild. New months in S35 are picked up automatically, but the backtest origins are fixed in config.
- **Adaptation.** Model choice is re-made on every run from the fixed-origin backtest; ETS and logistic grids come from config.
- **Learning.** None. No archive of earlier forecasts exists.
- **Validation.**
  - 156 rolling evaluations.
  - Test A PASS; test F FAIL.
  - Leakage poisoning test (per `FINAL_IMPLEMENTATION_AND_VERIFICATION_REPORT.md:82`).
- **Accuracy.** **B** (see §9).
- **Limitations.**
  - P50 includes a median-bias adjustment learned on origins whose targets include the 2026 acceleration. At h = 12 the adjustment is exp(0.24335) = 1.276, so P50 sits 27.6% above the model point (`forecast.py:589`).
  - The intervals under-cover beyond 6 months.
- **Status.** IMPLEMENTED-VERIFIED for h ≤ 12, with known interval failure.

**C4 Segment forecasts (10 VAHAN-class segments)**
- **Implementation.** Same functions, run per segment (`forecast.py:667-673`).
- **Method.** Statistical selection per segment.
- **Outputs.** Per-segment cumulative values at the plan horizons.
- **Recalculation and adaptation.** As C3.
- **Validation.** Per-segment MASE and WAPE are computed. There is no per-segment interval-coverage test.
- **Accuracy.** **B** for points; **U** for intervals. Small segments forecast poorly:

  | Segment | WAPE |
  |---|---|
  | `car_cab` | 54.5% |
  | `two_wheeler_hire` | 55.6% |
  | `bus` | 182.9% |
  | `other` | MASE 8.11 |

- **Limitations.**
  - Segments are not reconciled. The sum of segment P50s exceeds the statewide P50 by 3.9% at 2027-12 and by 14.4% at 2030-12 (`demand_forecast.json segment_sum_check`).
  - Owner type, transport category and maker are blocked.
- **Status.** IMPLEMENTED-VERIFIED (points), PARTIAL (coherence, intervals).

**C5 Registering-office (crosswalk unit) forecast**
- **Implementation.** `unit_forecasts` (`forecast.py:596-657`).
- **Method.** Trailing 12-month share × statewide band, compared with per-unit seasonal naive.
- **Outputs.** 29 units: next-12-month P10/P50/P90; cumulative at the horizons.
- **Validation.** Test B: share WAPE 24.5% vs naive 32.1%. Mean absolute share error 0.41 percentage points; maximum 8.90 pp.
- **Accuracy.** **B** at h = 12.
- **Limitations.** Registration office is not usage location (S30 §3.3); no shrinkage.
- **Status.** IMPLEMENTED-VERIFIED (as registration-office allocation only).

**C6 Demand evidence (EV share, spikes, head-office flags, rolling growth)**
- **Implementation.** `demand_evidence` (`forecast.py:461-536`).
- **Method.** Descriptive statistics and IQR/ratio rules.
- **Outputs.**
  - EV share by RTO (last 12 months, S26 denominator).
  - Statewide segment EV share, e.g. two-wheeler 15.8% in Jan–Sep 2026.
  - 19 bulk spikes.
  - 0 head-office flags.
- **Accuracy.** Not a prediction (observed or derived).
- **Status.** IMPLEMENTED (descriptive).

**C7 Fleet growth and composition**
- **Implementation.** Cumulative registrations since 2022-01 used as the fleet proxy (`config energy.fleet_proxy`).
- **Method.** Assumption: no retirements, no pre-2022 stock.
- **Accuracy.** **U**. No active-fleet data is held.
- **Status.** PARTIAL / BLOCKED-DATA (Parivahan active fleet).

**C8 Corridor gaps: G1, heavy duty and intercity 50 km**
- **Implementation.** `gaps.road_samples`, `corridor_gaps`, `gap_segments` (`gaps.py:79-163, 268-342, 506-541`).
- **Method.** Deterministic geometry.
- **Inputs.** S23 roads with `ref` ~ `^(NH|SH)`; DC-car supply.
- **Outputs.**
  - Corridor length 25,635 km; DC gap at 20 km spacing 17,833.5 km (30.4% compliant).
  - 1,220 sites needed (one side); 605 gap segments.
  - Heavy-duty NH compliance 1.03%.
- **Recalculation.** Rebuild. Spacings 15/20/25 km are precomputed (gap km 19,277.7 / 17,833.5 / 16,599.2).
- **Adaptation.** Config spacing, buffer and sample length.
- **Accuracy.** A deterministic compliance measure; its "accuracy" is fidelity to OSM coverage (**U** against field truth).
- **Limitations.**
  - Straight line; no opposite-side placement.
  - The base spacing must also appear in the `sensitivity` list, otherwise `g1_flags_base[("dc_car", False)]` raises a `KeyError` (`gaps.py:280-299`). This is by code inspection; it was not executed.
- **Status.** IMPLEMENTED-VERIFIED (property tests).

**C9 Urban grid gap G2**
- **Implementation.** `urban_cells`, `urban_gap` (`gaps.py:167-205`).
- **Method.** Rule-based urban proxy (amenities ≥ k within an anchor radius) and 1 km cell occupancy.
- **Outputs.** 1,493 urban-proxy cells, 718 without a site.
- **Accuracy.** **U.** No notified urban-area list exists to validate the proxy.
- **Status.** IMPLEMENTED-VERIFIED (logic).

**C10 Access G3 (distance) and G3b (travel time)**
- **Implementation.** `gaps.py:379-409`; `network.build_graph`, `accessibility` (`network.py:28-139`).
- **Method.** Haversine × detour factor 1.3; multi-source Dijkstra on major roads at assumed free-flow speeds.
- **Outputs.**
  - 51.6% of 26,512 settlements lie more than 10 km road-equivalent from a car-capable site.
  - Beyond 15 / 30 / 60 minutes: 68.8% / 30.6% / 2.7%.
- **Adaptation.** Detour factor 1.2/1.3/1.4 and speeds in config.
- **Accuracy.** **U.** No observed travel times; minor roads are absent.
- **Limitations.**
  - Road changes enter only through a new OSM extract.
  - The **planner does not use the graph**; it uses straight-line radii.
- **Status.** IMPLEMENTED-UNVERIFIED.

**C11 Resilience G4 (single-site dependence)**
- **Implementation.** `gaps.py:410-435`.
- **Method.** Rule (count sites within the radius).
- **Outputs.** Critical sites; 80 towns/cities depend on a single site.
- **Accuracy.** **U** (modelled from listings, not reliability).
- **Status.** IMPLEMENTED-UNVERIFIED.

**C12 Reliability G5**
- **Implementation.** `gaps.py:549-555`; register flag in `decision.py:81-84`.
- **Method.** Evidence-gap reporting only.
- **Output.** Every site "unknown".
- **Status.** BLOCKED-DATA.

**C13 Capacity scenarios and statewide requirement (norm vs energy)**
- **Implementation.** `allocate_capacity`, `requirement_alloc`, `run` (`requirements.py:113-191, 317-411`).
- **Method.** Deterministic Design doc equations (1)–(3) with low/base/high factors; max(norm, energy).
- **Inputs.**
  - Segment cumulative P10/P50/P90.
  - Listed chargers by class × confidence weight.
  - `energy.*` factors, mostly `assumption`.
  - Planned new charger hard-coded at 60 kW car / 12 kW LEV (`requirements.py:56,172`), not read from `planner.site_configuration`.
- **Outputs.**
  - Car capacity (kWh/day): low 7,330, central 24,260, high 77,654.
  - Base requirement at 2027-12: 6,494 DC-60 kW-equivalent chargers (energy binding).
  - Range 1,411 to 92,192.
- **Recalculation.** Rebuild. Tornado and `scenario_variable_runs` are precomputed.
- **Adaptation.** All energy factors via config.
- **Learning.** None.
- **Validation.** Hand-calculated formula tests; test E (CEA energy) BLOCKED.
- **Accuracy.** **U.**
- **Status.** IMPLEMENTED-UNVERIFIED (assumption-driven).

**C14 Unit capacity gaps and region states (Design doc Table 4)**
- **Implementation.** `requirements.py:413-520`.
- **Method.** Rule thresholds: pressure above the median; trend ratio > 1; demand/capacity > 1.
- **Outputs.**
  - Car: Growth zone 15, Critical shortage 9, Imminent risk 5.
  - LEV: Emerging 15, Critical 14.
  - Capacity gaps (car): 4 confirmed, 5 verify-first, 20 at-risk.
- **Accuracy.** **U.** No observed shortage labels.
- **Limitations.** Demand by registering office against capacity by location.
- **Status.** IMPLEMENTED-UNVERIFIED.

**C15 Shortage and decision dates (Design doc eq. 4)**
- **Implementation.** `requirements.py:445-476`.
- **Method.** First month in which P50-path demand exceeds capacity, per capacity scenario; decision date = shortage − lead time (6/12/18 months, unsourced).
- **Accuracy.** **U.** Mostly `scenario_unvalidated` (beyond h = 12). Uses only the P50 path and base energy factors.
- **Status.** IMPLEMENTED-UNVERIFIED.

**C16 PM E-DRIVE costing**
- **Implementation.** `costing.site_cost` (`costing.py:24-66`).
- **Method.** Deterministic split from S34 benchmarks; upstream is a placeholder for the DISCOM demand note.
- **Outputs.** Per site (60 kW + 12 kW): total ₹19.8 lakh; public A 19.56 / B 15.17 / C 11.84.
- **Adaptation.** GST 5%/18%; upstream ×0.5/1.0/1.5.
- **Accuracy.** **U** against real quotes (none held).
- **Status.** IMPLEMENTED-VERIFIED (rule arithmetic).

**C17 Budgeted site planner (efficiency / equity)**
- **Implementation.** `planner.build_candidates`, `demand_units`, `coverage_sets`, `greedy`, `baselines`, `run` (`planner.py:68-702`).
- **Method.** Optimisation with a ½(1−1/e) guarantee on the budget constraint only.
- **Inputs.**
  - 4,372 OSM candidates (914 excluded within 100 m of existing sites).
  - Three demand-unit families (corridor gap samples, urban gap cells, under-served settlements).
  - Public cost by modelled category; budget ₹5,000 lakh.
- **Outputs.** Efficiency: 383 sites, ₹4,997.1 lakh, objective 1.128 (random mean 0.314, P95 0.351; best baseline 0.544).
- **Recalculation.** Rebuild. Budget curve (8 budgets), 13 sensitivity variants and three stress variants are precomputed.
- **Adaptation.** Budget, family weights, radius, detour, cost factor, prior, Category A cap.
- **Learning.** None.
- **Validation.**
  - Feasibility, brute-force bound and tie-break tests.
  - Sensitivity median Jaccard 0.804; 286 of 383 sites "stable" (≥ 0.8 selection frequency).
  - Stress D Jaccard: 0.76 (drop 20%), 0.99 (duplicate 10%), 0.98 (registrations ±20%).
- **Accuracy.** Beating baselines on *its own objective* shows optimisation quality, not predictive accuracy. Predictive check: C18.
- **Limitations.** Straight-line coverage; a fixed site configuration; no capacity in the objective.
- **Status.** IMPLEMENTED-VERIFIED (as an optimiser); **U** as a recommendation of need.

**C18 Spatial holdout backtest of the planner**
- **Implementation.** `backtest.py:28-156`, pre-registered (`configs/prediction_backtest_preregistration.json`, with a hash receipt).
- **Method.** Five seeds; 20% of 5 km blocks hidden; recall within 1 km (urban) or 5 km (other).
- **Result.** Pooled planner hits 615 of 1,354 (45.4%) against a random mean of 488.6 (36.1%).

  | Condition | Required | Result | Met? |
  |---|---|---|---|
  | Planner-to-random ratio | ≥ 1.5, bootstrap CI excluding 1 | 1.259, 95% CI [1.190, 1.329] | No |
  | Seeds in which the planner beats amenity density | ≥ 4 of 5 | 5 of 5 | Yes |

  **Verdict: FAIL.**
- **Accuracy.** **B**. Spatial cross-validation against operator placement, which is not need.
- **Status.** IMPLEMENTED-VERIFIED (published FAIL).

**C19 Gap register, intervention ladder and intervention portfolios**
- **Implementation.** `decision.gap_register`, `ladder`, `redundancy_candidates`, `intervention_portfolio` (`decision.py:44-238`).
- **Method.** Rules; the portfolio funds verification (2%) and redundancy (≤ 20%) first, then the planner with the redundancy sites preselected.
- **Accuracy.** **U.**
- **Status.** IMPLEMENTED-UNVERIFIED.

**C20 Delivery and commissioning scenarios; tracking**
- **Implementation.** `decision.py:414-421`. Stage list and connection-deadline rule only.
- **Status.** SPECIFIED-ONLY / BLOCKED-DATA. No sanction, DISCOM or OCPI feed is held.

**C21 Policy and subsidy scenarios**
- **Implementation.** Subsidy shares and the Category A cap (C16/C17). `policy_and_subsidy` shares the adoption multiplier (`config scenario_variables`). The adoption multiplier is applied **only** inside `scenario_variable_runs` (`requirements.py:243-248`), to the requirement.
- **What does not respond.** The forecast, region states, shortage dates and the planner.
- **Status.** PARTIAL. Dated policy switches and subsidy-eligibility changes are NOT-BUILT.

**C22 National indicators**
- **Implementation.** `national.py`: BEE entries per 1,000 BEV registrations by state.
- **Accuracy.** Descriptive.
- **Status.** IMPLEMENTED (descriptive).

**C23 Operational engine (queues, faults, festival peaks)**
- **Status.** NOT-BUILT; Miro defers it until operator feeds exist.

**Overall character.** Predominantly deterministic and rule-based:
- about 70% of the logic is formulas, rules and geometry;
- one statistical forecasting layer feeds demand quantities;
- one optimisation layer selects sites;
- no ML.

---

## 4. Real-time recalculation and parameter-change map

### 4.1 Mechanism key (column "Can change today?")

| Code | Mechanism |
|---|---|
| CFG | Edit `configs/prediction_engine.json`, then full rebuild |
| DATA | Replace or extend a processed input (requires rebuilding that input from new raw data with its builder; `data/processed` files must not be overwritten), then full rebuild |
| PRE | Already precomputed as a sensitivity variant in the outputs; readable now without running anything |
| CODE | Requires a code change |
| NO | No route |

The pipeline has **no** UI controls, API or scenario file. With CFG, the baseline config is edited in place. Use `--out <dir>` to avoid overwriting the baseline outputs; otherwise `--force` replaces them. No change is ever compared automatically with the previous run.

### 4.2 Change-impact table

**Demand and fleet**

| Parameter / change | Available data source | Can change today? | Current recalculation | Downstream components affected (as coded) | Adapt / learn? | Missing work |
|---|---|---|---|---|---|---|
| New EV registrations (new month) | VAHAN dashboard (S29 fetcher, stdlib, no CAPTCHA per `fetch_vahan_dashboard.py:3-5`) | DATA. A new S29 batch, then `build_ka_ev_class_rto_month.py`. **S35 is truncated to the last complete S26 month** (`build_ka_ev_class_rto_month.py` docstring), so S24/S26 must be refreshed too | Full rebuild | C3–C6, C13–C15, C17 (unit demand weights), C19 | Refit only; backtest origins fixed; no error tracking | Automated batch, rolling origins, prediction archive (Stage 3) |
| Historical trend revisions | Same | DATA | Full rebuild | Same | No | Data versioning and diff |
| RTO distribution | S35 by RTO; crosswalk | DATA (crosswalk in config) | Full rebuild | C5, C14, C15, C17 efficiency weights | No | Shrinkage of shares; head-office adjustment |
| Vehicle categories / segments | `config segments` (class lists) | CFG | Full rebuild | C4, C13–C15 | No | Owner type, transport, maker: BLOCKED-DATA |
| Fleet growth assumption (+x%) | `scenario_variables.ev_adoption_growth` (0.8/1.2) | CFG (only the low/high values), PRE (0.8, 1.2 at 2027-12 and 2030-12) | Only `scenario_variable_runs` requirement rows | Statewide car/LEV requirement **only** | No | A base-path multiplier that propagates to C13–C19 |
| Annual / monthly adoption rate | Forecast models | CODE (no direct parameter) | — | — | No | An adoption-rate scenario input |
| Policy-driven adoption change | `demand_evidence.policy_breaks` (one dated) | NO (breaks are listed, not modelled) | None | None | No | Dated intervention dummies; policy dates (FAME-II, EMPS) not held |
| New fleet introduction (e.g. 2,000 e-buses) | None | NO | None | None | No | Fleet-event input on the demand path; depot charging is outside public planning by design |
| Public charging share | `energy.public_share.*` | CFG; PRE (tornado; home-blocked ±) | Full rebuild | C13, C14, C15, C19 (capacity flags, raise-power ladder), C17 (no: the objective has no energy term) | No | Calibration target (CEA) BLOCKED |
| Daily km / kWh per km | `energy.km_per_day`, `energy.kwh_per_km` | CFG; PRE (tornado) | Full rebuild | C13–C15, C19 | No | Sources: most values are unsourced |

**Infrastructure**

| Parameter / change | Available data source | Can change today? | Current recalculation | Downstream components affected (as coded) | Adapt / learn? | Missing work |
|---|---|---|---|---|---|---|
| Add or remove stations (hypothetical) | None as input; the planner API accepts `preselected_ids` of OSM candidates (`planner.py:433-455`) | NO via config. CODE / Python API only for preselection. Editing S18/S19 is forbidden | — | Would affect C2→C8–C19 if fed into supply | No | Scenario supply overlay file (Stage 1) |
| Charger counts at existing sites | S18 rows | DATA only (new BEE list) | Full rebuild | C2, C13–C15, C19 | No | Overlay |
| Power ratings | BEE ratings unitless; capacity uses class kW from `energy.charger_kw` | CFG (class-level kW) | Full rebuild | C13–C15 | No | Per-site kW from a source that states units; new-charger kW hard-coded (`requirements.py:56,172`) |
| Connector types | Class mapping `supply.charger_classes`; `compatibility` base/high | CFG; PRE (`connector_compatibility` high) | Full rebuild | C2, C8–C19 | No | — |
| Accessibility / operating hours | OCM `usage_type`, OSM `access`; `hours_per_day` global | CFG (global hours); DATA (access tags) | Full rebuild | C13–C15; restricted sites drop from all supply sets | No | Per-site hours source |
| Public / private / captive classification | `access` field | DATA | Full rebuild | All supply-dependent stages | No | Manual correction overlay |
| Commissioning / energisation assumptions | No source | NO | — | — | No | DISCOM / sanction feeds (BLOCKED-DATA) |
| Reliability assumption | `energy.availability`; `confidence.working` | CFG; PRE (capacity scenarios) | Full rebuild | C2, C13–C15, C19 (verification portfolio) | No | Labels / feeds (test C; OCPI) |
| Existing / proposed locations | S19 coordinates; OSM candidates | DATA | Full rebuild | All spatial stages | No | Overlay; candidate-availability flags |

**Geography and accessibility**

| Parameter / change | Available data source | Can change today? | Current recalculation | Downstream components affected (as coded) | Adapt / learn? | Missing work |
|---|---|---|---|---|---|---|
| Road network change / new road | New OSM extract → S23 | DATA (new PBF → `fetch_osm_karnataka_extract`, `build_osm_karnataka_layers`) | Full rebuild | C8, C10 (G3b graph), C17 corridor units, C18 | No | Overlay of added/removed ways |
| Corridor length / spacing | `norms.highway_spacing_km` (+ sensitivity) | CFG (base must be in `sensitivity`); PRE (15/20/25) | Full rebuild | C8, C13 norm, C17 corridor units, C19 policy flag | No | Guard against the `KeyError`; chainage method |
| Settlement / urban coverage | `norms.urban_*`, `access.*` | CFG; PRE (k 3/5/10; R 2/3/5; detour 1.2/1.4) | Full rebuild | C9, C10, C11, C13 norm, C17 | No | Notified urban-area list (not held) |
| Population / activity assumptions | `access.place_weights`; spatial priors | CFG; PRE (activity/road priors) | Full rebuild | C10 weighting, C17 | No | Population raster (BLOCKED-DATA) |
| Road closure / diversion / roadblock | None | NO | — | — | No | Edge-removal overlay on `network.build_graph`; planner coverage on network times |
| Distance / detour assumptions | `access.detour_factor`, `travel_time.speeds_kmh` | CFG; PRE | Full rebuild | C10, C11, C17 | No | Observed travel times |
| Candidate-site availability | `planner.candidate_rules`; OSM tags | CFG (rule-level); NO (per-site exclusion list) | Full rebuild | C17–C19 | No | Exclusion / inclusion list input |

**Policy and economics**

| Parameter / change | Available data source | Can change today? | Current recalculation | Downstream components affected (as coded) | Adapt / learn? | Missing work |
|---|---|---|---|---|---|---|
| Budget | `planner.budgets_inr_lakh.value`; curve | CFG; PRE (8 budgets; ×0.8/×1.2) | Full rebuild | C17, C18 (no: count budget), C19 portfolios | No | — |
| Subsidy shares | `costing.subsidy_shares` | CFG | Full rebuild | C16, C17, C19 | No | — |
| Infrastructure cost | `costing.evse_benchmark…`, `upstream_placeholder…` | CFG; PRE (public cost ×0.7/×1.3; upstream ×0.5/1.5) | Full rebuild | C16, C17, C19 | No | Real quotes / demand notes |
| Government funding allocation | `other_public_funding_inr_lakh` | CFG | Full rebuild | C16, C17 | No | — |
| Charging norms / coverage requirements | `norms.*` | CFG | Full rebuild | C8, C9, C13, C17, C19 | No | — |
| Policy deadlines (e.g. 31 Dec 2027 claim window) | `forecast.plan_horizons` | CFG | Full rebuild | C13, C15 | No | Deadline-aware scheduling |
| Grid connection lead times | `region_states.lead_time_months` | CFG | Full rebuild | C15 decision dates only | No | DISCOM data |
| Land / implementation constraints | None | NO | — | — | No | Constraint layer |

**External and operational**

| Parameter / change | Available data source | Can change today? | Current recalculation | Downstream components affected (as coded) | Adapt / learn? | Missing work |
|---|---|---|---|---|---|---|
| New data releases (BEE, OCM, OSM) | Fetchers exist (`src/evinfra/ingestion/`) | DATA, network access needs owner authorisation (CLAUDE.md) | Full rebuild | All | No | Scheduled ingestion, snapshot registry |
| New operator / charger records | Same | DATA | Full rebuild | C2 onward | No | Same |
| Observed availability / uptime / utilisation | None held; forbidden fields (`common.py:27`) | NO | — | — | No | OCPI / Unified Hub contract |
| Charging energy observations | CEA (not held; HTTP 404 noted) | NO | — | — | No | Test E; calibration |
| Delivery progress | None | NO | — | — | No | Sanction / DISCOM / commissioning feeds |
| Unplanned disruptions / recovery | None | NO | — | — | No | Operational engine |

### 4.3 Dependency traces, as actually coded

- **Fleet growth.** `ev_adoption_growth` is applied as `obs + m × (P50 − obs)` to segment cumulative values in `scenario_variable_runs` (`requirements.py:244-248`). It reaches the **statewide requirement rows only**.
  - At 2027-12 the car requirement moves from 6,494 to 6,190 (×0.8) or 6,798 (×1.2): ±4.7%, because only the post-September-2026 increment is scaled.
  - It does **not** reach demand pressure per unit (C14), shortage dates (C15), the intervention portfolio (C19) or the planner's efficiency weights (C17).
  - Full propagation is therefore **not implemented**.
- **New observed registrations (data path).** S35 → statewide, segment and unit forecasts → unit `next_12_months_p50` → planner efficiency weights (`planner.py:577`), region-state trend (`requirements.py:508`), shortage paths and capacity gaps. **Full propagation exists, but only through a full rebuild.**
- **Charger power.**
  - Class kW (`energy.charger_kw`) → listed capacity (`allocate_capacity`) → capacity gaps, region states, shortage dates, raise-power ladder rows. It does not reach the planner objective or the norm gaps, which are counts and distances.
  - The kW of a *new* charger in the requirement formula is hard-coded, so changing `planner.site_configuration` changes the costs but not the requirement.
- **Road closure.** No path exists. The travel-time graph exists (`network.py:28-70`), but there is no edge-removal input, and the planner uses straight-line radii, so even a modified graph would not move the recommendations.
- **Budget.** `budgets_inr_lakh.value` → planner portfolios → measures, baselines, sensitivity → decision portfolios → proposal CSV. Fully propagated on rebuild. The budget curve already holds 8 precomputed points.

---

## 5. What can be predicted dynamically today, and what can adapt, learn and improve

### 5.1 Per-component answers to CHECK_CAP §5 questions 1–9

| Component | 1 Calculable now | 2 Immediate recompute | 3 Only after rebuild | 4 Needs new data | 5 Needs new model | 6 Updatable from new observations | 7 Learns from errors | 8 Improvable by calibration | 9 Not reliably predictable |
|---|---|---|---|---|---|---|---|---|---|
| C3 statewide forecast | Yes | No | Yes | No | No | Yes (refit on new months) | No | Yes (intervals, P50 bias) | Beyond 12 months; policy shocks |
| C4 segments | Yes | No | Yes | Owner / maker for finer segments | Hierarchical reconciliation | Yes | No | Yes | Small segments (bus, other, cab) |
| C5 units | Yes | No | Yes | Usage location (none) | Shrinkage | Yes | No | Yes | Where vehicles are used |
| C2 supply / confidence | Yes | No | Yes | Status labels | Learned matching (optional) | Yes (new snapshot) | No | Yes, after test C labels | Working status |
| C8–C11 gaps | Yes | No | Yes | Notified urban list; population | Network coverage | Yes (OSM / BEE refresh) | n/a | Thresholds only | Field presence of chargers |
| C13 requirement | Yes (assumption-driven) | No | Yes | CEA energy; active fleet | No | Partly | No | Only with CEA / utilisation data | Absolute charger need |
| C14–C15 states, dates | Yes | No | Yes | Same + DISCOM lead times | No | Partly | No | Same | Shortage timing beyond 12 months |
| C16 costing | Yes | No | Yes | Quotes, demand notes | No | — | No | Yes (with quotes) | — |
| C17 planner | Yes | No | Yes | Located demand | Network coverage; ILP bound | Yes | No | Weights via stakeholder elicitation | "Best" sites in a need sense |
| C19 interventions | Yes | No | Yes | Status, delivery | No | — | No | — | Repair / energise needs |
| C20 delivery | No | — | — | All feeds | Tracker | — | — | — | Everything |

No component recomputes immediately. Everything except C20 recalculates after a full rebuild.

### 5.2 The ten example changes from CHECK_CAP

| Example change | Outputs that should change | Outputs that change today | Not supported |
|---|---|---|---|
| **1. Projected registrations +15%** | Forecast paths, unit demand, capacity gaps, region states, shortage/decision dates, requirement, planner efficiency weights, portfolios | Edit `ev_adoption_growth.high` to 1.15 → only `scenario_variable_runs` requirement rows. Base forecast unchanged | Propagation to C14, C15, C17, C19; a base-path multiplier |
| **2. Add 100 public 60 kW CCS2 chargers at chosen locations** | Supply, G1/G2/G3/G4 gaps, capacity, region states, shortage dates, requirement, candidate exclusions, portfolio | Nothing via config. The Python API can *preselect* OSM candidates in the planner (`preselected_ids`), which changes the portfolio only (not gaps or capacity) | Supply overlay; S18/S19 must not be edited |
| **3. Reduce public charging share** | Energy demand, requirement, capacity-gap flags, region states, shortage dates, raise-power ladder | CFG `energy.public_share.*` → C13–C15, C19 on rebuild; tornado PRE shows swings | Planner objective has no energy term, so portfolio sites do not move |
| **4. Increase budget** | Portfolio size and composition, measures, decision portfolios, proposals | CFG → C17, C19 on rebuild; PRE: 7,500 → 567 sites, 10,000 → 744 | Diff against the previous portfolio |
| **5. Change installation cost** | Costing, public cost per site, portfolio | CFG benchmarks → C16, C17, C19; PRE: public cost ×0.7 → 541 sites (Jaccard 0.71), ×1.3 → 296 (Jaccard 0.77) | Per-site costs (all sites in a category share one cost) |
| **6. Change corridor spacing** | G1 gaps, norm requirement, corridor demand units, portfolio, policy flags | CFG `highway_spacing_km` (value must be in `sensitivity`) → C8, C13, C17, C19; PRE 15/20/25 | Values outside the sensitivity list fail |
| **7. Add a new road or close a road** | G1 (new corridor), G3b travel time, planner coverage, resilience | Only via a new OSM extract (DATA) → G1, G3b | Closure / diversion overlay; network-based planner coverage |
| **8. Introduce a new fleet category** | Segment demand, requirement, possibly a new charger family | CFG `segments` (new class list) only if it is an existing VAHAN class; a family must be `car`, `lev` or `depot` (`requirements.py:27`) | Non-VAHAN fleets; new charger families need code |
| **9. Change subsidy eligibility or policy deadlines** | Costing, category, planner, decision dates, claim-window horizon | CFG `subsidy_shares`, `category_rules`, `plan_horizons` → C16, C17, C13, C15 | Dated policy effects on adoption; eligibility by date |
| **10. Update infrastructure status from a feed** | Confidence, capacity, reliability gap, repair / verification interventions, portfolio | Only via a new OCM snapshot (crowd statuses) → C2 → all | No feed integration; `uptime` / `is_operational` are forbidden output fields (`common.py:27`) |

### 5.3 Adapt, learn, improve: the honest status

| Capability | Today |
|---|---|
| A. Dynamic recalculation | Full deterministic rebuild after a manual config/data edit (§9.0). No partial recompute, no API/UI scenario controls, no automatic baseline comparison |
| B. Adaptation | Pre-enumerated sensitivity grids and low/central/high scenario sets; model *selection* re-runs on each rebuild |
| C. Learning | None. Forecast parameters re-estimate on whatever history is present; no prediction-error feedback |
| D. Improvement | None demonstrated; validation is a single snapshot |

---

## 6. What can be predicted with current data but is not implemented

Each item below needs only data already in the repository.

1. **EV share of new registrations by RTO × segment.**
   - Data: S35 (numerator) and S36 all-fuel class × month (denominator) for 43 offices, which covers RTO, class and month; state class × month (S29) for the rest.
   - It enables a share-based adoption model: logit EV-share trend × all-vehicle registrations. That is the Design doc "compare EV and petrol at same RTO" metric and a natural challenger to count models.
   - Status: NOT-BUILT; data PARTIAL (25 offices missing).
2. **Hierarchical forecast reconciliation** (statewide = Σ segments = Σ units), by bottom-up or MinT-style reconciliation, using the same backtest table. Removes the 3.9% (2027) and 14.4% (2030) incoherence.
3. **Rolling, automatic backtest origins.** Derive origins from the data end date, not from config; every new month then adds an evaluation.
4. **Interval recalibration.** Horizon-specific conformal widening fitted so that coverage hits 80% on nested past origins. The current failure is concentrated at h ≥ 7.
5. **Unit-share shrinkage** towards all-vehicle shares (Miro §3.4), using S26 `all_fuel_total_published`. Test it on test B.
6. **Dated policy effect** for PM E-DRIVE (2024-10, the only dated break held), as an intervention dummy in M3, kept only if it beats the backtest.
7. **Supply and road overlays.** Add/remove hypothetical chargers; remove road edges. All stages already accept a site list and a road layer, so this is an engineering wiring task.
8. **Network-based planner coverage.** Reuse the `network.py` Dijkstra for settlement coverage instead of straight-line radii.
9. **Optimality gap for the planner.** A data-dependent upper bound on the optimum for submodular coverage (sum of the top marginal gains per rupee within the budget) is computable in the standard library. It reports how close the greedy solution is, beyond the ½(1−1/e) worst-case bound.
10. **Scenario robustness of sites.** Rerun the planner across the low/central/high capacity and demand scenarios. Report regret or selection frequency per site; today only the parameter-grid variants are used.
11. **Independent total check.** S25 official monthly totals (42 months) as a monitoring series for VAHAN drift (S32 already reconciles them; not wired into the engine).
12. **Charger-listing growth.** Not feasible: BEE has no install dates and OCM `DateCreated` is a listing date (360 of 407 from 2025).

---

## 7. What is theoretically possible with additional data and engineering

| Capability | Required data | Engineering | What it would allow |
|---|---|---|---|
| Energy-calibrated demand (test E) | CEA monthly EV charging energy for the five ESCOMs (BESCOM, MESCOM, HESCOM, GESCOM, CESC); ESCOM boundaries (not held) | Aggregate modelled public energy by ESCOM; calibrate **one scalar per family** (the product d·e·p·u is not separately identifiable) | Replace assumption-driven energy with a consistency-checked range |
| Active fleet | Parivahan "as on date" by RTO / class / owner | Retirement-aware stock model | Fleet stock instead of the cumulative proxy |
| Reliability / availability model | OCPI or Unified Hub status history; test C labels (180 rows); BESCOM app availability | Status-ingestion pipeline; time-in-state estimation; later a classifier | Measured availability; reliability gap; repair prioritisation |
| Utilisation and capacity adequacy | Session or energy data per charger | Queueing / peak sizing | Operational engine; validated capacity gaps |
| Population-weighted access (2SFCA) | WorldPop 100 m raster | Raster sampling (stdlib possible) | Population within travel time |
| Corridor demand | IHMCL FASTag counts | Corridor flow model | Corridor charger sizing |
| Travel-behaviour demand | Trip / OD data | EVI-Pro-style simulation | Located demand |
| Delivery and lead-time prediction | Sanction register, DISCOM connection records | Survival model of stage durations | Validated decision dates |
| Agreement with real siting | Karnataka PM E-DRIVE approved site list | Recall / agreement metrics | Agreement measure (not accuracy) |
| Road disruptions | Closure / diversion feed | Graph overlays; scenario cache | Disruption-aware access |

---

## 8. Hybrid modelling architecture recommendation

### 8.1 Simplest defensible approach per task

| Task | Recommended approach | Why | Calibration route |
|---|---|---|---|
| Statewide / segment registrations | **Keep** classical model selection. Add the EV-share challenger (§6.1), reconciliation and recalibrated intervals | 57 monthly points per series; classical models already beat naive; ML would overfit | Re-select every month on rolling origins; promote a challenger only if it wins (Stage 3 rules) |
| Unit allocation | Share model with shrinkage | Test B already favours shares | Pick the shrinkage weight by test B WAPE (one parameter, grid search) |
| Capacity C = P·H·u·a·c | Deterministic | Identity | `u` and `a` need observed utilisation / availability |
| Energy demand D = N·d·e·p | Deterministic with ranges | Identity | One scalar per family against CEA energy. Bayesian or constrained least squares with prior ranges, not unconstrained gradient descent: there are about 5 ESCOMs × n months, and the factors are not identifiable separately |
| Norms, spacing, coverage | Deterministic geometry | Policy definitions | None (rules); validate the proxies (urban list) |
| Shortage / decision dates | Deterministic on forecast paths, run on P10/P50/P90 paths (only P50 today) | Range honesty | Lead times from DISCOM data when held |
| Evidence confidence | Today a heuristic product. After test C, a **logistic calibration** with at most 4–5 coefficients on the existing factors | 180 labels support only a few parameters | Gradient-based fitting is fine here: log-loss is differentiable and labels are real |
| Record matching | Rule (mutual NN) | Measure on test C first; learned matching only if the rule fails the measured precision/recall | — |
| Site selection | **Keep** lazy greedy. Add an optimality-gap bound; an exact ILP only if scipy/HiGHS is approved | Discrete, non-differentiable; greedy has a guarantee | Gradient methods do not apply |
| Efficiency vs equity trade-off | Weight sweep → Pareto front | Transparent | Officer choice |
| Robust recommendations | Selection frequency / minimax regret across scenario sets | Uncertainty is mostly in assumptions | — |
| Reliability (future) | Survival / logistic models on status histories | Needs labels | Time-split validation |

### 8.2 Where ML is and is not justified

| Proposed ML component | Target | Features and sources | Labels required | Model families | Validation | Weights and updates | Uncertainty | Deploy / recalibrate | Justified now? |
|---|---|---|---|---|---|---|---|---|---|
| Charger working-status classifier | P(working) per charger | Source family, age, CPO, connector class, OCM status, district (S18/S13/S11) | ≥ several hundred labelled chargers with dates (test C gives 180; OCPI history better) | Regularised logistic; gradient-boosted trees only if n ≫ 1,000 | Time-split + spatial-block CV; calibration (Brier, reliability curve) | Retrain monthly on new labels; champion/challenger | Calibrated probabilities | Human approval before replacing the heuristic | **No** (labels pending) |
| RTO EV-share model (Miro AI boundary) | EV share by RTO × segment × month | All-fuel denominators (S36), lags, S09 covariates | Observed shares (held for 43 offices) | Hierarchical / partial-pooling GLM; GBM challenger | Rolling origins, test B | Monthly refit | Predictive intervals; coverage test | Promote only if it beats the curve/count baseline | **Statistical model yes; ML only as a challenger** |
| Learned record matching | Same-site match | Distance, name/operator similarity, connector overlap | Hand-labelled pairs | Logistic on features | Precision/recall on held-out pairs | — | — | — | Only if the rule fails test C |
| Road-closure / disruption effects | Change in access time / demand | Graph, closures | Observed before/after travel or charging data | — (deterministic recomputation is sufficient) | — | — | — | — | **No.** Use deterministic graph recomputation |
| Spatial demand / charger-location ML | Need at location | Amenities, roads, population | **None exists**; existing chargers measure operator choice, not need (spec §1) | — | — | — | — | — | **No** |
| Utilisation forecasting | kWh/day per site | Sessions, location features | Session data | Count regression / GBM | Time-split | Daily/weekly | Quantile | Operational engine | **No** (no data) |

### 8.3 Synthetic data: allowed uses and limits

**Already used, and correctly.** Unit tests on synthetic fixtures: 43 in `test_prediction_engine.py` and 20 in `test_prediction_gap_closure.py`. The constellation demo, labelled "DEMO · CONCEPTUAL".

**Useful next**
- Pipeline tests for overlays (a synthetic added charger must close a known gap).
- Property tests for propagation (monotonicity: more chargers → never more gap km).
- A labelled simulated OCPI feed for the finale demo (Miro permits it "labelled simulated feed only").
- Stress tests of the forecast on simulated breaks.

**Not acceptable**
- Training any predictor on synthetic outcomes.
- Reporting synthetic scores as accuracy.
- Feeding engine outputs back as observations.

**Real observations needed for eventual validation**

| Domain | Observations needed |
|---|---|
| Disruptions | Before/after travel times |
| Reliability | Status histories |
| Energy | CEA totals |
| Siting | Sanctioned and commissioned sites with utilisation |

---

## 9. Current accuracy and validation evidence

### 9.0 Re-run during this audit

These commands were run on 5 December 2026 with Python 3.12 (system interpreter). Both write nothing to the repository.

**1. Reproducibility check**

```
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m evinfra.prediction.pipeline --check
```

**Result: `CHECK PASSED: 18 outputs byte-identical`, exit 0.** The engine built in 191.4 s; wall time was 3 min 16 s. Stage timings:

| Stage | Time (s) |
|---|---|
| ingest | 4.0 |
| supply | 1.5 |
| forecast | 1.7 |
| gaps | 60.1 |
| requirements | 1.4 |
| costing | 0.0 |
| planner | 60.4 |
| backtest | 49.3 |
| national | 2.6 |
| decision | 9.4 |

These timings show what stage caching (Stage 1) would save.

| Change | Stages that must rerun | Measured time | Full rebuild |
|---|---|---|---|
| Forecast or energy parameter | forecast → requirements | about 3 s | 191 s |
| Same, if it also reaches the planner via unit demand | forecast → requirements → planner → decision | about 73 s | 191 s |
| Budget | planner → decision (backtest uses a count budget) | about 70 s | 191 s |

**2. Prediction test suites**

```
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_prediction*.py' -v
```

**Result: `Ran 85 tests in 384.014s — OK`**, exit 0:

| Suite | Tests |
|---|---|
| `test_prediction_engine.py` | 43 |
| `test_prediction_gap_closure.py` | 20 |
| `test_prediction_integration.py` | 22, including the headless-browser render |

The browser-render test emitted a `ResourceWarning` (unclosed socket) but passed.

The other suites were **not run** in this audit: `test_doc_numbers.py`, `tests/maps`, `tests/validation` and the remaining `tests/unit`.

**What the tests cover.** They check correctness and determinism: leakage, the formulas, feasibility, the pre-registration and the schema. **They do not measure predictive accuracy.** The accuracy figures below come from the engine's own backtest outputs.

### 9.1 Validation evidence by component

| Component | Target | Ground truth | Period / split | Method | Baseline | Metric = value | Interval coverage | Category | Reproducible? |
|---|---|---|---|---|---|---|---|---|---|
| C3 statewide forecast | Monthly BEV registrations | S35 (VAHAN) | Origins 2024-09…2025-09, h = 1–12; refit per origin; 156 evals | Rolling origin | M0 seasonal naive | MASE 0.635 vs 1.065; WAPE 14.2% vs 23.8%. MASE by h: 0.45 (h1) → 1.15 (h12). Other models: M2 0.644, M5 0.747, M3 0.790, M1 0.837, M4 1.945 | Test F 64.3% (81/126): h1–3 44/45; h4–6 24/36; h7–9 12/27; h10–12 1/18 → **FAIL** | B | Yes (deterministic; `--check`) |
| C3 test A | 2025 monthly + annual | S35 | Train ≤ 2024-12; test 2025 | Single holdout | M0, M5 | Monthly WAPE 10.2% vs 19.5% (M0), 14.4% (M5); annual +5.05% (M0 −12.0%, M5 +8.5%) | — | B (one year, one origin) | Yes |
| C4 segments | Monthly BEV by segment | S35 | As C3 | Rolling origin | M0 per segment | MASE / WAPE: two_wheeler 0.667 / 16.3%; car_private 0.804 / 16.6%; e_auto 0.740 / 19.3%; car_cab 0.551 / 54.5%; two_wheeler_hire 1.752 / 55.6%; bus 0.964 / 182.9% | Not tested | B (points) / U (intervals) | Yes |
| C5 units | 12-month-ahead unit registrations | S35 | 13 origins, h = 12 | Rolling origin | Per-unit seasonal naive | WAPE 24.5% vs 32.1%; share error mean 0.41 pp, max 8.90 pp | Not tested | B | Yes |
| C17 / C18 planner | Location of hidden car-capable sites | Listed sites (BEE / OCM / OSM) | 5 seeds; 20% of 5 km blocks hidden | Spatial block holdout, pre-registered | Random (100 draws), amenity, farthest, proportional, substation | Ratio 1.259 [1.190, 1.329] (need ≥ 1.5) → FAIL; beats amenity in 5/5 | — | B (spatial; proxy target) | Yes (seeded) |
| C17 robustness | Stability of the selected set | — | 13 variants; stress D | Sensitivity | Base set | Median Jaccard 0.804; stress 0.76 / 0.99 / 0.98 | — | Not accuracy (robustness) | Yes |
| C8–C11 gaps | Norm compliance, access | None (no field truth) | — | Rank stability | — | Median Spearman G1 0.997, G2 0.976, G3 0.942 (ranks published) | — | U (stability ≠ accuracy) | Yes |
| C2 confidence | Exists / public / working / location | Test C sample (180 rows, unlabelled) | — | — | — | None | — | U (BLOCKED) | — |
| C13 requirement | Chargers needed | None (test E BLOCKED) | — | Tornado / scenarios | — | Range 1,411–92,192 (2027-12) | — | U | Yes |
| C14 / C15 | States, dates | None | — | — | — | — | — | U | Yes |
| C16 costing | Cost per site | Benchmarks only | — | Arithmetic tests | — | — | — | U (vs quotes) | Yes |

**Known biases**
- **P50 bias adjustment.** The adjustment grows with horizon, reaching +27.6% at h = 12, because the backtest targets include the 2026 acceleration. If growth slows, P50 will be biased high. If growth keeps accelerating, the intervals still under-cover at long horizons.
- **Registering-office location bias.**
- **Supply side.** BEE completeness and OCM copying are unknown.
- **Spatial holdout target.** Hidden *listed* sites reflect operator choices; they are not "need".

**Predictive accuracy vs planning outcomes.** The planner's objective, coverage and cost per settlement measure *planning outcomes* under the model's own definitions. They are not evidence of predictive accuracy.

---

## 10. Realistic accuracy potential and experiments required

No target percentages are given where the evidence cannot support them. Each row states the experiment and the acceptance rule.

| Component | Missing data | Experiment | Metric and acceptance threshold | Validation data needed | Conditions before claiming improvement |
|---|---|---|---|---|---|
| C3 forecast points | None for the first steps | Champion/challenger on rolling origins: EV-share model, reconciliation, policy dummy | Mean MASE lower than the champion on the **same** origins, with a Diebold-Mariano (or paired bootstrap) test at 5%; WAPE secondary | Existing 13 origins plus each new month; ≥ 12 new out-of-sample months before claiming *sustained* improvement | Pre-register the challenger set and rule; no origin re-selection after seeing results |
| C3 intervals | None | Horizon-specific conformal recalibration on nested origins | Coverage of the 80% interval within 0.70–0.90 overall **and** at every horizon band (h1–3, 4–6, 7–9, 10–12) | ≥ 6 earlier errors per horizon (the current rule); prospective coverage on new months | Evaluate prospectively: freeze, then score the next 6–12 months |
| C4 small segments | Owner / maker exports | Pooled or hierarchical model vs per-segment selection | Segment WAPE vs the current one; coherence error = 0 by construction | Same | Report per segment; do not hide failures in aggregates |
| C5 units | None | Shrinkage weight grid | Test B WAPE below 24.5% at h = 12 | Same 13 origins + new | Weight chosen on early origins, scored on later ones |
| C13 energy | CEA ESCOM energy, ESCOM boundaries | Consistency check (test E) | Modelled / observed energy ratio per ESCOM-month; acceptance: observed inside the modelled low–high range for ≥ 80% of ESCOM-months (Design doc range-honesty logic) | ≥ 12 months × 5 ESCOMs | Calibrate on one period and evaluate on another (Miro: "keep calibration / evaluation separate") |
| C2 confidence | Test C labels | Label 180 stratified rows; then logistic calibration | Brier score and reliability curve; monotonic precision by stratum | 180 now (Design doc: 150–200); more for a classifier | Labellers blind to the score; record evidence per label |
| C17 / C18 planner | Located demand (for need); approvals (for agreement) | Pre-registered re-test after network coverage / overlays; agreement with PM E-DRIVE approvals | Keep the existing rule (≥ 1.5× random, CI > 1; beats amenity ≥ 4/5). A new rule must be pre-registered before running | Same 5 seeds; approvals list | Never tune parameters on the holdout; publish a FAIL as well as a PASS |
| C15 dates | DISCOM lead times; realised shortages (operator data) | Compare predicted vs observed first-queue / saturation months | Absolute error in months; interval coverage | Multi-year | Only after operator feeds |
| Gap layers | Field survey sample | Field-verify a random sample of gap cells / segments | Precision of "no charger present" claims | Stratified sample (size from the desired CI width) | Sample drawn before visiting |

---

## 11. Continuous feedback and learning architecture

Scenario recalculation, data ingestion and model learning are **separate capabilities** with different cadences. They should be built and governed separately.

### 11.1 Engine layers

| Layer | Purpose | Cadence | Automation |
|---|---|---|---|
| L1 Scenario recalculation | User changes a parameter or overlay → affected stages recompute → diff against the baseline | On demand (seconds to minutes) | Automatic; no model change |
| L2 Data ingestion | New VAHAN month, BEE / OCM / OSM snapshot → validate → register snapshot → rebuild baseline | VAHAN monthly; OSM weekly or monthly; BEE / OCM as published (Miro: "VAHAN + CEA monthly; OSM weekly; charger lists as published") | Fetch needs owner authorisation per `CLAUDE.md`; validation automatic; promotion of a new baseline needs a human |
| L3 Learning / recalibration | Compare archived predictions with new actuals → errors → drift test → candidate recalibration → champion/challenger → promote | Monthly (forecast); per labelling round (confidence); per data release (energy) | Candidate generation automatic; **promotion requires human approval** |

### 11.2 The ten-step cycle mapped to concrete mechanisms

| Step | Mechanism (proposed files) |
|---|---|
| 1. Collect | Existing fetchers in `src/evinfra/ingestion/` (already never overwrite) write to dated batch folders; new `src/evinfra/prediction/snapshots.py` registers batch id, hashes, period |
| 2. Validate / reconcile | Extend `ingest.build_audit`: month completeness, S35 vs S26 vs S25 totals (tolerance, e.g. the S32 range), duplicate keys, revision detection (a changed historical value is flagged, not silently absorbed) |
| 3. Compare with actuals | New `prediction_archive/` (append-only): one immutable record per run: run id, config hash, input hashes, forecast paths. `evaluate.py` joins archived forecasts to new actuals by target month |
| 4. Errors | MASE / WAPE / bias / coverage per horizon and series, appended to `outputs/prediction/monitoring/error_log.json` (a new file per evaluation month) |
| 5. Bias / drift | Rolling mean log error per horizon; CUSUM or a sign test on consecutive errors; coverage control chart against the 0.70–0.90 band |
| 6. Decide action | Rules: interval under-coverage → recalibrate quantiles; persistent bias → re-select the model; structural break → add a challenger; supply-side changes → rebuild only |
| 7. Validate candidate | Same rolling origins plus the latest months; pre-registered acceptance (§10) |
| 8. Deploy if pass | Promotion writes a new `model_registry.json` entry (champion id, rule passed, date, approver); the previous champion is kept |
| 9. Preserve history | Archive + registry + git; outputs written to `outputs/prediction/runs/<run_id>/` instead of being overwritten with `--force` |
| 10. Monitor | Monthly report of errors vs promotion criteria |

### 11.3 Governance details

| Topic | Design |
|---|---|
| Data feeds needed | VAHAN S29 batches (monthly); IDP S24 (for S26 coupling) or remove the S26 truncation dependency; S25 statements (monthly, independent check); BEE list (as published); OCM / OSM (monthly / weekly); CEA ESCOM energy (monthly, about 5-month lag); OCPI / Unified Hub (near real time, operational engine only); DISCOM connections and sanction register (event-driven) |
| Automatic updates | Snapshot validation, baseline rebuild into a new run folder, error computation, drift flags, challenger runs |
| Human approval | Promoting a new champion model or recalibration; changing a pre-registered rule; changing any `assumption`-basis parameter; accepting a data revision that changes history; anything that changes proposals sent to stakeholders (Miro: "officers decide and sign"; "review by exception") |
| Recalibratable parameters | Forecast model choice and ensemble; interval quantiles (and P50 bias term); unit-share shrinkage; confidence coefficients (after labels); energy scalar per family (after CEA); lead times (after DISCOM data); availability (after status feeds) |
| Versioning | Already present: config SHA-256 and input SHA-256 in every output (`common.provenance`), plus `run_manifest.json`. Add a run id, model registry entry, snapshot ids and a code commit hash |
| Rollback | Champion pointer in the registry; previous run folders immutable; revert = repoint + rebuild (byte-identical by design) |
| Confidence when evidence is weak | Existing rules extended: `scenario_unvalidated` beyond the validated horizon; "Unknown (evidence too weak)" region state; widen intervals when recent coverage fails; decay supply confidence with record age (requires updating the `as_of` date automatically each run) |
| Protection against bad learning | Only records whose provenance class is `observed` may enter training or evaluation. Never read `outputs/` or `scenario_*` runs as observations. Never use S28 zero-filled values. Deduplicate by source family (OCM copies of BEE are not independent). Synthetic fixtures live only under `tests/`. Extend the forbidden-field list to cover simulated feeds (e.g. a `simulated: true` flag that ingestion rejects) |

---

## 12. Complete capability matrices

### 12.1 Component capability matrix

Status labels as defined at the top. "Rebuild" means a full pipeline rerun after editing config or data.

| Component | What it predicts | Current data | Current method | Dynamic recalculation today | Adaptation today | Learning today | Current measured accuracy | Potential after upgrades | Missing data | Missing engineering | Priority |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C3 Statewide forecast | Monthly BEV registrations | S35 (57 months) | Statistical selection, ENS(M2+M5) | Rebuild only | Model re-selection on fixed origins | None | B: MASE 0.635, WAPE 14.2%; test A PASS; test F FAIL 64.3% | Calibrated intervals; challenger gains measured prospectively | None for the first steps | Rolling origins, archive, conformal recalibration, registry | P1 |
| C4 Segment forecasts | BEV by segment | S35 | Statistical per segment | Rebuild only | Same | None | B (points); small segments poor; intervals untested | Coherent hierarchy | Owner / maker / transport | Reconciliation; coverage tests | P1 |
| C5 Unit allocation | Registrations by registering office | S35, crosswalk | Trailing share | Rebuild only | Window in config | None | B: WAPE 24.5% vs 32.1% | Shrinkage | Usage location | Shrinkage + test | P2 |
| C6 Demand evidence | (descriptive) | S35, S26, S29 | Statistics / rules | Rebuild only | Thresholds | None | n/a | RTO × segment share | S36 completion (25 offices) | Wire S36 | P2 |
| C7 Fleet proxy | Fleet stock | Cumulative S35 | Assumption | Rebuild only | — | None | U | Stock model | Active fleet | Retirement model | P3 (blocked) |
| C2 Supply / confidence | Existence, public, working | BEE, OCM, OSM | Rules + heuristic | Rebuild only | Config weights, radius | None | U | Calibrated probabilities | Test C labels; status feed | Overlay; calibration | P1 (overlay), P2 (calibration) |
| C8 Corridor gaps | DC spacing compliance | S23 roads, supply | Geometry | Rebuild only; PRE S15/20/25 | Spacing, buffer | n/a | U (rank stable 0.997) | Chainage / network | — | KeyError guard; overlays | P1 |
| C9 Urban grid | 1 km cell compliance | S23 amenities / places | Rules | Rebuild only; PRE k, R | k, R | n/a | U (0.976) | Validated proxy | Notified urban list | — | P3 |
| C10 Access | Distance / time to charger | S23, supply | Haversine; Dijkstra | Rebuild only; PRE detour | Detour, speeds | n/a | U (0.942) | Closure scenarios; population | Population raster | Edge overlays | P1 |
| C11 Resilience | Single-site dependence | Same | Rule | Rebuild only | Radius | n/a | U | Network-based | — | Network radius | P3 |
| C12 Reliability | Working status | None | Evidence gap | — | — | — | U / BLOCKED | Measured availability | Status feeds; labels | Ingestion | P2 (labels) |
| C13 Requirement | Chargers needed | Forecast, supply, energy config | Deterministic eq. 1–3 | Rebuild only; PRE tornado and scenarios | Every factor | None | U (range 1,411–92,192) | Energy-consistent range | CEA, active fleet | New-charger kW from config; full scenario propagation | P1 (wiring), P2 (calibration) |
| C14 Region states | Pressure / trend / capacity class | As C13 + units | Rules | Rebuild only | Thresholds | None | U | Validated classes | Operator data | Ranges instead of P50 | P2 |
| C15 Shortage / decision dates | Shortage month; start date | P50 path; lead times | Deterministic | Rebuild only | Lead times | None | U (mostly beyond 12 months) | P10–P90 date ranges | DISCOM lead times | Multi-path dates | P2 |
| C16 Costing | Cost split per site | S34 benchmarks | Deterministic | Rebuild only; PRE GST, upstream | Benchmarks, shares | n/a | U vs quotes | Per-site costs | Quotes, demand notes | Per-site inputs | P2 |
| C17 Planner | Budgeted portfolio | Candidates, gaps, unit demand | Lazy greedy | Rebuild only; PRE budgets, 13 variants, stress | Budget, weights, radius, prior | None | Optimiser verified; need not validated | Network coverage; robust selection; gap bound | Located demand | Overlay, preselection via config, diff | P1 |
| C18 Holdout | Recall of hidden listed sites | Supply | Spatial CV | Rebuild only | Pre-registered (frozen) | n/a | B: 1.26× random → FAIL | Re-test after upgrades | Approvals list | — | P2 |
| C19 Interventions | Ladder + portfolios | All above | Rules + planner | Rebuild only | Shares, costs | None | U | Status-driven repair / energise | Status, DISCOM | — | P2 |
| C20 Delivery | Stage progress | None | Contract only | — | — | — | — | Tracker + lead-time model | Feeds | Tracker | P3 (blocked) |
| C21 Policy scenarios | Subsidy and adoption effects | S34; one dated break | Partial | Requirement rows only | Multiplier | None | U | Dated switches | Policy dates | Propagation | P1 |
| C22 National | Entries per 1,000 BEV | S16, S24 | Aggregation | Rebuild only | — | — | n/a | — | — | — | P3 |
| C23 Operational engine | Hours to two weeks | None | — | — | — | — | — | — | OCPI, sessions | All | P3 (blocked) |

### 12.2 Change-response matrix

| Change introduced | Current engine response | Expected full-engine response | Components affected | Work needed |
|---|---|---|---|---|
| Registrations +x% | Requirement rows only (`scenario_variable_runs`); edit config; rebuild | Forecast paths, unit demand, states, dates, requirement, portfolio, proposals, with a diff against baseline | C3–C5, C13–C15, C17, C19 | Base-path multiplier; scenario file; diff report |
| New VAHAN month | Refit and full rebuild (after S29 + S24 / S26 refresh) | Plus error vs archived forecast, drift check, recalibration candidate | C3–C19 | Archive, rolling origins, monitoring |
| Add chargers (hypothetical) | Not accepted | Supply overlay → gaps, capacity, states, dates, exclusions, portfolio | C2, C8–C19 | Overlay input + propagation tests |
| Remove / close chargers | Not accepted (stress D drops 20% at random) | As above, targeted | Same | Same |
| Charger power change | Class kW via config → capacity chain; new-charger kW fixed | Per-site kW → capacity chain → requirement → portfolio sizing | C13–C15, C17, C19 | Read site configuration in requirements; per-site kW |
| Connector-type change | Class mapping / compatibility via config | Same, plus site-level edits | C2, C8–C19 | Overlay |
| Public charging share change | Config → C13–C15, C19 | Plus planner, if energy enters the objective | C13–C15, (C17) | Optional energy term |
| Budget change | Config → C17, C19; PRE curve | Same + diff (sites added / dropped) | C17, C19 | Diff |
| Cost change | Config → C16, C17, C19; PRE ±30% | Per-site costs | C16, C17, C19 | Per-site inputs |
| Spacing / norm change | Config (within sensitivity list) | Any value | C8, C13, C17, C19 | Guard; dynamic keying |
| New road | New OSM extract only | Overlay → G1, G3b, planner coverage | C8, C10, C17 | Way overlay; network coverage |
| Road closure / roadblock | Not accepted | Edge removal → travel time, resilience, planner coverage | C10, C11, C17 | Graph overlay; network coverage; scenario cache |
| New fleet category | Existing VAHAN class only, via config | Arbitrary fleet events with a family | C4, C13–C15 | Fleet-event input; family extension |
| Subsidy / eligibility / deadline change | Config shares / rules / horizons | Plus dated eligibility and adoption effects | C13, C15–C17, C21 | Dated policy model |
| Status feed update | Not accepted (only an OCM snapshot) | Confidence, capacity, reliability gap, repair list, portfolio | C2, C12–C19 | Feed contract, ingestion, status model |
| Delivery progress | Not accepted | Tracker; lead-time model; refreshed supply | C20, C15 | Feeds; tracker |

---

## 13. Prioritised implementation roadmap

Priority order: predictive value × feasibility with held data × accuracy gain, ÷ effort. Order respects dependencies, Design doc commitments (Miro Phases 1–8; Table 10 tests) and the existing architecture. Everything stays in `src/evinfra/prediction/`, stdlib-only, deterministic, with outputs written as new files.

### Stage 1: make current capabilities genuinely dynamic

**Modules**
- New `scenario.py`. A scenario file under `configs/scenarios/<name>.json` holds config overrides plus overlays: supply add/remove, road-way remove/add, candidate include/exclude, adoption multiplier on the base path, fleet events.
- `pipeline.py`. Add `--config` and `--scenario`; write to `outputs/prediction/scenarios/<name>/` (never overwrite the baseline).
- New `cache.py`. Stage-level cache keyed by the SHA-256 of (stage code, config sub-tree read by the stage, upstream output hashes); unaffected stages are reused.
- New `diff.py`. Scenario vs baseline: per output, changed fields; portfolio sites added/dropped; states and dates moved; requirement deltas.

**Fixes in place**
- `requirements.py:56,172`: read new-charger kW from `planner.site_configuration`.
- `gaps.py:280-299`: compute the base spacing even when it is absent from `sensitivity`.
- Apply `ev_adoption_growth` to the forecast path consumed by C13–C19, not only to `scenario_variable_runs`.
- Freshness `as_of` defaults to the run's data date.

**Algorithms.** Hash-keyed memoisation; overlay merge (an overlay site enters `supply.build_sites` as a fourth source family, `SCENARIO`, never graded A); edge removal in `network.build_graph`.

**Data dependencies.** None new.

**Outputs.** Scenario folders, `scenario_diff.json`, `cache_manifest.json`.

**Tests**
- Scenario with an empty overlay ⇒ byte-identical to the baseline.
- An added charger inside a known gap segment reduces gap km (monotonicity).
- Budget-only change ⇒ stages 0–5 served from cache.
- Diff symmetric and complete.
- Scenario outputs never written into the baseline folder.

**Acceptance**
- All ten §5.2 examples are accepted by a scenario file and propagate to every component listed as "should change", or the report states why not.
- The baseline is reproducible (`--check` passes).
- A cached budget change finishes in a fraction of a full run (measured, reported).

**Blockers.** None (data held). **Depends on.** —

### Stage 2: improve the existing models

**Modules**
- `forecast.py`:
  - origins derived from the data end date;
  - horizon-specific conformal recalibration;
  - reconciliation (bottom-up and MinT-style) evaluated on the same backtest;
  - EV-share challenger using S36 + S29 state class (new loader in `ingest.py`, read-only);
  - PM E-DRIVE intervention dummy challenger;
  - unit-share shrinkage.
- `requirements.py`: shortage and decision dates on the P10/P50/P90 paths; region states with evidence ranges.
- `planner.py`:
  - network-based settlement coverage (reuse `network.travel_minutes`);
  - data-dependent optimality-gap bound;
  - scenario-robust selection frequency across capacity and demand scenarios;
  - efficiency/equity Pareto sweep.

**Algorithms.** Split-conformal per horizon band; bottom-up / MinT reconciliation; logit-share trend with partial pooling; Diebold-Mariano / paired bootstrap; submodular upper bound.

**Data dependencies.** S36 (partial, held), S26 all-fuel, S29 state class.

**Outputs.** Extended `demand_forecast.json` (challenger table, coverage by horizon band); `requirements.json` date ranges; `portfolio.json` optimality gap and robust frequencies.

**Tests and validation**
- A new pre-registered challenger file (`configs/prediction_forecast_challengers_preregistration.json`, with a hash receipt, mirroring the planner backtest).
- Leakage tests for any new feature.
- Coherence test (Σ segments = statewide).
- Coverage test per horizon band.

**Acceptance**
- Test F coverage within 0.70–0.90 overall and per horizon band on nested origins.
- Challenger promoted only if it beats the champion under the pre-registered rule.
- Planner re-test published (PASS or FAIL).

**Blockers.** S36 covers only 43 of 68 offices; collecting the rest needs owner authorisation for network access. **Depends on.** Stage 1 (scenario and cache infrastructure, so challengers run as scenarios).

### Stage 3: build the evidence feedback loop

**Modules**
- New `snapshots.py` (register raw batches).
- New `archive.py` (append-only prediction archive per run).
- New `evaluate.py` (archived predictions vs new actuals).
- New `monitor.py` (drift and coverage charts).
- New `registry.py` (champion/challenger, promotion log, rollback).
- Extend `ingest.py` with revision detection and an S25 cross-check.
- Decouple the S35 builder's dependency on S26 completeness, or schedule the S24 refresh alongside.

**Algorithms.** CUSUM / sign tests; rolling coverage; promotion rules from §10.

**Data dependencies.** Monthly VAHAN batches (owner-authorised fetch); S25 statements.

**Outputs**
- `outputs/prediction/runs/<run_id>/`
- `outputs/prediction/archive/` (immutable)
- `outputs/prediction/monitoring/error_log_<YYYY-MM>.json`
- `configs/model_registry.json`

**Tests**
- Replay test: archive the forecasts made at origin 2025-09, feed actuals to 2026-09, and reproduce the backtest numbers exactly.
- Rollback restores byte-identical outputs.
- Ingestion rejects records flagged synthetic or simulated.

**Acceptance**
- One full monthly cycle executed end to end on held data (replay).
- The first prospective month is scored automatically.
- Promotion requires a recorded approver.

**Blockers.** Network fetch authorisation; the S35-truncation coupling; the VAHAN portal migration risk reported in `deep-research-report-2.md` (not verified here). **Depends on.** Stages 1–2.

### Stage 4: introduce justified ML and statistical-learning components

**Order**
1. Test C hand labels (180 rows, `test_c_audit_sample.csv`): manual work, not code.
2. Logistic calibration of evidence confidence (`supply.py`, coefficients in config with provenance).
3. Measure rule-based matching precision/recall on the labels; build learned matching only if it fails.
4. Hierarchical EV-share model as a challenger (Stage 2 pipeline).
5. Reliability classifier and utilisation models: only after a status/session feed exists (Stage 5 data).

**Training and validation.** Time-split and spatial-block CV; calibration metrics (Brier, reliability); pre-registered acceptance; human promotion.

**Synthetic data.** Limited to tests and a labelled simulated OCPI demo feed. It is never used for training or reported accuracy.

**Acceptance**
- Calibrated confidence has a lower Brier score than the heuristic on held-out labels.
- No ML component is promoted without beating its non-ML baseline.

**Blockers.** Labels; feeds. **Depends on.** Stage 3 (registry, archive).

### Stage 5: complete the hybrid engine

**Modules**
- New `adapters/` for CEA energy, OCPI/Unified Hub status, DISCOM connections, sanction register, PM E-DRIVE approvals.
- Energy calibration (one scalar per family, constrained least squares with prior ranges).
- Delivery tracker with a stage-duration (survival) model for lead times.
- Operational engine (separate cadence) for availability, queues and peaks.
- Shared parameter store: one config plus scenario overlays plus a registry.
- End-to-end recalculation through the cache.

**Validation**
- Test E (energy consistency).
- Prospective date accuracy (months error).
- Agreement with approvals (not accuracy).
- Integrated byte-identical rebuild.
- Scenario propagation suite.

**Acceptance**
- Every Table 10 test (A–G) has a recorded outcome other than BLOCKED.
- Every output field carries a status tag.
- The ten-minute outsider acceptance test (Miro) is run.

**Blockers.** External data agreements: CEA, MoRTH/VAHAN, BESCOM/ESCOMs, Unified Hub. **Depends on.** Stages 1–4.

---

## 14. Critical data gaps, blockers and decisions required

### 14.1 Data gaps that limit accuracy, in order of impact

1. **No observed charging energy, utilisation or availability.** CEA test E is blocked and no operator feed exists, so the energy requirement and capacity remain assumption-driven. Utilisation alone moves the requirement six-fold (2,948 to 17,133).
2. **No operating status for any BEE row** (0 of 8,246). Reliability and resilience are listings-only. Test C labels are pending.
3. **No located demand.** Registrations sit at the registering office; every spatial demand weight is an estimate.
4. **No active fleet.** The cumulative proxy ignores pre-2022 stock and retirements.
5. **Partial all-fuel denominators.** S36 covers 43 of 68 offices.
6. **Policy dates.** FAME-II end, EMPS and the two-wheeler subsidy cut are undated, so no policy-switch modelling is possible.
7. **No population raster**, so there is no population-weighted access. Only 360 of 27,881 settlements carry population.
8. **No DISCOM lead times, ESCOM boundaries or substation capacity.** Decision dates use unsourced 6/12/18-month lead times; grid risk is distance-only.
9. **The raw S13 OCM snapshot is absent from this checkout.** The engine reads a derived export (`outputs/gap_analysis/charging_inventory.json`), which breaks the "outputs are never inputs" principle for one source.
10. **No PM E-DRIVE approvals list and no NITI–WRI method text**, so the comparison baselines are blocked.

### 14.2 Engineering blockers

- There is no scenario or overlay mechanism. Every change edits the tracked baseline config.
- `--force` overwrites the previous outputs, so there is no prediction history.
- The base spacing must be in its sensitivity list.
- The new-charger kW is hard-coded.
- The adoption multiplier does not propagate.
- The planner ignores the travel-time network.
- Backtest origins are fixed in config.
- The S35 builder truncates to the S26 end month.

### 14.3 Decisions required from the owner or team

| # | Decision | Options | Recommendation |
|---|---|---|---|
| D1 | Sub-state adequacy (conflict K2) | (a) Keep the Design doc unit-level states and dates with estimate labels; (b) revert to the spec's statewide-only adequacy | (a), but update `CLAUDE.md` and the Miro Planevo panel so all three sources agree; keep the caveat on every unit output |
| D2 | `CLAUDE.md` currency | Update the "Pending" section (S29–S36, crosswalk now present and used) | Update; it currently contradicts the engine's inputs |
| D3 | Authorise recurring network fetches (VAHAN, OSM, BEE, OCM) | Yes / no / manual monthly | Required for Stage 3; manual monthly approval is acceptable |
| D4 | Promotion authority for model changes | Named approver(s) | Required before Stage 3 deploys anything |
| D5 | Test C labelling | Who labels 180 rows, with what evidence standard | Start now; it is the cheapest accuracy gain available |
| D6 | Approach to external data agreements (CEA, BESCOM/ESCOMs, Unified Hub, MoRTH) | — | The only route to tests E and C at scale, and to any learning on supply |
| D7 | scipy/HiGHS approval for an exact ILP | Approve / keep greedy + bound | Keep greedy + data-dependent bound (Stage 2); approve only if the bound shows a material gap |
| D8 | Interpretation of planning horizons | 2027-12 is beyond the validated 12-month horizon | Present 2027 and 2030 figures only as scenario ranges; do not quote point requirements |
| D9 | Miro board updates (not done in this audit, by instruction) | Update the E1 input (S35), E3 scope, file names | Owner action |

### 14.4 The three questions

**What can we deliver now?**
- A reproducible, deterministic, evidence-tagged planning pipeline for Karnataka that recomputes everything after a config or data edit (§9.0 run).
- A statewide 12-month BEV registration forecast that beats seasonal naive (MASE 0.635; WAPE 14.2%) and passes test A, with intervals that **fail** the 80% coverage test beyond about 6 months.
- Registering-office allocation that beats naive (test B).
- Norm, access and resilience gap layers with stable district rankings.
- Assumption-driven requirement ranges (wide, and labelled as scenarios at the 2027 and 2030 horizons).
- A budget-feasible, explainable intervention portfolio, with baselines, sensitivity and stress diagnostics, and a published FAIL on its pre-registered spatial holdout.
- No learning, no live feeds and no interactive scenario controls in the engine.

**What more can we deliver with existing data and reasonable engineering?** (Stages 1–2)
- Scenario files and overlays covering added or removed chargers, road closures, fleet events and adoption multipliers, with full propagation, cached partial recomputation and baseline diffs.
- Correct propagation of adoption scenarios.
- Recalibrated intervals that can pass test F.
- Coherent segment and unit forecasts.
- An EV-share challenger for 43 offices.
- Date ranges instead of P50-only dates.
- Network-aware siting with an optimality bound and robustness across scenarios.
- Rolling origins with a prediction archive that turns every new VAHAN month into a scored out-of-sample test.

**What must we build or acquire for a continuously adaptive, learning, accuracy-validated hybrid engine?** (Stages 3–5)
- **Build:**
  - an evidence feedback loop (snapshot registry, prediction archive, error monitoring, drift rules, champion/challenger registry with human promotion and rollback);
  - feed adapters;
  - a delivery tracker;
  - an operational engine;
  - ML components only where labels exist (calibrated charger-status probabilities first).
- **Acquire:**
  - authorised recurring VAHAN, BEE, OCM and OSM refreshes;
  - CEA ESCOM energy and boundaries;
  - OCPI or Unified Hub status;
  - DISCOM connection and sanction records;
  - Parivahan active fleet and owner/maker exports;
  - the remaining 25 offices' all-fuel exports;
  - a population raster;
  - PM E-DRIVE approvals;
  - 180+ hand labels.
- **Time.** Improvement can only be claimed after at least 12 months of prospective, pre-registered evaluation.
