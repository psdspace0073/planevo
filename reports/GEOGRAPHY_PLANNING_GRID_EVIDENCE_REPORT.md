# Geography, access, planning, siting and grid evidence (S54-S61)

Completion report, 2026-12-09. Open items are kept in `reports/OUTSTANDING_SHORTCOMINGS.md`.

## 1. Datasets acquired

The S5x sources were downloaded unchanged into `data/raw/` with a `.manifest.json` each (URL, HTTP status, retrieval time, SHA-256) by `src/evinfra/ingestion/fetch_official_documents.py`. S56 and S57 are derived builds in `data/processed/`; S21 and S52 were already held.

| ID | Source (direct URL in manifest) | Tier | Stage reached |
|---|---|---|---|
| S54 | Transport Dept RTO/ARTO directory, transport.karnataka.gov.in/12/... | 1 | downloaded, processed, validated against the crosswalk |
| S55 | Invest Karnataka Clean Mobility Policy press release | 1 (press release) | downloaded, checked (no 50 km) |
| S58 | Karnataka Budget Speech 2026-27 (English), finance.karnataka.gov.in | 1 | downloaded, para 325 extracted, integrated as budget evidence (not as a budget) |
| S59 | KPTCL Annual Report 2024-25, kptcl.karnataka.gov.in | 1 | downloaded, substation counts extracted, compared with OSM |
| S60 | ESCOMs Common SR 2025-26 Vol 6 + adoption OM, cescmysore.karnataka.gov.in | 1 | downloaded, cost items extracted, integrated into costing |
| S61 | BMTC depot directory, mybmtc.karnataka.gov.in | 1 | downloaded, counted; not integrable (no coordinates) |
| S52 (held) | BESCOM PM E-DRIVE EoI, Annexure C configurations | 1 | processed, integrated as the site configuration |
| S21 (held) | OSM Karnataka extract (openstreetmap.fr, 2026-10-23) | 2 | routable network built (S56), integrated |

Derived builds (both refuse to overwrite; `--check` compares):
- `PYTHONPATH=src python -m evinfra.analysis.build_road_network_evidence` -> `S56_detour_sample.csv`, `S56_road_class_attributes.csv`, `S56_summary.json`.
- `PYTHONPATH=src python -m evinfra.analysis.build_planning_grid_evidence` -> `S57_site_configurations_bescom.csv`, `S57_escom_sr_2025_26_items.csv`, `S57_upstream_estimates.csv`, `S57_rto_directory_check.csv`, `S57_summary.json`. Every transcribed PDF figure is checked against the PDF text (`pdftotext`).

Sources registered in `configs/source_register.csv` (S54-S61).

## 2. Data quality and trustworthiness

- **S21 network:** 5,700,514 vertices, 1,176,614 junctions, 1,495,234 edges; the largest component holds 99.26% of junctions; 7,978 referenced nodes lack coordinates (extract edge). Turn restrictions are not applied; tracks are excluded.
- **S54:** official and current; 67 codes = the crosswalk's 67, no duplicates. It gives office location, not jurisdiction.
- **S59:** official, as on 31-03-2025. Rows sum to the printed totals (1,437 substations; 44,318 ckm). There is no per-substation list or loading.
- **S60:** official rate schedule (price year 2025-26). These are standard rates, not site estimates. Compact-substation rates are material only.
- **S52:** the State Nodal Agency's own configuration list (August 2026); the connected-load totals were rechecked from the charger mix.
- **S58:** a budget speech, so the figure is an announcement. No allocation head, sanction, release or expenditure was traced.

## 3. Assumptions replaced (new value / method)

| Parameter | Previous | Now | Basis |
|---|---|---|---|
| `access.detour_factor` | 1.3 (sensitivity 1.2/1.3/1.4) | 1.32 (1.20/1.32/1.51) | S56 routed calibration, n = 581 |
| `norms.oneway_centreline_factor` | 0.5 on every one-way piece | 0.5 on paired (dual-carriageway) pieces only | S56: 97.2% paired, 201 km single |
| `planner.site_configuration` | CCS-II 60 + 1 LEV 12 (72 kW, not an official layout) | BESCOM Configuration 1: CCS2 60 + LEVDC 12 + LECCS 12 (84 kW, 100 kVA) | S52 Annexure C |
| `costing.upstream_*` | BEE 2022 band placeholder (₹14.8 lakh) | ESCOMs SR 2025-26 deposit-contribution estimate (₹8.27 lakh) | S60 CDS-26/27/38/1/19, Abstract D |

Previous values are kept in config (`previous_value`, `previous`, `upstream_basis = bee_2022_placeholder`).

Relabelled, not replaced:
- `norms.intercity_fast_km` -> `secondary_report_unverified`.
- `planner.family_weights` -> `provisional_unapproved`.
- Evidence notes added on the budget, grid bands, field verification, redundancy, urban proxy, travel speeds, corridor buffer, road sampling, Census status and candidate rules.

## 4. Partial integrations and coverage limits

- **Detour:** one statewide factor. The ratio depends on distance (1.45 under 2 km, 1.27 at 10-20 km). Routing is not run per scenario.
- **Upstream:** the 0.5 km extension is an assumption (sensitivity 0-2 km, overhead or underground in `pmedrive_costing.json`). Highway configurations (500 kVA, 1 MVA) are lower bounds.
- **Site configuration:** one layout for all sites. The 12 official layouts are costed in `pmedrive_costing.json -> official_configurations`.
- **Crosswalk:** two combined units remain (Ballari + Vijayanagara, Kolar + Chikkaballapura).

## 5. Assumptions that remain

| Assumption | Reason it remains |
|---|---|
| Free-flow speeds | Posted limits only, sparse; observed speeds need licensed APIs |
| Urban proxy | Notified ULB list and boundaries not obtainable (DMA site down, LGD CAPTCHA) |
| Grid distance bands | No feeder, DT or substation headroom published |
| Field-verification cost | No comparable tender or quotation found |
| ₹50 crore budget | No sanctioned budget; the budget speech is an announcement for a central scheme |
| Family weights | No official numerical weights |
| Redundancy spacing | Design choice |
| Intercity 50 km | Policy text not found |
| Census 2011 shares | No Census 2021; Census 2027 enumeration is due February 2027; GHSL not compared |

## 6. Codebase locations updated

- `src/evinfra/analysis/build_road_network_evidence.py` (new) and `build_planning_grid_evidence.py` (new).
- `src/evinfra/ingestion/fetch_official_documents.py`: S54-S61 entries.
- `src/evinfra/prediction/costing.py`: `upstream_estimate`, `default_upstream`, `official_configurations`, extension and placeholder sensitivity.
- `src/evinfra/prediction/gaps.py`: `paired_oneway`, paired-only halving in `road_samples`.
- `src/evinfra/prediction/pipeline.py` and `population_comparison.py`: the access run key follows the config factor.
- `src/engine/engine-core.js`: costs node (LEV guns from config, SR upstream), detour options from config, help text. `src/engine/register-coverage.js`: C1, C7, E3, F1, F2 notes.
- `configs/prediction_engine.json`, `configs/source_register.csv`.
- Tests:
  - `tests/unit/test_geography_grid_evidence.py` (new, 8 tests);
  - `test_prediction_engine.py` (hand-calculated costs);
  - `test_prediction_integration.py` (run key);
  - `tests/js/parity.mjs` (run key; c7648ad reproduction reported, not checked).
- Regenerated: `outputs/prediction/*`, `outputs/dynamic/engine_bundle.json`, `parity_report.json`, `dist/`. Doc number markers were re-synced in the six delivery documents.

## 7. Changes to outputs and planning results (before -> after)

| Measure | Before | After |
|---|---|---|
| Corridor centreline km | 25,635 | 25,957 |
| DC corridor compliance (20 km) | 30.4% | 31.0% |
| Settlements > 10 km from a car-capable site | 51.6% | 52.4% |
| Car requirement Dec 2027 (base) | 1,938 | 1,942 |
| Public cost per site, category A / B / C (₹ lakh) | 19.56 / 15.17 / 11.84 | 14.55 / 11.01 / 6.61 |
| Efficiency portfolio at ₹50 crore (sites) | 384 | 621 |
| Corridor gap closed | 34.1% | 42.2% |
| Under-served settlements reached | 3,357 | 4,028 |
| Planner objective | 1.146 | 1.385 |
| Backtest planner/random ratio | 1.29 | 1.30 |

The larger portfolio comes mostly from the lower upstream estimate. Its size depends on the assumed 0.5 km extension.

## 8. Verification

- `pipeline --check`: 18 outputs byte-identical.
- `dynamic_bundle --check`: byte-identical.
- `node tests/js/parity.mjs --write`: 90/90 (browser = Python).
- Unit suites: 151 tests across 11 modules ran; the 2 failures found were fixed and re-run green.
- `build_site.py --check`: up to date.

Open items are recorded in `reports/OUTSTANDING_SHORTCOMINGS.md` (16 new or updated entries).
