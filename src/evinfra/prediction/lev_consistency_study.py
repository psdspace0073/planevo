"""LEV demand / capacity consistency study (Dec 2026 repair, issue C).

    PYTHONPATH=src python -m evinfra.prediction.lev_consistency_study            # write; refuse to replace a differing file
    PYTHONPATH=src python -m evinfra.prediction.lev_consistency_study --check

Light-EV public demand exceeds even 24-hour nameplate capacity of listed light-EV chargers in most units,
which cannot hold if both are right. This study decomposes the gap by segment and unit, moves each factor to
its evidence bound one at a time (nothing is fitted), tests demand against BESCOM's FY24 metered EV-tariff
energy, and lists what cannot be tested. It changes no engine value. Writes
outputs/capacity/lev_consistency_study.json.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import defaultdict
from typing import Any

from evinfra.prediction import capacity_model_study as CMS
from evinfra.prediction import common as C
from evinfra.prediction import requirements as R

OUT = "outputs/capacity/lev_consistency_study.json"
LEV_SEGS = ("two_wheeler", "two_wheeler_hire", "e_auto")


def _set(cfg: dict, path: list[str], seg_level: str | None = None, value: Any = None) -> dict:
    c2 = copy.deepcopy(cfg)
    node = c2
    for k in path[:-1]:
        node = node[k]
    if seg_level is not None:  # e.g. public_share: every LEV segment's base -> its low bound
        for s in LEV_SEGS:
            node[path[-1]][s]["base"] = node[path[-1]][s][seg_level]
    else:
        node[path[-1]] = value
    return c2


def scenarios(cfg: dict) -> dict[str, dict]:
    e = cfg["energy"]
    out = {
        "engine_baseline": (cfg, "engine configuration"),
        "public_share_survey_low": (_set(cfg, ["energy", "public_share"], "low"), "surveyed: lower Wilson 95% bound of the main-location share (S38)"),
        "km_per_day_survey_low": (_set(cfg, ["energy", "km_per_day"], "low"), "surveyed: binned distribution at lower bin edges (S38)"),
        "kwh_per_km_certified_low": (_set(cfg, ["energy", "kwh_per_km"], "low"), "certified: maker-weighted minimum model (S39)"),
        "vehicle_power_high": (_set(cfg, ["energy", "capacity_model", "levels", "power"], value="high"), "survey bound: every public e-2W session at 3.3 kW (S38 Table 6)"),
        "availability_high": (_set(cfg, ["energy", "availability", "base"], value=e["availability"]["high"]), "reported: OMC 2,039 / 2,400 operational (S49)"),
        "hours_24": (_set(cfg, ["energy", "hours_per_day", "base"], value=24), "assumption bound: every listed charger open 24 h"),
        "service_standard_lenient": (_set(cfg, ["energy", "capacity_model", "levels", "service"], value="high"), "assumption bound: P(wait) 0.5 in the busy hour"),
    }
    fleet_cfg = _set(cfg, ["energy", "fleet_basis", "value"], value="since_2022")
    out["fleet_since_2022_only"] = (fleet_cfg, "retirement bound: every pre-2022 BEV retired (no deregistration data exist)")
    comb = copy.deepcopy(cfg)
    for factor in ("public_share", "km_per_day", "kwh_per_km"):
        for seg in LEV_SEGS:
            comb["energy"][factor][seg]["base"] = comb["energy"][factor][seg]["low"]
    comb["energy"]["capacity_model"]["levels"].update(power="high", service="high")
    comb["energy"]["availability"]["base"] = e["availability"]["high"]
    comb["energy"]["hours_per_day"]["base"] = 24
    out["all_evidence_bounds_together"] = (comb, "every bound above at once except retirement (each is the end of its own evidence range)")
    return out


def lev(d: dict[str, float], cfg: dict) -> float:
    return CMS.fam_sum(d, cfg, "lev")


def measure(st: dict, cfg: dict, unit_fleet: dict, unit_sites: dict) -> dict[str, Any]:
    R._RHO.clear()
    pre = st["pre_unit"] if cfg["energy"]["fleet_basis"]["value"] == "registered_stock" else {}
    state_fleet = defaultdict(float)
    units = {}
    for u, fl in unit_fleet.items():
        f2 = {s: v + pre.get((u, s), 0.0) for s, v in fl.items()}
        for s, v in f2.items():
            state_fleet[s] += v
        dem = R.seg_demand(f2, cfg, "base")
        al = R.allocate_capacity(unit_sites.get(u, []), dem, cfg, "central")
        m = {k: lev(al["by_measure"][k], cfg) for k in R.MEASURES}
        d = lev(dem, cfg)
        units[u] = {"demand": d, **m}
    sites = [s for v in unit_sites.values() for s in v]
    dem = R.seg_demand(state_fleet, cfg, "base")
    al = R.allocate_capacity(sites, dem, cfg, "central")
    m = {k: lev(al["by_measure"][k], cfg) for k in R.MEASURES}
    d = lev(dem, cfg)
    ratio = lambda a, b: C.rnd(a / b, 3) if b else None  # noqa: E731
    return {
        "statewide": {"demand_kwh_day": C.rnd(d, 0), **{f"{k}_kwh_day": C.rnd(v, 0) for k, v in m.items()},
                      "demand_over_nameplate": ratio(d, m["nameplate"]), "demand_over_operational": ratio(d, m["operational"]),
                      "demand_over_practical": ratio(d, m["practical"]),
                      "demand_by_segment_kwh_day": {s: C.rnd(dem[s], 0) for s in LEV_SEGS}},
        "units_demand_over_nameplate_gt_1": sum(1 for v in units.values() if v["nameplate"] and v["demand"] > v["nameplate"]),
        "units_demand_over_operational_gt_1": sum(1 for v in units.values() if v["operational"] and v["demand"] > v["operational"]),
        "units_without_lev_capacity": sum(1 for v in units.values() if not v["nameplate"]),
        "max_unit_demand_over_nameplate": C.rnd(max((v["demand"] / v["nameplate"] for v in units.values() if v["nameplate"]), default=0), 3),
        "_units": units,
    }


def build() -> dict[str, Any]:
    cfg = C.load_config()
    st = CMS.state(cfg)
    inp = st["inp"]
    months = [o["month"] for o in st["fc"]["statewide"]["observed"]]
    cum, _ = R.unit_segment_tables(inp, cfg, months)
    unit_fleet = defaultdict(dict)
    for (u, s), v in cum.items():
        unit_fleet[u][s] = v
    unit_sites = defaultdict(list)
    for s in st["sites"]:
        if s.get("unit_key"):
            unit_sites[s["unit_key"]].append(s)
    res = {}
    for name, (c2, basis) in scenarios(cfg).items():
        r = measure(st, c2, unit_fleet, unit_sites)
        units = r.pop("_units")
        res[name] = {"basis": basis, **r}
        if name == "engine_baseline":
            base_units = units
    names = {u: v["name"] for u, v in st["fc"]["district_units"]["units"].items()}
    by_unit = sorted(({"unit_key": u, "name": names.get(u), "demand_kwh_day": C.rnd(v["demand"], 0),
                       "nameplate_kwh_day": C.rnd(v["nameplate"], 0), "operational_kwh_day": C.rnd(v["operational"], 0),
                       "demand_over_nameplate": C.rnd(v["demand"] / v["nameplate"], 3) if v["nameplate"] else None,
                       "demand_over_operational": C.rnd(v["demand"] / v["operational"], 3) if v["operational"] else None}
                      for u, v in base_units.items()), key=lambda r: -(r["demand_over_nameplate"] or 1e9))
    s48 = json.loads((C.ROOT / "data/processed/S48_summary.json").read_text(encoding="utf-8"))
    lev_in = s48["lev_anomaly_inputs"]
    # BESCOM FY24: engine public demand (all families, BESCOM units, fleet at Oct 2023) vs metered EV-tariff energy
    rto_unit = inp.rto_to_unit()
    seg_of = {c: s for s, v in C.segment_items(cfg) for c in v["classes"]}
    fy24 = defaultdict(float)
    for r in inp.s35:
        u, s = rto_unit.get(r["rto_code"]), seg_of.get(r["vehicle_class"])
        if u in CMS.BESCOM_UNITS and s and C.month_key(r["month_end_date"]) <= CMS.FY24_MID:
            fy24[s] += int(r["bev_registrations"])
    for (u, s), v in st["pre_unit"].items():
        if u in CMS.BESCOM_UNITS:
            fy24[s] += v
    dem24 = R.seg_demand(fy24, cfg, "base")
    lev24, car24 = lev(dem24, cfg), CMS.fam_sum(dem24, cfg, "car")
    metered = s48["utilisation"]["lt_kwh_per_day"]
    metered_all = s48["utilisation"]["lt_plus_ht_kwh_per_day"]
    # demand-side lower bound: public shares scaled so engine public demand in BESCOM FY24 equals metered LT EV-tariff energy
    kappa = metered / (lev24 + car24)
    kc = copy.deepcopy(cfg)
    for seg, spec in C.segment_items(cfg):
        if spec["public_planning"]:
            for lvl in ("low", "base", "high"):
                kc["energy"]["public_share"][seg][lvl] = cfg["energy"]["public_share"][seg][lvl] * kappa
    r = measure(st, kc, unit_fleet, unit_sites)
    r.pop("_units")
    res["public_share_metered_lower_bound"] = {"basis": f"public shares x {kappa:.3f}: engine public demand (car + LEV, BESCOM units, FY24) "
                                                        "= BESCOM LT EV-tariff metered energy; a lower bound (off-tariff charging is not metered)", **r}
    for row in by_unit:
        row["implied_unlisted_supply_kwh_day_at_least"] = (C.rnd(max(0.0, row["demand_kwh_day"] - row["nameplate_kwh_day"]), 0)
                                                           if row["nameplate_kwh_day"] is not None else None)
    rq = json.loads((C.ROOT / "outputs/prediction/requirements.json").read_text(encoding="utf-8"))
    flagged = [x["unit_key"] for x in rq["district_units"]["rows"] if x["region_state"]["lev"]["state"].startswith("Unknown (listed inventory")]
    base = res["engine_baseline"]["statewide"]
    ujoy_share = lev_in["lev_rows_by_cpo_top"]["UJOY"] / lev_in["lev_rows"]
    return {
        "title": "LEV demand and capacity consistency (issue C)",
        "built_by": "PYTHONPATH=src python -m evinfra.prediction.lev_consistency_study",
        "assessed_at": st["end"],
        "definition": "demand = public charging energy of e-2W, hire e-2W and e-auto fleets (fleet x km/day x kWh/km x public share); "
                      "nameplate N = listed LEV rated kW x 24 h x listing weight; operational O = N x availability x hours/24 x vehicle-power limit.",
        "scenarios": res,
        "units_engine_baseline": by_unit,
        "bescom_fy24_metered_test": {
            "scope": f"BESCOM units {', '.join(CMS.BESCOM_UNITS)}; fleet at {CMS.FY24_MID} (FY24 midpoint), including pre-2022 stock",
            "engine_public_demand_kwh_day": {"lev": C.rnd(lev24, 0), "car": C.rnd(car24, 0), "total": C.rnd(lev24 + car24, 0)},
            "metered_lt_ev_tariff_kwh_day_all_vehicles": metered,
            "metered_lt_plus_ht_kwh_day": metered_all,
            "engine_lev_demand_over_metered_lt": C.rnd(lev24 / metered, 3),
            "engine_total_demand_over_metered_lt": C.rnd((lev24 + car24) / metered, 3),
            "engine_total_demand_over_metered_lt_plus_ht": C.rnd((lev24 + car24) / metered_all, 3),
            "reading": ("Metered EV-tariff energy is a lower bound on public charging energy (public chargers may be billed on other tariffs; "
                        "HT includes depots). Engine LEV demand alone exceeding all metered LT EV energy is consistent with the stated-main-location "
                        "share overstating public energy, but cannot prove it."),
        },
        "evidence_by_explanation": [
            {"explanation": "Public share = stated main location, not energy share",
             "evidence": f"S38: 84 of 200 personal e-2W owners name a public station as main location (0.42, Wilson 0.354-0.489). Main location is not the share of energy; "
                         f"owners who charge mostly at home but sometimes in public count as 0, and vice versa. The BESCOM test above puts engine demand at "
                         f"{C.rnd(lev24 / metered, 2)}x all LT metered EV energy for LEV alone.",
             "effect_alone": res["public_share_survey_low"]["statewide"]["demand_over_operational"],
             "status": "most likely contributor; magnitude untestable without metered or session data (A14/A15)"},
            {"explanation": "Daily distance and consumption", "evidence": "km/day: Bengaluru survey applied statewide; kWh/km: certified test cycle",
             "effect_alone": {"km_low": res["km_per_day_survey_low"]["statewide"]["demand_over_operational"],
                              "kwh_low": res["kwh_per_km_certified_low"]["statewide"]["demand_over_operational"]},
             "status": "partly testable (survey bounds); no real-world consumption data"},
            {"explanation": "Fleet includes retired vehicles", "evidence": "registrations since 2003, no deregistration by fuel published",
             "effect_alone": res["fleet_since_2022_only"]["statewide"]["demand_over_operational"], "status": "untestable (no deregistration data); bounded"},
            {"explanation": "Charger inventory incomplete or mis-described",
             "evidence": f"{lev_in['lev_rows']} LEV rows; UJOY (an aggregator with area-only addresses) lists {lev_in['lev_rows_by_cpo_top']['UJOY']} ({C.rnd(100 * ujoy_share, 1)}%). "
                         "Every LEV row records one connector, so multi-socket pooling cannot be tested. Swap stations and host-property points are not in the BEE list.",
             "effect_alone": None, "status": "untestable: no complete register of LEV public points"},
            {"explanation": "Vehicle charging power limit", "evidence": "S38 Table 6: e-2W 0.78 kW slow / 3.3 kW fast; base mix 1.03 kW",
             "effect_alone": res["vehicle_power_high"]["statewide"]["demand_over_operational"], "status": "survey-bounded"},
            {"explanation": "Availability, hours and service standard",
             "evidence": "availability 0.54-0.85 reported (S49, S50); hours unsourced",
             "effect_alone": {"availability_high": res["availability_high"]["statewide"]["demand_over_operational"],
                              "hours_24": res["hours_24"]["statewide"]["demand_over_operational"]},
             "status": "partly reported, partly assumption"},
            {"explanation": "Battery swapping and company charging", "evidence": "S38: e-auto 56% company swapping, hire e-2W 38% company charging, already excluded from public share",
             "effect_alone": None, "status": "already applied for e-auto and hire; private e-2W swapping share not surveyed"},
        ],
        "finding": (f"Statewide public LEV demand is {base['demand_over_nameplate']}x the 24-hour nameplate and {base['demand_over_operational']}x the "
                    f"operational capacity of listed LEV chargers at the base case. Moving every factor to the end of its own evidence range at once "
                    f"gives {res['all_evidence_bounds_together']['statewide']['demand_over_operational']}x operational "
                    f"({res['all_evidence_bounds_together']['units_demand_over_operational_gt_1']} units still above 1). With public shares at the metered "
                    f"lower bound (x {kappa:.3f}, BESCOM FY24), D/N is {res['public_share_metered_lower_bound']['statewide']['demand_over_nameplate']} and "
                    f"only {res['public_share_metered_lower_bound']['units_demand_over_nameplate_gt_1']} units exceed 24 h nameplate. The contradiction is "
                    "explained within the evidence by the public-share interpretation plus local inventory gaps, but which demand bound is right "
                    "cannot be tested; the engine therefore flags units whose demand exceeds 24 h nameplate as 'listed inventory cannot carry demand' "
                    "instead of classifying shortages, and LEV requirements are not construction targets."),
        "engine_treatment_round2": {
            "rule": "region_states.thresholds.inventory_check: a unit whose public demand exceeds the 24-hour nameplate of every listed charger "
                    "gets 'Unknown (listed inventory cannot carry demand)' instead of a shortage state, and leaves the pressure comparison",
            "lev_units_flagged": len(flagged), "units": flagged,
            "metered_lower_bound_scale": C.rnd(kappa, 4),
            "reading": ("Physical consistency is restored by not asserting what the listing cannot support: either unlisted charging exists "
                        "(informal sockets, host-property and workplace points, swap stations: none registered) or the stated-main-location share "
                        "overstates public energy. Between the two demand bounds the number of units with demand above 24 h nameplate runs from "
                        f"{res['public_share_metered_lower_bound']['units_demand_over_nameplate_gt_1']} (public shares at the metered lower bound) to "
                        f"{res['engine_baseline']['units_demand_over_nameplate_gt_1']} (stated main location): the public-share interpretation explains most "
                        "of the contradiction and local inventory gaps the rest. Which bound is right cannot be tested without session or metered data."),
        },
        "not_changed": "No demand or capacity value was changed: the evidence does not identify which factor is wrong, and lowering demand or raising capacity to remove the contradiction would be fitting. The engine now flags such units instead of classifying them as shortages.",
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
