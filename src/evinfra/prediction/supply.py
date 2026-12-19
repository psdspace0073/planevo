"""Stage 1: evidence-graded unified charger supply layer.

BEE coordinate-grouped sites (S19, built from S18 rows) are the backbone. Open Charge Map
records (S13, via the Day 3 export) and OSM records (S11) are linked to them by *mutual*
nearest neighbour within a radius; unlinked records become their own sites. Every source
record appears exactly once in the lineage.

Grades (evidence, not operating status):
  A  present in >= 2 independent sources
  B  BEE listing only
  C  OCM or OSM only
Charger classes come from the connector standard, never from rating values (BEE ratings
carry no unit): dc_car (CCS-II), ac_car (Type 2 / Bharat AC-001), lev (IS-17017-2-6/2-7,
LEV AC), legacy_dc (Bharat DC-001 / CHAdeMO; excluded from car capacity per Design doc 3.1),
car_untyped (OSM motorcar=yes without socket tags) and unknown.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import geo

OCM_TYPE_CLASS = {
    "CCS (Type 2)": "dc_car",
    "Type 2 (Tethered Connector) ": "ac_car",
    "Type 2 (Tethered Connector)": "ac_car",
    "Type 2 (Socket Only)": "ac_car",
    "IEC 60309 3-pin": "ac_car",
    "Blue Commando (2P+E)": "ac_car",
    "CHAdeMO": "legacy_dc",
    "GB-T DC - GB/T 20234.3": "legacy_dc",
    "Type M": "lev",
}
CAR_CLASSES = ("ac_car", "dc_car", "car_untyped")
CLASS_ORDER = ("dc_car", "ac_car", "car_untyped", "lev", "legacy_dc", "unknown")


def bee_class(charger_type: str, cfg: dict) -> str:
    for cls, types in cfg["supply"]["charger_classes"].items():
        if cls in ("basis", "source"):
            continue
        if charger_type in types:
            return cls
    return "unknown"


def rated_range(charger_type: str, cfg: dict) -> tuple[float, float] | None:
    """kW range of the connector standard for a BEE charger type (energy.charger_kw.rated_ranges), or None."""
    t = (charger_type or "").lower()
    for key, (lo, hi) in cfg["energy"]["charger_kw"]["rated_ranges"]["ranges_kw"].items():
        if t.startswith(key.lower()) or key.lower() in t:
            return lo, hi
    return None


def lifecycle(site: dict) -> str:
    """Strongest evidence-supported lifecycle class for a site (no site-level installation or commissioning record exists)."""
    st = site.get("ocm_reported_status")
    if st == "Not Operational":
        return "reported not operational (crowd)"
    if st == "Temporarily Unavailable":
        return "reported temporarily unavailable (crowd)"
    if site["access"] == "restricted":
        return "listed, restricted access"
    return "listed (unverified)"


# ---------------------------------------------------------------------- operator evidence (matching)
BRANDS = {"tata": "tata power", "ezcharge": "tata power", "jio": "jio-bp", "bp pulse": "jio-bp", "reliance": "jio-bp", "reil": "jio-bp",
          "statiq": "statiq", "zeon": "zeon", "chargezone": "chargezone", "charge zone": "chargezone", "shell": "shell", "ather": "ather",
          "ola": "ola", "bescom": "bescom", "iocl": "iocl", "indian oil": "iocl", "indianoil": "iocl", "bpcl": "bpcl", "bharat petroleum": "bpcl",
          "hpcl": "hpcl", "hindustan petroleum": "hpcl", "rebolt": "rebolt", "lithium": "lithium", "glida": "glida", "fortum": "glida",
          "bolt": "bolt", "electreefi": "electreefi", "plugngo": "plugngo", "exicom": "exicom", "magenta": "magenta", "chargegrid": "magenta",
          "salzer": "salzer", "honda e:swap": "honda e:swap", "mescom": "mescom", "mobilane": "mobilane"}
AGGREGATORS = {"ujoy", "kazam", "sharify", "nikol"}  # BEE listers whose rows carry area-only addresses and other operators' chargers
OMC = {"iocl", "bpcl", "hpcl"}


def brands(text: str | None) -> set[str]:
    t = (text or "").lower()
    return {v for k, v in BRANDS.items() if k in t}


def label_pair(bee_brands: set, bee_cpos: set, other_brands: set, other_name: str) -> str:
    """Automatic label from operator evidence only (place-name overlap alone proved unreliable: co-located CPOs)."""
    if bee_brands & other_brands:
        return "same"
    if bee_brands & OMC and re.search(r"fuel|petrol|filling|service station", other_name or "", re.I):
        return "same"  # an EV charger at an oil-company fuel outlet listed by its CPO
    if {c.lower() for c in bee_cpos} & AGGREGATORS or not bee_brands or not other_brands:
        return "unclear"
    return "different"


def _mutual_links(
    a_pts: list[tuple[float, float]], b_pts: list[tuple[float, float]], radius_km: float
) -> dict[int, tuple[int, float]]:
    """Map b-index -> (a-index, km) for mutual nearest neighbours within radius_km."""
    if not a_pts or not b_pts:
        return {}
    a_idx = geo.SpatialIndex(a_pts, cell_deg=0.01)
    b_idx = geo.SpatialIndex(b_pts, cell_deg=0.01)
    links = {}
    for j, (lat, lon) in enumerate(b_pts):
        hit = a_idx.nearest(lat, lon, max_km=radius_km)
        if hit is None:
            continue
        i, d = hit
        back = b_idx.nearest(a_pts[i][0], a_pts[i][1], max_km=radius_km)
        if back is not None and back[0] == j:
            links[j] = (i, d)
    return links


def operator_relation(bee_cpos: list[str] | set[str], other_operator: str | None, other_name: str | None) -> str:
    """same / different / unclear from operator evidence (label_pair on brand families)."""
    cpos = set(bee_cpos or [])
    bb = set().union(*(brands(c) for c in cpos)) if cpos else set()
    return label_pair(bb, cpos, brands(other_operator) | brands(other_name), other_name or "")


def match_links(a_pts: list[tuple[float, float]], b_pts: list[tuple[float, float]], relation, cfg: dict,
                radius_km: float) -> dict[int, tuple[int, float]]:
    """b-index -> (a-index, km) under supply.match_rule.

    distance_only: mutual nearest neighbours within radius_km (previous rule).
    attribute_aware: (1) pairs whose operator evidence agrees are linked as mutual nearest among agreeing pairs
    within match_rule.same_operator_radius_m; (2) the rest by distance-only mutual nearest within radius_km among
    the still-unlinked points, never linking two records that name different known operators (co-located CPOs).
    relation(a, b) -> "same" | "different" | "unclear".
    """
    rule = cfg["supply"]["match_rule"]
    if rule["value"] == "distance_only":
        return _mutual_links(a_pts, b_pts, radius_km)
    if rule["value"] != "attribute_aware":
        raise C.EngineError(f"supply.match_rule {rule['value']!r} not in {rule['options']}")
    r_same = rule["same_operator_radius_m"] / 1000.0
    a_idx = geo.SpatialIndex(a_pts, cell_deg=0.01)
    near = {j: [(i, d) for i, d in a_idx.within(lat, lon, r_same) if relation(i, j) == "same"] for j, (lat, lon) in enumerate(b_pts)}
    best_b = {j: v[0] for j, v in near.items() if v}  # nearest agreeing a for each b (within() is sorted by distance, index)
    best_a: dict[int, tuple[int, float]] = {}
    for j, (i, d) in sorted(best_b.items()):
        if i not in best_a or (d, j) < (best_a[i][1], best_a[i][0]):
            best_a[i] = (j, d)
    links = {j: (i, d) for j, (i, d) in best_b.items() if best_a[i][0] == j}
    used_a = {i for i, _ in links.values()}
    rest_a = [i for i in range(len(a_pts)) if i not in used_a]
    rest_b = [j for j in range(len(b_pts)) if j not in links]
    for jj, (ii, d) in _mutual_links([a_pts[i] for i in rest_a], [b_pts[j] for j in rest_b], radius_km).items():
        i, j = rest_a[ii], rest_b[jj]
        if relation(i, j) != "different":
            links[j] = (i, d)
    return dict(sorted(links.items()))


def _osm_class(rec: dict[str, str]) -> str:
    if rec.get("compat_motorcar") == "confirmed":
        return "car_untyped"
    if any(rec.get(f"compat_{k}") == "confirmed" for k in ("motorcycle", "scooter", "bicycle")):
        return "lev"
    return "unknown"


def _ocm_date(rec: dict) -> str | None:
    p = rec.get("provenance", {})
    d = p.get("date_last_verified_as_recorded") or p.get("date_last_status_update") or p.get("date_created")
    return d[:10] if d else None


def _years_between(d1: str, d2: str) -> float:
    from datetime import date

    a = date.fromisoformat(d1)
    b = date.fromisoformat(d2)
    return (b - a).days / 365.25


def evidence_confidence(s: dict, cfg: dict) -> dict[str, Any]:
    """Design doc section 3.1 five-question evidence confidence (heuristic scores, not probabilities)."""
    cc = cfg["supply"]["confidence"]
    srcs = s["sources"]
    if len(srcs) >= 2:
        existence = cc["existence"]["sources_2plus"]
    elif srcs == ["BEE"]:
        existence = cc["existence"]["bee_only"]
    elif srcs == ["OCM"]:
        existence = cc["existence"]["ocm_only"]
    else:
        existence = cc["existence"]["osm_only"]
    if s["access"] == "restricted":
        public = cc["public"]["restricted"]
    elif s.get("access_conflict"):
        public = cc["public"]["access_conflict"]
    elif (s.get("ocm_usage") or "").startswith("Public - Membership"):
        public = cc["public"]["membership_required"]
    else:
        public = cc["public"]["public_listed"]
    dates = [d for d in s.get("record_dates", []) if d]
    fr = cc["freshness"]
    newest = max(dates) if dates else None
    age = _years_between(newest, fr["as_of"]) if newest else None
    freshness = 0.5 ** (max(age, 0.0) / fr["half_life_years"]) if age is not None else 0.5
    status = s.get("ocm_reported_status")
    w = cc["working"]
    working = {"Operational": w["ocm_operational"], "Temporarily Unavailable": w["ocm_temporarily_unavailable"],
               "Not Operational": w["ocm_not_operational"]}.get(status, w["unknown_prior"])
    lc = cc["location"]
    location = lc["valid"]
    if s.get("district_disagree"):
        location *= lc["district_disagree"]
    if s.get("in_exact_duplicate_group"):
        location *= lc["exact_duplicate_group"]
    combined = existence * public * freshness * working * location
    return {"existence": C.rnd(existence, 4), "public": C.rnd(public, 4), "freshness": C.rnd(freshness, 4),
            "working": C.rnd(working, 4), "location": C.rnd(location, 4), "combined": C.rnd(combined, 4),
            "newest_record_date": newest, "record_age_years": C.rnd(age, 3) if age is not None else None,
            "working_basis": "OCM crowd report (fault-based)" if status else "unknown: no source records operating status (prior)"}


def build_sites(inp: Any, radius_m: float | None = None) -> tuple[list[dict], dict]:
    cfg = inp.cfg
    radius_km = (radius_m if radius_m is not None else cfg["supply"]["match_radius_m"]["value"]) / 1000.0
    census_to_unit = inp.census_to_unit()

    # --- BEE backbone: aggregate S18 rows per S19 site
    rows_by_site: dict[str, list[dict]] = defaultdict(list)
    excluded_rows = Counter()
    for r in inp.s18:
        if r["coordinate_status"] != "valid" or not r["site_id"]:
            excluded_rows[r["coordinate_status"] or "no_site"] += 1
            continue
        rows_by_site[r["site_id"]].append(r)
    sites: list[dict] = []
    for s in inp.s19:
        rows = rows_by_site.get(s["site_id"], [])
        if not rows:
            raise C.EngineError(f"S19 site {s['site_id']} has no valid S18 rows")
        conn = Counter()
        chargers = Counter()
        rating = defaultdict(float)
        rated = defaultdict(float)  # charger-level kW: the row's rating inside its standard's range, else the class kW
        rated_rows = Counter()
        for r in rows:
            cls = bee_class(r["charger_type"], cfg)
            conn[cls] += int(r["connector_count"] or 1)
            chargers[cls] += 1
            v = float(r["charger_rating_value"] or 0)
            rating[cls] = max(rating[cls], v)
            rng = rated_range(r["charger_type"], cfg)
            key = {"lev": "lev", "ac_car": "ac_car", "dc_car": "dc_car", "car_untyped": "ac_car", "legacy_dc": "dc_car"}.get(cls)
            if rng and rng[0] <= v <= rng[1] and v > 0:
                rated[cls] += v
                rated_rows["validated"] += 1
            elif key:
                rated[cls] += cfg["energy"]["charger_kw"][key]["base"]
                rated_rows["fallback"] += 1
        census = rows[0]["census_2011_district_code_by_point"]
        sites.append(
            {
                "lat": float(s["latitude"]),
                "lon": float(s["longitude"]),
                "sources": ["BEE"],
                "lineage": {"BEE": [s["site_id"]], "OCM": [], "OSM": []},
                "bee_rows": [r["source_row_id"] for r in rows],
                "connectors": dict(conn),
                "chargers": dict(chargers),
                "rating_value_max": {k: v for k, v in rating.items()},
                "rated_kw": {k: round(v, 3) for k, v in rated.items()},
                "rated_rows": dict(rated_rows),
                "dc_rows_ge_heavy_duty": sum(
                    1 for r in rows
                    if bee_class(r["charger_type"], cfg) == "dc_car"
                    and float(r["charger_rating_value"] or 0) >= cfg["norms"]["heavy_duty_min_rating_value"]["value"]
                ),
                "cpo": sorted({r["cpo_name"] for r in rows if r["cpo_name"]}),
                "govt_private": sorted({r["govt_private"] for r in rows if r["govt_private"]}),
                "census_code": census or None,
                "lgd_code_by_point": rows[0]["lgd_district_code_by_point"] or None,
                "cluster_25m": s["site_cluster_25m"],
                "access": "public_listed",
                "ocm_reported_status": None,
                "station_keys": sorted({r["station_key"] for r in rows if r.get("station_key")}),
                "district_disagree": any(r.get("district_check") == "disagree" for r in rows),
                "in_exact_duplicate_group": any(int(r.get("exact_duplicate_group_size") or 1) > 1 for r in rows),
                "record_dates": [cfg["supply"]["confidence"]["freshness"]["bee_record_date"]],
                "ocm_usage": None,
            }
        )

    # --- OCM records
    ocm_pts = [(float(r["coordinates"]["latitude"]), float(r["coordinates"]["longitude"])) for r in inp.ocm]
    bee_pts = [(s["lat"], s["lon"]) for s in sites]
    ocm_links = match_links(bee_pts, ocm_pts, lambda i, j: operator_relation(sites[i]["cpo"], inp.ocm[j]["attributes"].get("operator"),
                                                                            inp.ocm[j]["attributes"].get("name")), cfg, radius_km)
    link_distances = {"BEE-OCM": [], "BEE/OCM-OSM": []}
    for j, rec in enumerate(inp.ocm):
        conn = Counter()
        rating = defaultdict(float)
        for c in rec["attributes"]["connectors"]:
            cls = OCM_TYPE_CLASS.get(c["type"], "unknown")
            q = int(c.get("quantity") or 1) if str(c.get("quantity") or "").isdigit() else 1
            conn[cls] += q
            try:
                rating[cls] = max(rating[cls], float(c.get("power_kw_as_reported") or 0))
            except ValueError:
                pass
        usage = rec["attributes"].get("usage_type") or ""
        access = "restricted" if usage.startswith("Private") else "public_listed"
        status = rec["attributes"].get("reported_status")
        if j in ocm_links:
            i, d = ocm_links[j]
            s = sites[i]
            s["sources"].append("OCM")
            s["lineage"]["OCM"].append(rec["record_id"])
            s["ocm_reported_status"] = status
            s["ocm_usage"] = usage
            s["record_dates"].append(_ocm_date(rec))
            link_distances["BEE-OCM"].append(d)
            for k, v in conn.items():
                s.setdefault("ocm_connectors", {})[k] = v
        else:
            sites.append(
                {
                    "lat": ocm_pts[j][0],
                    "lon": ocm_pts[j][1],
                    "sources": ["OCM"],
                    "lineage": {"BEE": [], "OCM": [rec["record_id"]], "OSM": []},
                    "bee_rows": [],
                    "connectors": dict(conn),
                    "chargers": dict(conn),
                    "rating_value_max": dict(rating),
                    "dc_rows_ge_heavy_duty": sum(
                        int(c.get("quantity") or 1) if str(c.get("quantity") or "").isdigit() else 1
                        for c in rec["attributes"]["connectors"]
                        if OCM_TYPE_CLASS.get(c["type"]) == "dc_car"
                        and float(c.get("power_kw_as_reported") or 0) >= cfg["norms"]["heavy_duty_min_rating_value"]["value"]
                    ),
                    "cpo": [rec["attributes"]["operator"]] if rec["attributes"].get("operator") else [],
                    "govt_private": [],
                    "census_code": rec["geography"].get("census_2011_district_code"),
                    "lgd_code_by_point": None,
                    "cluster_25m": None,
                    "access": access,
                    "ocm_reported_status": status,
                    "station_keys": [],
                    "district_disagree": False,
                    "in_exact_duplicate_group": False,
                    "record_dates": [_ocm_date(rec)],
                    "ocm_usage": usage,
                }
            )

    # --- OSM records, linked against BEE + OCM-only sites
    osm_pts = [(float(r["latitude"]), float(r["longitude"])) for r in inp.s11]
    cur_pts = [(s["lat"], s["lon"]) for s in sites]
    osm_links = match_links(cur_pts, osm_pts, lambda i, j: operator_relation(sites[i]["cpo"], f'{inp.s11[j].get("operator") or ""} {inp.s11[j].get("brand") or ""}',
                                                                            inp.s11[j].get("name")), cfg, radius_km)
    for j, rec in enumerate(inp.s11):
        access = "restricted" if rec["access_class"] == "restricted_tagged" else "public_listed"
        if j in osm_links:
            i, d = osm_links[j]
            s = sites[i]
            if "OSM" not in s["sources"]:
                s["sources"].append("OSM")
            s["lineage"]["OSM"].append(rec["inventory_id"])
            s["record_dates"].append((rec.get("osm_last_edited") or "")[:10] or None)
            link_distances["BEE/OCM-OSM"].append(d)
            if access == "restricted" and s["access"] != "restricted":
                s["access_conflict"] = "OSM tags restricted access; other source lists it as public"
        else:
            cls = _osm_class(rec)
            sites.append(
                {
                    "lat": osm_pts[j][0],
                    "lon": osm_pts[j][1],
                    "sources": ["OSM"],
                    "lineage": {"BEE": [], "OCM": [], "OSM": [rec["inventory_id"]]},
                    "bee_rows": [],
                    "connectors": {cls: None},
                    "chargers": {cls: None},
                    "rating_value_max": {},
                    "dc_rows_ge_heavy_duty": 0,
                    "cpo": [rec["operator"]] if rec.get("operator") else [],
                    "govt_private": [],
                    "census_code": None,
                    "lgd_code_by_point": rec.get("lgd_district_code") or None,
                    "cluster_25m": None,
                    "access": access,
                    "ocm_reported_status": None,
                    "station_keys": [],
                    "district_disagree": False,
                    "in_exact_duplicate_group": False,
                    "record_dates": [(rec.get("osm_last_edited") or "")[:10] or None],
                    "ocm_usage": None,
                }
            )

    # --- districts for sites without a BEE point assignment
    need = [i for i, s in enumerate(sites) if not s["census_code"]]
    located = inp.districts.locate_many([(sites[i]["lat"], sites[i]["lon"]) for i in need])
    for i, code in zip(need, located):
        sites[i]["census_code"] = code

    # --- finalise ids, grades, classes
    for n, s in enumerate(sites, 1):
        s["site_id"] = f"KA-SUP-{n:05d}"
        s["grade"] = "A" if len(s["sources"]) >= 2 else ("B" if s["sources"] == ["BEE"] else "C")
        classes = set(s["connectors"]) | set(s.get("ocm_connectors", {}))
        s["classes"] = [c for c in CLASS_ORDER if c in classes]
        s["car_capable"] = any(c in CAR_CLASSES for c in s["classes"])
        s["dc_car"] = "dc_car" in s["classes"]
        s["unit_key"] = census_to_unit.get(s["census_code"]) if s["census_code"] else None
        s["confidence"] = evidence_confidence(s, cfg)
        s["lifecycle"] = lifecycle(s)

    stats = {
        "radius_m": radius_km * 1000,
        "bee_sites": len(inp.s19),
        "bee_rows_used": sum(len(v) for v in rows_by_site.values()),
        "bee_rows_excluded": dict(excluded_rows),
        "ocm_records": len(inp.ocm),
        "ocm_linked_to_bee": len(ocm_links),
        "osm_records": len(inp.s11),
        "osm_linked": len(osm_links),
        "rated_kw_rows": dict(sum((Counter(x.get("rated_rows", {})) for x in sites), Counter())),
        "lifecycle": dict(Counter(x["lifecycle"] for x in sites)),
        "link_distance_m_max": {
            k: C.rnd(max(v) * 1000, 1) if v else None for k, v in link_distances.items()
        },
    }
    return sites, stats


def lineage_check(sites: list[dict], inp: Any) -> dict[str, Any]:
    """Every source record appears exactly once across sites."""
    seen = {"BEE": Counter(), "OCM": Counter(), "OSM": Counter()}
    for s in sites:
        for src, ids in s["lineage"].items():
            seen[src].update(ids)
    expected = {
        "BEE": {r["site_id"] for r in inp.s19},
        "OCM": {r["record_id"] for r in inp.ocm},
        "OSM": {r["inventory_id"] for r in inp.s11},
    }
    out = {}
    for src, counts in seen.items():
        dup = sum(1 for v in counts.values() if v > 1)
        missing = len(expected[src] - set(counts))
        extra = len(set(counts) - expected[src])
        out[src] = {"expected": len(expected[src]), "duplicates": dup, "missing": missing, "extra": extra}
        if dup or missing or extra:
            raise C.EngineError(f"Lineage check failed for {src}: {out[src]}")
    return out


def supply_filter(sites: list[dict], definition: str, grade_a_only: bool = False) -> list[dict]:
    """Public supply under a definition: all_public, car_capable or dc_car."""
    out = []
    for s in sites:
        if s["access"] == "restricted":
            continue
        if grade_a_only and s["grade"] != "A":
            continue
        if definition == "all_public":
            pass
        elif definition == "car_capable":
            if not s["car_capable"]:
                continue
        elif definition == "dc_car":
            if not s["dc_car"]:
                continue
        else:
            raise C.EngineError(f"Unknown supply definition {definition}")
        out.append(s)
    return out


def summarise(sites: list[dict], stats: dict, lineage: dict, sensitivity: list[dict]) -> dict[str, Any]:
    grades = Counter(s["grade"] for s in sites)
    by_class_sites = Counter(c for s in sites for c in s["classes"])
    conn = Counter()
    chg = Counter()
    for s in sites:
        for k, v in s["connectors"].items():
            if v:
                conn[k] += v
        for k, v in s["chargers"].items():
            if v:
                chg[k] += v
    by_unit = defaultdict(lambda: Counter())
    for s in sites:
        key = s["unit_key"] or "unassigned"
        u = by_unit[key]
        u["sites"] += 1
        u[f"grade_{s['grade']}"] += 1
        u["car_capable_sites"] += int(s["car_capable"])
        u["dc_car_sites"] += int(s["dc_car"])
        for k, v in s["connectors"].items():
            if v:
                u[f"connectors_{k}"] += v
        if s["access"] != "restricted":
            for k, v in s["chargers"].items():
                if v:
                    u[f"public_chargers_{k}"] += v
    return {
        "sites": len(sites),
        "grades": dict(sorted(grades.items())),
        "sites_by_class": {c: by_class_sites.get(c, 0) for c in CLASS_ORDER},
        "listed_connectors_by_class": {c: conn.get(c, 0) for c in CLASS_ORDER},
        "listed_chargers_by_class": {c: chg.get(c, 0) for c in CLASS_ORDER},
        "charger_count_rule": "BEE: one charger per listed row (connectors sharing a cabinet count once, Design doc 3.3); OCM-only sites: listed connection quantity; OSM-only sites: unknown (not counted).",
        "car_capable_public_sites": len(supply_filter(sites, "car_capable")),
        "dc_car_public_sites": len(supply_filter(sites, "dc_car")),
        "restricted_access_sites": sum(1 for s in sites if s["access"] == "restricted"),
        "heavy_duty_screen_sites": sum(1 for s in sites if s["dc_rows_ge_heavy_duty"] >= 2),
        "ocm_reported_not_operational_crowd_sourced": sum(
            1 for s in sites if s["ocm_reported_status"] in ("Not Operational", "Temporarily Unavailable")
        ),
        "counting_units": {
            "bee_stations_distinct_station_key": len({k for s in sites for k in s.get("station_keys", [])}),
            "sites": len(sites),
            "chargers_listed": sum(chg.values()),
            "connectors_listed": sum(conn.values()),
            "note": "Station = BEE station_key; site = distinct coordinate (plus linked OCM/OSM records); charger = one BEE row or OCM connection; connector = BEE no_of_connector or OCM quantity.",
        },
        "status_ladder": {
            "listed": len(sites),
            "commissioned": None,
            "energised": None,
            "verified_working": 0,
            "crowd_reported_operational_ocm": sum(1 for s in sites if s["ocm_reported_status"] == "Operational"),
            "note": "No source records commissioning or energisation (null = unknown, not zero). No site is verified working; OCM statuses are crowd reports.",
        },
        "confidence_distribution": {
            q: C.rnd(C.quantile([s["confidence"]["combined"] for s in sites], q), 4) for q in (0.1, 0.25, 0.5, 0.75, 0.9)
        },
        "confidence_by_grade": {
            g: C.rnd(sum(s["confidence"]["combined"] for s in sites if s["grade"] == g) / max(1, grades.get(g, 0)), 4)
            for g in sorted(grades)
        },
        "build_stats": stats,
        "lineage_check": lineage,
        "radius_sensitivity": sensitivity,
        "by_unit": {k: dict(sorted(v.items())) for k, v in sorted(by_unit.items())},
        "status": C.DERIVED,
        "labels": [
            "Listed is not operational: no source records operating status for BEE rows; OCM status is crowd-sourced.",
            "A BEE row is a charger entry, not a station; sites are distinct coordinates (S19).",
            "Grades measure cross-source evidence, not reliability. OCM may copy other lists; independence is not proven.",
            "Connector classes use the connector standard only; BEE rating values have no stated unit.",
            "Source: Bureau of Energy Efficiency (BEE), Ministry of Power; Open Charge Map contributors (CC BY 4.0 / CC0 per record); OpenStreetMap contributors (ODbL).",
        ],
    }


SITE_COLUMNS = (
    "site_id", "lat", "lon", "grade", "sources", "classes", "car_capable", "dc_car", "access",
    "census_code", "unit_key", "connectors", "dc_rows_ge_heavy_duty", "cpo", "ocm_reported_status", "lineage",
    "chargers", "confidence",
)


def site_table(sites: list[dict]) -> dict[str, Any]:
    rows = []
    for s in sites:
        rows.append([
            s["site_id"], C.rnd(s["lat"], 6), C.rnd(s["lon"], 6), s["grade"], s["sources"], s["classes"],
            s["car_capable"], s["dc_car"], s["access"], s["census_code"], s["unit_key"],
            {k: v for k, v in sorted(s["connectors"].items())}, s["dc_rows_ge_heavy_duty"], s["cpo"],
            s["ocm_reported_status"], s["lineage"],
            {k: v for k, v in sorted(s["chargers"].items())},
            {k: v for k, v in s["confidence"].items() if k in ("existence", "public", "freshness", "working", "location", "combined")},
        ])
    return {"columns": list(SITE_COLUMNS), "rows": rows}


def run(inp: Any) -> tuple[list[dict], dict[str, Any], dict[str, Any]]:
    cfg = inp.cfg
    sites, stats = build_sites(inp)
    lineage = lineage_check(sites, inp)
    sens = []
    for r in cfg["supply"]["match_radius_m"]["sensitivity"]:
        alt, st = build_sites(inp, radius_m=r)
        sens.append({
            "radius_m": r,
            "ocm_linked_to_bee": st["ocm_linked_to_bee"],
            "osm_linked": st["osm_linked"],
            "sites": len(alt),
            "grade_A": sum(1 for s in alt if s["grade"] == "A"),
        })
    summary = summarise(sites, stats, lineage, sens)
    return sites, summary, site_table(sites)


def site_configuration_guns(cfg: dict) -> dict[str, float]:
    """Guns and rated kW of the planner's site configuration (planner.site_configuration, S52 BESCOM Configuration 1)."""
    import re

    kw = lambda t: float((re.search(r"(\d+(?:\.\d+)?)\s*kW", t["type"]) or [0, 0])[1])  # noqa: E731
    ev = cfg["planner"]["site_configuration"]["evse"]
    car = next((t for t in ev if t["type"].startswith("CCS")), None)
    lev = [t for t in ev if t["type"].startswith("LEV")]
    return {"dc": car["count"] if car else 1, "dc_kw": car["count"] * kw(car) if car else cfg["energy"]["charger_kw"]["dc_car"]["base"],
            "lev": sum(t["count"] for t in lev), "lev_kw": sum(t["count"] * kw(t) for t in lev)}


def apply_edits(sites: list[dict], edits: dict, candidates: dict[str, dict], cfg: dict) -> list[dict]:
    """Scenario edits on a copy of the listed sites (browser supply.edits with supply.editsOn): the source list is unchanged.

    removed: dropped. upgraded: one more car DC gun; its rated kW grows by the class base kW when the site has a rated DC
    figure (otherwise the class kW applies to every gun, as for any unrated site). added: a candidate premise built with the
    planner's site configuration with confidence 1, so its capacity weight is 1 (as the browser's conf 1)."""
    import copy

    removed, upgraded = set(edits.get("removed", [])), set(edits.get("upgraded", []))
    out = []
    for s in sites:
        if s["site_id"] in removed:
            continue
        if s["site_id"] in upgraded:
            s = copy.deepcopy(s)
            s["chargers"]["dc_car"] = (s["chargers"].get("dc_car") or 0) + 1
            if "dc_car" in s.get("rated_kw", {}):
                s["rated_kw"]["dc_car"] += cfg["energy"]["charger_kw"]["dc_car"]["base"]
            s["dc_car"] = s["car_capable"] = True
            s["classes"] = sorted(set(s["classes"]) | {"dc_car"})
        out.append(s)
    g = site_configuration_guns(cfg)
    for cid in edits.get("added", []):
        c = candidates.get(cid)
        if c is None:
            continue
        out.append({"site_id": f"USER-{cid}", "lat": c["lat"], "lon": c["lon"], "sources": [], "grade": "A", "access": "public_listed", "unit_key": c["unit_key"],
                    "chargers": {"lev": g["lev"], "dc_car": g["dc"]}, "rated_kw": {"lev": g["lev_kw"], "dc_car": g["dc_kw"]}, "classes": ["dc_car", "lev"],
                    "car_capable": True, "dc_car": True, "census_code": c.get("census_code"), "lifecycle": "scenario edit (not listed)",
                    "dc_rows_ge_heavy_duty": 0, "ocm_reported_status": None,
                    "confidence": {"existence": 1.0, "public": 1.0, "freshness": 1.0, "working": 1.0, "location": 1.0, "combined": 1.0},  # browser conf 1, listing weight 1
                    "connectors": {"lev": g["lev"], "dc_car": g["dc"]}})
    return out
