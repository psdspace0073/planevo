"""Road-network evidence (S56): routed distances on the OSM Karnataka network vs straight line x 1.3.

Source: S21 OpenStreetMap Karnataka extract (openstreetmap.fr, 2026-10-23), held in data/raw/.
Read with the project's standard-library PBF reader (src/evinfra/ingestion/osm_pbf.py).

What it does (Geography & Access B, C and E):
  1. Builds a car-routable directed graph from S21: highway motorway..residential, service,
     living_street, road and links; ways closed to motor vehicles (access=no/private/military
     without a motor-vehicle exemption, motor_vehicle/motorcar=no, area=yes) are left out;
     oneway=yes/1/true, -1, junction=roundabout and motorways are directed. The graph keeps
     every junction and way end; edge length is the haversine length of the way geometry.
  2. Snaps points to the nearest vertex of a routable way in the largest weakly connected
     component (snap distance reported; > 1 km = "routing unavailable").
  3. For a fixed stratified sample of settlements (engine bundle, outputs/dynamic), runs a
     bounded Dijkstra (60 km) and compares the routed distance to the nearest listed site with
     the engine's estimate (straight-line distance to the nearest site x detour factor).
  4. Reports OSM maxspeed coverage by road class (posted limits, not observed speeds) and the
     share of one-way NH/SH corridor length that has an opposite-direction partner (dual
     carriageway) vs single one-way sections.

Outputs (never overwritten when different; --check compares):
  data/processed/S56_detour_sample.csv       one row per sampled settlement
  data/processed/S56_road_class_attributes.csv  per OSM class: ways, km, one-way km, maxspeed
  data/processed/S56_summary.json            calibrated factor, quantiles, bands, coverage

Run from the repository root:
    PYTHONPATH=src python -m evinfra.analysis.build_road_network_evidence [--check] [--sample N]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import io
import json
import math
import random
import re
import sys
from array import array
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

from evinfra.ingestion import osm_pbf

ROOT = Path(__file__).resolve().parents[3]
PBF = ROOT / "data" / "raw" / "S21_osmfr_karnataka_2026-10-23.osm.pbf"
BUNDLE = ROOT / "outputs" / "dynamic" / "engine_bundle.json"
ROADS = ROOT / "data" / "processed" / "S23_osm_ka_roads_major.geojson"
OUT = ROOT / "data" / "processed"
SEED = 20261209
BOUND_KM = 60.0
SNAP_MAX_KM = 1.0
PER_UNIT = 20
OLD_FACTOR = 1.3

ROUTABLE = [
    "motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
    "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
    "residential", "living_street", "service", "road",
]
CLS = {c: i for i, c in enumerate(ROUTABLE)}
CLOSED = {"no", "private", "military"}
OPEN = {"yes", "designated", "destination", "permissive"}


def hav_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742.0 * math.asin(min(1.0, math.sqrt(a)))


def routable(t: dict) -> bool:
    if t.get("highway") not in CLS or t.get("area") == "yes":
        return False
    if t.get("motor_vehicle") == "no" or t.get("motorcar") == "no":
        return False
    if t.get("access") in CLOSED:
        return any(t.get(k) in OPEN for k in ("motor_vehicle", "motorcar", "vehicle"))
    return True


def direction(t: dict) -> int:
    ow = t.get("oneway")
    if ow in ("yes", "true", "1"):
        return 1
    if ow in ("-1", "reverse"):
        return -1
    if ow == "no":
        return 0
    if t.get("junction") in ("roundabout", "circular") or t.get("highway") in ("motorway", "motorway_link"):
        return 1
    return 0


def parse_maxspeed(v: str | None) -> float | None:
    if not v:
        return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(mph|km/h|kmh|kph)?\s*$", v)
    if not m:
        return None
    x = float(m.group(1))
    return x * 1.609344 if m.group(2) == "mph" else x


# ---------------------------------------------------------------- graph
class Graph:
    """Compressed directed road graph. Vertices = unique way nodes; graph nodes = junctions/ends."""

    def __init__(self, pbf: Path = PBF):
        refs_all = array("q")
        way_off = array("q", [0])
        way_cls = array("b")
        way_dir = array("b")
        way_ms = array("f")
        cls_stats = defaultdict(lambda: Counter())
        for _wid, tags, packed in osm_pbf.iter_ways(pbf):
            h = tags.get("highway")
            if h is None:
                continue
            ok = routable(tags)
            if h in CLS:
                cls_stats[h]["ways_tagged"] += 1
                cls_stats[h]["ways_routable"] += ok
            if not ok:
                continue
            refs = osm_pbf.unpack_delta(packed)
            if len(refs) < 2:
                continue
            refs_all.extend(refs)
            way_off.append(len(refs_all))
            way_cls.append(CLS[h])
            way_dir.append(direction(tags))
            ms = parse_maxspeed(tags.get("maxspeed"))
            way_ms.append(ms if ms is not None else float("nan"))
        self.cls_stats = cls_stats
        # unique vertex ids and use counts
        srt = sorted(refs_all)
        uniq = array("q")
        cnt = array("l")
        prev = None
        for x in srt:
            if x != prev:
                uniq.append(x)
                cnt.append(1)
                prev = x
            else:
                cnt[-1] += 1
        del srt
        n = len(uniq)
        is_graph = bytearray(n)
        for i in range(n):
            if cnt[i] > 1:
                is_graph[i] = 1
        del cnt
        nways = len(way_cls)
        for w in range(nways):
            is_graph[bisect_left(uniq, refs_all[way_off[w]])] = 1
            is_graph[bisect_left(uniq, refs_all[way_off[w + 1] - 1])] = 1
        # coordinates (PBF nodes are sorted by id; merge walk, bisect fallback)
        lat = array("d", bytes(8 * n))
        lon = array("d", bytes(8 * n))
        found = bytearray(n)
        j = 0
        for nid, la, lo, _t in osm_pbf.iter_nodes(pbf):
            if j < n and uniq[j] < nid:
                j = bisect_left(uniq, nid, j)
            if j < n and uniq[j] == nid:
                lat[j], lon[j], found[j] = la, lo, 1
                j += 1
            elif j < n and uniq[j] > nid and j > 0 and uniq[j - 1] > nid:  # out of order: fall back
                k = bisect_left(uniq, nid)
                if k < n and uniq[k] == nid:
                    lat[k], lon[k], found[k] = la, lo, 1
        self.missing_vertices = n - sum(found)
        gidx = array("l", [-1]) * n
        g = 0
        for i in range(n):
            if is_graph[i]:
                gidx[i] = g
                g += 1
        self.n_graph = g
        # edges; every vertex remembers (edge, offset from edge start)
        eu, ev, elen, ecls, edir = array("l"), array("l"), array("d"), array("b"), array("b")
        v_edge = array("l", [-1]) * n
        v_off = array("f", bytes(4 * n))
        cls_km = Counter()
        cls_ow_km = Counter()
        cls_ms_km = Counter()
        ms_values = defaultdict(list)
        for w in range(nways):
            a, b = way_off[w], way_off[w + 1]
            idx = [bisect_left(uniq, refs_all[k]) for k in range(a, b)]
            if any(not found[i] for i in idx):
                idx = [i for i in idx if found[i]]
                if len(idx) < 2:
                    continue
                is_graph[idx[0]] = is_graph[idx[-1]] = 1
                if gidx[idx[0]] < 0 or gidx[idx[-1]] < 0:
                    continue  # truncated at the extract edge and end not a junction: skip
            start = idx[0]
            acc = 0.0
            pending = []
            cls_name = ROUTABLE[way_cls[w]]
            for k in range(1, len(idx)):
                p, q = idx[k - 1], idx[k]
                acc += hav_km(lat[p], lon[p], lat[q], lon[q])
                if gidx[q] >= 0:
                    e = len(eu)
                    eu.append(gidx[start])
                    ev.append(gidx[q])
                    elen.append(acc)
                    ecls.append(way_cls[w])
                    edir.append(way_dir[w])
                    for vi, off in pending:
                        v_edge[vi] = e
                        v_off[vi] = off
                    pending = []
                    start, acc = q, 0.0
                else:
                    pending.append((q, acc))
            wl = sum(hav_km(lat[idx[k - 1]], lon[idx[k - 1]], lat[idx[k]], lon[idx[k]]) for k in range(1, len(idx)))
            cls_km[cls_name] += wl
            if way_dir[w]:
                cls_ow_km[cls_name] += wl
            if not math.isnan(way_ms[w]):
                cls_ms_km[cls_name] += wl
                ms_values[cls_name].append((way_ms[w], wl))
        self.cls_km, self.cls_ow_km, self.cls_ms_km, self.ms_values = cls_km, cls_ow_km, cls_ms_km, ms_values
        # graph-node coordinates and vertex -> graph map for graph vertices
        self.glat = array("d", bytes(8 * g))
        self.glon = array("d", bytes(8 * g))
        for i in range(n):
            if gidx[i] >= 0:
                self.glat[gidx[i]] = lat[i]
                self.glon[gidx[i]] = lon[i]
        self.eu, self.ev, self.elen, self.ecls, self.edir = eu, ev, elen, ecls, edir
        self.vlat, self.vlon, self.vfound, self.gidx, self.v_edge, self.v_off = lat, lon, found, gidx, v_edge, v_off
        # forward CSR
        deg = array("l", bytes(4 * (g + 1))) if array("l").itemsize == 4 else array("l", bytes(8 * (g + 1)))
        for e in range(len(eu)):
            if edir[e] >= 0:
                deg[eu[e] + 1] += 1
            if edir[e] <= 0:
                deg[ev[e] + 1] += 1
        for i in range(g):
            deg[i + 1] += deg[i]
        self.adj_off = deg
        self.adj_to = array("l", bytes(deg[g] * array("l").itemsize))
        self.adj_w = array("d", bytes(8 * deg[g]))
        fill = array("l", deg[:g])
        for e in range(len(eu)):
            if edir[e] >= 0:
                k = fill[eu[e]]
                self.adj_to[k], self.adj_w[k] = ev[e], elen[e]
                fill[eu[e]] += 1
            if edir[e] <= 0:
                k = fill[ev[e]]
                self.adj_to[k], self.adj_w[k] = eu[e], elen[e]
                fill[ev[e]] += 1
        # weakly connected components (union-find)
        parent = array("l", range(g))

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for e in range(len(eu)):
            a_, b_ = find(eu[e]), find(ev[e])
            if a_ != b_:
                parent[a_] = b_
        comp = Counter(find(i) for i in range(g))
        big, big_n = comp.most_common(1)[0]
        self.in_big = bytearray(g)
        for i in range(g):
            if find(i) == big:
                self.in_big[i] = 1
        self.components = len(comp)
        self.big_share = big_n / g
        # snap index over vertices that are on an edge of the largest component
        self.cell = 0.01
        self.grid: dict[tuple[int, int], list[int]] = defaultdict(list)
        for i in range(n):
            if not found[i]:
                continue
            if gidx[i] >= 0:
                if not self.in_big[gidx[i]]:
                    continue
            else:
                e = v_edge[i]
                if e < 0 or not self.in_big[eu[e]]:
                    continue
            self.grid[(int(lat[i] / self.cell), int(lon[i] / self.cell))].append(i)
        self.n_vertices = n
        self.n_edges = len(eu)

    def snap(self, la: float, lo: float, max_km: float = SNAP_MAX_KM) -> tuple[int | None, float | None]:
        ci, cj = int(la / self.cell), int(lo / self.cell)
        best, bd = None, None
        r = int(max_km / (111.0 * self.cell)) + 2
        for ring in range(r + 1):
            for di in range(-ring, ring + 1):
                for dj in range(-ring, ring + 1):
                    if max(abs(di), abs(dj)) != ring:
                        continue
                    for v in self.grid.get((ci + di, cj + dj), ()):
                        d = hav_km(la, lo, self.vlat[v], self.vlon[v])
                        if bd is None or d < bd:
                            best, bd = v, d
            if bd is not None and bd < (ring - 1) * 111.0 * self.cell * math.cos(math.radians(la)):
                break
        if bd is None or bd > max_km:
            return None, bd
        return best, bd

    def seeds(self, v: int, outgoing: bool) -> list[tuple[int, float]]:
        """Graph nodes reachable from (outgoing) or reaching (not outgoing) vertex v, with cost."""
        g = self.gidx[v]
        if g >= 0:
            return [(g, 0.0)]
        e = self.v_edge[v]
        a = self.v_off[v]
        L = self.elen[e]
        d = self.edir[e]
        out = []
        if outgoing:
            if d >= 0:
                out.append((self.ev[e], L - a))
            if d <= 0:
                out.append((self.eu[e], a))
        else:
            if d >= 0:
                out.append((self.eu[e], a))
            if d <= 0:
                out.append((self.ev[e], L - a))
        return out

    def dijkstra(self, seeds: list[tuple[int, float]], bound: float) -> dict[int, float]:
        dist: dict[int, float] = {}
        heap = [(c, s) for s, c in seeds]
        heapq.heapify(heap)
        off, to, wt = self.adj_off, self.adj_to, self.adj_w
        while heap:
            d, u = heapq.heappop(heap)
            if u in dist:
                continue
            if d > bound:
                break
            dist[u] = d
            for k in range(off[u], off[u + 1]):
                v = to[k]
                if v not in dist:
                    heapq.heappush(heap, (d + wt[k], v))
        return dist

    def route_to(self, dist: dict[int, float], ov: int, tv: int) -> float | None:
        best = None
        if self.gidx[ov] < 0 and self.gidx[tv] < 0 and self.v_edge[ov] == self.v_edge[tv]:
            e = self.v_edge[ov]
            delta = self.v_off[tv] - self.v_off[ov]
            if (delta >= 0 and self.edir[e] >= 0) or (delta <= 0 and self.edir[e] <= 0):
                best = abs(delta)
        for g, c in self.seeds(tv, outgoing=False):
            if g in dist:
                x = dist[g] + c
                best = x if best is None or x < best else best
        return best


# ---------------------------------------------------------------- inputs
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_bundle() -> dict:
    return json.loads(BUNDLE.read_text(encoding="utf-8"))


def rows(table: dict) -> list[dict]:
    return [dict(zip(table["columns"], r)) for r in table["rows"]]


def sample_settlements(setts: list[dict], places: list[str], per_unit: int) -> list[int]:
    """Fixed stratified sample: every city and town, plus per_unit random others per unit."""
    rng = random.Random(SEED)
    by_unit = defaultdict(list)
    chosen = []
    for i, s in enumerate(setts):
        p = places[s["place"]] if isinstance(s["place"], int) else s["place"]
        if p in ("city", "town"):
            chosen.append(i)
        else:
            by_unit[s["unit"]].append(i)
    for u in sorted(by_unit, key=str):
        ids = by_unit[u]
        chosen.extend(rng.sample(ids, min(per_unit, len(ids))))
    return sorted(set(chosen))


def quant(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    k = (len(s) - 1) * q
    f = math.floor(k)
    c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


# ---------------------------------------------------------------- one-way pairing on engine corridors
def bearing(a: tuple[float, float], b: tuple[float, float]) -> float:
    y = math.sin(math.radians(b[1] - a[1])) * math.cos(math.radians(b[0]))
    x = math.cos(math.radians(a[0])) * math.sin(math.radians(b[0])) - math.sin(math.radians(a[0])) * math.cos(
        math.radians(b[0])) * math.cos(math.radians(b[1] - a[1]))
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def oneway_pairing(pair_m: float = 100.0) -> dict:
    """Share of one-way NH/SH 1 km pieces that have an opposite-direction one-way piece nearby."""
    from evinfra.prediction import gaps as GAPS
    cfg = json.loads((ROOT / "configs" / "prediction_engine.json").read_text(encoding="utf-8"))
    roads = json.loads(ROADS.read_text(encoding="utf-8"))["features"]
    norms = cfg["norms"]
    pieces = []
    for f in roads:
        p = f["properties"]
        if p.get("@outside_admin_boundary") or str(p.get("highway", "")).endswith("_link"):
            continue
        key = GAPS.corridor_key(p.get("ref"), norms["road_ref_pattern"])
        if key is None:
            continue
        ow = p.get("oneway")
        for a, b, length, mid in GAPS.walk_pieces(f["geometry"]["coordinates"], 0.2):
            if ow == "-1":
                a, b = b, a
            pieces.append({"key": key, "ow": ow in ("yes", "-1"), "mid": mid, "brg": bearing(a, b), "len": length,
                           "hw": p.get("highway")})
    idx = defaultdict(list)
    for i, s in enumerate(pieces):
        if s["ow"]:
            idx[(int(s["mid"][0] / 0.005), int(s["mid"][1] / 0.005))].append(i)
    paired_km = single_km = two_way_km = 0.0
    by_hw = defaultdict(Counter)
    for i, s in enumerate(pieces):
        if not s["ow"]:
            two_way_km += s["len"]
            by_hw[s["hw"]]["two_way_km"] += s["len"]
            continue
        ci, cj = int(s["mid"][0] / 0.005), int(s["mid"][1] / 0.005)
        hit = False
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for j in idx.get((ci + di, cj + dj), ()):
                    if j == i:
                        continue
                    t = pieces[j]
                    diff = abs((s["brg"] - t["brg"] + 180) % 360 - 180)
                    if diff > 135 and hav_km(*s["mid"], *t["mid"]) * 1000 <= pair_m:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break
        if hit:
            paired_km += s["len"]
            by_hw[s["hw"]]["oneway_paired_km"] += s["len"]
        else:
            single_km += s["len"]
            by_hw[s["hw"]]["oneway_single_km"] += s["len"]
    ow_km = paired_km + single_km
    old_centreline = two_way_km + 0.5 * ow_km
    new_centreline = two_way_km + 0.5 * paired_km + single_km
    return {
        "pair_distance_m": pair_m, "piece_km": 0.2,
        "two_way_km": round(two_way_km, 1), "oneway_km": round(ow_km, 1),
        "oneway_paired_km": round(paired_km, 1), "oneway_single_km": round(single_km, 1),
        "oneway_paired_share": round(paired_km / ow_km, 4) if ow_km else None,
        "centreline_km_half_all_oneway": round(old_centreline, 1),
        "centreline_km_half_paired_only": round(new_centreline, 1),
        "by_highway_class": {k: {kk: round(vv, 1) for kk, vv in v.items()} for k, v in sorted(by_hw.items())},
        "method": "A one-way piece is 'paired' when a one-way piece of any NH/SH corridor with opposite bearing (difference > 135 deg) has its midpoint within pair_distance_m (dual carriageway mapped as two ways). Unpaired one-way pieces are single one-way sections (e.g. one-way urban streets, ramps tagged as main road, or a carriageway whose partner is unmapped or carries another ref).",
    }


# ---------------------------------------------------------------- build
def build(per_unit: int = PER_UNIT, log=print) -> tuple[dict[str, bytes], dict]:
    b = load_bundle()
    setts = rows(b["settlements"])
    places = b["settlements"]["places"]
    sites = rows(b["sites"])
    # engine access supply: all public listings (restricted excluded), as in gaps access shares
    site_pts = [(s["lat"], s["lon"]) for s in sites if s["access"] != "restricted"]
    log(f"settlements {len(setts)}, sites {len(site_pts)}")
    log("building graph from S21 ...")
    G = Graph()
    log(f"vertices {G.n_vertices}, graph nodes {G.n_graph}, edges {G.n_edges}, components {G.components}, largest {G.big_share:.4f}")
    # snap sites
    site_snap = []
    for la, lo in site_pts:
        v, d = G.snap(la, lo)
        site_snap.append((v, d))
    site_grid = defaultdict(list)
    for k, (la, lo) in enumerate(site_pts):
        site_grid[(int(la / 0.1), int(lo / 0.1))].append(k)

    def sites_within(la: float, lo: float, r_km: float) -> list[tuple[int, float]]:
        out = []
        rr = int(r_km / 11.0) + 1
        ci, cj = int(la / 0.1), int(lo / 0.1)
        for di in range(-rr, rr + 1):
            for dj in range(-rr, rr + 1):
                for k in site_grid.get((ci + di, cj + dj), ()):
                    d = hav_km(la, lo, *site_pts[k])
                    if d <= r_km:
                        out.append((k, d))
        return out

    sample = sample_settlements(setts, places, per_unit)
    log(f"sample {len(sample)} settlements")
    out_rows = []
    for n_done, i in enumerate(sample, 1):
        s = setts[i]
        place = places[s["place"]] if isinstance(s["place"], int) else s["place"]
        near = sites_within(s["lat"], s["lon"], BOUND_KM)
        row = {"settlement_index": i, "name": s["name"], "place": place, "unit": s["unit"],
               "lat": s["lat"], "lon": s["lon"], "snap_km": None,
               "straight_nearest_km": None, "estimate_x1_3_km": None, "routed_nearest_km": None,
               "routed_to_straight_nearest_km": None, "ratio_routed_nearest": None,
               "ratio_same_site": None, "routed_site_differs": None, "status": ""}
        if not near:
            row["status"] = "no site within 60 km straight line"
            out_rows.append(row)
            continue
        k0, d0 = min(near, key=lambda x: x[1])
        row["straight_nearest_km"] = round(d0, 4)
        row["estimate_x1_3_km"] = round(d0 * OLD_FACTOR, 4)
        ov, osd = G.snap(s["lat"], s["lon"])
        row["snap_km"] = round(osd, 4) if osd is not None else None
        if ov is None:
            row["status"] = "routing unavailable: no routable way within 1 km"
            out_rows.append(row)
            continue
        dist = G.dijkstra(G.seeds(ov, outgoing=True), BOUND_KM)
        best, best_k, same = None, None, None
        for k, dk in near:
            tv, tsd = site_snap[k]
            if tv is None:
                continue
            r = G.route_to(dist, ov, tv)
            if r is None:
                continue
            r += osd + tsd  # access legs from the point to the network, straight line
            if k == k0:
                same = r
            if best is None or r < best:
                best, best_k = r, k
        if best is None:
            row["status"] = "no site reached within 60 km on the network"
        else:
            row["routed_nearest_km"] = round(best, 4)
            row["ratio_routed_nearest"] = round(best / d0, 4) if d0 > 0.05 else None
            row["routed_site_differs"] = int(best_k != k0)
            row["status"] = "routed"
        if same is not None:
            row["routed_to_straight_nearest_km"] = round(same, 4)
            row["ratio_same_site"] = round(same / d0, 4) if d0 > 0.05 else None
        out_rows.append(row)
        if n_done % 100 == 0:
            log(f"  {n_done}/{len(sample)}")

    # ---- summary statistics
    routed = [r for r in out_rows if r["status"] == "routed" and r["ratio_routed_nearest"] is not None]
    ratios = [r["ratio_routed_nearest"] for r in routed]
    bands = [(0.05, 2), (2, 5), (5, 10), (10, 20), (20, 60)]
    by_band = {}
    for lo_, hi_ in bands:
        xs = [r["ratio_routed_nearest"] for r in routed if lo_ < r["straight_nearest_km"] <= hi_]
        by_band[f"{lo_}-{hi_} km"] = {"n": len(xs), "median": rnd(quant(xs, 0.5)), "p25": rnd(quant(xs, 0.25)),
                                     "p75": rnd(quant(xs, 0.75)), "p90": rnd(quant(xs, 0.9))}
    by_place = {}
    for p in sorted({r["place"] for r in routed}):
        xs = [r["ratio_routed_nearest"] for r in routed if r["place"] == p]
        by_place[p] = {"n": len(xs), "median": rnd(quant(xs, 0.5)), "p25": rnd(quant(xs, 0.25)), "p75": rnd(quant(xs, 0.75))}
    # threshold classification agreement (5/10/20 km), x1.3 vs routed
    thr = {}
    for t in (5, 10, 20):
        agree = sum(1 for r in routed if (r["estimate_x1_3_km"] <= t) == (r["routed_nearest_km"] <= t))
        under = sum(1 for r in routed if r["estimate_x1_3_km"] <= t < r["routed_nearest_km"])
        over = sum(1 for r in routed if r["routed_nearest_km"] <= t < r["estimate_x1_3_km"])
        thr[str(t)] = {"agree_share": rnd(agree / len(routed)) if routed else None,
                       "x1_3_within_but_routed_beyond": under, "x1_3_beyond_but_routed_within": over}
    # access-relevant calibration: ratio over settlements whose straight nearest is in 2-20 km
    core = [r["ratio_routed_nearest"] for r in routed if 2 < r["straight_nearest_km"] <= 20]
    calib = {"value": rnd(quant(core, 0.5), 2), "p25": rnd(quant(core, 0.25), 2), "p75": rnd(quant(core, 0.75), 2),
             "n": len(core), "range_basis": "settlements whose straight-line nearest site is 2-20 km away (the 5/10/20 km access thresholds)"}
    unavailable = Counter(r["status"] for r in out_rows if r["status"] != "routed")

    # ---- road class attributes (posted limits)
    attr_rows = []
    for c in ROUTABLE:
        vals = G.ms_values.get(c, [])
        wsorted = sorted(vals)
        tot = sum(w for _, w in wsorted)
        med = None
        if tot:
            acc = 0.0
            for v, w in wsorted:
                acc += w
                if acc >= tot / 2:
                    med = v
                    break
        st = G.cls_stats.get(c, Counter())
        attr_rows.append({"highway": c, "ways_tagged": st["ways_tagged"], "ways_routable": st["ways_routable"],
                          "routable_km": round(G.cls_km[c], 1), "oneway_km": round(G.cls_ow_km[c], 1),
                          "maxspeed_tagged_km": round(G.cls_ms_km[c], 1),
                          "maxspeed_km_share": round(G.cls_ms_km[c] / G.cls_km[c], 4) if G.cls_km[c] else None,
                          "maxspeed_length_weighted_median_kmh": med})
    pairing = oneway_pairing()

    detour_csv = to_csv(out_rows)
    attr_csv = to_csv(attr_rows)
    summary = {
        "dataset_id": "S56",
        "title": "Road-network evidence for the Karnataka engine: routed vs straight-line distance, road attributes, one-way pairing",
        "inputs_sha256": {PBF.name: sha256(PBF), BUNDLE.name: sha256(BUNDLE), ROADS.name: sha256(ROADS)},
        "source": {"S21": "OpenStreetMap Karnataka extract, openstreetmap.fr, replication state 2026-10-23 (data/raw/S21_*); ODbL 1.0",
                   "sample_universe": "outputs/dynamic/engine_bundle.json settlements and listed public sites (engine baseline)"},
        "network": {"routable_classes": ROUTABLE, "vertices": G.n_vertices, "graph_nodes": G.n_graph,
                    "edges": G.n_edges, "weak_components": G.components, "largest_component_node_share": rnd(G.big_share),
                    "missing_vertex_coordinates": G.missing_vertices,
                    "rules": "access=no/private/military excluded unless motor_vehicle/motorcar/vehicle is yes/designated/destination/permissive; motor_vehicle/motorcar=no excluded; oneway, junction=roundabout and motorway directed; track, path, footway excluded; turn restrictions not applied"},
        "sample": {"seed": SEED, "design": f"every city and town + {per_unit} random other settlements per crosswalk unit",
                   "settlements": len(out_rows), "routed_with_ratio": len(routed), "not_routed": dict(unavailable),
                   "bound_km": BOUND_KM, "snap_max_km": SNAP_MAX_KM},
        "detour_factor_previous": OLD_FACTOR,
        "ratio_routed_nearest_to_straight_nearest": {
            "all": {"n": len(ratios), "median": rnd(quant(ratios, 0.5)), "p10": rnd(quant(ratios, 0.1)),
                    "p25": rnd(quant(ratios, 0.25)), "p75": rnd(quant(ratios, 0.75)), "p90": rnd(quant(ratios, 0.9)),
                    "mean": rnd(sum(ratios) / len(ratios)) if ratios else None},
            "by_straight_distance_band": by_band, "by_place": by_place,
            "routed_site_differs_share": rnd(sum(r["routed_site_differs"] for r in routed) / len(routed)) if routed else None},
        "calibrated_detour_factor": calib,
        "threshold_agreement_x1_3_vs_routed": thr,
        "road_class_attributes": "data/processed/S56_road_class_attributes.csv",
        "posted_limits_note": "OSM maxspeed is a posted limit where mapped; it is not an observed or congested travel speed. No observed speed source was acquired.",
        "oneway_pairing_engine_corridors": pairing,
        "limitations": [
            "OSM completeness varies by district; missing minor roads lengthen routes and unmapped one-way tags shorten them.",
            "Turn restrictions, ferries, tolls and road condition are not modelled; tracks are excluded.",
            "Access legs from a point to the network and from the network to a site are straight lines (snap distance).",
            "The ratio describes routed distance to the network-nearest site over straight-line distance to the straight-nearest site, the quantity the engine estimates with one factor.",
            "Distances are lengths, not travel times; no traffic data are used.",
        ],
    }
    files = {"S56_detour_sample.csv": detour_csv, "S56_road_class_attributes.csv": attr_csv,
             "S56_summary.json": (json.dumps(summary, indent=2, ensure_ascii=False) + "\n").encode("utf-8")}
    return files, summary


def rnd(x: float | None, k: int = 4) -> float | None:
    return None if x is None else round(x, k)


def to_csv(rs: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rs[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rs)
    return buf.getvalue().encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare with existing outputs; write nothing")
    ap.add_argument("--sample", type=int, default=PER_UNIT, help="random settlements per unit (default 20)")
    args = ap.parse_args(argv)
    files, summary = build(args.sample, log=lambda m: print(m, file=sys.stderr, flush=True))
    status = {}
    for name, data in files.items():
        p = OUT / name
        if p.exists():
            same = p.read_bytes() == data
            status[name] = "unchanged" if same else "DIFFERS"
            if not same and not args.check:
                raise SystemExit(f"{p} exists with different content; not overwritten")
        elif args.check:
            status[name] = "missing"
        else:
            p.write_bytes(data)
            status[name] = "written"
    print(json.dumps({"files": status, "calibrated_detour_factor": summary["calibrated_detour_factor"]}, indent=2))
    return 1 if args.check and any(v != "unchanged" for v in status.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
