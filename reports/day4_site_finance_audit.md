# Day 4 pre-implementation audit: site selection and financial feasibility

**Audit basis:** Current project source files, Day 3 outputs, map builder and existing frontend were inspected before implementation. No source datasets were modified.

## Geographic resolution and candidate evidence

- S13 contains 386 Karnataka OCM point records; S11 contains 67 OSM mapped charging records. Their coordinates represent existing records, not candidate sites or a complete operational inventory.
- The Day 3 coverage export reports 29 of 30 Census 2011 district polygons with at least one assigned record. Gadag (Census 2011 code 561) has no OCM or OSM record assigned in these snapshots. The point-in-polygon check is the existing checksum-verified map builder's operation. One OCM point remains unassigned to a district polygon.
- This supports one **investigation zone**: the actual Gadag 2011 district polygon, to verify data completeness. It does not support placing a candidate station point, inferring a shortage, or asserting there are no chargers in the district. The polygon is not a current district boundary, and the project has not verified the boundary source licence/retrieval details.
- S19 has coordinate-grouped BEE candidate-site entries, but these are not confirmed unique or operational stations and cannot be treated as land-available candidate sites. S18 has source-entry records, not verified unique assets.

## Join and prioritisation limits

- S26/S24 registrations are by RTO (67 codes, Jan 2022–Sep 2026), with publication gaps. No authoritative RTO polygons or resolved RTO-to-district crosswalk exists. Demand cannot be joined to candidate zones or used for a demand-to-charger ratio.
- S27 is RTO × vehicle class but has no fuel dimension; it cannot provide EV-by-class demand.
- Supported evidence indicators are: source-record presence by 2011 district; separate OCM/OSM record concentration; selected attribute missingness; and no-record zones requiring data verification. A numeric investment ranking, weighted score and ranking sensitivity would imply unsupported demand, access, capacity or suitability information. The implementation will provide a qualitative evidence-verification priority and a separate confidence statement instead.

## Location and infrastructure inputs unavailable

- S23 includes OSM road, power-line and power-point features. It has no traffic counts, verified travel time/access, or grid headroom/connection capacity. Proximity to an OSM power feature is not a grid feasibility result.
- No verified parcel availability, land ownership, lease price, permitting status, charger utilisation, station operations, site-level energy demand, or field validation is present.
- No CEA/ESCOM EV charging-energy data or electricity tariff schedule appropriate for project revenue and procurement modelling was found in the current evidence set.

## Financial modelling policy

The current project does not supply verified charger hardware/civil/connection costs, lease costs, maintenance/software rates, electricity purchase costs, public charging tariffs, financing terms, or utilisation rates. The financial module will therefore use editable **illustrative, unsourced assumptions** solely to demonstrate calculations, with a source register saying that each value is not a verified market input. Conservative/base/optimistic cases are scenarios, not forecasts. Outputs are not bankable and do not establish profitability. Taxes, depreciation, financing, working capital, grid upgrade quotations, and location-specific land terms remain excluded unless provided by the user.

## Project inputs read

`reports/round2_source_of_truth.md`, `reports/recovery_report.md`, `reports/validation_report.md`, `reports/day3_gap_analysis_audit.md`, both JSON files under `outputs/gap_analysis/`, `outputs/web/observed_demand.json`, `outputs/web/evidence_catalogue.json`, `src/maps/build_karnataka_charging_map.py` and its saved outputs, S13/S11/S24/S26/S27/S28 source and derived tables, the current frontend modules, and existing tests.
# Day 4 implementation update — 2026-11-30

## Result

- Added `src/site_selection/build_candidates.py`. It consumes the Day 3 coverage output and reuses the checksum-verifying map builder in memory for boundary geometry. The current rule yields one Gadag Census 2011 district evidence-verification zone. Its geometry is the existing district polygon. There is no generated centroid, point coordinate, parcel selection, demand join, numerical score, investment priority, or shortage claim.
- Added `src/financial_model/build_financial_model.py`. It emits three editable configuration examples and conservative/base/optimistic scenario defaults, each marked illustrative and unsourced. It computes modeled CAPEX, energy, gross revenue, OPEX, operating margin, conditional payback and pre-CAPEX operating break-even, with sensitivity sets. Missing inputs yield incomplete results, not zeroes.
- Added local frontend modules `src/modules/site-selection.js` and `src/modules/financial-model.js`, connected them through the existing app shell, and added focused responsive styling. Existing map, demand and evidence source artifacts were not edited.
- Generated `outputs/site_selection/candidate_analysis.json`, `outputs/site_selection/candidate_zones.geojson`, and `outputs/financial_model/scenario_model.json`. Builders refuse to overwrite different existing outputs.
- Added standard-library tests covering candidate geography/geometry and honesty constraints; calculator formulas, missingness, sensitivity shape and output safety; and frontend-to-export linkage.

## Remaining Day 4 limitations

There is still no field-verified site, RTO-to-district mapping, local traffic/access data, parcel/lease evidence, utility-confirmed grid capacity, validated cost/tariff/utilization inputs, or confirmed Census boundary redistribution licence. The calculator is demonstration arithmetic only; the candidate zone only points to a source coverage gap. Optimization and proposal generation remain out of scope.

## Commands run so far

- `python3 src/site_selection/build_candidates.py` — generated the GeoJSON and left the already-identical analysis JSON unchanged.
- `python3 src/financial_model/build_financial_model.py` — generated the finance model JSON.
- `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests/unit -p 'test_day4_modules.py' -v` — 6 tests passed.
