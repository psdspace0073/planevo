"""Supply evidence (S48) vs the previous supply assumptions: the full engine run four ways, compared.

    PYTHONPATH=src python -m evinfra.prediction.supply_evidence_comparison            # writes outputs/supply/...
    PYTHONPATH=src python -m evinfra.prediction.supply_evidence_comparison --check
    PYTHONPATH=src python -m evinfra.prediction.supply_evidence_comparison --force

Runs pipeline.build() with the supply set (energy.supply_parameter_set) as assumption, kW only (rated kW, previous
availability), availability only (class kW, evidence availability) and evidence, all on the default demand
evidence. Records listed capacity by family and capacity scenario, the requirement, unit capacity gaps, region
states and planner portfolios, and tests explanations of the 2W/3W anomaly (public LEV demand far above listed
LEV capacity) without forcing them to reconcile.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import pipeline

OUT = Path("outputs/supply/supply_evidence_comparison.json")
RUNS = {"previous": ("assumption", "class"), "rated_kw_only": ("assumption", "rated"),
        "availability_only": ("evidence", "class"), "evidence": ("evidence", "rated")}


def run(sset: str, kw: str) -> dict[str, Any]:
    cfg = json.loads(C.CONFIG_PATH.read_text(encoding="utf-8"))
    cfg["energy"]["supply_parameter_set"]["value"] = sset
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "prediction_engine.json"
        if sset == "assumption" and kw == "rated":  # previous availability, rated kW
            cfg["energy"]["availability"] = cfg["energy"]["previous_supply_assumptions"]["availability"]
            cfg["energy"]["supply_parameter_set"]["value"] = "evidence"
        if sset == "evidence" and kw == "class":
            cfg["energy"]["charger_kw_basis"]["value"] = "class"
        path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return pipeline.build(C.ROOT, path)["payloads"]


def jaccard(a, b) -> float:
    a, b = set(a), set(b)
    return C.rnd(len(a & b) / max(1, len(a | b)), 4)


def build() -> dict[str, Any]:
    pay = {k: run(*v) for k, v in RUNS.items()}
    prev, new = pay["previous"], pay["evidence"]
    end = prev["demand_forecast.json"]["statewide"]["observed"][-1]["month"]
    h27, h30 = json.loads(C.CONFIG_PATH.read_text(encoding="utf-8"))["forecast"]["plan_horizons"]
    out: dict[str, Any] = {"title": "Supply evidence (S48) vs previous supply assumptions", "method": __doc__.strip().split("\n\n")[1].replace("\n", " "),
                           "runs": {k: {"supply_parameter_set": v[0], "charger_kw_basis": v[1]} for k, v in RUNS.items()},
                           "demand_unchanged": all(C.serialize(p["demand_forecast.json"].get("statewide")) == C.serialize(prev["demand_forecast.json"].get("statewide")) for p in pay.values())}
    out["capacity_kwh_day"] = {k: {cs: v["capacity_kwh_day_by_family"] for cs, v in p["requirements.json"]["capacity_scenarios"].items()} for k, p in pay.items()}
    out["statewide"] = {k: {hz: {f: {"demand_kwh_day": p["requirements.json"]["energy_requirement"][hz]["base"][f]["demand_kwh_day"],
                                      "additional_chargers": p["requirements.json"]["energy_requirement"][hz]["base"][f]["additional_chargers"]}
                                  for f in ("car", "lev")} for hz in (end, h27, h30)} for k, p in pay.items()}
    out["requirement_car_family_base"] = {k: {x: p["requirements.json"]["requirement_car_family"]["base"][x] for x in
                                              ("norm_sites_corridor_plus_urban", "requirement_2027_12", "requirement_2030_12", "binding_2027_12")} for k, p in pay.items()}
    ua = {r["unit_key"]: r for r in prev["requirements.json"]["district_units"]["rows"]}
    ub = {r["unit_key"]: r for r in new["requirements.json"]["district_units"]["rows"]}
    rows = [{"unit_key": u, "name": ua[u]["name"], "capacity_central_previous": ua[u]["capacity_kwh_day"]["central"],
             "capacity_central_evidence": ub[u]["capacity_kwh_day"]["central"], "capacity_gap_previous": ua[u]["capacity_gap"],
             "capacity_gap_evidence": ub[u]["capacity_gap"], "region_state_previous": {f: ua[u]["region_state"][f]["state"] for f in ("car", "lev")},
             "region_state_evidence": {f: ub[u]["region_state"][f]["state"] for f in ("car", "lev")}} for u in sorted(ua)]
    out["units"] = {"rows": rows,
                    "capacity_gap_changes": {f: sum(r["capacity_gap_previous"][f] != r["capacity_gap_evidence"][f] for r in rows) for f in ("car", "lev")},
                    "region_state_changes": {f: sum(r["region_state_previous"][f] != r["region_state_evidence"][f] for r in rows) for f in ("car", "lev")},
                    "capacity_gap_counts": {k: p["requirements.json"]["district_units"]["capacity_gap_counts"] for k, p in (("previous", prev), ("evidence", new))},
                    "region_state_counts": {k: p["requirements.json"]["district_units"]["region_state_counts"] for k, p in (("previous", prev), ("evidence", new))}}
    out["planner"] = {m: {"jaccard_vs_previous": {k: jaccard([s["candidate_id"] for s in prev["portfolio.json"]["sites"][m]],
                                                             [s["candidate_id"] for s in p["portfolio.json"]["sites"][m]]) for k, p in pay.items()}}
                      for m in ("efficiency", "equity")}
    # ---- the 2W/3W anomaly: public LEV demand vs listed LEV capacity, under each explanation
    s48 = json.loads((C.ROOT / "data/processed/S48_summary.json").read_text(encoding="utf-8"))
    a = s48["lev_anomaly_inputs"]
    e = new["requirements.json"]["energy_parameters"]
    d_lev = new["requirements.json"]["energy_requirement"][end]["base"]["lev"]["demand_kwh_day"]
    lev_cap_central = out["capacity_kwh_day"]["evidence"]["central"]["lev"]
    u = e["utilisation"]["base"]
    ut = s48["utilisation"]
    out["lev_anomaly"] = {
        "observed_month": end, "lev_public_demand_kwh_day_evidence": d_lev,
        "listed_lev_capacity_kwh_day_central": lev_cap_central,
        "implied_utilisation_of_usable_hours": C.rnd(u * d_lev / lev_cap_central, 3) if lev_cap_central else None,
        "tests": [
            {"explanation": "power ratings", "measure": "LEV demand / LEV nameplate over 24 h, at BEE ratings and at the 12 kW standard maximum for every LEV row",
             "at_bee_ratings": C.rnd(d_lev / a["lev_nameplate_kwh_per_day_24h"], 3), "at_12kw_every_row": C.rnd(d_lev / a["lev_nameplate_if_all_at_12kw_kwh_per_day"], 3),
             "verdict": f"does not explain: even at the standard maximum, demand needs {100 * d_lev / a['lev_nameplate_if_all_at_12kw_kwh_per_day']:.0f}% of 24-hour LEV nameplate, against {100 * ut['implied_utilisation_24h']['lt_only']:.1f}% measured for all listed chargers (BESCOM LT, FY24)"},
            {"explanation": "listing coverage", "measure": "listed Karnataka stations by source", "bee_charger_rows": 8246, "bhel_registered_stations_2026_03": 6805,
             "omc_installed_2026_03": 2400, "lev_rows_from_one_aggregator_ujoy": a["lev_rows_by_cpo_top"].get("UJOY"),
             "verdict": "not testable for LEV: no register of LEV chargers or swap stations outside BEE was acquired; BEE already lists 5,831 LEV rows, two-thirds from one aggregator with area-only addresses"},
            {"explanation": "battery swapping and depots", "measure": "LT-6(c) includes battery swapping; no count of swap stations or their energy was acquired",
             "verdict": "not testable; hire 2W (32,898 BEVs) swap at operator stations (S38: 4% company swapping for commercial e-2W, 56% for e-3W), which the engine does not count as public"},
            {"explanation": "private / OEM and host-connection charging", "measure": "BESCOM FY24 metered EV-tariff energy vs the engine's FY24 public demand in BESCOM's units",
             "bescom_lt_kwh_day": ut["lt_kwh_per_day"], "bescom_lt_plus_ht_kwh_day": ut["lt_plus_ht_kwh_per_day"],
             "verdict": "metered EV-tariff energy is a lower bound on public charging (chargers on host connections are billed under the host's tariff) and HT includes depots; see the BESCOM-area comparison in reports/SUPPLY_EVIDENCE_REPORT.md"},
            {"explanation": "demand assumptions", "measure": "public share of personal e-2W energy (stated main location 0.42)",
             "verdict": "most likely contributor: the engine's capacity is listed kW x hours x an assumed 5% utilisation, so any public demand above 5% of nameplate reads as shortage; measured utilisation of listed chargers is low (BESCOM LT, FY24). Demand cannot be reconciled with low utilisation unless most stated-public 2W charging is not on listed chargers or is overstated."},
        ],
    }
    out["rated_kw_rows"] = new["supply_summary.json"].get("rated_kw_rows") if "rated_kw_rows" in new["supply_summary.json"] else None
    return out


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
