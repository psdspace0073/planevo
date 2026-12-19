#!/usr/bin/env python3
"""Build the first interactive map of Karnataka's public EV charging records.

Output: one self-contained HTML file (inline SVG, no internet, CDN or tile
server needed) plus a JSON build report, written under ``outputs/maps/``.

Layers
- Census 2011 district boundaries (DataMeet, 30 Karnataka polygons).
- The OSM Karnataka admin boundary that was used to filter OCM records (S23).
- Open Charge Map sites (S13 interim tables, 386 records).
- OpenStreetMap charging points (S11 inventory, 67 records).

Rules this script enforces
- Inputs are read only. Before anything else, each input's SHA-256 is checked
  against ``data/metadata/checksums_sha256.txt``; a mismatch stops the build.
- The two sources stay separate. Nothing is merged or de-duplicated. Records
  within 100 m of a record in the other source are *listed* as possible
  overlaps, never combined.
- Every plotted point is re-tested against the S23 Karnataka boundary. Points
  outside it are excluded and listed in the build report (expected: none,
  because the 21 out-of-state OCM records were already excluded upstream and
  are audited in ``S13_ocm_excluded_outside_karnataka.csv``).
- Missing values stay missing (shown as "Not recorded"). OCM status is shown
  as reported by OCM contributors, not as verified.
- Existing outputs are never overwritten. A rerun that produces identical
  bytes reports "unchanged"; a rerun that would change a file stops.

Only the Python standard library is used. The shapefile reader and the
point-in-polygon test are adapted from the original project's
``evinfra/analysis/build_district_table.py`` (read-only copy in
``data/reference/original_repo_snapshot/``); a test checks they give the same
polygons.

Usage:  python3 src/maps/build_karnataka_charging_map.py [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import struct
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "karnataka_charging_map_template.html"
CHECKSUMS = "data/metadata/checksums_sha256.txt"

# Inputs, as project-relative paths. Every one must be listed in CHECKSUMS.
INPUTS = {
    "ocm_sites": "data/interim/S13_ocm_karnataka_poi_flat.csv",
    "ocm_connections": "data/interim/S13_ocm_karnataka_connections_flat.csv",
    "ocm_excluded": "data/interim/S13_ocm_excluded_outside_karnataka.csv",
    "ocm_raw": "data/raw/S13_ocm_karnataka_poi_polygon_2026-11-29.json",
    "osm_points": "data/processed/S11_karnataka_charger_inventory.csv",
    "districts_2011": "data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip",
    "state_boundary": "data/processed/S23_karnataka_boundary_osm_admin.geojson",
    "district_names": "data/processed/S09_karnataka_district_indicators.csv",
}
INPUT_ROLES = {
    "ocm_sites": "OCM Karnataka sites (plotted)",
    "ocm_connections": "OCM connectors per site (details panel)",
    "ocm_excluded": "Audit of 21 out-of-state OCM records (must not be plotted)",
    "ocm_raw": "Raw OCM API response (provenance check only; not parsed)",
    "osm_points": "OSM charging points, S11 inventory (plotted)",
    "districts_2011": "Census 2011 district polygons (drawn)",
    "state_boundary": "OSM Karnataka admin boundary (drawn; state filter check)",
    "district_names": "Census 2011 code to current LGD district name and boundary notes",
}

OUTPUT_HTML = "karnataka_ev_charging_map_redesign.html"
OUTPUT_REPORT = "karnataka_ev_charging_map_redesign_build_report.json"
STATE_CODE = "29"
OVERLAP_RADIUS_M = 100.0
DISPLAY_DECIMALS = 5  # boundary vertices only (about 1 m); station coordinates stay exact

OCM_STATUSES = ["Operational", "Not Operational", "Temporarily Unavailable"]
OSM_ACCESS = ["public_tagged", "restricted_tagged", "unknown"]


class MapBuildError(RuntimeError):
    """Raised when an input fails a check or an output would be overwritten."""


# ------------------------------------------------------------------ inputs


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def registered_checksums(root: Path) -> dict[str, str]:
    table = {}
    for line in (root / CHECKSUMS).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        digest, rel = line.split(None, 1)
        table[rel.strip()] = digest
    return table


def verify_inputs(root: Path) -> list[dict[str, str]]:
    """Check every input against the project checksum register."""
    table = registered_checksums(root)
    checked = []
    for key, rel in INPUTS.items():
        path = root / rel
        if not path.is_file():
            raise MapBuildError(f"Input not found: {rel}")
        if rel not in table:
            raise MapBuildError(f"Input not in {CHECKSUMS}: {rel}")
        actual = sha256_file(path)
        if actual != table[rel]:
            raise MapBuildError(f"Checksum mismatch for {rel}: {actual} != {table[rel]}")
        checked.append({"key": key, "path": rel, "sha256": actual, "role": INPUT_ROLES[key]})
    return checked


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------ geometry


def read_census_districts(path: Path, state_code: str = STATE_CODE) -> list[dict]:
    """Census 2011 district polygons for one state from the zipped shapefile.

    Adapted from ``read_boundaries`` in the original
    ``evinfra/analysis/build_district_table.py``; same parsing, same output keys.
    """
    with zipfile.ZipFile(path) as z:
        dbf = z.read("2011_Dist.dbf")
        shp = z.read("2011_Dist.shp")
        shx = z.read("2011_Dist.shx")

    n_records, header_len, record_len = struct.unpack("<IHH", dbf[4:12])
    fields = []
    for i in range(32, header_len - 1, 32):
        name = dbf[i : i + 11].split(b"\0")[0].decode()
        fields.append((name, dbf[i + 16]))
    attrs = []
    for k in range(n_records):
        rec = dbf[header_len + k * record_len : header_len + (k + 1) * record_len]
        pos, row = 1, {}
        for name, length in fields:
            row[name] = rec[pos : pos + length].decode("latin-1").strip()
            pos += length
        attrs.append(row)

    polygons = []
    for k, row in enumerate(attrs):
        if row["ST_CEN_CD"] != state_code:
            continue
        offset = struct.unpack(">i", shx[100 + 8 * k : 104 + 8 * k])[0] * 2
        content = offset + 8
        shape_type = struct.unpack("<i", shp[content : content + 4])[0]
        if shape_type != 5:
            raise MapBuildError(f"Unexpected shape type {shape_type} for {row['DISTRICT']}")
        bbox = struct.unpack("<4d", shp[content + 4 : content + 36])
        n_parts, n_points = struct.unpack("<2i", shp[content + 36 : content + 44])
        parts = list(struct.unpack(f"<{n_parts}i", shp[content + 44 : content + 44 + 4 * n_parts]))
        start = content + 44 + 4 * n_parts
        pts = struct.unpack(f"<{2 * n_points}d", shp[start : start + 16 * n_points])
        coords = list(zip(pts[0::2], pts[1::2]))
        rings = [coords[a:b] for a, b in zip(parts, parts[1:] + [n_points])]
        polygons.append(
            {"census_code": str(int(row["censuscode"])), "name": row["DISTRICT"], "bbox": bbox, "rings": rings}
        )
    return polygons


def read_state_boundary(path: Path) -> list[dict]:
    """The S23 OSM admin boundary as a list of polygons (rings + bbox)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if len(data["features"]) != 1:
        raise MapBuildError("S23 admin boundary should hold exactly one feature")
    geom = data["features"][0]["geometry"]
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    out = []
    for poly in polys:
        rings = [[(float(x), float(y)) for x, y in ring] for ring in poly]
        xs = [x for r in rings for x, _ in r]
        ys = [y for r in rings for _, y in r]
        out.append({"rings": rings, "bbox": (min(xs), min(ys), max(xs), max(ys))})
    return out


def point_in_rings(x: float, y: float, rings) -> bool:
    """Even-odd ray casting over all rings, so holes are excluded."""
    inside = False
    for ring in rings:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                inside = not inside
    return inside


def in_polygons(x: float, y: float, polygons: list[dict]) -> list[dict]:
    return [
        p
        for p in polygons
        if p["bbox"][0] <= x <= p["bbox"][2]
        and p["bbox"][1] <= y <= p["bbox"][3]
        and point_in_rings(x, y, p["rings"])
    ]


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def flat_ring(ring) -> list[float]:
    out = []
    for x, y in ring:
        out.append(round(x, DISPLAY_DECIMALS))
        out.append(round(y, DISPLAY_DECIMALS))
    return out


# ------------------------------------------------------------------ build


def parse_coord(value: str, what: str) -> float:
    try:
        v = float(value)
    except ValueError as exc:
        raise MapBuildError(f"Non-numeric coordinate for {what}: {value!r}") from exc
    if not math.isfinite(v):
        raise MapBuildError(f"Non-finite coordinate for {what}: {value!r}")
    return v


def build(root: Path = ROOT) -> tuple[bytes, dict, dict]:
    """Return (html_bytes, payload, report). Writes nothing."""
    inputs = verify_inputs(root)
    p = {k: root / v for k, v in INPUTS.items()}

    districts = read_census_districts(p["districts_2011"])
    state = read_state_boundary(p["state_boundary"])
    names = {r["census_2011_district_code"]: r for r in read_csv(p["district_names"]) if r["census_2011_district_code"]}
    by_code = {d["census_code"]: d for d in districts}
    if set(by_code) != set(names):
        raise MapBuildError("Census 2011 codes in the shapefile and S09 do not match")

    def district_info(code: str | None) -> dict[str, str]:
        if not code:
            return {"district_2011_code": "", "district_2011_name": "", "district_lgd_code": "", "district_lgd_name": ""}
        return {
            "district_2011_code": code,
            "district_2011_name": by_code[code]["name"],
            "district_lgd_code": names[code]["lgd_district_code"],
            "district_lgd_name": names[code]["lgd_district_name"],
        }

    def district_of(lon: float, lat: float) -> str | None:
        hits = in_polygons(lon, lat, [{"bbox": d["bbox"], "rings": d["rings"], "code": d["census_code"]} for d in districts])
        if len(hits) > 1:
            raise MapBuildError(f"Point ({lon}, {lat}) falls in several districts")
        return hits[0]["code"] if hits else None

    excluded_by_map: list[dict] = []

    # ---- OCM
    ocm_rows = read_csv(p["ocm_sites"])
    excluded_upstream = read_csv(p["ocm_excluded"])
    excluded_ids = {r["ocm_id"] for r in excluded_upstream}
    raw_sha = next(i["sha256"] for i in inputs if i["key"] == "ocm_raw")
    connections = defaultdict(list)
    for c in read_csv(p["ocm_connections"]):
        connections[c["ocm_id"]].append(
            {k: c[k] for k in ("connection_id", "connection_type", "level", "current_type", "power_kw", "amps", "voltage", "quantity", "status_type")}
        )
    if len({r["ocm_id"] for r in ocm_rows}) != len(ocm_rows):
        raise MapBuildError("Duplicate ocm_id in the OCM site table")
    if set(connections) - {r["ocm_id"] for r in ocm_rows}:
        raise MapBuildError("OCM connections reference sites not in the site table")

    ocm = []
    for r in ocm_rows:
        oid = r["ocm_id"]
        lat, lon = parse_coord(r["latitude"], oid), parse_coord(r["longitude"], oid)
        if r["source_sha256"] != raw_sha:
            raise MapBuildError(f"OCM {oid}: source_sha256 does not match the raw file")
        reasons = []
        if oid in excluded_ids:
            reasons.append("listed in the upstream out-of-state exclusion audit")
        if r["inside_karnataka_boundary"] != "yes":
            reasons.append(f"inside_karnataka_boundary = {r['inside_karnataka_boundary']!r}")
        if not in_polygons(lon, lat, state):
            reasons.append("outside the S23 Karnataka admin boundary")
        if reasons:
            excluded_by_map.append({"source": "OCM", "id": oid, "latitude": r["latitude"], "longitude": r["longitude"], "reasons": reasons})
            continue
        code = district_of(lon, lat)
        flags = []
        if code is None:
            flags.append(
                "Inside the OSM Karnataka state boundary but not inside any Census 2011 district polygon "
                "(the two boundary datasets differ at the coast or border); no district assigned."
            )
        if code == "565":
            flags.append("Inside the 2011 Ballari polygon; may lie in present-day Vijayanagar (LGD 738).")
        if len(connections[oid]) != int(r["connections_listed"] or 0):
            raise MapBuildError(f"OCM {oid}: connections_listed does not match the connector table")
        ocm.append(
            {
                "id": oid,
                "uuid": r["ocm_uuid"],
                "title": r["title"],
                "address_line1": r["address_line1"],
                "town": r["town"],
                "postcode": r["postcode"],
                "state_as_recorded": r["state_or_province_as_recorded"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "lat": lat,
                "lon": lon,
                "operator": r["operator"],
                "usage_type": r["usage_type"],
                "status_type": r["status_type"],
                "number_of_points": r["number_of_points"],
                "max_connection_power_kw": r["max_connection_power_kw"],
                "data_provider": r["data_provider"],
                "data_provider_licence": r["data_provider_licence"],
                "date_created": r["date_created"],
                "date_last_status_update": r["date_last_status_update"],
                "date_last_verified": r["date_last_verified"],
                "source_file": r["source_file"],
                "connections": connections[oid],
                **district_info(code),
                "flags": flags,
            }
        )

    # ---- OSM
    osm_rows = read_csv(p["osm_points"])
    if len({r["inventory_id"] for r in osm_rows}) != len(osm_rows):
        raise MapBuildError("Duplicate inventory_id in S11")
    osm_fields = (
        "source_record_id", "osm_element_type", "coordinate_basis", "osm_version", "osm_last_edited",
        "name", "operator", "brand", "access_tag", "access_class", "fee", "capacity_tag", "socket_tags",
        "output_tags", "battery_swapping_tag", "check_date", "compat_motorcar", "compat_motorcycle",
        "compat_scooter", "compat_bicycle", "operational_status", "possible_duplicate_of", "source_ids",
        "district_assignment_note",
    )
    osm = []
    for r in osm_rows:
        iid = r["inventory_id"]
        lat, lon = parse_coord(r["latitude"], iid), parse_coord(r["longitude"], iid)
        if not in_polygons(lon, lat, state):
            excluded_by_map.append({"source": "OSM", "id": iid, "latitude": r["latitude"], "longitude": r["longitude"], "reasons": ["outside the S23 Karnataka admin boundary"]})
            continue
        code = r["census_2011_district_code"] or None
        if district_of(lon, lat) != code:
            raise MapBuildError(f"{iid}: S11 district code differs from the point-in-polygon result")
        info = district_info(code)
        if code and info["district_lgd_code"] != r["lgd_district_code"]:
            raise MapBuildError(f"{iid}: S11 LGD code differs from S09")
        flags = [r["district_assignment_note"]] if r["district_assignment_note"] else []
        osm.append({"id": iid, "latitude": r["latitude"], "longitude": r["longitude"], "lat": lat, "lon": lon,
                    **{k: r[k] for k in osm_fields}, **info, "flags": flags})

    # ---- disclosed relationships (never merged)
    coloc = defaultdict(list)
    for rec in ocm:
        coloc[(rec["latitude"], rec["longitude"])].append(rec["id"])
    for rec in ocm:
        rec["colocated_same_source"] = [i for i in coloc[(rec["latitude"], rec["longitude"])] if i != rec["id"]]
    coloc_osm = defaultdict(list)
    for rec in osm:
        coloc_osm[(rec["latitude"], rec["longitude"])].append(rec["id"])
    for rec in osm:
        rec["colocated_same_source"] = [i for i in coloc_osm[(rec["latitude"], rec["longitude"])] if i != rec["id"]]
        rec["possible_duplicate_of"] = [x for x in rec["possible_duplicate_of"].split(";") if x]

    pairs = []
    for o in osm:
        o["near_other_source"] = []
    for m in ocm:
        m["near_other_source"] = []
        for o in osm:
            d = distance_m(m["lat"], m["lon"], o["lat"], o["lon"])
            if d <= OVERLAP_RADIUS_M:
                m["near_other_source"].append({"source": "OSM", "id": o["id"], "distance_m": round(d)})
                o["near_other_source"].append({"source": "OCM", "id": m["id"], "distance_m": round(d)})
                pairs.append({"ocm_id": m["id"], "osm_id": o["id"], "distance_m": round(d, 1)})

    # ---- district layer with record counts
    count_ocm = Counter(r["district_2011_code"] for r in ocm)
    count_osm = Counter(r["district_2011_code"] for r in osm)
    district_layer = []
    for d in sorted(districts, key=lambda d: d["name"]):
        n = names[d["census_code"]]
        district_layer.append(
            {
                "code": d["census_code"],
                "name_2011": d["name"],
                "lgd_code": n["lgd_district_code"],
                "lgd_name": n["lgd_district_name"],
                "note": n["boundary_note"],
                "ocm_records": count_ocm.get(d["census_code"], 0),
                "osm_records": count_osm.get(d["census_code"], 0),
                "rings": [flat_ring(r) for r in d["rings"]],
            }
        )

    payload = {
        "meta": {
            "title": "Karnataka EV Charging Infrastructure: OCM and OSM record explorer",
            "builder": "src/maps/build_karnataka_charging_map.py",
            "inputs": inputs,
            "overlap_radius_m": OVERLAP_RADIUS_M,
            "ocm_statuses": OCM_STATUSES,
            "osm_access_classes": OSM_ACCESS,
            "counts": {
                "ocm_plotted": len(ocm),
                "osm_plotted": len(osm),
                "ocm_upstream_excluded_out_of_state": len(excluded_upstream),
                "excluded_by_map": len(excluded_by_map),
                "districts": len(district_layer),
                "cross_source_pairs_within_radius": len(pairs),
            },
        },
        "districts": district_layer,
        "state_boundary": [flat_ring(r) for poly in state for r in poly["rings"]],
        "ocm": ocm,
        "osm": osm,
    }

    report = {
        "builder": payload["meta"]["builder"],
        "inputs": inputs,
        "records_in_inputs": {"ocm_sites": len(ocm_rows), "ocm_connections": sum(len(v) for v in connections.values()), "osm_points": len(osm_rows)},
        "records_plotted": {"OCM": len(ocm), "OSM": len(osm)},
        "ocm_connectors_shown": sum(len(r["connections"]) for r in ocm),
        "exclusions": {
            "ocm_upstream_out_of_state": {
                "count": len(excluded_upstream),
                "audit_file": INPUTS["ocm_excluded"],
                "by_state_as_recorded": dict(sorted(Counter(r["state_or_province_as_recorded"] for r in excluded_upstream).items())),
                "note": "Present in the raw OCM response only; not in the site table; not plotted.",
            },
            "excluded_by_map": excluded_by_map,
        },
        "district_layer": {"polygons": len(district_layer), "vertices": sum(len(r) // 2 for d in district_layer for r in d["rings"])},
        "flags": {
            "ocm_not_in_any_2011_district_polygon": [r["id"] for r in ocm if not r["district_2011_code"]],
            "ocm_records_sharing_exact_coordinates": sorted(r["id"] for r in ocm if r["colocated_same_source"]),
            "osm_records_sharing_exact_coordinates": sorted(r["id"] for r in osm if r["colocated_same_source"]),
            "osm_possible_duplicate_flagged_in_s11": sorted(r["id"] for r in osm if r["possible_duplicate_of"]),
        },
        "cross_source_pairs_within_radius": {"radius_m": OVERLAP_RADIUS_M, "pairs": pairs, "note": "Listed only; not merged; not verified as the same site."},
        "status_counts_ocm_as_reported": dict(sorted(Counter(r["status_type"] for r in ocm).items())),
        "access_class_counts_osm": dict(sorted(Counter(r["access_class"] for r in osm).items())),
        "outputs": {"html": OUTPUT_HTML, "report": OUTPUT_REPORT},
    }

    html = render_html(payload)
    return html, payload, report


def embed_json(obj) -> str:
    """JSON that is safe inside a <script type="application/json"> element."""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=False)
    return text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


def render_html(payload: dict) -> bytes:
    template = TEMPLATE.read_text(encoding="utf-8")
    marker = "__MAP_DATA_JSON__"
    if template.count(marker) != 1:
        raise MapBuildError("Template must contain the data marker exactly once")
    return template.replace(marker, embed_json(payload)).encode("utf-8")


# ------------------------------------------------------------------ output


def write_new(path: Path, data: bytes) -> str:
    """Create ``path``; never overwrite. Identical existing bytes count as done."""
    if path.exists():
        if path.read_bytes() == data:
            return "unchanged"
        raise MapBuildError(f"{path} exists with different content; not overwriting. Use --out-dir for a new location.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)
    return "created"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=ROOT / "outputs" / "maps")
    args = ap.parse_args(argv)
    try:
        html, _payload, report = build(ROOT)
        report_bytes = (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        out = args.out_dir.resolve()
        results = {
            OUTPUT_HTML: write_new(out / OUTPUT_HTML, html),
            OUTPUT_REPORT: write_new(out / OUTPUT_REPORT, report_bytes),
        }
        after = verify_inputs(ROOT)  # inputs must still match the register
        assert after == report["inputs"]
    except MapBuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for name, status in results.items():
        print(f"{status:9s} {out / name}  sha256={sha256_file(out / name)}")
    print(f"plotted: OCM {report['records_plotted']['OCM']}, OSM {report['records_plotted']['OSM']}; "
          f"excluded by map: {len(report['exclusions']['excluded_by_map'])}; "
          f"upstream OCM out-of-state (not plotted): {report['exclusions']['ocm_upstream_out_of_state']['count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
