"""Forecast method study (Dec 2026 repair, issues A, D, E): interval calibration, small-series bands
and segment/statewide reconciliation.

    PYTHONPATH=src python -m evinfra.prediction.forecast_method_study            # write; refuse to replace a differing file
    PYTHONPATH=src python -m evinfra.prediction.forecast_method_study --check    # rebuild in memory and compare

Design (fixed before any comparison was run):
  * Selection period: nested rolling origins on the S35 series extended back to 2019-01 with the S46
    statewide history (same VAHAN definition), evaluations with target month <= 2024-06.
  * Final evaluation: the 126 origin/horizon pairs of the previous test F (targets 2024-07 to 2026-09),
    never used to choose a method. Every interval uses only errors whose target month <= its origin.
  * Selection rule: lowest mean log interval score (central 80%) on the selection period.
Writes outputs/forecast/forecast_method_study.json. Uses the engine's own functions throughout.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from collections import defaultdict
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import forecast as F
from evinfra.prediction import ingest

OUT = "outputs/forecast/forecast_method_study.json"
SELECTION_END = "2024-06"
H = 12


def _conformal(values: list[float], level: float) -> float:
    v = sorted(values)
    return v[min(len(v), math.ceil((len(v) + 1) * level)) - 1]


def _bounds(method: str, errs: dict, o: str, h: int, cfg: dict, cache: dict, prod_first: str | None) -> list[float] | None:
    """Log-error bounds (lo, hi) of one method for origin o and horizon h, from errors with target <= o."""
    if method in ("empirical_by_horizon", "conformal_pooled_sqrt_h"):
        pool = {k: e for k, e in errs.items() if C.month_add(*k) <= o and (prod_first is None or k[0] >= prod_first)}
        hist = [e[0] for (o2, h2), e in pool.items() if h2 == h]
        if len(hist) < 6:
            return None
        if method == "empirical_by_horizon":
            return [C.quantile(hist, 0.1), C.quantile(hist, 0.9)]
        s = [e[0] / math.sqrt(h2) for (o2, h2), e in pool.items()]
        m = C.quantile(s, 0.5)
        w = _conformal([abs(x - m) for x in s], 0.8)
        c = C.quantile(hist, 0.5)
        return [c - w * math.sqrt(h), c + w * math.sqrt(h)]
    if method == "online_meta":
        key = ("meta", o)
        if key not in cache:
            mc = json.loads(json.dumps(cfg))
            mc["forecast"]["interval"]["method"]["value"] = "online_meta"
            try:
                cache[key] = F.meta_calibration(errs, o, mc, cache)
            except C.EngineError:
                cache[key] = None
        if cache[key] is None:
            return None
        q = cache[key]["monthly_q"]
        return [q[0] * math.sqrt(h), q[2] * math.sqrt(h)]
    if method == "pooled_sqrt_h":
        key = ("cal", o)
        if key not in cache:
            try:
                cache[key] = F.pooled_calibration(errs, o, cfg, cache)
            except C.EngineError:  # fewer than MIN_POOL errors yet: no interval can be issued
                cache[key] = None
        if cache[key] is None:
            return None
        q = cache[key]["monthly_q"]
        return [q[0] * math.sqrt(h), q[2] * math.sqrt(h)]
    if method.startswith("cand:"):
        q = F.candidate_quantiles(errs, o, method[5:], 0, cache)
        return None if q is None else [q[0] * math.sqrt(h), q[2] * math.sqrt(h)]
    kind, w, p = method.split(":")  # fixed-window / growth-exponent variants: "fixed:<window>:<exponent>"
    w, p = int(w), float(p)
    lo_t = C.month_add(o, -w) if w else None
    s = [e[0] / h2 ** p for (o2, h2), e in errs.items()
         if C.month_add(o2, h2) <= o and (lo_t is None or C.month_add(o2, h2) > lo_t)]
    if len(s) < F.MIN_POOL:
        return None
    return [C.quantile(s, 0.1) * h ** p, C.quantile(s, 0.9) * h ** p]


def _score(method: str, errs: dict, pairs: list, cfg: dict, prod_first: str | None = None) -> list[tuple]:
    cache: dict = {}
    out = []
    for o, h in pairs:
        b = _bounds(method, errs, o, h, cfg, cache, prod_first)
        if b is None:
            continue
        e = errs[(o, h)][0]
        lo, hi = b
        out.append((o, h, lo <= e <= hi, e < lo, e > hi, hi - lo, math.exp(hi) - math.exp(lo),
                    (hi - lo) + (2 / F.IS_ALPHA) * ((lo - e) if e < lo else (e - hi) if e > hi else 0.0)))
    return out


def _summary(r: list[tuple], boot: bool = False) -> dict[str, Any]:
    if not r:
        return {"evaluations": 0}
    n = len(r)
    inside = sum(x[2] for x in r)
    by_h = defaultdict(lambda: [0, 0])
    for x in r:
        by_h[x[1]][0] += x[2]
        by_h[x[1]][1] += 1
    out = {"evaluations": n, "inside": inside, "coverage": C.rnd(inside / n, 4),
           "calibration_error_pp": C.rnd(100 * (inside / n - 0.8), 2),
           "below_p10": sum(x[3] for x in r), "above_p90": sum(x[4] for x in r),
           "mean_log_width": C.rnd(sum(x[5] for x in r) / n, 4),
           "mean_width_ratio_p90_over_p10": C.rnd(sum(math.exp(x[5]) for x in r) / n, 4),
           "mean_log_interval_score": C.rnd(sum(x[7] for x in r) / n, 4),
           "coverage_by_horizon": {str(h): f"{v[0]}/{v[1]}" for h, v in sorted(by_h.items())}}
    if boot:
        out["coverage_95ci_block_bootstrap_over_origins"] = _boot(r)
    return out


def _boot(r: list[tuple], b: int = 2000, seed: int = 20261210) -> list[float]:
    rng = random.Random(seed)
    by = defaultdict(list)
    for x in r:
        by[x[0]].append(x[2])
    orgs = sorted(by)
    vals = []
    for _ in range(b):
        pick = [rng.choice(orgs) for _ in orgs]
        vals.append(sum(sum(by[o]) for o in pick) / sum(len(by[o]) for o in pick))
    vals.sort()
    return [C.rnd(vals[int(0.025 * b)], 4), C.rnd(vals[int(0.975 * b)], 4)]


METHODS = ["empirical_by_horizon", "conformal_pooled_sqrt_h", "pooled_sqrt_h", "online_meta", "cand:stud12", "cand:stud24", "cand:ew12",
           "fixed:24:0.5", "fixed:36:0.5", "fixed:0:0.5", "fixed:0:0.75", "fixed:0:1.0"]
METHOD_NOTES = {
    "empirical_by_horizon": "previous engine method: per-horizon q10/q90 of log errors (>= 6 per horizon)",
    "conformal_pooled_sqrt_h": "previous browser option: per-horizon median, pooled sqrt(h) conformal half-width",
    "pooled_sqrt_h": "round-1 method: pooled sqrt(h)-scaled q10/q90 over the last 24 months of targets",
    "online_meta": "round-2 engine method: at each origin the candidate (w24, stud12, stud24, ew6, ew12, ew24, ew36) with the lowest mean log interval score on resolved evaluations",
    "cand:stud12": "volatility-normalised (studentised) pooled errors, 12-month volatility window, all history",
    "cand:stud24": "same, 24-month volatility window",
    "cand:ew12": "exponentially weighted pooled errors, half-life 12 months",
    "fixed:24:0.5": "pooled sqrt(h), fixed 24-month window", "fixed:36:0.5": "pooled sqrt(h), fixed 36-month window",
    "fixed:0:0.5": "pooled sqrt(h), all history", "fixed:0:0.75": "pooled h^0.75 (growth-uncertainty variant), all history",
    "fixed:0:1.0": "pooled h^1 (trend-uncertainty variant), all history",
}


def _series(inp: Any, cfg: dict, models: dict, months: list[str], classes: set[str] | None) -> dict[str, Any]:
    _, ys = F.monthly_series(inp.s35, classes=classes, months=months)
    origins = C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"])
    sel = F.select(F.rolling_backtest(months, ys, origins, H, models), months, ys, origins)["selected"]
    em, ey = F.extended_series(inp, cfg, months, ys, classes)
    return {"y": ys, "ext_months": em, "ext_y": ey, "selected": sel,
            "errs": F.calibration_errors(months, ys, em, ey, sel, models, H)}


# ---------------------------------------------------------------------- A: intervals
def interval_study(cfg: dict, months: list[str], state: dict, segs: dict, models: dict) -> dict[str, Any]:
    E = state["errs"]
    prod_first = C.month_add(months[0], 2 * F.SEASON - 1)
    sel_pairs = sorted(k for k in E if k[0] < prod_first and C.month_add(*k) <= SELECTION_END)
    prev = F.range_honesty_empirical(months, state["y"], state["selected"], models, cfg)
    final_pairs = sorted(prev["_pairs"])
    selection = {m: _summary(_score(m, E, sel_pairs, cfg)) for m in METHODS}
    # like-for-like: the previous methods cannot issue an interval before 6 errors exist at the horizon
    common = sorted({(x[0], x[1]) for x in _score("empirical_by_horizon", E, sel_pairs, cfg)})
    selection_common = {m: _summary(_score(m, E, common, cfg)) for m in METHODS}
    ranked = sorted(METHODS, key=lambda m: (selection[m]["mean_log_interval_score"], m))
    final = {m: _summary(_score(m, E, final_pairs, cfg, prod_first if m in ("empirical_by_horizon", "conformal_pooled_sqrt_h") else None), boot=True)
             for m in METHODS}
    by_segment = {}
    for k, s in segs.items():
        sp = F.range_honesty_empirical(months, s["y"], s["selected"], models, cfg)["_pairs"]
        by_segment[k] = {"selected_model": s["selected"], "evaluations": len(sp),
                         "empirical_by_horizon": _summary(_score("empirical_by_horizon", s["errs"], sorted(sp), cfg, prod_first)),
                         "pooled_sqrt_h": _summary(_score("pooled_sqrt_h", s["errs"], sorted(sp), cfg)),
                         "online_meta": _summary(_score("online_meta", s["errs"], sorted(sp), cfg))}
    return {
        "design": {"selection_period": f"origins from {C.month_add(state['ext_months'][0], 23)} to {C.month_add(prod_first, -1)} on the extended series (2019-01 on), "
                                       f"targets <= {SELECTION_END}; {len(sel_pairs)} evaluations",
                   "final_evaluation": f"the {len(final_pairs)} origin/horizon pairs of the previous test F (targets 2024-07 to 2026-09)",
                   "selection_rule": "lowest mean log interval score on the selection period (proper scoring rule for the central 80% interval)",
                   "leakage_rule": "each interval uses only errors whose target month is on or before its origin; the calibration window is chosen from those too",
                   "known_selection_effect": "the forecasting model itself (ENS(M2+M5)) was chosen on origins 2024-09 to 2025-09, which overlap the final targets; unchanged from the previous engine"},
        "methods": METHOD_NOTES,
        "selection_period": selection,
        "selection_period_common_pairs": selection_common,
        "selection_ranking": ranked,
        "selected_by_rule": ranked[0],
        "engine_method": cfg["forecast"]["interval"]["method"]["value"],
        "final_evaluation": final,
        "coverage_by_segment_final": by_segment,
        "findings": [
            "The previous method's 45 misses are almost all above P90 (actuals higher than the range): a level shift in March 2026 "
            "(about 20,000 to about 29,000 a month) after every calibration error was observed. Horizons 10-12 of test F all target that period.",
            "Calibrating on all history (2019 on) covers 97-99% of the final evaluations but with P90/P10 ratios of about 4-5; the 2019-2021 "
            "volatility (COVID, FAME-II) is not exchangeable with 2024-2026.",
            "No method chosen without the final data reaches 80% there; coverage and its block-bootstrap interval are reported, not the target.",
        ],
    }


# ---------------------------------------------------------------------- P50 accuracy (nested)
def p50_accuracy(cfg: dict, months: list[str], state: dict, models: dict) -> dict[str, Any]:
    E, y = state["errs"], state["y"]
    idx = {m: i for i, m in enumerate(months)}
    prod_first = C.month_add(months[0], 2 * F.SEASON - 1)
    origins = C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"])
    cache: dict = {}
    acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
    for o in origins:
        n = idx[o] + 1
        point = F.predict(state["selected"], models, y[:n], months[:n], H)
        cal = F.interval_calibration(E, o, cfg, cache)
        for h in range(1, H + 1):
            t = C.month_add(o, h)
            if t not in idx:
                continue
            a = y[idx[t]]
            hist = [e[0] for (o2, h2), e in E.items() if h2 == h and o2 >= prod_first and C.month_add(o2, h2) <= o]
            cands = {"model_point": point[h - 1],
                     "previous_p50_per_horizon_median": point[h - 1] * math.exp(C.quantile(hist, 0.5)) if hist else None,
                     "pooled_p50": point[h - 1] * math.exp(cal["monthly_q"][1] * math.sqrt(h))}
            for k, v in cands.items():
                if v is None:
                    continue
                acc[k][0] += abs(a - v)
                acc[k][1] += a
                acc[k][2] += abs(a - v) / a
                acc[k][3] += 1
    return {"origins": f"{origins[0]} to {origins[-1]}, horizons 1-12, nested (each P50 adjustment uses errors with target <= origin)",
            "results": {k: {"wape": C.rnd(v[0] / v[1], 4), "mape": C.rnd(v[2] / v[3], 4), "n": v[3]} for k, v in acc.items()},
            "decision": "P50 = model point (forecast.interval.p50); see p50_by_series for both periods",
            "note": "The previous engine learned its P50 adjustment from the same 13 origins it is scored on (not nested); "
                    "here both adjustments are nested so the comparison is fair."}


def p50_by_series(cfg: dict, months: list[str], series: dict) -> dict[str, Any]:
    """MAPE of the model point vs the point x exp(pooled q50 x sqrt(h)) adjustment, per series, nested,
    in the selection period and the final backtest period (from the log errors: a / p = exp(e))."""
    prod_first = C.month_add(months[0], 2 * F.SEASON - 1)
    periods = {"selection": (C.month_add(series["_state"]["ext_months"][0], 23), C.month_add(prod_first, -1), SELECTION_END),
               "final": (cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"], months[-1])}
    out = {}
    for k, s in series.items():
        E = s["errs"]
        cache: dict = {}
        row = {}
        for name, (lo, hi, tmax) in periods.items():
            acc = {"model_point": [0.0, 0], "pooled_median_adjusted": [0.0, 0]}
            for (o, h), e in E.items():
                if not (lo <= o <= hi) or C.month_add(o, h) > tmax:
                    continue
                if o not in cache:
                    cache[o] = F.pooled_quantiles(E, o, cfg["forecast"]["interval"]["windows_months"]["value"][0], 0)
                if cache[o] is None:
                    continue
                for label, adj in (("model_point", 0.0), ("pooled_median_adjusted", cache[o][1] * math.sqrt(h))):
                    acc[label][0] += abs(1 - math.exp(adj - e[0]))
                    acc[label][1] += 1
            row[name] = {lab: C.rnd(v[0] / v[1], 4) if v[1] else None for lab, v in acc.items()} | {"n": acc["model_point"][1]}
        out[k] = row
    return out


# ---------------------------------------------------------------------- D: cumulative bands and the small series
def cumulative_bands(cfg: dict, months: list[str], series: dict, models: dict, fc: dict, fc_prev: dict) -> dict[str, Any]:
    prod_first = C.month_add(months[0], 2 * F.SEASON - 1)
    origins = C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"])
    out = {}
    for k, s in series.items():
        E, y = s["errs"], s["y"]
        idx = {m: i for i, m in enumerate(months)}
        cache: dict = {}
        res = {"previous_sum_of_monthly_quantiles": [0, 0, 0.0], "pooled_cumulative": [0, 0, 0.0]}
        for o in origins:
            n = idx[o] + 1
            if C.month_add(o, H) not in idx:
                continue
            point = F.predict(s["selected"], models, y[:n], months[:n], H)
            actual = sum(y[n : n + H])
            lo_p = hi_p = 0.0
            for h in range(1, H + 1):
                hist = [e[0] for (o2, h2), e in E.items() if h2 == h and o2 >= prod_first and C.month_add(o2, h2) <= o]
                if len(hist) < 6:
                    lo_p = None
                    break
                lo_p += point[h - 1] * math.exp(C.quantile(hist, 0.1))
                hi_p += point[h - 1] * math.exp(C.quantile(hist, 0.9))
            cal = F.interval_calibration(E, o, cfg, cache)
            qc = cal["cumulative_q"]
            cp = sum(point)
            for name, lo, hi in (("previous_sum_of_monthly_quantiles", lo_p, hi_p),
                                 ("pooled_cumulative", cp * math.exp(qc[0] * math.sqrt(H)), cp * math.exp(qc[2] * math.sqrt(H)))):
                if lo is None:
                    continue
                r = res[name]
                r[0] += lo <= actual <= hi
                r[1] += 1
                r[2] += hi / max(lo, 1.0)
        new, old = fc["segments"].get(k, fc["statewide"]), fc_prev["segments"].get(k, fc_prev["statewide"])
        cal = new.get("interval_calibration", {})
        hz = cfg["forecast"]["plan_horizons"][-1]
        c50 = new["cumulative_registrations_at_horizon"][hz]["p50"] - new["observed_cumulative_from_2022_01"]
        qc = cal.get("cumulative_q")
        out[k] = {
            "twelve_month_cumulative_coverage": {name: {"inside": v[0], "n": v[1], "mean_p90_over_p10": C.rnd(v[2] / v[1], 3) if v[1] else None}
                                                 for name, v in res.items()},
            "plan_horizons_previous": old["cumulative_registrations_at_horizon"],
            "plan_horizons_current": new["cumulative_registrations_at_horizon"],
            "p90_over_p50_2030_previous": C.rnd(old["cumulative_registrations_at_horizon"][hz]["p90"] / old["cumulative_registrations_at_horizon"][hz]["p50"], 2),
            "p90_over_p50_2030_current": C.rnd(new["cumulative_registrations_at_horizon"][hz]["p90"] / new["cumulative_registrations_at_horizon"][hz]["p50"], 2),
            "sensitivity_p90_2030_if_band_grew_with_sqrt_k": (C.rnd(new["observed_cumulative_from_2022_01"] + c50 * math.exp((qc[2] - qc[1]) * math.sqrt(C.month_diff(months[-1], hz))), 0)
                                                              if qc else None),
        }
    return out


def other_segment_diagnosis(cfg: dict, months: list[str], s: dict, models: dict) -> dict[str, Any]:
    y = s["y"]
    nz = [v for v in y if v > 0]
    mu = sum(nz) / len(nz)
    origins = C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"])

    def sba(yy: list[float], mm: list[str], h: int, a: float = 0.1) -> list[float]:
        """Syntetos-Boylan approximation of Croston's method (alpha 0.1, standard value, not tuned)."""
        z = p = None
        q = 1
        for v in yy:
            if v > 0:
                z, p = (v, q) if z is None else (z + a * (v - z), p + a * (q - p))
                q = 1
            else:
                q += 1
        return [0.0 if z is None else (1 - a / 2) * z / p] * h

    sc = F.score(F.rolling_backtest(months, y, origins, H, {**models, "SBA": sba}))
    peak = sorted(range(len(y)), key=lambda i: -y[i])[:3]
    return {
        "classes": "TRACTOR (COMMERCIAL), AGRICULTURAL TRACTOR, FORK LIFT, ADAPTED VEHICLE (depot family; not in public planning)",
        "registrations_since_2022": sum(y), "last_12_months": sum(y[-12:]), "zero_months": sum(1 for v in y if v == 0), "months": len(y),
        "syntetos_boylan": {"adi": C.rnd(len(y) / len(nz), 3), "cv2_nonzero": C.rnd(sum((v - mu) ** 2 for v in nz) / len(nz) / mu ** 2, 3),
                            "class": "intermittent/lumpy (ADI > 1.32)" if len(y) / len(nz) > 1.32 else "smooth/erratic"},
        "largest_months": {months[i]: y[i] for i in sorted(peak)},
        "selected_model": s["selected"],
        "backtest_mase": {k: v["mean_mase"] for k, v in sc.items()},
        "finding": ("A single three-month pulse (Mar-May 2026, 396 vehicles, 72% of all registrations since 2022) dominates the series. "
                    "The selected model M0 repeats it every spring, and its calibration errors (cumulative log errors near +2.7 for "
                    "origins whose 12 months contain the pulse) widen the band. Croston-SBA, the standard intermittent-demand method, "
                    "does not beat M0 on the engine's backtest (MASE above), so it was not adopted. Whether the pulse recurs cannot be "
                    "determined from one occurrence; the remaining width is a data limitation, not a calibration error."),
    }


# ---------------------------------------------------------------------- E: reconciliation
def reconciliation_study(cfg: dict, months: list[str], series: dict, models: dict, fc: dict, fc_prev: dict) -> dict[str, Any]:
    segs = [k for k in series if k != "_state"]

    def run(use_ext: bool, origins: list[str], tmax: str) -> dict:
        acc = defaultdict(lambda: [0.0, 0.0])
        for o in origins:
            fcs, tr = {}, {}
            for k, s in series.items():
                mm, yy = (s["ext_months"], s["ext_y"]) if use_ext else (months, s["y"])
                n = mm.index(o) + 1
                fcs[k] = F.predict(s["selected"], models, yy[:n], mm[:n], H)
                tr[k] = sum(yy[n - 12 : n]) / 12
            mm, _ = (series["_state"]["ext_months"], None) if use_ext else (months, None)
            idx = {m: i for i, m in enumerate(mm)}
            var = {"_total": tr["_state"] ** 2} | {k: tr[k] ** 2 for k in segs}
            share = {k: tr[k] / max(1e-9, sum(tr[j] for j in segs)) for k in segs}
            for h in range(1, H + 1):
                t = C.month_add(o, h)
                if t > tmax or t not in idx:
                    continue
                base_t, base_b = fcs["_state"][h - 1], {k: fcs[k][h - 1] for k in segs}
                variants = {"none": (base_t, base_b), "bottom_up": (sum(base_b.values()), base_b),
                            "top_down_trailing_shares": (base_t, {k: base_t * share[k] for k in segs}),
                            "wls_structural": F.wls_reconcile(base_t, base_b, var)}
                for name, (tt, bb) in variants.items():
                    ys = series["_state"]["ext_y"] if use_ext else series["_state"]["y"]
                    a = ys[idx[t]]
                    acc[(name, "_state")][0] += abs(a - tt)
                    acc[(name, "_state")][1] += a
                    for k in segs:
                        a = (series[k]["ext_y"] if use_ext else series[k]["y"])[idx[t]]
                        acc[(name, k)][0] += abs(a - bb[k])
                        acc[(name, k)][1] += a
                        acc[(name, "_segments")][0] += abs(a - bb[k])
                        acc[(name, "_segments")][1] += a
        names = ("none", "bottom_up", "top_down_trailing_shares", "wls_structural")
        return {n: {"statewide_wape": C.rnd(acc[(n, "_state")][0] / acc[(n, "_state")][1], 4),
                    "segments_pooled_wape": C.rnd(acc[(n, "_segments")][0] / acc[(n, "_segments")][1], 4),
                    "segment_wape": {k: C.rnd(acc[(n, k)][0] / max(1.0, acc[(n, k)][1]), 4) for k in segs}} for n in names}

    sel = run(True, C.month_range(C.month_add(series["_state"]["ext_months"][0], 23), C.month_add(SELECTION_END, -1)), SELECTION_END)
    fin = run(False, C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"]), months[-1])

    def coh(f: dict) -> dict:
        return {hz: {"statewide_p50": f["statewide"]["cumulative_registrations_at_horizon"][hz]["p50"],
                     "sum_of_segment_p50": sum(s["cumulative_registrations_at_horizon"][hz]["p50"] for s in f["segments"].values()),
                     "difference_pct": C.rnd(100 * (sum(s["cumulative_registrations_at_horizon"][hz]["p50"] for s in f["segments"].values())
                                                   / f["statewide"]["cumulative_registrations_at_horizon"][hz]["p50"] - 1), 2)}
                for hz in cfg["forecast"]["plan_horizons"]}
    return {"selection_period": sel, "final_evaluation": fin,
            "point_forecasts": "monthly model points of each series' selected model (before the P50 adjustment), h = 1-12",
            "coherence_previous_engine": coh(fc_prev), "coherence_current_engine": coh(fc),
            "finding": ("WLS with structural variance is coherent by construction and is best or within 0.3 points of best at both levels "
                        "in both periods; top-down by trailing shares wins on segments in the selection period but doubles the private-car "
                        "error in the final period (shares moved), so it was rejected; bottom-up loses at the statewide level in the final period.")}


def build() -> dict[str, Any]:
    cfg = C.load_config()
    inp = ingest.Inputs(cfg, load_spatial=False)
    models = F.model_functions(cfg)
    months, _ = F.monthly_series(inp.s35)
    series = {"_state": _series(inp, cfg, models, months, None)}
    for k, spec in C.segment_items(cfg):
        series[k] = _series(inp, cfg, models, months, set(spec["classes"]))
    fc = F.run(inp)
    prev_cfg = json.loads(json.dumps(cfg))
    prev_cfg["forecast"]["interval"]["method"]["value"] = "empirical_by_horizon"
    prev_cfg["forecast"]["reconciliation"]["value"] = "none"
    inp.cfg = prev_cfg
    fc_prev = F.run(inp)
    inp.cfg = cfg
    segs = {k: v for k, v in series.items() if k != "_state"}
    return {
        "title": "Forecast method study: interval calibration (A), small-series bands (D), reconciliation (E)",
        "built_by": "PYTHONPATH=src python -m evinfra.prediction.forecast_method_study",
        "data_through": months[-1],
        "engine_configuration": {"interval_method": cfg["forecast"]["interval"]["method"]["value"],
                                 "reconciliation": cfg["forecast"]["reconciliation"]["value"],
                                 "calibration_history_start": cfg["forecast"]["interval"]["calibration_history_start"]["value"]},
        "A_interval_calibration": interval_study(cfg, months, series["_state"], segs, models),
        "test_f_engine": {k: v for k, v in fc["statewide"]["range_honesty"].items()},
        "p50_accuracy": p50_accuracy(cfg, months, series["_state"], models),
        "p50_by_series": p50_by_series(cfg, months, series),
        "D_cumulative_bands": cumulative_bands(cfg, months, series, models, fc, fc_prev),
        "D_other_segment": other_segment_diagnosis(cfg, months, series["other"], models),
        "E_reconciliation": reconciliation_study(cfg, months, series, models, fc, fc_prev),
        "segment_registrations_since_2022": {k: sum(v["y"]) for k, v in segs.items()},
        "limitations": [
            "126 final evaluations come from 16 overlapping origins; the block bootstrap over origins gives about +/-15 points of coverage uncertainty.",
            "Beyond 12 months nothing is validated: bands and the P50 adjustment are held at their 12-month values (scenario); "
            "the sqrt(k) growth alternative is reported as a sensitivity only.",
            "The selection period (2020-12 to 2024-06 targets) was more volatile than the final one; a method that suits it is not guaranteed to suit 2026.",
        ],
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
