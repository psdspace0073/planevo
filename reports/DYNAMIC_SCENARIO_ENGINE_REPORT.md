# Dynamic prediction and geospatial scenario engine: implementation and verification report

Karnataka pilot · 6 Dec 2026 · Scope: turn the existing prediction engine into a five-phase, parameter-driven, live-recalculating planning tool with the map as its primary output, audited against `PARAMETER_REGISTER.md` (82 entries) and verified in a real browser.

## 1. Summary

| Item | Result | Evidence |
|---|---|---|
| Browser engine reproduces the Python engine at the baseline | **61 / 61 checks pass** (gaps G1–G3, statewide D, C and n at 2027-12 and 2030-12, all 29 units' D, C, D/C, region states, capacity gaps, shortage and decision dates, PM E-DRIVE costs, both planner portfolios site-for-site, the intervention ladder, model properties) | `node tests/js/parity.mjs` → `outputs/dynamic/parity_report.json` |
| Recalculation speed | cold 0.25 s for all 14 stages; budget change 16 ms (planner only); lead time 1 ms; adoption 25 ms; spacing 113 ms; evidence grade 310 ms (the full rerun was 191 s) | parity report `incremental` |
| Browser QA | **24 / 24** configurations, **172 / 172** checks; all 53 parameters exercised; 14 / 14 phase-navigation and persistence tests; map colours equal model outputs for 30 / 30 districts in every configuration; 0 console errors from the new code | `outputs/dynamic/qa/qa_report.json` and screenshots |
| Register coverage | 43 controls (all exercised in QA), 15 recalculated outputs, 10 read-only, 14 blocked (shown as unavailable, never simulated) | Register coverage tab; `src/engine/register-coverage.js` |
| Forecast intervals (A8) | Conformal method raises test F coverage from 64.3% to 73.0% and cuts the Winkler score from 1.026 to 0.717; still below the 75–85% acceptance target, so it is offered as a challenger, not promoted | `engine_bundle.json → interval_study` |
| Planner validation | Pre-registered spatial holdout still **FAIL** (planner ÷ random 1.26, CI 1.19–1.33; pass ≥ 1.50); reported, not tuned | `outputs/prediction/planner_backtest.json` |

Every number in the interface is computed by the engine from the bundle and the current parameters; nothing on the map is drawn independently of the model.

## 2. Architecture: four connected components

```
A. Parameter control panel (5 phases, 53 parameters)    src/modules/scenario-workspace.js
        │ setParam → debounced recalculation, change log, snapshots, scenarios (localStorage)
B. Calculation engine (cached dependency graph)          src/engine/engine-core.js
        │ 14 nodes; a node recomputes only if its parameters or an upstream version changed
C. Geospatial output (engine outputs only)              unit metrics, gap samples/cells, settlements, sites, portfolio, diff; GeoJSON export
D. Map renderer (canvas, no tiles, no packages)          src/modules/scenario-map.js
```

State the browser cannot compute cheaply (site reconciliation, road sampling, urban cells, candidate premises, forecasts and backtests) is exported once by `PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle`, which reruns the existing stages 0–3 and candidate generation in memory and writes `outputs/dynamic/engine_bundle.json` (5.0 MB, compact JSON, full-precision coordinates so parity is exact). Nothing in `outputs/prediction/` is read or written by the bundle builder.

| Node | Mirrors (Python) | Depends on | Typical recompute |
|---|---|---|---|
| supply | stage 1 filter + map edits | phase-1 controls | 5–20 ms |
| corridorGap | `gaps.corridor_gaps`, `gap_segments` | supply, spacing | ~100 ms |
| urbanGap | `gaps.urban_gap` | supply, k, R | ~5 ms |
| carDist / access | `gaps.nearest_distances`, thresholds | supply / threshold, detour | ~150 ms / 2 ms |
| fleet | forecast paths × adoption, quantile, interval, retirement, agency additions | phase-2 controls | ~10 ms |
| factors | `segment_demand_kwh`, `with_home_blocked` | phase-2 energy controls | <1 ms |
| statewide | `requirement_alloc`, norm requirement | supply, fleet, factors, gaps | ~10 ms |
| units | unit capacity scenarios, capacity gap, region states | supply, fleet, factors | ~15 ms |
| shortage | shortage and decision dates | units, fleet, lead times | ~1 ms |
| costs | `costing.site_cost` | technology, GST, upstream, funding | <1 ms |
| demandUnits / coverage | `planner.demand_units`, `coverage_sets` | gaps, access, fleet | ~5 ms / ~70 ms |
| planner | lazy greedy, Category A cap, intervention ladder (`decision.intervention_portfolio`) | coverage, costs, units, phase-4/5 controls | 10–40 ms |

Engine outputs are treated as immutable: one bug found during testing (the shortage node wrote into cached unit rows, which silently changed the stored baseline used for diffs) was fixed by returning new rows.

## 3. Five-phase grouping

The register's §6 proposed grouping (evidence → demand → gaps → sites → cost) put costs after site selection, but the planner consumes costs. The implemented grouping follows the calculation order instead, so that **no node reads a parameter from a later phase** (a parity check enforces this; it caught one violation during development: the supply node declared the phase-3 charger technology as an input).

| Phase | Question | Parameters (count) |
|---|---|---|
| 1 Evidence & supply | Which listed chargers count; what changed on the ground? | grades, restricted access, class kW, agency-reported working share, map edits (remove / upgrade / commission) (5) |
| 2 Demand & adoption | How many EVs, which kind, by when; how much public energy? | adoption, forecast quantile, interval method, horizon, state-assessment point, segments, km/day, kWh/km, public share, home charging, retirement, agency fleet additions (12) |
| 3 Capacity, norms & need | What can listed chargers deliver; where are norms unmet; when does each unit run short? | capacity scenario, u, H, a, compatibility, charger technology, spacing, both sides, urban k and R, access threshold, detour, four region-state thresholds (16) |
| 4 Costs, funding & grid | What does a site cost, who pays, where is the grid a constraint? | GST, ESCOM upstream estimate, other funding, fuel-station category override, substation distance, ESCOM-constrained units (6) |
| 5 Sites, budget & delivery | What does the budget buy; when must each unit decide? | budget, objective, three family weights, unit floor, Category A cap, premise types, locks / exclusions, verification share and cost, redundancy share, lead time, ESCOM grid delay (14) |

Phase behaviour (all verified in the browser, §6): each phase keeps its selections; Back / Next and the stepper move freely; returning never clears later phases; "Save snapshot & next" stores a versioned snapshot of the phase (not a lock); a phase edited after its snapshot shows "vN edited" and offers "Restore vN"; every change recalculates the affected downstream nodes and the change log lists the stages recomputed, the stages reused and the outputs that moved.

## 4. Parameter register audit (82 entries)

Full table with the current value of every control: the **Register coverage** tab (`src/engine/register-coverage.js`).

| Kind | Count | IDs |
|---|---|---|
| Control (officer-editable) | 43 | A3 A4 A6 A7 A8 A9 A10 A11 A12 A17 B1 B3 B4 B5 B6 B7 B10 B11 B12 C1 C2 C4 C5 C8 D2 D4 D5 D6 E1 E3 E4 E5 E6 E7 F1 F2 F3 F4 F7 F10 G1 G5 H8 |
| Output (recalculated and displayed) | 15 | A1 A13 A16 A19 B9 C9 D1 D3 D7 E8 F6 H1 H2 H3 H4 |
| Read-only (static engine output) | 10 | A18 B2 B13 C3 C6 C7 F5 F9 H6 H9 |
| Blocked (no data or agreement) | 14 | A2 A5 A14 A15 B8 B14 C10 E2 F8 G2 G3 G4 H5 H7 |

Parameters controlled by other authorities are entered as **agency inputs** and labelled so: ESCOM / CPO working share (B5/B11), transport-department or operator fleet additions (A17), ESCOM upstream estimate (F2), ESCOM grid-constrained units (E3), ESCOM connection delay (G5).

**Parameters marked \*** (no independent geographic representation; their effect is incorporated cumulatively into demand, capacity, requirement and portfolio outputs and the unit colours): B7 class kW, B5/B11 working share, A8 interval method, A4 segments, A9, A10, A11, A12, A3 retirement, B10 utilisation, B12 hours, B11 availability, B6 compatibility, C4 both-sides count, F3 GST, F2 upstream, F7 other funding, E7 Category A cap, F10 verification share and cost.

**Data fetched in this task: none.** The fetchable items in the register were examined and not acquired: A2 / A3 / A5 (VAHAN and Parivahan dashboard exports are manual, CAPTCHA-gated pulls), C3 (Census 2011 village population is downloadable, but joining it to 26,512 OSM settlements needs a validated name and location crosswalk; an unvalidated fuzzy join would put fabricated precision into the planner weights), A10 (OEM efficiency needs the maker mix, A5), S13 raw OCM (the engine reads the processed export; the raw file absent from this checkout also breaks 4 existing tests, unchanged by this work). No synthetic data were generated.

## 5. Model selection and validation by parameter group

Method choices were re-examined against the evidence held; measured accuracy, estimated performance and unvalidated outputs are kept separate.

| Group | Approach kept | Why (evidence) | Alternatives tested or rejected | Status |
|---|---|---|---|---|
| Registration forecast (A6) | HYBRID: ENS(M2 damped Holt-Winters + M5 linear), selected by rolling-origin MASE | MASE 0.635 vs seasonal naive 1.065; WAPE 14.2%; test A passes | M0, M1, M3, M4 (logistic MASE 1.945) all worse; ML rejected (57 months, no exogenous labels) | **Measured** (13 origins × 12 h) |
| Forecast horizon reliability | Validated to 12 months; beyond is `scenario_unvalidated` | MASE rises with horizon: 0.45 (h1) → 1.15 (h12); worse than naive beyond h = 10 | none | **Measured**; long-horizon weakness disclosed on every KPI tag |
| Intervals (A8 / H8) | Empirical (engine default) **plus** conformal pooled √h option | Test F protocol, 126 evaluations: empirical 64.3% / Winkler 1.026; conformal per-horizon 73.8% / 0.998; **conformal pooled √h 73.0% / 0.717 (chosen)**; pooled centre 73.8% / 0.741 | Adaptive conformal (ACI, γ 0.005 / 0.01): 72.2% / 71.4%, worse; tuning the nominal level against the test set rejected | **Measured**; register target 75–85% **not met**; misses cluster at h 10–12 (2026 acceleration). Champion stays empirical (H9 rule: promote only within target) |
| Unit allocation (A19) | Trailing 12-month share × statewide | Test B WAPE 24.5% vs per-unit naive 32.1% | per-unit seasonal naive | **Measured** (registering office ≠ place of use) |
| Energy demand D, capacity C (A9–A13, B6–B12) | RULE-BASED (Design doc eq. 1–2) | No delivered-energy, session or survey data: nothing to calibrate or learn from | ML / Monte Carlo: no labels; ranges exposed as controls instead | **Unvalidated** (assumption-driven; u alone moves n from 2,948 to 17,133) |
| Requirement, states, shortage, decision dates (D1–D5) | RULE-BASED (norms, Table 4, eq. 4) | Must stay auditable; parity with Python verified | none justified | **Derived / unvalidated** against outcomes |
| Site selection (E1–E8) | Budgeted maximum coverage, lazy greedy (≥ ½(1 − 1/e) bound) | Beats all five rule baselines; stress test D Jaccard 0.76–0.99; budget ±10% Jaccard 0.90 / 0.91; objective monotone over an 8-point budget sweep | ML ranking rejected: the spatial holdout fails (1.26 vs 1.50) and no siting outcomes exist | **Measured FAIL** on holdout; reported as run |
| Costs (F1–F7) | RULE-BASED (S34, BEE Oct 2025) | Notified benchmarks; parity verified | none | **Derived** (benchmarks, not quotes) |

Model properties verified in `tests/js/parity.mjs`: deterministic (cold-cache rerun identical); requirement strictly increasing in adoption (0.6 → 1.6: 5,886 → 7,406) and decreasing in utilisation (0.02 → 0.20: 17,133 → 1,175); adoption × utilisation interaction +912 chargers (the effects are multiplicative, not additive).

## 6. Browser testing (headless Chrome 158 via the DevTools protocol)

`node scripts/qa_scenario_workspace.mjs` drives the real interface: selects, sliders, number inputs, toggles and checkboxes through DOM events; map selections through real mouse events on the canvas; then audits the result.

Per configuration it checks: (1) recalculation happened; (2) the expected direction of change against the baseline; (3) every KPI card equals the engine output; (4) **map audit**: with point layers off, the rendered fill of each of the 30 district polygons is sampled and compared with the colour the metric assigns from the engine output, and the legend title must match; (5) the number of drawn portfolio markers equals the portfolio size; (6) the map changed; (7) no console errors.

| ID | Configuration | Result | Checks | Last change: stages recomputed / time | Car requirement | Sites | Public ₹ lakh | Critical units | Map audit |
|---|---|---|---|---|---|---|---|---|---|
| C01 | Baseline (engine defaults) | PASS | 8 | — | 6,494 | 381 | 4,989 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C02 | EV adoption ×1.4 | PASS | 9 | 6 / 27 ms | 7,102 | 381 | 4,989 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C03 | Low adoption ×0.6, P10 path, conformal intervals | PASS | 8 | 6 / 22 ms | 5,471 | 381 | 4,989 | 9 | 30 match, 0 mismatch, 0 not sampled |
| C04 | Horizon 2030-12, states assessed at horizon | PASS | 7 | 3 / 20 ms | 11,400 | 381 | 4,991 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C05 | Two-wheeler and e-auto excluded; high km, kWh/km and public share | PASS | 7 | 5 / 15 ms | 15,402 | 380 | 4,999 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C06 | Home charging blocked +0.3; 5% annual retirement | PASS | 7 | 6 / 18 ms | 8,968 | 379 | 4,991 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C07 | Agency-reported fleet: +5,000 cabs in Bengaluru Urban from 2027-03 | PASS | 7 | 6 / 28 ms | 9,087 | 381 | 4,989 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C08 | Grade A listings only, restricted sites counted | PASS | 8 | 11 / 463 ms | 6,938 | 403 | 4,988 | 10 | 30 match, 0 mismatch, 0 not sampled |
| C09 | High charger kW; agency-reported working share 0.5 | PASS | 6 | 4 / 16 ms | 9,361 | 381 | 4,991 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C10 | Map edits: remove 2 sites, upgrade 1, commission 1 candidate (Mysuru) | PASS | 5 | 11 / 234 ms | 6,493 | 382 | 4,993 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C11 | LOW capacity, utilisation 2%, 12 h, low availability, high compatibility | PASS | 7 | 4 / 17 ms | 36,006 | 381 | 4,991 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C12 | New car chargers at 240 kW | PASS | 8 | 5 / 13 ms | 1,938 | 242 | 4,988 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C13 | 15 km spacing both sides; urban threshold 3 amenities, 5 km anchor | PASS | 8 | 5 / 63 ms | 6,494 | 384 | 4,993 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C14 | Access threshold 20 km, detour 1.4 | PASS | 6 | 4 / 74 ms | 6,494 | 379 | 4,989 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C15 | Region-state thresholds: quantile 0.75, short ratio 2, rising 1.2, min 1,000 | PASS | 6 | 3 / 13 ms | 6,494 | 381 | 4,992 | 5 | 30 match, 0 mismatch, 0 not sampled |
| C16 | GST 18%, ESCOM upstream ₹30 lakh, other funding ₹2 lakh, untagged fuel = cat. B | PASS | 7 | 1 / 7 ms | 6,494 | 182 | 4,997 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C17 | Substation within 5 km; Bengaluru Urban and Mysuru grid-constrained | PASS | 5 | 1 / 12 ms | 6,494 | 378 | 4,996 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C18a | Budget at minimum (₹0) | PASS | 8 | 1 / 2 ms | 6,494 | 0 | 0 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C18b | Budget at maximum (₹15,000 lakh) | PASS | 8 | 1 / 20 ms | 6,494 | 950 | 12,857 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C19 | Equity objective, corridor ×3, urban ×0, settlements ×2, floor 2 per unit | PASS | 7 | 1 / 17 ms | 6,494 | 384 | 4,997 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C20 | Cat. A cap 5%; fuel and government only; 2 locked, 2 excluded | PASS | 6 | 1 / 39 ms | 6,494 | 383 | 4,998 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C21 | Verification share 1% at ₹0.50 lakh/site; redundancy share 2% | PASS | 9 | 1 / 21 ms | 6,494 | 379 | 4,996 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C22 | Lead time 24 months + 6-month ESCOM grid delay | PASS | 7 | 1 / 1 ms | 6,494 | 381 | 4,989 | 14 | 30 match, 0 mismatch, 0 not sampled |
| C23 | Combined stress: adoption 1.3, utilisation 3%, 25 km spacing, ₹10,000 lakh, equity | PASS | 8 | 3 / 69 ms | 11,982 | 742 | 9,995 | 14 | 30 match, 0 mismatch, 0 not sampled |

Readings of the table: adoption and horizon move the energy requirement (5,471–11,400) but not the site count, because the portfolio is budget-bound; charger technology (240 kW) cuts the requirement to the norm floor (1,938) and, through the higher EVSE and upstream cost, the portfolio to 242 sites; costs and grid constraints (C16, C17) leave the requirement untouched and act only through the planner (1 stage recomputed); lead time (C22) recomputes one stage in about 1 ms. Every configuration also passed: recalculation, expected direction of change, KPI panel = engine, portfolio markers = portfolio size, map redrawn, no console errors.

Phase navigation and persistence (14 / 14 pass): forward through all phases; Back; later-phase values (budget 8000, GST 18%, lead 18) retained after editing phase 1; the phase-1 edit recomputed supply → gaps → requirements → units → planner and moved the outputs; the phase-5 control still shows 8000; "v1 edited" badge; restore snapshot; save two scenarios; compare against a saved scenario (KPI deltas and dropped-site markers); load a scenario; selections, phase, scenarios and history survive a page reload.

UI audit: tooltips on planned sites (rank, role, category, cost, reason, grid band); site / candidate / listed-charger / unit detail panels with their actions; zoom buttons and wheel zoom; all six tabs; the live sensitivity sweep; GeoJSON export (portfolio points + 30 district polygons with unit metrics); every control has an accessible name; no overflow in the side panels; layouts at 1280, 1024, 800 and 390 px without horizontal page overflow.

Screenshots: `outputs/dynamic/qa/` (`00_full_page.png`, `C01`–`C23` per configuration, `F1`–`F5` phase panels, `T_*` tabs, `U1_tooltip.png`, `R_*` responsive, `P1_compare_saved_scenarios.png`).

## 7. Issues found and fixed during the loop

| # | Issue | Found by | Fix |
|---|---|---|---|
| 1 | `dc_car` was both a site flag and a charger class: the decoder read the charger count as the flag (694 vs 727 DC sites, G1 gap +0.4%) | parity | flag columns renamed `is_car_capable` / `is_dc_car` |
| 2 | Cumulative fleet ending in .5 rounded up (Python rounds half-to-even): requirement off by 2 | parity | Python-compatible `rnd` |
| 3 | Shortage node mutated cached unit rows, corrupting the stored baseline used for diffs | design review | new row objects per run |
| 4 | Adoption change recomputed candidate coverage (only weights change) | timing trace | coverage keyed on gap sets: 87 → 25 ms |
| 5 | Supply node declared the phase-3 technology as input (needless recompute, phase-order violation) | phase-order check | dependency removed |
| 6 | A stray "null" in the phase panel; misleading "0 of 14 recomputed" first status | screenshot review | filtered children; explicit engine-ready status |
| 7 | Legend overlapped northern districts; map cramped in the 1,300 px container | screenshot review | legend below the map; workspace uses the full viewport width |
| 8 | Corridor gaps (red) and urban cells (orange) unreadable on red choropleths | screenshot review | near-black and teal |
| 9 | Native `confirm()` moved focus to the top of the page | QA | inline two-click confirmation (single click verified safe) |
| 10 | Adoption 1.25 shown as "1" in the change log | QA history tab | decimals follow the control step |
| 11 | Raising the redundancy or verification share added nothing: both pools are exhausted at the defaults (20 of 20 back-up candidates, 176 of 176 verifiable sites) | QA C21 | stated in the KPI note and the control help; QA varies the shares downwards |
| 12 | Validation tab fetched a missing `parity_report.json` (404) | QA console | parity test writes it |
| 13 | Unnamed premises listed as a bare "fuel" | screenshot review | "fuel (unnamed)" |

## 8. Record

- **Already existed (kept, unchanged):** the Python engine (`src/evinfra/prediction/*`, outputs byte-identical), the static engine view (`prediction-engine.js`), all other modules, maps and outputs.
- **Modified:** `index.html` (new section, stylesheet link), `src/app.js` (boot call; the "Optimization" module card no longer says "No optimizer implemented" and links to the workspace), `CLAUDE.md` (workspace section).
- **Newly implemented:** `src/evinfra/prediction/dynamic_bundle.py` (bundle + interval study), `src/engine/engine-core.js`, `src/engine/register-coverage.js`, `src/modules/scenario-workspace.js`, `src/modules/scenario-map.js`, `src/scenario-workspace.css`, `scripts/cdp.mjs`, `scripts/qa_scenario_workspace.mjs`, `tests/js/parity.mjs`, `tests/unit/test_dynamic_engine.py`, outputs in `outputs/dynamic/` (bundle, parity report, QA report and screenshots, checksums).
- **Data fetched:** none (§4).
- **Remains unavailable:** operating status, sessions, delivered energy, utilisation, uptime (CPO / OCPI); ESCOM feeder capacity and energisation; VAHAN owner / maker / all-fuel for 25 offices; active fleet; land records; delivery milestones; CEA ESCOM energy; Census village population join.
- **Remains unvalidated:** every energy, capacity and requirement figure (assumption-driven); region states and dates (no observed outcomes); unit-level demand placement (registering office ≠ place of use); planner optimality (holdout FAIL); conformal intervals (73.0% < 75%).
- **Requires external integration:** agency inputs listed in §4 must come from ESCOMs, CPOs and the transport department; the interface accepts them and labels them, but holds none.

## 9. Limitations and unverified assumptions

- District-unit colours pair registering-office demand with listed capacity (estimates). Sub-district demand (e.g. H3 cells) is deliberately not drawn: demand exists only per registering office, so finer cells would display fabricated spatial detail.
- The 100 m candidate exclusion, the redundancy pool and the categories' OSM evidence are fixed at the baseline supply; supply edits do not regenerate candidates.
- The survival factor (A3) is computed from statewide cohorts and applied to units (shortcut, labelled).
- Agency fleet additions add to cumulative fleet; their vintage does not change the forecast model.
- Saved scenarios live in the browser's localStorage (per browser profile); export JSON or GeoJSON to share.
- Static values (heavy-duty NH need, intercity 50 km compliance, policy deadlines) are not recalculated.
- Four existing unit tests error in this checkout because `data/raw/S13_ocm_…json` and `data/metadata/` are absent (pre-existing; recorded in the previous commit).

## 10. Commands and results

```
PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle            # writes outputs/dynamic/engine_bundle.json
node tests/js/parity.mjs --write                                      # 61/61 checks pass
node scripts/qa_scenario_workspace.mjs                                # 24/24 configurations, 172/172 checks, 14/14 phase tests, 0 console errors
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_dynamic_engine -v   # 7 tests OK
PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle --check  # CHECK PASSED: byte-identical (bundle reproducible)
PYTHONPATH=src python -m evinfra.prediction.pipeline --check        # CHECK PASSED: 18 outputs byte-identical (Python engine unchanged)
PYTHONPATH=src python -m unittest tests.unit.test_prediction_engine tests.unit.test_prediction_gap_closure tests.unit.test_prediction_integration   # 85 tests OK (incl. headless render)
python scripts/serve_local.py   →  http://127.0.0.1:8000/#scenario-workspace
```
