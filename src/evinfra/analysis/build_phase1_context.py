"""Phase 1 context layers (S69): public premises, per-location land/grid/activity evidence, GHSL urban classes and
built-up intensity, and district economy, prepared for the engine.

Inputs (read only, never changed):
  data/acquisition/phase1_2026-12-10/  completed K-GIS layers (manifest.json, features == server count), GHSL tiles
                                       R7_C26/R8_C26 (size-checked against the JRC server), DES Economic Survey 2025-26
  data/raw/S67_kgis_transport_depots_2026-12-09.geojson, data/processed/S23_* (candidate premises), S37 2 km grid
Outputs (new files; never overwritten when different; --check compares):
  data/processed/S69_kgis_public_candidates.csv  K-GIS transport and public premises usable as candidate sites
  data/processed/S69_point_context.csv           evidence at every possible candidate location (S23 premises + S69)
  data/processed/S69_ghsl_urban_cells.csv        engine 1 km cells whose centre is GHSL SMOD 2020 urban (class >= 21)
  data/processed/S69_ghsl_nres_grid2km.csv       GHSL non-residential built-up m2 per S37 2 km cell, 2010 and 2020
  data/processed/S69_district_economy.csv        Economic Survey 2025-26 Table 1.9 (GDDP shares, PCI) and 8.7 (MSME)
  data/processed/S69_summary.json                provenance, counts, checks, limitations

    PYTHONPATH=src python -m evinfra.analysis.build_phase1_context [--check]

Memory: GHSL tiles are read in 1,000-row strips; K-GIS pages are streamed one at a time.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import subprocess
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from evinfra.analysis.build_district_table import point_in_rings
from evinfra.prediction import geo

ROOT = Path(__file__).resolve().parents[3]
ACQ = ROOT / "data" / "acquisition" / "phase1_2026-12-10"
OUT = ROOT / "data" / "processed"
BBOX = (74.0, 11.5, 78.7, 18.5)
A_MOLL = 6378137.0  # ESRI:54009 World Mollweide on the WGS84 semi-major axis (GHSL tile origin +-18,041,000 m)
GHSL_TILES = ("R7_C26", "R8_C26")
NRES_RADIUS_M = 500
CONTEXT_SEARCH_M = 2000  # nearest-feature searches stop here (blank beyond)
SMOD_URBAN_MIN = 21  # DEGURBA level 2: 21 suburban/peri-urban, 22 semi-dense, 23 dense urban cluster, 30 urban centre
CANDIDATE_AMENITIES = ("bus_station", "townhall", "public_building", "courthouse", "police", "fire_station", "post_office")

# K-GIS premises usable as candidate sites. kind -> (category, basis); category is modelled, the nodal agency decides
KINDS = {
    "stu_bus_terminal": ("B", "STU bus terminal (K-GIS); S34 Category B (state transport undertaking); verify ownership and access"),
    "stu_depot": ("B", "STU depot or workshop (K-GIS); S34 Category B (state transport undertaking); depot charging access may be restricted; verify"),
    "stu_vacant_land": ("B", "KSRTC vacant land parcel (K-GIS); ownership is not legal availability; verify"),
    "truck_terminal": ("B", "D. Devaraj Urs Truck Terminal (state government company, K-GIS); Category B as a government-controlled location; verify"),
    "railway_station": ("B", "railway station (K-GIS); government/PSU-controlled location (S34 Category B); Railways' consent required"),
    "metro_station": ("B", "Namma Metro station (K-GIS; phase label only, operational status not verified); BMRCL consent required"),
}


# ---------------------------------------------------------------------- helpers
def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def layer(rel: str):
    """Yield features page by page from a completed acquisition layer; returns via the 'info' dict."""
    d = ACQ / rel
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if not man.get("complete") or man.get("features_downloaded") != man.get("server_count"):
        raise SystemExit(f"{rel}: acquisition incomplete; not used")
    return d, man


def pages(d: Path):
    for p in sorted(d.glob("page_*.geojson")):
        b = p.read_bytes()
        yield p, b, json.loads(b)["features"]


def provenance(d: Path, man: dict, hashes: dict) -> dict:
    return {"service_url": man["service_url"], "retrieved_at": man["retrieved_at"], "server_count": man["server_count"],
            "terms": man.get("terms"), "pages": len(hashes), "pages_sha256_digest": sha("".join(sorted(hashes.values())).encode())}


def read_all(rel: str):
    d, man = layer(rel)
    feats, hashes = [], {}
    for p, b, fs in pages(d):
        hashes[p.name] = sha(b)
        feats += fs
    if len(feats) != man["features_downloaded"]:
        raise SystemExit(f"{rel}: {len(feats)} on disk vs manifest {man['features_downloaded']}")
    return feats, provenance(d, man, hashes)


def key(lat: float, lon: float) -> str:
    return f"{lat:.7f},{lon:.7f}"


def metres(lat1, lon1, lat2, lon2) -> float:
    k = math.cos(math.radians((lat1 + lat2) / 2))
    return 6371008.8 * math.hypot(math.radians(lon2 - lon1) * k, math.radians(lat2 - lat1))


def seg_dist_m(lat, lon, a, b) -> float:
    """Point to segment distance in metres (local equirectangular)."""
    k = math.cos(math.radians(lat)) * 111320.0
    ax, ay = (a[0] - lon) * k, (a[1] - lat) * 110574.0
    bx, by = (b[0] - lon) * k, (b[1] - lat) * 110574.0
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / L))
    return math.hypot(ax + t * dx, ay + t * dy)


def csv_bytes(cols, rows) -> bytes:
    s = io.StringIO()
    w = csv.writer(s, lineterminator="\n")
    w.writerow(cols)
    w.writerows([["" if v is None else v for v in r] for r in rows])
    return s.getvalue().encode("utf-8")


class Buckets:
    """Points bucketed on a 0.01-degree grid (about 1.1 km)."""

    def __init__(self, pts):
        self.pts, self.b = pts, defaultdict(list)
        for i, (lat, lon) in enumerate(pts):
            self.b[(int(math.floor(lon * 100)), int(math.floor(lat * 100)))].append(i)

    def in_box(self, x0, y0, x1, y1):
        for bx in range(int(math.floor(x0 * 100)), int(math.floor(x1 * 100)) + 1):
            for by in range(int(math.floor(y0 * 100)), int(math.floor(y1 * 100)) + 1):
                yield from self.b.get((bx, by), ())


def nearest_points(pts, targets, max_m, payload):
    """For each point the nearest target within max_m: (metres, payload(target index)) or None."""
    idx = geo.SpatialIndex([(t[0], t[1]) for t in targets])
    out = []
    for lat, lon in pts:
        h = idx.nearest(lat, lon, max_km=max_m / 1000)
        out.append((round(h[1] * 1000), payload(h[0])) if h else None)
    return out


# ---------------------------------------------------------------------- GHSL (Mollweide)
def moll(lon: float, lat: float) -> tuple[float, float]:
    phi, lam = math.radians(lat), math.radians(lon)
    t = phi
    for _ in range(30):
        d = (2 * t + math.sin(2 * t) - math.pi * math.sin(phi)) / (2 + 2 * math.cos(2 * t))
        t -= d
        if abs(d) < 1e-12:
            break
    return 2 * math.sqrt(2) / math.pi * A_MOLL * lam * math.cos(t), math.sqrt(2) * A_MOLL * math.sin(t)


def inv_moll(x: float, y: float) -> tuple[float, float]:
    t = math.asin(max(-1.0, min(1.0, y / (math.sqrt(2) * A_MOLL))))
    lat = math.asin((2 * t + math.sin(2 * t)) / math.pi)
    lon = math.pi * x / (2 * math.sqrt(2) * A_MOLL * math.cos(t))
    return math.degrees(lat), math.degrees(lon)


class Tile:
    def __init__(self, zpath: Path):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        z = zipfile.ZipFile(zpath)
        name = next(n for n in z.namelist() if n.endswith(".tif"))
        self.im = Image.open(io.BytesIO(z.read(name)))
        tp, ps = self.im.tag_v2[33922], self.im.tag_v2[33550]
        self.x0, self.y0, self.res = tp[3], tp[4], ps[0]
        self.w, self.h = self.im.size
        nd = self.im.tag_v2.get(42113)  # GDAL_NODATA is stored as text (e.g. "65535")
        self.nodata = None if nd in (None, "") else int(float(nd))
        self.px = None


    def load(self):
        if self.px is None:
            self.px = self.im.load()
        return self.px


def tiles(product_glob: str) -> list[Tile]:
    out = []
    for t in GHSL_TILES:
        hits = sorted(ACQ.glob(f"*/ghsl/{product_glob}_{t}.zip"))
        if len(hits) != 1:
            raise SystemExit(f"GHSL tile {product_glob}_{t}: {len(hits)} files")
        out.append(Tile(hits[0]))
    return out


def tile_value_sum(tl: list[Tile], lat: float, lon: float, radius_m: float):
    """Sum of pixel values whose centre lies within radius_m of the point (nodata counted as 0); None off tile."""
    x, y = moll(lon, lat)
    for t in tl:
        r, c = int((t.y0 - y) // t.res), int((x - t.x0) // t.res)
        if 0 <= r < t.h and 0 <= c < t.w:
            px, n, s = t.load(), int(math.ceil(radius_m / t.res)), 0
            for dr in range(-n, n + 1):
                for dc in range(-n, n + 1):
                    rr, cc = r + dr, c + dc
                    if not (0 <= rr < t.h and 0 <= cc < t.w):
                        continue
                    cx, cy = t.x0 + (cc + 0.5) * t.res, t.y0 - (rr + 0.5) * t.res
                    if (cx - x) ** 2 + (cy - y) ** 2 <= radius_m ** 2:
                        v = px[cc, rr]
                        s += 0 if v == t.nodata else v
            return s
    return None


def tile_value(tl: list[Tile], lat: float, lon: float):
    x, y = moll(lon, lat)
    for t in tl:
        r, c = int((t.y0 - y) // t.res), int((x - t.x0) // t.res)
        if 0 <= r < t.h and 0 <= c < t.w:
            v = t.load()[c, r]
            return None if v == t.nodata else v
    return None


def block_sums(tl: list[Tile], block: int = 10):
    """(lat, lon) of each block centre -> sum of pixel values, for blocks whose centre is in the Karnataka bbox.
    Read in strips of `block` rows to keep memory low."""
    out = {}
    for t in tl:
        for r0 in range(0, t.h - t.h % block, block):
            yc = t.y0 - (r0 + block / 2) * t.res
            strip = None
            for c0 in range(0, t.w - t.w % block, block):
                xc = t.x0 + (c0 + block / 2) * t.res
                lat, lon = inv_moll(xc, yc)
                if not (BBOX[0] - 0.1 <= lon <= BBOX[2] + 0.1 and BBOX[1] - 0.1 <= lat <= BBOX[3] + 0.1):
                    continue
                if strip is None:
                    strip = t.im.crop((0, r0, t.w, r0 + block)).convert("I")
                    data = strip.load()
                s = 0
                for dr in range(block):
                    for dc in range(block):
                        v = data[c0 + dc, dr]
                        s += 0 if v == t.nodata else v
                if s:
                    out[(lat, lon)] = s
    return out


# ---------------------------------------------------------------------- economic survey
DISTRICT_ALIASES = {  # Economic Survey 2025-26 spelling -> S09 LGD name
    "bagalkote": "Bagalkote", "bagalkot": "Bagalkote", "bangalore urban": "Bengaluru Urban", "bengaluru (urban)": "Bengaluru Urban",
    "bangalore rural": "Bengaluru Rural", "bengaluru (rural)": "Bengaluru Rural", "belagavi": "Belagavi", "ballari": "Ballari",
    "bidar": "Bidar", "vijayapura": "Vijayapura", "chamarajanagar": "Chamarajanagara", "chamarajnagar": "Chamarajanagara",
    "chikkaballapur": "Chikkaballapura", "chikballapur": "Chikkaballapura", "chikkamagaluru": "Chikkamagaluru",
    "chitradurga": "Chitradurga", "dakshina kannada": "Dakshina Kannada", "dakshin kannada": "Dakshina Kannada",
    "davanagere": "Davangere", "davangere": "Davangere", "dharwad": "Dharwad", "gadag": "Gadag", "kalaburagi": "Kalaburagi",
    "hassan": "Hassan", "haveri": "Haveri", "kodagu": "Kodagu", "kolar": "Kolar", "koppal": "Koppal", "mandya": "Mandya",
    "mysuru": "Mysuru", "raichur": "Raichur", "bangalore south": "Bengaluru South", "bengaluru south": "Bengaluru South",
    "shivamogga": "Shivamogga", "tumakuru": "Tumakuru", "udupi": "Udupi", "uttara kannada": "Uttara Kannada",
    "uttar kannada": "Uttara Kannada", "vijayanagar": "Vijayanagar", "yadagiri": "Yadgir", "yadgir": "Yadgir",
}


def economy(s09: list[dict]) -> tuple[list[list], dict]:
    pdfs = sorted(ACQ.glob("C_economic_activity/documents/DES_Karnataka_Economic_Survey_2025-26_English.pdf"))
    if not pdfs:
        raise SystemExit("Economic Survey PDF not found")
    txt = subprocess.run(["pdftotext", "-layout", str(pdfs[0]), "-"], capture_output=True, check=True).stdout.decode("utf-8", "ignore")
    lgd = {}
    for r in s09:
        lgd[r["lgd_district_name"].strip().lower()] = r["lgd_district_code"]

    def to_lgd(es_name: str) -> tuple[str, str | None]:
        n = DISTRICT_ALIASES.get(es_name.strip().lower(), es_name.strip())
        code = lgd.get(n.lower())
        if code is None and n == "Bengaluru South":  # renamed from Ramanagara (2025); S09/LGD still lists Ramanagara
            code = lgd.get("ramanagara")
        return n, code

    # ---- Table 1.9: sector and district shares (%) and per-capita income (Rs, 2024-25, current prices)
    i = txt.index("Table 1.9: District wise and Sector wise contribution")
    block = txt[i: txt.index("Source: Directorate of Economics and Statistics", i)]
    rows19, pci_vals = [], []
    for line in block.splitlines():
        m = re.match(r"\s*(\d{1,2})\s+([A-Za-z .]+?)\s{2,}([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*(\d+)?\s*$", line)
        if m:
            rows19.append([int(m.group(1)), m.group(2).strip(), *map(float, m.group(3, 4, 5, 6))])
            if m.group(7):
                pci_vals.append(int(m.group(7)))
        elif re.match(r"\s+100\.0\s+100\.0\s+100\.0\s+100\.0\s+(\d+)\s*$", line):
            pci_vals.append(int(line.split()[-1]))
        elif re.match(r"\s*State\s+(\d+)\s*$", line):
            state_pci = int(line.split()[-1])
    if len(rows19) != 31 or len(pci_vals) != 31:
        raise SystemExit(f"Table 1.9 parse: {len(rows19)} districts, {len(pci_vals)} PCI values")
    # The PDF text layer shifts the per-capita column down one row (row 1 has none; the 'total' row holds district 31).
    # Checked against two published figures: Bengaluru Urban Rs 8,55,960 and Kalaburagi Rs 1,44,449.
    pci = {r[0]: v for r, v in zip(rows19, pci_vals)}
    names = {r[0]: r[1] for r in rows19}
    checks19 = {"bengaluru_urban_pci_855960": pci[[k for k, v in names.items() if v == "Bangalore Urban"][0]] == 855960,
                "kalaburagi_pci_144449": pci[[k for k, v in names.items() if v == "Kalaburagi"][0]] == 144449,
                "gddp_share_sum": round(sum(r[5] for r in rows19), 1),
                "agri_sum": round(sum(r[2] for r in rows19), 1), "industry_sum": round(sum(r[3] for r in rows19), 1),
                "services_sum": round(sum(r[4] for r in rows19), 1), "state_pci": state_pci}
    if not (checks19["bengaluru_urban_pci_855960"] and checks19["kalaburagi_pci_144449"]):
        raise SystemExit(f"Table 1.9 per-capita alignment check failed: {checks19}")

    # ---- Table 8.7: MSME units and employment (Udyam, to Dec 2025); totals recomputed and checked against the table text
    i = txt.index("Table 8.7: District wise MSME registered units and Employment")
    block = txt[i: i + 6000]
    nums_in_block = set(re.findall(r"\d+", block))
    msme = {}
    for line in block.splitlines():
        m = re.match(r"\s*([A-Z][A-Za-z ()]+?)\s{2,}(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*(\d+)?", line)
        if not m or m.group(1).strip().lower() in ("districts", "units"):
            continue
        name = m.group(1).strip()
        mu, me, su, se, mdu = map(int, m.group(2, 3, 4, 5, 6))
        mde = int(m.group(7)) if m.group(7) and int(m.group(7)) < 10 ** 6 else None
        units = mu + su + mdu
        emp = None if mde is None else me + se + mde
        msme[name] = {"units": units, "employment": emp,
                      "units_total_in_text": str(units) in nums_in_block,
                      "employment_total_in_text": emp is not None and str(emp) in nums_in_block}
    rows = []
    for no, nm, ag, ind, sv, gddp in rows19:
        n, code = to_lgd(nm)
        ms = next((v for k, v in msme.items() if DISTRICT_ALIASES.get(k.lower(), k) == n), None)
        # employment is published only where the recomputed total appears in the table text (a blank medium-employment
        # cell shifts columns in the text layer; those districts are left blank rather than guessed)
        rows.append([code, n, nm, ag, ind, sv, gddp, pci[no],
                     ms["units"] if ms else None, ms["employment"] if ms and ms["employment_total_in_text"] else None,
                     "yes" if ms and ms["units_total_in_text"] else "no",
                     "yes" if ms and ms["employment_total_in_text"] else "no"])
    rows.sort(key=lambda r: (r[0] or "999", r[1]))
    info = {"source": str(pdfs[0].relative_to(ROOT).as_posix()), "pdf_sha256": sha(pdfs[0].read_bytes()),
            "table_1_9": checks19, "table_8_7_districts_parsed": len(msme),
            "table_8_7_units_total_verified": sum(r[10] == "yes" for r in rows),
            "table_8_7_employment_total_verified": sum(r[11] == "yes" for r in rows),
            "unmatched_lgd": [r[1] for r in rows if r[0] is None]}
    return rows, info


# ---------------------------------------------------------------------- build
def build() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    summ = {"dataset_id": "S69", "title": "Phase 1 context layers: public premises, land/grid/activity evidence at candidate locations, GHSL urban classes and built-up intensity, district economy",
            "acquisition": "data/acquisition/phase1_2026-12-10 (reports/PHASE1_HEAVYWEIGHT_ACQUISITION_COMPLETION.md)", "outputs": {}}

    # ---- 1. K-GIS public premises usable as candidates
    prem, src = [], {}
    feats, src["ksrtc_assets"] = read_all("D_industrial_logistics/kgis/ksrtc_assets")
    for f in feats:
        p, g = f["properties"], f["geometry"]
        kind = {"Bus Terminal": "stu_bus_terminal", "Bus Depot": "stu_depot", "Divisional workshop": "stu_depot"}.get((p.get("Category") or "").strip())
        if kind and g:
            prem.append(["ksrtc_assets", p.get("OBJECTID"), kind, (p.get("AssetName") or "").strip() or None, "KSRTC (K-GIS asset layer)", g["coordinates"][1], g["coordinates"][0], None])
    feats, src["kgis_bus_terminals_shelters"] = read_all("D_industrial_logistics/kgis/kgis_bus_terminals_shelters")
    for f in feats:
        p, g = f["properties"], f["geometry"]
        typ = (p.get("Type") or "").strip()
        kind = {"Bus Terminal": "stu_bus_terminal", "Truck Terminal": "truck_terminal"}.get(typ)
        if kind and g:
            prem.append(["kgis_bus_terminals_shelters", p.get("OBJECTID"), kind, (p.get("StreetfurnitureId_name") or p.get("Streetfurnituretype") or "").strip() or None,
                         (p.get("Authority") or "").strip() or None, g["coordinates"][1], g["coordinates"][0], None])
    dep_path = ROOT / "data" / "raw" / "S67_kgis_transport_depots_2026-12-09.geojson"
    dep_b = dep_path.read_bytes()
    src["S67_transport_depots"] = {"file": dep_path.relative_to(ROOT).as_posix(), "sha256": sha(dep_b)}
    for f in json.loads(dep_b)["features"]:
        p, g = f["properties"], f["geometry"]
        if g:
            prem.append(["S67_transport_depots", p.get("OBJECTID"), "stu_depot", (p.get("DepotName") or "").strip() or None,
                         (p.get("Department") or "").strip() or None, g["coordinates"][1], g["coordinates"][0], None])
    feats, src["ksrtc_vacant_land"] = read_all("D_industrial_logistics/kgis/ksrtc_vacant_land")
    for f in feats:
        p, g = f["properties"], f["geometry"]
        if not g:
            continue
        ring = (g["coordinates"][0] if g["type"] == "Polygon" else g["coordinates"][0][0])
        lat, lon = sum(y for _, y in ring) / len(ring), sum(x for x, _ in ring) / len(ring)
        prem.append(["ksrtc_vacant_land", p.get("OBJECTID"), "stu_vacant_land", (p.get("KSRTC_LandName") or "").strip() or None,
                     "KSRTC", lat, lon, round(p.get("SHAPE.STArea()") or 0)])
    feats, src["kgis_railway_stations"] = read_all("D_industrial_logistics/kgis/kgis_railway_stations")
    for f in feats:
        p, g = f["properties"], f["geometry"]
        if g:
            prem.append(["kgis_railway_stations", p.get("OBJECTID"), "railway_station", (p.get("Rly_StationName") or "").strip() or None,
                         "Indian Railways", g["coordinates"][1], g["coordinates"][0], None])
    feats, src["kgis_metro_stations"] = read_all("D_industrial_logistics/kgis/kgis_metro_stations")
    for f in feats:
        p, g = f["properties"], f["geometry"]
        if g:
            prem.append(["kgis_metro_stations", p.get("OBJECTID"), "metro_station", f"{(p.get('Name') or '').strip()} ({(p.get('Class_Phase') or 'phase not stated').strip()})",
                         "BMRCL", g["coordinates"][1], g["coordinates"][0], None])
    n_raw = len(prem)
    # duplicates across layers: the same depot/terminal appears in KSRTC assets, the terminal layer and S67 depots.
    # Keep the first (layer order above) of any same-family premise within 100 m.
    fam = {"stu_bus_terminal": "stu", "stu_depot": "stu", "stu_vacant_land": "land", "truck_terminal": "truck",
           "railway_station": "rail", "metro_station": "metro"}
    kept, dropped = [], Counter()
    for r in prem:
        if not (BBOX[0] <= r[6] <= BBOX[2] and BBOX[1] <= r[5] <= BBOX[3]):
            dropped["outside_bbox"] += 1
            continue
        if any(fam[k[2]] == fam[r[2]] and metres(k[5], k[6], r[5], r[6]) <= 100 for k in kept):
            dropped[f"duplicate_within_100m:{r[0]}"] += 1
            continue
        kept.append(r)
    out_rows = []
    for r in kept:
        cat, basis = KINDS[r[2]]
        out_rows.append([f"KA-KGIS-{r[0]}-{r[1]}", r[0], r[1], r[2], r[3], r[4], round(r[5], 7), round(r[6], 7), r[7], cat, basis])
    out_rows.sort(key=lambda r: r[0])
    files["S69_kgis_public_candidates.csv"] = csv_bytes(
        ["candidate_id", "source_layer", "source_objectid", "kind", "name", "operator", "lat", "lon", "parcel_area_m2_layer", "category", "category_basis"], out_rows)
    summ["outputs"]["S69_kgis_public_candidates.csv"] = {
        "rows": len(out_rows), "raw_premises": n_raw, "dropped": dict(dropped), "by_kind": dict(Counter(r[3] for r in out_rows)),
        "sources": src,
        "limitations": ["Premise locations from K-GIS; ownership, free public access, space and consent are not established.",
                        "Categories are modelled (S34 Table 2); the nodal agency decides the real category (FAQ Q2).",
                        "Metro stations carry only a phase label; operational status is not verified.",
                        "Railway station names are mostly blank in the K-GIS layer.",
                        "KSRTC vacant land: the layer records KSRTC land, not legal availability; centroid of the outer ring."]}

    # ---- 2. evidence at every possible candidate location
    pts, seen = [], set()
    for n in ("fuel", "parking", "amenities"):
        for f in json.loads((OUT / f"S23_osm_ka_{n}.geojson").read_text(encoding="utf-8"))["features"]:
            p = f["properties"]
            if n == "amenities" and p.get("amenity") not in CANDIDATE_AMENITIES:
                continue
            lon, lat = f["geometry"]["coordinates"][:2]
            k = key(lat, lon)
            if k not in seen:
                seen.add(k)
                pts.append((lat, lon))
    for r in out_rows:
        k = key(r[6], r[7])
        if k not in seen:
            seen.add(k)
            pts.append((r[6], r[7]))
    ctx = {i: {} for i in range(len(pts))}
    bk = Buckets(pts)
    csrc = {}

    # government land: survey parcel containing the point (K-GIS Govt Land Extent; ownership share, not availability)
    d, man = layer("D_industrial_logistics/kgis/kgis_govt_land_extent")
    hashes, nogeom = {}, 0
    for p_, b, fs in pages(d):
        hashes[p_.name] = sha(b)
        for f in fs:
            g = f["geometry"]
            if not g or not g.get("coordinates"):
                nogeom += 1
                continue
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for poly in polys:
                xs = [x for x, _ in poly[0]]
                ys = [y for _, y in poly[0]]
                for i in bk.in_box(min(xs), min(ys), max(xs), max(ys)):
                    lat, lon = pts[i]
                    if "govt_pct" in ctx[i] or not (min(xs) <= lon <= max(xs) and min(ys) <= lat <= max(ys)):
                        continue
                    if point_in_rings(lon, lat, poly):
                        pr = f["properties"]
                        ctx[i]["govt_pct"] = pr.get("PercentOfGovtExtent")
                        ctx[i]["govt_survey"] = f"{pr.get('Bhoomivillagecode')}/{pr.get('Survey_No')}"
                        ctx[i]["govt_extent"] = pr.get("GovtExtent")
    csrc["govt_land_extent"] = {**provenance(d, man, hashes), "features_without_geometry": nogeom}

    # BESCOM 11 kV underground cables (feeder geometry where the DT layer is thin, e.g. Bengaluru's core)
    d, man = layer("A_electricity/kgis/bescom_ug_ht_electric_lines")
    hashes, pad = {}, CONTEXT_SEARCH_M / 1000 / 100  # degrees
    for p_, b, fs in pages(d):
        hashes[p_.name] = sha(b)
        for f in fs:
            g = f["geometry"]
            if not g or not g.get("coordinates"):
                continue
            lines = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
            for ln in lines:
                if len(ln) < 2:
                    continue
                xs = [x for x, *_ in ln]
                ys = [y for _, y, *_ in ln]
                hit = list(bk.in_box(min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad))
                if not hit:
                    continue
                pr = f["properties"]
                for i in hit:
                    lat, lon = pts[i]
                    dm = min(seg_dist_m(lat, lon, ln[j], ln[j + 1]) for j in range(len(ln) - 1))
                    if dm <= CONTEXT_SEARCH_M and dm < ctx[i].get("ug_m", 1e18):
                        ctx[i]["ug_m"] = dm
                        ctx[i]["ug_feeder"] = pr.get("FEEDER_NAME") or pr.get("FEEDER_NO")
                        ctx[i]["ug_substation"] = pr.get("SUBSTATION_NAME")
    csrc["bescom_ug_ht_electric_lines"] = provenance(d, man, hashes)

    # IPDS distribution transformers (ESCOM towns; no rating published)
    feats, csrc["escom_ipds_distribution_transformers"] = read_all("A_electricity/kgis/escom_ipds_distribution_transformers")
    ipds = [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]) for f in feats if f["geometry"]]
    for i, h in enumerate(nearest_points(pts, ipds, CONTEXT_SEARCH_M, lambda j: None)):
        if h:
            ctx[i]["ipds_m"] = h[0]
    # government buildings (K-GIS; mostly PWD-maintained)
    feats, csrc["kgis_govt_buildings"] = read_all("D_industrial_logistics/kgis/kgis_govt_buildings")
    gb = [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0], (f["properties"].get("Department") or "").strip()) for f in feats if f["geometry"]]
    for i, h in enumerate(nearest_points(pts, gb, CONTEXT_SEARCH_M, lambda j: gb[j][2] or None)):
        if h:
            ctx[i]["gb_m"], ctx[i]["gb_dept"] = h
    # nearest transport hub among the S69 premises (bus terminals/depots, rail, metro, truck terminals)
    hubs = [(r[6], r[7], r[3]) for r in out_rows if r[3] != "stu_vacant_land"]
    for i, h in enumerate(nearest_points(pts, hubs, 5000, lambda j: hubs[j][2])):
        if h:
            ctx[i]["hub_m"], ctx[i]["hub_kind"] = h

    # GHSL non-residential built-up within 500 m (2020, 2010) and SMOD class at the point
    for prod, k in (("GHS_BUILT_S_NRES_E2020_GLOBE_R2023A_54009_100_V1_0", "nres20"), ("GHS_BUILT_S_NRES_E2010_GLOBE_R2023A_54009_100_V1_0", "nres10")):
        tl = tiles(prod)
        for i, (lat, lon) in enumerate(pts):
            ctx[i][k] = tile_value_sum(tl, lat, lon, NRES_RADIUS_M)
        del tl
    smod = tiles("GHS_SMOD_E2020_GLOBE_R2023A_54009_1000_V2_0")
    for i, (lat, lon) in enumerate(pts):
        ctx[i]["smod"] = tile_value(smod, lat, lon)

    rows = []
    for i, (lat, lon) in enumerate(pts):
        c = ctx[i]
        rows.append([key(lat, lon), c.get("govt_pct"), c.get("govt_survey"), c.get("govt_extent"),
                     None if "ug_m" not in c else round(c["ug_m"]), c.get("ug_feeder"), c.get("ug_substation"),
                     c.get("ipds_m"), c.get("gb_m"), c.get("gb_dept"), c.get("hub_m"), c.get("hub_kind"),
                     c.get("nres20"), c.get("nres10"), c.get("smod")])
    rows.sort(key=lambda r: r[0])
    cols = ["point_key", "govt_land_pct_of_parcel", "govt_parcel_village_survey", "govt_parcel_govt_extent_ha",
            "bescom_ug11kv_m", "bescom_ug11kv_feeder", "bescom_ug11kv_substation", "ipds_dt_m",
            "govt_building_m", "govt_building_department", "transport_hub_m", "transport_hub_kind",
            "ghsl_nres_m2_within_500m_2020", "ghsl_nres_m2_within_500m_2010", "ghsl_smod_2020"]
    files["S69_point_context.csv"] = csv_bytes(cols, rows)
    cnt = {c: sum(r[j] not in (None, "") for r in rows) for j, c in enumerate(cols) if j}
    summ["outputs"]["S69_point_context.csv"] = {
        "rows": len(rows), "point_set": "S23 fuel + parking + candidate amenities (planner.candidate_rules) + S69 public candidates; key = lat,lon to 7 decimals as read from the files",
        "non_blank_counts": cnt, "search_limit_m": CONTEXT_SEARCH_M, "nres_radius_m": NRES_RADIUS_M, "sources": csrc,
        "limitations": [
            "Government land: share of the K-GIS survey parcel recorded as government-owned; ownership is not legal availability (register E2 stays blocked). 64,674 parcels have no geometry and cannot be located.",
            "BESCOM 11 kV underground cables: distance to the nearest cable and its feeder; no loading or spare capacity. Underground network only (overhead lines are not in the layer).",
            "IPDS transformers: ESCOM towns under IPDS only; no rating published.",
            "GHSL non-residential built-up surface (R2023A, modelled from satellite imagery; epoch 2020 anchored on 2018 imagery, 2010 back-cast). A proxy for commercial/industrial floor area, not for activity or charging demand.",
            "Straight-line distances."]}

    # ---- 3. GHSL SMOD 2020 urban classes on the engine's 1 km grid
    bnd = json.loads((OUT / "S23_karnataka_boundary_osm_admin.geojson").read_text(encoding="utf-8"))["features"]
    polys = []
    for f in bnd:
        g = f["geometry"]
        polys += g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    cell_km = 1.0
    (cx0, cy0), (cx1, cy1) = geo.grid_cell(BBOX[1], BBOX[0], cell_km), geo.grid_cell(BBOX[3], BBOX[2], cell_km)
    urows, by = [], Counter()
    for cx in range(min(cx0, cx1), max(cx0, cx1) + 1):
        for cy in range(min(cy0, cy1), max(cy0, cy1) + 1):
            lat, lon = geo.cell_centre((cx, cy), cell_km)
            v = tile_value(smod, lat, lon)
            if v is None or v < SMOD_URBAN_MIN:
                continue
            if not any(point_in_rings(lon, lat, p) for p in polys):
                continue
            urows.append([cx, cy, round(lat, 6), round(lon, 6), v])
            by[v] += 1
    files["S69_ghsl_urban_cells.csv"] = csv_bytes(["cx", "cy", "lat", "lon", "smod_2020"], sorted(urows))
    summ["outputs"]["S69_ghsl_urban_cells.csv"] = {
        "rows": len(urows), "by_class": {str(k): v for k, v in sorted(by.items())}, "cell_km": cell_km, "urban_min_class": SMOD_URBAN_MIN,
        "class_legend": {"30": "urban centre", "23": "dense urban cluster", "22": "semi-dense urban cluster", "21": "suburban or peri-urban"},
        "limitations": ["SMOD is the GHSL Degree of Urbanisation settlement model (1 km, modelled from GHS-POP and GHS-BUILT); it classifies built-up and population density, not jurisdiction or notification.",
                        "The engine grid (geo.grid_cell, 1 km) and the Mollweide 1 km SMOD grid differ; each engine cell takes the SMOD class at its centre.",
                        "All classes >= 21 are kept here; the engine's urban basis uses norms.urban_basis.smod_min_class."]}
    del smod

    # ---- 4. GHSL NRES on the S37 2 km display grid (block sums of 10 x 10 pixels assigned by block centre)
    grid = [r for r in csv.DictReader(io.StringIO((OUT / "S37_karnataka_population_grid2km_worldpop2025_100m.csv").read_text(encoding="utf-8")))]
    gkm = float(grid[0]["grid_km"])
    # the S37 grid has its own cell numbering (cx, cy); assign each 1 km block to the nearest S37 cell centre
    gset = {(int(r["cx"]), int(r["cy"])): (r["lat"], r["lon"]) for r in grid}
    gkeys = list(gset)
    gidx = geo.SpatialIndex([(float(gset[k][0]), float(gset[k][1])) for k in gkeys])
    agg = {"2020": defaultdict(int), "2010": defaultdict(int)}
    for ep in ("2020", "2010"):
        for (lat, lon), s in block_sums(tiles(f"GHS_BUILT_S_NRES_E{ep}_GLOBE_R2023A_54009_100_V1_0")).items():
            h = gidx.nearest(lat, lon, max_km=gkm * 0.75)  # within the cell (half-diagonal of a 2 km cell is 1.41 km)
            if h is not None:
                agg[ep][gkeys[h[0]]] += s
    nrows = [[cx, cy, gset[(cx, cy)][0], gset[(cx, cy)][1], agg["2020"].get((cx, cy), 0), agg["2010"].get((cx, cy), 0)]
             for (cx, cy) in sorted(set(agg["2020"]) | set(agg["2010"]))]
    files["S69_ghsl_nres_grid2km.csv"] = csv_bytes(["cx", "cy", "lat", "lon", "nres_m2_2020", "nres_m2_2010"], nrows)
    summ["outputs"]["S69_ghsl_nres_grid2km.csv"] = {
        "rows": len(nrows), "grid": "S37 2 km display grid (its cx, cy); each 1 km GHSL block goes to the nearest S37 cell centre within 1.5 km", "total_m2_2020": sum(r[4] for r in nrows),
        "total_m2_2010": sum(r[5] for r in nrows),
        "limitations": ["Display aggregation: 1 km blocks of GHSL 100 m pixels assigned to the 2 km cell containing the block centre (edge blocks split coarsely).",
                        "Non-residential built-up surface (m2), modelled; not floor area, activity or demand."]}

    # ---- 5. district economy
    s09 = list(csv.DictReader(io.StringIO((OUT / "S09_karnataka_district_indicators.csv").read_text(encoding="utf-8"))))
    erows, einfo = economy(s09)
    files["S69_district_economy.csv"] = csv_bytes(
        ["lgd_district_code", "district", "survey_name", "agriculture_share_pct", "industry_share_pct", "services_share_pct",
         "gddp_share_pct", "per_capita_income_rs", "msme_units_dec2025", "msme_employment_dec2025",
         "msme_units_total_found_in_table_text", "msme_employment_total_found_in_table_text"], erows)
    summ["outputs"]["S69_district_economy.csv"] = {
        "rows": len(erows), **einfo,
        "limitations": ["Economic Survey of Karnataka 2025-26 (DES): Table 1.9 (2024-25, current prices: district share of GSDP by sector, per-capita income) and Table 8.7 (Udyam MSME units and employment to Dec 2025).",
                        "Extracted from the PDF text layer; per-capita income re-aligned (one-row shift) and checked against two published figures; MSME totals recomputed from micro + small + medium and flagged where the same total appears in the table text.",
                        "Bengaluru South (renamed from Ramanagara in 2025) is mapped to the Ramanagara LGD code held in S09.",
                        "District context only: not used to set any demand value."]}

    for name, b in files.items():
        summ["outputs"][name]["sha256"] = sha(b)
        summ["outputs"][name]["bytes"] = len(b)
    summ["terms"] = {"K-GIS": "not stated on the service; reuse to be confirmed with KSRSAC", "GHSL": "CC BY 4.0 (European Commission JRC)",
                     "Economic Survey": "Government of Karnataka publication (DES)"}
    files["S69_summary.json"] = (json.dumps(summ, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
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
        raise SystemExit("existing S69 outputs differ; nothing written")
    if not args.check:
        for name, data in files.items():
            p = OUT / name
            if not p.exists():
                p.write_bytes(data)
                print(f"wrote {name} ({len(data):,} bytes)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
