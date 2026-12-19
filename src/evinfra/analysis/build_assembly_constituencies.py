"""Karnataka Assembly Constituency (AC) boundaries (S70): validated WGS 84 copy of the K-GIS (KSRSAC) shapefile.

Input (never changed): data/raw/S70_kgis_assembly_constituency_boundaries_2026-12-13.zip (EPSG:32643).
Outputs (new files; never overwritten when different; --check compares):
  data/processed/S70_ka_assembly_constituencies.geojson  224 ACs, every source attribute and vertex, reprojected
  data/processed/S70_ac_census_district_overlap.csv      area shared by each AC and each Census 2011 district
  data/processed/S70_summary.json                        provenance, licence, vintage, validation, limitations

Geometry is measured on horizontal scanlines in UTM metres (every SCAN m): the part of each line inside an AC or a
district is exact, so overlaps, gaps and shared areas need no geometry package.
ACs are an administrative geography only: no registration, demand or charger value is attached to them here.

    PYTHONPATH=src python -m evinfra.analysis.build_assembly_constituencies [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from evinfra.analysis.build_district_table import point_in_rings, read_boundaries
from evinfra.analysis.build_phase1_layers import csv_bytes

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data/raw/S70_kgis_assembly_constituency_boundaries_2026-12-13.zip"
TERMS = ROOT / "data/raw/S70_kgis_downloads_page_terms_2026-12-13.html"
CENSUS = ROOT / "data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip"
OUT = ROOT / "data/processed"
MEMBER = "AC_Boundary_SHP/AC_Boundary"
SCAN = 250.0  # m between scanlines
SLIVER = 0.01  # share of an AC below which an overlap with a district is called a boundary mismatch, not a split

# ---------------------------------------------------------------- UTM 43N (WGS 84), Krueger series to n^3 (sub-mm here)
_A, _F, _K0, _LON0, _FE = 6378137.0, 1 / 298.257223563, 0.9996, math.radians(75.0), 500000.0
_N = _F / (2 - _F)
_R = _K0 * _A / (1 + _N) * (1 + _N**2 / 4 + _N**4 / 64)
_AL = (_N / 2 - 2 * _N**2 / 3 + 5 * _N**3 / 16, 13 * _N**2 / 48 - 3 * _N**3 / 5, 61 * _N**3 / 240)
_BE = (_N / 2 - 2 * _N**2 / 3 + 37 * _N**3 / 96, _N**2 / 48 + _N**3 / 15, 17 * _N**3 / 480)
_DE = (2 * _N - 2 * _N**2 / 3 - 2 * _N**3, 7 * _N**2 / 3 - 8 * _N**3 / 5, 56 * _N**3 / 15)


def to_utm(lon: float, lat: float) -> tuple[float, float]:
    s, c = math.sin(math.radians(lat)), 2 * math.sqrt(_N) / (1 + _N)
    t = math.sinh(math.atanh(s) - c * math.atanh(c * s))
    d = math.radians(lon) - _LON0
    xi, eta = math.atan2(t, math.cos(d)), math.atanh(math.sin(d) / math.hypot(1, t))
    e = eta + sum(a * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, a in enumerate(_AL, 1))
    n = xi + sum(a * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, a in enumerate(_AL, 1))
    return _FE + _R * e, _R * n


def to_lonlat(x: float, y: float) -> tuple[float, float]:
    xi0, eta0 = y / _R, (x - _FE) / _R
    xi = xi0 - sum(b * math.sin(2 * j * xi0) * math.cosh(2 * j * eta0) for j, b in enumerate(_BE, 1))
    eta = eta0 - sum(b * math.cos(2 * j * xi0) * math.sinh(2 * j * eta0) for j, b in enumerate(_BE, 1))
    chi = math.asin(math.sin(xi) / math.cosh(eta))
    lat = chi + sum(d * math.sin(2 * j * chi) for j, d in enumerate(_DE, 1))
    return math.degrees(_LON0 + math.atan2(math.sinh(eta), math.cos(xi))), math.degrees(lat)


# ---------------------------------------------------------------- shapefile
def read_acs(path: Path = RAW) -> tuple[list[dict], str]:
    """[{attrs, rings (UTM m)}] and the .prj text."""
    with zipfile.ZipFile(path) as z:
        dbf, shp, shx, prj = (z.read(MEMBER + e) for e in (".dbf", ".shp", ".shx", ".prj"))
    n, head, size = struct.unpack("<IHH", dbf[4:12])
    fields = [(dbf[i:i + 11].split(b"\0")[0].decode(), dbf[i + 16]) for i in range(32, head - 1, 32)]
    out = []
    for k in range(n):
        pos, attrs = head + k * size + 1, {}
        for name, length in fields:
            attrs[name] = dbf[pos:pos + length].decode("utf-8").strip()
            pos += length
        at = struct.unpack(">i", shx[100 + 8 * k:104 + 8 * k])[0] * 2 + 8
        kind, parts, pts = struct.unpack("<i32x2i", shp[at:at + 44])
        if kind != 5:
            raise SystemExit(f"AC {attrs['AC_CODE']}: shape type {kind}, expected 5 (polygon)")
        starts = [*struct.unpack(f"<{parts}i", shp[at + 44:at + 44 + 4 * parts]), pts]
        v = struct.unpack(f"<{2 * pts}d", shp[at + 44 + 4 * parts:at + 44 + 4 * parts + 16 * pts])
        xy = list(zip(v[::2], v[1::2]))
        out.append({"attrs": attrs, "rings": [xy[a:b] for a, b in zip(starts, starts[1:])]})
    return out, prj.decode()


def signed_area(ring: list) -> float:
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:])) / 2


def polygons(rings: list) -> list[list]:
    """Shapefile rings -> [[outer, hole, ...], ...]: clockwise rings are outer, the others are holes of their container."""
    outer = [[r] for r in rings if signed_area(r) < 0]
    for hole in (r for r in rings if signed_area(r) >= 0):
        home = [p for p in outer if point_in_rings(*hole[0], [p[0]])]
        if not home:
            raise SystemExit("hole outside every outer ring")
        min(home, key=lambda p: abs(signed_area(p[0]))).append(hole)
    return outer


# ---------------------------------------------------------------- checks
def crossings(rings: list) -> int:
    """Pairs of non-adjacent edges of one AC that properly cross (self-intersection), by 200 m buckets."""
    cells, edges = defaultdict(list), []
    for r in rings:
        edges += [(*a, *b) for a, b in zip(r, r[1:])]
    found = set()
    side = lambda ax, ay, bx, by, px, py: (bx - ax) * (py - ay) - (by - ay) * (px - ax)
    for i, (x1, y1, x2, y2) in enumerate(edges):
        for cx in range(int(min(x1, x2) // 200), int(max(x1, x2) // 200) + 1):
            for cy in range(int(min(y1, y2) // 200), int(max(y1, y2) // 200) + 1):
                for j in cells[cx, cy]:
                    a = edges[j]
                    if (side(x1, y1, x2, y2, a[0], a[1]) * side(x1, y1, x2, y2, a[2], a[3]) < 0
                            and side(*a, x1, y1) * side(*a, x2, y2) < 0):
                        found.add((j, i))
                cells[cx, cy].append(i)
    return len(found)


def scan(shapes: dict[str, list]) -> dict[int, list[tuple[float, float, str]]]:
    """{scanline index: sorted [(x0, x1, key)]} for rings in UTM metres (even-odd, so holes are excluded)."""
    hits: dict = defaultdict(lambda: defaultdict(list))
    for key, rings in shapes.items():
        for r in rings:
            for (x1, y1), (x2, y2) in zip(r, r[1:]):
                if y1 == y2:
                    continue
                lo, hi = min(y1, y2), max(y1, y2)
                for k in range(math.ceil(lo / SCAN), math.ceil(hi / SCAN)):  # lo <= y < hi
                    hits[k][key].append(x1 + (k * SCAN - y1) * (x2 - x1) / (y2 - y1))
    out = {}
    for k, by in hits.items():
        row = []
        for key, xs in by.items():
            xs.sort()
            row += [(a, b, key) for a, b in zip(xs[::2], xs[1::2]) if b > a]
        out[k] = sorted(row)
    return out


def boundary_loops(directed: list) -> tuple[list[float], list[float]]:
    """Trace edges used by one AC only. Returns (km2 of outlines, km2 of holes): the source rings run clockwise, so a
    clockwise loop is an outline of the state and an anticlockwise loop is space no AC covers (a gap or an enclave)."""
    nxt = defaultdict(list)
    for a, b in directed:
        nxt[a].append(b)
    outlines, holes = [], []
    while nxt:
        path = [next(iter(nxt))]
        at = {path[0]: 0}
        while path:
            ends = nxt.get(path[-1])
            if not ends:
                if len(path) > 1:
                    raise SystemExit("AC boundary edges do not close into loops")
                break
            p = ends.pop()
            if not ends:
                del nxt[path[-1]]
            if p in at:  # loop closed: cut it off and go on from its start point
                loop = [*path[at[p]:], p]
                area = signed_area(loop) / 1e6
                (holes if area > 0 else outlines).append(abs(area))
                for q in path[at[p] + 1:]:
                    del at[q]
                path = path[:at[p] + 1]
            else:
                at[p] = len(path)
                path.append(p)
    return sorted(outlines, reverse=True), sorted(holes, reverse=True)


def coverage(row: list) -> tuple[float, float, dict]:
    """(covered once or more, covered twice or more, {pair: m}) of one scanline, in metres."""
    ev = sorted([(a, 1, k) for a, _, k in row] + [(b, 0, k) for _, b, k in row], key=lambda e: (e[0], e[1]))
    once = twice = 0.0
    live, prev, pairs = [], ev[0][0], defaultdict(float)
    for x, start, key in ev:
        d = x - prev
        if len(live) > 1:
            twice += d
            pairs[tuple(sorted(live)[:2])] += d
        if live:
            once += d
        live.append(key) if start else live.remove(key)
        prev = x
    return once, twice, pairs


def build() -> dict[str, bytes]:
    acs, prj = read_acs()
    if 'PROJCS["WGS_1984_UTM_Zone_43N"' not in prj:
        raise SystemExit(f"unexpected CRS: {prj[:80]}")
    codes = [a["attrs"]["AC_CODE"] for a in acs]
    if sorted(int(c) for c in codes) != list(range(1, 225)):
        raise SystemExit("AC codes are not exactly 1-224")
    km2 = SCAN / 1e6

    feats, area_err, ring_err, crossing = [], 0.0, 0, {}
    edge_use: Counter = Counter()
    for a in acs:
        rings = a["rings"]
        ring_err += sum(r[0] != r[-1] or len(r) < 4 for r in rings)
        area = -sum(signed_area(r) for r in rings)
        reported = float(a["attrs"]["Shape_STAr"])
        area_err = max(area_err, abs(area / reported - 1))
        a["km2"] = area / 1e6
        n = crossings(rings)
        if n:
            crossing[a["attrs"]["AC_CODE"]] = n
        for r in rings:
            edge_use.update(tuple(sorted((p, q))) for p, q in zip(r, r[1:]))
        polys = [[[[round(v, 7) for v in to_lonlat(*p)] for p in r] for r in poly] for poly in polygons(rings)]
        feats.append({"type": "Feature", "properties": {**a["attrs"], "area_km2": round(a["km2"], 3)},
                      "geometry": {"type": "MultiPolygon", "coordinates": polys}})
    rt = max(math.dist(to_utm(*to_lonlat(*p)), p) for a in acs for r in a["rings"] for p in r[::50])

    ac_rows = scan({a["attrs"]["AC_CODE"]: a["rings"] for a in acs})
    once = twice = 0.0
    pairs: Counter = Counter()
    for row in ac_rows.values():
        o, t, p = coverage(row)
        once, twice = once + o, twice + t
        for k, v in p.items():
            pairs[k] += v

    dist = read_boundaries(CENSUS, "29")
    names = {d["census_code"]: d["name"] for d in dist}
    close = lambda r: r if r[0] == r[-1] else [*r, r[0]]
    d_rows = scan({d["census_code"]: [[to_utm(*p) for p in close(r)] for r in d["rings"]] for d in dist})
    shared: Counter = Counter()
    d_area: Counter = Counter()
    for k in ac_rows.keys() | d_rows.keys():
        ds = d_rows.get(k, [])
        for x0, x1, d in ds:
            d_area[d] += x1 - x0
        for a0, a1, ac in ac_rows.get(k, []):
            for x0, x1, d in ds:
                if min(a1, x1) > max(a0, x0):
                    shared[ac, d] += min(a1, x1) - max(a0, x0)
    by_ac = defaultdict(dict)
    for (ac, d), m in shared.items():
        by_ac[ac][d] = m * km2

    # K-GIS district code -> Census 2011 district, by the largest shared area; must be one to one
    code_area: dict = defaultdict(Counter)
    for a in acs:
        for d, v in by_ac[a["attrs"]["AC_CODE"]].items():
            code_area[a["attrs"]["KGISDistri"]][d] += v
    code_to = {c: v.most_common(1)[0][0] for c, v in code_area.items()}
    one_to_one = len(set(code_to.values())) == len(code_to) == len(dist)
    if not one_to_one:
        raise SystemExit("K-GIS district codes do not map one to one to the Census 2011 districts")
    rows, agree, outside_km2 = [], 0, 0.0
    for a in sorted(acs, key=lambda a: a["attrs"]["AC_CODE"]):
        p, over = a["attrs"], by_ac[a["attrs"]["AC_CODE"]]
        stated, main = code_to[p["KGISDistri"]], max(over, key=over.get)
        agree += stated == main
        outside_km2 += max(0.0, a["km2"] - sum(over.values()))
        for d, v in sorted(over.items(), key=lambda e: -e[1]):
            s = v / a["km2"]
            rows.append([p["AC_CODE"], p["AC_NAME"], p["PC_CODE"], p["KGISDistri"], d, names[d], round(v, 3), round(s, 5),
                         "source_district" if d == stated else "boundary_mismatch" if s < SLIVER else "other_district"])
    single = [(p, q) for a in acs for r in a["rings"] for p, q in zip(r, r[1:]) if edge_use[tuple(sorted((p, q)))] == 1]
    outlines, holes = boundary_loops(single)
    other = sorted({r[0] for r in rows if r[8] == "other_district"})
    share_in = [next(r[7] for r in rows if r[0] == a["attrs"]["AC_CODE"] and r[8] == "source_district") for a in acs]

    files = {
        "S70_ka_assembly_constituencies.geojson": (json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False,
                                                              separators=(",", ":")) + "\n").encode("utf-8"),
        "S70_ac_census_district_overlap.csv": csv_bytes(["ac_code", "ac_name", "pc_code", "kgis_district_code", "census_2011_district_code",
                                                         "census_2011_district", "shared_km2", "share_of_ac_area", "relation"], rows)}
    man = json.loads((RAW.parent / (RAW.name + ".manifest.json")).read_text(encoding="utf-8"))
    summary = {
        "dataset_id": "S70", "title": "Karnataka Assembly Constituency boundaries (K-GIS, KSRSAC)",
        "publisher": "Karnataka State Remote Sensing Applications Centre (KSRSAC), Government of Karnataka",
        "source": {k: man[k] for k in ("source_url", "retrieved_at", "last_modified", "local_filename", "bytes", "sha256")},
        "terms_page": {"url": "https://kgis.ksrsac.in/kgis/downloads.aspx", "file": TERMS.relative_to(ROOT).as_posix(),
                       "sha256": hashlib.sha256(TERMS.read_bytes()).hexdigest()},
        "licence": {"status": "free of charge, not an open licence; NON-COMMERCIAL use only",
                    "copyright_text": "Under no circumstances data will be used for any commercial purposes by anyone.",
                    "disclaimer_text": "The geospatial data available in K-GIS portal shall not be used for any legal purpose. They are just "
                                       "representational maps and information which are to be validated for its accuracy and correctness.",
                    "redistribution": "not addressed in the terms; confirm with KSRSAC before publishing the geometry"},
        "vintage": {"delimitation": "not stated in the file; 224 ACs in 28 PCs, numbered 001 Nippani to 224 Gundlupet, as in the 2008 delimitation",
                    "feature_class_created": "2018-04-02 (shapefile lineage)", "exported": "2020-09-18", "packaged": "2021-12-22",
                    "districts": "30 K-GIS district codes: before Vijayanagara was formed from Ballari"},
        "crs": {"source": "EPSG:32643 (WGS 84 / UTM 43N)", "output": "EPSG:4326, 7 decimals (about 1 cm)",
                "max_round_trip_error_m": round(rt, 6)},
        "fields": {"AC_CODE": "constituency number (original text)", "AC_NAME": "name", "AC_NAME_KN": "Kannada name", "PC_CODE": "parliamentary constituency",
                   "KGISDistri": "K-GIS district code", "OBJECTID, Shape_STAr, Shape_STLe": "source values, m2 and m", "area_km2": "added: recomputed area"},
        "validation": {
            "features": len(acs), "codes": "001-224, each once", "duplicate_names": sorted(n for n, c in Counter(a["attrs"]["AC_NAME"] for a in acs).items() if c > 1),
            "parliamentary_constituencies": len({a["attrs"]["PC_CODE"] for a in acs}),
            "blank_attributes": sum(v == "" for a in acs for v in a["attrs"].values()),
            "vertices": sum(len(r) for a in acs for r in a["rings"]), "unclosed_or_short_rings": ring_err,
            "acs_with_crossing_edges": crossing, "max_area_difference_from_source_share": round(area_err, 9),
            "scanline_spacing_m": SCAN, "area_km2_sum": round(sum(a["km2"] for a in acs), 1), "area_km2_union": round(once * km2, 1),
            "overlap_km2": round(twice * km2, 4), "overlap_pairs_km2": {"+".join(k): round(v * km2, 4) for k, v in pairs.most_common(10)},
            "state_outline_parts": len(outlines), "state_outline_km2": [round(v, 2) for v in outlines[:5]],
            "holes_not_covered_by_any_ac": len(holes), "holes_km2": [round(v, 4) for v in holes[:10]],
            "edges_shared_by_two_acs": sum(n == 2 for n in edge_use.values()), "edges_used_once": len(single),
            "edges_used_once_km": round(sum(math.dist(*e) for e in single) / 1000, 1)},
        "alignment_census_2011_districts": {
            "source": CENSUS.relative_to(ROOT).as_posix(), "district_area_km2": round(sum(d_area.values()) * km2, 1),
            "kgis_code_to_census_district": {c: f"{code_to[c]} {names[code_to[c]]}" for c in sorted(code_to)}, "one_to_one": one_to_one,
            "acs_whose_largest_district_is_the_source_district": f"{agree}/{len(acs)}",
            "share_of_ac_area_in_source_district": {"min": round(min(share_in), 4), "median": round(sorted(share_in)[len(share_in) // 2], 4)},
            "acs_with_1pct_or_more_in_another_district": other,
            "acs_with_10pct_or_more_in_another_district": {f"{r[0]} {r[1]}": f"{r[5]} {r[7]:.1%}" for r in rows if r[8] == "other_district" and r[7] >= 0.1}, "ac_area_outside_all_districts_km2": round(outside_km2, 1),
            "note": "The two layers were digitised separately, so part of every overlap is line mismatch, not a real split. "
                    "The ACs at 10% or more are unresolved: the held layers cannot show which line is right."},
        "limitations": [
            "Boundaries only. No EV registration, demand or charger count exists by constituency; RTO registrations are not redistributed to ACs.",
            "No AC-to-RTO crosswalk: no RTO jurisdiction boundary is held.",
            "Vijayanagara (2021) is inside K-GIS district Ballari here; ACs are not assigned to the 31 current districts.",
            "Any later change to AC boundaries is not reflected; KSRSAC states the data must be revalidated."],
        "outputs": {n: {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in files.items()},
    }
    files["S70_summary.json"] = (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare")
    args = ap.parse_args(argv)
    bad = 0
    for name, data in build().items():
        p = OUT / name
        same = p.exists() and p.read_bytes() == data
        if not same and (args.check or p.exists()):
            print(f"{name}: DIFFERS" if p.exists() else f"{name}: MISSING")
            bad = 1
        elif not same:
            p.write_bytes(data)
            print(f"{name}: written ({len(data)} bytes)")
        else:
            print(f"{name}: identical")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
