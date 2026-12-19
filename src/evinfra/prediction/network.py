"""Road-network travel time to the nearest compatible charger (Design doc section 5 'population within a
road travel-time threshold'; reported separately from distance-based spacing compliance).

The graph is the S23 major-road layer (tertiary and above) reduced to junctions: a vertex becomes a
node when it is a way endpoint or is shared by two or more ways; each edge carries the polyline
length between consecutive nodes and a free-flow speed by highway class (assumption). Edges are
undirected (one-way restrictions ignored). Minor roads are absent, so a settlement or site joins the
network at its nearest node by straight line x detour factor at the off-network speed.
Multi-source Dijkstra from all compatible sites gives each node its travel time to the nearest site.
"""

from __future__ import annotations

import heapq
import itertools
import math
from collections import Counter
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import geo


def _key(c) -> tuple[int, int]:
    return (round(c[0] * 1e6), round(c[1] * 1e6))


def build_graph(roads: list[dict], speeds: dict) -> dict[str, Any]:
    uses = Counter()
    for f in roads:
        coords = f["geometry"]["coordinates"]
        for k in {_key(c) for c in coords}:
            uses[k] += 1
    node_id: dict[tuple[int, int], int] = {}
    pts: list[tuple[float, float]] = []
    adj: list[list[tuple[int, float]]] = []

    def nid(c) -> int:
        k = _key(c)
        i = node_id.get(k)
        if i is None:
            i = len(pts)
            node_id[k] = i
            pts.append((c[1], c[0]))
            adj.append([])
        return i

    edges = 0
    for f in roads:
        hw = str(f["properties"].get("highway", ""))
        sp = speeds["link"] if hw.endswith("_link") else speeds.get(hw)
        if not sp:
            continue
        coords = f["geometry"]["coordinates"]
        if len(coords) < 2:
            continue
        start = nid(coords[0])
        acc = 0.0
        for a, b in itertools.pairwise(coords):
            acc += geo.haversine_km(a[1], a[0], b[1], b[0])
            if uses[_key(b)] >= 2 or b is coords[-1]:
                end = nid(b)
                if end != start:
                    w = acc / sp * 60.0
                    adj[start].append((end, w))
                    adj[end].append((start, w))
                    edges += 1
                start, acc = end, 0.0
    return {"pts": pts, "adj": adj, "edges": edges}


def travel_minutes(graph: dict, sources: list[tuple[float, float]], targets: list[tuple[float, float]],
                   detour: float, off_speed: float) -> list[float | None]:
    """Minutes from each target to its nearest source over the network (None if unreachable)."""
    pts, adj = graph["pts"], graph["adj"]
    if not pts or not sources:
        return [None] * len(targets)
    idx = geo.SpatialIndex(pts)
    dist = [math.inf] * len(pts)
    heap = []
    for lat, lon in sources:
        hit = idx.nearest(lat, lon, max_km=50)
        if hit is None:
            continue
        t = hit[1] * detour / off_speed * 60.0
        if t < dist[hit[0]]:
            dist[hit[0]] = t
            heapq.heappush(heap, (t, hit[0]))
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(heap, (nd, v))
    out = []
    src_idx = geo.SpatialIndex(sources)
    for lat, lon in targets:
        # direct off-network leg to a source can be shorter than going through the network
        direct = src_idx.nearest(lat, lon, max_km=50)
        best = direct[1] * detour / off_speed * 60.0 if direct else math.inf
        hit = idx.nearest(lat, lon, max_km=50)
        if hit is not None and dist[hit[0]] < math.inf:
            best = min(best, hit[1] * detour / off_speed * 60.0 + dist[hit[0]])
        out.append(None if best == math.inf else best)
    return out


def accessibility(graph: dict, sites: list[dict], pts: list[dict], cfg: dict, names: dict) -> dict[str, Any]:
    tt = cfg["access"]["travel_time"]
    f = cfg["access"]["detour_factor"]["value"]
    mins = travel_minutes(graph, [(s["lat"], s["lon"]) for s in sites], [(p["lat"], p["lon"]) for p in pts],
                          f, tt["speeds_kmh"]["off_network"])
    wsum = sum(p["place_weight"] for p in pts)
    has_pop = all(p["population"] is not None for p in pts)
    psum = sum(p["population"] for p in pts) if has_pop else 0.0
    shares = {}
    for t in tt["thresholds_min"]:
        beyond = [i for i, m in enumerate(mins) if m is None or m > t]
        shares[str(t)] = {"settlements_beyond": len(beyond), "share_beyond": C.rnd(len(beyond) / len(pts), 4),
                          "place_weighted_share_beyond": C.rnd(sum(pts[i]["place_weight"] for i in beyond) / wsum, 4)}
        if has_pop and psum > 0:
            pb = sum(pts[i]["population"] for i in beyond)
            shares[str(t)].update({"population_beyond": C.rnd(pb, 0), "population_share_beyond": C.rnd(pb / psum, 4)})
    by_district = {}
    for code in sorted({p["census_code"] for p in pts if p["census_code"]}):
        ids = [i for i, p in enumerate(pts) if p["census_code"] == code]
        by_district[code] = {"district": names.get(code), "settlements": len(ids),
                             "share_beyond_30min": C.rnd(sum(1 for i in ids if mins[i] is None or mins[i] > 30) / len(ids), 4),
                             "median_minutes": C.rnd(C.quantile([m if m is not None else 999.0 for m in (mins[i] for i in ids)], 0.5), 1)}
    return {
        "method": __doc__.strip().split("\n\n")[1].replace("\n", " "),
        "graph": {"nodes": len(graph["pts"]), "edges": graph["edges"]},
        "speeds_kmh": tt["speeds_kmh"], "basis": tt["basis"], "source": tt["source"],
        "supply_definition": "car_capable public sites",
        "thresholds_min": shares,
        "unreachable_settlements": sum(1 for m in mins if m is None),
        "by_district": by_district,
        "status": C.MODELLED,
        "label": "Modelled free-flow travel time on major roads; not observed travel times and not a spacing-compliance measure.",
        "_minutes": mins,
    }
