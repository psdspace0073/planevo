# Intelligence Lookup: data availability and integration report

Date: 2026-12-14. Author: T2 (Claude Code), at the owner's request. Audience: the project owner, not the prototype. None of these statuses appears in the interface.

## What was built

- **Placement.** "Lookup" is a button in the Scenario Workspace action bar, beside Compare mode, Saved plans and History. It opens a dedicated full-width view (`src/modules/lookup.js`), closed with Close or Esc. Opening Lookup closes Compare mode and the reverse, so only one is open at a time.
- **Hierarchy** (from `mermaid-diagram (3).png`):
  - the geography selector, which stays selected when the category or metric changes;
  - ten categories A–J as sibling buttons;
  - the selected category's metrics as sibling buttons, each showing the diagram's output types;
  - under G, the five nested groups as siblings, each revealing its own metrics;
  - the selected metric's result view.
  - That is 87 metrics: A 8, B 7, C 6, D 9, E 6, F 6, G 26 (5 + 4 + 5 + 6 + 6), H 6, I 4, J 9.
- **Data.** Lookup reads the workspace's baseline engine run: default settings, computed once at start-up. It also reads the bundle and `outputs/lookup/lookup_layers.json`. It never reads `state.params` or `state.out`, never runs the engine and never calls `setParam`. Editing a scenario therefore cannot change it, and QA confirms it cannot change the scenario.
- **Map.** It reuses the workspace map (`createScenarioMap`). A small generic hook was added in `scenario-map.js`:
  - `data.lookup`: the selected-geography outline, the corridor, the drawn circle, metric points, a legend group and click-to-pick;
  - `valueSpec()`: a per-unit choropleth using the existing quantile classes.
  - No second mapping system was added.
- **New packed tables.** `src/evinfra/analysis/build_lookup_layers.py` writes `outputs/lookup/lookup_layers.json` (1.0 MB) from existing processed files, without downloading anything:
  - S23 OSM amenities in five groups;
  - S72 commercial premises;
  - S18/S19 BEE operator names and charger standards per site, joined to the bundle's site ids on identical coordinates (6,056 sites; 14 BEE rows not joined);
  - S09 Census 2011 district figures;
  - S68 BESCOM transformer counts per Census district, ULB and KIADB estate. The counts use point-in-polygon on the bundle's polygons; 159 of 119,734 transformers fall outside every district polygon.
- **External datasets integrated:** none. Every result comes from data already in the project.

## Geography: how the diagram was read

The diagram's "GEOGRAPHY DROPDOWN" box has a node-id collision. Five of its option nodes are drawn with labels of category G's nested groups ("Land Use & Distribution", "Population & Settlement Profile", "Urbanisation & Built Environment", "Public & Civic Amenities", and possibly "Commercial & Retail Activity"). Their child nodes still name the geography lists: "Available highways and corridors", "Available industrial estates", "Draw or select map area", "BESCOM / MESCOM / HESCOM / GESCOM / CESC", "Available districts" and "Available towns". I implemented the six geographies those lists name. Please confirm, or send the Mermaid source if the labels were meant otherwise.

| Geography | List offered | Membership rule | Valid subdivisions (shown as a breakdown with total) |
|---|---|---|---|
| District | 29 engine district units (Census 2011 districts; Ballari + Vijayanagar and Kolar + Chikkaballapura are single units because RTO registrations are only known at that grouping) | unit index where the record has one, else point in the unit's Census polygons | the unit's Census 2011 districts, only where it has two (Kolar + Chikkaballapura), and only for data recorded at that level (Census, point data) |
| Town | 317 K-GIS ULB names (339 outlines merged by name) | point in the ULB outline | none: one aggregate number |
| Industrial estate | 274 KIADB estates | point in the estate outline | none |
| Electricity distribution company | BESCOM, MESCOM, HESCOM, GESCOM as the engine's `escomAreas()` (district units where most K-GIS ESCOM sections fall); CESC = the five units no K-GIS section reaches (Mysuru, Mandya, Chamarajanagara, Kodagu, Hassan, as the bundle's own limitation note names them) | whole district units | its district units |
| Highway or corridor | 213 engine corridors (NH/SH names) | listed sites use the bundle's corridor link; other points within `norms.corridor_buffer_km` (1 km) of the corridor's road samples | the district units it crosses |
| Custom map area | click on the map to set a centre, radius 2/5/10/25/50 km | straight-line distance | none |

- "Draw or select map area" is implemented as a click-placed circle. Free-hand polygon drawing was not built: it would need new map interaction code, and the circle answers the same question. It could be added later.
- Metrics recorded only for district units are not divided among towns, estates, corridors or drawn areas. These are VAHAN registrations (RTO level, summed through the verified crosswalk), demand estimates, Census 2011 figures and Udyam employment. For such a geography the result says why and asks for a District or a distribution company.

## Status legend (report only)

**Integrated**: implemented from existing data. **Partially Available**: only the defensible part is implemented, with the limits stated in the view. **Easy to Integrate**: not implemented, but a local source exists and extraction is short. **On Hold**: no defensible data is held; the view says so in a sentence and shows no number.

## Metric-by-metric

| # | Category | Metric (diagram output) | Status | Dataset, source or calculation | Geographic resolution | Missing information / limitations | External source required | Integrated by Claude | Alternative shown | Reason held back |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 | Charging Infrastructure | Number of charging locations (NUMBER) | Integrated | Engine supply stage (BEE + OCM + OSM matched within 100 m), baseline | point: all geographies | listed ≠ operational | no | yes | — | — |
| A2 | Charging Infrastructure | Operator-wise distribution (MAP+TABLE) | Partially Available | S18/S19 BEE `cpo_name` joined to bundle sites | point | operators only for BEE-listed sites; OCM/OSM-only shown as "no operator"; names uncleaned | no | yes | — | OCM operator titles not packed (could be added from S13) |
| A3 | Charging Infrastructure | Public charging supply (NUMBER/TABLE) | Integrated | site charger counts and BEE rating values by class; practical capacity (layered model) for unit geographies | point; capacity per district unit | BEE ratings have no stated unit; capacity is modelled | no | yes | — | — |
| A4 | Charging Infrastructure | Number of charging points (NUMBER) | Integrated | sum of per-class charger counts | point | classes present without a count are reported separately, not guessed | no | yes | — | — |
| A5 | Charging Infrastructure | Source-wise distribution (TABLE) | Integrated | evidence grade A/B/C (lists a site appears in) | point | — | no | yes | — | — |
| A6 | Charging Infrastructure | Power rating distribution (MAP+TABLE) | Partially Available | highest BEE rating value per site | point | no stated unit (read as kW by the engine); OCM/OSM sites without ratings counted as "no rating" | no | yes | — | — |
| A7 | Charging Infrastructure | Connector distribution (TABLE) | Partially Available | S18 BEE `charger_type` per row (charger standard) | point | BEE sites only; it is the charger standard per row, not a connector inventory; spellings kept as written | no | yes | — | OCM connection types not packed |
| A8 | Charging Infrastructure | Infrastructure concentration (MAP) | Integrated | listed sites layer + locations per 1 lakh people by unit | point / unit choropleth | — | no | yes | — | — |
| B1 | EV Population & Registrations | New EV registrations (NUMBER/GRAPH) | Integrated | engine unit `last12` (VAHAN S26/S29); annual RTO sums from `outputs/web/observed_demand.json` | RTO → district unit (verified crosswalk); not towns/estates/corridors/areas | unpublished RTO-months blank, not zero; 2026 partial | no | yes | — | not shown below district unit (RTO level) |
| B2 | EV Population & Registrations | Total registered EVs (NUMBER) | Partially Available | cumulative registrations 2003–2026-09 by unit | district unit | no deregistration data: registered stock, not vehicles on the road | VAHAN deregistrations (not public) | yes | — | — |
| B3 | EV Population & Registrations | EV population distribution (MAP) | Integrated | cumulative registrations choropleth | district unit | as B2 | no | yes | — | — |
| B4 | EV Population & Registrations | EV share by vehicle category (GRAPH) | Integrated | cumulative by S46 segment | district unit | as B2 | no | yes | — | — |
| B5 | EV Population & Registrations | EVs by vehicle category (TABLE/GRAPH) | Integrated | as B4 | district unit | as B2 | no | yes | — | — |
| B6 | EV Population & Registrations | Historical registrations (GRAPH) | Integrated | annual published RTO sums 2022–2026, line chart; partial year marked | district unit | publication gaps listed; pre-2022 per-RTO years not in this file | no | yes | — | — |
| B7 | EV Population & Registrations | Registration growth (GRAPH) | Integrated | year-on-year change, full years only | district unit | partial years excluded | no | yes | — | — |
| C1 | Current Charging Demand | Estimated public charging demand (NUMBER) | Integrated | engine unit demand (car + light EV), kWh/day | district unit (registering office) | estimate, not sessions or metered energy | no | yes | — | not divided below district unit |
| C2 | Current Charging Demand | Estimated current charging demand (NUMBER) | Partially Available | fleet × km/day × kWh/km (engine factors), all charging locations | district unit | five modelled segments only; buses and goods depot-charged and excluded; km/day outside Bengaluru assumed | no | yes | — | — |
| C3 | Current Charging Demand | Demand relative to existing supply (GRAPH) | Integrated | engine demand ÷ practical capacity, car and light EV | district unit | modelled capacity; light-EV supply incomplete | no | yes | — | — |
| C4 | Current Charging Demand | Demand by vehicle category (TABLE/GRAPH) | Integrated | fleet × engine factors × public share | district unit | estimate | no | yes | — | — |
| C5 | Current Charging Demand | Demand concentration (MAP) | Integrated | engine `demandCar` choropleth | district unit | estimate | no | yes | — | — |
| C6 | Current Charging Demand | EV-to-charger ratio (NUMBER/TABLE) | Integrated | cumulative EVs ÷ listed charging points | district unit | not an adequacy measure (most 2W charge at home) | no | yes | — | — |
| D1 | Infrastructure Gap & Shortage | Population outside charger access (NUMBER/TABLE) | Integrated | engine `access.under` × settlement population (WorldPop 2025, census-scaled) | settlement point: all geographies | modelled population; access = car-capable listed site within 10 km road-equivalent | no | yes | — | — |
| D2 | Infrastructure Gap & Shortage | Current infrastructure deficit / surplus (NUMBER) | Integrated | engine demand − practical capacity; extra chargers | district unit | modelled | no | yes | — | — |
| D3 | Infrastructure Gap & Shortage | Urban charging gaps (MAP+TABLE) | Integrated | engine urban 1 km cells without a site, by ULB | 1 km cell | listed supply | no | yes | — | — |
| D4 | Infrastructure Gap & Shortage | EV-to-public-charger ratio (NUMBER/TABLE) | Integrated | as C6, public-access chargers only | district unit | as C6 | no | yes | — | — |
| D5 | Infrastructure Gap & Shortage | Areas without nearby chargers (MAP) | Integrated | under-served settlements layer + people beyond access choropleth | settlement / unit | as D1 | no | yes | — | — |
| D6 | Infrastructure Gap & Shortage | Infrastructure redundancy (MAP) | Integrated | single points of failure (live) + bundle back-up candidates | point | baseline supply | no | yes | — | — |
| D7 | Infrastructure Gap & Shortage | Settlements outside charger access (TABLE+MAP) | Integrated | settlements with `access.under`, population, distance | settlement point | OSM settlement completeness | no | yes | — | — |
| D8 | Infrastructure Gap & Shortage | Highway charging gaps (MAP+TABLE) | Integrated | engine corridor-gap samples by highway | 1 km road sample | spacing norm is a secondary-report value; no traffic data | no | yes | — | — |
| D9 | Infrastructure Gap & Shortage | Single-point-of-failure locations (MAP+TABLE) | Integrated | bundle `critical_sites` (50) + live map layer | point | table lists the bundle's top 50 | no | yes | — | — |
| E1 | Geographic Coverage & Accessibility | Settlements covered (NUMBER/TABLE+MAP) | Integrated | settlements not under-served | settlement point | as D1 | no | yes | — | — |
| E2 | Geographic Coverage & Accessibility | Population within access distance (NUMBER/TABLE) | Integrated | as D1, complement | settlement point | modelled population | no | yes | — | — |
| E3 | Geographic Coverage & Accessibility | Coverage by charger type (MAP+TABLE) | Integrated | settlements within threshold/detour (straight line) of any / car / DC / light-EV listed site | settlement point | straight-line equivalent of the engine's road-equivalent rule | no | yes | — | — |
| E4 | Geographic Coverage & Accessibility | Population outside access distance (NUMBER/TABLE) | Integrated | as D1 (the diagram lists both) | settlement point | — | no | yes | — | — |
| E5 | Geographic Coverage & Accessibility | Settlements not covered (NUMBER/TABLE+MAP) | Integrated | as D7 | settlement point | — | no | yes | — | — |
| E6 | Geographic Coverage & Accessibility | Geographic area within access distance (NUMBER/MAP) | Partially Available | populated 2 km WorldPop display cells whose centre is within reach | 2 km cell | approximation at cell resolution, populated cells only; not for corridors (no area) | no | yes | — | exact buffer-union area not computed |
| F1 | Electricity & Grid Data | BESCOM transformer data (MAP+TABLE) | Partially Available | S68 BESCOM DTs counted by rating class per Census district, ULB, KIADB | district/DISCOM/town/estate | BESCOM only; rating unit not stated; nameplate only, no loading; not for corridors or drawn areas (counts not packed per point) | other ESCOMs' DT data | yes | — | point-level DTs (119,734) not shipped to keep the site small |
| F2 | Electricity & Grid Data | Substations in selected region (MAP+NUMBER) | Integrated | K-GIS KPTCL substations (S68) | point | layer holds 1,158 existing vs KPTCL report 1,437; no MVA or loading | no | yes | — | — |
| F3 | Electricity & Grid Data | Recorded grid constraints (MAP+TABLE) | On Hold | — | — | no ESCOM feeder/DT loading data; `grid.constrained` is an empty officer input | ESCOM loading data (request) | no | none | no recorded constraint exists in the project |
| F4 | Electricity & Grid Data | Substations near charging locations (MAP+TABLE) | Integrated | bundle `kptcl_km` per listed car-capable site, distance bands | point | distance is not capacity | no | yes | — | — |
| F5 | Electricity & Grid Data | Nearby 11 kV cable infrastructure (MAP+TABLE) | Partially Available | candidate premises' distance to BESCOM UG 11 kV cable (`ugM`, S69) | point (BESCOM area) | measured at candidate premises, not at existing chargers; underground only | no | yes | candidate premises instead of chargers, labelled | charger-level cable distance not packed (could be computed with the S69 builder) |
| F6 | Electricity & Grid Data | Grid infrastructure around chargers (MAP+TABLE) | Partially Available | per site: KPTCL and OSM substation distance, K-GIS ESCOM section | point | location context only, no headroom; CESC has no sections | no | yes | — | — |
| G1.1 | Additional Urban & Area Statistics / Land Use & Distribution | Residential land share (NUMBER/MAP) | On Hold | — | — | no land-use map held | a land-use/LULC layer (e.g. KSRSAC, Bhuvan LULC) | no | none | no defensible source in the project |
| G1.2 | Land Use & Distribution | Industrial land share (NUMBER/MAP) | Partially Available | KIADB estate outline area ÷ geography area | polygon | KIADB estates only: a lower bound of industrial land; estates counted by centre | LULC for full industrial land | yes | — | — |
| G1.3 | Land Use & Distribution | Vacant land share (NUMBER/MAP) | On Hold | — | — | no vacancy data; government-land parcels record ownership, not vacancy | LULC / revenue records | no | none | — |
| G1.4 | Land Use & Distribution | Institutional land share (NUMBER/MAP) | On Hold | — | — | no land-use map | LULC | no | none | — |
| G1.5 | Land Use & Distribution | Commercial land share (NUMBER/MAP) | Partially Available | GHSL non-residential built-up surface share (S69) | 2 km grid | mixes commercial, industrial and public buildings; modelled | LULC | yes | GHSL non-residential built-up, labelled as not commercial land | — |
| G2.1 | Population & Settlement Profile | Total population (NUMBER/TABLE) | Integrated | WorldPop 2025 settlement allocation (census-scaled); Census 2011 total shown alongside for districts | settlement point | modelled; a town includes its assigned surroundings | no | yes | — | — |
| G2.2 | Population & Settlement Profile | Households (NUMBER/TABLE) | Integrated | Census 2011 households (S09) | Census 2011 district | 2011 only; not below district | no | yes | — | not divided below district |
| G2.3 | Population & Settlement Profile | Settlement count (NUMBER/TABLE) | Integrated | OSM place nodes; Census 2011 inhabited villages shown for districts | point | OSM completeness | no | yes | — | — |
| G2.4 | Population & Settlement Profile | Population growth (GRAPH) | On Hold | — | — | one vintage per source; Census 2011 vs WorldPop 2025 not comparable | Census 2001 PCA (district totals, public) — Easy to Integrate for districts | no | none | a growth figure from mismatched sources would mislead |
| G3.1 | Commercial & Retail Activity | Retail establishments (NUMBER/TABLE) | Partially Available | S72 retail centres + markets (OSM) | point | large premises only, not all shops | Economic Census / shop registrations | yes | — | — |
| G3.2 | Commercial & Retail Activity | Number of malls (NUMBER/TABLE) | Partially Available | S72 `mall` (OSM) | point | OSM completeness | no | yes | — | — |
| G3.3 | Commercial & Retail Activity | Shopping centres (NUMBER/MAP) | Partially Available | S72 mall + retail centre | point | as above | no | yes | — | — |
| G3.4 | Commercial & Retail Activity | Commercial area (NUMBER/MAP) | Partially Available | GHSL non-residential built-up (as G1.5) | 2 km grid | not commercial floor area | property-tax / floor-area data | yes | GHSL non-residential built-up, labelled | — |
| G3.5 | Commercial & Retail Activity | Mall density per area / population (NUMBER/MAP) | Partially Available | malls ÷ area and ÷ WorldPop | point / polygon | OSM completeness; modelled population | no | yes | — | — |
| G4.1 | Urbanisation & Built Environment | Urban population (NUMBER/TABLE) | Integrated | Census 2011 urban population + towns | Census 2011 district | 2011 only; not below district | no | yes | — | — |
| G4.2 | Urbanisation & Built Environment | Urban population share (NUMBER/GRAPH) | Integrated | Census 2011 urban ÷ total, with state | Census 2011 district | 2011 only | no | yes | — | — |
| G4.3 | Urbanisation & Built Environment | Population density (MAP) | Integrated | WorldPop 2 km density layer + people/km² | 2 km grid / polygon | modelled | no | yes | — | — |
| G4.4 | Urbanisation & Built Environment | Built-up area (NUMBER/MAP) | Partially Available | GHSL non-residential built-up | 2 km grid | homes not included (GHSL total built-up not packed) | GHSL total built-up (BUILT-S) from the same release — Easy to Integrate | yes | non-residential built-up, labelled | — |
| G4.5 | Urbanisation & Built Environment | Built-up area share (NUMBER) | Partially Available | as G4.4 ÷ area | 2 km grid | as above | as above | yes | as above | — |
| G4.6 | Urbanisation & Built Environment | Built-up area trend (GRAPH) | Partially Available | GHSL non-residential 2010 vs 2020 | 2 km grid | two epochs; non-residential only | as above | yes | as above | — |
| G5.1 | Public & Civic Amenities | Educational institutions (NUMBER/MAP) | Partially Available | S23 OSM amenity school/college/university/kindergarten | point | OSM completeness unknown | UDISE+/AISHE (official lists) | yes | — | — |
| G5.2 | Public & Civic Amenities | Public facility density (MAP) | Partially Available | OSM education, health, government, entertainment points per km² | point | as above | no | yes | — | — |
| G5.3 | Public & Civic Amenities | Hospitals and healthcare facilities (NUMBER/MAP) | Partially Available | OSM hospital/clinic/doctors/dentist | point | as above | NHM/HMIS facility list | yes | — | — |
| G5.4 | Public & Civic Amenities | Parks and recreation spaces (NUMBER/MAP) | Easy to Integrate | (not extracted) OSM `leisure=park` in the local S21 extract | — | the project's OSM extracts hold amenity points only | none: local S21 + existing `osm_pbf` reader | no | none | needs a new OSM extraction pass; out of this task's scope |
| G5.5 | Public & Civic Amenities | Government offices (NUMBER/MAP) | Partially Available | OSM townhall/courthouse/police/post office/public building/fire station | point | OSM completeness; `office=government` not extracted | K-GIS government buildings (S69 has distances only) | yes | — | — |
| G5.6 | Public & Civic Amenities | Sports and entertainment facilities (NUMBER/MAP) | Partially Available | OSM cinema/theatre/events venue/arts centre | point | sports grounds and stadiums not extracted | local S21 `leisure=sports_centre/stadium/pitch` — Easy to Integrate | yes | entertainment venues only, labelled | sports part held |
| H1 | Mobility & Activity Centres | Metro stations (MAP+NUMBER) | Integrated | K-GIS public premises `metro_station` (S69) | point | phase label only; operation unverified | no | yes | — | — |
| H2 | Mobility & Activity Centres | Bus terminals and depots (MAP+NUMBER) | Integrated | K-GIS STU bus terminals and depots; OSM bus stations shown separately | point | possible overlap between K-GIS and OSM | no | yes | — | — |
| H3 | Mobility & Activity Centres | Distance to nearest transport hub (NUMBER/TABLE) | Partially Available | settlement → nearest K-GIS railway/metro/bus terminal, population-weighted | settlement point | straight line; airports not held | no | yes | — | — |
| H4 | Mobility & Activity Centres | Railway stations (MAP+NUMBER) | Integrated | K-GIS `railway_station` | point | no service or passenger data | no | yes | — | — |
| H5 | Mobility & Activity Centres | Airports (MAP+NUMBER) | Easy to Integrate | (not extracted) OSM `aeroway=aerodrome` in local S21 | — | no airport layer in the project | none: local S21 | no | none | needs a new extraction pass |
| H6 | Mobility & Activity Centres | Major transport hubs (MAP+NUMBER) | Partially Available | K-GIS railway + metro + STU bus terminals | point | airports missing | as H5 | yes | — | — |
| I1 | Employment & Employment Activity | Employment concentration (MAP) | Partially Available | Udyam MSME employment by district unit (Economic Survey 2025-26) | district | registered MSMEs only | PLFS / Economic Census | yes | — | — |
| I2 | Employment & Employment Activity | Office and business centres (MAP+NUMBER) | Partially Available | S72 office/IT parks (OSM) | point | named parks with footprint only | no | yes | — | — |
| I3 | Employment & Employment Activity | Employment centres (MAP+NUMBER) | Partially Available | KIADB estates + S72 office parks | point/polygon | no worker counts | no | yes | — | — |
| I4 | Employment & Employment Activity | Estimated employment (NUMBER/TABLE) | Partially Available | Udyam MSME employment and units | district | not total employment | PLFS / Economic Census | yes | registered MSME employment, labelled | — |
| J1 | Charger Financials | Cost per charger / charging point (NUMBER) | Partially Available | BEE revised benchmark costs Oct 2025 (config) | statewide | benchmark, not recorded prices | procurement records | yes | official benchmark, labelled | — |
| J2 | Charger Financials | Recorded charger equipment costs (NUMBER/TABLE) | On Hold | — | — | no recorded costs held | CPO/agency procurement records | no | none | — |
| J3 | Charger Financials | Recorded operating and maintenance costs (NUMBER/TABLE) | On Hold | — | — | none held | CPO accounts | no | none | — |
| J4 | Charger Financials | Subsidy sanctioned / released (NUMBER/TABLE) | Partially Available | S49 parliamentary answers: FAME-II 788 installed, PM E-DRIVE 1,571 allocated (`outputs/web/charger_counts.json`) | statewide | station counts, not amounts; not by district | MHI/BEE sanction letters | yes | station counts, labelled | amounts not held |
| J5 | Charger Financials | Installation and civil-work costs (NUMBER/TABLE) | Partially Available | engine upstream estimate (ESCOMs SR 2025-26) for the reference site | statewide | estimate; 0.5 km line extension assumed | project DPRs / demand notes | yes | estimate, labelled | — |
| J6 | Charger Financials | Recorded public and private investment (NUMBER/TABLE) | On Hold | — | — | Budget 2026-27 (₹777 crore, 1,250 stations) is an announcement | expenditure records | no | none | — |
| J7 | Charger Financials | Cost per kW (NUMBER) | Partially Available | reference site cost ÷ connected kW (engine) | statewide | modelled | as J2/J5 | yes | modelled, labelled | — |
| J8 | Charger Financials | Operator-wise charging tariffs (TABLE) | On Hold | — | — | KERC EV tariff is the ESCOM→operator tariff, not the driver price | CPO tariff sheets / app scrape (terms permitting) | no | none | — |
| J9 | Charger Financials | Recorded charging revenue (NUMBER/TABLE) | On Hold | — | — | BESCOM FY24 EV sales are energy (MU), not revenue | CPO accounts | no | none | — |

Totals (87 metrics): Integrated 41, Partially Available 34, Easy to Integrate 2 (G5.4 parks, H5 airports; the sports half of G5.6 is the same easy extraction), On Hold 10 (F3, G1.1, G1.3, G1.4, G2.4, J2, J3, J6, J8, J9).

## How unsupported results look in the prototype

- No status badge, warning label or progress indicator appears.
- A metric with no defensible data shows one plain sentence saying what is not recorded. It shows no value, no zero and no empty chart or map.
- A metric recorded only at a coarser level, selected for a smaller geography, shows the reason and names the geographies where it is available.
- A supported metric with no records inside a small area says "No record of this kind falls inside the selected area."
- Every result carries a nature tag (Recorded, Observed, Derived, Estimated or Modelled), its reference period and source, and an "About these figures" note with its limits.

## Tests run (2026-12-14)

- `node scripts/qa_lookup.mjs`: 25/25. It checks:
  - placement;
  - that the view opens;
  - 10 sibling categories, 5 G groups, per-category and per-group metric counts and 87 metrics;
  - that the geography persists;
  - every metric for 8 geographies (two districts, BESCOM, CESC, Mysuru town, an estate, a corridor, a drawn circle): outputs or a reason, with no NaN or status words;
  - output types in a 10-metric spot check;
  - subdivision tables (MESCOM, Kolar + Chikkaballapura households) and a single number for a town;
  - that registrations are refused for a town;
  - people beyond access equals the engine baseline;
  - the custom-area click;
  - that the scenario settings and results are unchanged;
  - Esc, Compare mode and Saved plans;
  - no JS errors.
  - Screenshots are in `outputs/lookup/qa/`.
- `python -m unittest tests.unit.test_lookup_layers`: 3/3.
- Regression:
  - `qa_basemap` 20/20. It first failed 4 checks, because the Lookup map came before the workspace map in the DOM; fixed by appending Lookup last.
  - `qa_design_system` 26/26, after raising its page-transition wait to 3.6 s for the curtain that was lengthened to about 3 s.
  - `qa_portion7` 21/21 and `qa_portion8` 19/19.
  - `qa_portion4_completion` 25/26: its assistant step fails because the assistant reports "Gemini is not set up" in the test server, which is unrelated to Lookup.
- Build:
  - `build_site.py` run; `--check` reports up to date;
  - `test_site_build` OK;
  - `qa_site` 42/42;
  - Lookup checked in `dist/` opened from disk.

## Open points for the owner

1. Confirm the geography reading above, given the label collision in the diagram.
2. G5.4 parks, G5.6 sports and H5 airports can come from the local S21 OSM extract with the existing `osm_pbf` reader. Charger-level 11 kV cable distances (F5) can come from the S69 builder. Say if you want them.
3. Free-hand polygon drawing for the custom area is not built; the click-placed circle is.
