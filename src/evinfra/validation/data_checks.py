"""Validity checks for charger, geography, indicator, road, candidate, policy and selection data.

Read-only. Each function returns plain data (counts, lists) so tests and the audit report use
the same numbers. Judgement rules are stated in docstrings. Command line writes
data/interim/validation/data_check_results.json only:

    python src/evinfra/validation/data_checks.py
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from evinfra.analysis import build_charger_inventory as bci
from evinfra.analysis import build_district_table as bdt

ROOT = Path(__file__).resolve().parents[3]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
VAL = ROOT / "data" / "interim" / "validation"
S16 = ROOT / "data" / "interim" / "S16_bee_pcs_rows_all_states.csv"
S18 = PROC / "S18_karnataka_bee_pcs_rows.csv"
S19 = PROC / "S19_karnataka_bee_pcs_sites.csv"
S11 = PROC / "S11_karnataka_charger_inventory.csv"
S09 = PROC / "S09_karnataka_district_indicators.csv"
S09_DICT = PROC / "S09_karnataka_district_indicators_dictionary.csv"
S06 = RAW / "S06_idp_district_lgd_codes.csv"
S04 = RAW / "S04_census_2011_district_population_area.xlsx.xlsx"
S05 = RAW / "S05_osm_karnataka_major_roads_centers.geojson"
S23_ROADS = PROC / "S23_osm_ka_roads_major.geojson"
S23_FUEL = PROC / "S23_osm_ka_fuel.geojson"
CROSSWALK = ROOT / "configs" / "ka_rto_district_crosswalk.csv"
SLICE_PARAMS = ROOT / "configs" / "planning_slice_parameters.json"
SLICE_CODE = ROOT / "src" / "evinfra" / "scoring" / "build_karnataka_planning_slice.py"
SLICE_CANDIDATES = ROOT / "outputs" / "reports" / "planning_slice" / "candidates.csv"
SLICE_SENSITIVITY = ROOT / "docs" / "submission" / "planning_slice" / "sensitivity.csv"
BENGALURU_URBAN = "525"
INDIA_BBOX = (6.0, 38.0, 68.0, 98.0)  # lat min, lat max, lon min, lon max (approximate)
CENTROID_SNAP_M = 200.0
NEAR_DUP_M = 50.0
OBSOLETE = {"Bharat DC-001": "GB/T-based DC standard", "CHAdeMO": "CHAdeMO"}


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_geojson(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["features"]


# ---------------------------------------------------------------- chargers


def entry_counts(rows: list[dict]) -> dict:
    return {
        "entries": len(rows),
        "distinct_coordinates": len({(r["latitude"], r["longitude"]) for r in rows}),
    }


def coordinate_problems(rows: list[dict]) -> dict:
    """Rows with unparsable coordinates, (0,0), latitude == longitude, or outside a coarse
    India bounding box. Polygon checks for Karnataka are in S18's coordinate_status."""
    out = Counter()
    for r in rows:
        try:
            lat, lon = float(r["latitude"]), float(r["longitude"])
        except ValueError:
            out["unparsable"] += 1
            continue
        if lat == 0 and lon == 0:
            out["zero_zero"] += 1
        elif lat == lon:
            out["lat_equals_lon"] += 1
        elif not (INDIA_BBOX[0] <= lat <= INDIA_BBOX[1] and INDIA_BBOX[2] <= lon <= INDIA_BBOX[3]):
            out["outside_india_bbox"] += 1
    return dict(out)


def shared_coordinates(rows: list[dict]) -> dict:
    c = Counter((r["latitude"], r["longitude"]) for r in rows)
    shared = {k: v for k, v in c.items() if v > 1}
    return {
        "rows_sharing_a_coordinate": sum(shared.values()),
        "shared_coordinate_points": len(shared),
        "largest_groups": sorted(shared.values(), reverse=True)[:5],
    }


def polygon_centroids(polygons: list[dict]) -> list[tuple[str, float, float]]:
    """Area-weighted centroid of all rings of each Census 2011 district polygon."""
    out = []
    for p in polygons:
        a = cx = cy = 0.0
        for ring in p["rings"]:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True):
                c = x1 * y2 - x2 * y1
                a, cx, cy = a + c, cx + (x1 + x2) * c, cy + (y1 + y2) * c
        out.append((p["name"], cy / (3 * a), cx / (3 * a)))
    return out


def centroid_snaps(
    rows: list[dict], centroids: list[tuple], radius_m: float = CENTROID_SNAP_M
) -> list:
    """Rule used: a point within 200 m of a district polygon centroid is a possible
    'district centroid' placeholder. It is a flag for review, not proof of an error."""
    out = []
    for r in rows:
        lat, lon = float(r["latitude"]), float(r["longitude"])
        for name, clat, clon in centroids:
            d = bci.distance_m(lat, lon, clat, clon)
            if d <= radius_m:
                out.append((r["source_row_id"], name, round(d)))
    return out


def near_duplicates(rows: list[dict], radius_m: float = NEAR_DUP_M) -> dict:
    """Distinct coordinate points of the same operator (case-insensitive) within 50 m.
    Points at identical coordinates are counted by shared_coordinates instead."""
    pts = {(r["latitude"], r["longitude"], r["cpo_name"].strip().lower()) for r in rows}
    cell = defaultdict(list)
    for p in pts:
        cell[(round(float(p[0]) / 0.0005), round(float(p[1]) / 0.0005))].append(p)
    pairs, involved = 0, set()
    for (i, j), ks in cell.items():
        near = [k for di in (-1, 0, 1) for dj in (-1, 0, 1) for k in cell.get((i + di, j + dj), [])]
        for a in ks:
            for b in near:
                if (
                    a < b
                    and a[2] == b[2]
                    and bci.distance_m(float(a[0]), float(a[1]), float(b[0]), float(b[1]))
                    <= radius_m
                ):
                    pairs += 1
                    involved.update([a, b])
    return {"pairs": pairs, "points_involved": len(involved), "distinct_points": len(pts)}


def cross_source_matches(
    bee: list[dict], osm: list[dict], radius_m: float = NEAR_DUP_M
) -> list[dict]:
    """OSM records within 50 m of a BEE row; operator match = one name contains the other's
    first word (case-insensitive). Proximity alone is not a confirmed match."""
    out = []
    for o in osm:
        olat, olon = float(o["latitude"]), float(o["longitude"])
        label = " ".join(x for x in (o["operator"], o["brand"], o["name"]) if x).lower()
        best = None
        for r in bee:
            d = bci.distance_m(olat, olon, float(r["latitude"]), float(r["longitude"]))
            if d <= radius_m and (best is None or d < best[0]):
                best = (d, r)
        if best:
            cpo = best[1]["cpo_name"].lower()
            first = cpo.split()[0] if cpo else ""
            out.append(
                {
                    "osm": o["inventory_id"],
                    "bee_site": best[1]["site_id"],
                    "distance_m": round(best[0]),
                    "osm_label": label,
                    "bee_cpo": best[1]["cpo_name"],
                    "operator_match": bool(first) and first in label,
                }
            )
    return out


def connector_counts(rows: list[dict]) -> dict:
    """Charger-type labels as published, plus case-folded counts. GB/T (Bharat DC-001) and
    CHAdeMO are flagged as obsolete for current cars (assumption from market practice)."""
    raw = Counter(r["charger_type"] for r in rows)
    folded = Counter(r["charger_type"].strip().lower() for r in rows)
    case_variants = {
        k: sorted(v for v in raw if v.strip().lower() == k)
        for k in folded
        if len([v for v in raw if v.strip().lower() == k]) > 1
    }
    obsolete = {
        name: sum(
            n for k, n in raw.items() if k.lower().replace(" ", "") == name.lower().replace(" ", "")
        )
        for name in OBSOLETE
    }
    return {"labels": dict(raw.most_common()), "case_variants": case_variants, "obsolete": obsolete}


def swap_records(osm: list[dict]) -> list[dict]:
    return [
        {
            "id": r["inventory_id"],
            "name": r["name"] or r["operator"],
            "compat_motorcar": r["compat_motorcar"],
        }
        for r in osm
        if r["battery_swapping_tag"] == "yes"
    ]


def district_share(rows: list[dict], code: str, field: str) -> dict:
    n = sum(1 for r in rows if r[field] == code)
    located = sum(1 for r in rows if r[field])
    return {"count": n, "of": located, "share": round(n / located, 4)}


# ---------------------------------------------------------------- geography and indicators


def ka_districts() -> dict:
    spine = [r for r in read_csv(S06) if r["state_code"] == "29"]
    polys = bdt.read_boundaries(RAW / "district_boundaries" / bdt.BOUNDARIES.name, "29")
    open_rings = sum(1 for p in polys for ring in p["rings"] if ring[0] != ring[-1])
    no_census = [
        r["district_name"] for r in spine if r["census_2011_district_code"] in ("", "0", "None")
    ]
    return {
        "lgd_districts": len(spine),
        "census_2011_polygons": len(polys),
        "lgd_without_census_code": no_census,
        "open_rings": open_rings,
    }


def crosswalk_summary() -> dict:
    rows = read_csv(CROSSWALK)
    units = defaultdict(list)
    for r in rows:
        units[r["lgd_district_code"]].append(r["rto_code_vahan"])
    return {
        "rtos": len(rows),
        "status": dict(Counter(r["status"] for r in rows)),
        "unmapped": [r["rto_code_vahan"] for r in rows if not r["lgd_district_code"]],
        "combined_units": {k: v for k, v in units.items() if ";" in k},
        "units": len(units),
        "units_with_several_rtos": {k: len(v) for k, v in units.items() if len(v) > 1},
    }


def census_totals() -> dict:
    s09 = read_csv(S09)
    rows = [r for r in s09 if r["census_2011_population_total"]]
    state = next(
        r
        for r in bdt.read_xlsx_rows(S04)
        if r.get("A") == "29" and r.get("D") == "STATE" and r.get("F") == "Total"
    )
    return {
        "district_sum": sum(int(r["census_2011_population_total"]) for r in rows),
        "s04_state_total": int(state["K"]),
        "rural_plus_urban_mismatch": [
            r["lgd_district_name"]
            for r in rows
            if int(r["census_2011_population_rural"]) + int(r["census_2011_population_urban"])
            != int(r["census_2011_population_total"])
        ],
        "districts_without_census": [
            r["lgd_district_name"] for r in s09 if not r["census_2011_population_total"]
        ],
    }


def s09_dictionary() -> dict:
    s09, d = read_csv(S09), read_csv(S09_DICT)
    units = {x["column"]: x["unit"] for x in d}
    pct_over_100 = []
    blank_columns = []
    for c in s09[0]:
        vals = [r[c] for r in s09]
        if all(v == "" for v in vals):
            blank_columns.append(c)
            continue
        if units.get(c, "").startswith("%") and any(v and float(v) > 100 for v in vals):
            pct_over_100.append(c)
    return {
        "columns_match_dictionary": [x["column"] for x in d] == list(s09[0]),
        "percent_columns_over_100": pct_over_100,
        "entirely_blank_columns": blank_columns,
        "zero_valued_cells": {
            c: n for c in s09[0] if (n := sum(r[c] in ("0", "0.0") for r in s09))
        },
        "boundary_notes": {
            r["lgd_district_name"]: r["boundary_note"][:90] for r in s09 if r["boundary_note"]
        },
    }


# ---------------------------------------------------------------- roads and candidates


def roads() -> dict:
    s05 = load_geojson(S05)
    s23 = load_geojson(S23_ROADS)
    nh275 = [f for f in s23 if re.search(r"\bNH\s*-?\s*275\b", f["properties"].get("ref") or "")]
    return {
        "s05_geometry": dict(Counter(f["geometry"]["type"] for f in s05)),
        "s05_by_highway": dict(Counter(f["properties"].get("highway") for f in s05).most_common()),
        "s23_geometry": dict(Counter(f["geometry"]["type"] for f in s23)),
        "s23_by_highway": dict(Counter(f["properties"].get("highway") for f in s23).most_common()),
        "s23_nh275_ways": len(nh275),
    }


def fuel_brand_coverage(fuel: list[dict]) -> dict:
    labels = [
        (f["properties"].get("brand") or f["properties"].get("operator") or "").strip()
        for f in fuel
    ]
    return {"stations": len(labels), "no_brand_or_operator": sum(1 for x in labels if not x)}


def slice_candidate_categories() -> dict:
    rows = read_csv(SLICE_CANDIDATES)
    return {
        "candidates": len(rows),
        "category": dict(Counter(r["subsidy_category_modelled"] for r in rows)),
        "category_c_without_brand": sum(
            1 for r in rows if r["subsidy_category_modelled"] == "C" and not r["brand_or_operator"]
        ),
        "selected_category_c_without_brand": sum(
            1
            for r in rows
            if r["status"] == "selected"
            and r["subsidy_category_modelled"] == "C"
            and not r["brand_or_operator"]
        ),
    }


# ---------------------------------------------------------------- policy and selection


def subsidy_rules() -> dict:
    p = json.loads(SLICE_PARAMS.read_text(encoding="utf-8"))
    code = SLICE_CODE.read_text(encoding="utf-8")
    cfg = p["configuration"]
    return {
        "categories": {k: v for k, v in p["subsidy_categories"].items() if len(k) == 1},
        "category_a_modelled": "A" in p["subsidy_categories"],
        "category_c_evse_share": p["subsidy_categories"]["C"]["evse_share"],
        "benchmark_total_inr_lakh": round(
            cfg["upstream_benchmark_inr_lakh"] + cfg["evse_benchmark_inr_lakh"], 2
        ),
        "upstream_inr_lakh": cfg["upstream_benchmark_inr_lakh"],
        "evse_inr_lakh": cfg["evse_benchmark_inr_lakh"],
        "code_lines_applying_subsidy": [
            f"{n}: {line.strip()}"
            for n, line in enumerate(code.splitlines(), 1)
            if "_share" in line
        ],
    }


def selection_facts() -> dict:
    code = SLICE_CODE.read_text(encoding="utf-8").splitlines()
    sens = read_csv(SLICE_SENSITIVITY)
    return {
        "objective_sort_line": next(
            f"{n}: {line.strip()}"
            for n, line in enumerate(code, 1)
            if 'nearest_e4w_charger_km"])' in line and "sort" in line
        ),
        "unknown_blocks_line": next(
            f"{n}: {line.strip()}"
            for n, line in enumerate(code, 1)
            if 'c["e4w"] != "confirmed_not"' in line and "blocking" in line
        ),
        "budget_binding_by_variant": {r["variant"]: r["budget_binding"] for r in sens},
        "scenarios_in_slice": "none (single scenario; capacity not computed)",
    }


def main() -> int:
    s16, s18, s19, s11 = read_csv(S16), read_csv(S18), read_csv(S19), read_csv(S11)
    valid = [r for r in s18 if r["coordinate_status"] == "valid"]
    polys = bdt.read_boundaries(RAW / "district_boundaries" / bdt.BOUNDARIES.name, "29")
    results = {
        "chargers": {
            "s16_national": {**entry_counts(s16), "coordinate_problems": coordinate_problems(s16)},
            "s18_karnataka": {
                **entry_counts(s18),
                "station_keys": len({r["station_key"] for r in s18}),
                "coordinate_status": dict(Counter(r["coordinate_status"] for r in s18)),
                "district_check": dict(Counter(r["district_check"] for r in s18)),
                "shared": shared_coordinates(valid),
                "centroid_snaps": centroid_snaps(valid, polygon_centroids(polys)),
                "near_duplicates_same_operator": near_duplicates(valid),
                "connectors": connector_counts(s18),
                "operating_status_filled": sum(1 for r in s18 if r["operational_status"]),
                "govt_private": dict(Counter(r["govt_private"] for r in s18)),
                "bengaluru_urban_rows": district_share(
                    s18, BENGALURU_URBAN, "lgd_district_code_by_point"
                ),
                "bengaluru_urban_sites": district_share(
                    s19, BENGALURU_URBAN, "lgd_district_code_by_point"
                ),
            },
            "s19_sites": len(s19),
            "s11_osm": {
                "records": len(s11),
                "access_class": dict(Counter(r["access_class"] for r in s11)),
                "swap_records": swap_records(s11),
            },
            "cross_source_within_50m": cross_source_matches(valid, s11),
        },
        "geography": {**ka_districts(), "crosswalk": crosswalk_summary()},
        "indicators": {"census": census_totals(), "s09": s09_dictionary()},
        "roads": roads(),
        "candidates": {
            "s23_fuel_statewide": fuel_brand_coverage(load_geojson(S23_FUEL)),
            "slice": slice_candidate_categories(),
        },
        "policy": subsidy_rules(),
        "selection": selection_facts(),
    }
    VAL.mkdir(parents=True, exist_ok=True)
    (VAL / "data_check_results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(results, indent=1)[:6000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
