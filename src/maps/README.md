# Karnataka EV charging map (first interactive map)

A single offline HTML page showing Karnataka's public EV charging **records** from two sources, kept as separate layers:

| Layer | Input file | Records |
|---|---|---|
| Open Charge Map records (blue circles; hollow = reported status other than "Operational") | `data/interim/S13_ocm_karnataka_poi_flat.csv` + `S13_ocm_karnataka_connections_flat.csv` | 386 POI records, 596 connector records |
| OpenStreetMap charging points (orange diamonds) | `data/processed/S11_karnataka_charger_inventory.csv` | 67 |
| Census 2011 districts | `data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip` | 30 polygons |
| State boundary used for filtering (dashed) | `data/processed/S23_karnataka_boundary_osm_admin.geojson` | 1 |

District names come from `data/processed/S09_karnataka_district_indicators.csv` (Census 2011 code to current LGD name).

## Generate
From the project root (Python 3.11+, standard library only; no packages, internet or API keys):

```
python3 src/maps/build_karnataka_charging_map.py
```

This writes `outputs/maps/karnataka_ev_charging_map_redesign.html` and `outputs/maps/karnataka_ev_charging_map_redesign_build_report.json`. The original `karnataka_ev_charging_map.html` and its report are preserved as a working fallback.

- **Inputs are checked first.** The script checks every input against `data/metadata/checksums_sha256.txt` and stops on any mismatch. It never writes to `data/`.
- **Existing outputs are never overwritten.** A rerun that produces identical bytes says `unchanged`. A rerun that would change a file stops with an error. To build elsewhere, pass `--out-dir <new folder>`.

## Open
Open `outputs/maps/karnataka_ev_charging_map_redesign.html` in a current browser. The original fallback is `outputs/maps/karnataka_ev_charging_map.html`. Both are self-contained and work offline: they have no basemap tiles and make no external requests.

- **Navigating:** drag to pan, scroll or use **+ / −** to zoom, **Fit** to reset.
- **Details:** click a marker for its record, or a district for its record counts.
- **Layers and filters:** the left panel has layer toggles, OCM status and OSM access filters, a search box, the legend and caveats.
- **Opening one record directly:** add `#show=OCM:<ocm_id>` or `#show=OSM:<inventory_id>` to the address. For example, `karnataka_ev_charging_map_redesign.html#show=OCM:308716`.

## Test
```
python3 -m unittest discover -s tests/maps -v
```

The tests check:
- the inputs are unchanged;
- the district reader matches the original project's code;
- the plotted IDs and every detail field match the source tables;
- no out-of-state record is plotted;
- the page is self-contained;
- existing outputs are never overwritten.

Two further tests run in headless Chrome (they are skipped if none is found; set `EVINFRA_CHROME` to its path). They run the page's built-in self-test (`#selftest`), which:
- counts markers and districts;
- toggles each layer;
- opens every record's details panel and compares it with the source CSVs.

## Read before using the map
- **Records, not stations.** OCM and OSM overlap. 13 OCM–OSM pairs lie within 100 m and are listed in each record's details, but they are never merged. Some records share coordinates within one source: 2 OCM pairs and 1 OSM pair. The 386 + 67 records are not a count of unique physical stations.
- **BEE counts are separate.** BEE entries and coordinate-grouped candidate sites are not confirmed unique physical or operational stations and are not merged with OCM or OSM records in this map.
- **Status:** OCM status is crowd-sourced and shown as reported, not verified. OSM has no status.
- **Units:** the OSM `capacity` tag counts vehicles, not kW. OCM `kW` is as reported to OCM.
- **Excluded records:** the 21 out-of-state OCM records (TN 16, AP 3, MH 1, TG 1) are not plotted. They remain in the raw file and in `data/interim/S13_ocm_excluded_outside_karnataka.csv`.
- **Boundaries:**
  - The districts are 2011 boundaries. Vijayanagar is inside 2011 Ballari. The DataMeet licence is not verified.
  - OCM 308716 (Kundapura) is inside the OSM state boundary but outside every 2011 district polygon (in an estuary). It is plotted and flagged, with no district assigned.
- **Projection:** the map uses a simple latitude-scaled projection and is for viewing only, not for measuring.

## BEE location map (primary frontend map)

`build_karnataka_bee_map.py` builds `outputs/maps/karnataka_bee_inventory_map.html`, the map the frontend now embeds (`#bee-map-module` in `index.html`). It plots the Karnataka rows of the Bureau of Energy Efficiency (BEE) public charging station list. BEE is the only plotted source: OCM and OSM records are not read or merged. The OCM/OSM explorer above is unchanged and is still used by the coverage section.

```
python3 src/maps/build_karnataka_bee_map.py
python3 -m unittest discover -s tests/maps -p 'test_karnataka_bee_map.py' -v
```

- **Inputs:**
  - `data/processed/S18_karnataka_bee_pcs_rows.csv` (rows) and `S19_karnataka_bee_pcs_sites.csv` (site IDs, cross-checked against S18).
  - The same boundary files as the OCM/OSM map.
  - The script checks S18 against its recorded hash and S16 against `S18_S19_summary.json`. It also checks each input against `data/metadata/checksums_sha256.txt` when that file is present.
- **Coordinate checks:** each S18 row is re-checked. It must be numeric, in range and have latitude ≠ longitude. It must lie inside the S23 OSM Karnataka boundary *or* a Census 2011 Karnataka district polygon; rows inside only one of the two are plotted and flagged. Excluded rows stay in the audit CSV with a reason.
- **Locations:** one point per distinct printed coordinate pair. Each point lists every BEE row at that coordinate. Identical rows, shared coordinates, locations within 25 m of each other and district mismatches are flagged, never removed.
- **Basemap:** Stadia Maps raster tiles, OSM Bright style (`tiles.stadiamaps.com`), drawn underneath, with the boundaries above them and the BEE canvas on top. Attribution: © Stadia Maps © OpenMapTiles © OpenStreetMap. The free tier allows 200,000 credits a month (1 credit per tile) for non-commercial use only; commercial use needs a paid plan. Authentication: none from `localhost`/`127.0.0.1`; register the site's domain in the Stadia dashboard for deployments; for `file://` or other cases, copy `src/maps/basemap_config.example.js` to `outputs/maps/basemap_config.js` (gitignored) and set `stadiaApiKey`. The key is read at runtime and never written into the generated HTML. Where Stadia cannot authorise the page (opened from disk or embedded from one, a domain Stadia rejects) or no tile loads (offline), the map draws a built-in road map instead: OSM motorway, trunk and primary roads from `data/processed/S23_osm_ka_roads_major.geojson` (Douglas-Peucker, about 150 m) with city and town names from `S23_osm_ka_settlements.geojson`, credited to OpenStreetMap contributors; the credit line states why street tiles are not shown. Only partial tile failures show a notice. Every BEE location renders in every case. The OSM volunteer tile server is not used.
- **Rendering:** points are drawn on a canvas. Groups are used at low zoom only, as a drawing aid; zooming in reaches every coordinate individually.
- **Fields:** no operational status is shown or inferred, because the source has none. Station name is "Not available" because the source has no such field. Ratings are shown as printed, because the source states no unit.
- **Outputs:**
  - The HTML page.
  - `karnataka_bee_inventory_map_build_report.json`: the audit summary and reconciliation.
  - `karnataka_bee_inventory_map_audit.csv`: one line per S18 row with its map status.
  - Existing outputs are never overwritten.
