"""Python side of the browser/Python planner parity for Portion 8 settings: premise types (P64) and officer locks (P65).

Reruns the pure planner (stage 6, efficiency mode) under each variant's planner.premise_types / planner.locks and writes the
chosen site sets, warnings and pool sizes; tests/js/portion8_check.mjs runs the browser engine with the equivalent plan.kinds /
plan.locks and compares them site for site. The config file and the default outputs are unchanged.

    PYTHONPATH=src python -m evinfra.prediction.portion8_parity [--check] [--force]
"""

from __future__ import annotations

import argparse
import copy
import json

from evinfra.prediction import common as C
from evinfra.prediction import forecast, gaps, ingest, supply
from evinfra.prediction import planner as PL

OUT = C.ROOT / "outputs/dynamic/portion8_parity_python.json"
DEFAULT = ["fuel", "parking", "bus_station", "government"]
COMMERCIAL = ["mall", "retail_centre", "office_park", "hotel", "market", "wayside"]
KGIS = ["kgis_bus", "rail_metro", "depot"]


def variants(cfg: dict, base_ids: list[str], pool_all: list[dict]) -> list[tuple]:
    """(name, kinds, locks, budget). Lock targets are picked from the data so the test does not hard-code ids."""
    mall = next(c for c in pool_all if c["kind"] == "mall" and c["eligibility"] == "eligible")
    market = next(c for c in pool_all if c["kind"] == "market" and c["eligibility"] == "eligible")
    hotel = next(c for c in pool_all if c["kind"] == "hotel")  # unconfirmed access: a lock must not bypass it
    return [
        ("default", DEFAULT, None, None),
        ("existing_only_with_kgis", DEFAULT + KGIS, None, None),
        ("commercial_only", COMMERCIAL, None, None),
        ("all_types", DEFAULT + KGIS + COMMERCIAL, None, None),
        *[(f"only_{t}", [t], None, None) for t in COMMERCIAL],
        ("all_types_budget_500", DEFAULT + KGIS + COMMERCIAL, None, 500),
        ("lock_mall_and_exclude_two", DEFAULT + ["mall"], {"locked": [mall["candidate_id"]], "excluded": base_ids[:2]}, None),
        ("lock_mall_type_not_selected", DEFAULT, {"locked": [mall["candidate_id"]], "excluded": []}, None),
        ("lock_hotel_access_unconfirmed", DEFAULT + ["hotel"], {"locked": [hotel["candidate_id"]], "excluded": []}, None),
        ("locks_over_budget", DEFAULT + ["mall", "market"], {"locked": [mall["candidate_id"], market["candidate_id"], *base_ids[:30]], "excluded": []}, 100),
    ]


def build() -> dict:
    cfg = C.load_config(C.CONFIG_PATH)
    inp = ingest.Inputs(cfg, C.ROOT)
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    gp, pin = gaps.run(inp, sites)
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    budget0 = cfg["planner"]["budgets_inr_lakh"]["value"]
    base = PL.run_planner(inp, cfg, sites, pin, unit_demand, "efficiency", budget0)
    base_ids = [base["cands"][i]["candidate_id"] for i in base["result"]["chosen"]]
    c_all = copy.deepcopy(cfg)
    c_all["planner"]["premise_types"]["value"] = DEFAULT + KGIS + COMMERCIAL
    PL.build_candidates(inp, c_all, sites)
    pool_all = [*PL.build_candidates(inp, c_all, sites)[0], *inp.ineligible_candidates]
    out = {}
    for name, kinds, locks, budget in variants(cfg, base_ids, pool_all):
        c2 = copy.deepcopy(cfg)
        c2["planner"]["premise_types"]["value"] = kinds
        if locks:
            c2["planner"]["locks"] = {**c2["planner"]["locks"], **locks}
        inp.cfg = c2
        cands, excluded = PL.build_candidates(inp, c2, sites)
        pr = PL.run_planner(inp, c2, sites, pin, unit_demand, "efficiency", budget or budget0, cands=cands)
        pb, res = pr["problem"], pr["result"]
        chosen = res["chosen"]
        out[name] = {"browser": {"plan.kinds": kinds, **({"plan.locks": locks} if locks else {}), **({"plan.budget": budget} if budget else {})},
                     "pool": len(cands), "sites": len(chosen), "public_cost_inr_lakh": C.rnd(sum(pb.costs[i] for i in chosen), 3),
                     "chosen_candidate_ids": sorted(pb.cands[i]["candidate_id"] for i in chosen),
                     "by_kind": {k: sum(1 for i in chosen if pb.cands[i]["kind"] == k) for k in sorted({pb.cands[i]["kind"] for i in chosen})},
                     "locked_planned": sorted(x for x in (locks or {}).get("locked", []) if x in {pb.cands[i]["candidate_id"] for i in chosen}),
                     "warned_ids": sorted({w.split(" ")[0] for w in res["warnings"]}), "excluded": excluded}
    inp.cfg = cfg
    return {"title": "Python planner results under Portion 8 settings (premise types, locks), for browser parity",
            "config_sha256": C.sha256_file(C.CONFIG_PATH), "variants": out}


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
