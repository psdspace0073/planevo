"""Phase 1 integration layers (S68): K-GIS grid, urban and industrial layers prepared for the engine.

Inputs: completed K-GIS layers under data/acquisition/phase1_2026-12-10/ (each with manifest.json and
features_downloaded == server_count; read only, never changed). Outputs (new files; never overwritten when
different; --check compares):
  data/processed/S68_kptcl_substations.csv              existing 66-765 kV and proposed 66-400 kV KPTCL stations
  data/processed/S68_bescom_distribution_transformers.csv  BESCOM DTs with rating (unit not stated), feeder, substation
  data/processed/S68_ulb_towns.geojson                  319 urban local body (town) boundaries
  data/processed/S68_kiadb_industrial_areas.geojson     232 KIADB industrial-area polygons
  data/processed/S68_escom_sections.geojson             ESCOM O&M section boundaries (4 of 5 ESCOMs; CESC absent)
  data/processed/S68_summary.json                       provenance, counts, validity, duplicates, limitations

    PYTHONPATH=src python -m evinfra.analysis.build_phase1_layers [--check]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ACQ = ROOT / "data" / "acquisition" / "phase1_2026-12-10"
OUT = ROOT / "data" / "processed"
BBOX = (74.0, 11.5, 78.7, 18.5)  # lon/lat envelope of Karnataka, as build_kgis_screen

EXISTING = [("kptcl_66kv_existing_muss", 66), ("kptcl_110kv_existing_muss", 110), ("kptcl_220kv_existing_muss", 220),
            ("kptcl_400kv_existing_muss", 400), ("kptcl_765kv_station", 765)]
# kptcl_66kv_transmission_station_proposed is not used: its 158 points equal kptcl_66kv_station_proposed exactly.
PROPOSED = [("kptcl_66kv_station_proposed", 66), ("kptcl_110kv_station_proposed", 110),
            ("kptcl_220kv_station_proposed", 220), ("kptcl_400kv_station_proposed", 400)]
POLYGONS = {
    "S68_ulb_towns.geojson": ("B_landuse_urban/kgis/kgis_town_boundaries",
                              {"lgd_town_code": "LGD_TownCode", "name": "KGISTownName", "town_type": "Town_Type",
                               "kgis_district_code": "KGISDistrictCode"}),
    "S68_kiadb_industrial_areas.geojson": ("D_industrial_logistics/kgis/kiadb_industrial_boundary",
                                           {"code": "industrycode", "name": "industryname"}),
    # sections: the only ESCOM level covering 4 ESCOMs (division/subdivision layers lack GESCOM)
    "S68_escom_sections.geojson": ("A_electricity/kgis/escom_section_boundary",
                                   {"escom": "ESCOM", "section": "NAME", "section_code": "Sec_Code", "subdivision_code": "SD_Code"}),  # + bescom_dt_count
}


def layer(rel: str) -> tuple[dict, list[dict], dict]:
    """Features of one completed acquisition layer, its manifest and the SHA-256 of its page files."""
    d = ACQ / ("A_electricity/kgis/" + rel if "/" not in rel else rel)
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if not man.get("complete") or man.get("features_downloaded") != man.get("server_count"):
        raise SystemExit(f"{d.name}: acquisition incomplete; not used")
    feats, shas = [], {}
    for p in sorted(d.glob("page_*.geojson")):
        b = p.read_bytes()
        shas[p.relative_to(ROOT).as_posix()] = hashlib.sha256(b).hexdigest()
        feats += json.loads(b)["features"]
    if len(feats) != man["features_downloaded"]:
        raise SystemExit(f"{d.name}: {len(feats)} features on disk, manifest says {man['features_downloaded']}")
    return man, feats, shas


def provenance(man: dict, shas: dict) -> dict:
    return {"service_url": man["service_url"], "retrieved_at": man["retrieved_at"], "server_count": man["server_count"],
            "terms": man.get("terms"), "files_sha256": shas}


def rnd(c, nd):
    return [rnd(x, nd) for x in c] if isinstance(c[0], list) else [round(c[0], nd), round(c[1], nd)]


def inside(lon, lat) -> bool:
    return BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]


def count_dts(feats: list[dict], pts: list[tuple[float, float]]) -> None:
    """bescom_dt_count per section: the DT layer misses most of Bengaluru's core, so a section with no DT has no DT data
    (it does not mean no transformer). Non-BESCOM sections get None."""
    from evinfra.analysis.build_district_table import point_in_rings
    polys = []
    for f in feats:
        f["properties"]["bescom_dt_count"] = 0 if f["properties"]["escom"] == "BESCOM" else None
        if f["properties"]["escom"] != "BESCOM":
            continue
        g = f["geometry"]
        for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            xs, ys = [x for x, _ in poly[0]], [y for _, y in poly[0]]
            polys.append((min(xs), min(ys), max(xs), max(ys), poly, f["properties"]))
    buckets: dict = {}
    for item in polys:  # 0.1-degree buckets keep the search local
        for bx in range(int(item[0] * 10), int(item[2] * 10) + 1):
            for by in range(int(item[1] * 10), int(item[3] * 10) + 1):
                buckets.setdefault((bx, by), []).append(item)
    for lat, lon in pts:
        for x0, y0, x1, y1, poly, props in buckets.get((int(lon * 10), int(lat * 10)), ()):
            if x0 <= lon <= x1 and y0 <= lat <= y1 and point_in_rings(lon, lat, poly):
                props["bescom_dt_count"] += 1
                break


def csv_bytes(cols: list[str], rows: list[list]) -> bytes:
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(cols)
    w.writerows(rows)
    return s.getvalue().encode("utf-8")


def build() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    summary = {"dataset_id": "S68", "title": "Phase 1 integration layers from K-GIS (KSRSAC): grid, urban, industrial",
               "acquisition": "data/acquisition/phase1_2026-12-10 (reports/PHASE1_TARGETED_DATA_ACQUISITION.md)",
               "terms": "not stated on the K-GIS service; government data, reuse terms to be confirmed with KSRSAC",
               "outputs": {}}

    # ---- KPTCL stations
    rows, src, dup = [], {}, Counter()
    for status, group in (("existing", EXISTING), ("proposed", PROPOSED)):
        for name, kv in group:
            man, feats, shas = layer(name)
            src[name] = provenance(man, shas)
            for f in feats:
                p, g = f["properties"], f["geometry"]
                if not g:
                    continue
                lon, lat = g["coordinates"][:2]
                nm = next((v for k, v in p.items() if k.endswith("Name")), None)
                rows.append([name, p.get("KGISCode"), nm, kv, status, round(lat, 6), round(lon, 6)])
                dup[(status, round(lat, 5), round(lon, 5))] += 1
    rows.sort(key=lambda r: (r[4], r[3], r[2] or "", r[1] or ""))
    files["S68_kptcl_substations.csv"] = csv_bytes(["source_layer", "kgis_code", "name", "voltage_kv", "status", "lat", "lon"], rows)
    summary["outputs"]["S68_kptcl_substations.csv"] = {
        "rows": len(rows), "by_status_voltage": {f"{s}|{v}": n for (s, v), n in sorted(Counter((r[4], r[3]) for r in rows).items())},
        "inside_karnataka_bbox": f"{sum(inside(r[6], r[5]) for r in rows)}/{len(rows)}",
        "duplicate_locations": sum(n - 1 for n in dup.values() if n > 1), "sources": src,
        "limitations": ["Voltage class from the layer, not an attribute; no MVA, loading or headroom.",
                        "Proposed stations carry no sanction year, status or expected date.",
                        "S59 KPTCL annual report counts 1,437 substations (66 kV: 748); this layer set holds 1,158 existing (66 kV: 590), so coverage is incomplete.",
                        "kptcl_66kv_transmission_station_proposed (158) duplicates kptcl_66kv_station_proposed point for point and is not used."]}

    # ---- BESCOM distribution transformers
    man, feats, shas = layer("bescom_v1_distribution_transformers")
    rows, locs, miss = [], Counter(), Counter()
    for f in feats:
        p, g = f["properties"], f["geometry"]
        if not g:
            miss["geometry"] += 1
            continue
        lon, lat = g["coordinates"][:2]
        cap = p.get("CAPACITY")
        try:
            rating = float(cap) if cap not in (None, "", "None") else None
        except ValueError:
            rating = None
        if rating is None:
            miss["rating"] += 1
        rows.append([p.get("DTC_CODE"), round(lat, 6), round(lon, 6), rating, p.get("FEEDER_NAME"), p.get("SUBSTATION_NAME")])
        locs[(round(lat, 6), round(lon, 6))] += 1
    rows.sort(key=lambda r: (str(r[0]), r[1], r[2]))
    files["S68_bescom_distribution_transformers.csv"] = csv_bytes(
        ["dtc_code", "lat", "lon", "rating_unit_not_stated", "feeder_name", "substation_name"], rows)
    summary["outputs"]["S68_bescom_distribution_transformers.csv"] = {
        "rows": len(rows), "missing": dict(miss), "inside_karnataka_bbox": f"{sum(inside(r[2], r[1]) for r in rows)}/{len(rows)}",
        "duplicate_locations": sum(n - 1 for n in locs.values() if n > 1),
        "rating_counts": {str(k): n for k, n in Counter(r[3] for r in rows).most_common(10)},
        "sources": {"bescom_v1_distribution_transformers": provenance(man, shas)},
        "limitations": ["BESCOM area only (no other ESCOM publishes DT ratings on K-GIS).",
                        "CAPACITY has no stated unit (values 25/63/100/250/500 match standard kVA sizes; treated as 'probably kVA', never labelled kVA).",
                        "Rating is nameplate; DT loading and spare capacity are unknown."]}

    # ---- polygons
    dt_pts = [(r[1], r[2]) for r in rows]  # BESCOM DT (lat, lon), counted per ESCOM section below
    for out_name, (rel, fields) in POLYGONS.items():
        man, feats, shas = layer(rel)
        out_feats, nogeom, flat_in, flat_n = [], 0, 0, 0
        for f in feats:
            g = f["geometry"]
            if not g:
                nogeom += 1
                continue
            g = {"type": g["type"], "coordinates": rnd(g["coordinates"], 5 if "section" in fields else 6)}
            out_feats.append({"type": "Feature", "properties": {k: f["properties"].get(v) for k, v in fields.items()}, "geometry": g})
            pts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for poly in pts:
                for ring in poly:
                    flat_n += len(ring)
                    flat_in += sum(inside(x, y) for x, y in ring)
        if "section" in fields:
            count_dts(out_feats, dt_pts)
        out_feats.sort(key=lambda f: json.dumps(f["properties"], sort_keys=True))
        files[out_name] = (json.dumps({"type": "FeatureCollection", "features": out_feats}, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        summary["outputs"][out_name] = {"features": len(out_feats), "missing_geometry": nogeom,
                                        "vertices_inside_karnataka_bbox": f"{flat_in}/{flat_n}",
                                        "by_type": dict(Counter(str(f["properties"].get("town_type", f["properties"].get("escom", "estate"))) for f in out_feats).most_common(12)),
                                        "sources": {Path(rel).name: provenance(man, shas)}}
    summary["outputs"]["S68_ulb_towns.geojson"]["limitations"] = [
        "K-GIS urban local body polygons with LGD town codes; not a gazette notification of urban areas (S33 11(1)(a) refers to state-notified urban areas)."]
    summary["outputs"]["S68_kiadb_industrial_areas.geojson"]["limitations"] = [
        "Estate boundaries only; plot allotment status (separate layer) is not used here."]
    summary["outputs"]["S68_escom_sections.geojson"]["limitations"] = [
        "4 of 5 ESCOMs: CESC (Mysuru, Mandya, Chamarajanagar, Kodagu, Hassan) is absent, so sites there get no ESCOM section.",
        "Coordinates rounded to 5 decimals (about 1 m).",
        "bescom_dt_count = S68 BESCOM DTs inside the section; 0 means the DT layer has no data there (most of Bengaluru's core), not that no transformer exists."]
    for name, b in files.items():
        summary["outputs"][name]["sha256"] = hashlib.sha256(b).hexdigest()
        summary["outputs"][name]["bytes"] = len(b)
    files["S68_summary.json"] = (json.dumps(summary, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    files = build()
    bad = 0
    for name, data in files.items():
        p = OUT / name
        if p.exists():
            same = p.read_bytes() == data
            print(f"{name}: {'unchanged' if same else 'DIFFERS'}")
            bad += not same
        elif args.check:
            print(f"{name}: missing")
            bad += 1
    if bad and not args.check:
        raise SystemExit("existing S68 outputs differ; nothing written")
    if not args.check:
        for name, data in files.items():
            p = OUT / name
            if not p.exists():
                p.write_bytes(data)
                print(f"wrote {name} ({len(data):,} bytes)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
