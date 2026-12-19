# Data dictionary: prediction engine inputs and outputs

Validation fields (coverage, rows, missingness, duplicates, coordinates) are recomputed on every run in `outputs/prediction/data_audit.json`. The figures below are from the 4 December 2026 run.

- **Status vocabulary:** `observed`, `derived`, `modelled`, `assumption`, `scenario_unvalidated`.
- **Coordinates:** WGS84 longitude/latitude (EPSG:4326).
- **Money:** INR lakh (1 lakh = 100,000).

## 1. Inputs (read, never modified)

| ID | File | Publisher / basis | Geography, period | Rows | Key fields and units | Limitations |
|---|---|---|---|---|---|---|
| S35 | `data/processed/S35_ka_bev_rto_class_month.csv` | Derived from VAHAN dashboard exports S29 (MoRTH), retrieved 26 Oct 2026, fuel = ELECTRIC(BOV) + PURE EV | Karnataka, 66 offices with registrations; Jan 2022 – Sep 2026 (57 months, none missing) | 14,445 non-zero cells; 0 duplicate keys; 0 negatives | `month_end_date`, `rto_code`, `vehicle_class`, `bev_registrations` (count of new registrations) | Registering office, not where vehicles are used. Absent cells are published zeros. Recent months are revised upward after month end |
| S26 | `data/processed/S26_karnataka_ev_registrations_rto_month.csv` | Derived from India Data Portal S24 (ODC-BY) | 67 RTOs, 57 months | 3,819 | `ev_bov_plus_pure_published`, `rto_has_rows_in_month` | 33 RTO-months unpublished (kept blank). Cross-check only |
| Crosswalk | `configs/ka_rto_district_crosswalk.csv` | Transport Department Annual Report 2021-22 (S30), Tables 27–29; sums verified (S31) | 67 RTOs → 29 units (61 single, 6 in two combined units) | 67 | `rto_code_vahan`, `lgd_district_code` (`;` joins combined units), `status` | FY2021-22 grouping; later jurisdiction changes not checked |
| S18 | `data/processed/S18_karnataka_bee_pcs_rows.csv` | BEE public charging station list (S15 PDF, data to 26 Oct 2025), extracted | Karnataka, 8,246 rows | 8,246 (8,232 valid coordinates; 6 lat = lon; 8 outside polygons) | `charger_type` (connector standard), `charger_rating_value` (**no unit stated**), `connector_count`, `site_id`, `operational_status` (always blank) | A row is a charger entry, not a station. Listed is not operational. 2,377 rows in exact-duplicate groups are flagged and kept |
| S19 | `data/processed/S19_karnataka_bee_pcs_sites.csv` | Derived from S18 | 6,056 distinct valid coordinates | 6,056 | `site_id`, `site_cluster_25m` (4,636 clusters) | Same coordinate is one site; sites within 25 m are clustered, not merged |
| S11 | `data/processed/S11_karnataka_charger_inventory.csv` | OpenStreetMap (ODbL), Overpass 25 Oct 2026 | Karnataka | 67 | `compat_motorcar`, `access_class` | No socket tags; volunteer data |
| S13 | `outputs/gap_analysis/charging_inventory.json` → `sources.OCM.records` | Open Charge Map snapshot 29 Nov 2026 (CC BY 4.0 / CC0 per record) | Karnataka (386 of 407 responses) | 386 | connector `type`, `quantity`, `power_kw_as_reported`, `usage_type`, `reported_status` (crowd-sourced) | Raw S13 JSON is absent from this checkout; the export records its SHA-256 (`a8f77469…`) |
| S23 | `data/processed/S23_osm_ka_*.geojson` | OSM extract S21 (Geofabrik/OSM-FR, 23 Oct 2026), ODbL | Karnataka; `@outside_admin_boundary` flags | roads 82,920; settlements 27,881 (26,512 inside); amenities 46,729; fuel 2,273; parking 2,183; power points 9,194 | `highway`, `ref`, `oneway`; `place`; `amenity`; `brand`/`operator`; `power=substation` | Volunteer mapping density varies by district (e.g. Yadgir amenities). Ways reduced to centroids for point layers |
| S20 | `data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip` | DataMeet Census 2011 districts | 30 Karnataka polygons | 30 | `censuscode`, rings (lon/lat) | Vijayanagar (LGD 738) inside Ballari 2011 |
| S09 | `data/processed/S09_karnataka_district_indicators.csv` | Derived (LGD S06 + Census) | 31 LGD districts | 31 | `lgd_district_code`, `census_2011_district_code` | Used only for code mapping here |
| S33 | `data/raw/S33_mop_evci_guidelines_2024-09-17.pdf` | Ministry of Power, 17 Sep 2024 (BEE copy) | India | — | Clause 11(1) density norms (p. 7), 12(7) heavy-duty (p. 9), Annexure I connectors (p. 14) | Placement norms are advisory ("may be adopted") |
| S34 | `data/raw/S34_mhi_pm_edrive_ev_pcs_operational_guidelines_2025-09-26.pdf`, `..._faq.pdf` | Ministry of Heavy Industries (FAQ last modified 23 Dec 2025) | India | — | Table 2 categories, Tables 3–4 benchmarks (2022), FAQ Q1 (Cat A ≤ 20%), Q6 (Oct 2025 benchmarks, GST excluded) | Eligible is not sanctioned |
| S16 | `data/interim/S16_bee_pcs_rows_all_states.csv` | BEE list, all states | India | 39,641 | `state`, coordinates, `charger_type` | State spellings vary (handled by alias table) |
| S24 | `data/raw/S24_idp_vahan_registrations_by_fuel_type_2026-10-25.csv` | India Data Portal VAHAN (ODC-BY), retrieved 25 Oct 2026 | India; Jan 2022 – Sep 2026 | 563,642 | `state_name`, `rto_code`, `registration_type`, `registrations` | Office HR207 (dealer-named) holds 3.43 M BEV registrations: flagged |

## 2. Outputs (`outputs/prediction/`)

| File | Content | Key fields (type, unit) | Status |
|---|---|---|---|
| `data_audit.json` | Per-input validation | rows, months, duplicates, coordinate classes, policy PDF hash checks | observed |
| `supply_sites.json` | Unified supply layer as `columns` + `rows` | `site_id` (KA-SUP-n), `lat`/`lon` (deg), `grade` (A/B/C), `sources`, `classes`, `car_capable`/`dc_car` (bool), `access`, `census_code`, `unit_key`, `connectors` (count by class), `lineage` (source IDs) | derived |
| `supply_summary.json` | Counts, radius sensitivity, lineage check, per-unit counts | `listed_chargers_by_class` (count; one per BEE row) | derived |
| `demand_forecast.json` | Backtest table (936 rows), scores, selection, tests A/B/F, statewide and segment P10/P50/P90 to 2030-12, 29 district units | `forecast[].p10/p50/p90/model_point` (registrations per month), `cumulative_registrations_at_horizon` (registrations since 2022-01) | modelled / scenario_unvalidated; private car and e-auto beyond month 12 provisional (`long_horizon_trend`) |
| `gap_layers.json` | G1–G5 runs over the parameter grid, segments (no geometry), gap cells, district roll-up, rank stability | `gap_km` (centreline km), `compliant_share` (0–1), `share_beyond` (0–1) | derived |
| `gap_segments.geojson` | 605 DC-corridor gap segments (MultiLineString) at S = 20 km | `corridor`, `gap_km`, `sites_needed_one_side`, `district_midpoint` | derived |
| `requirements.json` | Energy requirement (5 scenarios × 3 horizons), norm requirement, max rule, tornado, unit region states and shortage dates | `demand_kwh_day`, `listed_capacity_kwh_day` (kWh/day), `additional_chargers` (count) | modelled + assumption |
| `pmedrive_costing.json` | Category A/B/C cost split, sensitivity, superseded 2022 comparison | `total_project_cost`, `eligible_subsidy_modelled`, `public_cost`, `operator_contribution` (INR lakh) | modelled |
| `portfolio.json` | Candidates, both modes' portfolios with measures and baselines, budget curve, sensitivity, site cards | `sites[mode][]`: `proposal_id`, `osm_id`, `reason`, `pm_edrive_category_modelled`, `cost_inr_lakh`, `confidence_rubric`, `stability_selection_frequency`, `drops_out_under`, `tier` | modelled |
| `portfolio_sites.geojson` | Efficiency-mode portfolio as points | as above, flattened | modelled |
| `planner_backtest.json` | Per-seed recall, baselines, pooled ratio, bootstrap CI, verdict | `recall` (0–1), `verdict` (PASS/FAIL) | derived |
| `national_indicators.json` | 36 states: BEE rows, BEV registrations as published and excluding flagged offices, ratio | `bee_rows_per_1000_bev_*` (entries per 1,000 registrations) | derived |
| `engine_summary.json` | Headline values for the interface and the documents | see the file | mixed (labelled) |
| `run_manifest.json`, `checksums_sha256.txt` | Output SHA-256, input hashes, entry point | — | — |
| `backtest_preregistration_receipt.json` | Hash of the pre-registered rule, recorded before the first backtest run | `sha256`, `recorded_at_utc` | — |

## 3. Derived vocabularies

| Term | Definition |
|---|---|
| Charger classes | `dc_car` CCS-II; `ac_car` Type 2, Bharat AC-001; `lev` IS-17017-2-6/2-7 and LEV AC; `legacy_dc` Bharat DC-001, CHAdeMO (not car capacity); `car_untyped` OSM motorcar=yes; `unknown` |
| Segments (VAHAN class) | two_wheeler; two_wheeler_hire (MOTOR CYCLE/SCOOTER-USED FOR HIRE); three_wheeler_passenger; three_wheeler_goods; car_private (MOTOR CAR); car_cab (MOTOR CAB, MAXI CAB); bus_goods_other (depot, outside public planning) |
| Crosswalk unit | Key = LGD code(s), e.g. `542;630` (Kolar + Chikkaballapura). Demand is grouped by registering office |
| Urban-proxy cell | 1 km cell with a city/town node, or ≥ 5 S23 amenities within 3 km of an OSM urban place node |
| Under-served settlement | No car-capable public site within 10 km road-equivalent (straight line × 1.3) |
| Modelled PM E-DRIVE category | A government premise, B PSU OMC / STU / municipal (tag evidence), C other or untagged |
