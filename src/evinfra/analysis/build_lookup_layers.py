"""Intelligence Lookup layers (read-only current-state context for the Scenario Workspace Lookup view).

Everything here is an existing project table, re-packed for the browser; nothing new is downloaded or estimated.

  amenities    S23 OSM amenity points (data/processed/S23_osm_ka_amenities.geojson) in five groups: education, health,
               government and civic offices, entertainment venues, bus stations. OSM completeness is not known: a count is
               "mapped in OSM", never "existing".
  commercial   S72 OSM commercial host premises (malls, retail centres, markets, office parks, hotels, wayside stops).
  bee_sites    S18/S19 BEE public charging list: operator (CPO) names and charger-standard rows per site, keyed by the
               engine bundle's site id (joined on the identical coordinates the bundle copied from S19). Listed, not
               operational; ratings have no stated unit.
  census       S09 Census 2011 district figures (population total/rural/urban, households, area, towns, villages).
  dt           S68 BESCOM distribution transformers counted per Census 2011 district, ULB and KIADB estate (point in polygon
               over the bundle's polygons) by nameplate rating value (unit not stated). BESCOM area only.

    PYTHONPATH=src python -m evinfra.analysis.build_lookup_layers [--check] [--force]

Writes only outputs/lookup/lookup_layers.json (refuses to overwrite a different file without --force).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from evinfra.analysis.build_osm_karnataka_layers import BandedPolygon

ROOT = Path(__file__).resolve().parents[3]
P = ROOT / "data/processed"
IN = {
    "bundle": ROOT / "outputs/dynamic/engine_bundle.json",
    "amenities": P / "S23_osm_ka_amenities.geojson",
    "commercial": P / "S72_osm_commercial_premises.geojson",
    "bee_rows": P / "S18_karnataka_bee_pcs_rows.csv",
    "bee_sites": P / "S19_karnataka_bee_pcs_sites.csv",
    "census": P / "S09_karnataka_district_indicators.csv",
    "dt": P / "S68_bescom_distribution_transformers.csv",
}
OUT = ROOT / "outputs/lookup/lookup_layers.json"

GROUPS = {  # OSM amenity values per Lookup group
    "education": ["school", "college", "university", "kindergarten"],
    "health": ["hospital", "clinic", "doctors", "dentist"],
    "government": ["townhall", "courthouse", "police", "post_office", "public_building", "fire_station"],
    "entertainment": ["cinema", "theatre", "events_venue", "arts_centre"],
    "bus_station": ["bus_station"],
}
DT_CLASSES = [25, 63, 100, 250, 500]  # standard sizes seen in the layer; anything else counts as "other"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def closed(ring):
    return ring if ring[0] == ring[-1] else ring + [ring[0]]


class Poly:
    def __init__(self, rings):
        rings = [closed([tuple(p) for p in r]) for r in rings]
        xs = [p[0] for r in rings for p in r]; ys = [p[1] for r in rings for p in r]
        self.box = (min(xs), min(ys), max(xs), max(ys))
        self.bp = BandedPolygon(rings)

    def contains(self, lon, lat):
        b = self.box
        return b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and self.bp.contains(lon, lat)


def build() -> dict:
    b = json.loads(IN["bundle"].read_text(encoding="utf8"))
    sc = {c: i for i, c in enumerate(b["sites"]["columns"])}
    site_at = {(round(r[sc["lat"]], 6), round(r[sc["lon"]], 6)): r[sc["id"]] for r in b["sites"]["rows"]}

    # amenities (S23)
    am_types = [t for g in GROUPS.values() for t in g]
    am = json.loads(IN["amenities"].read_text(encoding="utf8"))["features"]
    pts = []
    for f in am:
        t = f["properties"].get("amenity")
        if t in am_types:
            lon, lat = f["geometry"]["coordinates"]
            pts.append([round(lat, 5), round(lon, 5), am_types.index(t), f["properties"].get("name") or ""])
    pts.sort(key=lambda r: (r[2], r[0], r[1], r[3]))

    # commercial host premises (S72)
    cm = json.loads(IN["commercial"].read_text(encoding="utf8"))["features"]
    ctypes = sorted({f["properties"]["premise_type"] for f in cm})
    com = sorted([[round(f["geometry"]["coordinates"][1], 5), round(f["geometry"]["coordinates"][0], 5), ctypes.index(f["properties"]["premise_type"]), f["properties"].get("name") or "", f["properties"].get("footprint_m2")] for f in cm])

    # BEE operators and charger standards per bundle site
    s19 = {r["site_id"]: r for r in csv.DictReader(IN["bee_sites"].open(encoding="utf8"))}
    ops: dict[str, set] = defaultdict(set); std: dict[str, Counter] = defaultdict(Counter); unmatched = 0
    for r in csv.DictReader(IN["bee_rows"].open(encoding="utf8")):
        s = s19.get(r["site_id"])
        sid = s and site_at.get((round(float(s["latitude"]), 6), round(float(s["longitude"]), 6)))
        if not sid:
            unmatched += 1; continue
        if r["cpo_name"].strip():
            ops[sid].add(r["cpo_name"].strip())
        n = int(r["connector_count"]) if (r["connector_count"] or "").isdigit() else None
        std[sid][r["charger_type"].strip() or "not stated"] += 1
        std[sid]["__connectors__"] += n or 0
    op_names = sorted({o for v in ops.values() for o in v})
    std_names = sorted({k for v in std.values() for k in v if k != "__connectors__"})
    bee = {sid: [[op_names.index(o) for o in sorted(ops.get(sid, ()))], {std_names.index(k): v for k, v in sorted(std[sid].items()) if k != "__connectors__"}] for sid in sorted(std)}

    # Census 2011 (S09)
    keep = ["census_2011_population_total", "census_2011_population_rural", "census_2011_population_urban", "census_2011_households_total",
            "census_2011_area_sqkm", "census_2011_villages_inhabited", "census_2011_towns"]
    census = {}
    for r in csv.DictReader(IN["census"].open(encoding="utf8")):
        code = r["census_2011_district_code"].strip()
        if code and code not in census:  # S09 is per LGD district: Vijayanagar repeats Ballari's 2011 figures, counted once
            census[code] = {"name": r["census_2011_name"], **{k.replace("census_2011_", ""): (float(r[k]) if r[k] else None) for k in keep}}

    # BESCOM distribution transformers (S68) per Census district, ULB and KIADB estate
    dists = [(d["census_code"], Poly(d["rings"])) for d in b["districts"]]
    L = b["phase1_layers"]
    ulbs = [(r[0], Poly(r[-1])) for r in L["ulb"]["rows"]]
    estates = [(r[0], Poly(r[-1])) for r in L["kiadb"]["rows"]]
    blank = lambda: [0] * (len(DT_CLASSES) + 1)
    dt_d, dt_u, dt_k = defaultdict(blank), defaultdict(blank), defaultdict(blank)
    n_dt = outside = 0
    for r in csv.DictReader(IN["dt"].open(encoding="utf8")):
        lat, lon = float(r["lat"]), float(r["lon"]); n_dt += 1
        v = float(r["rating_unit_not_stated"]) if r["rating_unit_not_stated"] else None
        k = DT_CLASSES.index(int(v)) if v is not None and v in DT_CLASSES else len(DT_CLASSES)
        d = next((c for c, p in dists if p.contains(lon, lat)), None)
        if d is None:
            outside += 1
        else:
            dt_d[d][k] += 1
        for name, p in ulbs:
            if p.contains(lon, lat):
                dt_u[name][k] += 1; break
        for name, p in estates:
            if p.contains(lon, lat):
                dt_k[name][k] += 1; break

    return {
        "title": "Intelligence Lookup layers (re-packed existing project tables; read-only)",
        "built_by": "PYTHONPATH=src python -m evinfra.analysis.build_lookup_layers",
        "inputs_sha256": {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in IN.values()},
        "amenities": {"types": am_types, "groups": GROUPS, "columns": ["lat", "lon", "type", "name"], "rows": pts,
                      "source": "S23 OpenStreetMap amenity points (Karnataka extract, OSM 2026-10-23)", "licence": "ODbL (OpenStreetMap contributors)",
                      "limitations": ["Mapped in OpenStreetMap only: completeness is unknown and varies by place; a count is never a census of facilities.",
                                      "Amenity points only (no areas): parks, sports grounds and stadiums are not in this layer."]},
        "commercial": {"types": ctypes, "columns": ["lat", "lon", "type", "name", "footprint_m2"], "rows": com,
                       "source": "S72 OSM commercial host premises (from S21 OSM extract 2026-10-23)",
                       "limitations": ["Size thresholds are assumptions (single shops excluded); OSM completeness unknown.", "Ownership presumed private; footfall and floor area are not held."]},
        "bee_sites": {"operators": op_names, "standards": std_names, "sites": bee, "rows_not_joined": unmatched,
                      "source": "S18/S19 BEE public charging station list (Karnataka rows, list to 2025-10-26)",
                      "limitations": ["Listed, not confirmed operational.", "Operator = CPO name as written in the list (no name cleaning).",
                                      "Charger standard = the list's charger type per row; one row is one charger entry."]},
        "census": {"by_census_code": census, "source": "S09 Census 2011 district indicators (Primary Census Abstract)", "vintage": "Census 2011",
                   "limitations": ["Census 2011 districts: Vijayanagar is inside Ballari, Chikkaballapura and Ramanagara are separate.", "Figures are 2011; there is no later census."]},
        "dt": {"classes": [str(c) for c in DT_CLASSES] + ["other"], "by_census_code": dict(sorted(dt_d.items())), "by_ulb": dict(sorted(dt_u.items())),
               "by_kiadb": dict(sorted(dt_k.items())), "total": n_dt, "outside_districts": outside,
               "source": "S68 K-GIS BESCOM distribution transformers", "limitations": [
                   "BESCOM area only; no other ESCOM publishes transformer ratings on K-GIS.",
                   "Rating has no stated unit (values match standard kVA sizes); nameplate only: loading and spare capacity are unknown."]},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    text = json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + "\n"
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf8") == text
        print("up to date" if same else "differs"); raise SystemExit(0 if same else 1)
    if OUT.exists() and OUT.read_text(encoding="utf8") != text and not a.force:
        raise SystemExit(f"{OUT} exists and differs; rerun with --force to replace it")
    OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(text, encoding="utf8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text) / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
