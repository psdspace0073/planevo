"""Capacity model study: what 'capacity' means, the formulations tested, and the evidence for the selected one.

    PYTHONPATH=src python -m evinfra.prediction.capacity_model_study            # writes outputs/capacity/...
    PYTHONPATH=src python -m evinfra.prediction.capacity_model_study --check
    PYTHONPATH=src python -m evinfra.prediction.capacity_model_study --force

Derives the survey-based constants of energy.capacity_model (busy-hour peak factors, the e-2W fast-session share
and power) from S38, then evaluates each formulation on the same listed sites and demand: the previous formula
(P x H x u x a x combined confidence), nameplate, operational, estimated throughput, a single planning utilisation
(0.10 / 0.20 / 0.30) and the layered model with and without pooling and vehicle power. Tests them against BESCOM's
FY24 metered EV-tariff energy where the comparison is like-for-like (car family, BESCOM units), runs a full grid
over service standard, vehicle power, availability, hours and listing evidence, compares unit classifications of
the previous and layered models, and checks edge cases. Nothing is fitted to make outputs agree.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import forecast, gaps, ingest, requirements as R, supply

OUT = Path("outputs/capacity/capacity_model_study.json")

# S38 Table 4 (p. 22): charging time preference, % of respondents, bands 8 AM-4 PM, 4-10 PM, 10 PM-8 AM
BANDS_H = (8, 6, 10)
TIME_PREF = {"two_wheeler": (17, 44.5, 38.5), "two_wheeler_hire": (20, 20, 60), "e_auto": (20, 20, 60),
             "car_private": (19, 30, 51), "car_cab": (19, 17, 64)}
# S38 Fig. 56 (personal e-2W charging frequency, sessions/week) and Fig. 60 / Table 14 (fast charging)
FIG56 = ((0.25, 7.0), (0.29, 3.5), (0.25, 2.0), (0.22, 1.0))
FIG60 = ((0.53, 1.0), (0.33, 2.5), (0.08, 4.0), (0.06, 6.0))  # midpoints; '>5' taken as 6
FAST_COMPATIBLE_2W = 0.57
E2W_SLOW, E2W_FAST = (0.78, 2.0), (3.3, 1.0)  # S38 Table 6: kW, hours
BESCOM_UNITS = ("525", "526", "533", "535", "542;630", "548", "631")  # 8 BESCOM districts (S48 utilisation scope)
FY24_MID = "2023-10"


def derive(cfg: dict, seg_dem: dict[str, float]) -> dict[str, Any]:
    """Survey-derived constants: fast share of public e-2W sessions, e-2W base power, family peak factors."""
    sessions_month = sum(s * f for s, f in FIG56) * 365.25 / 12 / 7
    fast_month = FAST_COMPATIBLE_2W * sum(s * f for s, f in FIG60)
    p_public = cfg["energy"]["public_share"]["two_wheeler"]["base"]
    f = min(1.0, fast_month / sessions_month / p_public)
    power = (f * E2W_FAST[0] * E2W_FAST[1] + (1 - f) * E2W_SLOW[0] * E2W_SLOW[1]) / (f * E2W_FAST[1] + (1 - f) * E2W_SLOW[1])
    fam = R.family_of(cfg)
    peak = {}
    for fa in ("car", "lev"):
        segs = [s for s in TIME_PREF if fam.get(s) == fa]
        tot = sum(seg_dem.get(s, 0.0) for s in segs)
        rates = [sum(seg_dem.get(s, 0.0) / tot * TIME_PREF[s][b] for s in segs) / BANDS_H[b] for b in range(3)]
        peak[fa] = round(max(rates) / (100 / 24), 4)
    return {"sessions_per_month_e2w": round(sessions_month, 3), "fast_sessions_per_month_e2w": round(fast_month, 4),
            "fast_share_of_sessions": round(fast_month / sessions_month, 4), "public_share_two_wheeler": p_public,
            "fast_session_share_e2w": round(f, 4), "e2w_public_power_kw": round(power, 4), "peak_factor": peak,
            "segment_demand_mix_kwh_day": {k: round(v, 1) for k, v in sorted(seg_dem.items())}}


def apply_derived(cfg: dict, d: dict) -> None:
    cm = cfg["energy"]["capacity_model"]
    cm["peak_factor"].update(d["peak_factor"])
    cm["fast_session_share_e2w"]["value"] = d["fast_session_share_e2w"]
    for s in ("two_wheeler", "two_wheeler_hire"):
        cm["vehicle_power_kw"]["lev"][s]["base"] = d["e2w_public_power_kw"]


def with_model(cfg: dict, model: str, **levels) -> dict:
    c2 = copy.deepcopy(cfg)
    c2["energy"]["capacity_model"]["value"] = model
    c2["energy"]["capacity_model"]["levels"].update(levels)
    return c2


def fam_sum(d: dict[str, float], cfg: dict, fam: str) -> float:
    f = R.family_of(cfg)
    return sum(v for s, v in d.items() if f.get(s) == fam)


def state(cfg: dict) -> dict[str, Any]:
    inp = ingest.Inputs(cfg, C.ROOT)
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    pre_state, pre_unit = R.pre2022_stock(inp, cfg)
    segs = R.with_stock(fc["segments"], pre_state)
    h27 = cfg["forecast"]["plan_horizons"][0]
    return {"inp": inp, "sites": sites, "fc": fc, "segs": segs, "pre_unit": pre_unit,
            "end": fc["statewide"]["observed"][-1]["month"], "h27": h27,
            "now": {s: v["observed_cumulative_from_2022_01"] for s, v in segs.items()},
            "p50_27": {s: v["cumulative_registrations_at_horizon"][h27]["p50"] for s, v in segs.items()}}


def variant(name: str, sites: list[dict], fleet: dict, cfg: dict, cap_scen: str = "central") -> dict[str, Any]:
    """Capacity by family and additional chargers for one formulation (statewide)."""
    dem = R.seg_demand(fleet, cfg, "base")
    a = cfg["energy"]["availability"][R.AVAIL_LEVEL[cap_scen]]
    h = cfg["energy"]["hours_per_day"]["base"]
    cm = cfg["energy"]["capacity_model"]
    lay = with_model(cfg, "layered")
    al = R.allocate_capacity(sites, dem, lay, cap_scen)
    meas = {m: {f: fam_sum(al["by_measure"][m], cfg, f) for f in ("car", "lev")} for m in R.MEASURES}
    out = {}
    for fam, kw, key in (("car", 60.0, "dc_car"), ("lev", 12.0, "lev")):
        d = fam_sum(dem, cfg, fam)
        p_new = R.delivered_kw(key, kw, list(cfg["energy"]["compatibility"]["base"][key]), dem, lay)
        if name == "previous":
            prev = with_model(cfg, "observed_utilisation")
            cap = fam_sum(R.allocate_capacity(sites, dem, prev, cap_scen)["by_segment"], cfg, fam)
            c_new = kw * h * cfg["energy"]["utilisation"]["base"] * a
        elif name == "nameplate":
            cap, c_new = meas["nameplate"][fam], kw * 24
        elif name == "operational":
            cap, c_new = meas["operational"][fam], a * h * p_new
        elif name == "estimated_throughput":
            cap, c_new = meas["nameplate"][fam] * cm["observed_utilisation_24h"]["base"], kw * 24 * cm["observed_utilisation_24h"]["base"]
        elif name.startswith("single_planning_u_"):
            u = float(name.rsplit("_", 1)[1])  # previous formula, u replaced, listing weight without the working score
            cap, c_new = meas["nameplate"][fam] / 24 * h * u * a, kw * h * u * a
        elif name == "layered_no_pooling":
            orig = R.practical_occupancy
            R.practical_occupancy = lambda n, fa, c: orig(1, fa, c)
            try:
                cap = fam_sum(R.allocate_capacity(sites, dem, lay, cap_scen)["by_segment"], cfg, fam)
            finally:
                R.practical_occupancy = orig
            c_new = R.new_charger_practical(fam, kw, key, dem, lay, a)
        elif name == "layered_no_vehicle_limit":
            nv = with_model(cfg, "layered", power="high")  # LEV high = all-fast e-2W 3.3 kW = the rating of 3.3 kW points
            cap = fam_sum(R.allocate_capacity(sites, dem, nv, cap_scen)["by_segment"], cfg, fam)
            c_new = R.new_charger_practical(fam, kw, key, dem, nv, a)
        elif name == "layered":
            cap, c_new = meas["practical"][fam], R.new_charger_practical(fam, kw, key, dem, lay, a)
        else:
            raise ValueError(name)
        out[fam] = {"demand_kwh_day": C.rnd(d, 1), "capacity_kwh_day": C.rnd(cap, 1),
                    "demand_to_capacity": C.rnd(d / cap, 3) if cap else None,
                    "new_gun_kwh_day": C.rnd(c_new, 2),
                    "additional_chargers": math.ceil(max(0.0, d - cap) / c_new) if c_new > 0 else None}
    return out


VARIANTS = {
    "previous": "C = P x H x u x a x combined confidence (u = 0.05 observed average; working status in both a and the weight)",
    "nameplate": "N = w x P x 24 (installed equipment; w = existence x public)",
    "operational": "O = w x a x H x c x p (every available gun occupied every open hour at the power vehicles draw)",
    "estimated_throughput": "T = N x u_obs (u_obs = 0.0199, BESCOM FY24 LT metered / listed rated kW over 24 h)",
    "single_planning_u_0.10": "P x H x u x a x w with u = 0.10 (one percentage replaced by another)",
    "single_planning_u_0.20": "P x H x u x a x w with u = 0.20",
    "single_planning_u_0.30": "P x H x u x a x w with u = 0.30",
    "layered_no_pooling": "layered, every gun queued alone (c = 1)",
    "layered_no_vehicle_limit": "layered, guns deliver their rating (vehicle power does not limit)",
    "layered": "SELECTED: Q = w x a x 24 x c x p x min(H/24, rho*(c)/k)",
}


def bescom_test(st: dict, cfg: dict) -> dict[str, Any]:
    """Car family, BESCOM units, FY24 (fleet at Oct 2023) vs BESCOM FY24 LT-6(c) metered EV-tariff energy."""
    import json

    s48 = json.loads((C.ROOT / "data/processed/S48_summary.json").read_text(encoding="utf-8"))["utilisation"]
    inp = st["inp"]
    rto_unit = inp.rto_to_unit()
    seg_of = {c: s for s, v in C.segment_items(cfg) for c in v["classes"]}
    fleet = defaultdict(float)
    for r in inp.s35:
        u, s = rto_unit.get(r["rto_code"]), seg_of.get(r["vehicle_class"])
        if u in BESCOM_UNITS and s and C.month_key(r["month_end_date"]) <= FY24_MID:
            fleet[s] += int(r["bev_registrations"])
    for (u, s), v in st["pre_unit"].items():
        if u in BESCOM_UNITS:
            fleet[s] += v
    bsites = [x for x in st["sites"] if x["unit_key"] in BESCOM_UNITS]
    dem = R.seg_demand(fleet, cfg, "base")
    lay = with_model(cfg, "layered")
    al = R.allocate_capacity(bsites, dem, lay, "central")
    prev = fam_sum(R.allocate_capacity(bsites, dem, with_model(cfg, "observed_utilisation"), "central")["by_segment"], cfg, "car")
    m = {k: fam_sum(al["by_measure"][k], cfg, "car") for k in R.MEASURES}
    unweighted = R.allocate_capacity(bsites, dem, lay, "high")
    n_all = fam_sum(unweighted["by_measure"]["nameplate"], cfg, "car")
    metered = s48["lt_kwh_per_day"]
    d = fam_sum(dem, cfg, "car")
    # constraint: practical capacity must not fall below energy already metered (a lower bound on delivered energy)
    floor = None
    for pw in [x / 100 for x in range(1, 100)]:
        c2 = copy.deepcopy(lay)
        c2["energy"]["capacity_model"]["service_wait_probability"]["base"] = pw
        R._RHO.clear()
        q = fam_sum(R.allocate_capacity(bsites, dem, c2, "high")["by_segment"], cfg, "car")
        if q >= metered:
            floor = pw
            break
    R._RHO.clear()
    return {
        "scope": "BESCOM units " + ", ".join(BESCOM_UNITS) + f"; fleet at {FY24_MID} (FY24 midpoint); sites listed Oct 2025 (BEE) and later",
        "metered_lt_kwh_day_all_vehicles": metered, "metered_lt_plus_ht_kwh_day": s48["lt_plus_ht_kwh_per_day"],
        "car_public_demand_kwh_day_engine": C.rnd(d, 1),
        "car_nameplate_kwh_day_all_listings": C.rnd(n_all, 1),
        "metered_lt_share_of_car_nameplate": C.rnd(metered / n_all, 4),
        "engine_demand_share_of_car_nameplate": C.rnd(d / n_all, 4),
        "demand_to_metered_lt": C.rnd(d / metered, 3),
        "previous_capacity_central_kwh_day": C.rnd(prev, 1),
        "previous_capacity_to_metered_lt": C.rnd(prev / metered, 3),
        "layered_measures_central_kwh_day": {k: C.rnd(v, 1) for k, v in m.items()},
        "layered_practical_to_metered_lt": C.rnd(m["practical"] / metered, 3),
        "service_wait_probability_floor": floor,
        "reading": ("Metered LT energy is a lower bound on what listed car-capable chargers already deliver (it also holds LEV and "
                    "excludes chargers on host connections). A capacity measure below it contradicts observation. The previous "
                    "central 'capacity' is below metered LT energy; layered practical capacity is above it at the base service standard. "
                    "service_wait_probability_floor = the strictest busy-hour wait standard (all listings) whose practical capacity "
                    "still covers metered LT energy: a consistency bound, not a fitted value."),
    }


def grid(st: dict, cfg: dict) -> dict[str, Any]:
    """Full grid of the layered model's requirement (2027-12 P50) over its assumptions."""
    axes = {"service": ("low", "base", "high"), "power": ("low", "base", "high"),
            "capacity_scenario": ("low", "central", "high"), "hours": ("low", "base", "high")}
    runs = []
    for sv, pw, cs, hr in itertools.product(*axes.values()):
        c2 = with_model(cfg, "layered", service=sv, power=pw)
        c2["energy"]["hours_per_day"]["base"] = cfg["energy"]["hours_per_day"][hr]
        r = R.requirement_alloc(st["p50_27"], st["sites"], c2, "base", cs)
        runs.append({"service": sv, "power": pw, "capacity_scenario": cs, "hours": hr,
                     **{f"{f}_additional": r[f]["additional_chargers"] for f in ("car", "lev")},
                     **{f"{f}_demand_to_practical": r[f]["demand_to_capacity"] for f in ("car", "lev")},
                     **{f"{f}_band": r[f]["measures"]["band"] for f in ("car", "lev")}})
    summary = {}
    for f in ("car", "lev"):
        vals = [x[f"{f}_additional"] for x in runs]
        swing = {}
        for ax, lv in axes.items():
            meds = [statistics.median(x[f"{f}_additional"] for x in runs if x[ax] == v) for v in lv]
            swing[ax] = {"median_by_level": dict(zip(lv, meds)), "swing": max(meds) - min(meds)}
        summary[f] = {"min": min(vals), "median": statistics.median(vals), "max": max(vals),
                      "bands": dict(Counter(x[f"{f}_band"] for x in runs)),
                      "swing_by_assumption": dict(sorted(swing.items(), key=lambda kv: -kv[1]["swing"]))}
    return {"axes": axes, "runs": len(runs), "summary": summary, "rows": runs}


def units_compare(st: dict, cfg: dict) -> dict[str, Any]:
    inp = st["inp"]
    gp, _ = gaps.run(inp, st["sites"])
    out = {}
    saved = inp.cfg
    try:
        for model in ("observed_utilisation", "layered"):
            inp.cfg = with_model(cfg, model)
            rq = R.run(inp, st["sites"], st["fc"], gp)
            du = rq["district_units"]
            out[model] = {"capacity_gap_counts": du["capacity_gap_counts"], "region_state_counts": du["region_state_counts"],
                          "capacity_band_counts": du.get("capacity_band_counts"),
                          "requirement_car_family_base": {k: rq["requirement_car_family"]["base"][k] for k in
                                                          ("norm_sites_corridor_plus_urban", "energy_additional_car_chargers_2027_12",
                                                           "requirement_2027_12", "binding_2027_12", "requirement_2030_12")},
                          "rows": {r["unit_key"]: {"name": r["name"], "capacity_gap": r["capacity_gap"],
                                                   "region_state": {f: r["region_state"][f]["state"] for f in ("car", "lev")},
                                                   **({"capacity_band": r["capacity_band"], "implied_utilisation_of_nameplate": r["implied_utilisation_of_nameplate"]}
                                                      if "capacity_band" in r else {})} for r in du["rows"]}}
    finally:
        inp.cfg = saved
    a, b = out["observed_utilisation"]["rows"], out["layered"]["rows"]
    out["changes"] = {"capacity_gap": {f: sum(a[u]["capacity_gap"][f].split(" (")[0] != b[u]["capacity_gap"][f].split(" (")[0] for u in a) for f in ("car", "lev")},
                      "region_state": {f: sum(a[u]["region_state"][f] != b[u]["region_state"][f] for u in a) for f in ("car", "lev")}}
    return out


def edge_cases(st: dict, cfg: dict) -> list[dict[str, Any]]:
    lay = with_model(cfg, "layered")
    one = [s for s in st["sites"] if s["chargers"].get("dc_car") and s["access"] != "restricted"][:1]
    cases = []

    def case(name, fn):
        try:
            cases.append({"case": name, "result": fn()})
        except Exception as exc:  # an edge case that raises is itself a finding
            cases.append({"case": name, "result": f"RAISES {type(exc).__name__}: {exc}"})

    case("zero demand: no additional chargers, band 'below viability'", lambda: {f: (r["additional_chargers"], r["measures"]["band"]) for f, r in
         R.requirement_alloc({s: 0.0 for s in st["now"]}, st["sites"], lay, "base", "central").items() if f in ("car", "lev")})
    case("no listed sites: band 'no compatible capacity listed'", lambda: {f: (r["additional_chargers"], r["measures"]["band"]) for f, r in
         R.requirement_alloc(st["now"], [], lay, "base", "central").items() if f in ("car", "lev")})
    case("wait probability -> 0 (occupancy 0): new-gun capacity 0, additional = None", lambda: (
        lambda c2: R.requirement_alloc(st["now"], one, c2, "base", "central")["car"]["additional_chargers"])(
        (lambda c: (c["energy"]["capacity_model"]["service_wait_probability"].__setitem__("base", 0.0), c)[1])(copy.deepcopy(lay))))
    case("wait probability 0.999: occupancy capped by H/24", lambda: R.practical_occupancy(4, "car", (lambda c: (
        c["energy"]["capacity_model"]["service_wait_probability"].__setitem__("base", 0.999), c)[1])(copy.deepcopy(lay))))
    case("Erlang C reproduces M/M/1 (P(wait) = rho at c = 1)", lambda: [C.rnd(R.max_occupancy(1, p), 6) for p in (0.2, 0.3, 0.5)])
    case("pooling: rho* rises with guns (c = 1, 2, 4, 8 at P(wait) 0.3)", lambda: [C.rnd(R.max_occupancy(c, 0.3), 4) for c in (1, 2, 4, 8)])
    case("availability 0: every measure but nameplate 0", lambda: (lambda c2: {k: C.rnd(fam_sum(v, cfg, "car"), 1) for k, v in R.allocate_capacity(
        one, R.seg_demand(st["now"], cfg, "base"), c2, "central")["by_measure"].items()})(
        (lambda c: (c["energy"]["availability"].__setitem__("base", 0.0), c)[1])(copy.deepcopy(lay))))
    case("missing rating: class kW used (charger_kw_basis = class)", lambda: (lambda c2: C.rnd(fam_sum(R.allocate_capacity(
        one, R.seg_demand(st["now"], cfg, "base"), c2, "central")["by_measure"]["nameplate"], cfg, "car"), 1))(
        (lambda c: (c["energy"]["charger_kw_basis"].__setitem__("value", "class"), c)[1])(copy.deepcopy(lay))))
    return cases


def build() -> dict[str, Any]:
    cfg = C.load_config(C.CONFIG_PATH)
    st = state(cfg)
    dem_now = R.seg_demand(st["now"], cfg, "base")
    derived = derive(cfg, dem_now)
    cm = cfg["energy"]["capacity_model"]
    in_config = {"peak_factor": {f: cm["peak_factor"][f] for f in ("car", "lev")},
                 "fast_session_share_e2w": cm["fast_session_share_e2w"]["value"],
                 "e2w_public_power_kw": cm["vehicle_power_kw"]["lev"]["two_wheeler"]["base"]}
    if None in (in_config["peak_factor"]["car"], in_config["fast_session_share_e2w"]):
        apply_derived(cfg, derived)  # bootstrap: the config is filled from this output and tested equal
    out: dict[str, Any] = {"title": "Capacity model study: formulations, tests and selection",
                           "method": __doc__.strip().split("\n\n")[1].replace("\n", " "),
                           "observed_month": st["end"], "horizon": st["h27"],
                           "derived_constants": derived,
                           "config_matches_derivation": in_config == {"peak_factor": derived["peak_factor"],
                                                                      "fast_session_share_e2w": derived["fast_session_share_e2w"],
                                                                      "e2w_public_power_kw": derived["e2w_public_power_kw"]}}
    out["variants"] = {"definitions": VARIANTS,
                       "observed": {k: variant(k, st["sites"], st["now"], cfg) for k in VARIANTS},
                       "horizon_p50": {k: variant(k, st["sites"], st["p50_27"], cfg) for k in VARIANTS}}
    lay = with_model(cfg, "layered")
    r_now = R.requirement_alloc(st["now"], st["sites"], lay, "base", "central")
    out["layered_measures_observed"] = {f: {**r_now[f]["measures"], "demand_kwh_day": r_now[f]["demand_kwh_day"]} for f in ("car", "lev")}
    out["layered_measures_horizon"] = {f: {**r[f]["measures"], "demand_kwh_day": r[f]["demand_kwh_day"], "additional_chargers": r[f]["additional_chargers"]}
                                       for r in [R.requirement_alloc(st["p50_27"], st["sites"], lay, "base", "central")] for f in ("car", "lev")}
    lev_kw = sum(s.get("rated_kw", {}).get("lev") or 0 for s in st["sites"] if s["access"] != "restricted")
    d_lev = r_now["lev"]["demand_kwh_day"]
    prev_lev = out["variants"]["observed"]["previous"]["lev"]["capacity_kwh_day"]
    out["overlap_of_previous_factors"] = {
        "lev_rated_kw_public_listings": C.rnd(lev_kw, 1),
        "previous_lev_capacity_share_of_24h_nameplate": C.rnd(prev_lev / (lev_kw * 24), 4),
        "lev_demand_share_of_24h_nameplate": C.rnd(d_lev / (lev_kw * 24), 4),
        "lev_demand_to_previous_capacity": C.rnd(d_lev / prev_lev, 3),
        "factors": "u 0.05 x H/24 0.75 x a 0.8137 x combined confidence (median 0.44, of which working 0.7 repeats a)",
    }
    out["bescom_fy24_car_test"] = bescom_test(st, cfg)
    out["sensitivity_grid"] = grid(st, cfg)
    out["units"] = units_compare(st, cfg)
    out["edge_cases"] = edge_cases(st, cfg)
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
