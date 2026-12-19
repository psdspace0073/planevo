# Phase 1: heavyweight data acquisition, completion report (Karnataka)

Dates: 2026-12-10 to 2026-12-11. This follows `reports/PHASE1_TARGETED_DATA_ACQUISITION.md`.

This is an acquisition-only record:
- No engine, config, UI or output file was changed.
- No government department was contacted.
- Nothing was committed.

Everything is under `data/acquisition/phase1_2026-12-10/` (5.6 GB). Verification files at that folder's root:

| File | Contents |
|---|---|
| `kgis_completion_summary.json` | Per-layer feature counts against the server, geometry checks and partial status |
| `raster_document_inventory.json` | Every raster, document and manual file, with size, SHA-256 and a ZIP integrity test |
| `checksums_completion_sha256.txt` | SHA-256 of every file in the folder |
| `kgis/<layer>/manifest.json` | Exact query, time, fields and server count for each completed vector layer |
| `raster_manifest.json`, `kgis_download_summary.json`, `checksums_sha256.txt` | First-pass files, kept unchanged |

**Not done:**
- **Central registers not updated.** `data/metadata/file_manifest.csv`, the central checksum file, the source inventory and the recovery log were left unchanged, because the task forbids changing existing files. Registering these as new S-numbered sources belongs to integration.
- **Repo-size risk:** the folder is untracked in git and 5.6 GB. Nothing ignores it in `.gitignore`, so a careless `git add -A` would stage it.

## 1. Summary by package

| Package | Acquired (verified) | Partial | Unavailable | Coverage |
|---|---|---|---|---|
| **A Electricity** | 62 K-GIS layers, 364,552 features. Details below the table. | none | Substation and feeder headroom, transformer loading, feeder boundaries, CESC GIS. The CEA plan PDFs and BEE audits gave 404s. | **Partial.** Assets and voltages are statewide. Distribution detail is BESCOM-heavy. No capacity or headroom data. |
| **B Land use / urban** | ESA WorldCover 2021 at 10 m (7 tiles, whole state). GHSL SMOD 2020 (1 km). GHSL Urban Centre Database R2024A V1.2 (South and Central Asia). Statistics files for master-plan land use, BMRDA land use and settlement footprints (count summaries, `_manual_inbox/K-GIS_light/`). See the list below the table for the K-GIS layers. | K-GIS settlement footprints, master-plan land use, BMRDA master-plan land use | Bhuvan LULC vectors (5 districts per download; only the state statistics were taken) | **Substantial.** Land cover is complete. Master-plan land use is 17% as shapes, 100% as counts. |
| **C Economic activity** | GHSL non-residential built-up surface 2010/2020 at 100 m. GHSL total built-up surface 2010/2020 at 100 m. GHSL non-residential volume 2020 at 100 m. GHSL residential/non-residential classification 2018 at 10 m (2 tiles). Night-time lights 2014/2019/2024 at 500 m (OpenGeoHub). **Karnataka Economic Survey 2025-26** (official DES PDF, 15 MB), covering district GDDP by sector and per-capita income 2024-25 (Table 1.9), district MSME units and employment to Dec 2025 (Table 8.7) and district exports. | none | Original EOG night lights v2.2 and NASA Black Marble (login); data.gov.in Udyam CSV (sign-in; the Economic Survey covers it) | **Complete** for remote-sensed proxies and district economic tables |
| **D Industrial / logistics** | 4,379 government buildings. 42 KSRTC vacant-land parcels and 365 assets. 597 bus terminals. 558 railway polygons, 317 stations, 131 metro stations, 31 district offices. **752,102 government-land survey parcels** with the government share of each (64,674 have no geometry). 232 KIADB estate boundaries and 44,048 KIADB plots with status. 12 ports. **AAI October 2026 Annexures II–IV** (airport-wise aircraft, passengers and freight). | none | Railway Board freight notified-station and South Western Railway terminal PDFs (404). No geospatial logistics-park or warehouse dataset exists. | **Substantial** |
| **E Tourism / travel** | 38,544 KSRTC bus stops. 7,613 state-highway and 15,192 district-road surface polygons. 93 national-highway records with gazette fields: attributes, plus shapes simplified to about 50 m (`_manual_inbox/K-GIS_light/`). **India Tourism Statistics 2026** (Ministry of Tourism, 17.7 MB). State tourist totals 2020–2025 (Economic Survey Table 8.15). | none (the full-resolution national-highway polygons failed; the simplified copy replaces them) | NHAI toll traffic system (site down), NPCI plaza master (404), AADT or classified counts, district or destination footfall | **Weak.** Travel network yes; demand counts no. |

**Package A detail:**
- **KPTCL:**
  - 1,054 substation points;
  - voltage-classed existing stations: 590 at 66 kV, 437 at 110 kV, 111 at 220 kV, 17 at 400 kV, 3 at 765 kV;
  - proposed stations: 191 at 110 kV, 58 at 220 kV, 12 at 400 kV, 158 at 66 kV, plus 158 that may duplicate the 66 kV list;
  - 612 substation polygons;
  - 24,582 transmission-line segments;
  - all 22 per-voltage line layers, existing and proposed;
  - zone and circle boundaries.
- **Third-party grid assets:** PGCIL and NTPC stations, KPCL stations, 400 kV and 765 kV lines, 294 underground EHT cables with current rating, and switching or pooling stations.
- **ESCOM boundaries:** zone, circle, division, subdivision and section, for 4 of 5 ESCOMs.
- **BESCOM:** 119,734 distribution transformers with rating, feeder and substation; **185,077 underground 11 kV cable segments with feeder ID and name**; 637 ring main units; 1,735 underground HT points; 553 substations.
- **Other towns:** 20,590 distribution transformers in IPDS towns and 188 IPDS town boundaries.
- **EHT consumers:** 303 consumer substations.

**Package B K-GIS layers:**
- 319 town boundaries;
- 112 Local Planning Area boundaries;
- 14 municipal and 25 conurbation boundaries;
- 11 BMRDA planning-area boundaries;
- 1,532 LULC ground-truth polygons;
- 32,525 settlement points;
- Bhuvan LULC 2015-16 state statistics (PDF printout).

**Partial layers (not complete):**

| Layer | Downloaded | Server total | Share | Why |
|---|---|---|---|---|
| K-GIS settlement footprints (`B/kgis/kgis_settlement_lulc_polygons`) | 718,000 | 1,249,850 | 57% | Download stopped by system low-memory; resumable. Overlaps WorldCover and GHSL built-up. |
| Master-plan land use (`B/kgis/masterplan_landuse`) | 81,000 | 481,356 | 17% | Server error 500 on the full query, then the low-memory stop. A town × class count table covers all 481k polygons. |
| BMRDA master-plan land use (`B/kgis/bmrda_masterplan_landuse`) | 42,982 | 97,856 | 44% | Repeated server errors 500; OID 5810 skipped. Low-memory stop. Count table covers all. |
| National-highway polygons, full resolution (`E/kgis/kgis_national_highway_polygons`) | 0 | 93 | 0% | The server refuses paging on this joined layer. The simplified copy plus attributes (`_manual_inbox/K-GIS_light/`) covers all 93. |

The partial folders have no `manifest.json`, so a later run of the downloader resumes from the last saved page. Read their status from `kgis_completion_summary.json`.

## 2. Sources, licences and quality

| Source | Access used | Licence / terms | Quality notes |
|---|---|---|---|
| K-GIS (KSRSAC) ArcGIS REST, `https://kgis.ksrsac.in/kgismaps2/rest/services/...` | Anonymous query, one request at a time, 1.5 s apart, GeoJSON in EPSG:4326 | **Not stated**; reuse to be confirmed with KSRSAC | Survey date and scale are not documented per layer. "Capacity" fields give voltage or ratio, not MVA. Transformer `CAPACITY` has no unit. KIADB "Vacant" means unallotted, not legally available. Government-land parcels show government ownership share only, not availability, and 8.6% have no geometry. The firewall blocks area-statistics queries. |
| GHSL R2023A/R2024A (EC JRC), `https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/` | Tiles R7_C26 and R8_C26 (cover Karnataka) | CC BY 4.0 | Modelled from Sentinel-2 and Landsat. The 2010 and 1975 epochs are back-cast. 10 m BUILT-C is the 2018 epoch. |
| ESA WorldCover 2021 v200, `https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/` | 7 tiles that intersect the Karnataka boundary | CC BY 4.0 | 10 m, 11 classes, 2021 |
| OpenGeoHub night lights (Zenodo 17294744) | 2014, 2019, 2024 annual averages | CC BY 4.0 | A third-party gap-filled derivative of EOG VNL v2.1. MD5 matches the record. |
| DES Karnataka Economic Survey 2025-26, `https://des.karnataka.gov.in/uploads/Economic_Survey_2025-26_English_FinalMpdf_1772796504.pdf` | Direct | Government publication | Tables need careful extraction; the PDF text layout misaligns the per-capita-income column in Table 1.9. |
| Ministry of Tourism, India Tourism Statistics 2026 | Manual (user) | Government publication | State totals and the top ASI monument per state. No Karnataka district or monthly data. |
| AAI Traffic News, Oct 2026 Annexures II–IV | Manual (user, through AAI's download form) | Government publication | Airport-wise monthly figures |
| Bhuvan (NRSC), LULC 50K 2015-16 statistics | Manual (user) | Bhuvan terms | State totals only. The PDF is a browser printout with a jumbled column layout. |

Everything on the server came through complete, with these exceptions:
- the four partial layers above;
- one truncated GHSL tile (built-up surface 2020, R7) from an interrupted job, which was re-fetched, ZIP-tested and replaced.

All 39 raster and document files pass size and ZIP checks.

## 3. Value for EV prediction and planning (none discarded)

| Dataset | What it could add to the EV model |
|---|---|
| BESCOM distribution transformers and 11 kV underground cables with feeder IDs | Nearest-transformer rating and feeder association for candidate sites (BESCOM area). Feeder shapes for underground networks only. |
| KPTCL voltage-classed and proposed substations and lines | Replaces OSM grid points (about 25% of 66 kV stations tagged). Proposed stations are the only augmentation signal. |
| ESCOM section and subdivision boundaries | Utility planning units; ESCOM attribution (CESC missing) |
| Government land parcels, government buildings, KSRTC vacant land and assets | Public-land candidate screening. Ownership is not legal availability (register E2 stays blocked). |
| KIADB plots and estates; railway, metro, bus terminals and stops; airport traffic | Freight and commuter demand anchors; hub siting |
| WorldCover 10 m; GHSL built-up (residential vs non-residential, 10–100 m); SMOD; Urban Centre Database | Statewide urban/rural class; non-residential intensity and growth 2010→2020 |
| Economic Survey district GDDP and MSME tables; night lights | District economic activity covariates |
| India Tourism Statistics; state tourist totals; national/state highway and district road polygons | State-level tourism scale and the road hierarchy. No traffic volumes. |

## 4. Remaining manual downloads

All of these were tried, by the terminal and/or by the user in a browser. Folders are under `data/acquisition/phase1_2026-12-10/_manual_inbox/`.

| # | Dataset | Link | Folder | Result |
|---|---|---|---|---|
| M-A1 | CEA Resource Adequacy Plan – Transmission – Karnataka 2034-35 (PDF) | https://cea.nic.in/wp-content/uploads/2021/03/Resource_Adequacy_Plan_Transmission_Karnataka_2034_35.pdf | `A_electricity/M-A1_cea_ra_plan_transmission_karnataka/` | **Moved / 404** for both. The CEA listing (https://cea.nic.in/?p=88759) mentions a Karnataka plan "up to 2035-36" with no working link. |
| M-A2 | CEA substations commissioned FY 2026-27 (PDF) | https://cea.nic.in/wp-content/uploads/transmission/2026/08/SS_Commissioned_during_FY_2026_27_till_August_2026.pdf | `A_electricity/M-A2_cea_substations_commissioned_fy2026_27/` | **404** for both |
| M-A3 | BEE-hosted BESCOM FY24 and GESCOM FY23 energy audits (PDF) | https://beeindia.gov.in/sites/default/files/Final_Annual%20Energy%20Audit_FY%2024_compressed.pdf ; https://beeindia.gov.in/sites/default/files/FY%2023%20Annual%20Energy%20Audit%20Report%20of%20GESCOM.pdf | `A_electricity/M-A3_bee_escom_energy_audits/` | **404** for both |
| M-C1 | EOG night lights VNL v2.2 annual 2024 (`*average_masked*.tif.gz`, global; size not verified) | https://eogdata.mines.edu/nighttime_light/annual/v22/2024/ | `C_economic_activity/M-C1_eog_vnl_v22_annual/` | Needs a free EOG account. Not attempted (optional). |
| M-C2 | NASA Black Marble VNP46A4 2024, tile h25v07 (.h5) | https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5200/VNP46A4/2024/001/ | `C_economic_activity/M-C2_nasa_black_marble_vnp46a4/` | Needs a NASA Earthdata login. Not attempted (optional). |
| M-C3 | data.gov.in district Udyam MSME (CSV) | https://www.data.gov.in/resource/district-wise-total-msme-registered-enterprises-under-udyam-registration-till-last-date | `C_economic_activity/M-C3_datagovin_udyam_district/` | Needs a data.gov.in sign-in. Not attempted; the Economic Survey covers this. |
| M-B1 | Bhuvan LULC 50K vectors, Karnataka | https://bhuvan-app1.nrsc.gov.in/thematic/thematic/index.php → Get Data | `B_landuse_urban/M-B1_bhuvan_lulc_karnataka/` | Login; **5 districts per download**, so about 7 rounds. State statistics PDF taken instead; it was saved in `_manual_inbox/B_landuse_urban/` rather than the M-B1 subfolder. |
| M-D1 | Railway Board freight notified stations (PDF) | https://indianrailways.gov.in/railwayboard/uploads/directorate/mgt_ser/2025/Notified%20Stations%20to%20be%20effective%20from%2025_08_2025_001.pdf | `D_industrial_logistics/M-D1_railway_board_notified_stations/` | **404** for both |
| M-D2 | Railway Board South Western Railway terminals (PDF) | https://indianrailways.gov.in/railwayboard/uploads/directorate/traffic_tran/downloads/SWR.pdf | `D_industrial_logistics/M-D2_railway_board_swr_terminals/` | **404** from the terminal; skipped (same site as M-D1) |
| M-E1 | NHAI Toll Information System (traffic per day, PCU) | https://tis.nhai.gov.in/tollplazasonmap?language=en | `E_tourism_travel/M-E1_nhai_tis_toll_plazas/` | **Site unreachable** for both |
| M-E2 | NPCI NETC plaza master (PDF) | https://www.npci.org.in/PDF/netc/Plaza-Master-May-2025.pdf | `E_tourism_travel/M-E2_npci_netc_plaza_master/` | **Not found** for the user; 403 from the terminal |

Resumable on request, by the terminal script only (no browser route): the four partial K-GIS layers in section 1. That is about 1 hour of polite paging; the settlement layer is optional because it overlaps WorldCover and GHSL.

## 5. Genuinely unavailable (official request only; nothing sent)

- **Electricity capacity:**
  - substation spare MVA and N-1 firm capacity (KPTCL);
  - 11 kV feeder peak load, feeder boundaries and transformer loading (each ESCOM);
  - CESC GIS assets and boundaries.
- **Terms:** K-GIS reuse terms (KSRSAC).
- **Traffic:** NH and SH traffic counts and classified volumes (NHAI, MoRTH, Karnataka PWD).
- **Tourism:** district- or destination-level, monthly tourist footfall (Karnataka Department of Tourism). The Economic Survey gives only state totals.
- **Logistics:** logistics parks and warehouses as geospatial data (none published).

Integration has not started in this session (Phase 2 not begun). The acquisition folder is ready to be read.
