"""Geospatial primitives (WGS84 / EPSG:4326 input, standard library only).

- haversine distance on a sphere of mean Earth radius 6,371.0088 km (IUGG);
- a fixed equirectangular projection centred on Karnataka for ~1 km grid cells;
- a grid-hash spatial index for radius and nearest-neighbour queries;
- line sampling for corridor chainage;
- Census 2011 district assignment that reuses the project's point-in-polygon code.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from pathlib import Path

from evinfra.analysis import build_district_table as bdt

EARTH_RADIUS_KM = 6371.0088
REF_LAT = 15.0  # projection reference latitude (Karnataka spans ~11.5-18.5 N)
KM_PER_DEG_LAT = math.pi * EARTH_RADIUS_KM / 180.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def valid_wgs84(lat: float, lon: float) -> bool:
    return -90 <= lat <= 90 and -180 <= lon <= 180 and not (math.isnan(lat) or math.isnan(lon))


def in_bbox(lat: float, lon: float, bbox: dict) -> bool:
    return bbox["lat_min"] <= lat <= bbox["lat_max"] and bbox["lon_min"] <= lon <= bbox["lon_max"]


def project(lat: float, lon: float) -> tuple[float, float]:
    """Equirectangular projection to km, true scale at REF_LAT (distortion < 2% in Karnataka)."""
    return (
        math.radians(lon) * EARTH_RADIUS_KM * math.cos(math.radians(REF_LAT)),
        math.radians(lat) * EARTH_RADIUS_KM,
    )


def grid_cell(lat: float, lon: float, cell_km: float = 1.0) -> tuple[int, int]:
    x, y = project(lat, lon)
    return (math.floor(x / cell_km), math.floor(y / cell_km))


def cell_centre(cell: tuple[int, int], cell_km: float = 1.0) -> tuple[float, float]:
    """Return (lat, lon) of a grid cell centre."""
    x = (cell[0] + 0.5) * cell_km
    y = (cell[1] + 0.5) * cell_km
    lat = math.degrees(y / EARTH_RADIUS_KM)
    lon = math.degrees(x / (EARTH_RADIUS_KM * math.cos(math.radians(REF_LAT))))
    return lat, lon


def _xyz(lat: float, lon: float) -> tuple[float, float, float]:
    la, lo = math.radians(lat), math.radians(lon)
    c = math.cos(la)
    return (c * math.cos(lo), c * math.sin(lo), math.sin(la))


def _chord2_for_km(km: float) -> float:
    ang = min(math.pi, km / EARTH_RADIUS_KM)
    ch = 2 * math.sin(ang / 2)
    return ch * ch


class SpatialIndex:
    """Exact radius and nearest-neighbour queries over (lat, lon) points.

    A 3-d k-d tree on unit-sphere coordinates: chord length is monotone in great-circle
    distance, so nearest neighbours and radius membership are exact; reported distances are
    haversine km. Ties are broken by the lower point index, so results are deterministic.
    (``cell_deg`` is accepted for backward compatibility and ignored.)
    """

    def __init__(self, points: Sequence[tuple[float, float]], cell_deg: float | None = None):
        self.points = list(points)
        self.xyz = [_xyz(lat, lon) for lat, lon in self.points]
        self.pt: list[int] = []
        self.axis: list[int] = []
        self.left: list[int] = []
        self.right: list[int] = []
        self.root = self._build(list(range(len(self.points))), 0)

    def _build(self, ids: list[int], depth: int) -> int:
        if not ids:
            return -1
        axis = depth % 3
        ids.sort(key=lambda i: (self.xyz[i][axis], i))
        mid = len(ids) // 2
        node = len(self.pt)
        self.pt.append(ids[mid])
        self.axis.append(axis)
        self.left.append(-1)
        self.right.append(-1)
        self.left[node] = self._build(ids[:mid], depth + 1)
        self.right[node] = self._build(ids[mid + 1 :], depth + 1)
        return node

    def within(self, lat: float, lon: float, radius_km: float) -> list[tuple[int, float]]:
        """All (index, distance_km) within radius, sorted by distance then index."""
        if self.root < 0 or radius_km < 0:
            return []
        q = _xyz(lat, lon)
        r2 = _chord2_for_km(radius_km) * (1 + 1e-12)
        out = []
        stack = [self.root]
        pt, axis, left, right, xyz = self.pt, self.axis, self.left, self.right, self.xyz
        while stack:
            n = stack.pop()
            i = pt[n]
            p = xyz[i]
            dx, dy, dz = p[0] - q[0], p[1] - q[1], p[2] - q[2]
            if dx * dx + dy * dy + dz * dz <= r2:
                plat, plon = self.points[i]
                d = haversine_km(lat, lon, plat, plon)
                if d <= radius_km:
                    out.append((i, d))
            diff = q[axis[n]] - p[axis[n]]
            near, far = (left[n], right[n]) if diff < 0 else (right[n], left[n])
            if near >= 0:
                stack.append(near)
            if far >= 0 and diff * diff <= r2:
                stack.append(far)
        out.sort(key=lambda t: (t[1], t[0]))
        return out

    def nearest(self, lat: float, lon: float, max_km: float = 400.0) -> tuple[int, float] | None:
        """Nearest point (index, km) within max_km, or None. Never returns a point beyond max_km."""
        if self.root < 0 or max_km <= 0:
            return None
        q = _xyz(lat, lon)
        best_d2 = _chord2_for_km(max_km) * (1 + 1e-12)
        best_i = -1
        pt, axis, left, right, xyz = self.pt, self.axis, self.left, self.right, self.xyz
        stack = [self.root]
        while stack:
            n = stack.pop()
            i = pt[n]
            p = xyz[i]
            dx, dy, dz = p[0] - q[0], p[1] - q[1], p[2] - q[2]
            d2 = dx * dx + dy * dy + dz * dz
            if d2 < best_d2 or (d2 == best_d2 and best_i >= 0 and i < best_i):
                best_d2, best_i = d2, i
            diff = q[axis[n]] - p[axis[n]]
            near, far = (left[n], right[n]) if diff < 0 else (right[n], left[n])
            if far >= 0 and diff * diff <= best_d2:
                stack.append(far)
            if near >= 0:
                stack.append(near)
        if best_i < 0:
            return None
        plat, plon = self.points[best_i]
        d = haversine_km(lat, lon, plat, plon)
        if d > max_km:
            return None
        return best_i, d


def line_length_km(coords: Sequence[Sequence[float]]) -> float:
    return sum(
        haversine_km(coords[i][1], coords[i][0], coords[i + 1][1], coords[i + 1][0])
        for i in range(len(coords) - 1)
    )


def sample_line(coords: Sequence[Sequence[float]], step_km: float) -> list[tuple[float, float, float]]:
    """Split a GeoJSON LineString ([lon, lat] pairs) into pieces of at most step_km.

    Returns (lat, lon, piece_length_km) at each piece midpoint. Piece lengths sum to the
    line length, so sampled lengths reproduce the OSM way length.
    """
    out = []
    for i in range(len(coords) - 1):
        lon1, lat1 = coords[i][0], coords[i][1]
        lon2, lat2 = coords[i + 1][0], coords[i + 1][1]
        seg = haversine_km(lat1, lon1, lat2, lon2)
        if seg == 0:
            continue
        n = max(1, math.ceil(seg / step_km))
        for k in range(n):
            t = (k + 0.5) / n
            out.append((lat1 + (lat2 - lat1) * t, lon1 + (lon2 - lon1) * t, seg / n))
    return out


class DistrictLocator:
    """Census 2011 district polygons for Karnataka (30), via the project's existing reader."""

    def __init__(self, zip_path: Path, state_code: str = "29"):
        self.polygons = bdt.read_boundaries(zip_path, state_code)
        self.names = {p["census_code"]: p["name"] for p in self.polygons}

    def locate(self, lat: float, lon: float) -> str | None:
        return bdt.assign_points([(lon, lat)], self.polygons)[0]

    def locate_many(self, points: Iterable[tuple[float, float]]) -> list[str | None]:
        return bdt.assign_points([(lon, lat) for lat, lon in points], self.polygons)


class PolygonLayer:
    """GeoJSON (Multi)Polygon features with bbox pre-filter; locate() returns the first containing feature's key.
    Overlapping features (none expected in the S68 layers) resolve to the first in file order."""

    def __init__(self, features: Iterable[dict], key: str):
        self.items = []
        for f in features:
            g = f.get("geometry")
            if not g:
                continue
            for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
                rings = [[(x, y) for x, y, *_ in ring] for ring in poly]
                xs = [x for x, _ in rings[0]]
                ys = [y for _, y in rings[0]]
                self.items.append((min(xs), min(ys), max(xs), max(ys), rings, f["properties"].get(key), f["properties"]))

    def locate(self, lat: float, lon: float) -> dict | None:
        for x0, y0, x1, y1, rings, _, props in self.items:
            if x0 <= lon <= x1 and y0 <= lat <= y1 and bdt.point_in_rings(lon, lat, rings):
                return props
        return None
