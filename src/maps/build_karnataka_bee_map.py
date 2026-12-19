#!/usr/bin/env python3
"""Build the Karnataka charging map from the BEE public charging station list.

BEE (Bureau of Energy Efficiency) is the primary and only plotted charging
source in this map. OSM and OCM records are not read, plotted or merged here;
their separate explorer (``build_karnataka_charging_map.py``) is unchanged.

Inputs (read only)
- ``data/processed/S18_karnataka_bee_pcs_rows.csv``: one row per BEE list row
  for Karnataka (S15 PDF -> S16 all-India staging -> S18 Karnataka subset).
- ``data/processed/S19_karnataka_bee_pcs_sites.csv``: one row per distinct
  valid coordinate pair in S18 (``site_id``); used to carry the site IDs and
  cross-checked against S18, never trusted blindly.
- ``data/processed/S18_S19_summary.json``: provenance of S18/S19 (S16 hash).
- ``data/interim/S16_bee_pcs_rows_all_states.csv``: hashed only, to confirm the
  S18/S19 build input is the file on disk.
- Census 2011 district polygons and the S23 OSM Karnataka admin boundary, and
  S09 for current LGD district names (same files as the OCM/OSM map).

What this script does
- Re-validates every S18 coordinate independently: numeric, finite, latitude in
  [-90, 90], longitude in [-180, 180], latitude != longitude (a copy error seen
  in the source), and inside Karnataka. "Inside Karnataka" means inside the S23
  OSM admin boundary or inside a Census 2011 Karnataka district polygon; the two
  boundary datasets differ at the coast and border, and a record inside only one
  of them is plotted with a flag rather than dropped.
- Plots one map location per distinct printed (latitude, longitude) pair. Every
  coordinate-valid row is attached to exactly one location; nothing is merged
  beyond identical coordinates, and nothing is deduplicated.
- Flags (never deletes) exact duplicate rows, rows sharing coordinates, distinct
  locations within 25 m of each other, and stated-district vs point-district
  disagreements.
- Writes no operational status. The BEE list has no status field.

Outputs (new files; never overwritten, identical reruns report "unchanged")
- ``outputs/maps/karnataka_bee_inventory_map.html``: self-contained page.
- ``outputs/maps/karnataka_bee_inventory_map_build_report.json``: audit summary.
- ``outputs/maps/karnataka_bee_inventory_map_audit.csv``: one line per S18 row
  with its map status (plotted / excluded), reason and flags.

Usage:  python3 src/maps/build_karnataka_bee_map.py [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))

import build_karnataka_charging_map as bm  # noqa: E402  (geometry, hashing, write guard)
from evinfra.analysis.build_charger_inventory import distance_m  # noqa: E402  (same metric as S19)

TEMPLATE = HERE / "karnataka_bee_map_template.html"

INPUTS = {
    "bee_rows": "data/processed/S18_karnataka_bee_pcs_rows.csv",
    "bee_sites": "data/processed/S19_karnataka_bee_pcs_sites.csv",
    "bee_summary": "data/processed/S18_S19_summary.json",
    "bee_staging": "data/interim/S16_bee_pcs_rows_all_states.csv",
    "districts_2011": "data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip",
    "state_boundary": "data/processed/S23_karnataka_boundary_osm_admin.geojson",
    "district_names": "data/processed/S09_karnataka_district_indicators.csv",
    "osm_roads": "data/processed/S23_osm_ka_roads_major.geojson",
    "osm_places": "data/processed/S23_osm_ka_settlements.geojson",
}
INPUT_ROLES = {
    "bee_rows": "BEE Karnataka rows (plotted source records)",
    "bee_sites": "BEE Karnataka coordinate sites (site IDs; cross-checked against S18)",
    "bee_summary": "S18/S19 build summary (records the S16 hash used)",
    "bee_staging": "S16 all-India BEE staging table (hash check only; not parsed)",
    "districts_2011": "Census 2011 district polygons (drawn; point district)",
    "state_boundary": "OSM Karnataka admin boundary (drawn; state check)",
    "district_names": "Census 2011 code to current LGD district name",
    "osm_roads": "OSM major roads (built-in offline road map where street tiles are unavailable)",
    "osm_places": "OSM cities and towns (labels of the built-in offline road map)",
}
# Built-in road map: drawn only where the Stadia street tiles cannot load (page opened from disk, a domain
# Stadia does not authorise, or no network), so the BEE map always has geographic context without a key.
OFFLINE_ROAD_CLASSES = {"motorway": "major", "trunk": "major", "primary": "primary"}
OFFLINE_PLACE_TYPES = ("city", "town")
OFFLINE_TOLERANCE_DEG = 0.0015  # about 150 m: background detail only, never used for measurement
OFFLINE_DECIMALS = 4
# S18 hash as recorded by earlier tracked outputs that consumed it
# (docs/submission/planning_slice/summary.json, outputs/reports/evidence_package/audit.json).
S18_SHA256_RECORDED = "1aa68d4b9b245f5ac719b518e2fcc4beadaa0dfa8120c1faaac9962759ef0cb7"

OUTPUT_HTML = "karnataka_bee_inventory_map.html"
OUTPUT_REPORT = "karnataka_bee_inventory_map_build_report.json"
OUTPUT_AUDIT = "karnataka_bee_inventory_map_audit.csv"

SOURCE_LABEL = "Bureau of Energy Efficiency (BEE)"
SOURCE_DOCUMENT = "data/raw/S15_bee_ev_public_charging_stations_29277_2026-10-25.pdf"
NEARBY_M = 25.0
EXTRA_LOCATION_PREFIX = "KA-BEE-MAP-U"  # locations with no S19 site_id (see report)

# BEE source fields carried to the map, exactly as printed in S15.
ROW_FIELDS = (
    "source_row_id", "page", "row_on_page", "cpo_name", "govt_private", "state", "district",
    "city_village", "location", "latitude", "longitude", "charger_type", "charger_rating",
    "connector_rating", "no_of_connector",
)
# Derived S18 fields carried for context (not source values).
ROW_DERIVED = ("lgd_district_name_stated", "district_check", "exact_duplicate_group_size", "station_key", "site_id")
EXACT_DUP_FIELDS = (
    "cpo_name", "govt_private", "state", "district", "city_village", "location", "latitude",
    "longitude", "charger_type", "charger_rating", "connector_rating", "no_of_connector",
)

EXCLUSION_REASONS = {
    "missing_coordinate": "Latitude or longitude is blank",
    "non_numeric_coordinate": "Latitude or longitude is not a finite number",
    "out_of_range": "Latitude outside [-90, 90] or longitude outside [-180, 180]",
    "latitude_equals_longitude": "Latitude equals longitude (copy error in the source)",
    "outside_karnataka": "Outside both the S23 OSM Karnataka boundary and every Census 2011 Karnataka district polygon",
}


class BeeMapError(RuntimeError):
    """Raised when an input fails a check or an output would be overwritten."""


# ------------------------------------------------------------------ inputs


def verify_inputs(root: Path) -> list[dict]:
    """Hash every input; check it against every register that records it."""
    register_path = root / bm.CHECKSUMS
    register = bm.registered_checksums(root) if register_path.is_file() else None
    checked = []
    for key, rel in INPUTS.items():
        path = root / rel
        if not path.is_file():
            raise BeeMapError(f"Input not found: {rel}")
        digest = bm.sha256_file(path)
        if register is None:
            status = f"not checked: {bm.CHECKSUMS} is not present in this checkout"
        elif rel in register:
            if register[rel] != digest:
                raise BeeMapError(f"Checksum mismatch for {rel}: {digest} != {register[rel]}")
            status = f"matches {bm.CHECKSUMS}"
        else:
            status = f"not listed in {bm.CHECKSUMS}"
        checked.append({"key": key, "path": rel, "sha256": digest, "role": INPUT_ROLES[key], "register": status})
    by_key = {c["key"]: c for c in checked}
    if by_key["bee_rows"]["sha256"] != S18_SHA256_RECORDED:
        raise BeeMapError("S18 differs from the hash recorded by earlier outputs; rebuild provenance before mapping")
    by_key["bee_rows"]["recorded_hash_check"] = "matches the S18 hash recorded in docs/submission/planning_slice/summary.json"
    summary = json.loads((root / INPUTS["bee_summary"]).read_text(encoding="utf-8"))
    recorded_s16 = summary.get("inputs_sha256", {}).get(Path(INPUTS["bee_staging"]).name)
    if recorded_s16 != by_key["bee_staging"]["sha256"]:
        raise BeeMapError("S16 on disk is not the file S18/S19 were built from (S18_S19_summary.json)")
    by_key["bee_staging"]["recorded_hash_check"] = "matches inputs_sha256 in S18_S19_summary.json"
    return checked


# ------------------------------------------------------------------ validation


def parse_number(value: str) -> float | None:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def classify(row: dict, inside_state, inside_district) -> tuple[str | None, dict]:
    """Return (exclusion_reason or None, geometry info) for one S18 row."""
    lat_s, lon_s = row["latitude"].strip(), row["longitude"].strip()
    if not lat_s or not lon_s:
        return "missing_coordinate", {}
    lat, lon = parse_number(lat_s), parse_number(lon_s)
    if lat is None or lon is None:
        return "non_numeric_coordinate", {}
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return "out_of_range", {}
    in_state = inside_state(lon, lat)
    district = inside_district(lon, lat)
    info = {"lat": lat, "lon": lon, "in_s23": in_state, "district_2011_code": district}
    if lat == lon:
        return "latitude_equals_longitude", info
    if not in_state and district is None:
        return "outside_karnataka", info
    return None, info


def nearby_counts(locs: list[dict]) -> int:
    """Count other locations within NEARBY_M of each one (same band method as S19)."""
    order = sorted(locs, key=lambda x: x["lat"])
    band = NEARBY_M / 111_000 * 1.01
    pairs = 0
    for i, a in enumerate(order):
        for b in order[i + 1 :]:
            if b["lat"] - a["lat"] > band:
                break
            if distance_m(a["lat"], a["lon"], b["lat"], b["lon"]) <= NEARBY_M:
                pairs += 1
                a["nearby_within_25m"].append(b["id"])
                b["nearby_within_25m"].append(a["id"])
    return pairs


# ------------------------------------------------------------------ build


def simplify_line(pts: list, tol: float) -> list:
    """Douglas-Peucker on lon/lat pairs (iterative); keeps both ends."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        norm = (dx * dx + dy * dy) ** 0.5
        worst, at = 0.0, -1
        for i in range(a + 1, b):
            px, py = pts[i]
            d = abs(dy * (px - ax) - dx * (py - ay)) / norm if norm else ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
            if d > worst:
                worst, at = d, i
        if worst > tol:
            keep[at] = True
            stack += [(a, at), (at, b)]
    return [q for q, k in zip(pts, keep) if k]


def offline_basemap(roads_path: Path, places_path: Path) -> dict:
    roads = {"major": [], "primary": []}
    for f in json.loads(roads_path.read_text(encoding="utf-8"))["features"]:
        cls = OFFLINE_ROAD_CLASSES.get(f["properties"].get("highway"))
        g = f["geometry"]
        if not cls or g["type"] not in ("LineString", "MultiLineString"):
            continue
        for line in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
            flat = [round(v, OFFLINE_DECIMALS) for xy in simplify_line(line, OFFLINE_TOLERANCE_DEG) for v in xy[:2]]
            if len(flat) >= 4:
                roads[cls].append(flat)
    places = []
    for f in json.loads(places_path.read_text(encoding="utf-8"))["features"]:
        pr, g = f["properties"], f["geometry"]
        if pr.get("place") in OFFLINE_PLACE_TYPES and pr.get("name") and g["type"] == "Point":
            lon, lat = g["coordinates"][:2]
            places.append([pr["name"], round(lon, OFFLINE_DECIMALS), round(lat, OFFLINE_DECIMALS), pr["place"]])
    places.sort(key=lambda q: (OFFLINE_PLACE_TYPES.index(q[3]), q[0]))
    return {"roads": roads, "places": places, "source": "OpenStreetMap contributors (ODbL), via S23",
            "simplified_deg": OFFLINE_TOLERANCE_DEG, "road_classes": OFFLINE_ROAD_CLASSES}


def build(root: Path = ROOT) -> tuple[bytes, bytes, dict, dict]:
    """Return (html, audit_csv, payload, report). Writes nothing."""
    inputs = verify_inputs(root)
    p = {k: root / v for k, v in INPUTS.items()}

    districts = bm.read_census_districts(p["districts_2011"])
    state = bm.read_state_boundary(p["state_boundary"])
    names = {r["census_2011_district_code"]: r for r in bm.read_csv(p["district_names"]) if r["census_2011_district_code"]}
    by_code = {d["census_code"]: d for d in districts}
    if set(by_code) != set(names):
        raise BeeMapError("Census 2011 codes in the shapefile and S09 do not match")
    dpolys = [{"bbox": d["bbox"], "rings": d["rings"], "code": d["census_code"]} for d in districts]

    def inside_district(lon: float, lat: float) -> str | None:
        hits = bm.in_polygons(lon, lat, dpolys)
        if len(hits) > 1:
            raise BeeMapError(f"Point ({lon}, {lat}) falls in several districts")
        return hits[0]["code"] if hits else None

    def inside_state(lon: float, lat: float) -> bool:
        return bool(bm.in_polygons(lon, lat, state))

    rows = bm.read_csv(p["bee_rows"])
    missing_cols = [c for c in ROW_FIELDS + ROW_DERIVED if rows and c not in rows[0]]
    if missing_cols:
        raise BeeMapError(f"S18 is missing columns: {missing_cols}")
    if len({r["source_row_id"] for r in rows}) != len(rows):
        raise BeeMapError("Duplicate source_row_id in S18")
    non_ka = [r["source_row_id"] for r in rows if r["state"].strip().lower() != "karnataka"]
    if non_ka:
        raise BeeMapError(f"S18 holds rows whose State field is not Karnataka: {non_ka[:5]}")

    # Identical-field groups, recomputed here and checked against S18's own column.
    dup_size = Counter(tuple(r[f] for f in EXACT_DUP_FIELDS) for r in rows)
    for r in rows:
        if dup_size[tuple(r[f] for f in EXACT_DUP_FIELDS)] != int(r["exact_duplicate_group_size"]):
            raise BeeMapError(f"{r['source_row_id']}: exact_duplicate_group_size disagrees with a recount")

    audit_rows, plotted_rows, loc_by_coord = [], [], {}
    for r in rows:
        reason, info = classify(r, inside_state, inside_district)
        audit = {
            "source_row_id": r["source_row_id"], "latitude": r["latitude"], "longitude": r["longitude"],
            "district_stated": r["district"], "s18_coordinate_status": r["coordinate_status"],
            "map_status": "excluded" if reason else "plotted", "exclusion_reason": reason or "",
            "inside_s23_state_boundary": "" if not info else ("yes" if info["in_s23"] else "no"),
            "census_2011_district_code_by_point": info.get("district_2011_code") or "",
            "map_location_id": "", "flags": "",
        }
        audit_rows.append(audit)
        if reason:
            continue
        key = (r["latitude"], r["longitude"])
        loc = loc_by_coord.get(key)
        if loc is None:
            loc = loc_by_coord[key] = {
                "latitude": r["latitude"], "longitude": r["longitude"], "lat": info["lat"], "lon": info["lon"],
                "in_s23": info["in_s23"], "district_2011_code": info["district_2011_code"], "rows": [],
                "s19_site_ids": set(), "nearby_within_25m": [],
            }
        loc["rows"].append(r)
        if r["site_id"]:
            loc["s19_site_ids"].add(r["site_id"])
        plotted_rows.append((r, audit, loc))

    # Cross-check against S19: same coordinates, same row counts, one site per location.
    s19 = {s["site_id"]: s for s in bm.read_csv(p["bee_sites"])}
    extra = 0
    for key in sorted(loc_by_coord, key=lambda k: min(int(r["page"]) * 1000 + int(r["row_on_page"]) for r in loc_by_coord[k]["rows"])):
        loc = loc_by_coord[key]
        if len(loc["s19_site_ids"]) > 1:
            raise BeeMapError(f"Coordinates {key} carry several S19 site IDs")
        if loc["s19_site_ids"]:
            sid = next(iter(loc["s19_site_ids"]))
            if any(r["site_id"] != sid for r in loc["rows"]):
                raise BeeMapError(f"Coordinates {key}: some rows lack S19 site {sid}")
            s = s19.get(sid)
            if s is None or (s["latitude"], s["longitude"]) != key or int(s["source_rows"]) != len(loc["rows"]):
                raise BeeMapError(f"S19 site {sid} does not match its S18 rows")
            loc["id"], loc["s19_site_id"] = sid, sid
        else:
            extra += 1
            loc["id"], loc["s19_site_id"] = f"{EXTRA_LOCATION_PREFIX}{extra:02d}", ""
    mapped_s19 = {loc["s19_site_id"] for loc in loc_by_coord.values() if loc["s19_site_id"]}
    if mapped_s19 != set(s19):
        raise BeeMapError(f"S19 sites not represented on the map: {sorted(set(s19) - mapped_s19)[:5]}")

    locs = sorted(loc_by_coord.values(), key=lambda x: x["id"])
    nearby_pairs = nearby_counts(locs)

    def district_fields(code: str | None) -> dict:
        if not code:
            return {"district_2011_code": "", "district_2011_name": "", "district_lgd_name": ""}
        return {"district_2011_code": code, "district_2011_name": by_code[code]["name"],
                "district_lgd_name": names[code]["lgd_district_name"]}

    row_index = {}
    out_rows, out_locs = [], []
    for loc in locs:
        flags = []
        if not loc["in_s23"]:
            flags.append("boundary_disagreement_outside_s23")
        if not loc["district_2011_code"]:
            flags.append("boundary_disagreement_outside_2011_districts")
        if len(loc["rows"]) > 1:
            flags.append("shared_coordinates")
        if any(int(r["exact_duplicate_group_size"]) > 1 for r in loc["rows"]):
            flags.append("exact_duplicate_rows")
        if loc["nearby_within_25m"]:
            flags.append("nearby_location_within_25m")
        if any(r["district_check"] == "disagree" for r in loc["rows"]):
            flags.append("stated_district_differs_from_point")
        idx = []
        for r in sorted(loc["rows"], key=lambda r: (int(r["page"]), int(r["row_on_page"]))):
            row_index[r["source_row_id"]] = len(out_rows)
            idx.append(len(out_rows))
            out_rows.append([r[f] for f in ROW_FIELDS] + [r[f] for f in ROW_DERIVED])
        out_locs.append({
            "id": loc["id"], "s19_site_id": loc["s19_site_id"], "latitude": loc["latitude"], "longitude": loc["longitude"],
            "lat": loc["lat"], "lon": loc["lon"], **district_fields(loc["district_2011_code"]),
            "rows": idx, "flags": flags, "nearby_within_25m": sorted(loc["nearby_within_25m"]),
        })
        loc["flags"] = flags

    for r, audit, loc in plotted_rows:
        audit["map_location_id"] = loc["id"]
        audit["flags"] = ";".join(loc["flags"])

    # ---- counts
    total = len(rows)
    excluded = [a for a in audit_rows if a["map_status"] == "excluded"]
    plotted_n = total - len(excluded)
    reason_counts = Counter(a["exclusion_reason"] for a in excluded)
    flag_loc = Counter(f for loc in out_locs for f in loc["flags"])
    flag_rows = Counter(f for loc in out_locs for f in loc["flags"] for _ in loc["rows"])
    dup_groups_plotted = Counter(tuple(r[f] for f in EXACT_DUP_FIELDS) for r, _, _ in plotted_rows)
    s18_status_vs_map = Counter((a["s18_coordinate_status"], a["map_status"]) for a in audit_rows)
    audit_summary = {
        "raw_bee_rows_all_india_s16": json.loads(p["bee_summary"].read_text(encoding="utf-8")).get("raw_rows_all_states"),
        "karnataka_bee_rows": total,
        "coordinate_valid_rows_plotted": plotted_n,
        "rows_excluded": len(excluded),
        "rows_excluded_by_reason": {k: reason_counts.get(k, 0) for k in EXCLUSION_REASONS},
        "rows_outside_karnataka_boundary": reason_counts.get("outside_karnataka", 0),
        "plotted_map_locations": len(out_locs),
        "plotted_locations_with_s19_site_id": len(out_locs) - extra,
        "plotted_locations_without_s19_site_id": extra,
        "s19_candidate_sites": len(s19),
        "duplicates": {
            "exact_duplicate_groups_among_plotted_rows": sum(1 for n in dup_groups_plotted.values() if n > 1),
            "rows_in_exact_duplicate_groups": sum(n for n in dup_groups_plotted.values() if n > 1),
            "exact_duplicate_surplus_rows": sum(n - 1 for n in dup_groups_plotted.values() if n > 1),
            "locations_with_more_than_one_row": flag_loc.get("shared_coordinates", 0),
            "rows_at_shared_coordinates": flag_rows.get("shared_coordinates", 0),
        },
        "suspicious": {
            "locations_with_nearby_location_within_25m": flag_loc.get("nearby_location_within_25m", 0),
            "nearby_location_pairs_within_25m": nearby_pairs,
            "rows_stated_district_differs_from_point": sum(1 for r, _, _ in plotted_rows if r["district_check"] == "disagree"),
            "locations_inside_only_one_karnataka_boundary": sum(
                1 for loc in out_locs
                if "boundary_disagreement_outside_s23" in loc["flags"] or "boundary_disagreement_outside_2011_districts" in loc["flags"]
            ),
            "rows_inside_only_one_karnataka_boundary": sum(
                len(loc["rows"]) for loc in out_locs
                if "boundary_disagreement_outside_s23" in loc["flags"] or "boundary_disagreement_outside_2011_districts" in loc["flags"]
            ),
        },
        "s18_coordinate_status_vs_map_status": {f"{s} -> {m}": n for (s, m), n in sorted(s18_status_vs_map.items())},
    }
    reconciliation = (
        f"{total} Karnataka BEE rows = {plotted_n} plotted + {len(excluded)} excluded. "
        f"The {plotted_n} plotted rows sit at {len(out_locs)} distinct printed coordinate pairs: "
        f"the {len(s19)} S19 candidate sites plus {extra} location(s) whose rows S18 marked "
        "'outside_karnataka_polygons' (outside every Census 2011 polygon) but which lie inside the S23 OSM "
        "Karnataka boundary. S18 accepted 2 rows that lie outside S23 but inside a 2011 polygon; both datasets "
        "are Karnataka boundaries, so the map plots a row inside either and flags the disagreement."
    )

    district_layer = []
    count_rows = Counter(loc["district_2011_code"] for loc in out_locs for _ in loc["rows"])
    count_locs = Counter(loc["district_2011_code"] for loc in out_locs)
    for d in sorted(districts, key=lambda d: d["name"]):
        n = names[d["census_code"]]
        district_layer.append({
            "code": d["census_code"], "name_2011": d["name"], "lgd_code": n["lgd_district_code"],
            "lgd_name": n["lgd_district_name"], "note": n["boundary_note"],
            "bee_rows": count_rows.get(d["census_code"], 0), "bee_locations": count_locs.get(d["census_code"], 0),
            "rings": [bm.flat_ring(r) for r in d["rings"]],
        })

    payload = {
        "meta": {
            "title": "Karnataka EV charging map: BEE listed public charging locations",
            "builder": "src/maps/build_karnataka_bee_map.py",
            "source_label": SOURCE_LABEL,
            "source_document": SOURCE_DOCUMENT,
            "inputs": inputs,
            "row_fields": list(ROW_FIELDS + ROW_DERIVED),
            "nearby_radius_m": NEARBY_M,
            "audit": audit_summary,
            "reconciliation": reconciliation,
            "excluded_rows": excluded,
        },
        "districts": district_layer,
        "state_boundary": [bm.flat_ring(r) for poly in state for r in poly["rings"]],
        "offline_basemap": offline_basemap(p["osm_roads"], p["osm_places"]),
        "locations": out_locs,
        "rows": out_rows,
    }

    report = {
        "builder": payload["meta"]["builder"],
        "source_label": SOURCE_LABEL,
        "source_document": SOURCE_DOCUMENT,
        "inputs": inputs,
        "audit": audit_summary,
        "reconciliation": reconciliation,
        "exclusion_reason_definitions": EXCLUSION_REASONS,
        "excluded_rows": excluded,
        "locations_without_s19_site_id": [
            {"id": loc["id"], "latitude": loc["latitude"], "longitude": loc["longitude"],
             "source_row_ids": [out_rows[i][0] for i in loc["rows"]], "flags": loc["flags"]}
            for loc in out_locs if not loc["s19_site_id"]
        ],
        "locations_inside_only_one_karnataka_boundary": [
            {"id": loc["id"], "latitude": loc["latitude"], "longitude": loc["longitude"], "flags": loc["flags"]}
            for loc in out_locs
            if "boundary_disagreement_outside_s23" in loc["flags"] or "boundary_disagreement_outside_2011_districts" in loc["flags"]
        ],
        "not_included": [
            "Operational status: the BEE list has no status field; nothing is inferred.",
            "OSM and OCM records: not read, not plotted, not merged (see build_karnataka_charging_map.py).",
            "Station names: the BEE list has no station-name field; 'location' is an address as printed.",
            "Units: BEE charger and connector ratings have no stated unit; they are shown as printed.",
        ],
        "outputs": {"html": OUTPUT_HTML, "report": OUTPUT_REPORT, "audit_csv": OUTPUT_AUDIT},
    }

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(audit_rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(audit_rows)
    return render_html(payload), buf.getvalue().encode("utf-8"), payload, report


def render_html(payload: dict) -> bytes:
    template = TEMPLATE.read_text(encoding="utf-8")
    marker = "__MAP_DATA_JSON__"
    if template.count(marker) != 1:
        raise BeeMapError("Template must contain the data marker exactly once")
    return template.replace(marker, bm.embed_json(payload)).encode("utf-8")


# ------------------------------------------------------------------ output


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=ROOT / "outputs" / "maps")
    args = ap.parse_args(argv)
    try:
        html, audit_csv, _payload, report = build(ROOT)
        report_bytes = (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        out = args.out_dir.resolve()
        results = {}
        for name, data in ((OUTPUT_HTML, html), (OUTPUT_REPORT, report_bytes), (OUTPUT_AUDIT, audit_csv)):
            try:
                results[name] = bm.write_new(out / name, data)
            except bm.MapBuildError as exc:
                raise BeeMapError(str(exc)) from exc
        if verify_inputs(ROOT) != report["inputs"]:
            raise BeeMapError("An input changed during the build")
    except BeeMapError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for name, status in results.items():
        print(f"{status:9s} {out / name}  sha256={bm.sha256_file(out / name)}")
    a = report["audit"]
    print(f"BEE Karnataka rows {a['karnataka_bee_rows']}: plotted {a['coordinate_valid_rows_plotted']} rows at "
          f"{a['plotted_map_locations']} locations; excluded {a['rows_excluded']} {a['rows_excluded_by_reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
