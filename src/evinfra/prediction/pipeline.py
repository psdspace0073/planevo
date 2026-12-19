"""Single entry point for the Karnataka prediction and decision engine.

    PYTHONPATH=src python -m evinfra.prediction.pipeline            # build; refuse to replace differing outputs
    PYTHONPATH=src python -m evinfra.prediction.pipeline --force    # replace differing outputs
    PYTHONPATH=src python -m evinfra.prediction.pipeline --check    # rebuild in memory, compare, write nothing

Runs stages 0-8 in order from the processed register datasets, writes deterministic JSON to
outputs/prediction/, and records every input and output SHA-256 in run_manifest.json and
checksums_sha256.txt. Any stage failure stops the run with a clear message (exit code 2).
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path
from typing import Any

from evinfra.prediction import (
    backtest,
    costing,
    decision,
    forecast,
    gaps,
    ingest,
    national,
    planner,
    requirements,
    supply,
)
from evinfra.prediction import common as C

OUTPUT_FILES = (
    "data_audit.json", "supply_summary.json", "supply_sites.json", "demand_forecast.json", "gap_layers.json",
    "gap_segments.geojson", "requirements.json", "pmedrive_costing.json", "portfolio.json",
    "portfolio_sites.geojson", "planner_backtest.json", "national_indicators.json", "decision_support.json",
    "proposal_export.csv", "test_c_audit_sample.csv", "engine_summary.json",
)


def segments_geojson(gap_out: dict) -> dict:
    feats = []
    for s in gap_out["g1_corridor"]["segments"]:
        props = {k: v for k, v in s.items() if k != "pieces"}
        feats.append({"type": "Feature", "geometry": {"type": "MultiLineString", "coordinates": s["pieces"]},
                      "properties": props})
    return {"type": "FeatureCollection", "name": "karnataka_dc_corridor_gaps_S20",
            "crs_note": "WGS84 (EPSG:4326) longitude, latitude", "features": feats}


def slim_gaps(gap_out: dict) -> dict:
    """Gap layer JSON without the per-piece geometry (that goes to gap_segments.geojson)."""
    out = dict(gap_out)
    g1 = dict(out["g1_corridor"])
    g1["segments"] = [{k: v for k, v in s.items() if k != "pieces"} for s in g1["segments"]]
    out["g1_corridor"] = g1
    return out


def summary(audit, sup, fc, gp, rq, cs, pl, bt, nat, ds=None) -> dict[str, Any]:
    st = fc["statewide"]
    eff = pl["portfolios"]["efficiency"]
    base_g1 = gp["g1_corridor"]["runs"]["dc_car|all|S20"]
    g2_key = "all_public|all|k5|R3"
    g3_key = f"car_capable|all|f{C.load_config()['access']['detour_factor']['value']}"
    return {
        "title": "Karnataka EV charging prediction engine: key results",
        "as_of_data": {"registrations_through": st["observed"][-1]["month"],
                       "bee_list_through": "2025-10-26 (BEE list S15)", "ocm_snapshot": "2026-11-29", "osm_extract": "2026-10-23"},
        "supply": {"sites": sup["sites"], "grades": sup["grades"], "car_capable_public_sites": sup["car_capable_public_sites"],
                   "dc_car_public_sites": sup["dc_car_public_sites"], "listed_chargers_by_class": sup["listed_chargers_by_class"],
                   "status": "derived; listed, not operational"},
        "forecast": {"selected_model": st["selected_model"],
                     "mean_mase": (st["ensemble_candidate"]["score"]["mean_mase"] if st["selected_model"].startswith("ENS")
                                   else st["backtest_scores"][st["selected_model"]]["mean_mase"]),
                     "seasonal_naive_mase": st["backtest_scores"]["M0"]["mean_mase"],
                     "test_a_passed": st["test_a"]["passed"], "test_f_range_honesty_passed": st["range_honesty"]["passed"],
                     "test_f_coverage": st["range_honesty"]["coverage"],
                     "next_12_months": {q: C.rnd(st["forecast"][11][f"cum_{q}"], 0) for q in ("p10", "p50", "p90")},  # cumulative band, not a sum of monthly quantiles
                     "cumulative_2027_12": st["cumulative_registrations_at_horizon"]["2027-12"],
                     "cumulative_2030_12": st["cumulative_registrations_at_horizon"]["2030-12"],
                     "long_horizon_trend": {k: fc["long_horizon_trend"][k] for k in ("method", "status", "validation", "segments")},
                     "observed_annual": st["observed_annual"],
                     "monthly": [{"month": o["month"], "observed": o["value"]} for o in st["observed"]]
                     + [{"month": p["month"], "p10": p["p10"], "p50": p["p50"], "p90": p["p90"], "status": p["status"]}
                        for p in st["forecast"][:24]]},
        "gaps": {"corridor_km": base_g1["corridor_km"], "dc_gap_km_S20": base_g1["gap_km"],
                 "dc_compliant_share": base_g1["compliant_share"], "dc_sites_needed_one_side": base_g1["sites_needed_one_side"],
                 "verify_first_gap_km": gp["g1_corridor"]["verify_first_gap_km_dc_S20"],
                 "heavy_duty_nh_compliant_share": gp["g1_corridor"]["heavy_duty_nh"]["compliant_share"],
                 "urban_proxy_cells": gp["g2_urban_grid"]["runs"][g2_key]["urban_proxy_cells"],
                 "urban_gap_cells": gp["g2_urban_grid"]["runs"][g2_key]["gap_cells"],
                 "settlements": gp["g3_access"]["settlements"],
                 "car_access_beyond_10km_share": gp["g3_access"]["runs"][g3_key]["thresholds"]["10"]["share_beyond"],
                 "towns_cities_single_site": gp["g4_resilience"]["towns_and_cities"].get("single_site", 0),
                 "rank_stability": {k: {"median_spearman": v["median_spearman"], "publish": v["publish"],
                                        "top5": [r["district"] for r in v["ranking"][:5]]} for k, v in gp["rank_stability"].items()}},
        "requirements": {"car_family": rq["requirement_car_family"], "norm": {
            "corridor_dc_sites": rq["norm_requirement"]["corridor_dc_sites"], "urban_cells": rq["norm_requirement"]["urban_cells"],
            "heavy_duty_nh_sites": rq["norm_requirement"]["heavy_duty_nh_sites"]},
            "region_state_counts": rq["district_units"]["region_state_counts"],
            "top_tornado_car": rq["tornado_car_2027_12"][:3]},
        "costing": {c: {k: v[k] for k in ("total_project_cost", "public_cost", "operator_contribution")} for c, v in cs["per_category"].items()},
        "portfolio_efficiency": {"budget_inr_lakh": eff["budget_inr_lakh"], **eff["measures"],
                                 "random_mean_objective": eff["baselines"]["random"]["objective_mean"],
                                 "best_baseline_objective": max(v["objective"] for k, v in eff["baselines"].items() if k != "random"),
                                 "beats_all_baselines": eff["beats_all_baselines"]},
        "portfolio_equity": pl["portfolios"]["equity"]["measures"],
        "sensitivity_median_jaccard": pl["sensitivity_efficiency"]["median_jaccard"],
        "stress_test_d": pl["stress_test_d"]["variants"],
        "backtest": {"verdict": bt["verdict"], **bt["pooled_efficiency"], "secondary": bt["secondary_condition"]},
        "national": {"karnataka_bee_rank": nat["karnataka"]["bee_rank"], "states": len(nat["states"]),
                     "flagged_offices": [f["rto_code"] for f in nat["flagged_offices"]]},
        "data_audit_flags": {"s26_minus_s35_total": audit["datasets"]["S26"]["s35_minus_s26_total"],
                             "bee_rows_with_operating_status": audit["datasets"]["S18"]["rows_with_operating_status"]},
        "capacity_scenarios": {k: v["capacity_kwh_day_by_family"] for k, v in rq["capacity_scenarios"].items()},
        "supply_evidence": {"counting_units": sup["counting_units"], "status_ladder": sup["status_ladder"],
                            "confidence_by_grade": sup["confidence_by_grade"]},
        "demand_evidence": {"ev_share_by_segment_2026": {k: v["2026_jan_sep"]["ev_share"] for k, v in fc["demand_evidence"]["ev_share_by_segment_statewide"].items()},
                            "largest_increase_in_rolling_growth": fc["demand_evidence"]["largest_increase_in_rolling_growth"],
                            "bulk_registration_spikes": len(fc["demand_evidence"]["bulk_registration_spikes"]),
                            "head_office_flags": fc["demand_evidence"]["head_office_anomaly"]["flagged_rtos"]},
        "compliance_report": {k: {kk: vv for kk, vv in v.items() if kk not in ("source", "screen", "applies_to")}
                              for k, v in gp["compliance_report"].items() if isinstance(v, dict)},
        "travel_time": {"thresholds_min": gp["g3b_travel_time"]["thresholds_min"], "graph": gp["g3b_travel_time"]["graph"]},
        "resilience": {"critical_sites": gp["g4_resilience"]["single_site_removal"]["critical_sites"],
                       "settlements_depending_on_one_site": gp["g4_resilience"]["single_site_removal"]["settlements_depending_on_one_site"]},
        "region_states": rq["district_units"]["region_state_counts"],
        "capacity_gaps": rq["district_units"]["capacity_gap_counts"],
        "additional_chargers_by_class_base": rq["requirement_car_family"]["base"],
        "scenario_variable_runs_2027": [r for r in rq["scenario_variable_runs"] if r["horizon"] == "2027-12"],
        "driver_register_check": rq["demand_driver_register"]["double_counting_check"],
        "gap_register_severity": ds["gap_register"]["severity_counts"] if ds else None,
        "intervention_counts": ds["interventions"]["counts"] if ds else None,
        "intervention_portfolios": {m: {"field_verification": {k: v for k, v in p["field_verification"].items() if k in ("sites_planned", "public_cost_inr_lakh")},
                                        "redundancy_sites": {k: v for k, v in p["redundancy_sites"].items() if k != "candidate_ids"},
                                        "new_sites_from_planner": p["new_sites_from_planner"],
                                        "total_public_cost_inr_lakh": p["total_public_cost_inr_lakh"], "within_budget": p["within_budget"]}
                                    for m, p in ds["intervention_portfolios"].items()} if ds else None,
        "validation_matrix": [{k: v for k, v in r.items() if k in ("test", "outcome")} for r in ds["validation_matrix"]] if ds else None,
        "stability_classes": pl["sensitivity_efficiency"]["stability_classes"],
        "status_legend": {"observed": "read from a source", "derived": "computed from sources without assumptions",
                          "modelled": "model output within its validated range", "assumption": "team choice, unsourced",
                          "scenario_unvalidated": "beyond the validated forecast horizon. " + C.LONG_HORIZON_LABEL},
    }


def build(root: Path = C.ROOT, cfg_path: Path = C.CONFIG_PATH) -> dict[str, Any]:
    t0 = time.time()
    cfg = C.load_config(cfg_path)
    timings = {}

    def stage(name: str, fn, *args):
        t = time.time()
        C.log.info("stage %s ...", name)
        try:
            out = fn(*args)
        except C.EngineError:
            raise
        except Exception as exc:  # centralised error handling: name the failing stage
            raise C.EngineError(f"stage {name} failed: {type(exc).__name__}: {exc}") from exc
        timings[name] = round(time.time() - t, 1)
        C.log.info("stage %s done in %.1fs", name, timings[name])
        return out

    inp = stage("0_ingest_load", ingest.Inputs, cfg, root)
    audit = stage("0_ingest_audit", ingest.build_audit, inp)
    sites, sup, site_tab = stage("1_supply", supply.run, inp)
    fc = stage("2_forecast", forecast.run, inp)
    gp, pin = stage("3_gaps", gaps.run, inp, sites)
    rq = stage("4_requirements", requirements.run, inp, sites, fc, gp)
    cs = stage("5_costing", costing.run, cfg)
    pl = stage("6_planner", planner.run, inp, sites, pin, fc, cfg)
    bt = stage("7_backtest", backtest.run, inp, sites, pin, fc)
    nat = stage("8_national", national.run, inp)
    ds, proposals_csv, test_c_csv = stage("9_decision", decision.run, inp, sites, gp, pin, fc, rq, pl, bt, cs)
    prov = C.provenance(cfg_path, inp.paths, root)
    for obj in (audit, sup, fc, gp, rq, cs, pl, bt, nat, ds):
        obj["provenance"] = prov
    payloads = {
        "data_audit.json": audit,
        "supply_summary.json": sup,
        "supply_sites.json": {**site_tab, "provenance": prov, "status": C.DERIVED,
                              "attribution": "Source: Bureau of Energy Efficiency (BEE), Ministry of Power; Open Charge Map contributors; OpenStreetMap contributors (ODbL)"},
        "demand_forecast.json": fc,
        "gap_layers.json": slim_gaps(gp),
        "gap_segments.geojson": segments_geojson(gp),
        "requirements.json": rq,
        "pmedrive_costing.json": cs,
        "portfolio.json": pl,
        "portfolio_sites.geojson": planner.geojson(pl, "efficiency"),
        "planner_backtest.json": bt,
        "national_indicators.json": nat,
        "decision_support.json": ds,
        "proposal_export.csv": proposals_csv,
        "test_c_audit_sample.csv": test_c_csv,
        "engine_summary.json": {**summary(audit, sup, fc, gp, rq, cs, pl, bt, nat, ds), "provenance": prov},
    }
    for name, obj in payloads.items():
        if isinstance(obj, bytes):
            continue
        text = C.serialize(obj).decode("utf-8")
        for bad in C.FORBIDDEN_FIELDS:
            if f'"{bad}"' in text:
                raise C.EngineError(f"{name} contains forbidden field {bad}")
    C.log.info("engine built in %.1fs", time.time() - t0)
    return {"payloads": payloads, "timings": timings, "provenance": prov}


def manifest(payloads: dict[str, Any], prov: dict) -> tuple[dict, bytes]:
    outs = {name: C.sha256_bytes(obj if isinstance(obj, bytes) else C.serialize(obj)) for name, obj in payloads.items()}
    man = {
        "engine": "evinfra.prediction",
        "entry_point": "PYTHONPATH=src python -m evinfra.prediction.pipeline",
        "outputs_sha256": outs,
        "inputs": prov,
        "determinism": "Outputs are byte-identical on rerun with the same inputs and configuration (no timestamps or timings are written).",
    }
    lines = "".join(f"{h}  outputs/prediction/{n}\n" for n, h in sorted(outs.items()))
    return man, lines.encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="replace differing engine outputs")
    ap.add_argument("--check", action="store_true", help="rebuild in memory and compare with outputs/prediction/")
    ap.add_argument("--out", type=Path, default=C.OUT_DIR, help="output directory (default outputs/prediction)")
    args = ap.parse_args(argv)
    C.setup_logging()
    try:
        res = build()
    except C.EngineError as exc:
        C.log.error("ENGINE FAILED: %s", exc)
        return 2
    payloads = res["payloads"]
    man, checks = manifest(payloads, res["provenance"])
    payloads = {**payloads, "run_manifest.json": man}
    if args.check:
        diff = []
        for name, obj in payloads.items():
            p = args.out / name
            if not p.exists() or p.read_bytes() != (obj if isinstance(obj, bytes) else C.serialize(obj)):
                diff.append(name)
        c = args.out / "checksums_sha256.txt"
        if not c.exists() or c.read_bytes() != checks:
            diff.append("checksums_sha256.txt")
        if diff:
            C.log.error("CHECK FAILED: differs from saved outputs: %s", ", ".join(diff))
            return 1
        C.log.info("CHECK PASSED: %d outputs byte-identical", len(payloads) + 1)
        return 0
    try:
        for name, obj in payloads.items():
            status = C.write_output(args.out / name, obj, force=args.force)
            C.log.info("%-30s %s", name, status)
        C.log.info("%-30s %s", "checksums_sha256.txt", C.write_output(args.out / "checksums_sha256.txt", checks, force=args.force))
    except C.EngineError as exc:
        C.log.error("ENGINE FAILED: %s", exc)
        return 2
    C.log.info("stage timings (s): %s", res["timings"])
    return 0


if __name__ == "__main__":
    logging.captureWarnings(True)
    sys.exit(main())
