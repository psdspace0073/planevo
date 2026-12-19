"""Timing and region-classification study (S66): region-state threshold sensitivity, bulk/fleet spike rules,
policy-break tests on the Karnataka BEV series, and lead-time scenarios.

Runs stages 0-4 in memory from the current configuration and re-classifies the district units with
requirements.classify_region_states under alternative thresholds; nothing in outputs/prediction/ is read or written.

    PYTHONPATH=src python -m evinfra.prediction.timing_region_study            # writes outputs/timing/timing_region_study.json
    PYTHONPATH=src python -m evinfra.prediction.timing_region_study --check
"""

from __future__ import annotations

import argparse
import copy
import math
import statistics
import sys
from collections import Counter
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import forecast, gaps, ingest, requirements as R, supply

OUT = "outputs/timing/timing_region_study.json"
FAMS = ("car", "lev")


def base_th(cfg: dict) -> dict[str, float]:
    return {k: v["value"] for k, v in cfg["region_states"]["thresholds"].items() if "value" in v}


def states(rows: list[dict], th: dict, margin: dict | None = None) -> dict[str, dict[str, dict]]:
    rows = copy.deepcopy(rows)
    R.classify_region_states(rows, th, margin)
    return {r["unit_key"]: {f: r["region_state"][f] for f in FAMS} for r in rows}


def diff(a: dict, b: dict) -> dict[str, int]:
    return {f: sum(a[u][f]["state"] != b[u][f]["state"] for u in a) for f in FAMS}


def counts(s: dict) -> dict[str, dict[str, int]]:
    return {f: dict(sorted(Counter(v[f]["state"] for v in s.values()).items())) for f in FAMS}


# ---------------------------------------------------------------- region thresholds
def threshold_study(rows: list[dict], cfg: dict, unit_monthly: dict[str, list[float]], months: list[str], spikes: list[dict]) -> dict:
    th0 = base_th(cfg)
    margin = cfg["region_states"]["thresholds"].get("stability_margin")
    s0 = states(rows, th0, margin)
    sweeps = {}
    for key, values in (("pressure_quantile", [0.25, 0.4, 0.5, 0.6, 0.75]), ("rising_ratio", [0.9, 1.0, 1.1, 1.2]),
                        ("min_registrations_last_12m", [0, 100, 300, 500, 1000]), ("min_listed_chargers", [1, 2, 3, 5]),
                        ("capacity_insufficient_ratio", [0.8, 1.0, 1.25])):
        sweeps[key] = [{"value": v, "states_changed": diff(s0, states(rows, {**th0, key: v})),
                        "unknown": {f: sum(x[f]["state"].startswith("Unknown") for x in states(rows, {**th0, key: v}).values()) for f in FAMS}}
                       for v in values]
    # a single listed charger: units whose eligibility depends on exactly one charger, or that one charger would admit
    one_charger = {f: {"eligible_with_exactly_min_chargers": sorted(r["unit_key"] for r in rows
                                                                   if r["compatible_chargers_listed"][f] == th0["min_listed_chargers"]
                                                                   and r["last_12_months"] >= th0["min_registrations_last_12m"]),
                       "excluded_only_for_lack_of_a_charger": sorted(r["unit_key"] for r in rows
                                                                    if r["compatible_chargers_listed"][f] < th0["min_listed_chargers"]
                                                                    and r["last_12_months"] >= th0["min_registrations_last_12m"])} for f in FAMS}
    # small registration counts: units within +-20% of the minimum
    m = th0["min_registrations_last_12m"]
    near_min = sorted(r["unit_key"] for r in rows if 0.8 * m <= r["last_12_months"] <= 1.2 * m)
    # temporary spikes: replace flagged RTO-months in the last 12 with the RTO's trailing median, recompute trend
    last12 = set(months[-12:])
    adj = {}
    for s in spikes:
        if s["month"] in last12:
            adj.setdefault(s["rto"], 0.0)
            adj[s["rto"]] += s["bev"] - s["trailing_12m_median"]
    rows_sp = copy.deepcopy(rows)
    touched = []
    for r in rows_sp:
        cut = sum(adj.get(x, 0.0) for x in r["rtos"])
        if cut:
            r["last_12_months"] -= cut
            touched.append(r["unit_key"])
    spike_test = {"units_with_spike_months_in_last_12": touched, "states_changed": diff(s0, states(rows_sp, th0))}
    # historical periods for the trend denominator
    periods = {}
    for label, fn in (("last_6_x2", lambda y: 2 * sum(y[-6:])), ("last_24_half", lambda y: sum(y[-24:]) / 2),
                      ("previous_12", lambda y: sum(y[-24:-12]))):
        alt = copy.deepcopy(rows)
        for r in alt:
            r["last_12_months"] = fn(unit_monthly[r["unit_key"]])
        periods[label] = diff(s0, states(alt, th0))
    # small changes in the comparison population: leave one unit out of the population (jackknife)
    jack = {}
    for f in FAMS:
        flips = []
        for r in rows:
            sub = [x for x in rows if x["unit_key"] != r["unit_key"]]
            s_sub = states(sub, th0)
            flips.append(sum(s_sub[u][f]["state"] != s0[u][f]["state"] for u in s_sub))
        jack[f] = {"max_other_units_flipped": max(flips), "mean_flipped": C.rnd(statistics.mean(flips), 3),
                   "leave_outs_causing_any_flip": sum(1 for x in flips if x)}
    # alternative pressure definitions
    alt = {}
    for f in FAMS:
        elig = [(u, v[f]) for u, v in s0.items() if "pressure" in v[f]]
        ratios = sorted(v["evidence"]["demand_to_capacity_central"] for _, v in elig)
        if ratios:
            t1, t2 = C.quantile(ratios, 1 / 3), C.quantile(ratios, 2 / 3)
            cut = elig[0][1]["evidence"]["pressure_cut"]
            alt[f] = {"eligible_units": len(elig), "median_cut": cut,
                      "tertile_cuts": [C.rnd(t1, 4), C.rnd(t2, 4)],
                      "units_in_middle_tertile": sum(1 for x in ratios if t1 < x <= t2),
                      "absolute_cut_0_5_high_pressure": sum(1 for x in ratios if x > 0.5),
                      "quantile_high_pressure": sum(1 for x in ratios if x > cut)}
    borderline = {f: sorted(u for u, v in s0.items() if v[f].get("borderline")) for f in FAMS}
    return {"baseline_thresholds": th0, "baseline_counts": counts(s0), "sweeps": sweeps, "single_charger": one_charger,
            "units_within_20pct_of_min_registrations": near_min, "temporary_spikes": spike_test, "trend_denominator_periods": periods,
            "jackknife_population": jack, "alternative_pressure_definitions": alt, "borderline_units": borderline,
            "chosen_approach": "Keep the relative (quantile) pressure rule of Design doc Table 4 with configurable thresholds, and add a borderline "
                               "flag (stability_margin) that leaves the state unchanged but marks units within 10% of the pressure cut or 0.05 "
                               "of the rising threshold. Tertile bands and an absolute cut were compared: both need a further unsourced cut; "
                               "the quantile rule moves with the comparison population (see jackknife), which the flag makes visible."}


# ---------------------------------------------------------------- spikes
def spike_study(inp, cfg: dict, months: list[str]) -> dict:
    out = {}
    for rule in ("absolute", "relative_to_state"):
        c2 = copy.deepcopy(cfg)
        c2["demand_evidence"]["spike_rule"]["value"] = rule
        sp = forecast.registration_spikes(inp, c2, months)
        out[rule] = {"candidates": len(sp), "possible_bulk": sum(s["possible_bulk"] for s in sp),
                     "possible_bulk_rto_months": sorted(f"{s['rto']} {s['month']}" for s in sp if s["possible_bulk"])}
    sp = forecast.registration_spikes(inp, cfg, months)
    prev = [s for s in sp if s["ratio_to_own_median"] > cfg["demand_evidence"]["spike_ratio"]["value"]]
    out["previous_rule_flags"] = {"n": len(prev),
                                  "in_statewide_surge_months": sum(1 for s in prev if s["relative_ratio"] < cfg["demand_evidence"]["spike_relative_ratio"]["value"]),
                                  "in_month_before_policy_break": sum(1 for s in prev if s["month_before_policy_break"]),
                                  "by_month": dict(sorted(Counter(s["month"] for s in prev).items()))}
    out["classification_counts"] = dict(Counter(s["classification"] for s in sp))
    out["confidence_counts"] = dict(Counter(s["confidence"] for s in sp))
    out["registration_totals_unchanged"] = True
    out["corroboration"] = ("No dealer, fleet-operator or government procurement record linked to an RTO-month was found. The gazetted incentive "
                            "deadlines (S63) are the only independent corroboration: months before them are market-wide pull-forward surges, not bulk.")
    # head-office share outliers at alternative fences
    shares = {}
    allfuel, bev = {}, Counter()
    for r in inp.s26:
        if r["rto_has_rows_in_month"] == "yes" and r["all_fuel_total_published"] not in ("", None):
            allfuel[(r["rto_code"], C.month_key(r["month_end_date"]))] = int(r["all_fuel_total_published"])
    for r in inp.s35:
        bev[(r["rto_code"], C.month_key(r["month_end_date"]))] += int(r["bev_registrations"])
    for rto in {k[0] for k in allfuel}:
        den = sum(allfuel[(rto, m)] for m in months[-12:] if (rto, m) in allfuel)
        if den:
            shares[rto] = sum(bev.get((rto, m), 0) for m in months[-12:] if (rto, m) in allfuel) / den
    v = sorted(shares.values())
    q1, q3 = C.quantile(v, 0.25), C.quantile(v, 0.75)
    out["head_office_fences"] = {str(k): {"fence": C.rnd(q3 + k * (q3 - q1), 4), "flagged": sorted(r for r, s in shares.items() if s > q3 + k * (q3 - q1))}
                                 for k in (1.5, 2.0, 3.0)}
    return out


# ---------------------------------------------------------------- policy breaks
def break_tests(inp, cfg: dict, months: list[str]) -> dict:
    series = {"all_bev": forecast.monthly_series(inp.s35, months=months)[1]}
    for seg in ("two_wheeler", "two_wheeler_hire", "e_auto", "e_rickshaw", "car_private"):
        series[seg] = forecast.monthly_series(inp.s35, classes=set(cfg["segments"][seg]["classes"]), months=months)[1]

    def stats(y: list[float], i: int) -> tuple[float, float] | None:
        pre = y[i - 4 : i - 1]
        post = y[i : i + 3]
        if i < 4 or i + 3 > len(y) or min(pre) <= 0 or min(post) <= 0 or y[i - 1] <= 0:
            return None
        return math.log(statistics.mean(post) / statistics.mean(pre)), y[i - 1] / statistics.mean(pre)

    out = {}
    for b in cfg["demand_evidence"]["policy_breaks"]:
        i = months.index(b["date"])
        res = {}
        for seg, y in series.items():
            st = stats(y, i)
            if st is None:
                res[seg] = "insufficient data"
                continue
            ref = [s for j in range(4, len(y) - 2) if j != i for s in [stats(y, j)] if s]
            shift_pct = sum(1 for s in ref if s[0] <= st[0]) / len(ref)
            spike_pct = sum(1 for s in ref if s[1] <= st[1]) / len(ref)
            verdict = []
            if shift_pct <= 0.05 or shift_pct >= 0.95:
                verdict.append("level shift (3 months after vs 3 before) in the extreme 5% of all months")
            if spike_pct >= 0.95:
                verdict.append("pull-forward spike in the month before the effective date")
            res[seg] = {"log_level_shift": C.rnd(st[0], 3), "level_shift_percentile": C.rnd(shift_pct, 3),
                        "pre_deadline_ratio": C.rnd(st[1], 3), "pre_deadline_percentile": C.rnd(spike_pct, 3),
                        "verdict": "; ".join(verdict) or "no detectable break"}
        out[b["date"]] = {"event": b["event"], "instrument": b.get("instrument"), "tests": res}
    return {"method": "For each gazetted effective month m: log(mean of m..m+2 / mean of m-4..m-2) and the ratio of month m-1 to the "
                      "m-4..m-2 mean, ranked against the same statistics at every other month of the series (2022-01 onward).",
            "breaks": out,
            "use_in_engine": "Reported in demand_evidence and used to label pre-deadline registration surges; the forecast models do not "
                             "take break terms (unchanged)."}


# ---------------------------------------------------------------- lead time
def lead_study(rows: list[dict], end: str, cfg: dict) -> dict:
    lt = cfg["region_states"]["lead_time_months"]
    out = {}
    for lead in (6, 12, 18, 24, 36):
        c = Counter()
        for r in rows:
            for f in FAMS:
                sh = r["shortage"][f]["shortage_month_by_capacity_scenario"]["central"]
                if sh.startswith("already"):
                    c["decide now (already short)"] += 1
                elif sh[:4].isdigit():
                    d = C.month_add(sh, -lead)
                    c["decision date passed" if C.month_diff(d, end) > 0 else "decision date ahead"] += 1
                else:
                    c["no shortage in horizon"] += 1
        out[str(lead)] = dict(sorted(c.items()))
    return {"observed_end": end, "unit_family_decisions_by_lead_months": out,
            "selected": lt["basis_selected"], "programme_evidence": lt["programme_evidence"], "previous_assumption": lt["previous_assumption"]}


def build() -> dict[str, Any]:
    cfg = C.load_config(C.CONFIG_PATH)
    inp = ingest.Inputs(cfg, C.ROOT)
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    gp, _ = gaps.run(inp, sites)
    rq = R.run(inp, sites, fc, gp)
    rows = rq["district_units"]["rows"]
    months = [o["month"] for o in fc["statewide"]["observed"]]
    end = months[-1]
    per_rto = {}
    for r in inp.s35:
        per_rto.setdefault(r["rto_code"], Counter())[C.month_key(r["month_end_date"])] += int(r["bev_registrations"])
    unit_monthly = {r["unit_key"]: [sum(per_rto.get(x, Counter()).get(m, 0) for x in r["rtos"]) for m in months] for r in rows}
    spikes = forecast.registration_spikes(inp, cfg, months)
    return {"title": "S66 timing and region-classification study", "observed_end": end,
            "region_thresholds": threshold_study(rows, cfg, unit_monthly, months, spikes),
            "bulk_fleet_spikes": spike_study(inp, cfg, months),
            "policy_breaks": break_tests(inp, cfg, months),
            "lead_time": lead_study(rows, end, cfg),
            "status": "estimated (design-choice sensitivity); none of the thresholds is an official standard"}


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
