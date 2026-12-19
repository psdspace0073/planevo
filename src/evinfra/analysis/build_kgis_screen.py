"""Validate the S67 K-GIS (KSRSAC) layers acquired for land and amenity screening (register E2).

Inputs: data/raw/S67_kgis_* (saved unchanged by fetch_official_documents.py S67). Output (never overwritten when
different; --check compares): data/processed/S67_kgis_summary.json with feature counts, coordinate validity against
a Karnataka bounding box, duplicate geometries, attribute breakdowns and limitations. Nothing is joined to the engine.

    PYTHONPATH=src python -m evinfra.analysis.build_kgis_screen [--check]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from evinfra.analysis.build_planning_grid_evidence import sha256

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "S67_kgis_summary.json"
BBOX = (74.0, 11.5, 78.7, 18.5)  # lon/lat envelope of Karnataka (S20 extent, rounded outward)
LAYERS = {
    "kiadb_industrial_areas": ("S67_kgis_kiadb_industrial_areas_2026-12-09.geojson", "industryname"),
    "flood_vulnerable_locations": ("S67_kgis_flood_vulnerable_locations_2026-12-09.geojson", "ZONE"),
    "transport_depots": ("S67_kgis_transport_depots_2026-12-09.geojson", "Department"),
    "bescom_escom_boundary": ("S67_kgis_bescom_escom_boundary_2026-12-09.geojson", "EscomName"),
}


def coords(geom: dict) -> list[tuple[float, float]]:
    def walk(c):
        if isinstance(c[0], (int, float)):
            yield (c[0], c[1])
        else:
            for x in c:
                yield from walk(x)
    return list(walk(geom["coordinates"])) if geom else []


def build() -> dict:
    out = {"dataset_id": "S67", "title": "K-GIS (KSRSAC) layers for land and amenity screening: validation",
           "service": "https://kgis.ksrsac.in/kgismaps2/rest/services (ArcGIS Server 11.5; capabilities Map, Query, Data; no token)",
           "terms": "not stated on the service; treat as government data pending KSRSAC confirmation", "layers": {}}
    for key, (name, attr) in LAYERS.items():
        path = RAW / name
        fc = json.loads(path.read_text(encoding="utf-8"))
        feats = fc["features"]
        pts = [coords(f.get("geometry")) for f in feats]
        flat = [c for p in pts for c in p]
        inside = sum(1 for x, y in flat if BBOX[0] <= x <= BBOX[2] and BBOX[1] <= y <= BBOX[3])
        geoms = Counter(json.dumps(f.get("geometry"), sort_keys=True) for f in feats)
        out["layers"][key] = {
            "file": name, "sha256": sha256(path), "features": len(feats),
            "geometry_types": dict(Counter((f.get("geometry") or {}).get("type") for f in feats)),
            "missing_geometry": sum(1 for f in feats if not f.get("geometry")),
            "coordinates_inside_karnataka_bbox": f"{inside}/{len(flat)}",
            "duplicate_geometries": sum(n - 1 for n in geoms.values() if n > 1),
            "fields": sorted(feats[0]["properties"]) if feats else [],
            f"by_{attr}": dict(Counter(str(f["properties"].get(attr)) for f in feats).most_common(12)),
        }
    meta = json.loads((RAW / "S67_kgis_govt_land_layer_metadata_2026-12-09.json").read_text(encoding="utf-8"))
    cnt = json.loads((RAW / "S67_kgis_govt_land_count_2026-12-09.json").read_text(encoding="utf-8"))
    out["govt_land_layer"] = {"features": cnt["count"], "geometry": meta.get("geometryType"),
                              "fields": [f["name"] for f in meta.get("fields") or []],
                              "status": "metadata and count only; parcels not downloaded (752k survey-number polygons with government-owned extent share)"}
    out["limitations"] = [
        "Government ownership of a survey number is not legal availability: no lease, allotment, encumbrance or use record is attached.",
        "Flood-vulnerable locations are ward points (Bengaluru), not statewide flood extents; river/reservoir inundation layers were not downloaded.",
        "Depot points carry department and name; no area, ownership or electrical capacity. Staff phone and e-mail fields were not requested.",
        "Only the BESCOM boundary was taken; MESCOM, HESCOM, GESCOM and CESC boundaries were not located on this service.",
        "None of these layers is joined to the engine or the siting screen yet.",
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    data = (json.dumps(build(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if OUT.exists():
        same = OUT.read_bytes() == data
        print("unchanged" if same else "DIFFERS")
        if not same and not args.check:
            raise SystemExit(f"{OUT} exists with different content; not overwritten")
        return 0 if same else 1
    if args.check:
        print("missing")
        return 1
    OUT.write_bytes(data)
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
