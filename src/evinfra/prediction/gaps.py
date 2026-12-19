"""Stage 3: infrastructure-gap intelligence against MoP 2024 norms and access thresholds.

Five gap types from Design doc section 3.3, each computed separately (no composite score):

  G1 corridor   S33 cl. 11(1)(b): a station every S km on NH/SH corridors. A road sample is a
                gap if no on-corridor site lies within S/2 (straight line, a lower bound on road
                distance). Contiguous gap samples form segments; closing a segment of length L
                needs ceil(L / S) sites per side.
  G1-HD         S33 cl. 11(1)(c)/12(7): heavy-duty fast charging every 100 km on NH corridors.
  G2 urban grid S33 cl. 11(1)(a): at least one station inside every 1 km x 1 km urban cell.
                Urban cells are proxies (amenity density or a city/town node): no notified list.
  G3 access     straight-line distance x detour factor from each settlement to the nearest site.
  G4 resilience settlements whose only reachable compatible site is a single site.
  G5 reliability evidence gap only: no listing carries an operating status.

Every gap is computed under several supply definitions (all public / car-capable / DC-car)
and two evidence standards (all listings / grade-A only). A gap that holds when every listing
counts is "confirmed"; one that appears only under grade-A supply is "verify first".
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import geo
from evinfra.prediction import network as NET
from evinfra.prediction import supply as SUP

DEFINITIONS = ("all_public", "car_capable", "dc_car")


# ---------------------------------------------------------------------- road samples
def corridor_key(ref: str | None, pattern: str) -> str | None:
    if not ref:
        return None
    rx = re.compile(pattern)
    for part in ref.split(";"):
        p = part.strip().upper()
        if rx.match(p):
            return re.sub(r"[\s-]+", "", p)
    return None


def walk_pieces(coords: list, step_km: float) -> list[tuple]:
    """Cut a [lon, lat] polyline into consecutive pieces of ~step_km along its length.

    Returns (start, end, length_km, midpoint) with points as (lat, lon); the midpoint is the
    point at half the piece's length along the line. Piece lengths sum to the line length.
    """
    pts = [(c[1], c[0]) for c in coords]
    seg = [geo.haversine_km(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]) for i in range(len(pts) - 1)]
    total = sum(seg)
    if total == 0:
        return []
    n = max(1, round(total / step_km))
    target = total / n

    def point_at(dist: float) -> tuple[float, float]:
        acc = 0.0
        for i, d in enumerate(seg):
            if acc + d >= dist and d > 0:
                t = (dist - acc) / d
                return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t)
            acc += d
        return pts[-1]

    out = []
    for k in range(n):
        a = point_at(k * target)
        b = point_at((k + 1) * target) if k < n - 1 else pts[-1]
        out.append((a, b, target, point_at((k + 0.5) * target)))
    return out


def _local_xy(lat: float, lon: float, lat0: float) -> tuple[float, float]:
    return lon * 111.32 * math.cos(math.radians(lat0)), lat * 110.574


def _seg_dist_km(p: tuple, a: tuple, b: tuple) -> float:
    """Distance from point p to segment ab, all (lat, lon), in a local equirectangular frame."""
    lat0 = p[0]
    px, py = _local_xy(*p, lat0)
    ax, ay = _local_xy(*a, lat0)
    bx, by = _local_xy(*b, lat0)
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)


def _bearing(a: tuple, b: tuple) -> float:
    lat0 = (a[0] + b[0]) / 2
    ax, ay = _local_xy(*a, lat0)
    bx, by = _local_xy(*b, lat0)
    return math.degrees(math.atan2(bx - ax, by - ay)) % 360


def paired_oneway(samples: list[dict], pair_km: float) -> list[bool]:
    """True for a one-way sample with an opposite-direction one-way sample within pair_km (dual carriageway, S56)."""
    cell = 0.02
    idx: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, s in enumerate(samples):
        if s["_oneway"]:
            idx[(int(s["lat"] / cell), int(s["lon"] / cell))].append(i)
    out = [False] * len(samples)
    for i, s in enumerate(samples):
        if not s["_oneway"]:
            continue
        ci, cj = int(s["lat"] / cell), int(s["lon"] / cell)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for j in idx.get((ci + di, cj + dj), ()):
                    if j == i:
                        continue
                    t = samples[j]
                    diff = abs((s["_brg"] - t["_brg"] + 180) % 360 - 180)
                    if diff > 135 and _seg_dist_km((s["lat"], s["lon"]), *t["_dir"]) <= pair_km:
                        out[i] = True
                        break
                if out[i]:
                    break
            if out[i]:
                break
    return out


def road_samples(roads: list[dict], cfg: dict) -> list[dict]:
    """1 km pieces of NH/SH ways inside Karnataka with centreline length weights.

    norms.oneway_centreline_factor.applies_to = 'paired' (S56): only a one-way piece with an
    opposite-direction one-way piece within pair_distance_m carries the factor; 'all' (previous)
    applies it to every one-way piece."""
    norms = cfg["norms"]
    step = norms["road_sample_km"]["value"]
    ocf = norms["oneway_centreline_factor"]
    oneway_factor = ocf["value"]
    paired_only = ocf.get("applies_to", "all") == "paired"
    out = []
    for f in roads:
        p = f["properties"]
        if p.get("@outside_admin_boundary"):
            continue
        if str(p.get("highway", "")).endswith("_link"):
            continue
        key = corridor_key(p.get("ref"), norms["road_ref_pattern"])
        if key is None:
            continue
        coords = f["geometry"]["coordinates"]
        ow = p.get("oneway") in ("yes", "-1")
        weight = oneway_factor if ow and not paired_only else 1.0
        for piece in walk_pieces(coords, step):
            (a, b, length, mid) = piece
            d = (b, a) if p.get("oneway") == "-1" else (a, b)
            out.append({
                "_oneway": ow, "_dir": d, "_brg": _bearing(*d),
                "corridor": key,
                "lat": mid[0],
                "lon": mid[1],
                "len_km": length * weight,
                "raw_len_km": length,
                "piece": (a, b),
                "way": p.get("@id"),
            })
    if paired_only:
        for s, paired in zip(out, paired_oneway(out, ocf["pair_distance_m"] / 1000)):
            if paired:
                s["len_km"] = s["raw_len_km"] * oneway_factor
    for s in out:
        del s["_oneway"], s["_dir"], s["_brg"]
    return out


def corridor_gaps(samples: list[dict], sites: list[dict], spacing_km: float, buffer_km: float) -> dict[str, Any]:
    """Per-sample gap flags for one supply set and spacing. Returns flags and segments."""
    by_corr: dict[str, list[int]] = defaultdict(list)
    for i, s in enumerate(samples):
        by_corr[s["corridor"]].append(i)
    site_pts = [(s["lat"], s["lon"]) for s in sites]
    site_idx = geo.SpatialIndex(site_pts, cell_deg=0.05)
    gap = [False] * len(samples)
    nearest_km = [None] * len(samples)
    on_corridor_sites: dict[str, set[int]] = {}
    for corr, ids in by_corr.items():
        on = set()
        for i in ids:
            for j, _ in site_idx.within(samples[i]["lat"], samples[i]["lon"], buffer_km):
                on.add(j)
        on_corridor_sites[corr] = on
        pts = sorted(on)
        cidx = geo.SpatialIndex([site_pts[j] for j in pts], cell_deg=0.05)
        for i in ids:
            hit = cidx.nearest(samples[i]["lat"], samples[i]["lon"], max_km=spacing_km / 2)
            if hit is None:
                gap[i] = True
            else:
                nearest_km[i] = hit[1]
    return {"gap": gap, "nearest_km": nearest_km, "on_corridor_sites": on_corridor_sites}


def gap_segments(samples: list[dict], gap: list[bool], link_km: float) -> list[list[int]]:
    """Union contiguous gap samples of the same corridor (within link_km of each other)."""
    parent = {}

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    by_corr = defaultdict(list)
    for i, g in enumerate(gap):
        if g:
            parent[i] = i
            by_corr[samples[i]["corridor"]].append(i)
    for ids in by_corr.values():
        idx = geo.SpatialIndex([(samples[i]["lat"], samples[i]["lon"]) for i in ids], cell_deg=0.05)
        for a_pos, i in enumerate(ids):
            for b_pos, _ in idx.within(samples[i]["lat"], samples[i]["lon"], link_km):
                j = ids[b_pos]
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
    groups = defaultdict(list)
    for i in parent:
        groups[find(i)].append(i)
    return sorted((sorted(g) for g in groups.values()), key=lambda g: g[0])


# ---------------------------------------------------------------------- urban grid
def urban_cells(amenities: list[dict], settlements: list[dict], cell_km: float, anchor_places: list[str],
                ulb: Any = None, smod: dict | None = None) -> dict[tuple, dict]:
    """Amenity counts per 1 km cell, city/town flag, and distance from the cell centre to the
    nearest OSM urban place node (anchor). With ulb (S68 K-GIS town polygons, geo.PolygonLayer) every cell whose
    centre lies inside a ULB is added and carries "ulb" (town name; None outside), for norms.urban_basis = kgis_ulb.
    With smod (S69: engine 1 km cell -> GHSL SMOD 2020 urban class >= 21) those cells are added and every cell carries
    "smod" (class; None when not urban), for norms.urban_basis = ghsl_smod."""
    cells: dict[tuple, dict] = defaultdict(lambda: {"amenities": 0, "city_town": False})
    for f in amenities:
        if f["properties"].get("@outside_admin_boundary"):
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        cells[geo.grid_cell(lat, lon, cell_km)]["amenities"] += 1
    anchors = []
    for f in settlements:
        p = f["properties"]
        if p.get("@outside_admin_boundary"):
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        if p.get("place") in anchor_places:
            anchors.append((lat, lon))
        if p.get("place") in ("city", "town"):
            cells[geo.grid_cell(lat, lon, cell_km)]["city_town"] = True
    if ulb is not None:
        for x0, y0, x1, y1, *_ in ulb.items:
            (cx0, cy0), (cx1, cy1) = geo.grid_cell(y0, x0, cell_km), geo.grid_cell(y1, x1, cell_km)
            for cx in range(cx0, cx1 + 1):
                for cy in range(cy0, cy1 + 1):
                    if (cx, cy) not in cells and ulb.locate(*geo.cell_centre((cx, cy), cell_km)):
                        cells[(cx, cy)]  # defaultdict: adds an empty cell (0 amenities, no city/town node)
    if smod is not None:
        for c in smod:
            cells[c]  # defaultdict: adds an empty cell (0 amenities, no city/town node)
    idx = geo.SpatialIndex(anchors)
    out = {}
    for c, v in cells.items():
        lat, lon = geo.cell_centre(c, cell_km)
        hit = idx.nearest(lat, lon, max_km=50)
        out[c] = {**v, "anchor_km": hit[1] if hit else None}
        if ulb is not None:
            town = ulb.locate(lat, lon)
            out[c]["ulb"] = town["name"] if town else None
        if smod is not None:
            out[c]["smod"] = smod.get(c)
    return out


def is_urban(v: dict, k_min: int, anchor_km: float, basis: str = "osm_proxy") -> bool:
    if basis == "kgis_ulb":
        if "ulb" not in v:
            raise C.EngineError("norms.urban_basis = kgis_ulb needs the S68 ULB layer")
        return v["ulb"] is not None
    if basis == "ghsl_smod":
        if "smod" not in v:
            raise C.EngineError("norms.urban_basis = ghsl_smod needs the S69 GHSL urban cells")
        return v["smod"] is not None
    if v["city_town"]:
        return True
    return v["amenities"] >= k_min and v["anchor_km"] is not None and v["anchor_km"] <= anchor_km


def urban_gap(cells: dict[tuple, dict], sites: list[dict], k_min: int, cell_km: float, anchor_km: float,
              basis: str = "osm_proxy") -> dict[str, Any]:
    occupied = {geo.grid_cell(s["lat"], s["lon"], cell_km) for s in sites}
    urban = [c for c, v in cells.items() if is_urban(v, k_min, anchor_km, basis)]
    gaps = sorted(c for c in urban if c not in occupied)
    return {"urban_cells": len(urban), "compliant": len(urban) - len(gaps), "gap_cells": gaps}


# ---------------------------------------------------------------------- settlements
WEIGHTINGS = ("population", "population_raw", "place_type")
WEIGHT_FIELD = {"population": "population", "population_raw": "population_raw", "place_type": "place_weight"}


def settlement_points(settlements: list[dict], weights: dict, population: dict[str, float] | None = None,
                      basis: str = "place_type", population_raw: dict[str, float] | None = None) -> list[dict]:
    """In-state settlements with every weight; `weight` is the one selected by access.settlement_weighting.

    place_weight: the place-type assumption (previous baseline). population: S37 WorldPop 2025 allocation scaled to
    Census 2011 district shares (estimate); population_raw: S37 as published. Both None when S37 is not loaded.
    A settlement missing from S37 is an error, never a silent fallback.
    """
    if basis not in WEIGHTINGS:
        raise C.EngineError(f"Unknown settlement weighting {basis!r}; expected one of {WEIGHTINGS}")
    if basis.startswith("population") and (population is None or (basis == "population_raw" and population_raw is None)):
        raise C.EngineError("Population weighting needs S37 (build it with evinfra.analysis.build_worldpop_population)")
    out, missing = [], []
    for f in settlements:
        p = f["properties"]
        if p.get("@outside_admin_boundary"):
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        place = p.get("place")
        pw = float(weights.get(place, 1))
        pop = population.get(p.get("@id")) if population is not None else None
        raw = population_raw.get(p.get("@id")) if population_raw is not None else None
        if (population is not None and pop is None) or (population_raw is not None and raw is None):
            missing.append(p.get("@id"))
        pt = {"id": p.get("@id"), "name": p.get("name"), "place": place, "lat": lat, "lon": lon,
              "place_weight": pw, "population": pop, "population_raw": raw}
        pt["weight"] = pt[WEIGHT_FIELD[basis]]
        out.append(pt)
    if missing:
        raise C.EngineError(f"{len(missing)} in-state settlements have no S37 population row (e.g. {missing[:3]}); rebuild S37 from the current S23")
    return out


def nearest_distances(points: list[dict], sites: list[dict], max_km: float = 400.0) -> list[float | None]:
    idx = geo.SpatialIndex([(s["lat"], s["lon"]) for s in sites], cell_deg=0.1)
    out = []
    for p in points:
        hit = idx.nearest(p["lat"], p["lon"], max_km=max_km)
        out.append(hit[1] if hit else None)
    return out


def count_within(points: list[dict], sites: list[dict], radius_km: float) -> list[int]:
    idx = geo.SpatialIndex([(s["lat"], s["lon"]) for s in sites], cell_deg=0.1)
    return [len(idx.within(p["lat"], p["lon"], radius_km)) for p in points]


def access_shares(dist: list[float | None], points: list[dict], factor: float, thresholds: list[float]) -> dict:
    """Shares beyond each threshold: unweighted, place-type weighted and (with S37) population weighted."""
    out = {}
    pw = [p.get("place_weight", p["weight"]) for p in points]  # points built before S37 carry only `weight`
    wsum = sum(pw)
    has_pop = all(p.get("population") is not None for p in points)
    psum = sum(p["population"] for p in points) if has_pop else 0.0
    for t in thresholds:
        beyond = [i for i, d in enumerate(dist) if d is None or d * factor > t]
        out[str(t)] = {
            "settlements_beyond": len(beyond),
            "share_beyond": C.rnd(len(beyond) / len(points), 4),
            "place_weighted_share_beyond": C.rnd(sum(pw[i] for i in beyond) / wsum, 4),
        }
        if has_pop and psum > 0:
            pb = sum(points[i]["population"] for i in beyond)
            out[str(t)]["population_beyond"] = C.rnd(pb, 0)
            out[str(t)]["population_share_beyond"] = C.rnd(pb / psum, 4)
            if all(p.get("population_raw") is not None for p in points):
                rsum = sum(p["population_raw"] for p in points)
                rb = sum(points[i]["population_raw"] for i in beyond)
                out[str(t)]["population_raw_beyond"] = C.rnd(rb, 0)
                out[str(t)]["population_raw_share_beyond"] = C.rnd(rb / rsum, 4) if rsum else None
    return out


# ---------------------------------------------------------------------- run
def cell_centre(c: tuple, cell_km: float) -> tuple[float, float]:
    return geo.cell_centre(c, cell_km)


def run(inp: Any, sites: list[dict]) -> dict[str, Any]:
    cfg = inp.cfg
    norms, acc = cfg["norms"], cfg["access"]
    districts = inp.districts
    names = districts.names
    census_codes = sorted(names)
    buffer_km = norms["corridor_buffer_km"]["value"]
    s_base = norms["highway_spacing_km"]["value"]

    supply_sets = {
        (d, a_only): SUP.supply_filter(sites, d, grade_a_only=a_only)
        for d in DEFINITIONS for a_only in (False, True)
    }

    # ---------------- G1 corridors
    samples = road_samples(inp.roads, cfg)
    sample_district = districts.locate_many([(s["lat"], s["lon"]) for s in samples])
    corr_len = Counter()
    corr_raw = Counter()
    for s in samples:
        corr_len[s["corridor"]] += s["len_km"]
        corr_raw[s["corridor"]] += s["raw_len_km"]
    g1_runs = {}
    g1_flags_base = {}
    for d in DEFINITIONS:
        for a_only in (False, True):
            for sp in norms["highway_spacing_km"]["sensitivity"]:
                res = corridor_gaps(samples, supply_sets[(d, a_only)], sp, buffer_km)
                gap_km = sum(s["len_km"] for s, g in zip(samples, res["gap"]) if g)
                segs = gap_segments(samples, res["gap"], link_km=1.5 * norms["road_sample_km"]["value"])
                seg_len = [sum(samples[i]["len_km"] for i in g) for g in segs]
                key = f"{d}|{'gradeA' if a_only else 'all'}|S{sp}"
                g1_runs[key] = {
                    "definition": d, "evidence": "grade_A_only" if a_only else "all_listings", "spacing_km": sp,
                    "corridor_km": C.rnd(sum(corr_len.values()), 1),
                    "gap_km": C.rnd(gap_km, 1),
                    "compliant_share": C.rnd(1 - gap_km / sum(corr_len.values()), 4),
                    "gap_segments": len(segs),
                    "sites_needed_one_side": sum(math.ceil(L / sp) for L in seg_len if L > 0),
                    "sites_needed_both_sides": 2 * sum(math.ceil(L / sp) for L in seg_len if L > 0),
                    "districts_with_gap": len({sample_district[i] for i, g in enumerate(res["gap"]) if g and sample_district[i]}),
                }
                if sp == s_base:
                    g1_flags_base[(d, a_only)] = (res, segs, seg_len)
    # base segments (dc_car, all listings) for output + planner
    res, segs, seg_len = g1_flags_base[("dc_car", False)]
    res_a, _, _ = g1_flags_base[("dc_car", True)]
    segments = []
    for n, (g, L) in enumerate(zip(segs, seg_len), 1):
        lat = sum(samples[i]["lat"] for i in g) / len(g)
        lon = sum(samples[i]["lon"] for i in g) / len(g)
        mid = min(g, key=lambda i: (geo.haversine_km(lat, lon, samples[i]["lat"], samples[i]["lon"]), i))
        segments.append({
            "segment_id": f"G1-{n:04d}",
            "corridor": samples[g[0]]["corridor"],
            "gap_km": C.rnd(L, 2),
            "samples": len(g),
            "midpoint": [C.rnd(samples[mid]["lat"], 6), C.rnd(samples[mid]["lon"], 6)],
            "census_code_midpoint": sample_district[mid],
            "district_midpoint": names.get(sample_district[mid]) if sample_district[mid] else None,
            "sites_needed_one_side": math.ceil(L / s_base),
            "evidence": "confirmed (gap when every listing counts)",
            "pieces": [[[C.rnd(samples[i]["piece"][0][1], 5), C.rnd(samples[i]["piece"][0][0], 5)],
                        [C.rnd(samples[i]["piece"][1][1], 5), C.rnd(samples[i]["piece"][1][0], 5)]] for i in g],
        })
    verify_first_km = sum(
        s["len_km"] for s, g_all, g_a in zip(samples, res["gap"], res_a["gap"]) if g_a and not g_all
    )
    # heavy duty (NH only)
    hd_sites = [s for s in SUP.supply_filter(sites, "dc_car") if s["dc_rows_ge_heavy_duty"] >= 2]
    nh = [s for s in samples if s["corridor"].startswith("NH")]
    hd = corridor_gaps(nh, hd_sites, norms["heavy_duty_spacing_km"]["value"], buffer_km)
    hd_gap = sum(s["len_km"] for s, g in zip(nh, hd["gap"]) if g)
    nh_km = sum(s["len_km"] for s in nh)
    hd_by_corr = Counter()
    for s, g in zip(nh, hd["gap"]):
        if g:
            hd_by_corr[s["corridor"]] += s["len_km"]
    hd_sites_needed = sum(math.ceil(v / norms["heavy_duty_spacing_km"]["value"]) for v in hd_by_corr.values())

    corridor_table = []
    g_base = res["gap"]
    for corr in sorted(corr_len, key=lambda c: (-corr_len[c], c)):
        gk = sum(s["len_km"] for s, g in zip(samples, g_base) if g and s["corridor"] == corr)
        corridor_table.append({
            "corridor": corr, "centreline_km": C.rnd(corr_len[corr], 1), "mapped_way_km": C.rnd(corr_raw[corr], 1),
            "dc_gap_km_S20": C.rnd(gk, 1), "compliant_share": C.rnd(1 - gk / corr_len[corr], 4) if corr_len[corr] else None,
            "on_corridor_dc_sites": len(res["on_corridor_sites"].get(corr, ())),
        })

    # ---------------- G2 urban grid
    cell_km = norms["urban_cell_km"]["value"]
    ubasis = norms["urban_basis"]["value"]
    cells = urban_cells(inp.amenities, inp.settlements, cell_km, norms["urban_anchor_places"]["value"],
                        inp.s68["ulb"] if getattr(inp, "s68", None) else None,
                        {c: k for c, k in inp.s69["urban_cells"].items() if k >= norms["urban_basis"]["smod_min_class"]}
                        if getattr(inp, "s69", None) else None)
    r_base = norms["urban_anchor_radius_km"]["value"]
    k_base = norms["urban_proxy_amenity_min"]["value"]
    cell_centres = {c: geo.cell_centre(c, cell_km) for c in cells}
    cell_district = dict(zip(cells, districts.locate_many([cell_centres[c] for c in cells])))
    g2_runs = {}
    g2_base = None
    variants = [(k, r_base) for k in norms["urban_proxy_amenity_min"]["sensitivity"]] + [
        (k_base, r) for r in norms["urban_anchor_radius_km"]["sensitivity"] if r != r_base]
    for k, ar in variants:
        for d in ("all_public", "car_capable"):
            for a_only in (False, True):
                r = urban_gap(cells, supply_sets[(d, a_only)], k, cell_km, ar, ubasis)
                key = f"{d}|{'gradeA' if a_only else 'all'}|k{k}|R{ar}"
                g2_runs[key] = {
                    "definition": d, "evidence": "grade_A_only" if a_only else "all_listings", "amenity_min": k,
                    "anchor_radius_km": ar,
                    "urban_proxy_cells": r["urban_cells"], "compliant_cells": r["compliant"],
                    "gap_cells": len(r["gap_cells"]),
                    "districts_with_gap": len({cell_district[c] for c in r["gap_cells"] if cell_district[c]}),
                    "compliant_share": C.rnd(r["compliant"] / r["urban_cells"], 4) if r["urban_cells"] else None,
                }
                if k == k_base and ar == r_base and d == "all_public" and not a_only:
                    g2_base = r
    gap_cells = [
        {"cell": list(c), "centre": [C.rnd(cell_centres[c][0], 6), C.rnd(cell_centres[c][1], 6)],
         "amenities": cells[c]["amenities"], "city_town_node": cells[c]["city_town"],
         "anchor_km": C.rnd(cells[c]["anchor_km"], 2),
         "census_code": cell_district[c]}
        for c in g2_base["gap_cells"]
    ]

    # ---------------- G3 access + G4 resilience
    basis = acc["settlement_weighting"]["value"]
    pts = settlement_points(inp.settlements, acc["place_weights"], inp.settlement_population, basis, inp.settlement_population_raw)
    pt_district = districts.locate_many([(p["lat"], p["lon"]) for p in pts])
    c2u = inp.census_to_unit()
    for p, dcode in zip(pts, pt_district):
        p["census_code"] = dcode
        p["unit_key"] = c2u.get(dcode) if dcode else None
    f_base = acc["detour_factor"]["value"]
    thresholds = acc["thresholds_km"]
    dists = {}
    g3_runs = {}
    for d in DEFINITIONS:
        for a_only in (False, True):
            dist = nearest_distances(pts, supply_sets[(d, a_only)])
            dists[(d, a_only)] = dist
            for f in acc["detour_factor"]["sensitivity"]:
                key = f"{d}|{'gradeA' if a_only else 'all'}|f{f}"
                g3_runs[key] = {"definition": d, "evidence": "grade_A_only" if a_only else "all_listings",
                                "detour_factor": f, "thresholds": access_shares(dist, pts, f, thresholds),
                                "districts_with_settlement_beyond": {
                                    str(t): len({pts[i]["census_code"] for i, dd in enumerate(dist)
                                                 if (dd is None or dd * f > t) and pts[i]["census_code"]}) for t in thresholds}}
    by_place = {}
    car_dist = dists[("car_capable", False)]
    for place in sorted({p["place"] for p in pts}):
        ids = [i for i, p in enumerate(pts) if p["place"] == place]
        by_place[place] = {
            "settlements": len(ids),
            **{f"share_beyond_{t}km": C.rnd(
                sum(1 for i in ids if car_dist[i] is None or car_dist[i] * f_base > t) / len(ids), 4)
               for t in thresholds},
        }
    rr = acc["resilience_radius_km"]
    within = count_within(pts, supply_sets[("car_capable", False)], rr / f_base)
    resilience = Counter("none" if n == 0 else ("single_site" if n == 1 else "two_or_more") for n in within)
    # single-site removal: which car-capable site is the only one reachable for each settlement
    car_sites = supply_sets[("car_capable", False)]
    car_idx = geo.SpatialIndex([(x["lat"], x["lon"]) for x in car_sites])
    dependants: dict[int, list[int]] = defaultdict(list)
    for i, n in enumerate(within):
        if n == 1:
            j = car_idx.within(pts[i]["lat"], pts[i]["lon"], rr / f_base)[0][0]
            dependants[j].append(i)
    critical = []
    for j, deps in sorted(dependants.items(), key=lambda kv: (-sum(pts[i]["weight"] for i in kv[1]), car_sites[kv[0]]["site_id"])):
        site = car_sites[j]
        critical.append({
            "site_id": site["site_id"], "lat": C.rnd(site["lat"], 6), "lon": C.rnd(site["lon"], 6),
            "grade": site["grade"], "classes": site["classes"], "unit_key": site["unit_key"], "census_code": site["census_code"],
            "confidence_combined": site["confidence"]["combined"],
            "dependent_settlements": len(deps),
            "dependent_towns_cities": sorted(pts[i]["name"] or pts[i]["id"] for i in deps if pts[i]["place"] in ("city", "town")),
            "dependent_place_weight": C.rnd(sum(pts[i]["place_weight"] for i in deps), 2),
            **({"dependent_population": C.rnd(sum(pts[i]["population"] for i in deps), 0),
                "dependent_population_raw": C.rnd(sum(pts[i]["population_raw"] for i in deps), 0)} if pts and pts[0]["population"] is not None else {}),
            "dependent_weight": C.rnd(sum(pts[i]["weight"] for i in deps), 2),  # the active weighting; ranks this list
            "_w": {b: (sum(pts[i][f] for i in deps) if pts[0][f] is not None else None) for b, f in WEIGHT_FIELD.items()},
        })
    # The same critical sites ranked under each weighting (exact sums), so the redundancy screen can use either.
    critical_by = {b: sorted(critical, key=lambda c, b=b: (-c["_w"][b], c["site_id"]))[:50]
                   for b in WEIGHTINGS if critical and critical[0]["_w"][b] is not None}
    for c in critical:
        del c["_w"]
    town_res = Counter(
        "none" if n == 0 else ("single_site" if n == 1 else "two_or_more")
        for n, p in zip(within, pts) if p["place"] in ("city", "town")
    )

    # ---------------- district roll-up (Census 2011 polygons)
    district_rows = {}
    for code in census_codes + [None]:
        key = code or "unassigned"
        row = {"census_code": code, "district": names.get(code) if code else "unassigned (outside 2011 polygons)"}
        row["g1_dc_gap_km_S20"] = C.rnd(sum(s["len_km"] for s, g, dc in zip(samples, g_base, sample_district) if g and dc == code), 1)
        row["g1_corridor_km"] = C.rnd(sum(s["len_km"] for s, dc in zip(samples, sample_district) if dc == code), 1)
        row["g2_gap_cells_k5"] = sum(1 for c in g2_base["gap_cells"] if cell_district[c] == code)
        row["g2_urban_cells_k5"] = sum(
            1 for c, v in cells.items() if is_urban(v, k_base, r_base, ubasis) and cell_district[c] == code
        )
        ids = [i for i, p in enumerate(pts) if p["census_code"] == code]
        row["settlements"] = len(ids)
        if ids:
            wsum = sum(pts[i]["weight"] for i in ids)
            row["g3_car_share_beyond_10km"] = C.rnd(
                sum(pts[i]["weight"] for i in ids if car_dist[i] is None or car_dist[i] * f_base > 10) / wsum, 4) if wsum else None
            if pts[ids[0]]["population"] is not None:
                row["population_2025"] = C.rnd(sum(pts[i]["population"] for i in ids), 0)
                row["g3_car_population_beyond_10km"] = C.rnd(
                    sum(pts[i]["population"] for i in ids if car_dist[i] is None or car_dist[i] * f_base > 10), 0)
            row["g4_settlements_single_site"] = sum(1 for i in ids if within[i] == 1)
        else:
            row["g3_car_share_beyond_10km"] = None
            row["g4_settlements_single_site"] = None
        row["sites_all_public"] = sum(1 for s in supply_sets[("all_public", False)] if s["census_code"] == code)
        row["sites_car_capable"] = sum(1 for s in supply_sets[("car_capable", False)] if s["census_code"] == code)
        row["sites_dc_car"] = sum(1 for s in supply_sets[("dc_car", False)] if s["census_code"] == code)
        district_rows[key] = row

    # ---------------- rank stability per gap family (no composite index)
    def family_vectors() -> dict[str, list[list[float]]]:
        fam = {"G1_corridor_gap_km": [], "G2_urban_gap_cells": [], "G3_access_share_beyond": []}
        for sp in norms["highway_spacing_km"]["sensitivity"]:
            r = corridor_gaps(samples, supply_sets[("dc_car", False)], sp, buffer_km)
            fam["G1_corridor_gap_km"].append([
                sum(s["len_km"] for s, g, dc in zip(samples, r["gap"], sample_district) if g and dc == c)
                for c in census_codes])
        for k, ar in variants:
            r = urban_gap(cells, supply_sets[("all_public", False)], k, cell_km, ar)
            fam["G2_urban_gap_cells"].append([sum(1 for c in r["gap_cells"] if cell_district[c] == code) for code in census_codes])
        for f in acc["detour_factor"]["sensitivity"]:
            for t in thresholds:
                vec = []
                for code in census_codes:
                    ids = [i for i, p in enumerate(pts) if p["census_code"] == code]
                    wsum = sum(pts[i]["weight"] for i in ids) or 1
                    vec.append(sum(pts[i]["weight"] for i in ids if car_dist[i] is None or car_dist[i] * f > t) / wsum)
                fam["G3_access_share_beyond"].append(vec)
        return fam

    stability = {}
    thr = cfg["stability"]["spearman_publish_threshold"]
    for fam, vecs in family_vectors().items():
        rhos = [C.spearman(vecs[i], vecs[j]) for i in range(len(vecs)) for j in range(i + 1, len(vecs))]
        rhos = [r for r in rhos if r is not None]
        med = C.quantile(rhos, 0.5) if rhos else None
        base_vec = vecs[len(vecs) // 2]
        order = sorted(range(len(census_codes)), key=lambda i: (-base_vec[i], census_codes[i]))
        publish_ranks = med is not None and med >= thr
        ranking = []
        for pos, i in enumerate(order, 1):
            tert = 1 + (3 * (pos - 1)) // len(order)
            ranking.append({"census_code": census_codes[i], "district": names[census_codes[i]],
                            "value_base": C.rnd(base_vec[i], 4),
                            "rank": pos if publish_ranks else None, "tertile": tert})
        stability[fam] = {
            "parameter_variants": len(vecs), "pairwise_spearman": [C.rnd(r, 4) for r in rhos],
            "median_spearman": C.rnd(med, 4) if med is not None else None,
            "publish": "ranks" if publish_ranks else "tertiles",
            "ranking": ranking,
        }

    # ---------------- explicit compliance report (Design doc section 3.4 norms, 2022 comparison, intercity target)
    ic = norms["intercity_fast_km"]["value"]
    ic_res = corridor_gaps(nh, SUP.supply_filter(sites, "dc_car"), ic, buffer_km)
    ic_gap = sum(x["len_km"] for x, g in zip(nh, ic_res["gap"]) if g)
    n22 = norms["norm_2022_comparison"]
    urban_now = [c for c, v in cells.items() if is_urban(v, k_base, r_base, ubasis)]
    big = defaultdict(list)
    for c in urban_now:
        big[geo.grid_cell(*cell_centre(c, cell_km), n22["urban_cell_km"])].append(c)
    occupied3 = {geo.grid_cell(x["lat"], x["lon"], n22["urban_cell_km"]) for x in supply_sets[("all_public", False)]}
    g2_2022_gap = sum(1 for b in big if b not in occupied3)
    hd_both = 2 * hd_sites_needed
    compliance = {
        "urban_1km_grid_2024": {"urban_proxy_cells": len(urban_now), "cells_without_site": len(g2_base["gap_cells"]),
                                "compliant_share": C.rnd(1 - len(g2_base["gap_cells"]) / len(urban_now), 4) if urban_now else None,
                                "source": norms["urban_cell_km"]["source"]},
        "highway_20km_2024": {"dc_gap_km": g1_runs[f"dc_car|all|S{s_base}"]["gap_km"],
                              "compliant_share": g1_runs[f"dc_car|all|S{s_base}"]["compliant_share"],
                              "sites_needed_one_side": g1_runs[f"dc_car|all|S{s_base}"]["sites_needed_one_side"],
                              "sites_needed_both_sides": g1_runs[f"dc_car|all|S{s_base}"]["sites_needed_both_sides"],
                              "source": norms["highway_spacing_km"]["source"]},
        "heavy_duty_100km_2024": {"screen": "station with >= 2 DC chargers of rating value >= 240 (unit not stated)",
                                  "sites_passing_screen": len(hd_sites), "nh_gap_km": C.rnd(hd_gap, 1),
                                  "compliant_share": C.rnd(1 - hd_gap / nh_km, 4) if nh_km else None,
                                  "stations_needed_one_side": hd_sites_needed, "stations_needed_both_sides": hd_both,
                                  "chargers_needed_both_sides_min": 2 * hd_both,
                                  "source": norms["heavy_duty_spacing_km"]["source"]},
        "karnataka_intercity_50km": {"applies_to": "NH corridors (stand-in for 'major intercity highways')",
                                     "dc_gap_km": C.rnd(ic_gap, 1), "compliant_share": C.rnd(1 - ic_gap / nh_km, 4) if nh_km else None,
                                     "basis": norms["intercity_fast_km"]["basis"], "source": norms["intercity_fast_km"]["source"]},
        "norm_2022_comparison": {"highway_25km_dc_gap_km": g1_runs[f"dc_car|all|S{n22['highway_spacing_km']}"]["gap_km"],
                                 "highway_25km_compliant_share": g1_runs[f"dc_car|all|S{n22['highway_spacing_km']}"]["compliant_share"],
                                 "urban_3km_cells": len(big), "urban_3km_cells_without_site": g2_2022_gap,
                                 "basis": n22["basis"], "source": n22["source"]},
        "distance_vs_travel_time": "Spacing compliance uses distance along corridors and grid cells; travel-time accessibility (g3b) is a separate, modelled measure. They are never combined.",
    }

    # ---------------- road-network travel-time accessibility (separate from distance compliance)
    graph = NET.build_graph(inp.roads, acc["travel_time"]["speeds_kmh"])
    travel = NET.accessibility(graph, supply_sets[("car_capable", False)], pts, cfg, names)
    travel.pop("_minutes")

    # ---------------- reliability evidence gap
    reliability = {
        "sites": len(sites),
        "sites_with_any_status": sum(1 for s in sites if s["ocm_reported_status"]),
        "bee_rows_with_operating_status": 0,
        "ocm_crowd_status": dict(Counter(s["ocm_reported_status"] for s in sites if s["ocm_reported_status"])),
        "finding": "Reliability gaps cannot be measured: no BEE row records operating status and OCM status is crowd-sourced. Every site's reliability is 'unknown', which is an evidence gap, not a finding of working or failed chargers.",
    }

    planner_inputs = {
        "samples": samples, "sample_gap": g_base, "sample_district": sample_district,
        "gap_cells": g2_base["gap_cells"], "cells": cells, "cell_district": cell_district,
        "settlements": pts, "car_dist": car_dist,
    }
    out = {
        "stage": "3_gaps",
        "schema_version": "2.0.0",
        "title": "Infrastructure gaps against MoP 2024 norms and access thresholds",
        "norm_sources": {k: norms[k].get("source") for k in ("highway_spacing_km", "heavy_duty_spacing_km", "urban_cell_km")},
        "advisory_note": "S33 clause 11 says these placement guidelines 'may be adopted': gaps are compliance gaps against advisory norms, not legal shortfalls.",
        "g1_corridor": {
            "method": "NH/SH OSM ways (S23) sampled at 1 km; one-way carriageways weighted 0.5; a sample is a gap when no site within 1 km of the same corridor lies within S/2 (straight line, so gap km are a lower bound). Opposite-side placement is not visible, so one site serves both directions here.",
            "runs": g1_runs,
            "base": {"definition": "dc_car", "evidence": "all_listings", "spacing_km": s_base},
            "verify_first_gap_km_dc_S20": C.rnd(verify_first_km, 1),
            "heavy_duty_nh": {
                "spacing_km": norms["heavy_duty_spacing_km"]["value"],
                "sites_passing_screen": len(hd_sites),
                "nh_centreline_km": C.rnd(nh_km, 1),
                "gap_km": C.rnd(hd_gap, 1),
                "compliant_share": C.rnd(1 - hd_gap / nh_km, 4) if nh_km else None,
                "sites_needed_one_side": hd_sites_needed,
                "screen": "site lists >= 2 DC rows with rating value >= 240 (rating unit not stated by the source)",
            },
            "corridors": corridor_table,
            "segments": segments,
        },
        "g2_urban_grid": {
            "method": "1 km cells (equirectangular, true scale at 15 N); urban proxy = a cell with a place=city/town node, or >= k S23 amenities within R km of an OSM urban place node. A gap cell holds no public site.",
            "runs": g2_runs,
            "base": {"definition": "all_public", "evidence": "all_listings", "amenity_min": k_base, "anchor_radius_km": r_base},
            "gap_cells": gap_cells,
        },
        "g3_access": {
            "method": "Haversine distance x detour factor from each S23 settlement inside Karnataka to the nearest public site. Shares are reported unweighted, place-type weighted and population weighted (S37 WorldPop 2025, estimate); district roll-ups and rankings use the active settlement weighting.",
            "settlement_weighting": basis,
            "settlements": len(pts),
            "runs": g3_runs,
            "by_place_car_capable_base": by_place,
        },
        "g3b_travel_time": travel,
        "population_weighting": cfg["access"]["population_weighting"],
        "settlement_weighting": {"active": basis, "options": list(WEIGHTINGS),
                                 "population_source": ({k: inp.s37_summary["raster"][k] for k in ("path", "sha256", "resolution", "year")}
                                                       if inp.settlement_population is not None else None),
                                 "status": C.MODELLED if basis == "population" else C.ASSUMPTION},
        "compliance_report": compliance,
        "g4_resilience": {
            "single_site_removal": {
                "method": "For every settlement with exactly one reachable car-capable site, that site is 'critical': removing it leaves the settlement without compatible charging within the access radius. Modelled resilience from the listed inventory, not observed operational reliability.",
                "critical_sites": len(critical),
                "settlements_depending_on_one_site": sum(c["dependent_settlements"] for c in critical),
                "top_critical_sites": critical[:50],
                "top_critical_sites_by_weighting": critical_by,
                "status": C.MODELLED,
            },
            "method": f"Car-capable public sites within {rr} km road-equivalent (straight line x detour factor {f_base}).",
            "all_settlements": dict(resilience),
            "towns_and_cities": dict(town_res),
        },
        "g5_reliability": reliability,
        "district_rollup": {
            "geography": "Census 2011 district polygons (30) plus unassigned; Vijayanagar is inside Ballari (2011).",
            "rows": list(district_rows.values()),
        },
        "rank_stability": stability,
        "status": C.DERIVED,
    }
    return out, planner_inputs
