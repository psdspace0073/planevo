"""Stage 9: decision support - five-gap register, intervention engine, proposals, governance and validation.

Builds on stages 1-8; it does not recompute their results.

* Gap register (Design doc section 3.3, Figure 3): for every crosswalk unit and charger family, five
  independent flags - access, capacity, reliability, resilience, policy - each with evidence,
  severity and the cheapest effective intervention (Design doc Table 6). Never a single score.
* Intervention engine (Design doc section 3.5): repair, energise, upgrade connectors, raise power or add
  units, extend access, correct captive records, shared residential charging, redundancy, new site,
  field verification. Two budget modes (efficiency, equity): field verification and redundancy are
  funded first within capped budget shares, the remaining budget goes to the existing budgeted
  planner with the redundancy sites preselected, so nothing is counted twice.
* Proposals, stakeholder views, delivery-tracker contract, evidence ledger, decision log,
  hand-label audit sample (test C) and the Design doc validation matrix (tests A-G).
"""

from __future__ import annotations

import csv
import io
import random
from collections import Counter, defaultdict
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import costing as COST
from evinfra.prediction import gaps as GAPS
from evinfra.prediction import geo
from evinfra.prediction import planner as PL
from evinfra.prediction import supply as SUP

FAMILIES = ("car", "lev")


def programme_milestones(inp) -> dict:
    """S65 programme-level milestone records (14 stages); blank stages are undocumented, never inferred."""
    rows = C.read_csv(inp._path("S65_programme_milestones"))
    stages = [k for k in rows[0] if k not in ("programme_id", "scheme", "implementing_agency", "geography", "capacity", "funding",
                                              "stages_documented", "planned_completion", "sources")]
    return {"stages": stages,
            "programmes": [{"programme_id": r["programme_id"], "scheme": r["scheme"], "capacity": r["capacity"], "funding": r["funding"],
                            "documented": {s: r[s] for s in stages if r[s]}, "missing_stages": [s for s in stages if not r[s]],
                            "planned_completion": r["planned_completion"], "sources": r["sources"]} for r in rows],
            "status": "officially_reported (programme level); no project-level milestone record is held"}


def severity(value: float | None, bands: dict, higher_is_worse: bool = True) -> str:
    if value is None:
        return "unknown"
    if higher_is_worse:
        return "high" if value >= bands["high"] else ("medium" if value >= bands["medium"] else "low")
    return "high" if value < bands["high"] else ("medium" if value < bands["medium"] else "low")


# ---------------------------------------------------------------------- gap register
def gap_register(inp: Any, cfg: dict, sites: list[dict], gp: dict, pin: dict, rq: dict) -> list[dict]:
    sev = cfg["decision"]["gap_severity"]
    c2u = inp.census_to_unit()
    f = cfg["access"]["detour_factor"]["value"]
    pts = pin["settlements"]
    lev_sites = [s for s in SUP.supply_filter(sites, "all_public") if "lev" in s["classes"]]
    dist = {"car": pin["car_dist"], "lev": GAPS.nearest_distances(pts, lev_sites)}
    crit = gp["g4_resilience"]["single_site_removal"]["top_critical_sites"]
    crit_by_unit = defaultdict(list)
    for c in crit:
        crit_by_unit[c["unit_key"]].append(c)
    samp_unit = [c2u.get(d) if d else None for d in pin["sample_district"]]
    rows = []
    for urow in rq["district_units"]["rows"]:
        unit = urow["unit_key"]
        ids = [i for i, p in enumerate(pts) if p["unit_key"] == unit]
        usites = [s for s in sites if s["unit_key"] == unit]
        corr_tot = sum(pin["samples"][i]["len_km"] for i, uk in enumerate(samp_unit) if uk == unit)
        corr_gap = sum(pin["samples"][i]["len_km"] for i, uk in enumerate(samp_unit) if uk == unit and pin["sample_gap"][i])
        cells_unit = [c for c in pin["gap_cells"] if c2u.get(pin["cell_district"][c]) == unit]
        for fam in FAMILIES:
            beyond = sum(1 for i in ids if dist[fam][i] is None or dist[fam][i] * f > 10) / len(ids) if ids else None
            ratio = urow["demand_to_capacity_central"][fam]
            fam_sites = [s for s in usites if s["access"] != "restricted" and (
                (fam == "car" and s["car_capable"]) or (fam == "lev" and "lev" in s["classes"]))]
            unknown_status = sum(1 for s in fam_sites if not s["ocm_reported_status"])
            not_op = [s["site_id"] for s in fam_sites if s["ocm_reported_status"] in ("Not Operational", "Temporarily Unavailable")]
            towns_single = sorted({t for c in crit_by_unit.get(unit, []) for t in c["dependent_towns_cities"]}) if fam == "car" else []
            corridor_share = 1 - corr_gap / corr_tot if corr_tot else None
            flags = {
                "access": {"value": C.rnd(beyond, 4), "measure": "share of settlements > 10 km road-equivalent from a compatible site",
                           "severity": severity(beyond, sev["access_share_beyond_10km"]),
                           "intervention": "new site" if beyond and beyond >= sev["access_share_beyond_10km"]["medium"] else "monitor"},
                "capacity": {"value": ratio, "measure": ("demand / CENTRAL practical capacity" if "capacity_band" in urow else "demand / CENTRAL compatible capacity"),
                             "state": urow["capacity_gap"][fam], **({"band": urow["capacity_band"][fam]} if "capacity_band" in urow else {}),
                             "severity": severity(ratio, sev["capacity_ratio"]) if ratio is not None else "unknown",
                             "intervention": ("check the demand estimate and unlisted supply before building"
                                              if urow.get("capacity_band", {}).get(fam) == "exceeds operational capacity" else
                                              "add guns at existing sites (pooling raises practical capacity); then new sites" if "capacity_band" in urow and ratio and ratio > 1 else
                                              "raise power or add units at existing sites; then new sites" if ratio and ratio > 1 else "monitor")
                             if ratio is not None else "field verification (no compatible capacity listed)"},
                "reliability": {"value": None, "state": "unknown - verify first" if unknown_status else "crowd status only",
                                "sites_without_status": unknown_status, "crowd_reported_not_operational": not_op,
                                "severity": "unknown", "intervention": "field verification" + ("; repair (operator)" if not_op else ""),
                                "note": "No source records operating status; uptime is never invented."},
                "resilience": {"value": len(towns_single), "measure": "towns/cities served by a single compatible site (modelled removal)",
                               "towns": towns_single, "critical_sites": len(crit_by_unit.get(unit, [])) if fam == "car" else None,
                               "severity": severity(len(towns_single), sev["resilience_single_site_towns"]) if fam == "car" else "not assessed",
                               "intervention": "second site nearby" if towns_single else "monitor",
                               "note": "Modelled from the listed inventory; not operational reliability." if fam == "car" else "LEV resilience not assessed (no LEV access radius norm)"},
                "policy": {"value": C.rnd(corridor_share, 4), "measure": "DC corridor compliance (20 km) of NH/SH km in the unit; urban 1 km cells without a site",
                           "urban_gap_cells": len(cells_unit), "corridor_km": C.rnd(corr_tot, 1),
                           "severity": severity(corridor_share, sev["policy_corridor_compliance"], higher_is_worse=False) if fam == "car" else "not assessed",
                           "intervention": "compliance report; new corridor / grid sites" if fam == "car" else "not assessed (norms are for public stations)"},
            }
            rows.append({"unit_key": unit, "name": urow["name"], "family": fam, "flags": flags,
                         "region_state": urow["region_state"][fam],
                         "geography_basis": "crosswalk unit: settlements and sites by Census 2011 polygon; demand by registering office"})
    return rows


# ---------------------------------------------------------------------- non-build interventions
def ladder(cfg: dict, sites: list[dict], register: list[dict]) -> list[dict]:
    """Design doc Table 6 interventions that do not need a new site, with owner and evidence."""
    bench = cfg["costing"]["evse_benchmark_inr_lakh_incl_gst"]
    out = []
    for s in sites:
        if "legacy_dc" in s["classes"] and s["access"] != "restricted":
            out.append({"intervention": "upgrade obsolete connector to CCS-II", "site_id": s["site_id"], "unit_key": s["unit_key"],
                        "owner": "operator", "problem": "Bharat DC-001 / CHAdeMO only counts as no car capacity (Design doc 3.1)",
                        "estimated_cost_inr_lakh": bench["CCS-II 60 kW"], "public_cost_inr_lakh": 0.0,
                        "cost_basis": "S34 FAQ Q6 EVSE benchmark; operator-funded (PM E-DRIVE eligibility of upgrades not assessed)",
                        "evidence": {"cpo": s["cpo"], "grade": s["grade"]}})
        if s["ocm_reported_status"] in ("Not Operational", "Temporarily Unavailable"):
            out.append({"intervention": "repair plus maintenance contract", "site_id": s["site_id"], "unit_key": s["unit_key"],
                        "owner": "operator", "problem": f"crowd report: {s['ocm_reported_status']} (Open Charge Map)",
                        "estimated_cost_inr_lakh": None, "public_cost_inr_lakh": 0.0, "cost_basis": "no repair cost data",
                        "evidence": {"cpo": s["cpo"], "lineage": s["lineage"]}})
        if s["access"] == "restricted":
            out.append({"intervention": "extend public access hours", "site_id": s["site_id"], "unit_key": s["unit_key"],
                        "owner": "host, nodal agency", "problem": "listed as private/customers only (captive)",
                        "estimated_cost_inr_lakh": None, "public_cost_inr_lakh": 0.0, "cost_basis": "agreement, no capital cost assumed",
                        "evidence": {"sources": s["sources"]}})
        if s.get("access_conflict"):
            out.append({"intervention": "correct captive-versus-public supply record", "site_id": s["site_id"], "unit_key": s["unit_key"],
                        "owner": "engine / data steward", "problem": s["access_conflict"], "estimated_cost_inr_lakh": 0.0,
                        "public_cost_inr_lakh": 0.0, "cost_basis": "record correction", "evidence": {"sources": s["sources"]}})
    for r in register:
        cap = r["flags"]["capacity"]
        if r["family"] == "car" and cap["value"] and cap["value"] > 1:
            ac_only = [s for s in sites if s["unit_key"] == r["unit_key"] and s["access"] != "restricted"
                       and "ac_car" in s["classes"] and not s["dc_car"]]
            if ac_only:
                out.append({"intervention": "raise power: add a CCS-II 60 kW unit at existing AC-only sites", "unit_key": r["unit_key"],
                            "sites": len(ac_only), "owner": "operator / nodal agency",
                            "problem": f"capacity gap ({cap['state']})", "estimated_cost_inr_lakh_per_site": bench["CCS-II 60 kW"],
                            "public_cost_inr_lakh": None, "cost_basis": "EVSE benchmark only; upstream upgrade not estimated",
                            "evidence": {"demand_to_capacity_central": cap["value"]}})
        if r["family"] == "car" and r["region_state"].get("state") in ("Critical shortage", "Existing shortage"):
            out.append({"intervention": "shared residential or kerbside charging (where home charging is blocked)", "unit_key": r["unit_key"],
                        "owner": "city corporation, RWA", "problem": "capacity shortage with private-car demand; home-charging access unknown",
                        "estimated_cost_inr_lakh": None, "public_cost_inr_lakh": None,
                        "cost_basis": "scenario-only: no housing or home-charging data", "status": C.ASSUMPTION})
    out.append({"intervention": "energise / complete grid connection", "unit_key": None, "owner": "DISCOM",
                "problem": "installed-but-not-energised chargers", "status": "blocked",
                "note": "No source records energisation; requires DISCOM connection data (data contract in delivery_tracker)."})
    return out


# ---------------------------------------------------------------------- redundancy proposals
def redundancy_candidates(cfg: dict, gp: dict, pin: dict, cands: list[dict], unit_demand: dict,
                          basis: str | None = None) -> list[dict]:
    """Back-up candidates for the top critical sites under one settlement weighting (default: the active one)."""
    basis = basis or cfg["access"]["settlement_weighting"]["value"]
    sr = gp["g4_resilience"]["single_site_removal"]
    if basis not in sr["top_critical_sites_by_weighting"]:
        raise C.EngineError(f"No critical-site ranking for weighting {basis!r} (population needs S37)")
    crit_sites = sr["top_critical_sites_by_weighting"][basis]
    wkey = GAPS.WEIGHT_FIELD[basis]
    dkey = {"population": "dependent_population", "population_raw": "dependent_population_raw", "place_type": "dependent_place_weight"}[basis]
    dc = cfg["decision"]
    tau = cfg["access"]["resilience_radius_km"] / cfg["access"]["detour_factor"]["value"]
    idx = geo.SpatialIndex([(c["lat"], c["lon"]) for c in cands])
    per_cat = {k: COST.site_cost(cfg, k) for k in ("A", "B", "C")}
    pts = pin["settlements"]
    unit_w = defaultdict(float)
    for p in pts:
        unit_w[p["unit_key"]] += p[wkey]
    by_name = defaultdict(list)
    for i, p in enumerate(pts):
        if p["place"] in ("city", "town"):
            by_name[p["name"] or p["id"]].append(i)
    out = []
    used = set()
    for crit in crit_sites:
        if not crit["dependent_towns_cities"]:
            continue
        towns = [i for t in crit["dependent_towns_cities"] for i in by_name.get(t, [])]
        best = None
        for j, d in idx.within(crit["lat"], crit["lon"], dc["redundancy_search_km"]["value"]):
            if d < dc["redundancy_min_separation_km"]["value"] or cands[j]["candidate_id"] in used:
                continue
            reach = sum(1 for i in towns if geo.haversine_km(pts[i]["lat"], pts[i]["lon"], cands[j]["lat"], cands[j]["lon"]) <= tau)
            key = (reach, -per_cat[cands[j]["category"]]["public_cost"], -d, cands[j]["candidate_id"])
            if reach and (best is None or key > best[0]):
                best = (key, j, d)
        if best is None:
            continue
        _, j, d = best
        c = cands[j]
        used.add(c["candidate_id"])
        u = c["unit_key"]
        eff = sum(unit_demand.get(pts[i]["unit_key"], 0) * pts[i][wkey] / unit_w[pts[i]["unit_key"]] for i in towns if unit_w[pts[i]["unit_key"]])
        out.append({"candidate_id": c["candidate_id"], "osm_id": c["osm_id"], "name": c["name"], "premise_kind": c["kind"],
                    "lat": C.rnd(c["lat"], 6), "lon": C.rnd(c["lon"], 6), "unit_key": u, "category": c["category"],
                    "backs_up_site": crit["site_id"], "distance_to_critical_site_km": C.rnd(d, 2),
                    "towns_protected": crit["dependent_towns_cities"], "dependent_settlements": crit["dependent_settlements"],
                    "public_cost_inr_lakh": per_cat[c["category"]]["public_cost"],
                    "efficiency_weight": C.rnd(eff, 2), "equity_weight": crit[dkey]})
    return out


def intervention_portfolio(inp: Any, cfg: dict, sites: list[dict], pin: dict, fc: dict, rq: dict, red: list[dict],
                           mode: str, cands: list[dict]) -> dict[str, Any]:
    dc = cfg["decision"]
    budget = cfg["planner"]["budgets_inr_lakh"]["value"]
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    # 1. field verification in units whose car capacity gap is 'verify first' or whose region state is unknown
    verify_units = [r["unit_key"] for r in rq["district_units"]["rows"]
                    if r["capacity_gap"]["car"].startswith("verify first") or r["region_state"]["car"]["state"].startswith("Unknown")]
    per_site = dc["field_verification_cost_inr_lakh_per_site"]["value"]
    to_verify = sorted((s for s in sites if s["unit_key"] in verify_units and s["car_capable"] and s["access"] != "restricted"),
                       key=lambda s: (s["confidence"]["combined"], s["site_id"]))
    cap_v = dc["verification_budget_share"]["value"] * budget
    n_v = min(len(to_verify), int(cap_v // per_site)) if per_site > 0 else 0
    spend_v = n_v * per_site
    # 2. redundancy within its budget share, ranked by weight per rupee for the mode
    cap_r = dc["redundancy_budget_share"]["value"] * budget
    key = "efficiency_weight" if mode == "efficiency" else "equity_weight"
    ranked = sorted(red, key=lambda r: (-(r[key] / r["public_cost_inr_lakh"]), r["candidate_id"]))
    chosen_r, spend_r = [], 0.0
    for r in ranked:
        if spend_r + r["public_cost_inr_lakh"] <= cap_r + 1e-9:
            chosen_r.append(r)
            spend_r += r["public_cost_inr_lakh"]
    # 3. remaining budget to the existing planner, redundancy sites preselected (no double counting)
    remaining = budget - spend_v
    pr = PL.run_planner(inp, cfg, sites, pin, unit_demand, mode, remaining, cands=cands,
                        preselected_ids=[r["candidate_id"] for r in chosen_r])
    res = pr["result"]
    new_sites = [pr["problem"].cands[i]["candidate_id"] for i in res["chosen"]]
    spent_sites = sum(pr["problem"].costs[i] for i in res["chosen"])
    return {
        "mode": mode,
        "budget_inr_lakh": budget,
        "field_verification": {"units": verify_units, "sites_planned": n_v, "sites_eligible": len(to_verify),
                               "public_cost_inr_lakh": C.rnd(spend_v, 3), "site_ids": [s["site_id"] for s in to_verify[:n_v]],
                               "cost_basis": dc["field_verification_cost_inr_lakh_per_site"]},
        "redundancy_sites": {"count": len(chosen_r), "public_cost_inr_lakh": C.rnd(spend_r, 3),
                             "candidate_ids": [r["candidate_id"] for r in chosen_r]},
        "new_sites_from_planner": {"count": len(new_sites) - len(chosen_r), "public_cost_inr_lakh": C.rnd(spent_sites - spend_r, 3)},
        "total_public_cost_inr_lakh": C.rnd(spend_v + spent_sites, 3),
        "within_budget": spend_v + spent_sites <= budget + 1e-6,
        "objective_of_site_set": C.rnd(res["objective"], 6),
        "measures": PL.measures(pr["problem"], res["chosen"], pr["du"], pin, sites),
        **({"unit_floor": res["floor"]} if res["floor"] else {}),  # P62: requested against achieved per unit
        **({"warnings": res["warnings"]} if res["warnings"] else {}),
        "_site_ids": new_sites,
        "_pr": pr,
    }


# ---------------------------------------------------------------------- exports and governance
PROPOSAL_COLUMNS = (
    "proposal_id", "mode", "intervention", "candidate_id", "osm_id", "name", "premise_kind", "lat", "lon", "unit_key",
    "census_code", "gaps_addressed", "segments_served", "chargers", "connected_kw", "demand_p10", "demand_p50", "demand_p90",
    "capacity_kwh_day_low", "capacity_kwh_day_base", "capacity_kwh_day_high", "pm_edrive_category_modelled", "category_basis",
    "total_project_cost_inr_lakh", "eligible_subsidy_modelled_inr_lakh", "other_public_funding_inr_lakh", "public_cost_inr_lakh",
    "operator_contribution_inr_lakh", "access_hours_required", "grid_connection_risk", "nearest_osm_substation_km",
    "stability_selection_frequency", "stability_class", "tier", "evidence_dates", "conditions", "checks_before_building",
    # S68 K-GIS context (appended; blank when S68 is not loaded)
    "grid_basis", "grid_distance_km", "nearest_kptcl_substation_km", "nearest_kptcl_substation_kv", "nearest_kptcl_proposed_km",
    "bescom_dt_screen", "nearest_bescom_dt_m", "nearest_bescom_dt_rating_unit_not_stated", "escom", "escom_section", "ulb", "kiadb_estate",
    # S69 Phase 1 context (appended after S68; blank when S69 is not loaded)
    "land_screen", "govt_land_pct_of_parcel", "govt_parcel_village_survey", "nearest_bescom_ug11kv_cable_m", "bescom_ug11kv_feeder",
    "nearest_ipds_dt_m", "nearest_transport_hub_m", "nearest_transport_hub_kind", "ghsl_nres_m2_within_500m_2020",
    "ghsl_nres_ratio_2020_2010", "ghsl_smod_2020",
)


def land_columns(r: dict) -> dict:
    x = r.get("land_and_activity_context")
    if not x:
        return {}
    return {"land_screen": x["land_screen"], "govt_land_pct_of_parcel": x["govt_land_pct_of_parcel"],
            "govt_parcel_village_survey": x["govt_parcel_village_survey"], "nearest_bescom_ug11kv_cable_m": x["nearest_bescom_ug11kv_cable_m"],
            "bescom_ug11kv_feeder": x["ug11kv_feeder"], "nearest_ipds_dt_m": x["nearest_ipds_dt_m"],
            "nearest_transport_hub_m": x["nearest_transport_hub"]["m"], "nearest_transport_hub_kind": x["nearest_transport_hub"]["kind"],
            "ghsl_nres_m2_within_500m_2020": x["ghsl_nres_m2_within_500m"]["2020"],
            "ghsl_nres_ratio_2020_2010": x["ghsl_nres_m2_within_500m"]["ratio_2020_2010"], "ghsl_smod_2020": x["ghsl_smod_2020"]}


def context_columns(r: dict) -> dict:
    g, x = r.get("grid_connection_risk", {}), r.get("grid_and_location_context")
    if not x:
        return {"grid_basis": g.get("basis"), "grid_distance_km": g.get("distance_km")}
    dt = x["nearest_bescom_dt"] or {}
    return {"grid_basis": g.get("basis"), "grid_distance_km": g.get("distance_km"),
            "nearest_kptcl_substation_km": x["nearest_kptcl_existing"]["km"], "nearest_kptcl_substation_kv": x["nearest_kptcl_existing"]["voltage_kv"],
            "nearest_kptcl_proposed_km": x["nearest_kptcl_proposed"]["km"], "bescom_dt_screen": x["dt_screen"],
            "nearest_bescom_dt_m": dt.get("m"), "nearest_bescom_dt_rating_unit_not_stated": dt.get("rating_unit_not_stated"),
            "escom": x["escom"], "escom_section": x["escom_section"], "ulb": x["ulb"], "kiadb_estate": x["kiadb_estate"]}


def proposal_rows(records: list[dict], mode: str) -> list[dict]:
    rows = []
    for r in records:
        dr = r.get("demand_range_new_bev_registrations_next_12m_in_reach", {})
        cr = r.get("capacity_range_kwh_day", {})
        c = r["cost_inr_lakh"]
        rows.append({
            "proposal_id": r["proposal_id"], "mode": mode, "intervention": r["intervention"], "candidate_id": r["candidate_id"],
            "osm_id": r["osm_id"], "name": r["name"] or "", "premise_kind": r["premise_kind"], "lat": r["lat"], "lon": r["lon"],
            "unit_key": r["unit_key"], "census_code": r["census_code"],
            "gaps_addressed": "; ".join(f"{g['gap']} [{g['severity']}]" for g in r.get("gaps_addressed", [])),
            "segments_served": "; ".join(f"{k}: {v}" for k, v in r.get("segments_served", {}).items() if k != "evidence_level"),
            "chargers": "; ".join(f"{x['count']} x {x['class']}" for x in r.get("chargers", [])), "connected_kw": r.get("connected_kw"),
            "demand_p10": dr.get("p10"), "demand_p50": dr.get("p50"), "demand_p90": dr.get("p90"),
            "capacity_kwh_day_low": cr.get("low"), "capacity_kwh_day_base": cr.get("base"), "capacity_kwh_day_high": cr.get("high"),
            "pm_edrive_category_modelled": r["pm_edrive_category_modelled"], "category_basis": r["category_basis"],
            "total_project_cost_inr_lakh": c["total_project_cost"], "eligible_subsidy_modelled_inr_lakh": c["eligible_subsidy_modelled"],
            "other_public_funding_inr_lakh": c["other_public_funding"], "public_cost_inr_lakh": c["public_cost"],
            "operator_contribution_inr_lakh": c["operator_contribution"],
            "access_hours_required": r.get("access_hours", {}).get("required"),
            "grid_connection_risk": r.get("grid_connection_risk", {}).get("band"),
            "nearest_osm_substation_km": r["nearest_osm_substation_km"],
            "stability_selection_frequency": r.get("stability_selection_frequency"), "stability_class": r.get("stability_class"),
            "tier": r["tier"], "evidence_dates": "; ".join(f"{k}: {v}" for k, v in r.get("source_evidence_dates", {}).items()),
            "conditions": "; ".join(r.get("proposal_conditions", [])), "checks_before_building": "; ".join(r["checks_before_building"]),
            **context_columns(r),
            **land_columns(r),
        })
    return rows


def to_csv(rows: list[dict], columns: tuple) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(columns), lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in columns})
    return buf.getvalue().encode("utf-8")


def test_c_sample(cfg: dict, inp: Any, sites: list[dict]) -> tuple[dict, bytes]:
    """Design doc test C: stratified hand-label sample of BEE rows by evidence confidence (labels pending)."""
    tc = cfg["decision"]["test_c_sample"]
    conf = {s["lineage"]["BEE"][0]: s["confidence"]["combined"] for s in sites if s["lineage"]["BEE"]}
    rows = [r for r in inp.s18 if r["coordinate_status"] == "valid" and r["site_id"] in conf]
    rows.sort(key=lambda r: (conf[r["site_id"]], r["source_row_id"]))
    k = tc["strata"]
    n = len(rows)
    rng = random.Random(tc["seed"])
    per = tc["size"] // k
    sample = []
    for st in range(k):
        stratum = rows[st * n // k:(st + 1) * n // k]
        for r in sorted(rng.sample(stratum, min(per, len(stratum))), key=lambda r: r["source_row_id"]):
            sample.append({"stratum": st + 1, "source_row_id": r["source_row_id"], "site_id": r["site_id"], "cpo_name": r["cpo_name"],
                           "charger_type": r["charger_type"], "latitude": r["latitude"], "longitude": r["longitude"],
                           "location": r["location"], "confidence_combined": conf[r["site_id"]],
                           "label_exists": "", "label_public": "", "label_working": "", "label_location_correct": "",
                           "labelled_by": "", "label_date": "", "label_evidence": ""})
    cols = tuple(sample[0].keys()) if sample else ()
    summary = {"test": "Design doc Table 10 test C", "size": len(sample), "strata": k,
               "strata_rule": "equal-count tertiles of combined evidence confidence over valid BEE rows",
               "status": "awaiting manual labels: no record has been hand-checked; no accuracy is reported",
               "file": "outputs/prediction/test_c_audit_sample.csv"}
    return summary, to_csv(sample, cols)


def validation_matrix(fc: dict, pl: dict, bt: dict, rq: dict) -> list[dict]:
    st = fc["statewide"]
    b = fc["district_units"]["test_b"]
    ev = fc["demand_evidence"]
    return [
        {"test": "A registration backtest", "design": "fit to Dec 2024, predict 2025", "kind": "out-of-sample",
         "result": f"selected WAPE {st['test_a']['results'][st['selected_model']]['monthly_wape']} vs M0 {st['test_a']['results']['M0']['monthly_wape']} and M5 {st['test_a']['results']['M5']['monthly_wape']}",
         "outcome": "PASS" if st["test_a"]["passed"] else "FAIL"},
        {"test": "B spatial split", "design": "predicted unit shares vs actual (h=12, 13 origins); head-office anomaly flags", "kind": "out-of-sample",
         "result": f"share WAPE {b['wape_share_method_h12']} vs naive {b['wape_unit_seasonal_naive_h12']}; head-office flags {ev['head_office_anomaly']['flagged_rtos']}; bulk spikes {len(ev['bulk_registration_spikes'])}",
         "outcome": "PASS" if b["wape_share_method_h12"] <= b["wape_unit_seasonal_naive_h12"] else "FAIL"},
        {"test": "C hand-labelled chargers", "design": "150-200 records stratified by confidence", "kind": "manual audit",
         "result": "stratified sample of 180 BEE rows exported; labels not yet collected", "outcome": "BLOCKED (manual labels pending)"},
        {"test": "D data stress", "design": "drop 20% chargers, duplicate 10%, shift registrations +-20%", "kind": "robustness",
         "result": "; ".join(f"{v['variant']}: Jaccard {v['jaccard_with_base']}" for v in pl["stress_test_d"]["variants"]),
         "outcome": "REPORTED (Design doc set no numeric pass rule)"},
        {"test": "E energy consistency", "design": "modelled public energy vs CEA totals for 5 ESCOMs", "kind": "consistency check",
         "result": "CEA EV charging reports not held (cea.nic.in page returned HTTP 404 on 26 Oct 2026)", "outcome": "BLOCKED (missing data)"},
        {"test": "F range honesty", "design": "~80% of outcomes inside stated 80% ranges (nested)", "kind": "out-of-sample",
         "result": f"coverage {st['range_honesty']['coverage']} over {st['range_honesty']['evaluations']} evaluations", "outcome": "PASS" if st["range_honesty"]["passed"] else "FAIL"},
        {"test": "G decision stability", "design": "selection frequency across sampled parameter configurations", "kind": "robustness",
         "result": f"median Jaccard {pl['sensitivity_efficiency']['median_jaccard']}; classes {pl['sensitivity_efficiency']['stability_classes']}",
         "outcome": "REPORTED"},
        {"test": "Spatial holdout (engine spec E5)", "design": "pre-registered cluster-blocked holdout", "kind": "out-of-sample",
         "result": f"ratio {bt['pooled_efficiency']['ratio_planner_to_random']} (CI {bt['pooled_efficiency']['bootstrap_95ci']})", "outcome": bt["verdict"]},
        {"test": "Comparison: EV-proportional allocation", "design": "same budget", "kind": "baseline", "result": "in portfolio.json baselines", "outcome": "COMPUTED"},
        {"test": "Comparison: NITI-WRI grid-cell method", "design": "same budget", "kind": "baseline",
         "result": "handbook not held; amenity-density grid stand-in computed", "outcome": "BLOCKED (method source not held)"},
        {"test": "Comparison: Karnataka PM E-DRIVE approvals", "design": "agreement, not accuracy", "kind": "baseline",
         "result": "approved site list not public / not held", "outcome": "BLOCKED (missing data)"},
    ]


def run(inp: Any, sites: list[dict], gp: dict, pin: dict, fc: dict, rq: dict, pl: dict, bt: dict, cs: dict) -> tuple[dict, bytes, bytes]:
    cfg = inp.cfg
    register = gap_register(inp, cfg, sites, gp, pin, rq)
    lad = ladder(cfg, sites, register)
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    cands, _ = PL.build_candidates(inp, cfg, sites)
    red = redundancy_candidates(cfg, gp, pin, cands, unit_demand)
    portfolios = {}
    proposals = []
    unit_fc = fc["district_units"]["units"]
    for mode in cfg["planner"]["modes"]:
        ip = intervention_portfolio(inp, cfg, sites, pin, fc, rq, red, mode, cands)
        recs = PL.site_records(ip.pop("_pr"), pin, None, None, cfg, unit_fc)
        red_ids = set(ip["redundancy_sites"]["candidate_ids"])
        for r in recs:
            if r["candidate_id"] in red_ids:
                r["intervention"] = "add redundancy near a single point of failure"
        proposals += proposal_rows(recs, mode)
        ip.pop("_site_ids")
        portfolios[mode] = ip
    sev_counts = {gap: dict(Counter(r["flags"][gap]["severity"] for r in register)) for gap in ("access", "capacity", "reliability", "resilience", "policy")}
    tc_summary, tc_csv = test_c_sample(cfg, inp, sites)
    demo_unit = cfg["decision"]["demo"]["unit"]
    corr = next((c for c in gp["g1_corridor"]["corridors"] if c["corridor"] == cfg["decision"]["demo"]["corridor"]), None)
    demo_register = [r for r in register if r["unit_key"] == demo_unit]
    by_unit_load = Counter()
    for p in proposals:
        if p["mode"] == "efficiency":
            by_unit_load[p["unit_key"]] += p["connected_kw"] or 0
    cat_totals = defaultdict(lambda: Counter())
    for p in proposals:
        if p["mode"] == "efficiency":
            t = cat_totals[p["pm_edrive_category_modelled"]]
            t["sites"] += 1
            for k in ("total_project_cost_inr_lakh", "eligible_subsidy_modelled_inr_lakh", "public_cost_inr_lakh", "operator_contribution_inr_lakh"):
                t[k] += p[k]
    out = {
        "stage": "9_decision",
        "schema_version": "2.0.0",
        "title": "Decision support: gap register, interventions, proposals, governance and validation",
        "gap_register": {"rows": register, "severity_counts": sev_counts,
                         "rule": "Five independent flags per unit and family; never combined into one score (Design doc Figure 3)."},
        "interventions": {"ladder": lad, "counts": dict(Counter(x["intervention"] for x in lad)),
                          "redundancy_candidates": red,
                          "rule": "Cheapest effective intervention first (Design doc Table 6); construction is one option among several."},
        "intervention_portfolios": portfolios,
        "proposal_export": {"file": "outputs/prediction/proposal_export.csv", "rows": len(proposals),
                            "columns": list(PROPOSAL_COLUMNS),
                            "category_totals_efficiency": {k: {kk: C.rnd(vv, 3) for kk, vv in v.items()} for k, v in sorted(cat_totals.items())}},
        "stakeholder_views": {
            "MHI": {"decision": "sanction across states; follow delivery", "summary_fields": ["engine_summary.json"], "status": "data provided; one-page brief not typeset"},
            "ICAT": {"decision": "technical review", "annex": ["MODEL_AND_METHODOLOGY.md", "demand_forecast.json backtest_table", "configs/prediction_engine.json"]},
            "state_nodal_agency_BESCOM": {"decision": "which interventions, where, at what cost", "proposal_pack": "proposal_export.csv",
                                          "category_totals_efficiency": {k: {kk: C.rnd(vv, 3) for kk, vv in v.items()} for k, v in sorted(cat_totals.items())}},
            "DISCOMs": {"decision": "connection planning", "expected_new_connected_kw_by_unit_efficiency": {k: v for k, v in sorted(by_unit_load.items(), key=lambda kv: str(kv[0]))},
                        "note": "ESCOM jurisdiction boundaries are not held; load is reported by crosswalk unit."},
            "city_corporations_ULBs": {"decision": "land, parking, residential charging",
                                        "municipal_parking_proposals": sum(1 for p in proposals if p["mode"] == "efficiency" and p["premise_kind"] == "parking"),
                                        "shared_residential_recommendations": [x["unit_key"] for x in lad if x["intervention"].startswith("shared residential")]},
            "charge_point_operators": {"decision": "where to bid; what to repair or upgrade",
                                        "upgrade_sites": sum(1 for x in lad if x["intervention"].startswith("upgrade")),
                                        "repair_sites": sum(1 for x in lad if x["intervention"].startswith("repair"))},
            "public": {"status": "planned (read-only map of sanctioned sites); nothing is sanctioned yet"},
        },
        "delivery_tracker": {
            "stages": ["model-selected", "feasibility-checked", "field-verified", "proposed to MHI", "sanctioned", "tendered",
                       "DISCOM demand note paid", "connected / energised", "commissioned", "onboarded to Unified Bharat E-Charge", "working (live status)"],
            "current_stage_all_proposals": "model-selected",
            "programme_milestones": programme_milestones(inp),
            "required_feeds": ["nodal agency sanction register", "DISCOM connection records", "OCPI / Unified Hub status"],
            "connection_deadline_rule": cfg["decision"]["connection_deadlines_days"],
            "status": "data contract only: no delivery or status feed is held, so every later stage is unknown",
        },
        "evidence_ledger": {"inputs_sha256": C.provenance(C.CONFIG_PATH, inp.paths, inp.root)["inputs_sha256"],
                            "note": "Every output also embeds these hashes and the configuration hash."},
        "decision_log": {"schema": ["date", "decision", "proposal_id", "approved_by", "reason", "evidence_reference"], "entries": [],
                         "note": "Empty: no officer decision has been taken on any proposal."},
        "test_c_audit_sample": tc_summary,
        "validation_matrix": validation_matrix(fc, pl, bt, rq),
        "demonstration": {"bengaluru_urban_unit": demo_register, "bengaluru_mysuru_corridor": corr,
                          "proposals_in_unit_efficiency": [p["proposal_id"] for p in proposals if p["mode"] == "efficiency" and p["unit_key"] == demo_unit],
                          "note": cfg["decision"]["demo"]["note"]},
        "product_commitments": {
            "national_charger_map": "state indicator table in national_indicators.json and the interface; no national point map",
            "ten_minute_acceptance_test": "not run: requires a person outside the team",
            "demo_video": "not produced",
            "scalability": "pipeline is state-agnostic given VAHAN RTO exports, a crosswalk, charger records and OSM; measured full run about 2-3 minutes for Karnataka",
        },
        "status": C.MODELLED,
    }
    return out, to_csv(proposals, PROPOSAL_COLUMNS), tc_csv
