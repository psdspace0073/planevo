# Timing, region classification and blocked capabilities: evidence report

Karnataka EV infrastructure engine · 2026-12-09 · scope: Part 1 (lead times, region thresholds, bulk/fleet flags, policy breaks, connection deadlines) and Part 2 (A2, A5, A14/A15, B8/B14, C10, E2, F8, G2-G4, H5/H7).

## 1. Data actually acquired

| ID | What | Files (data/raw, each with a manifest) |
|---|---|---|
| S62 | Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E) (eGazette); MoP draft Amendment Rules 2026; KERC (Rights of Consumers, SoP) Regulations 2022; KERC draft Electricity Supply Regulations 2026; KERC regulations index page | 5 |
| S63 | eGazette originals: S.O. 2526(E) 25-06-2021; S.O. 2235(E) 19-05-2023; S.O. 1334(E) 13-03-2024; S.O. 3009(E) 26-07-2024 | 4 |
| S64 | PIB release 28-03-2023: Rs 800 crore for 7,432 OMC charging stations, completion expected March 2024 | 1 |
| S67 | K-GIS (KSRSAC) ArcGIS REST: 185 transport depots, 244 KIADB industrial areas, 200 Bengaluru flood-vulnerable points, BESCOM boundary, government-land layer metadata and count (752,102 parcels) | 7 |
| (held) | S29 all-fuel office exports of 2026-10-26 (KA45, KA46, KA57), now used; S47 KERC Tariff Order 2025, now used in the financial calculator; S34, S49, S52, S58 re-read for milestones | — |

Not acquired (and why): project-level milestone records (none published on eproc, ESCOM or CPO pages found); CPO session, attempt or status data (no public feed; Unified Bharat E-Charge announced 12 May 2026 but not public); shared-cabinet specifications per site; parcel legal status (Bhoomi is per-parcel lookup; the K-GIS government-land layer was not downloaded); tender BOQs, AMCs and warranties for O&M costs; a KERC order cutting connection time to 3 days (press report only).

## 2. Sources and trustworthiness

- Tier 1 (gazette, regulation, official order): S62, S63 (byte-identical copies also found on third-party sites; the eGazette copies are the ones saved), S47, S49 parliamentary answers, S34, S52, S58. Drafts (MoP 2026, KERC ESR 2026) are Tier 1 documents but not law; they are recorded separately.
- Tier 1, press release: S64 (PIB). National, programme-level.
- Tier 1 government GIS (S67): no licence or terms stated on the service; feature-level validation in `data/processed/S67_kgis_summary.json` (all coordinates inside Karnataka; 6 duplicate flood points, 1 duplicate depot).
- Every transcribed figure in S65 is checked against the PDF/HTML text by the builder; it stops if a string is missing.

## 3. Parameters replaced (previous → new)

| Parameter | Previous | New | Evidence status |
|---|---|---|---|
| `region_states.lead_time_months` | 6 / 12 / 18 (unsourced) | 12 / 24 / 36 (`programme_evidence`; previous kept as `previous_assumption`) | low officially reported (plan); high observed aggregate; base provisional design choice |
| `decision.connection_deadlines_days` | 3/7/15/30/90 days, cited_unverified | Karnataka in force: KERC SoP 2022, 7/15/30 clear working days; extension LT 45, 11 kV 60, 33 kV 90, EHT 180; substation per DPR. Central maximum 3/7/15 (+90); hilly 30 not applicable to Karnataka; drafts separate | officially reported |
| `demand_evidence.policy_breaks` | 2024-10 dated; three undated | 2023-06 (S.O. 2235(E)), 2024-04 (S.O. 2526(E) + 1334(E)), 2024-10 (S.O. 3009(E) + 4259(E)), with notification, publication and effective dates | officially reported |
| `demand_evidence.spike_rule` (new) | every RTO-month > 3× own median = possible bulk | `relative_to_state` default: possible bulk only if ≥ 3× the statewide ratio; `absolute` selectable | provisional design choice |
| `region_states.thresholds.*` | basis "assumption" | relabelled provisional design choices; `stability_margin` added (borderline flag) | provisional design choice |
| Financial calculator electricity | Rs 8–10/kWh, no fixed charge (illustrative) | Rs 4.50/kWh + Rs 70/kW/month (KERC LT-6(c)/HT, FY2025-28) | officially reported (regulated tariff) |

## 4. Features unblocked

- **A2 EV share:** 67/67 offices now have complete 12-month all-fuel denominators (18 office-months from S29); coverage block in `demand_forecast.json`. The "43 of 68" figure in the request was outdated in this repository; the dashboard lists 68 Karnataka offices, the data hold 67.
- **H5 prediction archive:** `outputs/archive/prediction_archive.json` holds every committed forecast/requirements snapshot (7098f16, c7648ad) plus the working tree with config and input hashes, horizon, predictions, region-state counts and lead time.
- **A18 policy breaks:** dated from original gazettes and tested against the series.
- **F9 connection deadlines:** legal categories, milestone, day type and status per instrument.

## 5. Features partially unblocked

- **G1 lead times:** programme-level bounds only (FAME-II plan 12 months; 71.2% operational at 35 months nationally; PM E-DRIVE Karnataka 0 of 1,571 installed ~10 months after its guidelines). Stage structure documented; only the grid stage has legal bounds, and these (0.3–4 months) are far shorter than programme delays.
- **G2/G4 milestones:** 14-stage tracker for 3 programmes (FAME-II OMC 2/14 stages, PM E-DRIVE Karnataka 4/14, Budget para 325 1/14), in `decision_support.json`; missing stages shown, not inferred.
- **A5:** transport/non-transport category and maker mix statewide (already held, now recognised); per-RTO transport-class share added. Owner type unavailable (dashboard axes: category, class, norms, fuel, maker, state).
- **H6/H7 drift:** input-hash, config, revised-month and spatial-share drift measured; forecast error not yet measurable (all snapshots end 2026-09).
- **E2:** K-GIS layers acquired and validated; not joined to siting.
- **F8:** tariff sourced; other lifecycle costs illustrative.
- **A17 bulk/fleet:** classification with confidence; not scorable against labelled cases.

## 6. Features still blocked and why

- **A14/A15/B14 sessions, energy, attempts, queues:** no public or shared dataset; BESCOM's PM E-DRIVE EoI requires CPOs to file CMS availability, energy and transaction records with BESCOM, so a data request to BESCOM is the route.
- **B8 shared cabinets:** no provision in S33/S34/S52 and no site-level model list; no model built.
- **C10 status and uptime:** no timestamped status history; Unified Bharat E-Charge not public.
- **G3 commissioning per site, E3 feeder headroom, parcel legal availability:** no records.

## 7. Changes to planning outputs

- Decision dates move 12 months earlier at the base lead time: with 24 months, 10 unit-family decision dates have already passed (2 with 12 months; 15 with 36). Shortage months, region states, capacity, requirements and the portfolio are unchanged (portfolio differs only in provenance hashes).
- Each region state now carries a borderline flag: 2 car and 5 light-EV units are within 10% of the pressure cut. States themselves are unchanged (car: Critical shortage 4, Imminent risk 10, Growth zone 15; light EV: Critical 14, Emerging 15).
- Possible-bulk flags fall from 19 to 7 RTO-months; registration totals unchanged.
- Financial calculator OPEX now includes the regulated fixed charge (e.g. 60 kW: Rs 50,400/year).

## 8. Assumptions retained

Lead-time base (24 months); stage durations other than grid; all region-state thresholds (quantile 0.5, rising 1.0, min 300 registrations, min 1 charger, capacity 1.0) and the borderline margins; spike ratios 3.0 and minimum 50; head-office IQR k = 3; conversion of working days to months (not used numerically); financial maintenance, software, lease, utilisation and charging-price defaults.

Study findings that bear on them (S66): rising ratio 0.9–1.1 changes nothing and 1.2 flips all 29 units (the trend dimension does not discriminate); quantile 0.25 or 0.75 changes 7 states per family; leaving one unit out flips at most one other; minimum thresholds do not bind; using the last 6 months × 2 as the trend denominator flips 9. Tertile bands and an absolute cut were compared and rejected because each needs another unsourced cut; the quantile rule is kept with a visible borderline flag.

## 9. Tests and parity

- `python -m unittest tests.unit.test_timing_evidence -v`: 14 tests, OK (S65 rebuild equality, manifests, policy-break dates, deadline values vs regulation rows, lead-time selector, borderline flag never changes state, spike rules incl. totals unchanged, EV-share coverage, owner type unavailable, archive drift and forecast error, KERC tariff in the calculator).
- `node tests/js/parity.mjs --write`: 90/90 passed, now including the borderline flag per unit and family.
- Engine suites (`test_dynamic_engine`, `test_prediction_engine`, `test_prediction_gap_closure`, `test_prediction_integration`, `test_capacity_model`, `test_geography_grid_evidence`): 112 tests OK before the A2/A5/financial changes. A rerun after those changes was stopped by the host because the machine was low on memory, so it has not been rerun on the final state; parity, the pipeline check and the other suites listed here were run on the final state. `test_site_build`, `test_demand_evidence`, `test_supply_evidence`, `test_population`: OK.
- `test_day4_modules` cannot run here (pre-existing: `data/metadata/checksums_sha256.txt` absent).
- Builders reproduce byte-identically (`--check`): S65, S67 summary, S66 study, engine pipeline (18 outputs unchanged), engine bundle.

## 10. Shortcomings register changes

Updated: Owner type (axes re-checked); S24 missing office-months (EV-share denominators complete; 3 of 42 overlaps differ); No site-level lifecycle evidence (routes found); Connector output and shared cabinets (no provision in S33/S34/S52). New: lead time from programme aggregates (partially resolved); KERC timelines exceed the central maximum; statutory deadlines are not observed times; bulk/fleet flags cannot be scored; policy breaks dated but not modelled (partially resolved); trend dimension does not discriminate; pressure relative to the comparison population (partially resolved); milestone tracking programme-level only (partially resolved); prediction error not yet measurable (partially resolved); session/energy/attempt data not acquired; lifecycle costs mostly unsourced (partially resolved); parcel ownership and legal availability not established (partially resolved).

## 11. Files created or modified

Created: `src/evinfra/analysis/build_timing_evidence.py`, `src/evinfra/analysis/build_kgis_screen.py`, `src/evinfra/prediction/timing_region_study.py`, `src/evinfra/prediction/prediction_archive.py`, `tests/unit/test_timing_evidence.py`, `data/raw/S62_*`, `S63_*`, `S64_*`, `S67_*` (17 files + manifests), `data/processed/S65_*` (5), `data/processed/S67_kgis_summary.json`, `outputs/timing/timing_region_study.json`, `outputs/archive/prediction_archive.json`, `outputs/financial_model/scenario_model.previous_2026-12-09.json` (the previous output, renamed), this report.

Modified: `configs/prediction_engine.json`, `configs/source_register.csv`, `src/evinfra/ingestion/fetch_official_documents.py`, `src/evinfra/prediction/{common,forecast,requirements,decision}.py`, `src/engine/engine-core.js`, `src/modules/scenario-workspace.js`, `src/modules/financial-model.js`, `src/financial_model/build_financial_model.py`, `tests/js/parity.mjs`, `PARAMETER_REGISTER.md`, `reports/OUTSTANDING_SHORTCOMINGS.md`, `CLAUDE.md`; regenerated `outputs/prediction/*`, `outputs/dynamic/engine_bundle.json`, `outputs/dynamic/parity_report.json`, `outputs/financial_model/scenario_model.json`, `dist/`.
