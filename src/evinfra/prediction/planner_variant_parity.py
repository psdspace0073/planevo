"""Python side of the browser/Python planner parity check for Portion 7 settings (P49 untagged fuel category, P62 floor).

Reruns the planner (stage 6, and the stage 9 intervention ladder for one variant) under each variant's config switches and
writes the chosen site sets; tests/js/portion7_check.mjs runs the browser engine with the equivalent parameters and
compares them site for site. Switches are read with defaults, so the config file and the default outputs are unchanged.

    PYTHONPATH=src python -m evinfra.prediction.planner_variant_parity [--check] [--force]
"""

from __future__ import annotations

import argparse
import copy
import json

from evinfra.prediction import common as C
from evinfra.prediction import decision, forecast, gaps, ingest, requirements, supply
from evinfra.prediction import planner as PL

OUT = C.ROOT / "outputs/dynamic/planner_variant_parity_python.json"

# name, browser parameters, config patch, budget (None = config), ladder (True = stage 9 intervention ladder, else pure planner)
VARIANTS = [
    ("floor_3", {"plan.floor": 3}, {"unit_floor": 3}, None, False),
    ("floor_10_budget_1000", {"plan.floor": 10, "plan.budget": 1000}, {"unit_floor": 10}, 1000, False),
    ("floor_3_budget_500", {"plan.floor": 3, "plan.budget": 500}, {"unit_floor": 3}, 500, False),
    ("fuel_b", {"cost.fuelCategory": "B"}, {"untagged_fuel_category": "B"}, None, False),
    ("fuel_b_floor_3", {"cost.fuelCategory": "B", "plan.floor": 3}, {"untagged_fuel_category": "B", "unit_floor": 3}, None, False),
    ("ladder_floor_3", {"plan.floor": 3}, {"unit_floor": 3}, None, True),
]


def _cfg(cfg: dict, patch: dict) -> dict:
    c2 = copy.deepcopy(cfg)
    for k, v in patch.items():
        c2["planner"][k] = {"value": v}
    return c2


def build() -> dict:
    cfg = C.load_config(C.CONFIG_PATH)
    inp = ingest.Inputs(cfg, C.ROOT)
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    gp, pin = gaps.run(inp, sites)
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    rq = None
    out = {}
    for name, browser, patch, budget, ladder in VARIANTS:
        c2 = _cfg(cfg, patch)
        inp.cfg = c2
        cands, _ = PL.build_candidates(inp, c2, sites)
        if ladder:
            rq = rq or requirements.run(inp, sites, fc, gp)
            red = decision.redundancy_candidates(c2, gp, pin, cands, unit_demand)
            ip = decision.intervention_portfolio(inp, c2, sites, pin, fc, rq, red, "efficiency", cands)
            pb, res = ip["_pr"]["problem"], ip["_pr"]["result"]
            extra = {"redundancy_sites": ip["redundancy_sites"]["count"], "total_public_cost_inr_lakh": ip["total_public_cost_inr_lakh"]}
        else:
            pr = PL.run_planner(inp, c2, sites, pin, unit_demand, "efficiency", budget or c2["planner"]["budgets_inr_lakh"]["value"], cands=cands)
            pb, res, extra = pr["problem"], pr["result"], {}
        chosen = res["chosen"]
        out[name] = {"browser": browser, "ladder": ladder, "sites": len(chosen),
                     "public_cost_inr_lakh": C.rnd(sum(pb.costs[i] for i in chosen), 3), "objective": C.rnd(res["objective"], 6),
                     "chosen_candidate_ids": sorted(pb.cands[i]["candidate_id"] for i in chosen),
                     "categories": {k: sum(1 for i in chosen if pb.cands[i]["category"] == k) for k in ("A", "B", "C")},
                     "assumed_b": sum(1 for i in chosen if pb.cands[i]["category_basis"] == PL.UNTAGGED_FUEL_B),
                     "floor": res["floor"], **extra}
    inp.cfg = cfg
    return {"title": "Python planner results under Portion 7 settings, for browser parity", "config_sha256": C.sha256_file(C.CONFIG_PATH),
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
