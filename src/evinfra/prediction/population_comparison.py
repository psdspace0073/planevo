"""Population vs place-type settlement weighting: the full engine run both ways, compared.

    PYTHONPATH=src python -m evinfra.prediction.population_comparison           # writes outputs/population/...
    PYTHONPATH=src python -m evinfra.prediction.population_comparison --check   # compare, write nothing
    PYTHONPATH=src python -m evinfra.prediction.population_comparison --force   # replace a differing file

Runs pipeline.build() twice (access.settlement_weighting = population, then place_type; nothing else differs) and
records what moved: planner portfolios (efficiency, equity), the intervention portfolios, access shares, critical
sites and the redundancy pool, with each added or dropped site's own coverage as the explanation. It also checks
that the place_type run reproduces the site selections committed before population weighting existed (git HEAD
outputs/prediction/portfolio.json), i.e. that the comparison baseline is the old engine, not a variant of it.
"""

from __future__ import annotations

import argparse
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import pipeline

OUT = Path("outputs/population/population_weighting_comparison.json")
BASELINE_REV = "c7648ad"  # last commit before population weighting (portfolio.json produced by place-type weights)


def run(basis: str) -> dict[str, Any]:
    cfg = json.loads(C.CONFIG_PATH.read_text(encoding="utf-8"))
    cfg = copy.deepcopy(cfg)
    cfg["access"]["settlement_weighting"]["value"] = basis
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "prediction_engine.json"
        path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return pipeline.build(C.ROOT, path)["payloads"]


def site_rows(pl: dict, mode: str) -> list[dict]:
    return pl["sites"][mode]


def compare_sites(new: list[dict], old: list[dict]) -> dict[str, Any]:
    a = {s["candidate_id"]: s for s in new}
    b = {s["candidate_id"]: s for s in old}
    keep = sorted(set(a) & set(b), key=lambda c: a[c]["rank"])
    shifts = [a[c]["rank"] - b[c]["rank"] for c in keep]
    brief = lambda s: {"candidate_id": s["candidate_id"], "name": s["name"], "premise": s["premise_kind"], "unit_key": s["unit_key"],  # noqa: E731
                       "rank": s["rank"], "reason": s["reason"], "covers": s["covers"]}
    return {
        "sites_population": len(a), "sites_place_type": len(b), "in_both": len(keep),
        "jaccard": C.rnd(len(keep) / max(1, len(set(a) | set(b))), 4),
        "spearman_rank_of_common_sites": C.spearman([a[c]["rank"] for c in keep], [b[c]["rank"] for c in keep]) if len(keep) > 2 else None,
        "median_abs_rank_shift": C.quantile([abs(x) for x in shifts], 0.5) if shifts else None,
        "added_under_population": [brief(a[c]) for c in sorted(set(a) - set(b), key=lambda c: a[c]["rank"])],
        "dropped_under_population": [brief(b[c]) for c in sorted(set(b) - set(a), key=lambda c: b[c]["rank"])],
        "units_with_more_sites": _unit_shift(a.values(), b.values()),
    }


def _unit_shift(new, old) -> dict[str, int]:
    from collections import Counter
    # A candidate outside every Census 2011 polygon (e.g. a coastal estuary gap) has no unit;
    # it is reported as "unassigned", never forced into a district.
    key = lambda s: s["unit_key"] if s["unit_key"] is not None else "unassigned"  # noqa: E731
    n, o = Counter(map(key, new)), Counter(map(key, old))
    return {u: n[u] - o[u] for u in sorted(set(n) | set(o)) if n[u] != o[u]}


def access_at(gp: dict, t: str = "10") -> dict:
    run_key = f"car_capable|all|f{C.load_config()['access']['detour_factor']['value']}"
    runs = gp["g3_access"]["runs"]
    key = run_key if run_key in runs else next(k for k in runs if k.startswith("car_capable|all|"))
    return {"run": key, **runs[key]["thresholds"][t]}


def build() -> dict[str, Any]:
    pop, place, raw = run("population"), run("place_type"), run("population_raw")
    out: dict[str, Any] = {
        "title": "Settlement weighting: population (S37 WorldPop 2025) vs place type (previous baseline)",
        "method": __doc__.strip().split("\n\n")[1].replace("\n", " "),
        "totals_unchanged": {},
        "planner": {}, "intervention": {}, "access_10km": {}, "critical_sites": {}, "redundancy_pool": {},
    }
    # demand totals must not move: VAHAN-based units and statewide requirement
    rq_a, rq_b = pop["requirements.json"], place["requirements.json"]
    out["totals_unchanged"] = {
        "requirements_identical": C.serialize({k: v for k, v in rq_a.items() if k != "provenance"}) == C.serialize({k: v for k, v in rq_b.items() if k != "provenance"}),
        "forecast_identical": C.serialize({k: v for k, v in pop["demand_forecast.json"].items() if k != "provenance"}) == C.serialize({k: v for k, v in place["demand_forecast.json"].items() if k != "provenance"}),
    }
    for mode in ("efficiency", "equity"):
        out["planner"][mode] = compare_sites(site_rows(pop["portfolio.json"], mode), site_rows(place["portfolio.json"], mode))
        out["planner"][mode]["measures"] = {"population": pop["portfolio.json"]["portfolios"][mode]["measures"],
                                            "population_raw": raw["portfolio.json"]["portfolios"][mode]["measures"],
                                            "place_type": place["portfolio.json"]["portfolios"][mode]["measures"]}
        r = compare_sites(site_rows(raw["portfolio.json"], mode), site_rows(place["portfolio.json"], mode))
        s2 = compare_sites(site_rows(pop["portfolio.json"], mode), site_rows(raw["portfolio.json"], mode))
        out["planner"][mode]["population_raw_vs_place_type"] = {k: r[k] for k in ("sites_population", "in_both", "jaccard", "spearman_rank_of_common_sites")}
        out["planner"][mode]["population_vs_population_raw"] = {k: s2[k] for k in ("in_both", "jaccard", "spearman_rank_of_common_sites", "units_with_more_sites")}
        ia, ib = pop["decision_support.json"]["intervention_portfolios"][mode], place["decision_support.json"]["intervention_portfolios"][mode]
        out["intervention"][mode] = {
            "redundancy_ids": {"population": ia["redundancy_sites"]["candidate_ids"], "place_type": ib["redundancy_sites"]["candidate_ids"]},
            "measures": {"population": ia["measures"], "place_type": ib["measures"]},
            "verification_identical": ia["field_verification"]["site_ids"] == ib["field_verification"]["site_ids"],
        }
    ga, gb = pop["gap_layers.json"], place["gap_layers.json"]
    out["access_10km"] = {"population": access_at(ga), "population_raw": access_at(raw["gap_layers.json"]), "place_type": access_at(gb),
                          "note": "Settlement counts and distances do not depend on the weighting; only weighted shares and rankings do."}
    ca = ga["g4_resilience"]["single_site_removal"]["top_critical_sites"]
    cb = gb["g4_resilience"]["single_site_removal"]["top_critical_sites"]
    out["critical_sites"] = {"top10_population": [c["site_id"] for c in ca[:10]], "top10_place_type": [c["site_id"] for c in cb[:10]],
                             "top50_overlap": len({c["site_id"] for c in ca} & {c["site_id"] for c in cb})}
    ra = pop["decision_support.json"]["interventions"]["redundancy_candidates"]
    rb = place["decision_support.json"]["interventions"]["redundancy_candidates"]
    out["redundancy_pool"] = {"population": len(ra), "place_type": len(rb),
                              "common": len({r["candidate_id"] for r in ra} & {r["candidate_id"] for r in rb})}
    # baseline preservation: the place_type run against the committed pre-population outputs
    try:
        head = json.loads(subprocess.run(["git", "show", f"{BASELINE_REV}:outputs/prediction/portfolio.json"], cwd=C.ROOT,
                                         capture_output=True, check=True, encoding="utf-8").stdout)
        out["baseline_preserved"] = {
            mode: [s["candidate_id"] for s in site_rows(place["portfolio.json"], mode)] == [s["candidate_id"] for s in head["sites"][mode]]
            for mode in ("efficiency", "equity")}
        out["baseline_preserved"]["against"] = f"git {BASELINE_REV}:outputs/prediction/portfolio.json"
    except (subprocess.CalledProcessError, FileNotFoundError, KeyError) as exc:
        out["baseline_preserved"] = {"error": f"could not read the pre-population portfolio: {exc}"}
    bt = lambda b: {"verdict": b["verdict"], **{k: b["pooled_efficiency"][k] for k in ("ratio_planner_to_random", "bootstrap_95ci")}}  # noqa: E731
    out["holdout_backtest"] = {"population": bt(pop["planner_backtest.json"]), "population_raw": bt(raw["planner_backtest.json"]), "place_type": bt(place["planner_backtest.json"]),
                               "note": "The holdout rule was pre-registered with place-type weights; the population figure is a post-hoc check."}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true", help="replace a differing comparison file")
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
