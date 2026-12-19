"""Restricted land in Karnataka from OpenStreetMap (S71): military areas and prisons, as polygons.

Input: data/raw/S21 OSM extract (read only). Output: data/processed/S71_osm_restricted_zones.geojson (new file; never
overwritten when different). Used by evinfra.prediction.eligibility: a premise inside one of these areas is not proposed
as a public charging site. OSM mapping is incomplete, so absence of a zone never shows that a premise is open.

    PYTHONPATH=src python -m evinfra.analysis.build_restricted_zones [--check]      # several minutes
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from evinfra.analysis.build_osm_karnataka_layers import assemble_rings
from evinfra.ingestion import osm_pbf

ROOT = Path(__file__).resolve().parents[3]
PBF = ROOT / "data/raw/S21_osmfr_karnataka_2026-10-23.osm.pbf"
OUT = ROOT / "data/processed/S71_osm_restricted_zones.geojson"


def zone_type(t: dict) -> str | None:
    if t.get("amenity") == "prison":
        return "prison"
    if t.get("landuse") == "military" or t.get("military") not in (None, "no"):
        return "defence"
    return None


def outer_rings(e: dict) -> list[list[tuple[float, float]]]:
    lines = [e["geometry"]] if e["type"] == "way" else [m["geometry"] for m in e["members"] if m["type"] == "way" and m["role"] in ("outer", "")]
    lines = [[(p["lon"], p["lat"]) for p in g if p] for g in lines if g]
    lines = [ln for ln in lines if len(ln) > 1]
    closed = [ln for ln in lines if ln[0] == ln[-1] and len(ln) > 3]
    rest = [ln for ln in lines if ln[0] != ln[-1]]
    try:
        closed += assemble_rings(rest) if e["type"] == "relation" and rest else []
    except ValueError:  # an outline broken at the edge of the extract: keep what is closed, never close it ourselves
        pass
    return closed


def build() -> bytes:
    elements, _ = osm_pbf.select(PBF, [osm_pbf.LayerSpec("zones", lambda t: zone_type(t) is not None, node=False)])
    feats, skipped = [], 0
    for e in sorted(elements["zones"], key=lambda e: (e["type"], e["id"])):
        rings = outer_rings(e)
        if not rings:
            skipped += 1
            continue
        t = e["tags"]
        feats.append({"type": "Feature", "properties": {"osm_id": f"{e['type']}/{e['id']}", "zone": zone_type(t), "name": t.get("name")},
                      "geometry": {"type": "MultiPolygon", "coordinates": [[[[round(x, 7), round(y, 7)] for x, y in r]] for r in rings]}})
    doc = {"type": "FeatureCollection", "dataset_id": "S71", "source": PBF.relative_to(ROOT).as_posix(), "licence": "ODbL 1.0, OpenStreetMap contributors",
           "counts": dict(Counter(f["properties"]["zone"] for f in feats)), "elements_without_closed_outline": skipped, "features": feats}
    return (json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    data = build()
    if OUT.exists() or args.check:
        same = OUT.exists() and OUT.read_bytes() == data
        print(f"{OUT.name}: {'identical' if same else 'DIFFERS or missing'}")
        return 0 if same else 1
    OUT.write_bytes(data)
    print(f"{OUT.name}: written ({len(data)} bytes) {json.loads(data)['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
