# Model repair report: evidence-led corrections (10 December 2026)

Scope: issues A–J of the repair brief. Branch `feature/ka-ev-registrations`, base commit `cd23450`. Nothing was committed.
Every changed method keeps its predecessor selectable in `configs/prediction_engine.json` and in the browser.

## A. Executive scorecard

| Area | Previous | Current | Target | Status |
|---|---|---|---|---|
| Reproducibility gates | 10/14 | 13/14 (+5/5 new studies) | all pass | 1 pending owner approval (§C) |
| Python/browser parity | 90/90 | 90/90 | 100% | Met |
| Point forecast accuracy (statewide, 13 origins × 12 h) | MAPE 13.7%, WAPE 14.2% | unchanged (same model) | — | Unchanged |
| Forecast P50 (nested, statewide) | WAPE 19.4% (median-bias adjusted) | WAPE 14.2% (model point) | — | Improved |
| Forecast interval coverage (test F, same 126 pairs) | 64.3% (81/126); h10–12 1/18 | 67.5% (85/126), 95% CI 53–83%; h10–12 2/18 | 80% | Improved, not met |
| Planner holdout ratio (pre-registered, seeds 1–5) | 1.2997 (CI 1.231–1.373) | 1.4695 (CI 1.410–1.528) | ≥ 1.50 | Improved, FAIL |
| LEV demand / operational capacity (Sep 2026) | 4.078 | 4.053 (decomposed, not changed) | physical consistency | Unresolved |
| Other-segment 2030 P10/P50/P90 | 1,948 / 4,448 / 408,883 | 1,723 / 2,457 / 217,840 | defensible calibration | Partly resolved |
| Segment vs statewide P50 (Dec 2027 / Dec 2030) | +3.9% / +14.4% | 0.0% / 0.0% | coherent | Resolved |
| Car charger sensitivity (Dec 2027) | 1–2,985 (81-run grid) | 0–12,396 (6,561-run factorial), drivers attributed | evidence-backed stability | Unstable; documented |
| Regional "rising" classifications | 29/29 (ratio 1.17 everywhere) | 25 rising / 4 falling; ratios 0.81–1.70 | meaningful differentiation | Partly resolved |
| Duplicate matching P / R / F1 | 0.729 / 0.765 / 0.746 (301 of 348 labels automatic) | 0.960 / 0.922 / 0.940 on independent desk labels | improved, validated | Improved; labels need owner review |
| Code failures (I) | 2 failing tests | 0 | 0 | Resolved |

The previous matching figures and the new ones are not on the same labels: the old ones were scored mostly on automatic labels that share the operator rule; the new ones on 125 independent labels (old rule on the same labels: 0.657 / 0.883 / 0.753).

## B. Issue by issue

### I. Code failures (resolved)
- `test_gap_closure::test_tasks_cover_jobs`: `fetch_vahan_dashboard.tasks()` returns `(office, year, vehicle_class)` by design since `d96c765` (per-class maker jobs; its one consumer unpacks three). The test was stale. Fixed the test and added coverage of the class dimension.
- `test_planning_slice`: the slice hashed the whole `configs/source_register.csv`, so appending unrelated datasets (35 → 85 rows) invalidated it; every analytical output was byte-identical. Root-cause fix: provenance now hashes only the register rows the slice uses (`register_rows_used`); regression test added; `outputs/reports/planning_slice/{inputs.csv,summary.json}` and `docs/submission/planning_slice/summary.json` regenerated (provenance only).

### J. Reproducibility (resolved)
- Root cause: studies recorded no engine version, so staleness was invisible until a 10-minute `--check`. Every study now records `common.engine_stamp()` (config hash + engine-source hash, line endings normalised); `tests/unit/test_study_freshness.py` fails immediately on any stale study.
- Population comparison crash: candidate `node/1384981733` (Honnavar coast, 14.2797 N 74.4437 E) lies outside every Census 2011 polygon, a legitimate missing unit. `_unit_shift` now reports it as `unassigned` instead of sorting `None` with strings; the shared `DistrictLocator` was not changed (it would alter gaps and supply). Test added.
- All 11 studies rebuilt. The capacity study's norm figure (1,938) was a stale output; it now equals the engine (1,942). `test_capacity_model` had encoded the stale state (it expected the supply comparison to equal the *previous* capacity model); corrected to compare layered with layered (both 1,942 / 5,638).

### A. Forecast intervals
- **Cause.** 44 of 45 previous misses lie above P90. Monthly registrations stepped from ~20,000 to ~29,000 in March 2026; every long-horizon test F evaluation targets that period and every calibration error predates it. This is a level shift, not mis-sized width.
- **Design (fixed before comparison).** Selection period: nested rolling origins on S35 extended to 2019-01 with the S46 statewide history (same VAHAN definition; continuous at the seam, 4,885 → 4,939), targets ≤ 2024-06. Final evaluation: the exact 126 test F pairs (targets 2024-07 to 2026-09), never used for choice. Rule: lowest mean log interval score (proper scoring rule).
- **Compared:** per-horizon empirical (previous), browser conformal √h, pooled √h with 24 / 36 / all-history windows, pooled with online window choice, growth exponents h^0.75 and h^1, ACI γ 0.01/0.02.
- **Selection-period ranking (log IS):** pooled √h 24 months 3.181, online 3.192, all history 3.209 … empirical 4.014. Selected: pooled √h, 24-month window.
- **Final evaluation:** coverage 64.3% → 67.5% (block-bootstrap CI 53–83%), interval score 1.182 → 1.000, P90/P10 ratio 1.57 → 1.79, below P10 / above P90 1 / 44 → 4 / 37. By horizon h1–h12: 10/16, 12/15, 11/14, 11/13, 12/12, 9/11, 8/10, 6/9, 4/8, 2/7, 0/6, 0/5.
- **Coverage–width trade-off:** a 36-month window gives 92.1% (P90/P10 2.65); all history 96.8% (P90/P10 ≈ 5). These would "meet" 80% only by over-wide intervals and were not chosen on the final data. The conformal method's 73.0% was selected on the final pairs (selection effect).
- **By segment (final pairs, previous → new):** 2W 48→68%, hire 69→88%, e-auto 42→83%, e-rickshaw 80→89%, 3W goods 24→42%, car 40→81%, cab 39→87%, bus 36→70%, goods 79→94%, other 60→63%. Widths grow sharply for small series (hire P90/P10 18 → 346).
- **P50:** in nested tests the median-bias adjustment made P50 *less* accurate than the model point in 10 of 11 series in both periods (statewide final WAPE 14.2% raw, 18.2% pooled adjustment, 19.4% previous adjustment). P50 is now the model point.
- **Beyond 12 months:** bands and adjustments are held at their 12-month values (scenario). √k growth produced 2030 P90s of 17 million for "other" and 11 million for hire e-2W and was rejected; reported as sensitivity.
- **Limitations:** 126 evaluations from 16 overlapping origins; the 2019–2023 selection period was more volatile than 2024–2026; the model choice itself (ENS(M2+M5)) still uses origins overlapping the final targets (unchanged).

### D. "Other" segment
- 550 registrations since 2022; 396 in one pulse (Mar–May 2026); 16 of 57 months zero (ADI 1.39, CV² 6.83: intermittent/lumpy). M0 replays the pulse every spring; calibration errors from pre-pulse origins (+2.7 log) multiply a forecast that already contains it.
- Previous ×92 came from √(h/12) widening plus month-by-month summation of P90s. New: cumulative-error bands, 12-month hold. 2030 P10/P50/P90 1,948 / 4,448 / 408,883 → 1,723 / 2,457 / 217,840 (P90/P50 ×89).
- Simpler baselines: Croston-SBA MASE 8.30 vs M0 8.11 (all models 8.1–8.5): not adopted. 12-month cumulative coverage 6/13.
- Remaining width is a data limitation (one occurrence of the pulse). "Other" is a depot segment: its band enters no public requirement, and the statewide band uses statewide errors.

### E. Segment–statewide reconciliation (resolved)
- Compared on the selection period and the production backtest: none, bottom-up, top-down (trailing shares), WLS with structural variance (MinT-diagonal, variance ∝ squared trailing-12 mean).
- Statewide / segment WAPE — selection: none 0.355/0.452, BU 0.353/0.452, TD 0.355/0.402, WLS 0.346/0.448; final: none 0.142/0.193, BU 0.149/0.193, TD 0.142/0.211 (private car 0.17 → 0.31), WLS 0.145/0.190.
- WLS adopted: coherent by construction, best or near-best at both levels in both periods. Difference before → after: +3.91% → 0.00% (Dec 2027), +14.39% → 0.00% (Dec 2030). Quantiles are not additive and are not forced to be.

### G. Regional growth classification
- Cause: unit next-12 = trailing share × statewide forecast, so next-12/last-12 equals the statewide ratio in every unit.
- Observed data: all 29 units grew year on year (×1.02–2.13); local share change is significant (Welch t on monthly shares, |t| ≥ 1.96) in 11 units: gaining Ramanagara, Kolar + Chikkaballapura, Tumakuru, Mandya, Chitradurga; losing Gadag, Dharwad, Koppal, Dakshina Kannada, Bidar, Ballari + Vijayanagar.
- New trend ratio = statewide forecast growth × significant share momentum (else 1). Test B with the same factor in the unit forecast: WAPE 0.2451 → 0.2445 (not worse); unit forecasts themselves unchanged.
- Result: ratios 0.81–1.70; 25 rising / 4 falling at threshold 1.0. Car region states 15/10/4 in 3 states → 13/10/2/2/1/1 in 6 states. Threshold sweep 0.9 / 1.1 / 1.2 changes 3 / 2 / 20 units (was 29 at 1.2): the 18 in-line units still share the statewide ratio by design.
- Stability: gainers Kolar + Chikkaballapura, Mandya, Tumakuru significant at the 2025-09, 2026-03 and 2026-09 cut-offs; losers less stable.

### B. Site planner
- **Protocol:** `configs/planner_development_protocol_2026-12-10.json`, recorded before the final run. Development seeds 101–110 only; pre-registration file and 1.50 benchmark untouched; random baseline unchanged.
- **Diagnosis (development seeds):** 86–91% of hidden sites have a candidate within the recall radius; a greedy oracle reaches 2.2–3.0× random, so 1.50 is attainable. Planner recall was 0.58–0.78 for urban hidden sites but about 0.33 for non-urban ones. Cause: the binary objective counts a settlement only when it crosses the 10 km access line; hiding a 5 km block rarely does that, so the planner could not see most hidden non-urban blocks. Failure source: selection methodology (not candidate pool; evaluation design unchanged).
- **Redesign:** access gain = demand-weighted road km by which each settlement gets closer to a car-capable site, capped at the existing 10 km standard (p-median style, submodular, lazy greedy). Compared with binary 5 km and caps 15/30 km and activity/road demand priors.
- **Development (10 seeds):** binary 1.289 (CI 1.216–1.365) → access gain 1.507 (CI 1.449–1.582).
- **Final pre-registered test (stage 7):** 1.2997 → **1.4695** (bootstrap CI 1.410–1.528); seeds 1.47 / 1.54 / 1.31 / 1.59 / 1.59; beats amenity density 5/5. **Verdict FAIL** (primary condition). Like-for-like on identical supply: binary 1.284 → access gain 1.470.
- **Portfolio (efficiency, INR 50 crore):** sites 621 → 620; corridor gap closed 7,551 → 7,576 km; urban cells 340 → 350; sites within 1 km of a grade-A listing 22 → 16; under-served settlements reached 4,028 → 3,482 (efficiency now favours populous partly served places); demand-weighted access 3.93 → 3.36 km. Equity mode unchanged (4,001 settlements). Budget-perturbation Jaccard 0.91–0.92; sensitivity median Jaccard 0.89 → 0.88.
- Performance: a naive objective made the planner stage 6× slower (390 s); objective evaluation now sums only affected settlements (bit-identical), stage back to 69 s.

### H. Duplicate matching
- The previous validation was circular for any operator-aware rule: 301 of 348 decisive labels were automatic, made by the operator rule.
- New independent labels: 125 pairs, 25 per distance band (0–25 … 200–500 m), seed 20261210, owner-labelled pairs excluded, labelled from names/operators/addresses with auto labels and rule outputs hidden (`data/processed/S48_match_labels_assistant_2026-12-10.csv`; labeller: assistant; not owner-reviewed, not field-verified): 26 same, 40 different, 59 unclear.
- Rule: operator-agreeing pairs linked first; distance-only mutual nearest (100 m) vetoed when the records name different known operators.
- Stratum-weighted results: distance-only P/R/F1 0.657 / 0.883 / 0.753 (F1 CI 0.61–0.87) → attribute-aware 0.960 / 0.922 / 0.940 (F1 CI 0.86–1.00). Owner desk labels: 0.563 / 0.818 / 0.667 → 0.947 / 0.818 / 0.878.
- The same-operator radius (declared 300 m) scored identically at 100–500 m on every labelled pair; wider radii only add unlabelled merges, so 100 m was kept.
- Supply effect: OCM→BEE links 127 → 107, OSM links 23 → 18, sites 6,359 → 6,384, listed DC car chargers 1,255 → 1,320.

### C. LEV demand and capacity (unresolved; no value changed)
- Sep 2026 statewide: demand 301,052 kWh/day (private e-2W 259,092; hire 30,100; e-auto 11,861); nameplate 379,228; operational 74,270. D/N 0.79, D/O 4.05. D > nameplate in 27 of 29 units because Bengaluru Urban holds 83% of LEV nameplate (UJOY 3,914 of 5,831 rows); Mysuru D/N 4.5.
- One factor at its evidence bound (D/O): public share low 3.30; km low 2.64; kWh/km low 3.32; vehicle power 3.3 kW 1.30; availability high 3.88; 24 h 3.04; all pre-2022 retired 3.80. All bounds at once: 0.40 statewide, but 10 units still exceed 24-hour nameplate.
- BESCOM FY24: engine LEV demand alone is 2.52× all metered LT EV-tariff energy (a lower bound on public charging energy): consistent with the stated-main-location public share overstating energy, not proof.
- Untestable: public energy share (no sessions or meters), inventory completeness outside Bengaluru, multi-socket pooling (every LEV row records one connector), swap stations, owner location vs registering office.
- LEV extra-gun counts are labelled "diagnostic, not a build target" in the UI and "not a build count" in `requirements.json`; `outputs/capacity/lev_consistency_study.json` is shown in the capacity panel.

### F. Car charger requirement (documented; formula unchanged)
- Requirement = ceil(max(0, D − Q) / q_new); base Dec 2027: D 252,215, Q 235,716 kWh/day, residual 6.5% of demand → 138 energy-based chargers vs norm 1,942 (norm binds).
- Full factorial of 8 factors × 3 levels (6,561 runs): 0–12,396, P10–P90 0–2,762, 45% of runs need none. Evidence-backed factors only (service standard and hours at base): 0–7,808, P10–P90 0–2,539.
- One at a time (low → high): kWh/km 138 → 1,654; availability 1,227 → 49; km/day 0 → 767; service standard 700 → 0; public share 0 → 675; fleet P10–P90 0 → 333; hours 314 → 138; vehicle power 138 → 0.
- Total-effect variance shares: vehicle power 0.30, kWh/km 0.28, service standard 0.24, km/day 0.21, availability 0.18, public share 0.14, fleet 0.05, hours 0.002. Demand-side and capacity-side factors contribute comparably; interactions are large (total ≫ first order).
- Decision: the formula is arithmetically sound but its point value is not decision-grade; report the distribution and drivers beside the norm requirement (`outputs/capacity/car_requirement_study.json`). Not changed because no evidence narrows the dominant factors.

## C. Regression report

Commands (repository root, `PYTHONPATH=src`, `.venv` Python 3.14):

| Batch | Result |
|---|---|
| `tests/unit` except integration | 330 passed, 2 failed, 14 errors (all failures/errors environmental, below) |
| `tests/unit/test_prediction_integration.py` (full rebuild + headless render) | 22 passed |
| `tests/maps`, `tests/validation` | 51 passed, 15 errors (all: missing `data/interim/S13_ocm_karnataka_poi_flat.csv`) |
| `node tests/js/parity.mjs` | 90/90 PASS |
| `node scripts/qa_scenario_workspace.mjs` | 33/33 configurations, 249/249 checks, 16/16 phase tests, 0 console errors |
| `python scripts/build_site.py` + `node scripts/qa_site.mjs` | 57/57 (file://, HTTP, unregistered domain) |
| `--check` gates (14 original) | 13 byte-identical: pipeline (18 outputs), dynamic_bundle, capacity, demand, supply and population comparisons, timing study, archive, demand / planning-grid / timing evidence, K-GIS screen, site. **1 differs:** `build_supply_evidence` (`data/processed/S48_summary.json`) |
| `--check` gates (5 new studies) | all unchanged |

Environment failures (not code): `data/metadata/` and the S13 OCM raw/interim files are absent locally, so `test_gap_analysis.py` (8 errors), `test_day4_modules.py` (6 errors), `test_web_export.py` (2 failures) and `tests/maps/test_karnataka_charging_map.py` (15 errors) cannot run.

Tests changed to the new design (not weakened): `test_gap_closure` (3-tuple interface), `test_dynamic_engine` (interval honesty no longer asserts a pass; new band-ordering test), `test_demand_evidence` (previous-engine reproduction now uses the previous interval method; requirement bounded because listed supply changed), `test_capacity_model` (layered vs layered), `qa_scenario_workspace.mjs` C14 (detour option 1.4 no longer exists since S56; uses 1.51). New: `test_model_repair.py` (11), `test_study_freshness.py` (2), planning-slice and population regression tests.

**Pending owner decision:** `data/processed/S48_summary.json` embeds engine supply statistics, which the matching change moved (OCM links 127 → 107, grades A/B/C 145/5,919/295 → 121/5,940/323; BEE–OCM rating agreement on linked pairs rose: DC 91.3% → 92.7%, AC 63.2% → 70.0%). Rebuilding it (`python -m evinfra.analysis.build_supply_evidence --force`) overwrites a file in `data/processed/` and was not run without permission. No study reads the changed fields.

Totals across all Python batches: 403 passed, 2 failed, 29 errors; all 31 are the missing S13 / `data/metadata` files (handoff baseline: 386 passed, 4 failed, 29 errors).

Unchanged outputs verified: `data_audit.json` differs only in the config hash; supply changes are entirely the matching veto; Python/browser parity holds at defaults and for previous-method switches checked in QA.

## D. Changed files and remaining limitations

Code: `src/evinfra/prediction/{forecast,planner,supply,requirements,ingest,common,dynamic_bundle,population_comparison}.py`; `src/evinfra/analysis/build_supply_evidence.py` (operator evidence moved to `supply.py`); `src/evinfra/scoring/build_karnataka_planning_slice.py`; `src/engine/engine-core.js`; `src/modules/scenario-workspace.js`; studies stamped. New modules: `forecast_method_study.py`, `planner_method_study.py`, `matching_study.py`, `lev_consistency_study.py`, `car_requirement_study.py`.
Config: `configs/prediction_engine.json` (forecast.interval, forecast.reconciliation, region_states.trend_method, planner.coverage.settlement_objective, supply.match_rule); new `configs/planner_development_protocol_2026-12-10.json`.
Data: new `data/processed/S48_match_labels_assistant_2026-12-10.csv` (`data/metadata/` is absent locally, so its manifest/checksum entries could not be added).
Outputs rebuilt: `outputs/prediction/*`, `outputs/dynamic/engine_bundle.json`, all studies, `outputs/reports/planning_slice/`, `dist/`. New: `outputs/forecast/`, `outputs/planner/`, `outputs/supply/matching_validation_study.json`, `outputs/capacity/{lev_consistency_study,car_requirement_study}.json`.
Docs: doc-number markers, `MODEL_AND_METHODOLOGY.md` §12, `PARAMETER_REGISTER.md` addendum, `reports/OUTSTANDING_SHORTCOMINGS.md`.

- Resolved: I, J, E.
- Improved but not meeting target: A (67.5% vs 80%), B (1.47 vs 1.50), H (validated on assistant labels pending owner review).
- Partly resolved: D, G.
- Unresolved model weaknesses: C (LEV contradiction), F (requirement instability).
- Data limits: no metered or session energy, no operating status, no deregistrations, no field-verified matches, Bengaluru-only survey.
