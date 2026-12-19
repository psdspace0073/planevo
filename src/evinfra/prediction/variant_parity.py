"""Python side of the browser/Python parity check at non-default settings (Portions 5 and 6).

The pipeline runs only the default plan. This reruns stage 4 (requirements: fleet, demand, capacity, region states, shortage
dates, requirement) under each variant's config switches and writes a compact summary that tests/js/variant_parity.mjs
compares with the browser engine run with the equivalent parameters. Switches are read with defaults, so the config file is
unchanged and the default outputs stay byte-identical.

    PYTHONPATH=src python -m evinfra.prediction.variant_parity [--check] [--force]
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from evinfra.prediction import common as C
from evinfra.prediction import costing, forecast, gaps, ingest, requirements, supply

OUT = C.ROOT / "outputs/dynamic/variant_parity_python.json"


def _set(path: str, value):
    def patch(cfg: dict) -> None:
        *head, last = path.split(".")
        node = cfg
        for k in head:
            node = node.setdefault(k, {})
        node[last] = value
    return patch


# name, browser parameters, Python config patches
VARIANTS = [
    ("default", {}, []),
    ("assess_at_horizon_2027_12", {"demand.assessAt": "horizon", "demand.horizon": "2027-12"}, [_set("region_states.assess_at", {"value": "horizon", "horizon": "2027-12"})]),
    ("assess_at_horizon_2030_12", {"demand.assessAt": "horizon", "demand.horizon": "2030-12"}, [_set("region_states.assess_at", {"value": "horizon", "horizon": "2030-12"})]),
    ("adoption_0_8", {"demand.adoption": 0.8}, [_set("forecast.adoption_multiplier", {"value": 0.8})]),
    ("adoption_1_2", {"demand.adoption": 1.2}, [_set("forecast.adoption_multiplier", {"value": 1.2})]),
    ("adoption_1_2_assess_horizon", {"demand.adoption": 1.2, "demand.assessAt": "horizon", "demand.horizon": "2027-12"},
     [_set("forecast.adoption_multiplier", {"value": 1.2}), _set("region_states.assess_at", {"value": "horizon", "horizon": "2027-12"})]),
    ("segments_no_two_wheeler", {"demand.segments": ["two_wheeler_hire", "e_auto", "car_private", "car_cab"]},
     [_set("energy.public_segments", {"value": ["two_wheeler_hire", "e_auto", "car_private", "car_cab"]})]),
    ("segments_cars_only", {"demand.segments": ["car_private", "car_cab"]}, [_set("energy.public_segments", {"value": ["car_private", "car_cab"]})]),
    ("public_share_car_high", {"demand.publicBySeg": {"car_private": "high"}}, [_set("energy.public_share_level_by_segment", {"value": {"car_private": "high"}})]),
    ("public_share_mixed", {"demand.publicBySeg": {"two_wheeler": "low", "car_cab": "high"}},
     [_set("energy.public_share_level_by_segment", {"value": {"two_wheeler": "low", "car_cab": "high"}})]),
]


def edit_variants(sites: list[dict]) -> list:
    """Edits chosen from the data, the same way every run: DC sites removed, AC-only public sites upgraded, eligible premises added."""
    b = json.loads((C.ROOT / "outputs/dynamic/engine_bundle.json").read_text(encoding="utf-8"))
    cc = {k: i for i, k in enumerate(b["candidates"]["columns"])}
    eligible = [r[cc["id"]] for r in b["candidates"]["rows"] if (r[cc["access_status"]] or "eligible") == "eligible" and r[cc["unit"]] >= 0]
    dc = [s["site_id"] for s in sites if s["dc_car"] and s["access"] != "restricted"]
    ac = [s["site_id"] for s in sites if s["car_capable"] and not s["dc_car"] and s["access"] != "restricted"]
    e1 = {"removed": dc[::40][:20], "upgraded": ac[::25][:20], "added": eligible[::150][:25]}
    e2 = {"removed": dc[5::9][:60], "upgraded": [], "added": []}
    return [("edits_mixed", e1), ("edits_remove_dc", e2)]


def candidate_lookup() -> dict[str, dict]:
    b = json.loads((C.ROOT / "outputs/dynamic/engine_bundle.json").read_text(encoding="utf-8"))
    cc = {k: i for i, k in enumerate(b["candidates"]["columns"])}
    return {r[cc["id"]]: {"lat": r[cc["lat"]], "lon": r[cc["lon"]], "unit_key": b["units"][r[cc["unit"]]]["key"] if r[cc["unit"]] >= 0 else None, "census_code": r[cc["census_code"]]}
            for r in b["candidates"]["rows"]}


def _car_kw(kw: int):
    def patch(cfg: dict) -> None:
        for t in cfg["planner"]["site_configuration"]["evse"]:
            if t["type"].startswith("CCS"):
                t["type"] = f"CCS-II {kw} kW"
    return patch


# Portion 6 (browser parameter, Python switch); GAPS: the gaps stage is rerun for these
P6 = [
    ("retirement_0_05", {"demand.retirement": 0.05}, [_set("energy.retirement_rate", {"value": 0.05})]),
    ("retirement_0_10", {"demand.retirement": 0.1}, [_set("energy.retirement_rate", {"value": 0.1})]),
    ("retirement_0_10_assess_horizon", {"demand.retirement": 0.1, "demand.assessAt": "horizon", "demand.horizon": "2027-12"},
     [_set("energy.retirement_rate", {"value": 0.1}), _set("region_states.assess_at", {"value": "horizon", "horizon": "2027-12"})]),
    ("supply_confidence_low", {"cap.scenario": "low"}, [_set("region_states.capacity_scenario", {"value": "low"})]),
    ("supply_confidence_high", {"cap.scenario": "high"}, [_set("region_states.capacity_scenario", {"value": "high"})]),
    ("queue_limit_25", {"cap.service": 0.25}, [_set("energy.capacity_model.levels.service", 0.25)]),
    ("queue_limit_1", {"cap.service": 0.01}, [_set("energy.capacity_model.levels.service", 0.01)]),
    ("queue_limit_100", {"cap.service": 1}, [_set("energy.capacity_model.levels.service", 1.0)]),
    ("viability_20", {"cap.viability": 0.2}, [_set("energy.capacity_model.viability_utilisation_24h.base", 0.2)]),
    ("viability_1", {"cap.viability": 0.01}, [_set("energy.capacity_model.viability_utilisation_24h.base", 0.01)]),
    ("car_kw_120", {"tech.carKw": 120}, [_car_kw(120)]),
    ("car_kw_240", {"tech.carKw": 240}, [_car_kw(240)]),
    ("gst_12", {"cost.gst": 0.12}, [_set("costing.gst_rate_on_evse.value", 0.12)]),
    ("min_registrations_3000", {"states.minReg": 3000}, [_set("region_states.thresholds.min_registrations_last_12m.value", 3000)]),
]
GAPS = [
    ("urban_k_0", {"norm.urbanK": 0}, [_set("norms.urban_proxy_amenity_min.value", 0), _set("norms.urban_proxy_amenity_min.sensitivity", [0])]),
    ("urban_k_20", {"norm.urbanK": 20}, [_set("norms.urban_proxy_amenity_min.value", 20), _set("norms.urban_proxy_amenity_min.sensitivity", [20])]),
    ("urban_k_35_custom", {"norm.urbanK": 35}, [_set("norms.urban_proxy_amenity_min.value", 35), _set("norms.urban_proxy_amenity_min.sensitivity", [35])]),
    ("detour_1_45", {"access.detour": 1.45}, [_set("access.detour_factor.value", 1.45), _set("access.detour_factor.sensitivity", [1.45])]),
    ("detour_1_00", {"access.detour": 1}, [_set("access.detour_factor.value", 1.0), _set("access.detour_factor.sensitivity", [1.0])]),
    ("detour_2_00", {"access.detour": 2}, [_set("access.detour_factor.value", 2.0), _set("access.detour_factor.sensitivity", [2.0])]),
]


def gap_summary(gp: dict, cfg: dict) -> dict:
    k, r, f = cfg["norms"]["urban_proxy_amenity_min"]["value"], cfg["norms"]["urban_anchor_radius_km"]["value"], cfg["access"]["detour_factor"]["value"]
    g3 = gp["g3_access"]["runs"][f"car_capable|all|f{f}"]["thresholds"][str(cfg["planner"]["coverage"]["settlement_radius_km"])]
    return {"gap_km": gp["g1_corridor"]["runs"]["dc_car|all|S20"]["gap_km"], "urban_gap_cells": gp["g2_urban_grid"]["runs"][f"all_public|all|k{k}|R{r}"]["gap_cells"],
            "access_share_beyond": g3["share_beyond"], "population_beyond": g3.get("population_beyond")}


def summary(rq: dict, cfg: dict | None = None) -> dict:
    costs = {c: {k: costing.site_cost(cfg, c)[k] for k in ("total_project_cost", "public_cost")} for c in ("A", "B", "C")} if cfg else None
    units = {r["unit_key"]: {"band": r.get("capacity_band"), "demand": r["demand_kwh_day_base"], "caps": r["capacity_kwh_day"], "ratio": r["demand_to_capacity_central"],
                             "state": {f: r["region_state"][f]["state"] for f in ("car", "lev")}, "capGap": r["capacity_gap"],
                             "shortage": {f: r["shortage"][f]["shortage_month_by_capacity_scenario"] for f in ("car", "lev")}}
             for r in rq["district_units"]["rows"]}
    base = rq["requirement_car_family"]["base"]
    return {"costs": costs, "units": units, "requirement_2027_12": base["requirement_2027_12"], "energy_unit_sum_2027_12": base["energy_unit_sum_2027_12"],
            "energy_unit_sum_2030_12": base["energy_unit_sum_2030_12"]}


def build() -> dict:
    cfg = C.load_config(C.CONFIG_PATH)
    inp = ingest.Inputs(cfg, C.ROOT)
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    gp, _ = gaps.run(inp, sites)
    out = {}
    for name, browser, patches in VARIANTS:
        c2 = copy.deepcopy(cfg)
        for p in patches:
            p(c2)
        inp.cfg = c2
        out[name] = {"browser": browser, **summary(requirements.run(inp, sites, fc, gp), c2), **gap_summary(gp, c2)}
    for name, browser, patches in P6:
        c2 = copy.deepcopy(cfg)
        for p in patches:
            p(c2)
        inp.cfg = c2
        out[name] = {"browser": browser, **summary(requirements.run(inp, sites, fc, gp), c2), **gap_summary(gp, c2)}
    for name, browser, patches in GAPS:
        c2 = copy.deepcopy(cfg)
        for p in patches:
            p(c2)
        inp.cfg = c2
        g2, _ = gaps.run(inp, sites)
        out[name] = {"browser": browser, **summary(requirements.run(inp, sites, fc, g2), c2), **gap_summary(g2, c2)}
    inp.cfg = cfg
    cands = candidate_lookup()
    for name, e in edit_variants(sites):
        s2 = supply.apply_edits(sites, e, cands, cfg)
        g2, _ = gaps.run(inp, s2)
        out[name] = {"browser": {"supply.editsOn": True, "supply.edits": e}, **summary(requirements.run(inp, s2, fc, g2), cfg), **gap_summary(g2, cfg)}
    return {"title": "Python stage-4 results under non-default settings, for browser parity", "config_sha256": C.sha256_file(C.CONFIG_PATH),
            "variants": out}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    data = (json.dumps(build(), ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8")
    same = OUT.exists() and OUT.read_bytes() == data
    if a.check or (OUT.exists() and not same and not a.force):
        print("identical" if same else "differs or missing (use --force to replace)")
        return 0 if same else 1
    OUT.write_bytes(data)
    print(f"wrote {OUT.relative_to(C.ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
