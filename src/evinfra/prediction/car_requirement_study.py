"""Car charger requirement sensitivity (Dec 2026 repair, issue F).

    PYTHONPATH=src python -m evinfra.prediction.car_requirement_study            # write; refuse to replace a differing file
    PYTHONPATH=src python -m evinfra.prediction.car_requirement_study --check

The energy-based requirement is the sum over units of ceil(max(0, D_u - Q_u) / q_new) (round 2; the statewide residual
is reported beside it): a residual of two uncertain quantities, so a
point value hides most of its behaviour. This study runs the full factorial of every car-family factor at its
low / base / high level (3^8 = 6,561 runs at the first plan horizon), reports one-at-a-time swings, first-order
and total-effect variance shares (Sobol indices on the discrete design), the share of runs needing no new
charger, and keeps the coverage-norm requirement separate. Evidence-backed factors and assumptions are
reported apart. Reads outputs/prediction/requirements.json for the norm requirement; writes
outputs/capacity/car_requirement_study.json. Changes no engine value.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import json
import statistics
import sys
from collections import defaultdict
from typing import Any

from evinfra.prediction import capacity_model_study as CMS
from evinfra.prediction import common as C
from evinfra.prediction import requirements as R

OUT = "outputs/capacity/car_requirement_study.json"
LEVELS = ("low", "base", "high")
# factor -> (basis, how it is set); car segments only
FACTORS = {
    "fleet_quantile": ("modelled forecast P10 / P50 / P90 (forecast.interval)", None),
    "km_per_day": ("surveyed (S38, Bengaluru)", "seg"),
    "kwh_per_km": ("certified (S40 WLTP); high = previous assumption", "seg"),
    "public_share": ("surveyed main location (S38), not metered energy", "seg"),
    "vehicle_power": ("survey-derived (S38 Table 6)", "level:power"),
    "service_standard": ("assumption (busy-hour P(wait) 0.2 / 0.3 / 0.5)", "level:service"),
    "hours_per_day": ("assumption (12 / 18 / 24 h, unsourced)", "energy"),
    "availability": ("reported operating shares (S49, S50)", "energy"),
}
EVIDENCE = ("fleet_quantile", "km_per_day", "kwh_per_km", "public_share", "vehicle_power", "availability")


def configure(cfg: dict, combo: dict[str, str]) -> dict:
    c2 = copy.deepcopy(cfg)
    e = c2["energy"]
    cars = R.segments_of(cfg, "car")
    for f, lvl in combo.items():
        how = FACTORS[f][1]
        if how == "seg":
            for s in cars:
                e[f][s]["base"] = cfg["energy"][f][s][lvl]
        elif how and how.startswith("level:"):
            e["capacity_model"]["levels"][how.split(":")[1]] = lvl
        elif how == "energy":
            e[f]["base"] = cfg["energy"][f][lvl]
    return c2


def sobol(rows: list[tuple[dict, float]], factors: list[str]) -> dict[str, dict[str, float]]:
    """First-order S_i = Var(E[Y|X_i]) / Var(Y) and total ST_i = E[Var(Y|X_~i)] / Var(Y) on the full factorial."""
    ys = [y for _, y in rows]
    var = statistics.pvariance(ys)
    out = {}
    for f in factors:
        by = defaultdict(list)
        rest = defaultdict(list)
        for combo, y in rows:
            by[combo[f]].append(y)
            rest[tuple(combo[g] for g in factors if g != f)].append(y)
        first = statistics.pvariance([statistics.fmean(v) for v in by.values()]) if var else 0.0
        total = statistics.fmean([statistics.pvariance(v) for v in rest.values()]) if var else 0.0
        out[f] = {"first_order": C.rnd(first / var, 4) if var else None, "total_effect": C.rnd(total / var, 4) if var else None}
    return out


def build() -> dict[str, Any]:
    cfg = C.load_config()
    st = CMS.state(cfg)
    hz = st["h27"]
    req = json.loads((C.ROOT / "outputs/prediction/requirements.json").read_text(encoding="utf-8"))
    fleets = {q: {s: v["cumulative_registrations_at_horizon"][hz][q] for s, v in st["segs"].items()} for q in ("p10", "p50", "p90")}
    qmap = {"low": "p10", "base": "p50", "high": "p90"}
    names = list(FACTORS)
    months = [o["month"] for o in st["fc"]["statewide"]["observed"]]
    cum, share = R.unit_segment_tables(st["inp"], cfg, months)
    keys = sorted(st["fc"]["district_units"]["units"])
    by_unit = {u: [x for x in st["sites"] if x["unit_key"] == u] for u in keys}
    ufl = {q: R.unit_fleets(st["fc"], cum, share, st["pre_unit"], keys, hz, q) for q in ("p10", "p50", "p90")}
    rows = []  # (combo, unit-sum requirement [engine], demand, capacity, statewide-net requirement)
    for levels in itertools.product(LEVELS, repeat=len(names)):
        combo = dict(zip(names, levels))
        c2 = configure(cfg, {k: v for k, v in combo.items() if k != "fleet_quantile"})
        R._RHO.clear()
        q = qmap[combo["fleet_quantile"]]
        r = R.requirement_alloc(fleets[q], st["sites"], c2, "base", "central")["car"]
        us = R.requirement_unit_sum(ufl[q], by_unit, c2, "base", "central")
        rows.append((combo, float(us["car"]), r["demand_kwh_day"], r["allocated_capacity_kwh_day"], float(r["additional_chargers"] or 0)))
    R._RHO.clear()
    base = next(x for x in rows if all(v == "base" for v in x[0].values()))
    ys = [x[1] for x in rows]
    ev_rows = [x for x in rows if all(x[0][f] == "base" for f in FACTORS if f not in EVIDENCE)]
    oat = []
    for f in names:
        vals = {lvl: next(x[1] for x in rows if x[0][f] == lvl and all(x[0][g] == "base" for g in names if g != f)) for lvl in LEVELS}
        oat.append({"factor": f, "basis": FACTORS[f][0], "at_low": vals["low"], "at_base": vals["base"], "at_high": vals["high"],
                    "swing": abs(vals["high"] - vals["low"])})
    oat.sort(key=lambda r: -r["swing"])
    q = lambda v, p: C.rnd(C.quantile(v, p), 0)  # noqa: E731
    dist = lambda v: {"min": min(v), "p10": q(v, 0.1), "p50": q(v, 0.5), "p90": q(v, 0.9), "max": max(v),  # noqa: E731
                      "share_zero": C.rnd(sum(1 for y in v if y == 0) / len(v), 4), "runs": len(v)}
    norm_req = {k: v["norm_sites_corridor_plus_urban"] for k, v in req["requirement_car_family"].items() if isinstance(v, dict) and "norm_sites_corridor_plus_urban" in v}
    return {
        "title": "Car charger requirement sensitivity (issue F)",
        "built_by": "PYTHONPATH=src python -m evinfra.prediction.car_requirement_study",
        "horizon": hz,
        "formula": "energy requirement = sum over units of ceil(max(0, D_u - Q_u) / q_new) (statewide net: one residual for the state): D = public car energy demand, Q = practical capacity of listed "
                   "compatible chargers (central listings), q_new = practical kWh/day of one new 60 kW gun",
        "factors": {f: FACTORS[f][0] for f in names},
        "engine_base": {"energy_requirement": base[1], "energy_requirement_statewide_net": base[4], "demand_kwh_day": base[2], "practical_capacity_kwh_day": base[3],
                        "residual_share_of_demand": C.rnd((base[2] - base[3]) / base[2], 4) if base[2] else None},
        "one_at_a_time": oat,
        "full_factorial_all_factors": dist(ys),
        "full_factorial_statewide_net_all_factors": dist([x[4] for x in rows]),
        "aggregation": "engine figure = sum of unit shortfalls (energy.requirement_aggregation = unit_sum); statewide_net (previous) reported beside it",
        "full_factorial_evidence_factors_only": dist([x[1] for x in ev_rows]) | {"held_at_base": [f for f in FACTORS if f not in EVIDENCE]},
        "variance_shares_all_factors": sobol([(x[0], x[1]) for x in rows], names),
        "variance_shares_evidence_factors": sobol([(x[0], x[1]) for x in ev_rows], list(EVIDENCE)),
        "demand_vs_capacity_contribution": {
            "demand_side_factors": ["fleet_quantile", "km_per_day", "kwh_per_km", "public_share"],
            "capacity_side_factors": ["vehicle_power", "service_standard", "hours_per_day", "availability"],
            "demand_kwh_day_range": [min(x[2] for x in rows), max(x[2] for x in rows)],
            "capacity_kwh_day_range": [min(x[3] for x in rows), max(x[3] for x in rows)],
        },
        "norm_requirement_sites_by_scenario": norm_req,
        "norm_note": "coverage-norm requirement (corridor DC + urban cells, requirements.json requirement_car_family); independent of every factor above",
        "finding": None,
    }


def finish(d: dict) -> dict:
    s = d["variance_shares_all_factors"]
    top = sorted(s, key=lambda k: -(s[k]["total_effect"] or 0))[:3]
    a, e = d["full_factorial_all_factors"], d["full_factorial_evidence_factors_only"]
    d["finding"] = (f"The energy-based car requirement (sum of unit shortfalls) at {d['horizon']} ranges {a['min']:.0f}-{a['max']:.0f} chargers over the full factorial "
                    f"(P10-P90 {a['p10']:.0f}-{a['p90']:.0f}; {100 * a['share_zero']:.0f}% of runs need none); with assumptions held at base and only "
                    f"evidence-backed factors varied, {e['min']:.0f}-{e['max']:.0f} (P10-P90 {e['p10']:.0f}-{e['p90']:.0f}). Largest total-effect "
                    f"shares: {', '.join(f'{k} {s[k]['total_effect']}' for k in top)}. The base value is one point of a wide, skewed distribution: report the "
                    "range and its drivers beside the norm requirement, which does not depend on any of these factors.")
    return d


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    data = C.serialize({**finish(build()), "engine_stamp": C.engine_stamp()})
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
