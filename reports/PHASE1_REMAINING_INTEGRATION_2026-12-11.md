# Phase 1 remaining data integration (S69), 2026-12-11

This builds on the S68 integration (`reports/PHASE1_DATA_INTEGRATION_2026-12-11.md`: KPTCL substations, BESCOM transformers, ESCOM sections, ULB boundaries and KIADB estates), which is kept unchanged.

S69 adds three things:
- K-GIS public premises;
- per-candidate land, network and activity evidence;
- GHSL urban classes and built-up intensity, plus the district economy.

Each new option is off by default. At the defaults every decision output is unchanged. The browser reproduces Python for every new option.

## 1. Dataset matrix

| Dataset (acquisition folder, read only) | Use in the engine | Role | Status |
|---|---|---|---|
| KPTCL, BESCOM DT, ESCOM sections, ULB, KIADB estates (S68) | Grid basis, DT screen, urban basis option, site attributes | Screening and context | **Integrated (S68, kept)** |
| K-GIS public transport premises: 311 terminals, 183 depots, 42 KSRTC vacant parcels, 315 rail and 129 metro stations, 9 truck terminals | Optional candidates (`plan.kinds` "kgis_public"); public premises for the land screen; map layer | Candidate source (option) | **Integrated** |
| Government land parcels: 752,102 survey parcels; 64,674 without geometry | Public land screen (`land.screen`); parcel government share on every candidate | Screening criterion (option) | **Integrated** |
| BESCOM 11 kV underground cables (185,077) | Distance and feeder for each candidate (fills the DT layer's Bengaluru-core gap) | Context / validation | **Integrated** |
| IPDS distribution transformers (20,590, unrated) | Distance for each candidate | Context | **Integrated** |
| GHSL SMOD 2020 (1 km) | Urban basis `ghsl_smod` (classes ≥ 22); class on each candidate | Planning variable (option) | **Integrated** |
| GHSL non-residential built-up, 2010/2020 (100 m) | Built-up area within 500 m of each candidate, with growth; 2 km map layer | Demand context, not a demand value | **Integrated** |
| Economic Survey 2025-26, Tables 1.9 and 8.7 | Unit metrics: GSDP share, MSME units per 1,000 people | Context | **Integrated** |
| KIADB plots, bus stops, NH/SH/district-road polygons, railway polygons, govt buildings | Government buildings feed the nearest-building attribute; hubs via S69 premises | Context | **Partly integrated** |
| GHSL BUILT-C 10 m, ESA WorldCover 10 m, VIIRS 2014/2019/2024 | Not used (duplicates the GHSL signal; no validated demand link) | Held for validation | Acquired, not integrated |
| Settlement footprints (57%), master-plan land use (17%), BMRDA land use (44%) | Not used (geometry incomplete; full counts held) | Pending | **Partial** |
| AAI airport traffic, India Tourism Statistics 2026, Bhuvan LULC statistics | Not used (state or airport level, nothing to join spatially) | Context documents | Acquired, not integrated |
| Headroom, feeder or DT loading, traffic counts, district tourism, CESC GIS | — | Official request only | **Unavailable** |

The same register is published in the Evidence section of the portal, built from `outputs/phase1/phase1_context_study.json` → `datasets`.

## 2. Backend changes

**Builder:** `PYTHONPATH=src python -m evinfra.analysis.build_phase1_context [--check]`. It writes these new files to `data/processed/` and never overwrites:

| File | Rows | Content |
|---|---|---|
| `S69_kgis_public_candidates.csv` | 989 | Premises after 180 same-premise duplicates were removed |
| `S69_point_context.csv` | 7,162 | Every possible candidate location: government parcel share, 11 kV UG cable m and feeder, IPDS DT m, government building m, transport hub m, GHSL built-up within 500 m (2010/2020), SMOD class |
| `S69_ghsl_urban_cells.csv` | 24,128 | Engine 1 km cells with SMOD ≥ 21 |
| `S69_ghsl_nres_grid2km.csv` | 2,303 | Non-zero 2 km cells: 59.5 km² non-residential built-up in 2020, 43.1 km² in 2010 |
| `S69_district_economy.csv` | 31 | District economy table |
| `S69_summary.json` | — | Provenance, checks and limitations |

Data checks recorded in the summary:
- **Economic Survey per-capita income:** the PDF text layer shifts this column down one row. The builder re-aligns it and verifies two anchors, Bengaluru Urban ₹8,55,960 and Kalaburagi ₹1,44,449.
- **MSME:** all 31 unit totals were verified against the table text. Employment is left blank for the 4 districts whose totals cannot be verified.
- **GHSL:** Mollweide is computed on the WGS84 semi-major axis. The GDAL nodata tag is parsed from its text form.
- **Join:** 4,369 of 4,369 OSM candidates joined the S69 evidence.

**Config (new keys; defaults are the previous baseline):**
- `planner.candidate_sources`: `osm`, or `osm_and_kgis_public`. A K-GIS premise within 100 m of an OSM candidate counts as the same premise.
- `decision.land_screen`: `off`, or `public_premise_or_govt_land`; `govt_land_pct_min` = 50 (assumption).
- `norms.urban_basis`: option `ghsl_smod` added; `smod_min_class` = 22 (assumption).
- `inputs.S69_*`.

**Engine (Python):**

| File | Change |
|---|---|
| `ingest.py` | Loads S69 |
| `gaps.py` | Adds SMOD cells and the `ghsl_smod` basis |
| `planner.py` | Appends K-GIS candidates; adds `s69_context`, `land_screen`, `land_context`, and a 0.25 urban weight floor for SMOD cells (as for ULB) |
| `decision.py` | Appends 11 export columns after the 12 S68 columns, 60 in total |
| `dynamic_bundle.py` | Always carries the K-GIS candidates (flagged by kind) and adds S69 candidate columns, a `smod` cell column, and the premises, NRES grid and economy layers |

The bundle grew from 9.1 to 9.9 MB.

**Engine (browser), `engine-core.js`:**
- `KGIS_KINDS` and `landScreen` (mirrors Python);
- the `land.screen` parameter, the "kgis_public" premise type and the `ghsl_smod` urban basis;
- an eligibility rule for the land screen;
- S69 fields on candidates and site context;
- `unitEcon`.

**Study:** `PYTHONPATH=src python -m evinfra.prediction.phase1_context_study [--check|--force]` writes `outputs/phase1/phase1_context_study.json`.

## 3. Results (pure planner, ₹5,000 lakh, efficiency mode)

| Option | Sites | Objective | Settlements reached | Urban gap cells covered | Corridor gap km closed |
|---|---|---|---|---|---|
| Baseline (unchanged) | 620 | 1.175 | 3,482 | 350 | 7,576 |
| + K-GIS public premises (744 candidates, 80 selected) | 611 | 1.229 | 4,161 | 347 | 8,481 |
| Public land screen (2,477 candidates excluded) | 606 | 0.829 | 2,318 | 224 | 5,285 |
| Land screen + K-GIS premises | 532 | 1.021 | 4,023 | 258 | 7,515 |
| Urban basis GHSL SMOD (5,608 urban cells; 4,389 gap cells) | 640 | 0.762* | 3,816 | 359 | 7,788 |

\* Not comparable with the baseline objective: the urban family changes from 718 to 4,389 gap cells.

**Baseline portfolio, evidence profile (context only, nothing changed):**
- 21.3% on a parcel at least 50% government-owned;
- 13.5% within 250 m of a BESCOM 11 kV UG cable;
- 14.4% within 250 m of an IPDS transformer;
- 29.8% within 1 km of a transport hub;
- 81.6% in a GHSL urban class (≥ 21).

## 4. Portal sections

| Section | Change |
|---|---|
| 02 Karnataka map / 08 Optimization (scenario workspace) | Map layers "Public transport premises (K-GIS)" and "Commercial/industrial built-up (GHSL)". Unit metrics "District share of state GSDP" and "MSME units per 1,000 people". Premise tooltips show eligibility and why. Phase 4 control "Public land screen". Phase 5 premise type "K-GIS public transport premises". Phase 3 urban option "GHSL built-up urban classes". Site card rows Land / Distribution network / Activity. GeoJSON export carries the S69 fields. |
| 03 Evidence & data | "Phase 1 datasets: how each is used in planning" register: coverage, engine use, role, status, limitation. |
| 09 Project proposals | Each listed proposal shows a KPTCL distance, ESCOM / DT screen, land-screen and built-up evidence line. |
| 04, 05, 06, 07, 10 | Unchanged: no S69 dataset maps to a decision there without unsupported claims. Demand stays VAHAN-based, and finance does not use land or grid evidence. |

Every new control changes real planner inputs, and each one is tested for Python/browser equality.

## 5. Tests and baseline comparison (real results)

| Check | Result |
|---|---|
| Pipeline rebuilt (`pipeline --force`) vs the pre-S69 snapshot | Efficiency 620 and equity 623 sites in identical order; objectives 1.17531 / 1.346317 unchanged. Site records identical apart from the new `land_and_activity_context`. First 49 export columns identical. Requirements, gaps, forecast, supply and engine summary identical apart from provenance. |
| `build_phase1_context` | Rebuild reproduces all 6 files byte-for-byte (unit test) |
| `node tests/js/parity.mjs --write` | **156/156** (133 before + 23 S69 checks: site sets, objectives, exclusions, labels, urban cells) |
| `node scripts/qa_scenario_workspace.mjs` | **43/43** configurations (C39–C42 new), 329/329 checks, 17/17 phase tests, 0 console errors, responsive OK. C39 and C42 screenshots inspected. |
| `python scripts/build_site.py` + `node scripts/qa_site.mjs` | **57/57**; `voltplan-data.js` includes the Phase 1 context study |
| `unittest test_phase1_context` + `test_phase1_integration` | **21 OK** (including both build reproductions) |
| `unittest test_study_freshness` | OK (14 studies rebuilt with `--force`) |
| `unittest` site_build, dynamic_engine, model_repair(_round2), prediction_integration, capacity_model, demand_evidence, population, supply_evidence, timing_evidence, prediction_engine, prediction_gap_closure, geography_grid_evidence | Pass. `test_gap_closure` and `test_planning_slice` could not be imported: `pytest` is not installed (environment; not installed per project rules). |

One test was changed: `test_phase1_integration.ExportTests.test_previous_columns_unchanged_and_context_appended` now checks the 12 S68 columns after the original 37, rather than the list tail.

Two rebuild runs were stopped by system low-memory events. They were resumed and completed.

## 6. Limitations

All of these are also in `reports/OUTSTANDING_SHORTCOMINGS.md`.

**Evidence meaning**
- Land ownership is not availability: no lease, allotment, encumbrance or consent record (E2).
- Proximity to a substation, cable or transformer is not capacity. No headroom or loading is published.
- GHSL built-up and district economy have no validated link to charging demand. They never set a demand value.

**Coverage**
- K-GIS premises are modelled Category B; metro stations carry a phase label only.
- CESC still has no ESCOM sections.
- 64,674 government parcels cannot be located.

**Assumptions and gaps**
- The SMOD class threshold (22) and the land-screen share (50%) are assumptions.
- Partial layers (settlement, master plan) and unavailable documents remain as listed in `reports/PHASE1_HEAVYWEIGHT_ACQUISITION_COMPLETION.md`.
- K-GIS reuse terms are still unconfirmed with KSRSAC.

## 7. Repository hygiene

- `.gitignore` now ignores `data/acquisition/` (5.6 GB); verified with `git check-ignore`. `data/processed/` was already ignored, so the S68 and S69 files are not staged by `git add -A`.
- `dist/` and the root `_repo_file_inventory*.txt` files are untracked outputs left by other work. They are not ignored, so review them before staging.
- Nothing was committed or pushed.

## 8. Changed files

**New:**
- `src/evinfra/analysis/build_phase1_context.py`
- `src/evinfra/prediction/phase1_context_study.py`
- `tests/unit/test_phase1_context.py`
- `outputs/phase1/phase1_context_study.json`
- `data/processed/S69_*` (6 files, git-ignored)
- this report

**Edited:**
- `configs/prediction_engine.json` (new keys plus the `ghsl_smod` option)
- `src/evinfra/prediction/{ingest,gaps,planner,decision,dynamic_bundle}.py`
- `src/engine/engine-core.js`
- `src/modules/{scenario-workspace,scenario-map,evidence,prediction-engine}.js`
- `src/scenario-workspace.css`
- `tests/js/parity.mjs`
- `scripts/qa_scenario_workspace.mjs`
- `tests/unit/test_study_freshness.py` (new study entry)
- `tests/unit/test_phase1_integration.py` (column check)
- `reports/OUTSTANDING_SHORTCOMINGS.md`
- `.gitignore`

**Rebuilt:**
- `outputs/prediction/*`
- `outputs/dynamic/engine_bundle.json`, `parity_report.json` and `qa/*`
- the 14 stamped studies
- `outputs/site_qa/*`
- `dist/`
