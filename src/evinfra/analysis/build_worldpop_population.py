"""S37: WorldPop R2025A 2025 population for Karnataka, allocated to OSM settlements (estimate, not a census count).

    PYTHONPATH=src python -m evinfra.analysis.build_worldpop_population            # newest raster present
    PYTHONPATH=src python -m evinfra.analysis.build_worldpop_population --raster data/raw/S37_...tif
    ... --check                                                                       # compare, write nothing

Input: the national WorldPop GeoTIFF in data/raw/ (kept unfiltered). Every positive pixel is clipped to the S23 OSM
Karnataka boundary (the same boundary that marks settlements in or out of the state) and its people are given to
the nearest S23 settlement inside the state within ALLOCATION_CAP_KM (a nearest-settlement, i.e. Voronoi, catchment).
Each pixel goes to exactly one settlement or to "unallocated", so nothing is counted twice:
    population inside Karnataka = sum(settlement population) + unallocated.

Outputs (new files; the resolution is part of each name, so a 100 m rebuild never replaces the 1 km one):
  data/processed/S37_karnataka_settlement_population_worldpop2025_<res>.csv   one row per in-state settlement
  data/processed/S37_karnataka_population_grid2km_worldpop2025_<res>.csv      2 km display grid (people per cell)
  data/processed/S37_summary_worldpop2025_<res>.json                          provenance, totals, validation

Validation in the summary: conservation, district totals against Census 2011 (S09), allocated population against
the 360 OSM settlements that carry a population tag, settlements left with no population, coordinate ties.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
import io
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

from evinfra.analysis.geotiff import GeoTiff
from evinfra.prediction import geo

ROOT = Path(__file__).resolve().parents[3]
RAW_GLOB = "S37_worldpop_ind_pop_2025_CN_*_R2025A*_v1.tif"
BOUNDARY = "data/processed/S23_karnataka_boundary_osm_admin.geojson"
SETTLEMENTS = "data/processed/S23_osm_ka_settlements.geojson"
DISTRICTS = "data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip"
S09 = "data/processed/S09_karnataka_district_indicators.csv"
ALLOCATION_CAP_KM = 10.0  # people farther than this from every in-state settlement stay unallocated (reported)
GRID_KM = 2.0
SOURCE = {
    "dataset": "WorldPop Global2 R2025A v1, population counts, constrained (CN), India",
    "provider": "WorldPop, University of Southampton",
    "licence": "CC BY 4.0 (WorldPop open data; attribution required)",
    "url_100m": "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/IND/v1/100m/constrained/ind_pop_2025_CN_100m_R2025A_v1.tif",
    "url_1km": "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2025/IND/v1/1km_ua/constrained/ind_pop_2025_CN_1km_R2025A_UA_v1.tif",
    "nature": "modelled estimate (top-down disaggregation of census-based totals to built settlement areas); not observed counts",
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolution_label(path: Path) -> str:
    m = re.search(r"_CN_(\d+(?:m|km))_", path.name)
    if not m:
        raise SystemExit(f"cannot read the resolution from {path.name}")
    return m.group(1)


def pick_raster(root: Path) -> Path:
    found = sorted((root / "data" / "raw").glob(RAW_GLOB), key=lambda p: (resolution_label(p) != "100m", p.name))
    if not found:
        raise SystemExit("no WorldPop raster in data/raw/ (see SOURCE urls in this module)")
    return found[0]  # 100 m when present, else the next finest


# ---------------------------------------------------------------------- scanline polygon masks
class RowMask:
    """Even-odd point-in-polygon for many points on raster rows: x-crossings of every ring at each row centre."""

    def __init__(self, rings: list[list[tuple[float, float]]], lat_of_row, row0: int, row1: int):
        self.row0 = row0
        self.cross: list[list[float]] = [[] for _ in range(row1 - row0)]
        lats = [lat_of_row(r) for r in range(row0, row1)]
        top, step = lats[0], (lats[-1] - lats[0]) / max(1, len(lats) - 1) if len(lats) > 1 else 1.0
        for ring in rings:
            n = len(ring)
            for i in range(n):
                (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % n]
                if y1 == y2:
                    continue
                lo, hi = (y1, y2) if y1 < y2 else (y2, y1)
                # rows whose centre latitude y satisfies lo <= y < hi (half-open: a vertex is counted once)
                ra = math.ceil((hi - top) / step) if step < 0 else 0
                rb = math.floor((lo - top) / step) if step < 0 else len(lats) - 1
                for k in range(max(0, ra - 1), min(len(lats) - 1, rb + 1) + 1):
                    y = lats[k]
                    if lo <= y < hi:
                        self.cross[k].append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        for c in self.cross:
            c.sort()

    def inside(self, row: int, x: float) -> bool:
        return bisect.bisect_right(self.cross[row - self.row0], x) % 2 == 1  # crossings at or left of x


def state_rings(path: Path) -> list[list[tuple[float, float]]]:
    g = json.loads(path.read_text(encoding="utf-8"))["features"][0]["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [[(x, y) for x, y, *_ in ring] for poly in polys for ring in poly]


def spearman(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3:
        return None

    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r

    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va, vb = math.sqrt(sum((x - ma) ** 2 for x in ra)), math.sqrt(sum((y - mb) ** 2 for y in rb))
    return round(cov / (va * vb), 4) if va and vb else None


def median(v: list[float]) -> float | None:
    v = sorted(v)
    if not v:
        return None
    m = len(v) // 2
    return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2


# ---------------------------------------------------------------------- build
def build(root: Path = ROOT, raster: Path | None = None) -> dict[str, bytes]:
    raster = raster or pick_raster(root)
    res = resolution_label(raster)
    tif = GeoTiff(raster)
    if tif.epsg != 4326:
        raise SystemExit(f"{raster.name}: CRS EPSG:{tif.epsg}; expected EPSG:4326 (WGS 84 lon/lat)")

    rings = state_rings(root / BOUNDARY)
    xs = [x for r in rings for x, _ in r]
    ys = [y for r in rings for _, y in r]
    r0, c0, r1, c1 = tif.window(min(ys), min(xs), max(ys), max(xs))
    lat_of_row = lambda r: tif.pixel_centre(r, 0)[0]  # noqa: E731
    state = RowMask(rings, lat_of_row, r0, r1)
    dl = geo.DistrictLocator(root / DISTRICTS)
    dmasks = {d["census_code"]: (d["bbox"], RowMask([[(x, y) for x, y in ring] for ring in d["rings"]], lat_of_row, r0, r1)) for d in dl.polygons}

    feats = json.loads((root / SETTLEMENTS).read_text(encoding="utf-8"))["features"]
    pts = []
    for f in feats:
        p = f["properties"]
        if p.get("@outside_admin_boundary"):
            continue  # the engine's own in-state filter (gaps.settlement_points)
        lon, lat = f["geometry"]["coordinates"][:2]
        tag = p.get("population")
        try:
            tagged = float(str(tag).replace(",", "")) if tag not in (None, "") else None
        except ValueError:
            tagged = None
        pts.append({"id": p.get("@id"), "name": p.get("name") or "", "place": p.get("place") or "", "lat": lat, "lon": lon, "osm_population_tag": tagged})
    idx = geo.SpatialIndex([(p["lat"], p["lon"]) for p in pts])

    pop = [0.0] * len(pts)
    cells = [0] * len(pts)
    far = [0.0] * len(pts)
    grid: dict[tuple[int, int], float] = defaultdict(float)
    # per-district contributions, so the census-scaled variant can be applied after the district totals are known
    contrib: list[dict] = [defaultdict(float) for _ in pts]
    grid_d: dict[tuple[int, int], dict] = defaultdict(lambda: defaultdict(float))
    unalloc_d: dict[str | None, float] = defaultdict(float)
    district_pop: dict[str | None, float] = defaultdict(float)
    tot = {"pixels_read": 0, "pixels_positive_in_bbox": 0, "pixels_inside_state": 0, "population_in_bbox": 0.0,
           "population_inside_state": 0.0, "population_outside_state_in_bbox": 0.0, "allocated": 0.0, "unallocated": 0.0,
           "pixels_unallocated": 0, "negative_values": 0, "nodata_pixels": 0}
    nodata = tif.nodata
    for blk in tif.blocks(r0, c0, r1, c1):
        vals = blk.values
        for rr in range(blk.rows):
            row = blk.row0 + rr
            if row < r0 or row >= r1:
                continue
            lat = lat_of_row(row)
            base = rr * blk.cols
            for cc in range(blk.cols):
                col = blk.col0 + cc
                if col < c0 or col >= c1:
                    continue
                v = vals[base + cc]
                tot["pixels_read"] += 1
                if nodata is not None and (v == nodata or (math.isnan(v) and math.isnan(nodata))):
                    tot["nodata_pixels"] += 1
                    continue
                if v != v:
                    tot["nodata_pixels"] += 1
                    continue
                if v < 0:
                    tot["negative_values"] += 1
                    continue
                if v == 0:
                    continue
                lon = tif.pixel_centre(row, col)[1]
                tot["pixels_positive_in_bbox"] += 1
                tot["population_in_bbox"] += v
                if not state.inside(row, lon):
                    tot["population_outside_state_in_bbox"] += v
                    continue
                tot["pixels_inside_state"] += 1
                tot["population_inside_state"] += v
                gkey = (int((lat + 90) * 111.32 / GRID_KM), int((lon + 180) * 111.32 * math.cos(math.radians(15)) / GRID_KM))
                grid[gkey] += v
                code = None
                for dc, (bb, m) in dmasks.items():
                    if bb[0] <= lon <= bb[2] and bb[1] <= lat <= bb[3] and m.inside(row, lon):
                        code = dc
                        break
                district_pop[code] += v
                grid_d[gkey][code] += v
                hit = idx.nearest(lat, lon, max_km=ALLOCATION_CAP_KM)
                if hit is None:
                    tot["unallocated"] += v
                    tot["pixels_unallocated"] += 1
                    unalloc_d[code] += v
                    continue
                j, dkm = hit
                pop[j] += v
                contrib[j][code] += v
                cells[j] += 1
                far[j] = max(far[j], dkm)
                tot["allocated"] += v
    tif.close()

    # ---------------- census-scaled variant: WorldPop places people within each Census 2011 district; each district's
    # total is scaled to its 2011 share of the state, keeping the state total equal to WorldPop's. Pixels outside every
    # 2011 polygon (inside the OSM boundary) keep factor 1.
    s09 = {r["census_2011_district_code"]: r for r in csv.DictReader(open(root / S09, encoding="utf-8")) if r["census_2011_district_code"]}
    c11 = {k: float(r["census_2011_population_total"]) for k, r in s09.items()}
    wp_in = sum(district_pop.get(k, 0.0) for k in c11)
    growth = wp_in / sum(c11.values())
    factor: dict[str | None, float] = {k: (c11[k] * growth / district_pop[k]) if district_pop.get(k) else 1.0 for k in c11}
    factor[None] = 1.0
    scaled = [sum(v * factor.get(d, 1.0) for d, v in contrib[j].items()) for j in range(len(pts))]
    unalloc_scaled = sum(v * factor.get(d, 1.0) for d, v in unalloc_d.items())
    grid_scaled = {k: sum(v * factor.get(d, 1.0) for d, v in dv.items()) for k, dv in grid_d.items()}

    # ---------------- outputs
    rows = []
    for j, p in enumerate(pts):
        rows.append({"osm_id": p["id"], "name": p["name"], "place": p["place"], "lat": p["lat"], "lon": p["lon"],
                     "population_2025": round(pop[j], 1), "population_2025_census_scaled": round(scaled[j], 1),
                     "source_cells": cells[j], "farthest_cell_km": round(far[j], 3),
                     "osm_population_tag": "" if p["osm_population_tag"] is None else p["osm_population_tag"],
                     "flag": "" if pop[j] > 0 else "no_worldpop_population_in_catchment"})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    gbuf = io.StringIO()
    gbuf.write("grid_km,cy,cx,lat,lon,population_2025,population_2025_census_scaled\n")
    for (cy, cx), v in sorted(grid.items()):
        glat = (cy + 0.5) * GRID_KM / 111.32 - 90
        glon = (cx + 0.5) * GRID_KM / (111.32 * math.cos(math.radians(15))) - 180
        gbuf.write(f"{GRID_KM:g},{cy},{cx},{glat:.5f},{glon:.5f},{v:.1f},{grid_scaled[(cy, cx)]:.1f}\n")

    dist_rows = []
    for code, r in sorted(s09.items()):
        base = c11[code]
        wp = district_pop.get(code, 0.0)
        dist_rows.append({"census_2011_district_code": code, "name": r["census_2011_name"], "census_2011_population": int(base),
                          "worldpop_2025": round(wp), "ratio_2025_to_2011": round(wp / base, 4) if base else None,
                          "census_scaled_2025": round(base * growth), "scaling_factor": round(factor[code], 4)})
    ratios = [d["ratio_2025_to_2011"] for d in dist_rows if d["ratio_2025_to_2011"]]
    tagged = [(p["osm_population_tag"], pop[j], scaled[j]) for j, p in enumerate(pts) if p["osm_population_tag"]]
    by_place = defaultdict(lambda: {"settlements": 0, "population": 0.0, "zero_population": 0})
    for j, p in enumerate(pts):
        b = by_place[p["place"] or "(none)"]
        b["settlements"] += 1
        b["population"] += pop[j]
        b["zero_population"] += pop[j] == 0
    ties = defaultdict(list)
    for j, p in enumerate(pts):
        ties[(round(p["lat"], 6), round(p["lon"], 6))].append(j)
    tie_groups = [[pts[j]["id"] for j in g] for g in ties.values() if len(g) > 1]
    gap = tot["population_inside_state"] - tot["allocated"] - tot["unallocated"]
    summary = {
        "dataset_id": "S37",
        "source": SOURCE,
        "raster": {"path": raster.relative_to(root).as_posix(), "sha256": sha256_file(raster), "bytes": raster.stat().st_size,
                   "resolution": res, "epsg": tif.epsg, "pixel_size_deg": [tif.dx, tif.dy], "width": tif.width, "height": tif.height,
                   "compression": tif.compression, "predictor": tif.predictor, "nodata": tif.nodata,
                   "year": 2025, "gdal_metadata": tif.gdal_metadata[:2000]},
        "inputs": {k: {"path": v, "sha256": sha256_file(root / v)} for k, v in
                   {"state_boundary": BOUNDARY, "settlements": SETTLEMENTS, "districts_2011": DISTRICTS, "census_2011_district_table": S09}.items()},
        "method": {
            "clip": "pixel centre inside the S23 OSM Karnataka boundary (even-odd rule on every ring)",
            "allocation": f"each positive pixel to the nearest in-state S23 settlement (haversine, exact k-d tree) within {ALLOCATION_CAP_KM:g} km; else unallocated",
            "settlements": "S23 settlements without @outside_admin_boundary (identical to the engine's settlement set)",
            "display_grid": f"{GRID_KM:g} km equal-area-ish cells (latitude-scaled at 15 N) for the map only",
            "district_assignment": "pixel centre in Census 2011 polygons (validation only)",
        },
        "totals": {k: (round(v, 1) if isinstance(v, float) else v) for k, v in tot.items()},
        "conservation": {"inside_minus_allocated_minus_unallocated": round(gap, 3), "ok": abs(gap) <= 1e-6 * max(1.0, tot["population_inside_state"]),
                         "census_scaled_inside_minus_allocated_minus_unallocated": round(tot["population_inside_state"] - sum(scaled) - unalloc_scaled, 3),
                         "census_scaled_ok": abs(tot["population_inside_state"] - sum(scaled) - unalloc_scaled) <= 1e-6 * max(1.0, tot["population_inside_state"])},
        "census_scaled": {
            "method": "Within each Census 2011 district, WorldPop decides where people live; each district total is scaled to (Census 2011 district population x statewide WorldPop/Census ratio). The state total is unchanged. Pixels outside every 2011 polygon keep factor 1.",
            "why": "WorldPop R2025A's district totals for Karnataka diverge strongly from Census 2011 (see validation.districts: e.g. coastal districts over 1.8x, Bengaluru Urban below its 2011 count), which is implausible as 14-year change; between-district comparisons use the census-anchored variant by default.",
            "statewide_ratio_worldpop_to_census_2011": round(growth, 4),
            "factor_min": round(min(factor[k] for k in c11), 4), "factor_max": round(max(factor[k] for k in c11), 4),
            "allocated": round(sum(scaled), 1), "unallocated": round(unalloc_scaled, 1)},
        "settlements": {"in_state": len(pts), "with_population": sum(1 for v in pop if v > 0), "without_population": sum(1 for v in pop if v == 0),
                        "by_place": {k: {"settlements": v["settlements"], "population": round(v["population"]), "zero_population": v["zero_population"]}
                                     for k, v in sorted(by_place.items())},
                        "coordinate_ties": tie_groups,
                        "coordinate_tie_note": "Settlements at an identical point: the tie goes to the lower index (one gets the catchment)."},
        "validation": {
            "census_2011_state_total": int(sum(float(r["census_2011_population_total"]) for r in s09.values())),
            "worldpop_2025_in_census_districts": round(sum(v for k, v in district_pop.items() if k)),
            "worldpop_2025_outside_census_polygons_inside_osm_boundary": round(district_pop.get(None, 0.0)),
            "district_ratio_2025_to_2011": {"min": min(ratios), "median": median(ratios), "max": max(ratios),
                                            "note": "WorldPop R2025A as published vs Census 2011, per district. A wide spread (implausible 14-year change) is why the census-scaled variant exists.",
                                            "spearman_worldpop_vs_census2011": spearman([d["census_2011_population"] for d in dist_rows], [d["worldpop_2025"] for d in dist_rows])},
            "districts": dist_rows,
            "osm_population_tags": {"settlements_tagged": len(tagged),
                                    "spearman_tag_vs_allocated": spearman([a for a, _, _ in tagged], [b for _, b, _ in tagged]),
                                    "median_ratio_allocated_to_tag": round(median([b / a for a, b, _ in tagged if a > 0]) or 0, 4),
                                    "spearman_tag_vs_census_scaled": spearman([a for a, _, _ in tagged], [c for _, _, c in tagged]),
                                    "median_ratio_census_scaled_to_tag": round(median([c / a for a, _, c in tagged if a > 0]) or 0, 4),
                                    "note": "Tags are of mixed vintage and describe administrative places; allocations are nearest-settlement catchments. Agreement in rank, not equality, is expected."},
        },
        "limitations": [
            "WorldPop is a modelled estimate, not a census count; constrained products place people only on mapped built-up areas.",
            "Catchments are nearest-settlement (Voronoi): a city split into many OSM neighbourhood nodes gets its people split among them.",
            "The 1 km product is UN-adjusted; the 100 m product is not. Totals differ slightly between them.",
            f"People more than {ALLOCATION_CAP_KM:g} km from every in-state settlement are left unallocated (reported, not redistributed).",
        ],
        "outputs": {"settlements_csv": f"data/processed/S37_karnataka_settlement_population_worldpop2025_{res}.csv",
                    "grid_csv": f"data/processed/S37_karnataka_population_grid2km_worldpop2025_{res}.csv"},
    }
    return {
        summary["outputs"]["settlements_csv"]: buf.getvalue().encode("utf-8"),
        summary["outputs"]["grid_csv"]: gbuf.getvalue().encode("utf-8"),
        f"data/processed/S37_summary_worldpop2025_{res}.json": (json.dumps(summary, indent=1, ensure_ascii=False) + "\n").encode("utf-8"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raster", type=Path)
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the files on disk")
    args = ap.parse_args(argv)
    out = build(ROOT, (ROOT / args.raster) if args.raster and not args.raster.is_absolute() else args.raster)
    status = 0
    for rel, data in out.items():
        p = ROOT / rel
        if p.exists():
            same = p.read_bytes() == data
            print(("unchanged " if same else "DIFFERS   ") + rel)
            status |= 0 if same else 1  # never overwrite: a different result needs a new name or a deliberate delete
        elif args.check:
            print("missing   " + rel)
            status = 1
        else:
            p.write_bytes(data)
            print("created   " + rel)
    summ = json.loads(out[[k for k in out if k.endswith(".json")][0]])
    t, v = summ["totals"], summ["validation"]
    print(f"inside Karnataka {t['population_inside_state']:,.0f} people; allocated {t['allocated']:,.0f}; unallocated {t['unallocated']:,.0f}; "
          f"conservation ok={summ['conservation']['ok']}; settlements without population {summ['settlements']['without_population']}")
    print(f"Census 2011 {v['census_2011_state_total']:,}; district ratio 2025/2011 median {v['district_ratio_2025_to_2011']['median']} "
          f"(spearman {v['district_ratio_2025_to_2011']['spearman_worldpop_vs_census2011']}); OSM tags spearman {v['osm_population_tags']['spearman_tag_vs_allocated']}")
    return status


if __name__ == "__main__":
    sys.exit(main())
