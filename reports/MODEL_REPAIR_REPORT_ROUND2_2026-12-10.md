# Model repair, round 2 (10 December 2026)

Follow-up to `reports/MODEL_REPAIR_REPORT_2026-12-10.md`. Baselines are the round-1 engine. Nothing committed. Previous methods remain selectable.

## Scorecard

| Issue | design-doc baseline | Round 2 | Status |
|---|---|---|---|
| 1 Forecast intervals | test F 67.5% (85/126), interval score 1.000, P90/P10 1.79, misses 4 below / 37 above | 67.5%, interval score **0.731**, P90/P10 **1.60**, misses 13 / 28 (`online_meta`) | Sharper, better-calibrated bands; 80% not met |
| 2 Site planner | pre-registered 1.4695 | unchanged method; **confirmatory seeds 201–220: 1.435 (CI 1.390–1.484)** | Below 1.50; not resolvable without giving up equity |
| 3 LEV demand/capacity | D/N > 1 in 27 of 29 units, classified as shortages | Explained within evidence bounds; 27 units flagged "listed inventory cannot carry demand" | Physically consistent treatment; true demand unresolved |
| 4 Regional classification | hard \|t\|≥1.96; 18 units tied at statewide ratio | empirical-Bayes shrinkage; 28 distinct ratios 0.90–1.61; gradual threshold response | Improved; near-term signal only |
| 5 Other-segment 2030 P10/P50/P90 | 1,723 / 2,457 / 217,840 | **807 / 1,471 / 7,640** | Corrected (bulk-event model) |
| 6 Car requirement Dec 2027 | 138 (statewide net), 45% of factorial runs need 0 | **412 (sum of unit shortfalls), factorial P10–P90 7–2,892, 3.7% need 0** | More defensible; reported as range |

## 1. Forecast intervals
- Root cause unchanged: a March 2026 level shift after every calibration error. Window choice trades over-wide (all history) vs over-confident (24 months).
- Tested: volatility-normalised (studentised) errors with 12/24-month volatility windows, exponentially weighted errors (half-lives 6–36), and the round-1 24-month window.
- The studentised method scored best on the final set but last on the selection period, so it was **not** adopted on final-set evidence. Adopted instead: a pre-specified online rule (`forecast.interval.method = online_meta`) that, at each origin, picks the candidate with the lowest mean interval score on already-resolved evaluations.
- Results:
  - Selection period: interval score 3.192 vs 3.181 for the round-1 method (a tie).
  - Final 126 pairs: coverage unchanged at 67.5%, interval score 1.000 → 0.731, P90/P10 1.79 → 1.60.
  - Statewide 2030 band: 2.43–3.50 M (was 2.39–3.71 M).
- Disclosure: the candidate list was formed after seeing component results (forking-paths risk).
- Per segment the effect is mixed: car_private coverage 81% → 72% with narrower bands; three-wheeler goods 42% → 51%.
- Fixed a related bug: `engine_summary` computed next-12 P10/P90 by summing monthly quantiles. It now uses the cumulative band: 254k / 334k / 476k → 281k / 334k / 473k.

## 2. Site planner
- Protocol registered before any experiment: `configs/planner_development_protocol_round2_2026-12-10.json`. Development seeds 101–110; new confirmatory seeds 201–220; equity guard requiring at least as many under-served settlements reached as round 1 (3,482).
- Development ratio / under-served settlements reached (guard ≥ 3,482):

| Variant | Dev ratio | Settlements reached |
|---|---|---|
| Linear access, round 1 | 1.507 | 3,482 |
| Distance decay 3 km | 1.489 | 3,176 ✗ |
| Distance decay 5 km | 1.501 | 3,258 ✗ |
| Car-weighted demand | **1.526** | 3,361 ✗ |
| Access + binary equity term | 1.430 | 3,869 |
| Car-weighted + 10% equity share (smallest meeting the guard) | 1.517 | 3,494 |

- The last variant is within the pre-declared 0.01 tie band of round 1, so the simpler round-1 method was kept, as the rule required.
- Confirmatory holdout (never used before): **1.435, CI 1.390–1.484**; 6 of 20 seeds at or above 1.5.
- Conclusion: the 1.50 bar rewards resemblance to where operators built. Every variant that raises the ratio moves sites away from under-served places. The variant numbers come from a scratch prototype (monkey-patched planner), not engine code; only the selected method is in the engine.

## 3. LEV demand and capacity
- Metered lower bound: scaling public shares so engine public demand in BESCOM FY24 equals metered LT EV-tariff energy (× 0.276) gives statewide D/N 0.22, and only **2 units** have demand above 24-hour nameplate (27 at the survey's stated-main-location value).
- So the contradiction is explained within the evidence: mostly by reading "main charging location" as an energy share, plus local inventory gaps. Which bound is right cannot be tested without session or metered data.
- Every LEV row records one connector, so multi-socket pooling is untestable.
- Engine change (`region_states.thresholds.inventory_check`; browser control `states.inventoryCheck`): a unit whose demand exceeds the 24-hour nameplate of every listed charger gets "Unknown (listed inventory cannot carry demand)" and leaves the pressure comparison. 27 LEV units are flagged; car states are unchanged.
- Implied unlisted LEV supply: at least 73,876 kWh/day across units.
- No demand or capacity value was changed.

## 4. Regional classification
- Empirical-Bayes shrinkage of log share momentum toward "in line with the state" (`region_states.trend_method = local_eb`).
- Test B, monthly h=12 / next-12-month totals: statewide_inherited 0.2451 / **0.1256**; local_significant 0.2445 / 0.1323; local_eb **0.2441** / 0.1290.
- Persistence of the momentum ranking (Spearman): 0.63 over 6 months, 0.08 over 12. The signal is real but near-term.
- Classes at 2026-09: 6 gaining / 17 in line / 6 losing share.
- Rising counts at thresholds 0.9 / 1.0 / 1.1 / 1.15 / 1.2 / 1.3: 28 / 25 / 18 / 14 / 12 / 5. Inherited method: 29 rising at 1.15, 0 at 1.2.
- All 29 units grew year on year (×1.02–2.13), so absolute "rising" is true almost everywhere. Output: `outputs/region/regional_trend_study.json`.

## 5. Other segment
- The burst is 371 ADAPTED VEHICLE registrations at KA11, Mar–May 2026: a single-office batch, likely institutional (cause unconfirmed). ADAPTED VEHICLE is 492 of the segment's 550 registrations.
- New model (`forecast.bulk_events = compound_poisson`, applied only to series classed intermittent, ADI > 1.32):
  - baseline forecast on the event-adjusted series;
  - events as a Poisson process, Jeffreys rate posterior, negative-binomial counts × mean size.
- 2030 P10/P50/P90: 1,723 / 2,457 / 217,840 → 807 / 1,471 / 7,640.
- One event cannot validate the recurrence rate (stated in the output).

## 6. Car requirement
- Statewide netting let spare capacity in one unit offset shortfalls in another.
- New headline (`energy.requirement_aggregation = unit_sum`): Dec 2027 base **412** (6 units short) vs 138 netted. The norm still binds at 1,942; 2030 is energy-bound at 5,648. Both figures are shown in the UI.
- Factorial, 6,561 runs:

| | P10 | P50 | P90 | Runs needing 0 |
|---|---|---|---|---|
| Unit sum, all factors | 7 | 429 | 2,892 | 3.7% |
| Unit sum, evidence-backed factors only | 12 | 430 | 2,575 | 1.1% |
| Statewide net, all factors | 0 | 161 | 2,856 | 44.7% |

- Total-effect variance shares: vehicle power 0.30, kWh/km 0.26, service standard 0.24, km/day 0.20, availability 0.17, public share 0.13.
- Limitation: unit fleets exclude pre-2012 statewide stock not attributable to offices, so the unit sum can sit slightly below the net figure in high scenarios.

## Validation
- Python/browser parity: **94/94**, including 4 new unit-sum checks.
- Workspace browser QA: 33/33 configurations, 249/249 checks.
- Site QA: 57/57.
- `pipeline --force` rebuilt (≈151 s); bundle `--check` byte-identical after the summary fix.
- All 12 studies rebuilt from the final engine.
- New tests: `tests/unit/test_model_repair_round2.py` (11, all passing).
- Python tests (final): `tests/unit` excluding integration 341 passed, 2 failed, 14 errors; integration 22 passed; maps and validation 51 passed, 15 errors. All 2 failures and 29 errors come from the missing S13 Open Charge Map files and `data/metadata/` (environment, unchanged since the original baseline). `test_demand_evidence` was updated so its previous-engine reproduction also switches `cap.aggregation` back to `state`.
- `--check` reproducibility: 19 of 20 gates byte-identical (engine 18 outputs, bundle, site, 12 studies, 4 evidence builders). `build_supply_evidence` differs in `data/processed/S48_summary.json` and `S48_site_lifecycle.csv` because of the round-1 matching change; rebuilding them overwrites `data/processed/` files and waits for the owner's approval.
- Study freshness gate: all 12 studies built from the current engine.

## Changed files (round 2)
- `src/evinfra/prediction/{forecast,requirements,pipeline}.py`
- Docs: `MODEL_AND_METHODOLOGY.md` §13, `PARAMETER_REGISTER.md` round-2 addendum, `reports/OUTSTANDING_SHORTCOMINGS.md`
- `src/engine/engine-core.js`
- `src/modules/scenario-workspace.js`
- `tests/js/parity.mjs`
- `configs/prediction_engine.json`
- New: `configs/planner_development_protocol_round2_2026-12-10.json`
- Studies: `forecast_method_study`, `lev_consistency_study`, `car_requirement_study`, `planner_method_study`, new `regional_trend_study`
- Tests: `test_model_repair.py`, new `test_model_repair_round2.py`, `test_study_freshness.py`, `test_demand_evidence.py`
- Doc-number markers
- Rebuilt: `outputs/`, `dist/`

## Follow-up: Equity Priority control (10 December 2026)

**What it does.** The slider (`plan.equity`, 0–100%; config `planner.coverage.equity_priority`, default 0) sets the share of the settlement weight that the efficiency planner moves from demand-weighted access gained to reaching under-served settlements (beyond the 10 km access standard). Changing it reruns the planner: ranking, map and KPIs. The holdout ratio cannot be recomputed in the browser, so it is precomputed at 0/25/50/75/100% (`outputs/planner/planner_method_study.json` → `equity_sweep`) and shown for the nearest level. **1.35 is a provisional benchmark, displayed and never optimised for.**

**Results.** Full budget INR 50 crore, pure planner; holdout on the pre-registered seeds 1–5.

| Equity | Holdout ratio (95% CI) | Sites | Under-served settlements | People in them | Corridor gap closed | Urban cells | Public cost (₹ lakh) |
|---|---|---|---|---|---|---|---|
| 0% (engine default = previous) | 1.470 (1.36–1.58) | 620 | 3,482 | 7.69 M | 42.3% (7,576 km) | 350 | 4,996.5 |
| 25% | 1.490 (1.38–1.62) | 621 | 3,703 | 8.07 M | 42.4% (7,587 km) | 347 | 4,997.9 |
| 50% | 1.443 (1.34–1.55) | 621 | 3,869 | 8.38 M | 42.4% (7,598 km) | 343 | 4,997.9 |
| 75% | 1.410 (1.33–1.48) | 621 | 3,970 | 8.50 M | 42.3% (7,577 km) | 342 | 4,993.5 |
| 100% (= original binary planner) | 1.284 (1.18–1.39) | 621 | 4,028 | 8.58 M | 42.2% (7,551 km) | 340 | 4,993.5 |

- Up to 75% the holdout ratio stays above the provisional 1.35 (point estimate) while under-served reach rises by up to 14%; at 100% it falls to 1.28.
- 25% scoring slightly above 0% is within noise.

**Consistency.** Python and browser produce identical site sets, objectives and settlements at all five levels. Parity now has 100 checks, including 50% and 100%. At 0% every engine output is unchanged (objective 1.17531, 620 sites, holdout 1.4695).

**Tests.**
- `tests/unit/test_model_repair_round2.py::EquityPriorityTests` (0% = access only, 100% = coverage only, 50% split).
- Browser QA: configurations C33/C34 and a phase test that the holdout note follows the slider and settlements rise; 35/35 configurations, 263/263 checks, 17/17 phase tests.

**Not validated.**
- The holdout figures use the pre-registered seeds 1–5, which have been looked at before; no level was checked on fresh seeds except 0% and 50% in the 5-seed quick sample (301–305: 1.405 and 1.391).
- Intermediate slider values (e.g. 40%) show the nearest precomputed holdout ratio, not their own.
- "People" are WorldPop estimates for settlements beyond the access standard that the portfolio reaches.
- The default stays 0%: choosing a different default is a policy decision for the owner.
