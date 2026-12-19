"""Site-planner method study (Dec 2026 repair, issue B).

    PYTHONPATH=src python -m evinfra.prediction.planner_method_study            # write; refuse to replace a differing file
    PYTHONPATH=src python -m evinfra.prediction.planner_method_study --check

Runs the holdout split of backtest.split for the development seeds (101-110) and the pre-registered seeds
(1-5) under both efficiency objectives (planner.coverage.settlement_objective = binary_radius, the previous
rule, and access_gain) on identical supply and candidates, and reports recall, precision (selected candidates
near a hidden site), the random baseline, the reachable share and a greedy oracle (upper bound with K sites),
split by urban (1 km) and other (5 km) evaluation radius. The pre-registered verdict itself is stage 7
(outputs/prediction/planner_backtest.json); this study adds the like-for-like comparison and diagnostics.
Protocol: configs/planner_development_protocol_2026-12-10.json. Writes outputs/planner/planner_method_study.json.
"""

from __future__ import annotations

import argparse
import copy
import random
import sys
from typing import Any

from evinfra.prediction import backtest as BT
from evinfra.prediction import common as C
from evinfra.prediction import forecast, gaps, geo, ingest, planner as PL, supply

OUT = "outputs/planner/planner_method_study.json"
DEV_SEEDS = list(range(101, 111))
CONFIRM_SEEDS = list(range(201, 221))  # round 2: registered in configs/planner_development_protocol_round2_2026-12-10.json
OBJECTIVES = ("binary_radius", "access_gain")


def seed_eval(inp: Any, cfgs: dict, sites: list, pin: dict, unit_demand: dict, seed: int) -> dict[str, Any]:
    cfg = next(iter(cfgs.values()))  # split, norms and candidates are the same in every config
    bt = cfg["backtest"]
    visible, hidden, _ = BT.split(sites, seed, cfg)
    ev = [s for s in hidden if s["car_capable"]]
    k = len(ev)
    radii = []
    for s in ev:
        cell = pin["cells"].get(geo.grid_cell(s["lat"], s["lon"], cfg["norms"]["urban_cell_km"]["value"]))
        urban = cell is not None and gaps.is_urban(cell, cfg["norms"]["urban_proxy_amenity_min"]["value"], cfg["norms"]["urban_anchor_radius_km"]["value"], cfg["norms"]["urban_basis"]["value"])
        radii.append(bt["recall_radius_km"]["urban"] if urban else bt["recall_radius_km"]["other"])
    cands, _ = PL.build_candidates(inp, cfg, visible)
    idx = geo.SpatialIndex([(c["lat"], c["lon"]) for c in cands])
    covers = [set() for _ in cands]
    for j, (s, r) in enumerate(zip(ev, radii)):
        for i, _ in idx.within(s["lat"], s["lon"], r):
            covers[i].add(j)
    reach = sum(1 for j in range(k) if any(j in c for c in covers))
    got: set = set()
    for _ in range(k):  # greedy oracle: knows the hidden sites
        i = max(range(len(cands)), key=lambda i: (len(covers[i] - got), -i))
        if not covers[i] - got:
            break
        got |= covers[i]
    rng = random.Random(1000 + seed)
    ids = sorted(range(len(cands)), key=lambda i: cands[i]["candidate_id"])
    rand = []
    for _ in range(cfg["planner"]["random_baseline_draws"]):
        o = ids[:]
        rng.shuffle(o)
        rand.append(len(set().union(*[covers[i] for i in o[:k]])))
    r_mean = sum(rand) / len(rand)
    urban_n = sum(1 for r in radii if r == bt["recall_radius_km"]["urban"])
    out = {"seed": seed, "K": k, "candidates": len(cands), "urban_evaluated": urban_n, "reachable_share": C.rnd(reach / k, 4),
           "oracle_recall": C.rnd(len(got) / k, 4), "random_mean_recall": C.rnd(r_mean / k, 4), "objectives": {}}
    for name, c2 in cfgs.items():
        ch = PL.run_planner(inp, c2, visible, pin, unit_demand, "efficiency", float(k), cands=cands, count_budget=True)["result"]["chosen"]
        hit = set().union(*[covers[i] for i in ch]) if ch else set()
        hu = sum(1 for j in hit if radii[j] == bt["recall_radius_km"]["urban"])
        out["objectives"][name] = {"recall": C.rnd(len(hit) / k, 4), "ratio_to_random": C.rnd(len(hit) / r_mean, 4),
                                   "recall_urban": C.rnd(hu / urban_n, 4) if urban_n else None,
                                   "recall_other": C.rnd((len(hit) - hu) / (k - urban_n), 4) if k > urban_n else None,
                                   "precision_selected_near_a_hidden_site": C.rnd(sum(1 for i in ch if covers[i]) / len(ch), 4) if ch else None,
                                   "_hits": len(hit), "_r": r_mean}
    return out


def pooled(rows: list[dict], name: str) -> dict[str, Any]:
    h = sum(r["objectives"][name]["_hits"] for r in rows)
    rr = sum(r["objectives"][name]["_r"] for r in rows)
    rng = random.Random(20261210)
    boots = []
    for _ in range(1000):  # resample seeds (cluster bootstrap over seeds)
        pick = [rng.choice(rows) for _ in rows]
        boots.append(sum(r["objectives"][name]["_hits"] for r in pick) / sum(r["objectives"][name]["_r"] for r in pick))
    boots.sort()
    return {"ratio": C.rnd(h / rr, 4), "ci95_seed_bootstrap": [C.rnd(boots[25], 4), C.rnd(boots[974], 4)],
            "per_seed": [r["objectives"][name]["ratio_to_random"] for r in rows]}


EQUITY_LEVELS = (0.0, 0.25, 0.5, 0.75, 1.0)


def equity_sweep(inp: Any, cfg: dict, sites: list, pin: dict, unit_demand: dict) -> dict[str, Any]:
    """Holdout ratio (pre-registered seeds, same splits and random draws for every level) and the full-budget portfolio
    at each planner.coverage.equity_priority level; shown beside the browser slider (plan.equity)."""
    cfgs = {}
    for b in EQUITY_LEVELS:
        c2 = copy.deepcopy(cfg)
        c2["planner"]["coverage"]["settlement_objective"]["value"] = "access_gain"
        c2["planner"]["coverage"]["equity_priority"]["value"] = b
        cfgs[str(int(100 * b))] = c2
    rows = [seed_eval(inp, cfgs, sites, pin, unit_demand, s) for s in cfg["backtest"]["seeds"]]
    holdout = {k: pooled(rows, k) for k in cfgs}
    cands, _ = PL.build_candidates(inp, cfg, sites)
    pts = pin["settlements"]
    out = {}
    for k, c2 in cfgs.items():
        pr = PL.run_planner(inp, c2, sites, pin, unit_demand, "efficiency", cfg["planner"]["budgets_inr_lakh"]["value"], cands=cands)
        ch = pr["result"]["chosen"]
        m = PL.measures(pr["problem"], ch, pr["du"], pin, sites)
        reached = set().union(*[set(pr["problem"].cover[i]["settlement"]) for i in ch]) if ch else set()
        out[k] = {"holdout_ratio": holdout[k]["ratio"], "holdout_ci95_seed_bootstrap": holdout[k]["ci95_seed_bootstrap"],
                  "holdout_per_seed": holdout[k]["per_seed"],
                  "sites": m["sites"], "public_cost_inr_lakh": m["public_cost_inr_lakh"], "objective": m["objective"],
                  "underserved_settlements_reached": m["underserved_settlements_reached"],
                  "people_in_underserved_settlements_reached": C.rnd(sum(pts[u].get("population") or 0 for u in reached), 0),
                  "corridor_gap_share_closed": m["corridor_gap_share_closed"], "corridor_gap_km_closed": m["corridor_gap_km_closed"],
                  "urban_gap_cells_covered": m["urban_gap_cells_covered"],
                  "chosen_candidate_ids": sorted(pr["cands"][i]["candidate_id"] for i in ch)}
    for r in rows:
        for v in r["objectives"].values():
            v.pop("_hits"), v.pop("_r")
    return {"levels_percent": list(cfgs), "seeds": cfg["backtest"]["seeds"], "by_level": out,
            "provisional_benchmark": 1.35,
            "note": "Holdout on the pre-registered seeds 1-5 (already used once; not a fresh validation). Portfolio = pure planner at the "
                    "production budget (no verification or redundancy ladder). The benchmark is displayed, never optimised for."}


def build() -> dict[str, Any]:
    cfg = C.load_config()
    inp = ingest.Inputs(cfg, C.ROOT)
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    _, pin = gaps.run(inp, sites)
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    cfgs = {}
    for name in OBJECTIVES:
        c2 = copy.deepcopy(cfg)
        c2["planner"]["coverage"]["settlement_objective"]["value"] = name
        cfgs[name] = c2
    dev = [seed_eval(inp, cfgs, sites, pin, unit_demand, s) for s in DEV_SEEDS]
    fin = [seed_eval(inp, cfgs, sites, pin, unit_demand, s) for s in cfg["backtest"]["seeds"]]
    conf = [seed_eval(inp, cfgs, sites, pin, unit_demand, s) for s in CONFIRM_SEEDS]
    res = {"development_seeds": {"seeds": DEV_SEEDS, **{n: pooled(dev, n) for n in OBJECTIVES}},
           "preregistered_seeds": {"seeds": cfg["backtest"]["seeds"], **{n: pooled(fin, n) for n in OBJECTIVES}},
           "confirmatory_seeds": {"seeds": CONFIRM_SEEDS, **{n: pooled(conf, n) for n in OBJECTIVES}}}
    sweep = equity_sweep(inp, cfg, sites, pin, unit_demand)
    for rows in (dev, fin, conf):
        for r in rows:
            for v in r["objectives"].values():
                v.pop("_hits"), v.pop("_r")
    return {
        "title": "Site-planner method study (issue B)",
        "built_by": "PYTHONPATH=src python -m evinfra.prediction.planner_method_study",
        "protocol": "configs/planner_development_protocol_2026-12-10.json",
        "engine_objective": cfg["planner"]["coverage"]["settlement_objective"]["value"],
        "pooled": res,
        "development_detail": dev,
        "preregistered_detail": fin,
        "confirmatory_detail": conf,
        "round2_protocol": "configs/planner_development_protocol_round2_2026-12-10.json",
        "equity_sweep": sweep,
        "notes": [
            "Same supply, candidates, demand and random draws for both objectives; only the settlement objective differs.",
            "The pre-registered verdict (ratio >= 1.50, CI lower bound > 1, beats amenity density in >= 4 of 5 seeds) is stage 7, unchanged.",
            "Oracle and reachable share use the hidden sites and are upper bounds, not methods.",
            "Precision = share of selected candidates within the recall radius of at least one hidden site.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    data = C.serialize({**build(), "engine_stamp": C.engine_stamp()})
    path = C.ROOT / OUT
    if args.check:
        same = path.exists() and path.read_bytes() == data
        print("unchanged" if same else "DIFFERS")
        return 0 if same else 1
    if path.exists() and path.read_bytes() != data and not args.force:
        print(f"{OUT} exists with different content; use --force to replace it")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
