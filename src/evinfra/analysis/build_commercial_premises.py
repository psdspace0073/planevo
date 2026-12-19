"""Commercial and private charging-host premises in Karnataka from OpenStreetMap (S72), Portion 8 parameter 64.

Input: data/raw/S21 OSM extract (read only) and the S23 Karnataka admin boundary. Output (new file, never overwritten
when different): data/processed/S72_osm_commercial_premises.geojson, one point per premise with its tags, mapped
footprint area and the rule that admitted it.

Premise types (planner.premise_types in configs/prediction_engine.json uses the same keys):
  mall           shop=mall
  retail_centre  shop=department_store or wholesale; shop=supermarket and named landuse=retail only with a mapped footprint
  office_park    landuse=commercial / office=* areas whose name says tech, IT or business park (footprint required)
  hotel          tourism=hotel, motel or resort with size evidence (footprint, stars >= 3 or rooms >= 50)
  market         amenity=marketplace
  wayside        highway=services or rest_area; restaurants, cafes and food courts named "dhaba"
Size thresholds are assumptions that keep single shops and lodges out (Portion 8: "identifiable premises", not every shop);
premises left out for lack of size evidence are counted, never silently dropped. Ownership is presumed private from the
premise type: no owner is identified. Footfall, parking capacity and hosting interest are not in OSM and stay missing.

    PYTHONPATH=src python -m evinfra.analysis.build_commercial_premises [--check]      # several minutes
"""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

from evinfra.analysis.build_osm_karnataka_layers import BandedPolygon
from evinfra.ingestion import osm_pbf

ROOT = Path(__file__).resolve().parents[3]
PBF = ROOT / "data/raw/S21_osmfr_karnataka_2026-10-23.osm.pbf"
BOUNDARY = ROOT / "data/processed/S23_karnataka_boundary_osm_admin.geojson"
OUT = ROOT / "data/processed/S72_osm_commercial_premises.geojson"

MIN_AREA_M2 = {"supermarket": 2000, "landuse_retail": 5000, "office_park": 5000, "hotel": 2000}  # assumption
SAME_PREMISE_M = 100  # as planner.candidate_sources.exclude_within_m_of_osm_candidate
PARK = re.compile(r"tech ?park|techno ?park|it ?park|i ?park|business park|software (?:park|technology park)|tech gardens|sez\b|special economic zone"
                  r"|corporate park|innovation campus|technology (?:park|place|cent(?:er|re))|world trade cent(?:er|re)|knowledge park", re.I)
WAYSIDE_FOOD = {"restaurant", "cafe", "fast_food", "food_court"}


def _int(v: str | None) -> int | None:
    m = re.match(r"\s*(\d+)", v or "")
    return int(m.group(1)) if m else None


def classify(t: dict, area: float | None) -> tuple[str | None, str]:
    """(premise type or None, rule). None with a rule starting 'no size' = matched a type but lacked size evidence."""
    shop, tour = t.get("shop"), t.get("tourism")
    if shop == "mall":
        return "mall", "shop=mall"
    if shop in ("department_store", "wholesale"):
        return "retail_centre", f"shop={shop}"
    if shop == "supermarket":
        return ("retail_centre", "shop=supermarket with footprint >= 2000 m2") if area and area >= MIN_AREA_M2["supermarket"] else (None, "no size evidence: shop=supermarket")
    if t.get("amenity") == "marketplace":
        return "market", "amenity=marketplace"
    if t.get("highway") in ("services", "rest_area"):
        return "wayside", f"highway={t['highway']}"
    if t.get("amenity") in WAYSIDE_FOOD and "dhaba" in (t.get("name") or "").lower():
        return "wayside", f"amenity={t['amenity']} named dhaba"
    if tour in ("hotel", "motel", "resort"):
        stars, rooms = _int(t.get("stars")), _int(t.get("rooms"))
        if (area and area >= MIN_AREA_M2["hotel"]) or (stars and stars >= 3) or (rooms and rooms >= 50):
            return "hotel", f"tourism={tour} with footprint >= 2000 m2, stars >= 3 or rooms >= 50"
        return None, f"no size evidence: tourism={tour}"
    if PARK.search(t.get("name") or "") and (t.get("landuse") == "commercial" or "office" in t):
        return ("office_park", "named tech / IT / business park with footprint >= 5000 m2") if area and area >= MIN_AREA_M2["office_park"] else (None, "no size evidence: named park")
    if t.get("landuse") == "retail" and t.get("name"):
        return ("retail_centre", "named landuse=retail with footprint >= 5000 m2") if area and area >= MIN_AREA_M2["landuse_retail"] else (None, "no size evidence: named landuse=retail")
    return None, "not a premise type"


def match(t: dict) -> bool:
    return (t.get("shop") in ("mall", "department_store", "wholesale", "supermarket") or t.get("tourism") in ("hotel", "motel", "resort")
            or t.get("amenity") == "marketplace" or t.get("highway") in ("services", "rest_area")
            or (t.get("amenity") in WAYSIDE_FOOD and "dhaba" in (t.get("name") or "").lower())
            or (bool(PARK.search(t.get("name") or "")) and (t.get("landuse") == "commercial" or "office" in t))
            or (t.get("landuse") == "retail" and bool(t.get("name"))))


def footprint(e: dict) -> tuple[list[list[float]], float | None]:
    """(vertices, area m2 of the closed outer outline or None). Missing vertices are skipped, never invented."""
    if e["type"] == "node":
        return [[e["lon"], e["lat"]]], None
    lines = [e.get("geometry") or []] if e["type"] == "way" else [m.get("geometry") or [] for m in e.get("members", []) if m["type"] == "way" and m.get("role") in ("outer", "")]
    area, pts = 0.0, []
    for g in lines:
        ring = [[p["lon"], p["lat"]] for p in g if p]
        pts += ring
        if len(ring) >= 4 and ring[0] == ring[-1] and len(ring) == len(g):
            k = 111320 * math.cos(math.radians(sum(p[1] for p in ring) / len(ring)))
            area += abs(sum(a[0] * k * b[1] * 110540 - b[0] * k * a[1] * 110540 for a, b in zip(ring, ring[1:]))) / 2
    return pts, (area or None)


def hav_m(a: list[float], b: list[float]) -> float:
    la1, la2, dl = math.radians(a[1]), math.radians(b[1]), math.radians(b[0] - a[0])
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dl / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))


def build() -> bytes:
    elements, _ = osm_pbf.select(PBF, [osm_pbf.LayerSpec("c", match)])
    gj = json.loads(BOUNDARY.read_text(encoding="utf-8"))
    admin = BandedPolygon([[tuple(p) for p in ring] for f in gj["features"] for poly in f["geometry"]["coordinates"] for ring in poly])
    rows, left = [], Counter()
    for e in elements["c"]:
        pts, area = footprint(e)
        if not pts:
            left["no coordinates"] += 1
            continue
        t = e["tags"]
        kind, rule = classify(t, area)
        if kind is None:
            left[rule] += 1
            continue
        lons, lats = [p[0] for p in pts], [p[1] for p in pts]
        xy = [round((min(lons) + max(lons)) / 2, 7), round((min(lats) + max(lats)) / 2, 7)]
        if not admin.contains(*xy):
            left["outside the Karnataka admin boundary"] += 1
            continue
        addr = ", ".join(t[k] for k in ("addr:housenumber", "addr:street", "addr:suburb", "addr:city", "addr:postcode") if t.get(k))
        rows.append({"premise_id": f"KA-COMM-{e['type']}-{e['id']}", "osm_id": f"{e['type']}/{e['id']}", "premise_type": kind, "rule": rule,
                     "name": t.get("name"), "brand": t.get("brand"), "operator": t.get("operator"), "address": addr or None,
                     "footprint_m2": round(area) if area else None, "geometry_note": "OSM node" if e["type"] == "node" else "bounding-box centre of the mapped outline",
                     "opening_hours": t.get("opening_hours"), "stars": t.get("stars"), "rooms": t.get("rooms"),
                     "parking_tag": t.get("parking"), "capacity_tag": t.get("capacity"), "access": t.get("access"),
                     "ownership": "private_commercial", "ownership_basis": "presumed from the premise type; owner not identified", "xy": xy})
    # one premise mapped twice (a mall node inside the mall outline): keep the one with the larger footprint, then the lower id
    rows.sort(key=lambda r: (-(r["footprint_m2"] or 0), r["osm_id"]))
    keep: list[dict] = []
    for r in rows:
        if any(k["premise_type"] == r["premise_type"] and hav_m(k["xy"], r["xy"]) <= SAME_PREMISE_M for k in keep if abs(k["xy"][1] - r["xy"][1]) < 0.002):
            left[f"same premise mapped twice (<= {SAME_PREMISE_M} m, same type)"] += 1
            continue
        keep.append(r)
    keep.sort(key=lambda r: r["premise_id"])
    feats = [{"type": "Feature", "properties": {k: v for k, v in r.items() if k != "xy"}, "geometry": {"type": "Point", "coordinates": r["xy"]}} for r in keep]
    doc = {"type": "FeatureCollection", "dataset_id": "S72", "source": PBF.relative_to(ROOT).as_posix(), "boundary": BOUNDARY.relative_to(ROOT).as_posix(),
           "source_date": "2026-10-23 (OSM France extract)", "licence": "ODbL 1.0, OpenStreetMap contributors (redistributable with attribution and share-alike)",
           "counts": dict(sorted(Counter(r["premise_type"] for r in keep).items())), "left_out": dict(sorted(left.items())),
           "size_thresholds_m2": MIN_AREA_M2, "size_thresholds_basis": "assumption: keeps single shops and small lodges out",
           "limitations": ["OSM coverage of commercial premises is uneven and strongest in Bengaluru; absence is not evidence of no premise.",
                           "Ownership is presumed private from the premise type; no owner, lease or hosting interest is known.",
                           "No footfall, parking capacity or grid capacity is held; OSM capacity tags count vehicles, not kW.",
                           "Coordinates are OSM nodes or bounding-box centres of mapped outlines, not parking or entry points."],
           "features": feats}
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
    print(f"{OUT.name}: written ({len(data)} bytes) {json.loads(data)['counts']} left out {json.loads(data)['left_out']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
