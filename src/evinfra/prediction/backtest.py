"""Stage 7: cluster-blocked spatial holdout backtest with a pre-registered pass rule.

Design and pass rule are frozen in configs/prediction_backtest_preregistration.json, whose
SHA-256 was recorded in outputs/prediction/backtest_preregistration_receipt.json before the
first run. The stage refuses to run if the file has changed since.

For each seed: hide every public site in 20% of the 5 km blocks that hold a car-capable site,
rebuild the demand units and candidate exclusions from the visible sites only, let the planner
choose K = (number of hidden car-capable sites) candidates, and measure recall@r of the hidden
car-capable sites, beside the same-K baselines. This tests resemblance to where listed chargers
are, not optimality.
"""

from __future__ import annotations

import json
import random
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import gaps as GAPS
from evinfra.prediction import geo
from evinfra.prediction import planner as PL

RECEIPT = C.OUT_DIR / "backtest_preregistration_receipt.json"


def check_preregistration(cfg: dict, root=C.ROOT) -> dict[str, Any]:
    path = root / cfg["backtest"]["preregistration_file"]
    if not path.exists():
        raise C.EngineError(f"Pre-registration file missing: {path}")
    receipt_path = root / "outputs" / "prediction" / RECEIPT.name
    if not receipt_path.exists():
        raise C.EngineError("Pre-registration receipt missing; the backtest cannot show its rule was frozen first")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    digest = C.sha256_file(path)
    if digest != receipt["sha256"]:
        raise C.EngineError("Pre-registration file changed after its receipt was recorded; refusing to run")
    with open(path, encoding="utf-8") as f:
        return {"rule": json.load(f), "sha256": digest, "receipt": receipt}


def split(sites: list[dict], seed: int, cfg: dict) -> tuple[list[dict], list[dict], list[str]]:
    """Return (visible sites, hidden public sites, hidden block ids)."""
    bt = cfg["backtest"]
    public = [s for s in sites if s["access"] != "restricted"]
    block = {s["site_id"]: geo.grid_cell(s["lat"], s["lon"], bt["block_km"]) for s in public}
    eligible = sorted({block[s["site_id"]] for s in public if s["car_capable"]})
    rng = random.Random(seed)
    hidden_blocks = set(rng.sample(eligible, round(bt["hide_fraction"] * len(eligible))))
    hidden = [s for s in public if block[s["site_id"]] in hidden_blocks]
    hidden_ids = {s["site_id"] for s in hidden}
    visible = [s for s in sites if s["site_id"] not in hidden_ids]
    return visible, hidden, sorted(f"{a}:{b}" for a, b in hidden_blocks)


def hits_for(chosen_pts: list[tuple[float, float]], evaluated: list[dict], radii: list[float]) -> list[int]:
    idx = geo.SpatialIndex(chosen_pts)
    return [1 if idx.nearest(s["lat"], s["lon"], max_km=r) else 0 for s, r in zip(evaluated, radii)]


def run(inp: Any, sites: list[dict], pin: dict, fc: dict) -> dict[str, Any]:
    cfg = inp.cfg
    pre = check_preregistration(cfg)
    bt = cfg["backtest"]
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    k_base = cfg["norms"]["urban_proxy_amenity_min"]["value"]
    r_anchor = cfg["norms"]["urban_anchor_radius_km"]["value"]
    cell_km = cfg["norms"]["urban_cell_km"]["value"]
    seeds_out = []
    pooled = {"planner": [], "random": [], "amenity": []}
    for seed in bt["seeds"]:
        visible, hidden, blocks = split(sites, seed, cfg)
        hidden_ids = {s["site_id"] for s in hidden}
        if any(s["site_id"] in hidden_ids for s in visible):
            raise C.EngineError("Leakage: a hidden site is still visible")
        evaluated = [s for s in hidden if s["car_capable"]]
        k = len(evaluated)
        radii = []
        for s in evaluated:
            cell = pin["cells"].get(geo.grid_cell(s["lat"], s["lon"], cell_km))
            urban = cell is not None and GAPS.is_urban(cell, k_base, r_anchor, cfg["norms"]["urban_basis"]["value"])
            radii.append(bt["recall_radius_km"]["urban"] if urban else bt["recall_radius_km"]["other"])
        cands, _ = PL.build_candidates(inp, cfg, visible)
        modes = {}
        for mode in ("efficiency", "equity"):
            pr = PL.run_planner(inp, cfg, visible, pin, unit_demand, mode, float(k), cands=cands, count_budget=True)
            pb = pr["problem"]
            chosen = pr["result"]["chosen"]
            h_plan = hits_for([(pb.cands[i]["lat"], pb.cands[i]["lon"]) for i in chosen], evaluated, radii)
            bl = PL.baselines(pb, float(k), cfg, pin["cells"], unit_demand, 1000 + seed)
            rand_hits = [hits_for([(pb.cands[i]["lat"], pb.cands[i]["lon"]) for i in ch], evaluated, radii)
                         for ch in bl["random"]["_sets"]]
            rand_mean_site = [sum(col) / len(rand_hits) for col in zip(*rand_hits)]
            base_recall = {}
            for name in ("amenity_density", "farthest_from_listed_car_charger", "proportional_to_registrations", "nearest_substation"):
                h = hits_for([(pb.cands[i]["lat"], pb.cands[i]["lon"]) for i in bl[name]["chosen"]], evaluated, radii)
                base_recall[name] = C.rnd(sum(h) / k, 4) if k else None
                if mode == "efficiency" and name == "amenity_density":
                    amen_hits = h
            modes[mode] = {
                "selected": len(chosen),
                "recall": C.rnd(sum(h_plan) / k, 4) if k else None,
                "random_mean_recall": C.rnd(sum(rand_mean_site) / k, 4) if k else None,
                "random_recall_p95": C.rnd(C.quantile([sum(h) / k for h in rand_hits], 0.95), 4) if k else None,
                "baseline_recall": base_recall,
            }
            if mode == "efficiency":
                pooled["planner"].append(h_plan)
                pooled["random"].append(rand_mean_site)
                pooled["amenity"].append(amen_hits)
        seeds_out.append({
            "seed": seed, "hidden_blocks": len(blocks), "hidden_public_sites": len(hidden),
            "evaluated_hidden_car_capable_sites": k,
            "evaluated_urban_radius_1km": sum(1 for r in radii if r == bt["recall_radius_km"]["urban"]),
            "leakage_check": "no hidden site in the visible supply; demand units and exclusions rebuilt from visible sites",
            "modes": modes,
        })
    # primary rule: pooled ratio with seed-stratified bootstrap
    p_tot = sum(sum(h) for h in pooled["planner"])
    r_tot = sum(sum(h) for h in pooled["random"])
    ratio = p_tot / r_tot if r_tot else None
    rng = random.Random(20261204)
    boots = []
    for _ in range(bt["bootstrap_draws"]):
        ps = rs = 0.0
        for hp, hr in zip(pooled["planner"], pooled["random"]):
            n = len(hp)
            for _ in range(n):
                j = rng.randrange(n)
                ps += hp[j]
                rs += hr[j]
        boots.append(ps / rs if rs else float("inf"))
    lo, hi = C.quantile(boots, 0.025), C.quantile(boots, 0.975)
    primary = ratio is not None and ratio >= 1.5 and lo > 1.0
    wins = sum(1 for s in seeds_out
               if s["modes"]["efficiency"]["recall"] > s["modes"]["efficiency"]["baseline_recall"]["amenity_density"])
    secondary = wins >= 4
    return {
        "stage": "7_backtest",
        "title": "Cluster-blocked spatial holdout backtest",
        "preregistration": {"file": cfg["backtest"]["preregistration_file"], "sha256": pre["sha256"],
                            "receipt_recorded_at_utc": pre["receipt"]["recorded_at_utc"], "rule": pre["rule"]["pass_rule"]},
        "seeds": seeds_out,
        "pooled_efficiency": {
            "planner_hits": p_tot, "random_mean_hits": C.rnd(r_tot, 3),
            "evaluated_sites": sum(len(h) for h in pooled["planner"]),
            "ratio_planner_to_random": C.rnd(ratio, 4) if ratio is not None else None,
            "bootstrap_95ci": [C.rnd(lo, 4), C.rnd(hi, 4)],
        },
        "primary_condition_met": primary,
        "secondary_condition": {"seeds_planner_beats_amenity_density": wins, "required": 4, "met": secondary},
        "verdict": "PASS" if primary and secondary else "FAIL",
        "caveat": pre["rule"]["caveat"],
        "status": C.DERIVED,
    }
