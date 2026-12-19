"""Demand evidence (S46) vs the previous assumptions: the full engine run four ways, compared.

    PYTHONPATH=src python -m evinfra.prediction.demand_evidence_comparison            # writes outputs/demand/...
    PYTHONPATH=src python -m evinfra.prediction.demand_evidence_comparison --check    # compare, write nothing
    PYTHONPATH=src python -m evinfra.prediction.demand_evidence_comparison --force    # replace a differing file

Runs pipeline.build() with (energy.parameter_set, energy.fleet_basis) = (assumption, since_2022) [the previous
engine], (assumption, registered_stock) [fleet only], (evidence, since_2022) [factors only] and (evidence,
registered_stock) [the new default]. Records statewide demand by segment and family, the energy and binding
requirement, unit demand and region states, shortage dates and planner portfolios; then attributes the statewide
change to each factor family by swapping one family at a time (km/day, kWh/km, public share, fleet).
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import pipeline
from evinfra.prediction import requirements as R

OUT = Path("outputs/demand/demand_evidence_comparison.json")
RUNS = {"previous": ("assumption", "since_2022"), "fleet_only": ("assumption", "registered_stock"),
        "factors_only": ("evidence", "since_2022"), "evidence": ("evidence", "registered_stock")}


def raw_cfg() -> dict:
    return json.loads(C.CONFIG_PATH.read_text(encoding="utf-8"))


def run(params: str, fleet: str) -> dict[str, Any]:
    cfg = raw_cfg()
    cfg["energy"]["parameter_set"]["value"] = params
    cfg["energy"]["fleet_basis"]["value"] = fleet
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "prediction_engine.json"
        path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return pipeline.build(C.ROOT, path)["payloads"]


def statewide(rq: dict, hz: str, cfg: dict) -> dict[str, Any]:
    e = rq["energy_requirement"][hz]["base"]
    return {"fleet_by_segment": e["fleet_proxy"], "demand_kwh_day_by_family": {f: e[f]["demand_kwh_day"] for f in ("car", "lev")},
            "demand_kwh_day_by_segment": segment_demand(e["fleet_proxy"], cfg),
            "additional_chargers": {f: e[f]["additional_chargers"] for f in ("car", "lev")}}


def segment_demand(fleet: dict[str, float], cfg: dict) -> dict[str, float]:
    return {s: C.rnd(v, 1) for s, v in R.seg_demand(fleet, cfg, "base").items()}


def jaccard(a: list, b: list) -> float:
    a, b = set(a), set(b)
    return C.rnd(len(a & b) / max(1, len(a | b)), 4)


def attribution(prev: dict, new: dict) -> list[dict]:
    """Statewide base public demand (kWh/day, observed fleet) as one factor family at a time moves to evidence."""
    cfg_prev, cfg_new = _with_set(raw_cfg(), "assumption"), _with_set(raw_cfg(), "evidence")
    end = prev["demand_forecast.json"]["statewide"]["observed"][-1]["month"]
    fleet_prev = prev["requirements.json"]["energy_requirement"][end]["base"]["fleet_proxy"]
    fleet_new = new["requirements.json"]["energy_requirement"][end]["base"]["fleet_proxy"]
    fam = R.family_of(cfg_new)

    def fam_sum(d):
        return {f: C.rnd(sum(v for s, v in d.items() if fam.get(s) == f), 1) for f in ("car", "lev")}

    rows, cfg = [], copy.deepcopy(cfg_prev)
    rows.append({"step": "previous engine (assumptions, fleet since 2022)", **fam_sum(R.seg_demand(fleet_prev, cfg, "base"))})
    rows.append({"step": "+ fleet: registered stock (pre-2022 added)", **fam_sum(R.seg_demand(fleet_new, cfg, "base"))})
    for key, label in (("km_per_day", "+ daily km: surveyed (S38)"), ("kwh_per_km", "+ kWh/km: certified, maker-weighted (S39/S40)"),
                       ("public_share", "+ public share: surveyed (S38)")):
        cfg["energy"][key] = cfg_new["energy"][key]
        rows.append({"step": label, **fam_sum(R.seg_demand(fleet_new, cfg, "base"))})
    return rows


def _with_set(cfg: dict, choice: str) -> dict:
    cfg["energy"]["parameter_set"]["value"] = choice
    return C.apply_parameter_set(cfg)


def units(rq: dict) -> dict[str, dict]:
    return {r["unit_key"]: r for r in rq["district_units"]["rows"]}


def build() -> dict[str, Any]:
    pay = {k: run(*v) for k, v in RUNS.items()}
    prev, new = pay["previous"], pay["evidence"]
    end = prev["demand_forecast.json"]["statewide"]["observed"][-1]["month"]
    h27, h30 = raw_cfg()["forecast"]["plan_horizons"]
    out: dict[str, Any] = {
        "title": "Demand evidence (S46) vs previous assumptions",
        "method": __doc__.strip().split("\n\n")[1].replace("\n", " "),
        "runs": {k: {"energy.parameter_set": v[0], "energy.fleet_basis": v[1]} for k, v in RUNS.items()},
        "registrations_unchanged": C.serialize({k: v for k, v in prev["demand_forecast.json"].items() if k != "provenance"})
        == C.serialize({k: v for k, v in new["demand_forecast.json"].items() if k != "provenance"}),
    }
    cfgs = {k: _with_set(raw_cfg(), v[0]) for k, v in RUNS.items()}
    out["statewide"] = {k: {hz: statewide(p["requirements.json"], hz, cfgs[k]) for hz in (end, h27, h30)} for k, p in pay.items()}
    out["requirement_car_family_base"] = {k: p["requirements.json"]["requirement_car_family"]["base"] for k, p in pay.items()}
    out["attribution_observed_fleet"] = attribution(prev, new)
    # units: demand, demand/capacity and region states, old vs new
    up, un = units(prev["requirements.json"]), units(new["requirements.json"])
    rows = []
    for u in sorted(up):
        a, b = up[u], un[u]
        rows.append({"unit_key": u, "name": a["name"],
                     "demand_kwh_day_previous": a["demand_kwh_day_base"], "demand_kwh_day_evidence": b["demand_kwh_day_base"],
                     "fleet_previous": sum(a["fleet_proxy_by_segment"].values()), "fleet_evidence": sum(b["fleet_proxy_by_segment"].values()),
                     "region_state_previous": {f: a["region_state"][f]["state"] for f in ("car", "lev")},
                     "region_state_evidence": {f: b["region_state"][f]["state"] for f in ("car", "lev")},
                     "capacity_gap_previous": a["capacity_gap"], "capacity_gap_evidence": b["capacity_gap"],
                     "shortage_central_previous": {f: a["shortage"][f]["shortage_month_by_capacity_scenario"]["central"] for f in ("car", "lev")},
                     "shortage_central_evidence": {f: b["shortage"][f]["shortage_month_by_capacity_scenario"]["central"] for f in ("car", "lev")}})
    rank = {}
    for f in ("car", "lev"):
        xs = [r["demand_kwh_day_previous"][f] for r in rows]
        ys = [r["demand_kwh_day_evidence"][f] for r in rows]
        rank[f] = {"spearman_unit_demand": C.spearman(xs, ys),
                   "top_unit_previous": max(rows, key=lambda r: r["demand_kwh_day_previous"][f])["unit_key"],
                   "top_unit_evidence": max(rows, key=lambda r: r["demand_kwh_day_evidence"][f])["unit_key"],
                   "region_state_changes": sum(r["region_state_previous"][f] != r["region_state_evidence"][f] for r in rows),
                   "capacity_gap_changes": sum(r["capacity_gap_previous"][f] != r["capacity_gap_evidence"][f] for r in rows)}
    out["units"] = {"summary": rank, "rows": rows,
                    "region_state_counts": {k: p["requirements.json"]["district_units"]["region_state_counts"] for k, p in (("previous", prev), ("evidence", new))},
                    "capacity_gap_counts": {k: p["requirements.json"]["district_units"]["capacity_gap_counts"] for k, p in (("previous", prev), ("evidence", new))}}
    out["planner"] = {}
    for mode in ("efficiency", "equity"):
        ids = {k: [s["candidate_id"] for s in p["portfolio.json"]["sites"][mode]] for k, p in pay.items()}
        out["planner"][mode] = {"sites": {k: len(v) for k, v in ids.items()}, "jaccard_vs_previous": {k: jaccard(ids["previous"], v) for k, v in ids.items()},
                                "measures": {k: p["portfolio.json"]["portfolios"][mode]["measures"] for k, p in (("previous", prev), ("evidence", new))}}
    out["tornado_evidence"] = {"car_2027_12": new["requirements.json"]["tornado_car_2027_12"], "lev_2027_12": new["requirements.json"]["tornado_lev_2027_12"]}
    out["fleet_basis"] = new["requirements.json"]["fleet_basis"]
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
