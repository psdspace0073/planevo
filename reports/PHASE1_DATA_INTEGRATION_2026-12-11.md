# Phase 1 data integration (S68 K-GIS layers), 2026-12-11

This integration connects five completed Phase 1 K-GIS layers to the engine. The previous model stays the default; each new layer is a reversible switch or an added attribute. The default outputs keep every decision value unchanged. Python and the browser agree on every new option.

## 1. Datasets: integrated, not integrated, and why

Source: `data/acquisition/phase1_2026-12-10/` (read only). Only layers with `manifest.json`, `complete: true` and features equal to the server count were used. The downloading session confirmed these layers were final.

### Integrated (new processed set S68)

`PYTHONPATH=src python -m evinfra.analysis.build_phase1_layers [--check]` writes the following. Files are never overwritten; per-file SHA-256s are in `S68_summary.json`.

| Output | Content | Checks |
|---|---|---|
| `S68_kptcl_substations.csv` | 1,158 existing stations (66 kV 590, 110 kV 437, 220 kV 111, 400 kV 17, 765 kV 3) and 419 proposed (66 kV 158, 110 kV 191, 220 kV 58, 400 kV 12) | 1,577/1,577 inside Karnataka; 0 duplicate locations. The "66 kV transmission station proposed" layer equals the 66 kV proposed layer point for point, so it is not used. |
| `S68_bescom_distribution_transformers.csv` | 119,734 BESCOM DTs with rating (unit not stated), feeder and substation | All inside Karnataka; 556 duplicate locations kept. |
| `S68_escom_sections.geojson` | 1,366 O&M sections (BESCOM 539, HESCOM 323, MESCOM 257, GESCOM 247), each with `bescom_dt_count` | Section level is the only one covering 4 ESCOMs; division and subdivision lack GESCOM. CESC is absent. |
| `S68_ulb_towns.geojson` | 319 ULB boundaries (18 CC including 5 GBA, 64 CMC, 120 TMC, 112 TP, 4 NAC, 1 untyped) | Polygon area 8,662 km² from the layer's own STArea. |
| `S68_kiadb_industrial_areas.geojson` | 232 KIADB estate polygons | All vertices inside Karnataka. |

### Not integrated

- **In progress, so not read** (per the downloading session): `kgis_settlement_lulc_polygons`, `bmrda_masterplan_landuse`, `masterplan_landuse` and `kgis_national_highway_polygons`. `GHS_BUILT_S_E2020 ... R7_C26.zip` is truncated (15.2 of 31.2 MB).
- **Complete but not connected:** GHSL NRES/SMOD, VIIRS, KIADB plot status, rail stations, ports, bus stops, government land extent and BESCOM underground HT lines. None has a validated link to charging demand or a parameter it would set without an unsourced weight.
- **Tourism and traffic counts:** none acquired.
- **Not registered centrally:** `data/metadata/` (file manifest, checksums, inventory, recovery log) does not exist in this checkout, so the S68 files are not added there. Their hashes are in `S68_summary.json`.

## 2. Engine changes (Python and browser)

| Switch (config / browser control) | Options (default first) | Effect |
|---|---|---|
| `decision.grid_basis` / `grid.basis` | `osm` (previous), `kptcl_existing`, `kptcl_with_proposed` | Sets the grid-risk band and the distance filter `grid.maxSubKm`. |
| `decision.dt_screen` / `grid.dtScreen` | Off, or 250 / 500 m | Excludes BESCOM-area candidates with no DT rated ≥ 100 (unit not stated) within the distance. Only sections where the DT layer has data are screened; others are labelled "no DT data". The 100 comes from the S52 Configuration 1 100 kVA transformer; the radius is an assumption. |
| `norms.urban_basis` / `norm.urbanBasis` | `osm_proxy` (previous), `kgis_ulb` | Sets which 1 km cells the S33 urban grid applies to. ULB cells get the city/town weight floor of 0.25 in the planner. |

### Added to every candidate, proposal and export

- Nearest KPTCL station: existing (km, kV, name) and proposed (km, kV).
- Nearest BESCOM DT (m, rating, feeder, substation), and the nearest DT rated ≥ 100.
- DT screen result.
- ESCOM and section.
- ULB, and KIADB estate.

These appear in `portfolio.json` (`grid_and_location_context`, `grid_connection_risk.basis/distance_km`), as 12 columns appended to `proposal_export.csv` (the 37 original columns are unchanged), and on the browser site card, tooltip and GeoJSON export.

### Map

Three new toggles:
- **KPTCL substations:** diamonds coloured by voltage; proposed stations hollow.
- **ULB boundaries.**
- **KIADB estates.**

Polygons are simplified to about 30 m for display only. Phase 4's recommended view includes the KPTCL layer.

### Code touched

- Python: `geo.py` (PolygonLayer), `ingest.py`, `planner.py`, `gaps.py`, `backtest.py`, `planner_method_study.py` (urban basis passed through), `decision.py`, `dynamic_bundle.py`.
- Browser: `engine-core.js`, `scenario-workspace.js`, `scenario-map.js`, `scenario-workspace.css`.
- Config: new keys only.
- New files: `analysis/build_phase1_layers.py`, `prediction/phase1_integration_study.py`, `tests/unit/test_phase1_integration.py`.
- Tests and QA: parity and QA checks added (§4).

## 3. What changes in the outputs

**At the defaults (osm, osm_proxy), every decision output is unchanged.** I diffed against the pre-change outputs:
- same 620 efficiency and 623 equity sites;
- objective 1.17531;
- 3,482 settlements;
- cost ₹4,996.5 lakh;
- requirement 1,942;
- equity sweep holdout 1.4695 at 0%.

The only differences are provenance hashes and the added context fields and columns.

From `outputs/phase1/phase1_integration_study.json` (pure planner, ₹5,000 lakh):

### Grid-risk bands of the baseline portfolio by layer

| Basis | Low | Medium | High | Median km to nearest |
|---|---|---|---|---|
| OSM (previous) | 342 | 229 | 49 | 1.79 (candidates 1.36) |
| KPTCL existing | 297 | 266 | 57 | 2.10 (candidates 2.16) |
| KPTCL existing + proposed | 318 | 273 | 29 | 1.94 (candidates 1.92) |

165 of 620 sites change band between OSM and KPTCL. The OSM layer includes lower-voltage (ESCOM 33/11 kV) substations; KPTCL holds 66 kV and above only. Neither is capacity, so OSM stays the default and both distances are shown.

### Filters and urban basis compared with the baseline (620 sites, objective 1.175, 3,482 settlements, 350 urban cells covered)

| Option | Candidates excluded | Sites | Objective | Settlements | Urban cells covered | Site-set overlap (Jaccard) |
|---|---|---|---|---|---|---|
| 5 km filter, OSM | 417 | 613 | 1.071 | 2,933 | 343 | 0.737 |
| 5 km filter, KPTCL existing | 559 | 608 | 1.059 | 2,795 | 337 | 0.701 |
| 5 km filter, KPTCL + proposed | 370 | 613 | 1.100 | 3,153 | 348 | 0.777 |
| BESCOM DT screen, 250 m | 1,956 | 611 | 1.008 | 3,583 | 279 | 0.677 |
| BESCOM DT screen, 500 m | 1,837 | 608 | 1.022 | 3,687 | 283 | 0.696 |
| Urban = K-GIS ULB | 0 | 643 | 0.700* | 3,907 | 314 of 7,464 | 0.599 |

\* The ULB objective is not comparable: the urban family grows from 718 to 7,464 gap cells.

**Urban basis.** Urban cells go from 1,493 to 8,696, gap cells from 718 to 7,464, and norm car sites from 1,942 to 8,688. 1,328 of the proxy cells lie inside ULBs and 165 outside. ULB limits include rural tracts (town panchayats alone cover 2,518 km²), so this is a literal reading of S33 over jurisdictions, not built-up area. It stays an option.

**Attribution of the 620 baseline sites:**
- ESCOM: BESCOM 164, HESCOM 137, GESCOM 103, MESCOM 85, none 131 (127 of these in CESC districts).
- BESCOM DT screen (default labels): pass 41, fail 123, no data 456.
- 386 sites lie inside a ULB and 10 inside a KIADB estate.

## 4. Tests run (real results)

| Check | Result |
|---|---|
| `build_phase1_layers --check` | all 6 unchanged |
| `node tests/js/parity.mjs` | **133/133** (29 new: Python = browser site set, objective and exclusions for every grid basis + 5 km filter, DT 250/500 m and both urban bases; requirement under ULB 8,688 = Python) |
| `node scripts/qa_scenario_workspace.mjs` | 39/39 configurations (4 new: C35–C38), 295/295 checks, 17/17 phase tests, 0 console errors, responsive OK; C37/C38 screenshots inspected (layers, legend and tooltips render) |
| `node scripts/qa_site.mjs` (after `build_site.py`) | 57/57 |
| `unittest test_phase1_integration` | 10 OK |
| `test_study_freshness`, `test_dynamic_engine`, `test_model_repair_round2` (with the above) | 32 OK |
| `test_gap_closure`, `test_prediction_integration`, `test_capacity_model`, `test_demand_evidence`, `test_population`, `test_supply_evidence`, `test_timing_evidence` | 80 OK |
| `test_prediction_engine`, `test_prediction_gap_closure`, `test_model_repair`, `test_geography_grid_evidence`, `test_planning_slice` | 84 OK |
| `test_site_build` | 5 OK |

### Rebuilt

- pipeline (`outputs/prediction`);
- bundle (7.0 → 9.1 MB);
- all 13 stamped studies (12 existing plus the new Phase 1 study; the equity sweep values are unchanged);
- `dist/`.

**Not run:** the full unit suite (known environment failures: missing S13 files and `data/metadata`).

## 5. Limitations

All of these are also logged in `OUTSTANDING_SHORTCOMINGS.md`.

**Grid layers**
- Grid layers give distance and nameplate only. No substation MVA, feeder or DT loading, or headroom is published.
- The DT layer misses most of Bengaluru's core: 192 of 539 BESCOM sections have no DTs.
- The DT rating unit is not stated.
- CESC is absent from the ESCOM boundaries, so 131 of 620 sites have no section.
- Proposed KPTCL stations have no dates.

**Urban and industrial layers**
- ULB boundaries are not a gazette notification.
- The KIADB estate flag is display and attribution only.

**Data terms and coverage**
- The K-GIS reuse terms are not stated and need KSRSAC confirmation.
- The economic-activity rasters (GHSL, VIIRS) were not connected: no validated demand link.
