# Phase 1: targeted data acquisition (Karnataka EV infrastructure)

Date: 2026-12-10. Scope: acquisition and reporting only. No code, config, output or existing dataset was changed. Everything acquired is under `data/acquisition/phase1_2026-12-10/` (484 MB, 314 files). SHA-256 for every file is in that folder's `checksums_sha256.txt`. Per-layer provenance is in each `kgis/<layer>/manifest.json` and in `raster_manifest.json`. Counts, nulls and duplicates are in `kgis_download_summary.json`.

Nothing here is integrated. The central `data/metadata/file_manifest.csv`, `checksums_sha256.txt`, source inventory and `recovery_log.md` were **not** updated, because this task forbade changes to existing files. Registering these as S68+ sources is a Phase 2 decision.

## 1. Executive summary

**Obtained (all complete against the server's own count):**
- **Electricity (package A).** This is the largest gain.
  - K-GIS (KSRSAC) layers published from KPTCL and BESCOM:
    - 1,054 KPTCL substation points;
    - voltage-classed existing stations: 590 at 66 kV, 437 at 110 kV, 111 at 220 kV, 17 at 400 kV, 3 at 765 kV;
    - **419 proposed stations** (66, 110, 220 and 400 kV; a further 158 in a 66 kV "transmission station proposed" layer may duplicate the 66 kV list);
    - 612 substation polygons with transformation ratio;
    - 24,582 transmission-line segments with voltage;
    - KPTCL zone and circle boundaries.
  - ESCOM operating boundaries at five levels (zone, circle, division, subdivision, section) for **4 of 5 ESCOMs** (CESC missing).
  - 553 BESCOM substation polygons.
  - **119,734 BESCOM distribution transformers with rating, feeder name and parent substation.**
  - 303 KPTCL-connected EHT consumer substations with sanctioned load.
- **Land use and urban (B):**
  - 319 urban local body (town) boundaries with ULB type;
  - 112 Local Planning Area boundaries;
  - municipal and conurbation boundaries;
  - 1,532 K-GIS LULC ground-truth polygons;
  - GHSL Degree-of-Urbanisation (SMOD) 2020 at 1 km.
- **Economic activity (C):**
  - GHSL non-residential built-up surface at 100 m for 2010 and 2020;
  - VIIRS night-time light annual averages for 2014 and 2024 at 500 m (OpenGeoHub derivative, CC BY 4.0).
- **Industrial and logistics (D):**
  - 232 KIADB industrial-area polygons;
  - **44,048 KIADB plots with allotment status** (26,251 Allotted, 7,987 Vacant);
  - 317 railway stations;
  - 12 ports and inland-water-transport points.

**Not obtained:**
- **Electricity capacity data does not exist publicly.** No data was found on substation or feeder headroom, hosting capacity, transformer loading, feeder boundaries or CEA ESCOM data.
- **Tourism and travel demand (E) yielded nothing usable.**
  - No district- or destination-level visitor counts are published.
  - The Ministry of Tourism data portal reset the connection.
  - NHAI's Toll Information System (the only public per-plaza traffic figure) was unreachable from this network.
  - No AADT or classified counts were found.
- **No statewide vectors were downloaded for:**
  - Bhuvan LULC: viewable only (WFS disabled);
  - the K-GIS full LULC/settlement layer: 1.25 M polygons, not bulk-pulled;
  - the master-plan land-use layer: 481,356 polygons, not bulk-pulled.
- The **EOG VIIRS originals and NASA Black Marble need a login**, so they were not used.
- **District GDDP** (Economic Survey 2025-26) was not obtained: the official copy wasn't located and the OpenCity mirror refused automated access.

Removed on review: I downloaded the K-GIS `KPTCL_Darpana/IPP` layer (592 records) and then deleted it. It holds proprietor names, mobile numbers and e-mails of generator firms, and it adds no network-capacity information.

## 2. Package comparison

| Package | Layers found (assessed) | Downloaded | Records / files | Size | Karnataka coverage | New vs existing | Status |
|---|---|---|---|---|---|---|---|
| A Electricity | ~45 K-GIS layers across KPTCL, BESCOM, Escom_CI and Energy, plus CEA, KERC, KPTCL and BEE documents | 25 layers | 150,403 features (220 files) | 200 MB | Transmission statewide. Distribution transformers BESCOM only. ESCOM boundaries cover 4 of 5 ESCOMs. | **Major.** Replaces OSM substations (859 of 1,864 have no voltage) with utility-published, voltage-classed and proposed stations. Transformer ratings are entirely new. | Partly acquired. Capacity and headroom need an official request. |
| B Land use / urban | ~12 (K-GIS LULC, settlement, master plan, towns; Bhuvan; GHSL; Sujala LRI) | 7 (5 vector, 2 raster tiles) | 2,002 features + 2 tiles | 40 MB | Statewide for towns, LPAs and SMOD. Ground-truth polygons are a sample. | **Moderate.** The 319 ULB boundaries fill the "no notified ULB list" gap (they are K-GIS boundaries, not a gazette list). SMOD gives an objective urban class. | Partly acquired. Statewide land-use vectors need a request. |
| C Economic activity | ~8 (GHSL NRES surface and volume, VIIRS EOG, Black Marble, OpenGeoHub VIIRS, Economic Survey, MoSPI) | 4 rasters | 4 GHSL tiles + 2 global VIIRS files | 133 MB | Full state (GHSL tiles R7_C26 and R8_C26, checked from georeferencing). VIIRS is global. | **Major.** The model has no economic-activity layer today (S09 indicators are read only for names). | Acquired (modelled and remote-sensed proxies only). |
| D Industrial / logistics | ~10 (KIADB area, plot and boundary; railway stations; ports; depots; Invest Karnataka; NICDC; FOIS; AAI) | 4 layers | 44,609 features (56 files) | 113 MB | KIADB estates statewide. Rail stations and ports statewide. | **Major for siting.** Plot allotment status and estate polygons are new. The S67 KIADB layer already held is only 244 centroids. Depots are already held (S67). | Partly acquired. Logistics parks and freight terminals were not found as data. |
| E Tourism / travel | ~6 (Karnataka Tourism, MoT data portal, MoRTH, NHAI TIS, AAI, KSRTC) | 0 | 0 | 0 | none | none | **Missing.** Only statewide visitor totals are public. |

## 3–4. Datasets, sources, links and status

All K-GIS layers come from KSRSAC's ArcGIS server, `https://kgis.ksrsac.in/kgismaps2/rest/services/<service>/MapServer/<id>`, version 11.5. The server offers anonymous Map, Query and Data access with no token. Results were paged at 1,000 records, 1.5 s apart, returned as GeoJSON with server reprojection to EPSG:4326 (source data is EPSG:4326 or a UTM projection, recorded per layer in `layer_metadata.json`). **No terms of use are stated on the service.** Treat these as government data pending KSRSAC confirmation; this is the same basis as the S67 layers already held.

| Pkg | Dataset (service / layer id) | Custodian | Records | Status |
|---|---|---|---|---|
| A | `KPTCL/KPTCL/0` PowerSubStation | KPTCL via K-GIS | 1,054 points (names only) | Downloaded |
| A | `KPTCL/KPTCL/6,9,11,13,17` existing 110 / 220 / 400 / 66 / 765 kV stations | KPTCL via K-GIS | 437 / 111 / 17 / 590 / 3 | Downloaded |
| A | `KPTCL/KPTCL/8,10,12,15,16` proposed 110 / 220 / 400 / 66 kV stations and 66 kV transmission stations | KPTCL via K-GIS | 191 / 58 / 12 / 158 / 158 | Downloaded. No dates or status. The two 66 kV layers have equal counts and may duplicate each other. |
| A | `KPTCL/KPTCL/7,14` single-circuit stations | KPTCL via K-GIS | 1 + 1 (the 110 kV feature has no geometry) | Downloaded (negligible) |
| A | `KPTCL/KPTCL_V1/2` Substation polygons (`Capacity` = transformation ratio, e.g. 66/11kV) | KPTCL via K-GIS | 612 | Downloaded |
| A | `KPTCL/KPTCL_V1/1` TransmissionLine (`Capacity` = voltage: 66 kV 17,937; 220 kV 6,168; 400 kV 477) | KPTCL via K-GIS | 24,582 segments | Downloaded. No 110 kV segments in this layer. |
| A | `KPTCL/KPTCL_V1/6,7` zone and circle boundaries | KPTCL via K-GIS | 7, 15 | Downloaded |
| A | `KPTCL/KPTCL_Darpana/1` EHT consumer substations (voltage, AIS/GIS, commissioning date, sanctioned load kVA, firm) | KPTCL via K-GIS | 303 (92 without coordinates) | Downloaded. These are consumer installations, not grid headroom. |
| A | `Bescom/Bescom/6–10` ESCOM section / subdivision / division / circle / zone boundaries | ESCOMs via K-GIS | 1,366 / 319 / 82 / 28 / 11 | Downloaded. Sections cover BESCOM 539, HESCOM 323, MESCOM 257, GESCOM 247. **CESC absent.** |
| A | `Bescom/BESCOM_V1/8` substations | BESCOM via K-GIS | 553 polygons | Downloaded |
| A | `Bescom/BESCOM_V1/0` DistributionTransformer (`CAPACITY`, `FEEDER_NAME`, `SUBSTATION_NAME`, `TYPE`, `SyncDate`) | BESCOM via K-GIS | 119,734 points | Downloaded. Ratings: 25 (70,264), 63 (25,280), 100 (19,932), 250 (3,298), …; the unit is not stated, probably kVA. 546 duplicate locations. SyncDate runs 2026-02-07 to 2026-12-10. |
| A | `Escom_CI/IPDS/0` DistributionTransformer (IPDS towns; no rating field) | ESCOMs via K-GIS | 20,590 | Found, not downloaded (no rating; low value) |
| A | `Bescom/BESCOM_V1/1–7` feeder pillars, poles, RMUs, underground HT/LT lines | BESCOM via K-GIS | not counted | Found, not downloaded (asset detail with no capacity value) |
| A | `Energy/Energy/0–7` solar, wind, small hydro, co-gen and biomass plants; HT/LT poles | KREDL / ESCOMs via K-GIS | e.g. 459 solar | Found, not downloaded (generation, not EV supply headroom) |
| A | Substation or feeder available capacity, hosting capacity, DT loading, feeder boundaries | KPTCL, ESCOMs | n/a | **Not public. Official request needed (§8).** |
| A | CEA monthly "SS commissioned" lists; CEA *Resource Adequacy Plan – Transmission – Karnataka 2034-35* (link found in search returned 404) | CEA | n/a | Planned augmentation at 220 kV and above only. Not downloaded. |
| A | BESCOM Annual Energy Audit FY24 (BEE-hosted; has 11 kV feeder energy-audit sections) | BESCOM / BEE | n/a | URL returned 404 on HEAD. Not downloaded. |
| B | `Boundaries/Admin_Dynamic_New/1` Town New (`Town_Type`: TMC 120, TP 112, CMC 64, CC 18, NAC 4; `LGD_TownCode`) | KSRSAC | 319 polygons | Downloaded |
| B | `Masterplan/Masterplan/0,25,27` LPA, conurbation and municipal boundaries | Town & Country Planning via K-GIS | 112, 25, 14 | Downloaded |
| B | `Masterplan/Masterplan/28` Landuse (`Existing_Landuse`, `Proposed_Landuse`, per town) | Town & Country Planning via K-GIS | 481,356 polygons | **Not downloaded.** About 482 queries; bulk export is better requested. |
| B | `LULC/GT_LULC/1` LULC ground-truth polygons (5-level NRSC-style codes) | KSRSAC | 1,532 | Downloaded. A sample, not a wall-to-wall map. |
| B | `settlement/settlement/1` Settlement / LULC polygons | KSRSAC | 1,249,850 | **Not downloaded** (size). Request a file from KSRSAC. |
| B | `settlement/settlement/0` Settlement Location points | KSRSAC | 32,525 | Not downloaded (overlaps S23 OSM settlements) |
| B | Bhuvan SISDP Phase-2 LULC 1:10K 2016–19, Karnataka (`sisdp_phase2:SISDP_P2_LULC_10K_2016_2019_KA`) | NRSC | WMS only | WMS public, **WFS disabled.** Vectors need NRSC/Bhuvan registration or a request. |
| B | GHS-SMOD R2023A E2020, 1 km, tiles R7_C26 and R8_C26 | EC JRC | 2 tiles | Downloaded (CC BY 4.0). <https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_SMOD_GLOBE_R2023A/GHS_SMOD_E2020_GLOBE_R2023A_54009_1000/V2-0/tiles/> |
| B | Sujala-III Land Resource Inventory | Watershed Dept | n/a | Not assessed in depth (agricultural soil and land capability; low EV relevance) |
| C | GHS-BUILT-S **NRES** R2023A E2010 and E2020, 100 m, tiles R7_C26 and R8_C26 | EC JRC | 4 tiles | Downloaded (CC BY 4.0). <https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A/> |
| C | OpenGeoHub annual VIIRS night-time lights average, 2014 and 2024, 500 m | OpenGeoHub (Zenodo 17294744, v0.4) | 2 global GeoTIFFs | Downloaded (CC BY 4.0). MD5 matches the record. A derivative of EOG VNL v2.1, not the original. |
| C | EOG VNL v2.2 annual originals | Colorado School of Mines | n/a | **Registration required** (redirects to `eogauth.mines.edu`). Not downloaded. |
| C | NASA Black Marble VNP46A4 | NASA LAADS | n/a | Earthdata login required. Not downloaded. |
| C | Economic Survey of Karnataka 2025-26 (district GDDP, NDDP, PCI 2024-25) | Planning / DES Karnataka | n/a | Official URL not located. The OpenCity mirror returned 403. **Not obtained.** District level only. |
| D | `KIADB/KIADB/2` Industrial Boundary | KIADB via K-GIS | 232 polygons | Downloaded |
| D | `KIADB/KIADB/1` Plot Boundary (`indx` status, `plotarea`, `ulpin`) | KIADB via K-GIS | 44,048 polygons | Downloaded. `activeflag` is empty for every plot. |
| D | `Transport/Transportation_Dynamic/1` Railway Station | KSRSAC | 317 | Downloaded |
| D | `PWD/PWD/0` Port & Inland Water Transport | PWD via K-GIS | 12 | Downloaded |
| D | Invest Karnataka "find your site", KIADB GIS portal, GIS-IIS | State | n/a | Web pages respond. Interactive viewers only; no bulk data found. |
| D | Logistics parks, warehouses, rail freight terminals (FOIS), AAI cargo | NICDC, IR, AAI | n/a | No geospatial dataset found. AAI traffic is in periodic reports, airport-level only. Not acquired. |
| E | Karnataka Tourism "Tourism Analytics" page | Dept of Tourism | n/a | Statewide annual totals only (e.g. 284.1 M domestic visits, 2023). No district or monthly data. |
| E | Ministry of Tourism data portal (`data.tourism.gov.in`) | MoT | n/a | Connection reset. Not assessed. |
| E | NHAI Toll Information System (`tis.nhai.gov.in`, per-plaza "traffic per day, PCU") | NHAI | n/a | **Unreachable from this network** (HTTPS and HTTP). A community scrape exists (`github.com/ajitccdc/toll-plazas-india`) but its licence is unclear; not used. |
| E | AADT / classified counts (MoRTH, NHAI, Karnataka PWD) | MoRTH, NHAI, PWD | n/a | No public dataset found. **Official request needed.** |

## 5. Quantities acquired

| Package | Files | Size | Features / tiles | Resolution | Time |
|---|---|---|---|---|---|
| A | 220 | 200 MB | 150,403 features in 25 layers | Asset points and lines (survey scale not stated) | Snapshot of 2026-12-10. DT SyncDate up to 2026-12-10. EHT commissioning dates up to 2024-08 (one invalid date, year 1018). |
| B | 22 | 40 MB | 2,002 features; 2 SMOD tiles | 1 km (SMOD); vectors | SMOD epoch 2020 |
| C | 13 | 133 MB | 4 NRES tiles (2 epochs); 2 VIIRS global rasters | 100 m; ~500 m | 2010, 2020 (GHSL); 2014, 2024 (VIIRS) |
| D | 56 | 113 MB | 44,609 features | Parcel polygons | Snapshot of 2026-12-10 |
| E | 0 | 0 | 0 | n/a | n/a |
| **Total** | **314** (incl. manifests) | **484 MB** | 197,014 vector features, 6 GHSL tiles, 2 VIIRS rasters | | |

Every vector layer's downloaded count equals the server's `returnCountOnly` count. The BESCOM transformer layer first failed on a server 400 at offset 2,000; I deleted that partial copy and re-downloaded it with ID-keyset paging, which completed. Points with no geometry: 92 EHT consumer substations, plus one 110 kV single-circuit station. Duplicate geometries, out of total features:

| Layer | Duplicate geometries | Total features |
|---|---|---|
| Distribution transformers | 546 | 119,734 |
| KIADB plots | 281 | 44,048 |
| EHT substations | 118 | 303 |
| Transmission segments | 114 | 24,582 |
| Substation polygons | 39 | 612 |
| KPTCL substation points | 14 | 1,054 |

## 6. Quality, age, resolution, completeness, licensing

- **K-GIS layers:**
  - Current snapshots, but there's no per-layer "as of" date apart from the transformer SyncDate.
  - Survey scale and accuracy are undocumented, and the licence is unstated.
  - Proposed stations carry no sanction year, status or expected date.
  - The `Capacity` fields hold voltage or transformation ratios, **not MVA**.
  - Transformer `CAPACITY` has no stated unit.
  - None of this gives available headroom or loading.
- **ESCOM boundaries** cover 4 of 5 ESCOMs. CESC (Mysuru, Mandya, Chamarajanagar, Kodagu, Hassan) is missing, and the zone layer has no GESCOM feature.
- **KPTCL coverage check.** The 66 kV layer holds 590 stations. KPTCL's annual report (S59, 31-03-2025) counts 1,437 substations in total. The ~748 66 kV figure in `CLAUDE.md` gives about 79% coverage at 66 kV, against OSM's ~25%. Totals differ by source and date; the reason is not resolved.
- **GHSL R2023A.** Modelled from Sentinel-2 and Landsat. Epoch 2020 is anchored on 2018 S2 data, and 2010 is back-cast. Mollweide 100 m, CC BY 4.0. NRES is a predicted non-residential surface (a proxy for commercial and industrial floor area), not an activity measure.
- **VIIRS (OpenGeoHub).** A third-party gap-filled derivative of EOG VNL v2.1, CC BY 4.0. Radiance saturates and blooms in cities. It measures light, not economic output.
- **KIADB plots.** The status field `indx` (Allotted, Vacant, …) has no date. "Vacant" means unallotted in KIADB's GIS, **not** confirmed legally available. `activeflag` is empty for every plot.
- **Town boundaries** are K-GIS ULB polygons with LGD town codes. They are not a gazette notification.

## 7. What materially adds new information

1. **BESCOM distribution transformers:** location, rating, feeder and substation for 119,734 units. This is the first distribution-level grid data in the project. It allows a "nearest DT and its rating" screen and a feeder association. It is still not loading.
2. **KPTCL voltage-classed and proposed substations plus transmission lines.** These replace the OSM substation proxy, which is mostly unvoltaged and covers about 25% at 66 kV. Proposed stations are the only public augmentation signal found.
3. **ESCOM section and subdivision boundaries (4 ESCOMs).** These provide a utility planning unit, which the model lacks (only the BESCOM outer boundary is held).
4. **KIADB plots with allotment status, and estate polygons.** These give industrial and freight demand anchors and candidate public-land screening.
5. **GHSL NRES 2010/2020 and SMOD 2020.** These add a statewide, consistent non-residential intensity and growth layer, plus an objective urban/rural class.

Lower or overlapping value:
- VIIRS, which largely co-varies with WorldPop and GHSL.
- Railway stations and ports, which partly overlap OSM.
- LPA and municipal boundaries, which overlap the town boundaries.
- The EHT consumer substations, which are consumer loads and not headroom.

## 8. Sources that need official government requests

| Data | Custodian and route | What to ask for |
|---|---|---|
| Substation available capacity / spare transformation capacity (MVA, peak load) at 66 kV and above | KPTCL, Director (Transmission) / Planning wing; or KERC filings | Per substation: installed MVA, peak load (last 12 months), N-1 firm capacity, sanctioned augmentation with target date |
| 11 kV feeder peak load, feeder boundaries or consumer-to-feeder mapping, DT loading | Each ESCOM (BESCOM, MESCOM, HESCOM, GESCOM, CESC), GM (Planning / DSM / IT-GIS) | Feeder ID, parent substation, conductor rating, peak current or MW, DT peak loading %, GIS feeder polylines; EV-hosting or spare capacity if computed |
| CESC GIS boundaries and assets | CESC Mysuru, IT/GIS cell; or KSRSAC | Section and subdivision polygons, DT layer equivalent to BESCOM_V1 |
| Reuse terms for K-GIS layers | KSRSAC (Director) | Written confirmation of permitted reuse and attribution for the layers in §3 |
| Statewide LULC 1:10K vectors | KSRSAC (K-GIS `settlement/1`) or NRSC Bhuvan (SISDP-P2 KA) | File export (GPKG or shapefile) and classification scheme |
| Master-plan land use (existing / proposed) | Dept of Town & Country Planning; KSRSAC | Bulk export of `Masterplan/28` per LPA, with plan approval year |
| NH and SH traffic counts | NHAI RO Bengaluru (TIS / toll PCU), MoRTH, Karnataka PWD (SH census) | Plaza-level ADT (PCU) by vehicle class, monthly; PWD traffic census points |
| District / destination tourist footfall, monthly | Karnataka Dept of Tourism (statistics cell) | District × month domestic and foreign visitors, 2019–2025 |

Draft requests have not been sent. They await approval.

## 9. Ranked recommendation for later integration (value only, no implementation)

1. **BESCOM distribution transformers** (A): highest marginal value for site screening in the BESCOM area.
2. **KPTCL voltage-classed, proposed substations and transmission lines** (A): a statewide upgrade of the grid-proximity input.
3. **ESCOM section/subdivision boundaries** (A): a planning unit and an ESCOM attribution (CESC gap to be closed by request).
4. **GHSL NRES 2010/2020 at 100 m with SMOD 2020** (C/B): the only statewide economic-activity and urbanisation signal obtained.
5. **KIADB plots and estate boundaries** (D): industrial and freight anchors and public-land screening; treat "Vacant" as a lead, not availability.

## 10. Realistic acquisition estimate per package

| Package | Realistic share obtainable | Basis |
|---|---|---|
| A Electricity | **About 60% of the asked-for items by count; about 0% of capacity and headroom.** Locations, voltage, lines, proposed stations, 4 of 5 ESCOM boundaries and BESCOM DT ratings are in hand. Loading, headroom, feeder boundaries and CESC are only available on request. | §3, §8 |
| B Land use / urban | **About 40%.** Urban boundaries and SMOD are in hand. Statewide LULC and master-plan land use are visible on K-GIS but realistic only via a bulk request. Parcel legal availability is unavailable. | §3 |
| C Economic activity | **About 70%.** Remote-sensed proxies are in hand. Official establishment or employment geography and district GDDP are not. | §3 |
| D Industrial / logistics | **About 55%.** KIADB estates and plots, rail stations and ports are in hand. Logistics parks, warehouses and freight terminals have no public dataset. | §3 |
| E Tourism / travel | **About 5%.** Only statewide totals are public. Traffic counts and footfall need requests, and NHAI TIS needs access from another network. | §3 |

Phase 1 stops here. No integration was done, and Phase 2 awaits approval.
