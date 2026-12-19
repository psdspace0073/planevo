"""Export the engine state the browser needs to recalculate scenarios live (dynamic engine).

    PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle            # write; refuse to replace a differing file
    PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle --check    # rebuild in memory and compare

Runs the existing stages 0-3 (ingest, supply, forecast, gaps) plus candidate generation and the
redundancy screen in memory, exactly as the pipeline does, and writes one deterministic JSON to
outputs/dynamic/engine_bundle.json. The bundle holds parameter-independent geometry and
evidence (sites, corridor samples, urban cells, settlements, candidates, units, forecast paths);
every parameter-dependent calculation is redone in the browser by src/engine/engine-core.js.
Nothing in outputs/prediction/ is read or written.

It also runs the interval-calibration study (register A8/H8): candidate P10-P90 methods are
scored with the same leakage-free protocol as Design doc test F, and the paths of the engine method
(pooled sqrt(h), reconciled) and of the previous method are both exported, so the officer can switch.
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import decision, forecast, gaps, geo, ingest, planner, requirements, supply

OUT_PATH = C.ROOT / "outputs" / "dynamic" / "engine_bundle.json"
CHARGER_CLASSES = ("lev", "ac_car", "dc_car", "car_untyped", "legacy_dc", "unknown")
SOURCE_BITS = {"BEE": 1, "OCM": 2, "OSM": 4}
COVERAGE_TARGET = 0.8


# ---------------------------------------------------------------------- interval calibration (A8)
def conformal_quantile(values: list[float], level: float) -> float:
    """Finite-sample split-conformal quantile: the ceil((n + 1) level)-th smallest value."""
    v = sorted(values)
    k = min(len(v), math.ceil((len(v) + 1) * level))
    return v[k - 1]


def _bounds(method: str, hist_h: list[float], pool: list[float], h: int, aci_level: float) -> tuple[float, float]:
    if method == "empirical_q10_q90":
        return C.quantile(hist_h, 0.1), C.quantile(hist_h, 0.9)
    if method == "conformal_per_horizon":
        c = C.quantile(hist_h, 0.5)
        w = conformal_quantile([abs(e - c) for e in hist_h], COVERAGE_TARGET)
        return c - w, c + w
    m = C.quantile(pool, 0.5)
    w = conformal_quantile([abs(e - m) for e in pool], aci_level if method.startswith("aci") else COVERAGE_TARGET)
    if method == "conformal_pooled_sqrt_h":
        c = C.quantile(hist_h, 0.5)  # centred on the engine's own P50; only the width changes
        return c - w * math.sqrt(h), c + w * math.sqrt(h)
    return (m - w) * math.sqrt(h), (m + w) * math.sqrt(h)  # pooled centre (and ACI variants)


METHODS = ("empirical_q10_q90", "conformal_per_horizon", "conformal_pooled_sqrt_h", "pooled_centre_sqrt_h",
           "aci_gamma_0.005", "aci_gamma_0.01")


def interval_study(months: list[str], y: list[float], selected: str, models: dict, cfg: dict) -> dict[str, Any]:
    """Coverage and Winkler score of each P10-P90 method under the Design doc test F protocol.

    Origin o's interval at horizon h uses only errors whose target month is on or before o; an
    evaluation needs >= 6 such errors at the same horizon (identical to forecast.range_honesty).
    ACI (adaptive conformal inference, Gibbs and Candes 2021) updates its level online from the
    outcomes revealed so far.
    """
    horizons = cfg["forecast"]["horizons"]
    idx = {m: i for i, m in enumerate(months)}
    origins = C.month_range(C.month_add(months[0], 23), cfg["forecast"]["origins"]["last"])
    errs, preds = {}, {}
    for o in origins:
        n = idx[o] + 1
        fc = forecast.predict(selected, models, y[:n], months[:n], horizons)
        for h in range(1, horizons + 1):
            t = C.month_add(o, h)
            if t in idx:
                preds[(o, h)] = fc[h - 1]
                errs[(o, h)] = math.log(max(y[idx[t]], 1.0) / max(fc[h - 1], 1.0))
    out = {}
    for method in METHODS:
        gamma = float(method.split("_")[-1]) if method.startswith("aci") else 0.0
        alpha = 1 - COVERAGE_TARGET
        issued: dict[tuple[str, int], tuple[float, float, float]] = {}
        inside = total = 0
        winkler = width = 0.0
        by_h = defaultdict(lambda: [0, 0])
        for o in origins:
            for key in sorted(issued):
                if C.month_add(*key) == o:
                    lo, hi, a = issued.pop(key)
                    alpha += gamma * ((1 - COVERAGE_TARGET) - (0 if lo <= a <= hi else 1))
            pool = [e / math.sqrt(h2) for (o2, h2), e in errs.items() if C.month_add(o2, h2) <= o]
            for h in range(1, horizons + 1):
                if (o, h) not in preds:
                    continue
                hist = [e for (o2, h2), e in errs.items() if h2 == h and C.month_add(o2, h2) <= o]
                if len(hist) < 6:
                    continue
                lo_e, hi_e = _bounds(method, hist, pool, h, min(0.999, max(0.0, 1 - alpha)))
                p = preds[(o, h)]
                lo, hi = p * math.exp(lo_e), p * math.exp(hi_e)
                a = y[idx[C.month_add(o, h)]]
                issued[(o, h)] = (lo, hi, a)
                ok = lo <= a <= hi
                inside += ok
                total += 1
                by_h[h][0] += ok
                by_h[h][1] += 1
                width += (hi - lo) / a
                winkler += ((hi - lo) + (2 / (1 - COVERAGE_TARGET)) * ((lo - a) if a < lo else (a - hi) if a > hi else 0.0)) / a
        out[method] = {"evaluations": total, "inside": inside, "coverage": C.rnd(inside / total, 4),
                       "mean_relative_width": C.rnd(width / total, 4), "mean_relative_winkler": C.rnd(winkler / total, 4),
                       "coverage_by_horizon": {str(h): f"{v[0]}/{v[1]}" for h, v in sorted(by_h.items())}}
    return {
        "protocol": "Design doc test F: each interval uses only errors with target month <= its origin; >= 6 errors per horizon; 80% target",
        "methods": out,
        "caveat": "These methods were compared on the same 126 evaluations they are scored on (selection effect); 13 origins only. "
                  "The engine method (forecast.interval.method) was chosen on a separate 2019-2024 selection period; see "
                  "outputs/forecast/forecast_method_study.json.",
    }


def with_engine_method(study: dict, rh: dict) -> dict:
    """Add the engine's own test F result (forecast.range_honesty, same 126 pairs) to the study."""
    engine = {"evaluations": rh["evaluations"], "inside": rh["inside"], "coverage": rh["coverage"],
              "mean_relative_width": rh.get("mean_relative_width"), "mean_relative_winkler": None,
              "coverage_by_horizon": {h: f"{v['inside']}/{v['n']}" for h, v in rh["coverage_by_horizon"].items()}}
    return {**study, "methods": {**study["methods"], rh["method"]: engine},
            "chosen_for_dynamic_engine": rh["method"],
            "selection_rule": "engine default (forecast.interval.method), chosen by the lowest log interval score on a 2019-2024 "
                              "selection period with no target month in common with test F",
            "acceptance_target_register_A8": "75-85% rolling-origin coverage",
            "meets_register_target": 0.75 <= rh["coverage"] <= 0.85}


def series_paths(res: dict, prev: dict, exp: dict) -> dict[str, Any]:
    """Monthly band and cumulative-flow band of the engine method, of the previous method and of the experimental
    pooled_level method (browser options)."""
    rows = [[p["month"], p["p10"], p["p50"], p["p90"], p["cum_p10"], p["cum_p50"], p["cum_p90"],
             q["p10"], q["p50"], q["p90"], q["cum_p10"], q["cum_p50"], q["cum_p90"],
             x["p10"], x["p50"], x["p90"], x["cum_p10"], x["cum_p50"], x["cum_p90"]]
            for p, q, x in zip(res["forecast"], prev["forecast"], exp["forecast"])]
    return {"columns": ["month", "p10", "p50", "p90", "cum_p10", "cum_p50", "cum_p90",
                        "prev_p10", "prev_p50", "prev_p90", "prev_cum_p10", "prev_cum_p50", "prev_cum_p90",
                        "exp_p10", "exp_p50", "exp_p90", "exp_cum_p10", "exp_cum_p50", "exp_cum_p90"], "rows": rows,
            "note": "cum_* = forecast registrations from the month after the last observation to this month (quantiles of the "
                    "cumulative total, not sums of monthly quantiles); prev_* = previous method (empirical_by_horizon, no reconciliation); "
                    "exp_* = experimental pooled_level intervals (same P50 and reconciliation as the engine; wider bands on average)."}


# ---------------------------------------------------------------------- geometry helpers
def simplify(ring: list, tol: float) -> list:
    """Douglas-Peucker on a lon/lat ring (degrees); keeps the closing point."""
    if len(ring) < 5:
        return ring
    keep = [False] * len(ring)
    keep[0] = keep[-1] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = ring[a][:2], ring[b][:2]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy) or 1e-12
        best, idx = -1.0, None
        for i in range(a + 1, b):
            x, y = ring[i][:2]
            d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm if (dx or dy) else math.hypot(x - x1, y - y1)
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [[C.rnd(p[0], 4), C.rnd(p[1], 4)] for p, k in zip(ring, keep) if k]


def corridors_near(points: list[tuple[float, float]], samples: list[dict], corr_idx: dict, buf: float) -> list[list[int]]:
    """For each point, the corridor indices with a road sample within buf km (supply-independent)."""
    from evinfra.prediction import geo

    idx = geo.SpatialIndex([(s["lat"], s["lon"]) for s in samples])
    return [sorted({corr_idx[samples[j]["corridor"]] for j, _ in idx.within(lat, lon, buf)}) for lat, lon in points]


def road_offsets(points: list[tuple[float, float]], on: list[list[int]], inp: Any, cfg: dict, corridors: list[str]) -> list[list]:
    """Per point and per corridor in `on`: [signed offset in m, bearing in deg, 1 if that line is a motorway] of the nearest road line.

    Positive = left of the line's direction. India drives on the left, so a premise left of a travel direction is on the
    side of traffic moving that way; the browser turns this into the direction served once a section is chosen.
    Uses the full S23 NH/SH lines, not the 1 km samples. [] when no line lies in the neighbouring 0.02 deg cells."""
    idx = {c: i for i, c in enumerate(corridors)}
    cells: dict[tuple[int, int, int], list] = defaultdict(list)
    size = 0.02
    for f in inp.roads:
        p = f["properties"]
        key = gaps.corridor_key(p.get("ref"), cfg["norms"]["road_ref_pattern"])
        if key not in idx or p.get("@outside_admin_boundary") or str(p.get("highway", "")).endswith("_link"):
            continue
        for a, b in zip(f["geometry"]["coordinates"], f["geometry"]["coordinates"][1:]):
            seg = (a[0], a[1], b[0], b[1], int(p.get("highway") == "motorway"))
            for cx in range(math.floor(min(a[0], b[0]) / size), math.floor(max(a[0], b[0]) / size) + 1):
                for cy in range(math.floor(min(a[1], b[1]) / size), math.floor(max(a[1], b[1]) / size) + 1):
                    cells[idx[key], cx, cy].append(seg)
    out = []
    for (lat, lon), cs in zip(points, on):
        px, py = geo.project(lat, lon)
        k = math.cos(math.radians(lat)) / math.cos(math.radians(15.0))  # local east-west scale of geo.project
        row = []
        for c in cs:
            best = None
            for cx in range(math.floor(lon / size) - 1, math.floor(lon / size) + 2):
                for cy in range(math.floor(lat / size) - 1, math.floor(lat / size) + 2):
                    for x1, y1, x2, y2, mw in cells.get((c, cx, cy), ()):
                        (ax, ay), (bx, by) = geo.project(y1, x1), geo.project(y2, x2)
                        ax, ay, bx, by = (ax - px) * k, ay - py, (bx - px) * k, by - py
                        dx, dy = bx - ax, by - ay
                        n = dx * dx + dy * dy
                        if n == 0:
                            continue
                        t = max(0.0, min(1.0, -(ax * dx + ay * dy) / n))
                        d = math.hypot(ax + t * dx, ay + t * dy)
                        if best is None or d < best[0]:
                            # cross product of the line direction and the vector to the point: > 0 = point is on the left
                            best = (d, dx * -ay - dy * -ax, math.degrees(math.atan2(dx, dy)) % 360, mw)
            row.append([] if best is None else [round(math.copysign(best[0] * 1000, best[1])), round(best[2]) % 360, best[3]])
        out.append(row)
    return out


# ---------------------------------------------------------------------- bundle
def demand_evidence(cfg: dict, root: Path = C.ROOT) -> dict[str, Any] | None:
    """S46 parameter table and checks for the workspace's Validation tab (None if S46 is not built)."""
    path, summ = root / cfg["inputs"]["S46_parameters"], root / cfg["inputs"]["S46_summary"]
    if not path.exists() or not summ.exists():
        return None
    rows = C.read_csv(path)
    s = json.loads(summ.read_text(encoding="utf-8"))
    keep = ("parameter", "segment", "low", "base", "high", "unit", "basis", "source", "previous_low", "previous_base", "previous_high", "previous_basis", "notes")
    return {"parameters": [{k: r[k] for k in keep} for r in rows],
            "pre2022": {k: s["registered_stock_before_2022"][k] for k in ("statewide_total_2003_2021", "by_segment", "note")},
            "category_checks": s["segments"]["category_checks_2022_01_to_2026_09"],
            "energy_per_km_matched_share": {k: v["matched_share"] for k, v in s["energy_per_km"].items()},
            "still_assumptions": s["still_assumptions"],
            "survey": s["survey"]}


S68_CAND = ["kptcl_km", "kptcl_kv", "kptcl_proposed_km", "kptcl_any_km", "dt_m", "dt_rating", "dt_rated_m",
            "escom", "escom_section", "ulb", "kiadb_estate", "dt_section_dts"]
# S69 context per candidate (planner.S69_FIELDS); appended after S68_CAND
S69_CAND = ["govt_land_pct", "ug11kv_m", "ug11kv_feeder", "ipds_dt_m", "govt_building_m", "hub_m", "hub_kind",
            "nres_2020", "nres_2010", "smod"]


def simplify(ring: list, tol: float) -> list:
    """Douglas-Peucker on a closed ring in degrees (map display only; never used in calculations)."""
    if len(ring) <= 5:
        return ring
    # a closed ring's ends coincide, so anchor the split at the vertex farthest from the start
    far = max(range(len(ring)), key=lambda i: (ring[i][0] - ring[0][0]) ** 2 + (ring[i][1] - ring[0][1]) ** 2)
    keep, stack = {0, far, len(ring) - 1}, [(0, far), (far, len(ring) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = ring[a][:2], ring[b][:2]
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1e-12
        best, idx = 0.0, None
        for i in range(a + 1, b):
            d = abs(dy * (ring[i][0] - x1) - dx * (ring[i][1] - y1)) / n
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol:
            keep.add(idx)
            stack += [(a, idx), (idx, b)]
    out = [ring[i] for i in sorted(keep)]
    return out if len(out) >= 4 else ring


def phase1_layers(inp: Any, cfg: dict, root: Path) -> dict | None:
    """S68 K-GIS layers for the map (display) and provenance; the engine uses the candidate and cell columns."""
    if not getattr(inp, "s68", None):
        return None
    s = json.loads(C.input_path(cfg, "S68_summary", root).read_text(encoding="utf-8"))["outputs"]

    def polys(layer, fields):
        out = []
        for x0, y0, x1, y1, rings, _, props in layer.items:
            out.append([*(props.get(f) for f in fields),
                        [[[round(x, 5), round(y, 5)] for x, y in simplify(r, 0.0003)] for r in rings]])
        return out
    kp = sorted(inp.s68["kptcl"], key=lambda r: (r["status"], r["voltage_kv"], r["lat"], r["lon"]))
    return {
        "kptcl": {"columns": ["lat", "lon", "voltage_kv", "proposed", "name"],
                  "rows": [[r["lat"], r["lon"], r["voltage_kv"], int(r["status"] == "proposed"), r["name"]] for r in kp],
                  "limitations": s["S68_kptcl_substations.csv"]["limitations"]},
        "ulb": {"columns": ["name", "town_type", "rings"], "rows": polys(inp.s68["ulb"], ["name", "town_type"]),
                "limitations": s["S68_ulb_towns.geojson"]["limitations"]},
        "kiadb": {"columns": ["name", "rings"], "rows": polys(inp.s68["kiadb"], ["name"]),
                  "limitations": s["S68_kiadb_industrial_areas.geojson"]["limitations"]},
        "dt": {"rows": s["S68_bescom_distribution_transformers.csv"]["rows"],
               "limitations": s["S68_bescom_distribution_transformers.csv"]["limitations"]},
        "escom": {"limitations": s["S68_escom_sections.geojson"]["limitations"]},
        **(phase1_context_layers(inp, cfg, root) if getattr(inp, "s69", None) else {}),
        "display_note": "Polygons simplified (Douglas-Peucker, 0.0003 deg, about 30 m) for display only; calculations use the full S68 geometry.",
        "source": "S68 K-GIS (KSRSAC) layers retrieved 2026-12-10; reuse terms not stated (to be confirmed with KSRSAC)",
    }


def assembly_layer(inp: Any, cfg: dict, root: Path) -> dict:
    """S70 Assembly Constituency outlines for the map. Geography only: no engine stage reads them and no
    registration, demand or charger value is assigned to a constituency."""
    for k in ("S70_assembly", "S70_summary"):
        inp.paths[k] = C.input_path(cfg, k, root)
    s = json.loads(inp.paths["S70_summary"].read_text(encoding="utf-8"))
    rows = []
    for f in C.read_geojson_features(inp.paths["S70_assembly"]):
        p = f["properties"]
        rows.append([p["AC_NAME"], p["AC_CODE"], p["PC_CODE"],
                     [simplify(r, 0.0006) for poly in f["geometry"]["coordinates"] for r in poly]])
    return {"columns": ["name", "ac_code", "pc_code", "rings"], "rows": sorted(rows, key=lambda r: r[1]),
            "display_note": "Outlines simplified (0.0006 deg, about 65 m) for display only.",
            "source": "S70 K-GIS (KSRSAC) Assembly Constituency boundaries, exported 2020-09-18, retrieved 2026-12-13",
            "licence": s["licence"], "vintage": s["vintage"], "limitations": s["limitations"]}


def phase1_context_layers(inp: Any, cfg: dict, root: Path) -> dict:
    """S69 display layers and district context: K-GIS public premises, GHSL non-residential built-up (2 km grid),
    district economy (Economic Survey 2025-26). Context only: none of these sets a demand value."""
    s = json.loads(C.input_path(cfg, "S69_summary", root).read_text(encoding="utf-8"))["outputs"]
    pub = sorted(inp.s69["public"], key=lambda r: r["candidate_id"])
    grid = [[float(r["lat"]), float(r["lon"]), int(r["nres_m2_2020"]), int(r["nres_m2_2010"])] for r in inp.s69["nres_grid"]]
    num = lambda v, t=float: None if v in (None, "") else t(v)
    eco = [[r["lgd_district_code"], r["district"], num(r["gddp_share_pct"]), num(r["agriculture_share_pct"]),
            num(r["industry_share_pct"]), num(r["services_share_pct"]), num(r["per_capita_income_rs"], int),
            num(r["msme_units_dec2025"], int), num(r["msme_employment_dec2025"], int)] for r in inp.s69["economy"]]
    return {
        "public_premises": {"columns": ["id", "lat", "lon", "kind", "name", "operator"],
                            "rows": [[r["candidate_id"], r["lat"], r["lon"], r["kind"], r["name"] or None, r["operator"] or None] for r in pub],
                            "limitations": s["S69_kgis_public_candidates.csv"]["limitations"]},
        "nres_grid": {"columns": ["lat", "lon", "nres_m2_2020", "nres_m2_2010"], "grid_km": 2, "rows": grid,
                      "limitations": s["S69_ghsl_nres_grid2km.csv"]["limitations"]},
        "economy": {"columns": ["lgd", "district", "gddp_share_pct", "agri_pct", "industry_pct", "services_pct",
                                "per_capita_income_rs", "msme_units", "msme_employment"], "rows": eco,
                    "source": "Economic Survey of Karnataka 2025-26 (DES): Table 1.9 (2024-25, current prices) and Table 8.7 (Udyam, Dec 2025)",
                    "limitations": s["S69_district_economy.csv"]["limitations"]},
        "context_limitations": s["S69_point_context.csv"]["limitations"],
        "urban_smod": {"cells": s["S69_ghsl_urban_cells.csv"]["rows"], "by_class": s["S69_ghsl_urban_cells.csv"]["by_class"],
                       "limitations": s["S69_ghsl_urban_cells.csv"]["limitations"]},
        "source69": "S69: K-GIS (KSRSAC, reuse terms not stated), GHSL R2023A (EC JRC, CC BY 4.0), DES Economic Survey 2025-26",
    }


def build_bundle(root: Path = C.ROOT) -> dict[str, Any]:
    cfg = C.load_config()
    inp = ingest.Inputs(cfg, root)
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    gp, pin = gaps.run(inp, sites)
    cands, excluded = planner.build_candidates(inp, cfg, sites)
    # the bundle always carries every premise type (K-GIS S69, commercial S72) so the browser can switch them on; at the
    # default (planner.premise_types = the four OSM types) they are not selected there and absent from every Python output
    cands_all, excluded_all = cands, excluded
    every = list(cfg["planner"]["premise_types"]["types"])
    if set(cfg["planner"]["premise_types"]["value"]) != set(every):
        cfg_k = copy.deepcopy(cfg)
        cfg_k["planner"]["premise_types"]["value"] = every
        cfg_k["planner"].setdefault("locks", {})["excluded"] = []  # officer exclusions are a browser scenario setting
        cands_all, excluded_all = planner.build_candidates(inp, cfg_k, sites)
        assert [c["candidate_id"] for c in cands_all[:len(cands)]] == [c["candidate_id"] for c in cands]
    # premises left out for public-access reasons travel along, marked, so the browser can show why and take an evidenced override
    left_out = list(inp.ineligible_candidates)
    cands_all = [*cands_all, *left_out]
    planner.build_candidates(inp, cfg, sites)  # leave inp in the state of the configured candidate set
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    weightings = list(gp["g4_resilience"]["single_site_removal"]["top_critical_sites_by_weighting"])
    red_by = {b: decision.redundancy_candidates(cfg, gp, pin, cands, unit_demand, b) for b in weightings}
    red = red_by[cfg["access"]["settlement_weighting"]["value"]]

    models = forecast.model_functions(cfg)
    months, y = forecast.monthly_series(inp.s35)
    horizons = cfg["forecast"]["horizons"]
    state = fc["statewide"]
    study = with_engine_method(interval_study(months, y, state["selected_model"], models, cfg), state["range_honesty"])
    prev_cfg = json.loads(json.dumps(cfg))
    prev_cfg["forecast"]["interval"]["method"]["value"] = "empirical_by_horizon"
    prev_cfg["forecast"]["reconciliation"]["value"] = "none"
    inp.cfg = prev_cfg
    fc_prev = forecast.run(inp)
    exp_cfg = json.loads(json.dumps(cfg))  # experimental interval option: only forecast.interval.method differs
    exp_cfg["forecast"]["interval"]["method"]["value"] = "pooled_level"
    inp.cfg = exp_cfg
    fc_exp = forecast.run(inp)
    inp.cfg = cfg
    study["methods"]["pooled_level (experimental)"] = with_engine_method(study, fc_exp["statewide"]["range_honesty"])["methods"]["pooled_level"]
    # pre-2022 registered stock (S46), always exported so the browser can switch demand.fleetBasis
    cfg_stock = {**cfg, "energy": {**cfg["energy"], "fleet_basis": {**cfg["energy"]["fleet_basis"], "value": "registered_stock"}}}
    pre_state, pre_unit = requirements.pre2022_stock(inp, cfg_stock)
    pre_months = [f"{y}-{m:02d}" for y in range(2003, 2022) for m in range(1, 13)]
    pm_idx = {m: i for i, m in enumerate(pre_months)}
    seg_of_class = {c: s_ for s_, v in C.segment_items(cfg) for c in v["classes"]}
    pre_monthly = {s_: [0] * len(pre_months) for s_, _ in C.segment_items(cfg)}
    for r in inp.pre2022_state:
        if r["vehicle_class"] in seg_of_class:
            pre_monthly[seg_of_class[r["vehicle_class"]]][pm_idx[C.month_key(r["month_end_date"])]] += int(r["bev_registrations"])
    seg_series = {}
    for seg, spec in C.segment_items(cfg):
        _, ys = forecast.monthly_series(inp.s35, classes=set(spec["classes"]), months=months)
        res = fc["segments"][seg]
        seg_series[seg] = {"family": spec["charger_family"], "public_planning": spec["public_planning"],
                           "classes": spec["classes"], "observed_monthly": ys,
                           "observed_cumulative": res["observed_cumulative_from_2022_01"],
                           "registered_before_2022": int(pre_state.get(seg, 0)), "pre2022_monthly": pre_monthly[seg],
                           "selected_model": res["selected_model"], **series_paths(res, fc_prev["segments"][seg], fc_exp["segments"][seg])}

    units_meta = fc["district_units"]["units"]
    unit_keys = sorted(units_meta)
    uidx = {u: i for i, u in enumerate(unit_keys)}
    cum, share = requirements.unit_segment_tables(inp, cfg, months)
    segs = list(seg_series)
    units = [{
        "key": u, "name": units_meta[u]["name"], "rtos": units_meta[u]["rtos"],
        "crosswalk_basis": units_meta[u]["crosswalk_basis"],
        "cumulative_by_segment": [C.rnd(cum.get((u, s), 0.0), 0) for s in segs],
        "share_by_segment": [C.rnd(share.get((u, s), 0.0), 6) for s in segs],
        "pre2022_by_segment": [int(pre_unit.get((u, s), 0)) for s in segs],
        "last_12_months": units_meta[u]["observed_last_12_months"],
        "next_12_months": [units_meta[u][f"next_12_months_{q}"] for q in ("p10", "p50", "p90")],
        "next_12_months_prev": [fc_prev["district_units"]["units"][u][f"next_12_months_{q}"] for q in ("p10", "p50", "p90")],
        "next_12_months_exp": [fc_exp["district_units"]["units"][u][f"next_12_months_{q}"] for q in ("p10", "p50", "p90")],
        "local_growth_factor": units_meta[u]["local_growth"]["factor"], "local_growth_class": units_meta[u]["local_growth"]["class"],
    } for u in unit_keys]

    c2u = inp.census_to_unit()
    districts = [{"census_code": p["census_code"], "name": p["name"], "unit": uidx.get(c2u.get(p["census_code"]), -1),
                  "rings": [simplify(r, 0.004) for r in p["rings"]]} for p in inp.districts.polygons]

    corridors = sorted({s["corridor"] for s in pin["samples"]})
    corr_idx = {c: i for i, c in enumerate(corridors)}
    buf = cfg["norms"]["corridor_buffer_km"]["value"]
    samples = pin["samples"]
    site_corr = corridors_near([(s["lat"], s["lon"]) for s in sites], samples, corr_idx, buf)
    cand_corr = corridors_near([(c["lat"], c["lon"]) for c in cands_all], samples, corr_idx, buf)
    hd_min = cfg["norms"]["heavy_duty_min_rating_value"]["value"]

    site_cols = ["id", "lat", "lon", "grade", "access", "sources", "unit", "confidence", "is_car_capable", "is_dc_car",
                 *CHARGER_CLASSES, "corridors", "heavy_duty_screen", "census_code", "rated_kw", "lifecycle", "listing_weight",
                 "osm_substation_km", "kptcl_km", "escom", "escom_section"]
    # distance screens for upgrades of existing sites, as planner.build_candidates computes them for premises
    subs = [f for f in inp.power_points if f["properties"].get("power") == "substation" and not f["properties"].get("@outside_admin_boundary")]
    sub_idx = geo.SpatialIndex([(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]) for f in subs])
    s68 = getattr(inp, "s68", None)
    kp_idx = geo.SpatialIndex([(r["lat"], r["lon"]) for r in s68["kptcl"] if r["status"] == "existing"]) if s68 else None

    def near(index, s):
        hit = index.nearest(s["lat"], s["lon"], max_km=100) if index else None
        return C.rnd(hit[1], 3) if hit else None
    lw = cfg["energy"]["capacity_model"]["listing_weight"]["components"]
    site_rows = []
    for s, oc in zip(sites, site_corr):
        site_rows.append([s["site_id"], s["lat"], s["lon"], s["grade"], s["access"],
                          sum(SOURCE_BITS[x] for x in s["sources"]), uidx.get(s["unit_key"], -1),
                          s["confidence"]["combined"], int(s["car_capable"]), int(s["dc_car"]),
                          *[(-1 if s["chargers"].get(k) is None and k in s["chargers"] else int(s["chargers"].get(k) or 0))
                            for k in CHARGER_CLASSES],
                          oc, int((s.get("dc_rows_ge_heavy_duty") or 0) >= 2), s["census_code"],
                          [s["rated_kw"].get(k) if "rated_kw" in s else None for k in CHARGER_CLASSES], s["lifecycle"],
                          math.prod(s["confidence"][k] for k in lw),  # capacity weight, as requirements.site_weight
                          near(sub_idx, s), near(kp_idx, s), *((lambda e: (e.get("escom"), e.get("section")))((s68["escom"].locate(s["lat"], s["lon"]) if s68 else None) or {}))])
    basis_list = sorted({c["category_basis"] for c in cands_all})
    cand_cols = ["id", "osm_id", "kind", "name", "lat", "lon", "category", "basis", "nearest_car_site_km",
                 "nearest_substation_km", "unit", "corridors", "census_code", *S68_CAND, *S69_CAND, "access_status", "access_code", "access_reason",
                 "footprint_m2", "hosting_status", "same_premise_as"]
    cand_rows = [[c["candidate_id"], c["osm_id"], c["kind"], c["name"], c["lat"], c["lon"],
                  c["category"], basis_list.index(c["category_basis"]), c["nearest_car_site_km"],
                  c["nearest_substation_km"], uidx.get(c["unit_key"], -1), oc, c["census_code"], *[c.get(k) for k in S68_CAND],
                  *[c.get(k) for k in S69_CAND], c["eligibility"], c["eligibility_code"], c["eligibility_reason"],
                  c.get("footprint_m2"), c.get("hosting_status"), c.get("same_premise_as")]
                 for c, oc in zip(cands_all, cand_corr)]
    places = sorted({p["place"] or "" for p in pin["settlements"]})
    # weight = the active access.settlement_weighting; place_weight and population (S37, estimate) let the browser
    # switch weightings without a rebuild. population is null only when S37 is not loaded.
    settle_rows = [[p["lat"], p["lon"], p["weight"], places.index(p["place"] or ""),
                    uidx.get(p["unit_key"], -1), p["name"] if p["place"] in ("city", "town") else None,
                    p["place_weight"], None if p["population"] is None else C.rnd(p["population"], 1),
                    None if p["population_raw"] is None else C.rnd(p["population_raw"], 1)]
                   for p in pin["settlements"]]
    pop_grid = None
    if inp.settlement_population is not None:
        grid_rows = C.read_csv(C.input_path(cfg, "S37_population_grid", root))
        s37 = inp.s37_summary
        pop_grid = {"columns": ["lat", "lon", "population", "population_raw"], "grid_km": float(grid_rows[0]["grid_km"]) if grid_rows else None,
                    "rows": [[float(r["lat"]), float(r["lon"]), C.rnd(float(r["population_2025_census_scaled"]), 0), C.rnd(float(r["population_2025"]), 0)] for r in grid_rows],
                    "census_scaled": {k: s37["census_scaled"][k] for k in ("method", "why", "statewide_ratio_worldpop_to_census_2011", "factor_min", "factor_max")},
                    "source": {k: s37["raster"][k] for k in ("path", "sha256", "resolution", "year", "epsg")},
                    "licence": s37["source"]["licence"], "nature": s37["source"]["nature"],
                    "totals": {k: s37["totals"][k] for k in ("population_inside_state", "allocated", "unallocated")},
                    "settlements_without_population": s37["settlements"]["without_population"],
                    "validation": {"district_ratio_2025_to_2011": s37["validation"]["district_ratio_2025_to_2011"],
                                   "districts": s37["validation"]["districts"],
                                   "osm_population_tags": s37["validation"]["osm_population_tags"],
                                   "conservation_ok": s37["conservation"]["ok"]}}
    cell_rows = [[c[0], c[1], v["amenities"], int(v["city_town"]), v["anchor_km"],
                  uidx.get(c2u.get(pin["cell_district"][c]), -1), None if "ulb" not in v else int(v["ulb"] is not None),
                  v.get("smod")]
                 for c, v in sorted(pin["cells"].items())]
    # full-precision coordinates and lengths so the browser engine can reproduce the Python results exactly
    sample_rows = [[s["lat"], s["lon"], s["len_km"], corr_idx[s["corridor"]], uidx.get(c2u.get(d), -1)]
                   for s, d in zip(samples, pin["sample_district"])]
    motorways = {f["properties"].get("@id") for f in inp.roads if f["properties"].get("highway") == "motorway"}  # access-controlled roads
    crit = [{"site_id": c["site_id"], "lat": C.rnd(c["lat"], 6), "lon": C.rnd(c["lon"], 6),
             "dependent_settlements": c["dependent_settlements"], "dependent_towns_cities": c["dependent_towns_cities"]}
            for c in gp["g4_resilience"]["single_site_removal"]["top_critical_sites"]]
    keep_cfg = {k: cfg[k] for k in ("energy", "norms", "access", "planner", "costing", "region_states",
                                    "scenario_variables", "decision", "forecast")}
    keep_cfg["segments"] = segs
    return {
        "title": "Karnataka dynamic prediction engine: browser state bundle",
        "schema_version": "1.0.0",
        "built_by": "PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle",
        "status_legend": {"observed": "read from a source", "derived": "computed from sources without assumptions",
                          "modelled": "model output within its validated range", "assumption": "team choice, unsourced",
                          "scenario_unvalidated": "beyond the validated forecast horizon"},
        "as_of": {"registrations_through": months[-1], "bee_list_through": "2025-10-26", "ocm_snapshot": "2026-11-29",
                  "osm_extract": "2026-10-23"},
        "config": keep_cfg,
        "interval_study": study,
        "forecast": {"months_observed": months, "statewide_observed": y, "statewide_model": state["selected_model"],
                     "statewide_paths": series_paths(state, fc_prev["statewide"], fc_exp["statewide"]),
                     "backtest_mase": {k: v["mean_mase"] for k, v in state["backtest_scores"].items()},
                     "ensemble": state["ensemble_candidate"]["score"], "segments": seg_series},
        "units": units,
        "districts": districts,
        "corridors": corridors,
        "samples": {"columns": ["lat", "lon", "len_km", "corridor", "unit"], "rows": sample_rows},
        "cells": {"columns": ["cx", "cy", "amenities", "city_town", "anchor_km", "unit", "ulb", "smod"], "rows": cell_rows,
                  "projection": "equirectangular km, true scale at 15 N (geo.project); cell = floor(x / 1 km), floor(y / 1 km)"},
        "settlements": {"columns": ["lat", "lon", "weight", "place", "unit", "name", "place_weight", "population", "population_raw"],
                        "places": places, "rows": settle_rows, "weighting": cfg["access"]["settlement_weighting"]["value"]},
        "population": pop_grid,
        "demand_evidence": demand_evidence(cfg),
        "sites": {"columns": site_cols, "rows": site_rows,
                  "note": "charger count -1 = class present with no count (BEE row without a number)"},
        "corridor_sides": {"sites": road_offsets([(s["lat"], s["lon"]) for s in sites], site_corr, inp, cfg, corridors),
                           "candidates": road_offsets([(c["lat"], c["lon"]) for c in cands_all], cand_corr, inp, cfg, corridors),
                           "motorway_samples": [i for i, s in enumerate(samples) if s["way"] in motorways],
                           "note": "per site and corridor: [offset m, bearing deg, motorway 0/1] to the nearest S23 road line; positive = left of the bearing. "
                                   "Map geometry only: medians, service roads and access are not checked."},
        "candidates": {"columns": cand_cols, "rows": cand_rows, "basis": basis_list, "excluded": excluded_all},
        "phase1_layers": phase1_layers(inp, cfg, root),
        "assembly_constituencies": assembly_layer(inp, cfg, root),
        "redundancy_candidates": red,
        "redundancy_candidates_by_weighting": red_by,
        "critical_sites": crit,
        "heavy_duty": {k: v for k, v in gp["g1_corridor"]["heavy_duty_nh"].items() if k != "screen"},
        "provenance": C.provenance(C.CONFIG_PATH, inp.paths, root),
        "labels": [
            "Demand is counted at the registering office (29 crosswalk units), not where vehicles charge.",
            "Listed chargers are not confirmed operational; capacity is evidence-weighted listed capacity.",
            "Energy and capacity factors are mostly unsourced assumptions; see config.energy.",
            "Candidates are OSM premises; land, grid connection and category are not verified.",
            C.LONG_HORIZON_LABEL,
        ],
    }


def serialize(bundle: dict) -> bytes:
    """Compact deterministic JSON (the bundle is ~40k array rows; indented JSON would triple it)."""
    import json

    return (json.dumps(bundle, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with the saved bundle")
    ap.add_argument("--force", action="store_true", help="replace a differing bundle")
    args = ap.parse_args(argv)
    C.setup_logging()
    try:
        bundle = build_bundle()
    except C.EngineError as exc:
        C.log.error("BUNDLE FAILED: %s", exc)
        return 2
    data = serialize(bundle)
    text = data.decode("utf-8")
    for bad in C.FORBIDDEN_FIELDS:
        if f'"{bad}"' in text:
            C.log.error("bundle contains forbidden field %s", bad)
            return 2
    if args.check:
        same = OUT_PATH.exists() and OUT_PATH.read_bytes() == data
        C.log.info("CHECK %s", "PASSED: byte-identical" if same else "FAILED: differs")
        return 0 if same else 1
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        status = C.write_output(OUT_PATH, data, force=args.force)
    except C.EngineError as exc:
        C.log.error("BUNDLE FAILED: %s", exc)
        return 2
    C.log.info("%s %s (%s, %d bytes)", OUT_PATH.name, status, C.sha256_bytes(data), len(data))
    return 0


if __name__ == "__main__":
    logging.captureWarnings(True)
    sys.exit(main())
