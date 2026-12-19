# Location-wise population (WorldPop) in the prediction engine

Date: 2026-12-07. Scope: register item C3 (settlement / population weighting), end to end: data, Python engine, browser bundle, browser engine, interface, register, documentation, tests and browser QA.

## 1. Summary

- **Data.** WorldPop R2025A, 2025, India, constrained population counts, CC BY 4.0 (modelled estimate), is now source **S37**.
  - The **100 m** product is the engine input (downloaded by the owner, verified here). The 1 km UN-adjusted product, used first, is kept for comparison (§6a).
  - Output file names carry the resolution, so both builds sit side by side; the config's three `S37_*` inputs choose which one the engine uses.
- **Method.** Every populated pixel inside the OSM Karnataka boundary goes to the nearest in-state OSM settlement within 10 km.
  - Each pixel is counted exactly once.
  - Conservation holds to 0.0 people for both variants.
- **Quality finding.** WorldPop's own district totals diverge strongly from Census 2011:
  - Udupi is 2.71× its 2011 count.
  - Bengaluru Urban is 0.90× (an implied fall).
  - The district rank correlation is 0.75.

  The engine default is therefore **census-scaled**: WorldPop decides where people live *within* each Census 2011 district, and each district total is scaled to its 2011 share of the state. The state total stays WorldPop's 70.87 million.
- **Weightings.** Three options, selectable everywhere:
  - `population` (census-scaled, default)
  - `population_raw` (WorldPop as published)
  - `place_type` (the previous baseline)
- **Demand totals.** VAHAN remains the only source of demand totals. Under every weighting, the requirement and forecast outputs are byte-identical; only locations, priorities and weighted shares move.
- **Baseline.** `place_type` reproduces the pre-population engine exactly, in Python and in the browser (checked against git `c7648ad`).

## 2. Data provenance

| Item | Value |
|---|---|
| Source | WorldPop, University of Southampton: Global2 R2025A v1, `ind_pop_2025_CN_100m_R2025A_v1.tif` (constrained, **not** UN-adjusted) |
| URL | https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/IND/v1/100m/constrained/ind_pop_2025_CN_100m_R2025A_v1.tif |
| Retrieved | 2026-12-07, browser download by the owner (exact time and server Last-Modified not recorded); copied into `data/raw/` byte-identical to the downloaded file |
| Local file | `data/raw/S37_worldpop_ind_pop_2025_CN_100m_R2025A_v1.tif` (+ `.manifest.json`), national file, unfiltered |
| SHA-256 | `f5717c622d79052d4aacf0f67365165575855ba8059375b5d87ea655ed26fa53` (778,106,191 bytes; the size WorldPop's server reported) |
| Format, CRS | GeoTIFF, float32, Deflate with horizontal predictor; EPSG:4326; 3 arc-second pixels (35,040 × 34,507); no-data −99999 |
| Also held | 1 km UN-adjusted file `data/raw/S37_worldpop_ind_pop_2025_CN_1km_R2025A_UA_v1.tif`, SHA-256 `e1887230…6b64`, retrieved 2026-12-07T12:19:22Z (server Last-Modified 2025-08-18) |
| Year, nature | 2025, modelled (top-down disaggregation onto built-up areas); not a census count |
| Licence | CC BY 4.0, attribution required (shown in the interface, source register and bundle) |
| Registered | `configs/source_register.csv` row S37 |

Derived files are new, named by resolution, and never overwritten:
- `data/processed/S37_karnataka_settlement_population_worldpop2025_100m.csv`: 26,512 in-state settlements, raw and census-scaled population, cell count, farthest cell, OSM tag, flag.
- `data/processed/S37_karnataka_population_grid2km_worldpop2025_100m.csv`: 47,278 cells, for the map only.
- `data/processed/S37_summary_worldpop2025_100m.json`: provenance, totals, conservation, district and tag validation, limitations.
- The `_1km` versions of the same three files remain, unchanged.

`data/metadata/` (manifest and checksum registers) is not in this checkout, so the S37 hashes are recorded in the raw manifest, the source register and the S37 summary instead.

## 3. Method

1. **Read.** `src/evinfra/analysis/geotiff.py` streams the GeoTIFF block by block using only the standard library. It supports BigTIFF, tiles or strips, LZW, Deflate and predictors 1–3. Libtiff (through Pillow) is a fast path.
   - Both decoders give identical results on real WorldPop tiles.
   - The reader matches libtiff-written test files exactly.
   - Alignment was verified with two transects:
     - The sea off Mangaluru and Udupi is no-data, and population peaks on the cities.
     - The densest cells sit on Hyderabad.
2. **Clip.** A pixel is kept when its centre lies inside the S23 OSM Karnataka boundary, using an even-odd scanline mask. This is the same boundary that marks settlements in or out of the state. The mask matches a brute-force point-in-polygon on 3,000 random points, including holes and islands.
3. **Allocate.** Each positive pixel goes to the nearest in-state S23 settlement (exact k-d tree, haversine) within 10 km, otherwise to "unallocated". Results:
   - 8,651,178 populated pixels inside the state (of 44.9 million read in the Karnataka window); build time 3 min 12 s.
   - 70,865,107 people allocated; 630 unallocated (398 pixels).
4. **Census scaling (default).** District factor = (Census 2011 district population × 1.1577) ÷ WorldPop district total. The factors range from 0.42 (Udupi) to 1.55 (Bidar). Pixels outside every 2011 polygon but inside the OSM boundary (135,326 people) keep factor 1.
5. **Engine weight.** `access.settlement_weighting` selects which field becomes each settlement's `weight`: `population`, `population_raw` or `place_type`. Every other population figure is reported alongside it.

## 4. Validation

| Check | Result |
|---|---|
| Conservation, raw: inside − allocated − unallocated | 0.0 |
| Conservation, census-scaled | 0.0 |
| Every in-state settlement has exactly one S37 row | yes (26,512; no duplicate IDs) |
| State total vs Census 2011 (61,095,297) | 70,865,736 (×1.160) |
| District ratio 2025 ÷ 2011, raw | median 1.14, range 0.75 (Bidar) – 2.74 (Udupi); rank correlation 0.75 |
| Census-scaled district totals = 2011 share × state ratio | yes (to the 4-decimal stored ratio) |
| OSM population tags (341 in-state settlements) | rank correlation 0.78 (raw) / 0.77 (scaled); median allocated ÷ tag 0.84 / 0.86. Catchments are not administrative areas, so agreement in rank, not equality, is expected. |
| Settlements with no population | 4 (1 hamlet, 1 neighbourhood, 2 quarters), down from 681 at 1 km, where dense city neighbourhood nodes often had no pixel nearer to them than to a neighbour. Flagged `no_worldpop_population_in_catchment`, kept at 0, never imputed. |
| Coordinate ties | 4 groups of settlements at an identical point; the catchment goes to one (listed in the summary). |

**Why census-scaled is the default.** Raw WorldPop puts Bengaluru Urban at 8.67 M against 9.62 M in 2011. That's an implied decline for India's fastest-growing city, while coastal and malnad districts are inflated (Udupi 3.23 M against 1.18 M). Census-scaled puts Bengaluru Urban at 11.14 M and Udupi at 1.36 M. It is still dated (2011 district shares), but it doesn't contradict the census between districts.

## 5. Engine integration

| Layer | Change |
|---|---|
| Config `configs/prediction_engine.json` | inputs S37; `access.settlement_weighting` (default `population`, options `population`, `population_raw`, `place_type`); `access.population_weighting.status` implemented; planner spatial priors gain `population`, `population_raw`; place weights kept as the labelled baseline |
| `ingest.py` | loads S37 (required under population weighting, never a silent fallback) and audits it |
| `gaps.py` | settlement points carry place weight, census-scaled and raw population; access shares report unweighted, place-weighted, population share and people beyond; district roll-ups add population; critical sites ranked under every weighting (exact sums) |
| `planner.py` | equity and efficiency demand use the active weight; sensitivity runs include the other weightings; each site records `underserved_population` |
| `decision.py` | redundancy pool built for any weighting |
| `network.py` | travel-time shares add population |
| `dynamic_bundle.py` | settlements carry `place_weight`, `population`, `population_raw`; redundancy pools for every weighting; 2 km population grid with provenance and validation |
| `engine-core.js` | Phase 2 control `demand.weighting` (register C3) feeding access, planner demand and redundancy; people beyond threshold, people reached per site and portfolio, unit population |
| Interface | KPIs *People beyond access threshold* and *People in under-served settlements reached*; map colours *Population*, *EV registrations per 1,000 people*, *People beyond access threshold*; layer *Population density (WorldPop 2025)*; settlements sized by population with tooltips; "why" text with people; units table; validation tab with provenance, checks, a three-option comparison and the district divergence table |
| Register | `register-coverage.js` C3 is now a control (44 controls, 9 read-only); `PARAMETER_REGISTER.md` C3 row updated |
| Docs | `CLAUDE.md` section; this report |

What population does **not** change, by design:
- statewide and unit demand (VAHAN)
- forecasts
- capacity and requirement
- region states and shortage dates
- costs

## 6. Old vs new outputs

Full detail: `outputs/population/population_weighting_comparison.json`, produced by `python -m evinfra.prediction.population_comparison`, which runs the complete pipeline under each weighting.

| | Efficiency | Equity |
|---|---|---|
| Sites, population vs place type | 384 vs 383; 364 shared (Jaccard 0.90) | 384 vs 382; 356 shared (0.87) |
| Rank correlation of shared sites | 0.95 (median shift 5.5 places) | 0.89 (median shift 7) |
| Added / dropped | +20 / −19 | +28 / −26 |
| People in under-served settlements covered, added vs dropped sites | ≈ 823,000 vs ≈ 528,000 | ≈ 1.21 M vs ≈ 0.73 M |
| Settlements covered, added vs dropped sites | 280 vs 349 | 305 vs 553 |
| Census-scaled vs raw | Jaccard 0.99 | Jaccard 0.95 |

**Explanation.** Population weighting replaces sites that touch many small, thinly populated settlements with sites that reach fewer but larger ones. For example, the highest-ranked added site (unit 545, rank 30) reaches 47 under-served settlements and about 86,200 people; the highest-ranked dropped site (unit 548, rank 24 under place type) reached 58 settlements and about 51,000 people.

**Census-scaled vs raw.** These give almost the same efficiency portfolio (one site differs) because efficiency spreads each unit's VAHAN demand inside the unit, and units are close to districts, so district scaling cancels out. Scaling matters for equity, statewide shares and rankings.

**Other movements:**
- **Access at 10 km:** 51.6% of settlements lie beyond the threshold, unchanged by weighting. By weight that is 49.4% place-weighted against 37.3% population-weighted, or about 26.41 M people (census-scaled). Under-served settlements are smaller than average.
- **Critical sites:** 26 of the top 50 single points of failure are shared between weightings.
- **Redundancy pool:** 34 candidates under population weighting, against 20 under place type. Larger towns rank in more critical-site catchments.
- **Field verification:** unchanged.
- **Pre-registered spatial holdout:** planner ÷ random recall goes from 1.26 (place type) to 1.29 (population, CI 1.22–1.36) and 1.29 (raw). It still **fails** the 1.50 bar. Because the rule was pre-registered with place-type weights, the population figure is a post-hoc check, not a pre-registered result.

## 6a. 1 km vs 100 m input

The engine was first integrated on the 1 km file, then switched to 100 m. Same method, same settlements; only the raster changed.

| | 1 km (UN-adjusted) | 100 m (not UN-adjusted) |
|---|---|---|
| People inside Karnataka | 70,811,250 | 70,865,736 (+0.08%) |
| Settlements with no population | 681 | 4 |
| Settlement populations, rank correlation 1 km vs 100 m | | 0.89 (raw and census-scaled) |
| OSM tag rank correlation (raw) | 0.76 | 0.78 |
| Default efficiency portfolio | 384 sites | 384 sites; 380 shared (Jaccard 0.98) |
| Default equity portfolio | 384 sites | 384 sites; 383 shared (Jaccard 0.99) |
| Holdout ratio (population) | 1.29 (1.2874) | 1.29 (1.2895) |
| Requirement, forecast | | byte-identical apart from input hashes in provenance |

The largest settlement changes are inside cities, where 1 km pixels were wider than the gaps between OSM neighbourhood nodes. For example, Raichur city node 79,300 → 100,500 and Yellukunte neighbourhood (Bengaluru) 26,100 → 6,300, census-scaled. The four efficiency swaps are within units 545, 548 and 542/630; the one equity swap is within unit 538.

## 7. Tests and browser QA (commands and results, 100 m run)

| Command | Result |
|---|---|
| `python -m evinfra.analysis.build_worldpop_population` (100 m) | 3 new `_100m` files; conservation ok (raw and scaled); 3 min 12 s |
| `python -m evinfra.analysis.build_worldpop_population --check` (100 m and `--raster …1km…`) | both resolutions unchanged (the scanline mask now uses `bisect`; same crossings count, 1 km output byte-identical) |
| `python -m evinfra.prediction.pipeline --force`, then `--check` | 16 outputs replaced, then 18 byte-identical. Requirement, forecast, supply, costing and national outputs differ from the 1 km run only in provenance input hashes |
| `python -m evinfra.prediction.dynamic_bundle --force`, then `--check` | 7.1 MB bundle; byte-identical |
| `node tests/js/parity.mjs --write` | **75/75** |
| `python -m evinfra.prediction.population_comparison --force`, then `--check` | written; unchanged. Requirement and forecast identical across weightings; place-type baseline preserved against `c7648ad` in both modes |
| `python -m unittest tests.unit.test_population tests.unit.test_dynamic_engine tests.unit.test_site_build tests.unit.test_prediction_engine tests.unit.test_prediction_gap_closure tests.unit.test_prediction_integration tests.unit.test_doc_numbers` | **110 tests OK** |
| `python -m unittest discover -s tests/maps -p test_karnataka_bee_map.py` | 19 OK |
| `node scripts/qa_scenario_workspace.mjs` (real Chrome) | **27/27 configurations, 200/200 checks, 14/14 phase tests, 54 controls exercised, 0 console errors, responsive OK** |
| `python scripts/build_site.py`, then `--check`; `node scripts/qa_site.mjs` | dist/ rebuilt and up to date (the database references only the 100 m raster); **60/60** (file://, http, unregistered domain) |
| `outputs/dynamic/checksums_sha256.txt`, `outputs/population/checksums_sha256.txt` | regenerated; `sha256sum -c` passes (50 + 1 files) |

**Documentation drift.** `tests.unit.test_doc_numbers` (not in the earlier 108-test run) failed: five delivery documents still quoted place-type results (383 sites, objective 1.128, holdout 1.26). Their marked numbers now come from the population-weighted outputs. Nearby unmarked figures were corrected by hand (cost INR 4,993.5 lakh, 15 sensitivity variants, CI 1.22–1.36). The holdout text says the population figure is post-hoc.

**Full `unittest discover -s tests/unit`** (128 tests): the suites above pass. 16 errors come from the environment, not this change: `pytest` is not installed (12 modules), `data/metadata/checksums_sha256.txt` is absent (2) and `data/raw/S13_ocm_karnataka_poi_polygon_2026-11-29.json` is absent (2).

## 8. Limitations and blockers

1. **100 m is not UN-adjusted.** The 1 km file was. In Karnataka the two totals differ by 0.08%, and the census-scaled default takes district shares from Census 2011 anyway. The server Last-Modified and exact download time of the owner's copy were not recorded; the SHA-256 and size are.
2. **WorldPop is a model.** Its Karnataka district totals are implausible against Census 2011 (§4). The census-scaled default fixes the between-district shares only to 2011 vintage. Bengaluru's post-2011 growth beyond the state average is not captured.
3. **Catchments, not places.** Nearest-settlement allocation splits a city among its OSM neighbourhood nodes. Populations are catchment estimates, not municipal populations.
4. **Units are registering-office groupings.** Population per unit and "registrations per 1,000 people" pair registering-office demand with settlement catchments. Both are estimates.
5. **Holdout.** Still fails, and the population result is post-hoc (§6).
6. **Census 2011 village join** (the earlier proposed route) was not used. It is no longer needed for weighting, but remains an alternative validation source.
