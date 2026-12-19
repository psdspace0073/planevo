"""Stage 4: charger requirements, region states and shortage dates (Design doc sections 3.3-3.4).

Norm requirement (coverage minimum, statewide):
  corridor sites = sum over G1 gap segments of ceil(L / S)  (per side; x2 for both sides)
  urban sites    = G2 gap cells (one station per uncovered urban-proxy cell)
  heavy duty     = ceil(NH heavy-duty gap km / 100) per NH corridor
Energy requirement (Design doc eq. 1-3), per charger family f in {car, lev}:
  D_f = sum_s N_s x d_s x e_s x p_s                     (kWh/day public demand)
  C_i = P_i x H x u x a                                (kWh/day deliverable per charger)
  residual R_f = D_f - sum_i C_i over listed compatible chargers
  additional chargers n_f = max(0, R_f) / C_new        (C_new: one charger of the planned type)
Requirement = max(norm, energy) for the car family, with every component shown.

District units (29, registering-office basis) get estimated region states (Design doc Table 4)
and shortage/decision dates (eq. 4). These are derived estimates: registrations are counted
where vehicles are registered, not where they charge.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

from evinfra.prediction import common as C

FAMILY_CLASSES = {"car": ("ac_car", "dc_car"), "lev": ("lev",)}
NEW_CHARGER_KW = {"car": "dc_car", "lev": "lev_new"}


def charger_energy(kw: float, cfg: dict, scen: str) -> float:
    e = cfg["energy"]
    return kw * e["hours_per_day"][scen] * e["utilisation"][scen] * e["availability"][scen]


def capacity_scen(scen: str) -> str:
    """Demand-high scenarios pair with capacity-low parameters (and vice versa)."""
    return {"low": "high", "base": "base", "high": "low"}[scen]


def segment_demand_kwh(n: float, seg: str, cfg: dict, scen: str) -> float:
    e = cfg["energy"]
    lvl = (e.get("public_share_level_by_segment") or {}).get("value", {}).get(seg, scen)  # browser demand.publicBySeg
    return n * e["km_per_day"][seg][scen] * e["kwh_per_km"][seg][scen] * e["public_share"][seg][lvl]


def listed_capacity(chargers: Counter, cfg: dict, scen: str) -> dict[str, float]:
    """kWh/day deliverable by listed public chargers per family (capacity scenario)."""
    kw = cfg["energy"]["charger_kw"]
    out = {}
    for fam, classes in FAMILY_CLASSES.items():
        out[fam] = sum(chargers.get(c, 0) * charger_energy(kw[c][scen], cfg, scen) for c in classes)
    return out


def new_car_kw(cfg: dict) -> float:
    """Rated kW of the planned car gun: the CCS-II entry of planner.site_configuration (browser tech.carKw; 60 kW by default)."""
    car = next((t for t in cfg["planner"]["site_configuration"]["evse"] if t["type"].startswith("CCS")), None)
    return float(car["type"].split()[-2]) if car else 60.0


def new_charger_energy(fam: str, cfg: dict, scen: str) -> float:
    kw = new_car_kw(cfg) if fam == "car" else 12.0  # planned EVSE: CCS-II (60 kW default) and LEV 12 kW (S34 FAQ Q6)
    return charger_energy(kw, cfg, scen)


def public_chargers(sites: list[dict], unit: str | None = None) -> Counter:
    c = Counter()
    for s in sites:
        if s["access"] == "restricted":
            continue
        if unit is not None and s["unit_key"] != unit:
            continue
        for k, v in s["chargers"].items():
            if v:
                c[k] += v
    return c


def segments_of(cfg: dict, family: str) -> list[str]:
    chosen = (cfg["energy"].get("public_segments") or {}).get("value")  # browser demand.segments; None = all public-planning segments
    return [k for k, v in C.segment_items(cfg) if v.get("public_planning") and v["charger_family"] == family and (chosen is None or k in chosen)]


def scale_forecast(fc: dict, m: float) -> dict:
    """Forecast registrations after the last observed month times m (browser demand.adoption). Observed values never change."""
    if m == 1:
        return fc
    import copy

    out = copy.deepcopy(fc)
    for v in out["segments"].values():
        rows = {r["month"]: r for r in v["forecast"]}
        for r in v["forecast"]:
            for q in ("p10", "p50", "p90"):
                r[q] *= m
                r[f"cum_{q}"] *= m
        for hz, c in v["cumulative_registrations_at_horizon"].items():
            for q in ("p10", "p50", "p90"):
                c[q] = C.rnd(v["observed_cumulative_from_2022_01"] + rows[hz][f"cum_{q}"] * m, 0)
    for u in out["district_units"]["units"].values():
        for q in ("p10", "p50", "p90"):
            u[f"next_12_months_{q}"] *= m
    return out


def energy_requirement(fleet: dict[str, float], chargers: Counter, cfg: dict, scen: str) -> dict[str, Any]:
    out = {}
    cap = listed_capacity(chargers, cfg, capacity_scen(scen))
    for fam in FAMILY_CLASSES:
        segs = segments_of(cfg, fam)
        demand = sum(segment_demand_kwh(fleet.get(s, 0.0), s, cfg, scen) for s in segs)
        residual = demand - cap[fam]
        c_new = new_charger_energy(fam, cfg, capacity_scen(scen))
        out[fam] = {
            "demand_kwh_day": C.rnd(demand, 1),
            "listed_capacity_kwh_day": C.rnd(cap[fam], 1),
            "residual_kwh_day": C.rnd(residual, 1),
            "new_charger_kwh_day": C.rnd(c_new, 2),
            "additional_chargers": math.ceil(max(0.0, residual) / c_new) if c_new > 0 else None,
            "demand_to_capacity": C.rnd(demand / cap[fam], 3) if cap[fam] else None,
        }
    return out


CAP_SCENARIOS = ("low", "central", "high")
AVAIL_LEVEL = {"low": "low", "central": "base", "high": "high"}
CLASS_KW = {"lev": "lev", "ac_car": "ac_car", "dc_car": "dc_car", "car_untyped": "ac_car", "legacy_dc": "dc_car", "unknown": None}
CLASS_FAMILY = {"lev": "lev", "ac_car": "car", "dc_car": "car"}
MEASURES = ("nameplate", "operational", "practical")


def layered(cfg: dict) -> bool:
    return cfg["energy"]["capacity_model"]["value"] == "layered"


def erlang_c(c: int, load: float) -> float:
    """M/M/c probability that an arrival waits, offered load in erlangs (load < c); Erlang B recursion."""
    b = 1.0
    for k in range(1, c + 1):
        b = load * b / (k + load * b)
    return c * b / (c - load * (1.0 - b))


_RHO: dict[tuple[int, float], float] = {}


def max_occupancy(c: int, p_wait: float) -> float:
    """Largest per-gun occupancy at c guns whose busy-hour wait probability stays <= p_wait (bisection, 60 steps)."""
    key = (c, p_wait)
    if key not in _RHO:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if erlang_c(c, mid * c) <= p_wait:
                lo = mid
            else:
                hi = mid
        _RHO[key] = lo
    return _RHO[key]


def delivered_kw(kw_key: str, p_gun: float, segs: list[str], seg_demand: dict[str, float], cfg: dict) -> float:
    """Mean power over occupied time: min(gun kW, vehicle kW) per segment, mixed by segment demand (harmonic, by time)."""
    if p_gun <= 0:
        return 0.0
    cm = cfg["energy"]["capacity_model"]
    vp, lvl = cm["vehicle_power_kw"].get(kw_key, {}), cm["levels"]["power"]
    segs = [s for s in segs if s in vp]
    dsum = sum(seg_demand.get(s, 0.0) for s in segs)
    num = den = 0.0
    for s in segs:
        wgt = seg_demand.get(s, 0.0) / dsum if dsum > 0 else 1.0 / len(segs)
        if wgt <= 0:
            continue
        v = vp[s][lvl]
        num += wgt
        den += wgt / (p_gun if v is None else min(p_gun, v))
    return num / den if den > 0 else p_gun


def practical_occupancy(n: int, fam: str, cfg: dict) -> float:
    """Daily share of a gun's 24 hours it can be occupied: min(H/24, rho*(c) / busy-hour peak factor)."""
    e = cfg["energy"]
    cm = e["capacity_model"]
    sv = cm["levels"]["service"]  # a level name, or a busy-hour wait probability itself (browser cap.service slider)
    rho = max_occupancy(max(1, int(n)), sv if isinstance(sv, (int, float)) else cm["service_wait_probability"][sv])
    return min(e["hours_per_day"]["base"] / 24.0, rho / cm["peak_factor"][fam])


def site_weight(site: dict, cfg: dict, cap_scen: str) -> float:
    """Evidence weight of a site in a capacity scenario (Design doc section 3.3).

    layered: existence x public (energy.capacity_model.listing_weight); observed_utilisation: combined confidence.
    """
    if site["access"] == "restricted":
        return 0.0
    if layered(cfg):
        lw = cfg["energy"]["capacity_model"]["listing_weight"]
        conf = math.prod(site["confidence"][k] for k in lw["components"]) if "confidence" in site else 1.0
        cut = lw["low_min_weight"]
    else:
        conf = site["confidence"]["combined"] if "confidence" in site else 1.0
        cut = cfg["energy"]["capacity_scenarios"]["low"]["min_confidence"]
    if cap_scen == "low":
        return 1.0 if conf >= cut else 0.0
    if cap_scen == "central":
        return conf
    return 1.0


def allocate_capacity(sites: list[dict], seg_demand: dict[str, float], cfg: dict, cap_scen: str) -> dict[str, Any]:
    """Capacity of listed chargers, allocated to compatible segments in proportion to their demand.

    Each charger's energy is split across its compatible segments with shares summing to its
    compatibility (1), so no charger is counted twice; energy of chargers with no compatible
    public segment is reported as unallocated. One BEE row = one charger (shared cabinets once). P is the summed
    rated kW of the site's chargers of that class under energy.charger_kw_basis = rated (S48), else n x class kW.
    layered: by_segment = practical capacity w x a x 24 x c x p x occ; by_measure adds nameplate and operational.
    observed_utilisation (previous): by_segment = P x H x u x a x w.
    """
    e = cfg["energy"]
    sc = e["capacity_scenarios"][cap_scen]
    compat = e["compatibility"][sc["compatibility"]]
    a = e["availability"][AVAIL_LEVEL[cap_scen]]
    h, u = e["hours_per_day"]["base"], e["utilisation"]["base"]
    rated = e["charger_kw_basis"]["value"] == "rated"
    lay = layered(cfg)
    alloc = defaultdict(float)
    by_measure = {m: defaultdict(float) for m in MEASURES}
    unallocated = 0.0
    total = 0.0
    chargers_weighted = 0.0
    for site in sites:
        w = site_weight(site, cfg, cap_scen)
        if w <= 0:
            continue
        for cls, n in site["chargers"].items():
            if n is None:
                n = 1 if cap_scen == "high" and cls == "car_untyped" else 0
            kw_key = CLASS_KW.get(cls)
            if not n or kw_key is None:
                continue
            p_kw = site["rated_kw"][cls] if rated and cls in site.get("rated_kw", {}) else n * e["charger_kw"][kw_key]["base"]
            comp = compat.get(cls, {})
            segs = [sg for sg in comp if seg_demand.get(sg, 0) >= 0]
            if lay:
                p_del = delivered_kw(kw_key, p_kw / n, segs, seg_demand, cfg)
                m = {"nameplate": w * p_kw * 24.0, "operational": w * a * h * n * p_del,
                     "practical": w * a * 24.0 * n * p_del * practical_occupancy(n, CLASS_FAMILY[kw_key], cfg)}
                energy = m["practical"]
            else:
                energy = p_kw * h * u * a * w
            total += energy
            chargers_weighted += n * w
            if not segs:
                unallocated += energy
                continue
            dsum = sum(seg_demand.get(sg, 0.0) for sg in segs)
            for sg in segs:
                share = seg_demand.get(sg, 0.0) / dsum if dsum > 0 else 1.0 / len(segs)
                alloc[sg] += energy * comp[sg] * share
                if lay:
                    for k_, v_ in m.items():
                        by_measure[k_][sg] += v_ * comp[sg] * share
    return {"by_segment": dict(alloc), "by_measure": {k_: dict(v_) for k_, v_ in by_measure.items()} if lay else None,
            "unallocated_kwh_day": unallocated, "total_kwh_day": total, "weighted_chargers": chargers_weighted}


def new_charger_practical(fam: str, kw: float, kw_key: str, seg_dem: dict[str, float], cfg: dict, a: float) -> float:
    """Practical kWh/day of one new gun (c = 1, weight 1) of kw under the layered model."""
    segs = list(cfg["energy"]["compatibility"]["base"][kw_key])
    return a * 24.0 * delivered_kw(kw_key, kw, segs, seg_dem, cfg) * practical_occupancy(1, fam, cfg)


def capacity_band(d: float, m: dict[str, float], cfg: dict) -> str:
    """Where demand sits against the layered measures (central scenario)."""
    if m["nameplate"] <= 0:
        return "no compatible capacity listed" if d > 0 else "no demand, no listed capacity"
    if d > m["operational"]:
        return "exceeds operational capacity"
    if d > m["practical"]:
        return "above practical capacity"
    if d / m["nameplate"] >= cfg["energy"]["capacity_model"]["viability_utilisation_24h"]["base"]:
        return "within practical capacity"
    return "below viability utilisation"


def family_of(cfg: dict) -> dict[str, str]:
    return {k: v["charger_family"] for k, v in C.segment_items(cfg)}


def seg_demand(fleet: dict[str, float], cfg: dict, scen: str) -> dict[str, float]:
    return {s: segment_demand_kwh(fleet.get(s, 0.0), s, cfg, scen)
            for s in segments_of(cfg, "car") + segments_of(cfg, "lev")}


def requirement_alloc(fleet: dict[str, float], sites: list[dict], cfg: dict, scen: str, cap_scen: str) -> dict[str, Any]:
    """Residual demand after allocating compatible capacity, and additional chargers by class."""
    dem = seg_demand(fleet, cfg, scen)
    al = allocate_capacity(sites, dem, cfg, cap_scen)
    fam_of = family_of(cfg)
    e = cfg["energy"]
    a = e["availability"][AVAIL_LEVEL[cap_scen]]
    out = {}
    lay = layered(cfg)
    cm = e["capacity_model"]
    car_kw = new_car_kw(cfg)
    for fam, new_kw, alt in (("car", car_kw, ("ac_car_7.4kW_equivalent", 7.4)), ("lev", 12.0, None)):
        d = sum(v for s_, v in dem.items() if fam_of[s_] == fam)
        cap = sum(v for s_, v in al["by_segment"].items() if fam_of.get(s_) == fam)
        residual = d - cap
        c_new = (new_charger_practical(fam, new_kw, "dc_car" if fam == "car" else "lev", dem, cfg, a) if lay
                 else new_kw * e["hours_per_day"]["base"] * e["utilisation"]["base"] * a)
        row = {
            "demand_kwh_day": C.rnd(d, 1), "allocated_capacity_kwh_day": C.rnd(cap, 1),
            "residual_kwh_day": C.rnd(residual, 1), "new_charger_kwh_day": C.rnd(c_new, 2),
            "additional_chargers": math.ceil(max(0.0, residual) / c_new) if c_new > 0 else None,
            "additional_chargers_by_class": {(f"dc_car_{car_kw:g}kW" if fam == "car" else "lev_12kW"): math.ceil(max(0.0, residual) / c_new) if c_new > 0 else None},
            "demand_to_capacity": C.rnd(d / cap, 3) if cap else None,
        }
        if alt:
            c_alt = (new_charger_practical(fam, alt[1], "ac_car", dem, cfg, a) if lay
                     else alt[1] * e["hours_per_day"]["base"] * e["utilisation"]["base"] * a)
            row["additional_chargers_by_class"][alt[0]] = math.ceil(max(0.0, residual) / c_alt) if c_alt > 0 else None
        if lay:
            m = {k_: sum(v for s_, v in al["by_measure"][k_].items() if fam_of.get(s_) == fam) for k_ in MEASURES}
            u_obs, u_via = cm["observed_utilisation_24h"]["base"], cm["viability_utilisation_24h"]["base"]
            n_via = max(0, math.floor((d / u_via - m["nameplate"]) / (24.0 * new_kw))) if u_via > 0 else None
            row["measures"] = {
                "nameplate_kwh_day": C.rnd(m["nameplate"], 1), "operational_kwh_day": C.rnd(m["operational"], 1),
                "practical_kwh_day": C.rnd(m["practical"], 1),
                "estimated_throughput_kwh_day": C.rnd(m["nameplate"] * u_obs, 1),
                "implied_utilisation_of_nameplate": C.rnd(d / m["nameplate"], 4) if m["nameplate"] else None,
                "implied_occupancy_of_operational": C.rnd(d / m["operational"], 4) if m["operational"] else None,
                "demand_to_estimated_throughput": C.rnd(d / (m["nameplate"] * u_obs), 3) if m["nameplate"] and u_obs else None,
                "band": capacity_band(d, m, cfg),
                "requirement_reading": ("not a build count: demand exceeds what listed chargers could deliver even if every available gun were "
                                        "occupied every open hour; the demand estimate (public share = stated main location), the inventory, "
                                        "or unlisted public supply must be checked first" if d > m["operational"] else
                                        "n_min = guns needed to serve demand at the planning service standard"),
                "additional_chargers_before_viability_floor": n_via,
                "build_window": ("empty: fewer chargers than n_min already fall below the viability utilisation"
                                 if n_via is not None and row["additional_chargers"] is not None and n_via < row["additional_chargers"] else "n_min to n_viable"),
            }
        out[fam] = row
    out["allocation_check"] = {"total_kwh_day": C.rnd(al["total_kwh_day"], 1),
                               "allocated_plus_unallocated_kwh_day": C.rnd(sum(al["by_segment"].values()) + al["unallocated_kwh_day"], 1),
                               "unallocated_kwh_day": C.rnd(al["unallocated_kwh_day"], 1)}
    return out


def tornado(fleet: dict[str, float], sites: list[dict], cfg: dict, fam: str) -> list[dict]:
    """One-at-a-time sensitivity of the family's additional-charger requirement (central capacity)."""
    import copy

    base = requirement_alloc(fleet, sites, cfg, "base", "central")[fam]["additional_chargers"]
    rows = []
    lay = layered(cfg)
    params = ([("capacity_model.service", None), ("capacity_model.power", None)] if lay else [("utilisation", None)]) + [("hours_per_day", None)]
    params += [(p, s_) for p in ("km_per_day", "kwh_per_km", "public_share") for s_ in segments_of(cfg, fam)]
    for p, seg in params:
        vals = {}
        for lvl in ("low", "high"):
            c2 = copy.deepcopy(cfg)
            if p.startswith("capacity_model."):
                c2["energy"]["capacity_model"]["levels"][p.split(".")[1]] = lvl
            elif seg is None:
                c2["energy"][p]["base"] = cfg["energy"][p][lvl]
            else:
                c2["energy"][p][seg]["base"] = cfg["energy"][p][seg][lvl]
            vals[lvl] = requirement_alloc(fleet, sites, c2, "base", "central")[fam]["additional_chargers"]
        rows.append({"parameter": p + (f".{seg}" if seg else ""), "at_low": vals["low"], "at_high": vals["high"],
                     "base": base, "swing": abs((vals["high"] or 0) - (vals["low"] or 0))})
    av = {lvl: requirement_alloc(fleet, sites, cfg, "base", cs)[fam]["additional_chargers"] for lvl, cs in (("low", "low"), ("high", "high"))}
    rows.append({"parameter": "capacity_scenario (evidence weight x availability)", "at_low": av["low"], "at_high": av["high"],
                 "base": base, "swing": abs((av["high"] or 0) - (av["low"] or 0))})
    rows.sort(key=lambda r: (-r["swing"], r["parameter"]))
    return rows


def with_home_blocked(cfg: dict, delta: float) -> dict:
    import copy

    c2 = copy.deepcopy(cfg)
    var = next(v for v in cfg["scenario_variables"] if v["id"] == "home_charging_blocked")
    p_no = var["p_without_home"]["value"]
    for seg in var["applies_to"]:
        p = cfg["energy"]["public_share"][seg]["base"]
        c2["energy"]["public_share"][seg]["base"] = max(0.0, min(1.0, p + delta * (p_no - p)))
    return c2


def scenario_variable_runs(segs: dict, sites: list[dict], cfg: dict, hz: str) -> list[dict]:
    """Requirement at a horizon when one scenario variable moves to its low or high value."""
    obs = {s_: v["observed_cumulative_from_2022_01"] for s_, v in segs.items()}
    p50 = {s_: v["cumulative_registrations_at_horizon"][hz]["p50"] for s_, v in segs.items()}

    def req(fleet, c=cfg, cap="central"):
        r = requirement_alloc(fleet, sites, c, "base", cap)
        return {"car": r["car"]["additional_chargers"], "lev": r["lev"]["additional_chargers"]}

    base = req(p50)
    out = [{"variable": "base", "value": None, **base}]
    for v in cfg["scenario_variables"]:
        if v["id"] == "ev_adoption_growth":
            for lvl in ("low", "high"):
                m = v[lvl]
                fleet = {s_: obs[s_] + m * (p50[s_] - obs[s_]) for s_ in p50}
                out.append({"variable": v["id"], "level": lvl, "value": m, **req(fleet)})
        elif v["id"] == "home_charging_blocked":
            for lvl in ("low", "high"):
                out.append({"variable": v["id"], "level": lvl, "value": v[lvl], **req(p50, with_home_blocked(cfg, v[lvl]))})
        elif v["id"] == "connector_compatibility":
            import copy

            c2 = copy.deepcopy(cfg)
            c2["energy"]["capacity_scenarios"]["central"]["compatibility"] = "high"
            out.append({"variable": v["id"], "level": "high", "value": "high", **req(p50, c2)})
        elif v["id"] == "charger_availability":
            for lvl, cap in (("low", "low"), ("high", "high")):
                out.append({"variable": "capacity_scenario", "level": lvl, "value": cap, **req(p50, cfg, cap)})
    for o in out:
        o["horizon"] = hz
    return out


def driver_register(cfg: dict) -> dict[str, Any]:
    drivers = cfg["demand_drivers"]
    modelled = [d for d in drivers if d["status"] in ("modelled", "partially_modelled")]
    params = Counter(d["engine_parameter"] for d in modelled)
    by_effect = defaultdict(list)
    for d in drivers:
        by_effect[d["effect"]].append(d["driver"])
    return {
        "drivers": drivers,
        "by_effect": dict(by_effect),
        "double_counting_check": {"modelled_parameters": dict(params),
                                  "each_parameter_driven_once": all(v == 1 for v in params.values())},
        "scenario_variables": cfg["scenario_variables"],
        "rule": "Each driver acts through one engine parameter at most; drivers without data stay at zero effect and are listed as not modelled. A development project would contribute only from the under-construction stage.",
    }


REGION_STATE = {
    ("high", "rising", "short"): ("Critical shortage", "Fix, then build"),
    ("high", "rising", "enough"): ("Imminent risk", "Reserve land, grid"),
    ("high", "falling", "short"): ("Existing shortage", "Diagnose constraint"),
    ("high", "falling", "enough"): ("Busy, served", "Maintain"),
    ("low", "rising", "short"): ("Emerging shortage", "Verify, prepare"),
    ("low", "rising", "enough"): ("Growth zone", "Reserve land, grid"),
    ("low", "falling", "short"): ("Possible mismatch", "Investigate first"),
    ("low", "falling", "enough"): ("Low priority", "Monitor"),
}


def classify_region_states(unit_rows: list[dict], th: dict[str, float], margin: dict | None = None) -> dict[str, float | None]:
    """Region states per unit and family (Design doc Table 4) from plain threshold values; returns the pressure cuts.

    th keys: pressure_quantile, capacity_insufficient_ratio, rising_ratio, min_registrations_last_12m, min_listed_chargers,
    inventory_check (1 = units whose demand exceeds 24 h nameplate get the inventory state, not a shortage state).
    margin (thresholds.stability_margin) marks units near the pressure cut or the rising threshold as borderline;
    it never changes the state. Writes row["region_state"][family] in place (replacing any earlier value)."""
    cuts = {}
    for f in ("car", "lev"):
        # demand above the 24 h nameplate of every listed charger: the listing cannot be the supply (inventory check)
        impossible = {r["unit_key"] for r in unit_rows if th.get("inventory_check", 0)
                      and r.get("capacity_measures_central_kwh_day", {}).get(f, {}).get("nameplate") is not None
                      and r["demand_kwh_day_base"][f] > r["capacity_measures_central_kwh_day"][f]["nameplate"]}
        population = [(r["unit_key"], r["demand_to_capacity_central"][f]) for r in unit_rows
                      if r["demand_to_capacity_central"][f] is not None and r["unit_key"] not in impossible
                      and r["last_12_months"] >= th["min_registrations_last_12m"]
                      and r["compatible_chargers_listed"][f] >= th["min_listed_chargers"]]
        vals = [v for _, v in population]
        cut = C.quantile(vals, th["pressure_quantile"]) if vals else None
        cuts[f] = cut
        eligible_units = {u for u, _ in population}
        for row in unit_rows:
            r = row["demand_to_capacity_central"][f]
            if row["unit_key"] in impossible:
                row.setdefault("region_state", {})[f] = {
                    "state": "Unknown (listed inventory cannot carry demand)", "intervention": "Survey unlisted charging; verify demand",
                    "reason": "estimated public demand exceeds the 24-hour nameplate of every listed charger, so unlisted supply exists "
                              "or demand is overstated; shortage cannot be assessed from the listing"}
                continue
            if row["unit_key"] not in eligible_units:
                row.setdefault("region_state", {})[f] = {
                    "state": "Unknown (evidence too weak)", "intervention": "Field verification",
                    "reason": "fewer than the minimum registrations or no compatible listed charger"}
                continue
            pressure = "high" if r > cut else "low"
            # statewide growth (forecast) x the unit's statistically significant share change (1 if none)
            trend_ratio = (row["next_12_months_p50"] * row.get("local_growth_factor", 1.0) / row["last_12_months"]
                           if row["last_12_months"] else None)
            trend = "rising" if trend_ratio is not None and trend_ratio > th["rising_ratio"] else "falling"
            capacity = "short" if r > th["capacity_insufficient_ratio"] else "enough"
            state, action = REGION_STATE[(pressure, trend, capacity)]
            borderline = []
            if margin and cut and abs(r - cut) / cut < margin["pressure_relative"]:
                borderline.append("pressure")
            if margin and trend_ratio is not None and abs(trend_ratio - th["rising_ratio"]) < margin["trend_ratio"]:
                borderline.append("trend")
            row.setdefault("region_state", {})[f] = {
                "pressure": pressure, "trend": trend, "capacity": capacity, "state": state, "intervention": action,
                "borderline": borderline,
                "evidence": {"demand_to_capacity_central": r, "pressure_cut": C.rnd(cut, 4),
                             "trend_ratio_next12_over_last12": C.rnd(trend_ratio, 4) if trend_ratio else None,
                             "capacity_cut": th["capacity_insufficient_ratio"]},
            }
    return cuts


def unit_segment_tables(inp: Any, cfg: dict, months: list[str]) -> tuple[dict, dict]:
    """Cumulative registrations and trailing-12-month shares per (unit, segment)."""
    rto_unit = inp.rto_to_unit()
    seg_of_class = {c: s for s, v in C.segment_items(cfg) for c in v["classes"]}
    last12 = set(months[-12:])
    cum = defaultdict(float)
    l12 = defaultdict(float)
    seg_l12 = defaultdict(float)
    for r in inp.s35:
        seg = seg_of_class.get(r["vehicle_class"])
        unit = rto_unit.get(r["rto_code"])
        if seg is None or unit is None:
            continue
        n = int(r["bev_registrations"])
        cum[(unit, seg)] += n
        if C.month_key(r["month_end_date"]) in last12:
            l12[(unit, seg)] += n
            seg_l12[seg] += n
    share = {k: (v / seg_l12[k[1]] if seg_l12[k[1]] else 0.0) for k, v in l12.items()}
    return cum, share


def pre2022_stock(inp: Any, cfg: dict) -> tuple[dict[str, float], dict[tuple[str, str], float]]:
    """BEV registrations before 2022 per segment (statewide, 2003-2021) and per (unit, segment) (offices, 2012-2021).

    Zero under energy.fleet_basis = since_2022 (the previous proxy). Statewide history before 2012 is not attributed
    to a unit (offices were fetched from 2012), so unit sums fall short of the statewide stock by that remainder.
    """
    if cfg["energy"]["fleet_basis"]["value"] != "registered_stock":
        return {}, {}
    seg_of_class = {c: s_ for s_, v in C.segment_items(cfg) for c in v["classes"]}
    rto_unit = inp.rto_to_unit()
    state, unit = defaultdict(float), defaultdict(float)
    for r in inp.pre2022_state:
        if r["vehicle_class"] in seg_of_class:
            state[seg_of_class[r["vehicle_class"]]] += int(r["bev_registrations"])
    for r in inp.pre2022_rto:
        s_, u = seg_of_class.get(r["vehicle_class"]), rto_unit.get(r["rto_code"])
        if s_ and u:
            unit[(u, s_)] += int(r["bev_registrations"])
    return dict(state), dict(unit)


def with_stock(segs: dict, pre: dict[str, float]) -> dict:
    """Segment forecast blocks with the pre-2022 stock added to every fleet figure (observed and horizons)."""
    out = {}
    for s_, v in segs.items():
        add = pre.get(s_, 0.0)
        out[s_] = {**v, "observed_cumulative_from_2022_01": v["observed_cumulative_from_2022_01"] + add,
                   "cumulative_registrations_at_horizon": {hz: {q: (x + add if q != "status" else x) for q, x in c.items()}
                                                           for hz, c in v["cumulative_registrations_at_horizon"].items()}}
    return out


def survival(inp: Any, cfg: dict, fc: dict, months: list[str]) -> dict[str, dict] | None:
    """Share of registered EVs still on the road (browser demand.retirement), None at rate 0.

    Assumption, not observed scrappage: each monthly cohort survives (1 - r)^(age in years); pre-2022 cohorts are included
    under the registered-stock basis. One rate for every vehicle category: no Karnataka deregistration data by fuel or category
    exist. Ratios are statewide per segment (key = last observed month, or (path month, quantile)) and are applied to units too."""
    r = cfg["energy"].get("retirement_rate", {}).get("value", 0.0)
    if not r:
        return None
    from evinfra.prediction import forecast as F

    stock = cfg["energy"]["fleet_basis"]["value"] == "registered_stock"
    pre_months = [f"{y}-{m:02d}" for y in range(2003, 2022) for m in range(1, 13)]
    idx = {m: i for i, m in enumerate(pre_months)}
    seg_of_class = {c: s_ for s_, v in C.segment_items(cfg) for c in v["classes"]}
    pre = {s_: [0] * len(pre_months) if stock else [] for s_, _ in C.segment_items(cfg)}
    if stock:
        for row in inp.pre2022_state:
            if row["vehicle_class"] in seg_of_class:
                pre[seg_of_class[row["vehicle_class"]]][idx[C.month_key(row["month_end_date"])]] += int(row["bev_registrations"])

    def ratio(regs: list[float], T: int) -> float:
        alive = sum(v * (1 - r) ** ((T - j) / 12) for j, v in enumerate(regs[:T + 1]))
        total = sum(regs[:T + 1])
        return alive / total if total else 1.0

    out = {}
    for s_, spec in C.segment_items(cfg):
        _, ys = F.monthly_series(inp.s35, classes=set(spec["classes"]), months=months)
        base = pre[s_] + list(ys)
        res = {months[-1]: ratio(base, len(base) - 1)}
        rows = fc["segments"][s_]["forecast"]
        for q in ("p10", "p50", "p90"):
            cum = [row[f"cum_{q}"] for row in rows]
            regs = base + [c - (cum[i - 1] if i else 0) for i, c in enumerate(cum)]
            for t, row in enumerate(rows):
                res[(row["month"], q)] = ratio(regs, len(base) + t)
        out[s_] = res
    return out


def unit_fleets(fc: dict, cum: dict, share: dict, pre_unit: dict, unit_keys: list[str], hz: str | None, q: str, surv: dict | None = None, end: str | None = None) -> dict[str, dict]:
    """Fleet per (unit, segment): observed + pre-2022 office stock (+ trailing share x forecast flow to hz at quantile q).

    Uses the rounded values the browser receives (cumulative to 0 dp, share to 6 dp, cumulative flow to 1 dp) so the
    unit-level requirement is identical in both engines."""
    out = {}
    for u in unit_keys:
        f = {}
        for s_, v in fc["segments"].items():
            base = C.rnd(cum.get((u, s_), 0.0), 0) + int(pre_unit.get((u, s_), 0))
            if hz is not None:
                row = next(p for p in v["forecast"] if p["month"] == hz)
                base += C.rnd(share.get((u, s_), 0.0), 6) * row[f"cum_{q}"]
            f[s_] = base * (1.0 if surv is None else surv[s_][(hz, q) if hz is not None else end])
        out[u] = f
    return out


def requirement_unit_sum(unit_fleet: dict[str, dict], sites_by_unit: dict[str, list], cfg: dict, scen: str, cap_scen: str) -> dict[str, Any]:
    """Energy requirement summed over units: each unit's shortfall after its own listed capacity (no netting of one
    unit's spare capacity against another's shortfall, which the statewide residual implicitly does)."""
    out = {"car": 0, "lev": 0, "units_short_car": 0}
    for u, fl in unit_fleet.items():
        r = requirement_alloc(fl, sites_by_unit.get(u, []), cfg, scen, cap_scen)
        for f in ("car", "lev"):
            out[f] += r[f]["additional_chargers"] or 0
        out["units_short_car"] += (r["car"]["additional_chargers"] or 0) > 0
    return out


def run(inp: Any, sites: list[dict], fc: dict, gaps_out: dict) -> dict[str, Any]:
    import copy

    cfg = inp.cfg
    fc = scale_forecast(fc, cfg["forecast"].get("adoption_multiplier", {}).get("value", 1.0))
    pre_state, pre_unit = pre2022_stock(inp, cfg)
    segs = with_stock(fc["segments"], pre_state)  # fleet = registered stock (or the since-2022 proxy)
    end = fc["statewide"]["observed"][-1]["month"]
    months = [o["month"] for o in fc["statewide"]["observed"]]
    surv = survival(inp, cfg, fc, months)
    if surv:  # retired vehicles leave the stock before any demand is calculated; observed registrations are unchanged
        segs = {s_: {**v, "observed_cumulative_from_2022_01": v["observed_cumulative_from_2022_01"] * surv[s_][end],
                     "cumulative_registrations_at_horizon": {hz: {q: (x * surv[s_][(hz, q)] if q != "status" else x) for q, x in c.items()}
                                                             for hz, c in v["cumulative_registrations_at_horizon"].items()}} for s_, v in segs.items()}
    chargers_state = public_chargers(sites)
    h27, h30 = cfg["forecast"]["plan_horizons"]

    # ---------------- statewide energy requirement with allocated, evidence-weighted capacity
    lay = layered(cfg)

    def override(**kw) -> dict:
        """kw: parameter -> level; under the layered model 'utilisation' moves the service standard and vehicle power."""
        c2 = copy.deepcopy(cfg)
        for k, lvl in kw.items():
            if k == "utilisation" and lay:
                c2["energy"]["capacity_model"]["levels"] = {**c2["energy"]["capacity_model"]["levels"], "service": lvl, "power": lvl}
            else:
                c2["energy"][k]["base"] = cfg["energy"][k][lvl]
        return c2

    scenarios = {
        # name: (fleet quantile, config, demand scenario, capacity scenario)
        "central_low": ("p10", override(utilisation="high"), "base", "high"),
        "base": ("p50", cfg, "base", cfg["region_states"].get("capacity_scenario", {}).get("value", "central")),  # browser cap.scenario
        "central_high": ("p90", override(utilisation="low"), "base", "low"),
        "stress_low": ("p10", override(utilisation="high", hours_per_day="high"), "low", "high"),
        "stress_high": ("p90", override(utilisation="low", hours_per_day="low"), "high", "low"),
    }
    horizons = {end: "observed"} | {h: "forecast" for h in cfg["forecast"]["plan_horizons"]}
    cum_u, share_u = unit_segment_tables(inp, cfg, months)
    unit_keys = sorted(fc["district_units"]["units"])
    sites_by_unit = {u: [x for x in sites if x["unit_key"] == u] for u in unit_keys}
    energy, unit_sum = {}, {}
    for hz, kind in horizons.items():
        energy[hz], unit_sum[hz] = {}, {}
        for name, (q, c_use, scen, cap_scen) in scenarios.items():
            fleet = {s_: (v["observed_cumulative_from_2022_01"] if kind == "observed"
                          else v["cumulative_registrations_at_horizon"][hz][q]) for s_, v in segs.items()}
            r = requirement_alloc(fleet, sites, c_use, scen, cap_scen)
            energy[hz][name] = {"fleet_proxy": {k: C.rnd(v, 0) for k, v in fleet.items()}, "capacity_scenario": cap_scen, **r}
            ufl = unit_fleets(fc, cum_u, share_u, pre_unit, unit_keys, None if kind == "observed" else hz, q, surv, end)
            unit_sum[hz][name] = requirement_unit_sum(ufl, sites_by_unit, c_use, scen, cap_scen)
        energy[hz]["status"] = C.DERIVED if kind == "observed" else (
            C.MODELLED if C.month_diff(end, hz) <= cfg["forecast"]["horizons"] else C.SCENARIO)
    util = ("service standard and vehicle power" if lay else "utilisation")
    energy["_scenario_definitions"] = {
        "base": "fleet P50; energy factors at base; CENTRAL capacity (listing-weighted, base availability)",
        "central_low": f"fleet P10; {util} high; HIGH capacity (all eligible chargers, high availability, high compatibility)",
        "central_high": f"fleet P90; {util} low; LOW capacity (chargers with weight >= threshold, low availability)",
        "stress_low": f"fleet P10; demand factors low; {util} and hours high; HIGH capacity",
        "stress_high": f"fleet P90; demand factors high; {util} and hours low; LOW capacity",
    }
    capacity_scenarios = {}
    obs_fleet = {s_: v["observed_cumulative_from_2022_01"] for s_, v in segs.items()}
    for cs in CAP_SCENARIOS:
        al = allocate_capacity(sites, seg_demand(obs_fleet, cfg, "base"), cfg, cs)
        fam_of = family_of(cfg)
        capacity_scenarios[cs] = {
            "rule": cfg["energy"]["capacity_scenarios"][cs]["rule"],
            "capacity_kwh_day_by_family": {f: C.rnd(sum(v for s_, v in al["by_segment"].items() if fam_of.get(s_) == f), 1) for f in ("car", "lev")},
            **({"measures_kwh_day_by_family": {m: {f: C.rnd(sum(v for s_, v in al["by_measure"][m].items() if fam_of.get(s_) == f), 1)
                                                    for f in ("car", "lev")} for m in MEASURES}} if lay else {}),
            "capacity_kwh_day_by_segment": {k: C.rnd(v, 1) for k, v in sorted(al["by_segment"].items())},
            "unallocated_kwh_day": C.rnd(al["unallocated_kwh_day"], 1),
            "evidence_weighted_chargers": C.rnd(al["weighted_chargers"], 1),
            "status": C.MODELLED,
        }

    # ---------------- norm requirement
    g1 = gaps_out["g1_corridor"]["runs"]
    g2 = gaps_out["g2_urban_grid"]["runs"]
    hd = gaps_out["g1_corridor"]["heavy_duty_nh"]
    sp = cfg["norms"]["highway_spacing_km"]
    k = cfg["norms"]["urban_proxy_amenity_min"]
    r_base = cfg["norms"]["urban_anchor_radius_km"]["value"]
    corridor = {
        "low": g1[f"dc_car|all|S{max(sp['sensitivity'])}"]["sites_needed_one_side"],
        "base": g1[f"dc_car|all|S{sp['value']}"]["sites_needed_one_side"],
        "high": g1[f"dc_car|all|S{sp['value']}"]["sites_needed_both_sides"],
        "rule": "low = S25 one side; base = S20 one side (one site serves both directions); high = S20 on both sides (literal clause 11(1)(b))",
    }
    urban = {
        "low": g2[f"all_public|all|k{max(k['sensitivity'])}|R{r_base}"]["gap_cells"],
        "base": g2[f"all_public|all|k{k['value']}|R{r_base}"]["gap_cells"],
        "high": g2[f"all_public|all|k{min(k['sensitivity'])}|R{r_base}"]["gap_cells"],
        "rule": "uncovered urban-proxy cells at amenity thresholds 10 / 5 / 3 (FY2030 target, clause 11(1)(a))",
    }
    norm = {s_: corridor[s_] + urban[s_] for s_ in ("low", "base", "high")}
    req = {}
    for scen, nlev in (("central_low", "low"), ("base", "base"), ("central_high", "high"),
                       ("stress_low", "low"), ("stress_high", "high")):
        by_unit = cfg["energy"]["requirement_aggregation"]["value"] == "unit_sum"
        net27 = energy[h27][scen]["car"]["additional_chargers"] or 0
        net30 = energy[h30][scen]["car"]["additional_chargers"] or 0
        e27 = unit_sum[h27][scen]["car"] if by_unit else net27
        e30 = unit_sum[h30][scen]["car"] if by_unit else net30
        req[scen] = {
            "energy_aggregation": cfg["energy"]["requirement_aggregation"]["value"],
            "energy_statewide_net_2027_12": net27, "energy_statewide_net_2030_12": net30,
            "energy_unit_sum_2027_12": unit_sum[h27][scen]["car"], "energy_unit_sum_2030_12": unit_sum[h30][scen]["car"],
            "units_short_car_2027_12": unit_sum[h27][scen]["units_short_car"],
            "norm_sites_corridor_plus_urban": norm[nlev],
            "energy_additional_car_chargers_2027_12": e27,
            "energy_additional_car_chargers_2030_12": e30,
            "requirement_2027_12": max(norm[nlev], e27),
            "requirement_2030_12": max(norm[nlev], e30),
            "binding_2027_12": "norm" if norm[nlev] >= e27 else "energy",
            "binding_2030_12": "norm" if norm[nlev] >= e30 else "energy",
            "additional_chargers_by_class_2027_12": {
                **energy[h27][scen]["car"]["additional_chargers_by_class"], **energy[h27][scen]["lev"]["additional_chargers_by_class"]},
            "additional_chargers_by_class_2030_12": {
                **energy[h30][scen]["car"]["additional_chargers_by_class"], **energy[h30][scen]["lev"]["additional_chargers_by_class"]},
        }

    # ---------------- district units: capacity scenarios, capacity gap, region states, shortage dates
    cum, share = unit_segment_tables(inp, cfg, months)
    unit_fc = fc["district_units"]["units"]
    seg_paths = {s_: {p_["month"]: p_["p50"] for p_ in v["forecast"]} for s_, v in segs.items()}
    path_months = sorted(next(iter(seg_paths.values())))
    fam_of = family_of(cfg)
    th = cfg["region_states"]["thresholds"]
    lead = C.lead_time(cfg)
    # region states, capacity and capacity gap: today's fleet (default) or the P50 fleet at a horizon (browser demand.assessAt)
    aa = cfg["region_states"].get("assess_at", {"value": "now"})
    fleet_at = unit_fleets(fc, cum, share, pre_unit, sorted(unit_fc), aa["horizon"], "p50", surv, end) if aa["value"] == "horizon" else None
    sv = (lambda s_, k: 1.0) if surv is None else (lambda s_, k: surv[s_][k])
    sel = cfg["region_states"].get("capacity_scenario", {}).get("value", "central")  # browser cap.scenario (Charging Supply Confidence)
    unit_rows = []
    for unit, uf in unit_fc.items():
        usites = [x for x in sites if x["unit_key"] == unit]
        stock_now = {s_: cum.get((unit, s_), 0.0) + pre_unit.get((unit, s_), 0.0) for s_ in segs}  # registered, before retirement
        fleet_now = {s_: v * sv(s_, end) for s_, v in stock_now.items()}
        dem_now = {f: sum(v for s_, v in seg_demand(fleet_now, cfg, "base").items() if fam_of[s_] == f) for f in ("car", "lev")}
        dem_seg = seg_demand(fleet_at[unit] if fleet_at else fleet_now, cfg, "base")
        dem = {f: sum(v for s_, v in dem_seg.items() if fam_of[s_] == f) for f in ("car", "lev")}
        caps = {}
        measures = None
        for cs in CAP_SCENARIOS:
            al = allocate_capacity(usites, dem_seg, cfg, cs)
            caps[cs] = {f: sum(v for s_, v in al["by_segment"].items() if fam_of.get(s_) == f) for f in ("car", "lev")}
            if lay and cs == sel:
                measures = {f: {m: sum(v for s_, v in al["by_measure"][m].items() if fam_of.get(s_) == f) for m in MEASURES} for f in ("car", "lev")}
        compat_chargers = {"car": sum((x["chargers"].get("ac_car") or 0) + (x["chargers"].get("dc_car") or 0) for x in usites if x["access"] != "restricted"),
                           "lev": sum((x["chargers"].get("lev") or 0) for x in usites if x["access"] != "restricted")}
        cap_gap = {}
        for f in ("car", "lev"):
            short = {cs: dem[f] > caps[cs][f] for cs in CAP_SCENARIOS}
            if short["high"]:
                state = "short in all scenarios (short even with HIGH capacity)"
            elif short["central"]:
                state = "verify first (short in CENTRAL and LOW only)"
            elif short["low"]:
                state = "at risk (short only in LOW capacity)"
            else:
                state = "sufficient in all scenarios"
            cap_gap[f] = state
        # shortage date (P50 path, base parameters), per capacity scenario
        shortage = {}
        for f in ("car", "lev"):
            res = {}
            for cs in CAP_SCENARIOS:
                cap = caps[cs][f]
                if cap == 0:
                    res[cs] = "no compatible capacity listed"
                    continue
                if dem_now[f] > cap:
                    res[cs] = f"already short at {end}"
                    continue
                found = None
                running = {s_: 0.0 for s_ in segs}
                for m in path_months:
                    for s_ in segs:
                        running[s_] += seg_paths[s_][m]
                    fleet_t = {s_: (stock_now[s_] + share.get((unit, s_), 0.0) * running[s_]) * sv(s_, (m, "p50")) for s_ in segs}
                    if sum(v for s_, v in seg_demand(fleet_t, cfg, "base").items() if fam_of[s_] == f) > cap:
                        found = m
                        break
                res[cs] = found or f"not before {cfg['forecast']['scenario_end']}"
            c = res[sel]  # decision date follows the selected supply confidence (central by default)
            if c.startswith("already"):
                decision = "now"
            elif c[:4].isdigit():
                decision = {lvl: C.month_add(c, -lead[lvl]) for lvl in ("low", "base", "high")}
            else:
                decision = None
            shortage[f] = {"shortage_month_by_capacity_scenario": res, "decision_month_central": decision,
                           "lead_time_months": {lvl: lead[lvl] for lvl in ("low", "base", "high")}, "lead_time_basis": lead["selected"],
                           "status": C.MODELLED if c[:4].isdigit() and C.month_diff(end, c) <= cfg["forecast"]["horizons"] else C.SCENARIO}
        unit_rows.append({
            "unit_key": unit, "name": uf["name"], "rtos": uf["rtos"], "crosswalk_basis": uf["crosswalk_basis"],
            "cumulative_bev_from_2022_01": uf["observed_cumulative_from_2022_01"],
            "fleet_proxy_by_segment": {k_: C.rnd(v, 0) for k_, v in fleet_now.items()},
            "last_12_months": uf["observed_last_12_months"],
            "next_12_months_p50": uf["next_12_months_p50"],
            "local_growth": uf["local_growth"],
            "local_growth_factor": uf["local_growth"]["factor"],  # per region_states.trend_method (1.0 = statewide_inherited)
            "public_chargers_listed": dict(sorted(public_chargers(sites, unit).items())),
            "compatible_chargers_listed": compat_chargers,
            "demand_kwh_day_base": {f: C.rnd(v, 1) for f, v in dem.items()},
            "capacity_kwh_day": {cs: {f: C.rnd(v, 1) for f, v in caps[cs].items()} for cs in CAP_SCENARIOS},
            "demand_to_capacity_central": {f: (C.rnd(dem[f] / caps[sel][f], 3) if caps[sel][f] else None) for f in ("car", "lev")},  # key kept; the selected scenario (central by default)
            "capacity_gap": cap_gap,
            **({"capacity_measures_central_kwh_day": {f: {m: C.rnd(v, 1) for m, v in measures[f].items()} for f in ("car", "lev")},
                "implied_utilisation_of_nameplate": {f: (C.rnd(dem[f] / measures[f]["nameplate"], 4) if measures[f]["nameplate"] else None) for f in ("car", "lev")},
                "capacity_band": {f: capacity_band(dem[f], measures[f], cfg) for f in ("car", "lev")}} if lay else {}),
            "shortage": shortage,
        })
    classify_region_states(unit_rows, {k: v["value"] for k, v in th.items() if "value" in v}, th.get("stability_margin"))
    state_counts = {f: dict(Counter(r["region_state"][f]["state"] for r in unit_rows)) for f in ("car", "lev")}
    comparison = {f: sorted([(r["unit_key"], r["demand_to_capacity_central"][f]) for r in unit_rows
                             if "pressure" in r["region_state"][f]], key=lambda t: t[0]) for f in ("car", "lev")}

    base_fleet_27 = {s_: v["cumulative_registrations_at_horizon"][h27]["p50"] for s_, v in segs.items()}
    return {
        "stage": "4_requirements",
        "schema_version": "2.0.0",
        "title": "Charger requirements, capacity scenarios, region states and shortage dates",
        "listed_public_chargers_by_class": dict(sorted(chargers_state.items())),
        "capacity_scenarios": capacity_scenarios,
        "energy_requirement": energy,
        "energy_requirement_unit_sum": unit_sum | {"_definition": "sum over the 29 units of each unit's additional chargers after its own "
                                                   "listed capacity (requirements.requirement_unit_sum); capacity of sites outside every unit is not counted"},
        "energy_parameters": cfg["energy"],
        "fleet_basis": {"value": cfg["energy"]["fleet_basis"]["value"],
                        "registered_before_2022_by_segment": {k_: C.rnd(v, 0) for k_, v in sorted(pre_state.items())},
                        "registered_before_2022_attributed_to_units": C.rnd(sum(pre_unit.values()), 0),
                        "note": cfg["energy"]["fleet_basis"]["note"]},
        "norm_requirement": {"corridor_dc_sites": corridor, "urban_cells": urban,
                             "heavy_duty_nh_sites": hd["sites_needed_one_side"],
                             "heavy_duty_nh_stations_both_sides": 2 * hd["sites_needed_one_side"],
                             "heavy_duty_note": "Separate from the car norm total: each heavy-duty station needs >= 2 chargers of >= 240 kW (S33 12(7)); only 2 listed sites pass the screen."},
        "requirement_car_family": req,
        "tornado_car_2027_12": tornado(base_fleet_27, sites, cfg, "car"),
        "tornado_lev_2027_12": tornado(base_fleet_27, sites, cfg, "lev"),
        "scenario_variable_runs": scenario_variable_runs(segs, sites, cfg, h27) + scenario_variable_runs(segs, sites, cfg, h30),
        "demand_driver_register": driver_register(cfg),
        "district_units": {
            "caveat": "Demand by registering office (S30 section 3.3), capacity by listed charger location; both are estimates and the pairing is not where vehicles charge. Region states and capacity gaps are labelled estimates for prioritising verification, not findings of shortage.",
            "region_state_thresholds": th,
            "region_state_comparison_population": comparison,
            "region_state_counts": state_counts,
            "region_state_borderline_counts": {f: sum(1 for r in unit_rows if r["region_state"][f].get("borderline")) for f in ("car", "lev")},
            "capacity_gap_counts": {f: dict(Counter(r["capacity_gap"][f] for r in unit_rows)) for f in ("car", "lev")},
            **({"capacity_band_counts": {f: dict(Counter(r["capacity_band"][f] for r in unit_rows)) for f in ("car", "lev")}} if lay else {}),
            "rows": unit_rows,
        },
        "capacity_model": {"value": cfg["energy"]["capacity_model"]["value"], "about": cfg["energy"]["capacity_model"]["_about"]},
        "labels": [
            C.LONG_HORIZON_LABEL,
            ("Fleet = registered BEV stock: VAHAN registrations 2003 onward (pre-2022 from S46), no retirement (deregistrations by fuel are not published)."
             if cfg["energy"]["fleet_basis"]["value"] == "registered_stock" else
             "Fleet proxy = cumulative new BEV registrations since Jan 2022 (no active-fleet data)."),
            "Capacity is listed, evidence-weighted capacity; no source confirms any charger works, is commissioned or energised.",
            ("Capacity model: layered. Capacity and the requirement use PRACTICAL capacity (busy-hour service standard, vehicle charging power, availability once); "
             "'short' means demand above practical capacity (a service shortfall), not a physical deficit unless demand also exceeds operational capacity (see capacity_band). "
             "Service standard, peak factor and vehicle power are assumptions or survey-derived; observed utilisation is a diagnostic only."
             if lay else
             f"Demand factors (km/day, kWh/km, public share): {cfg['energy']['parameter_set']['value']} set (see energy_parameters and S46); charger-side parameters (utilisation, hours, availability) remain assumptions, and utilisation alone changes the answer five-fold."),
            "The energy requirement is assumption-driven, not calibrated: CEA energy data (Design doc test E) are not held.",
        ],
        "status": C.MODELLED,
    }
