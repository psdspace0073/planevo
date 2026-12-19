"""Stage 2: backtested battery-EV registration forecast.

Input: S35 (VAHAN dashboard exports, battery-EV = ELECTRIC(BOV) + PURE EV, by RTO x class x
month, Jan 2022 - Sep 2026; complete for all 68 offices). S35 is used instead of S26 because
it has no unpublished RTO-months and carries the vehicle class needed for segment demand.

Models (each refitted at every origin on data up to the origin only):
  M0 seasonal naive ("repeat last year")
  M1 seasonal naive x trailing-12-month year-on-year growth
  M2 damped-trend Holt-Winters, additive seasonality, on log y (grid search on training SSE)
  M3 OLS on log y: linear trend + month-of-year dummies; beyond the 12 validated months its growth
     continues as a constant yearly increment instead of compounding (forecast.long_horizon_trend)
  M4 logistic S-curve on cumulative registrations x monthly seasonal factors (challenger)
  M5 straight-line trend on levels (Design doc test A baseline)
Selection: lowest mean MASE (seasonal-naive scale) over 13 rolling origins x horizons 1-12;
the mean of the top two models is used only if it beats both. Intervals: empirical
quantiles of log forecast errors per horizon (split-conformal style); validated to 12 months,
longer horizons are scenarios.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Callable
from typing import Any

from evinfra.prediction import common as C

MODEL_NAMES = {
    "M0": "seasonal naive (repeat last year)",
    "M1": "seasonal naive x trailing YoY growth",
    "M2": "damped Holt-Winters (additive seasonality) on log y",
    "M3": "OLS log-linear trend + month dummies",
    "M4": "logistic S-curve on cumulative x seasonal factors",
    "M5": "straight-line trend (levels)",
}
SEASON = 12


# ---------------------------------------------------------------------- linear algebra
def solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            raise C.EngineError("singular normal equations")
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                if f:
                    for k in range(col, n + 1):
                        m[r][k] -= f * m[col][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def ols(x: list[list[float]], y: list[float]) -> list[float]:
    p = len(x[0])
    xtx = [[sum(r[i] * r[j] for r in x) for j in range(p)] for i in range(p)]
    xty = [sum(r[i] * yy for r, yy in zip(x, y)) for i in range(p)]
    return solve(xtx, xty)


# ---------------------------------------------------------------------- models
def m0_seasonal_naive(y: list[float], months: list[str], h: int) -> list[float]:
    n = len(y)
    return [y[n - SEASON + ((k - 1) % SEASON)] for k in range(1, h + 1)]


def m1_naive_growth(y: list[float], months: list[str], h: int) -> list[float]:
    if len(y) < 2 * SEASON or sum(y[-2 * SEASON : -SEASON]) <= 0:
        return m0_seasonal_naive(y, months, h)
    g = sum(y[-SEASON:]) / sum(y[-2 * SEASON : -SEASON])
    base = m0_seasonal_naive(y, months, h)
    return [b * g ** math.ceil(k / SEASON) for k, b in zip(range(1, h + 1), base)]


def _hw_run(x: list[float], alpha: float, beta: float, phi: float, gamma: float):
    m = SEASON
    level = sum(x[:m]) / m
    trend = (sum(x[m : 2 * m]) / m - level) / m
    season = [x[j] - level for j in range(m)]
    sse = 0.0
    for t in range(len(x)):
        s_prev = season[t % m]
        fcast = level + phi * trend + s_prev
        if t >= m:
            sse += (x[t] - fcast) ** 2
        new_level = alpha * (x[t] - s_prev) + (1 - alpha) * (level + phi * trend)
        trend = beta * (new_level - level) + (1 - beta) * phi * trend
        season[t % m] = gamma * (x[t] - level - phi * trend) + (1 - gamma) * s_prev
        level = new_level
    return sse, level, trend, season


def m2_damped_hw(y: list[float], months: list[str], h: int, grid: dict | None = None) -> list[float]:
    grid = grid or {"alpha": [0.2, 0.5], "beta": [0.05, 0.1], "phi": [0.9, 0.98], "gamma": [0.1, 0.3]}
    x = [math.log(max(v, 1.0)) for v in y]
    best = None
    for a in grid["alpha"]:
        for b in grid["beta"]:
            for p in grid["phi"]:
                for g in grid["gamma"]:
                    sse, lv, tr, se = _hw_run(x, a, b, p, g)
                    key = (sse, a, b, p, g)
                    if best is None or key < best[0]:
                        best = (key, lv, tr, se)
    _, lv, tr, se = best
    _, a, b, p, g = best[0]
    out = []
    n = len(x)
    damp = 0.0
    for k in range(1, h + 1):
        damp += p**k
        out.append(math.exp(lv + damp * tr + se[(n + k - 1) % SEASON]))
    return out


def _month_dummies(month: str) -> list[float]:
    mo = int(month[5:7])
    return [1.0 if mo == j else 0.0 for j in range(2, 13)]


def m3_loglinear(y: list[float], months: list[str], h: int, linear_after: int | None = None) -> list[float]:
    """linear_after = H (a multiple of 12): months 1..H are the fitted exponential; each later month is the same
    calendar month a year earlier plus the increment fitted for the last exponential year. A falling trend is left alone."""
    x = [[1.0, float(t)] + _month_dummies(m) for t, m in enumerate(months)]
    beta = ols(x, [math.log(max(v, 1.0)) for v in y])
    out = []
    for k in range(1, h + 1):
        t = len(y) - 1 + k
        m = C.month_add(months[-1], k)
        row = [1.0, float(t)] + _month_dummies(m)
        out.append(math.exp(sum(bb * xx for bb, xx in zip(beta, row))))
    if linear_after and beta[1] > 0:
        for k in range(linear_after, h):  # 0-based; increment = last exponential year x (1 - exp(-12 b))
            base = out[linear_after - SEASON + k % SEASON]
            out[k] = out[k - SEASON] + base * (1 - math.exp(-SEASON * beta[1]))
    return out


def seasonal_factors(y: list[float], months: list[str]) -> dict[int, float]:
    """Ratio to a centred 12-month moving average, averaged by month and normalised to mean 1."""
    ratios = defaultdict(list)
    for t in range(6, len(y) - 6):
        ma = (0.5 * y[t - 6] + sum(y[t - 5 : t + 6]) + 0.5 * y[t + 6]) / 12
        if ma > 0:
            ratios[int(months[t][5:7])].append(y[t] / ma)
    sf = {m: (sum(v) / len(v) if v else 1.0) for m, v in ((m, ratios.get(m, [])) for m in range(1, 13))}
    sf = {m: max(v, 0.05) for m, v in sf.items()}  # sparse series: never divide by a zero factor
    mean = sum(sf.values()) / 12
    return {m: v / mean for m, v in sf.items()}


def m4_logistic(y: list[float], months: list[str], h: int, multiples: list[float] | None = None) -> list[float]:
    multiples = multiples or [1.5, 2, 3, 5, 8, 12]
    sf = seasonal_factors(y, months)
    adj = [v / sf[int(m[5:7])] for v, m in zip(y, months)]
    cum = []
    total = 0.0
    for v in adj:
        total += v
        cum.append(max(total, 1e-6))
    if cum[-1] < 1:
        return m5_linear(y, months, h)
    best = None
    for mult in multiples:
        k_cap = mult * cum[-1]
        z = [math.log(k_cap / c - 1) for c in cum]
        coef = ols([[1.0, float(t)] for t in range(len(cum))], z)
        r = -coef[1]
        if r <= 0:
            continue
        t0 = coef[0] / r
        fit = [k_cap / (1 + math.exp(-r * (t - t0))) for t in range(len(cum))]
        sse = sum((a - b) ** 2 for a, b in zip(cum, fit))
        if best is None or (sse, mult) < best[0]:
            best = ((sse, mult), k_cap, r, t0)
    if best is None:
        return m5_linear(y, months, h)
    _, k_cap, r, t0 = best
    n = len(cum)

    def cfun(t: float) -> float:
        return k_cap / (1 + math.exp(-r * (t - t0)))

    # Anchor the curve to the last observed cumulative value so the level is continuous.
    shift = cum[-1] - cfun(n - 1)
    out = []
    for k in range(1, h + 1):
        inc = (cfun(n - 1 + k) + shift) - (cfun(n - 2 + k) + shift)
        m = C.month_add(months[-1], k)
        out.append(max(0.0, inc) * sf[int(m[5:7])])
    return out


def m5_linear(y: list[float], months: list[str], h: int) -> list[float]:
    coef = ols([[1.0, float(t)] for t in range(len(y))], y)
    return [max(0.0, coef[0] + coef[1] * (len(y) - 1 + k)) for k in range(1, h + 1)]


def model_functions(cfg: dict) -> dict[str, Callable]:
    grid = cfg["forecast"]["ets_grid"]
    mult = cfg["forecast"]["logistic_grid"]["saturation_multiple"]
    trend = cfg["forecast"]["long_horizon_trend"]
    if trend["value"] not in trend["options"]:
        raise C.EngineError(f"forecast.long_horizon_trend {trend['value']!r} not in {trend['options']}")
    linear_after = cfg["forecast"]["horizons"] if trend["value"] == "linear_after_validated" else None
    return {
        "M0": m0_seasonal_naive,
        "M1": m1_naive_growth,
        "M2": lambda y, m, h: m2_damped_hw(y, m, h, grid),
        "M3": lambda y, m, h: m3_loglinear(y, m, h, linear_after),
        "M4": lambda y, m, h: m4_logistic(y, m, h, mult),
        "M5": m5_linear,
    }


# ---------------------------------------------------------------------- series
def monthly_series(s35: list[dict], classes: set[str] | None = None, rtos: set[str] | None = None,
                   months: list[str] | None = None) -> tuple[list[str], list[float]]:
    agg = Counter()
    for r in s35:
        if classes is not None and r["vehicle_class"] not in classes:
            continue
        if rtos is not None and r["rto_code"] not in rtos:
            continue
        agg[C.month_key(r["month_end_date"])] += int(r["bev_registrations"])
    if months is None:
        all_months = sorted({C.month_key(r["month_end_date"]) for r in s35})
        months = C.month_range(all_months[0], all_months[-1])
    # S35 holds non-zero cells only; an absent cell is a published zero (see ingest audit).
    return months, [float(agg.get(m, 0)) for m in months]


def mase_scale(y: list[float]) -> float:
    diffs = [abs(y[t] - y[t - SEASON]) for t in range(SEASON, len(y))]
    s = sum(diffs) / len(diffs) if diffs else 0.0
    return s if s > 0 else 1.0


# ---------------------------------------------------------------------- backtest
def rolling_backtest(months: list[str], y: list[float], origins: list[str], horizons: int,
                     models: dict[str, Callable]) -> list[dict]:
    """One row per (model, origin, horizon). Training data never extends past the origin."""
    idx = {m: i for i, m in enumerate(months)}
    rows = []
    for o in origins:
        n = idx[o] + 1
        y_tr, m_tr = y[:n], months[:n]
        scale = mase_scale(y_tr)
        for name, fn in models.items():
            fc = fn(y_tr, m_tr, horizons)
            for h in range(1, horizons + 1):
                target = C.month_add(o, h)
                if target not in idx:
                    continue
                actual = y[idx[target]]
                pred = fc[h - 1]
                rows.append({
                    "model": name, "origin": o, "horizon": h, "target_month": target,
                    "actual": actual, "forecast": C.rnd(pred, 2),
                    "abs_error": C.rnd(abs(actual - pred), 2),
                    "scaled_abs_error": C.rnd(abs(actual - pred) / scale, 5),
                    "log_error": C.rnd(math.log(max(actual, 1.0) / max(pred, 1.0)), 6),
                    "train_last_month": m_tr[-1],
                })
    return rows


def score(rows: list[dict]) -> dict[str, dict]:
    by = defaultdict(list)
    for r in rows:
        by[r["model"]].append(r)
    out = {}
    for name, rs in by.items():
        mase = sum(r["scaled_abs_error"] for r in rs) / len(rs)
        wape = sum(r["abs_error"] for r in rs) / max(1e-9, sum(abs(r["actual"]) for r in rs))
        by_h = defaultdict(list)
        for r in rs:
            by_h[r["horizon"]].append(r["scaled_abs_error"])
        out[name] = {
            "mean_mase": C.rnd(mase, 4),
            "wape": C.rnd(wape, 4),
            "folds": len({r["origin"] for r in rs}),
            "evaluations": len(rs),
            "mase_by_horizon": {str(h): C.rnd(sum(v) / len(v), 4) for h, v in sorted(by_h.items())},
        }
    return out


def ensemble_rows(rows: list[dict], a: str, b: str, y_by_month: dict[str, float], scales: dict[str, float]) -> list[dict]:
    pa = {(r["origin"], r["horizon"]): r for r in rows if r["model"] == a}
    out = []
    for r in rows:
        if r["model"] != b:
            continue
        key = (r["origin"], r["horizon"])
        pred = (r["forecast"] + pa[key]["forecast"]) / 2
        actual = r["actual"]
        out.append({**r, "model": f"ENS({a}+{b})", "forecast": C.rnd(pred, 2),
                    "abs_error": C.rnd(abs(actual - pred), 2),
                    "scaled_abs_error": C.rnd(abs(actual - pred) / scales[r["origin"]], 5),
                    "log_error": C.rnd(math.log(max(actual, 1.0) / max(pred, 1.0)), 6)})
    return out


def select(rows: list[dict], months: list[str], y: list[float], origins: list[str]) -> dict[str, Any]:
    scores = score(rows)
    ranked = sorted(scores, key=lambda k: (scores[k]["mean_mase"], k))
    a, b = ranked[0], ranked[1]
    idx = {m: i for i, m in enumerate(months)}
    scales = {o: mase_scale(y[: idx[o] + 1]) for o in origins}
    ens = ensemble_rows(rows, a, b, dict(zip(months, y)), scales)
    ens_score = score(ens)[f"ENS({a}+{b})"]
    use_ens = ens_score["mean_mase"] < scores[a]["mean_mase"] and ens_score["mean_mase"] < scores[b]["mean_mase"]
    selected = f"ENS({a}+{b})" if use_ens else a
    return {
        "scores": scores,
        "ranking": ranked,
        "ensemble_candidate": {"models": [a, b], "score": ens_score, "used": use_ens},
        "selected": selected,
        "selected_rows": ens if use_ens else [r for r in rows if r["model"] == a],
        "beats_seasonal_naive": (ens_score if use_ens else scores[a])["mean_mase"] < scores["M0"]["mean_mase"],
        "mase_below_1": (ens_score if use_ens else scores[a])["mean_mase"] < 1.0,
    }


def predict(selected: str, models: dict[str, Callable], y: list[float], months: list[str], h: int) -> list[float]:
    if selected.startswith("ENS("):
        a, b = selected[4:-1].split("+")
        fa, fb = models[a](y, months, h), models[b](y, months, h)
        return [(p + q) / 2 for p, q in zip(fa, fb)]
    return models[selected](y, months, h)


def error_quantiles(rows: list[dict], horizons: int, qs: list[float]) -> dict[int, dict[str, float]]:
    out = {}
    for h in range(1, horizons + 1):
        errs = [r["log_error"] for r in rows if r["horizon"] == h]
        out[h] = {f"q{int(q * 100)}": C.quantile(errs, q) for q in qs} | {"n": len(errs)}
    return out


def band(point: float, h: int, eq: dict[int, dict], horizons: int) -> dict[str, float]:
    """P10/P50/P90 from horizon log-error quantiles; beyond the validated horizon the h=12
    spread is widened by sqrt(h/12) (scenario, not validated)."""
    base_h = min(h, horizons)
    q = eq[base_h]
    widen = math.sqrt(h / horizons) if h > horizons else 1.0
    mid = q["q50"]
    return {
        "p10": point * math.exp(mid + (q["q10"] - mid) * widen),
        "p50": point * math.exp(mid),
        "p90": point * math.exp(mid + (q["q90"] - mid) * widen),
    }


def range_honesty(months: list[str], y: list[float], selected: str, models: dict[str, Callable],
                  cfg: dict, errs: dict | None = None) -> dict[str, Any]:
    """Test F for the configured interval method on the fixed evaluation set of the previous method
    (same origin/horizon pairs), with the previous method's result kept for comparison."""
    prev = range_honesty_empirical(months, y, selected, models, cfg)
    method = interval_cfg(cfg)["method"]["value"]
    if method == "empirical_by_horizon":
        return {k: v for k, v in prev.items() if not k.startswith("_")} | {"method": "empirical_by_horizon"}
    idx = {m: i for i, m in enumerate(months)}
    cache: dict = {}
    cals: dict = {}
    inside = total = 0
    by_h = defaultdict(lambda: [0, 0])
    lo_miss = hi_miss = 0
    width = 0.0
    for o, h in prev["_pairs"]:
        if o not in cals:
            cals[o] = interval_calibration(errs, o, cfg, cache)
        q, r = cals[o]["monthly_q"], hpow(h, cals[o].get("horizon_exponent", 0.5))
        pred = max(prev["_preds"][(o, h)], 1.0)
        lo, hi = pred * math.exp(q[0] * r), pred * math.exp(q[2] * r)
        a = y[idx[C.month_add(o, h)]]
        ok = lo <= a <= hi
        inside += ok
        total += 1
        lo_miss += a < lo
        hi_miss += a > hi
        width += (hi - lo) / a
        by_h[h][0] += ok
        by_h[h][1] += 1
    cov = inside / total
    return {
        "test": prev["test"],
        "method": method,
        "evaluations": total,
        "inside": inside,
        "coverage": C.rnd(cov, 4),
        "below_p10": lo_miss,
        "above_p90": hi_miss,
        "mean_relative_width": C.rnd(width / total, 4),
        "coverage_by_horizon": {str(k): {"inside": v[0], "n": v[1]} for k, v in sorted(by_h.items())},
        "windows_chosen_by_origin": {o: c["window"] for o, c in sorted(cals.items())},
        "pass_rule": prev["pass_rule"],
        "passed": 0.70 <= cov <= 0.90,
        "previous_method": {k: prev[k] for k in ("evaluations", "inside", "coverage", "coverage_by_horizon", "passed")}
                           | {"method": "empirical_by_horizon"},
        "note": ("Same 126 origin/horizon pairs as the previous method. Each interval uses only errors whose target month "
                 "is on or before its origin (the window is also chosen from those). The 80% target is not met: misses "
                 "concentrate at horizons 10-12, whose targets fall in the 2026 step-up that no earlier error anticipated."),
    }


def range_honesty_empirical(months: list[str], y: list[float], selected: str, models: dict[str, Callable],
                            cfg: dict) -> dict[str, Any]:
    """Design doc test F: do ~80% of outcomes fall inside the stated P10-P90 range?

    Calibration origins start once 24 months of training exist. For each evaluation origin o
    and horizon h, quantiles are built only from earlier (origin, h) errors whose target month
    is on or before o, so no outcome after the origin informs its own interval.
    """
    horizons = cfg["forecast"]["horizons"]
    first = C.month_add(months[0], 2 * SEASON - 1)
    last_eval = cfg["forecast"]["origins"]["last"]
    origins = C.month_range(first, last_eval)
    idx = {m: i for i, m in enumerate(months)}
    errs: dict[tuple[str, int], float] = {}
    preds: dict[tuple[str, int], float] = {}
    for o in origins:
        n = idx[o] + 1
        fc = predict(selected, models, y[:n], months[:n], horizons)
        for h in range(1, horizons + 1):
            t = C.month_add(o, h)
            if t in idx:
                preds[(o, h)] = fc[h - 1]
                errs[(o, h)] = math.log(max(y[idx[t]], 1.0) / max(fc[h - 1], 1.0))
    inside = 0
    total = 0
    by_h = defaultdict(lambda: [0, 0])
    min_n = 6
    pairs = []
    for (o, h), pred in preds.items():
        hist = [e for (o2, h2), e in errs.items() if h2 == h and C.month_add(o2, h2) <= o]
        if len(hist) < min_n:
            continue
        pairs.append((o, h))
        lo = pred * math.exp(C.quantile(hist, 0.1))
        hi = pred * math.exp(C.quantile(hist, 0.9))
        actual = y[idx[C.month_add(o, h)]]
        ok = lo <= actual <= hi
        inside += ok
        total += 1
        by_h[h][0] += ok
        by_h[h][1] += 1
    return {
        "test": "Design doc Table 10 test F (range honesty): about 80% of outcomes should fall inside stated 80% (P10-P90) ranges",
        "evaluations": total,
        "inside": inside,
        "coverage": C.rnd(inside / total, 4) if total else None,
        "coverage_by_horizon": {str(h): {"inside": v[0], "n": v[1]} for h, v in sorted(by_h.items())},
        "min_history_errors": min_n,
        "pass_rule": "coverage between 0.70 and 0.90",
        "passed": (0.70 <= inside / total <= 0.90) if total else None,
        "note": "Few long-horizon evaluations exist because each needs >= 6 earlier errors whose targets precede the origin.",
        "_pairs": pairs,
        "_preds": preds,
    }


# ---------------------------------------------------------------------- pooled sqrt(h) intervals (A8, Dec 2026 redesign)
# Selected in outputs/forecast/forecast_method_study.json on a selection period (2019-2024 history,
# targets <= 2024-06) that shares no target month with test F; see reports/FORECAST_MODEL_REPAIR_REPORT.md.
MIN_POOL = 12
IS_ALPHA = 0.2  # central 80% interval


def interval_cfg(cfg: dict) -> dict:
    return cfg["forecast"]["interval"]


def extended_series(inp: Any, cfg: dict, months: list[str], y: list[float],
                    classes: set[str] | None = None) -> tuple[list[str], list[float]]:
    """S46 pre-2022 statewide history (S29, same VAHAN BOV + Pure EV definition) prepended to the
    S35 series from forecast.interval.calibration_history_start. Used only for calibration errors."""
    start = interval_cfg(cfg)["calibration_history_start"]["value"]
    if start >= months[0]:
        return months, y
    if not inp.pre2022_state:
        raise C.EngineError("pooled intervals need the S46 pre-2022 statewide history (inputs.S46_pre2022_state)")
    pre = Counter()
    for r in inp.pre2022_state:
        if classes is None or r["vehicle_class"] in classes:
            pre[r["month_end_date"][:7]] += float(r["bev_registrations"] or 0)
    em = C.month_range(start, C.month_add(months[0], -1))
    return em + months, [pre.get(m, 0.0) for m in em] + list(y)


def calibration_errors(months: list[str], y: list[float], ext_months: list[str], ext_y: list[float],
                       selected: str, models: dict, horizons: int) -> dict[tuple[str, int], tuple[float, float]]:
    """Nested (origin, h) -> (monthly log error, cumulative log error over months 1..h) of the selected model.

    Each origin contributes from one series only: origins before the production backtest start
    (first S35 month + 23) are fitted on the extended history, later ones on the S35 series.
    """
    first_prod = C.month_add(months[0], 2 * SEASON - 1)
    spans = [(months, y, first_prod, C.month_add(months[-1], -1))]
    if ext_months[0] < months[0]:
        spans.insert(0, (ext_months, ext_y, C.month_add(ext_months[0], 2 * SEASON - 1), C.month_add(first_prod, -1)))
    out = {}
    for sm, sy, lo, hi in spans:
        idx = {m: i for i, m in enumerate(sm)}
        for o in C.month_range(lo, hi):
            n = idx[o] + 1
            fc = predict(selected, models, sy[:n], sm[:n], horizons)
            ca = cp = 0.0
            for h in range(1, horizons + 1):
                t = C.month_add(o, h)
                if t not in idx:
                    break
                a = sy[idx[t]]
                ca += a
                cp += fc[h - 1]
                out[(o, h)] = (math.log(max(a, 1.0) / max(fc[h - 1], 1.0)), math.log(max(ca, 1.0) / max(cp, 1.0)))
    return out


def hpow(h: float, p: float) -> float:
    """h ** p, with exactly math.sqrt for the validated p = 0.5 (keeps the sqrt(h) methods bit-identical)."""
    return math.sqrt(h) if p == 0.5 else h ** p


def pooled_quantiles(errs: dict, o: str, window: int, which: int = 0, p: float = 0.5,
                     levels: tuple[float, float, float] = (0.1, 0.5, 0.9)) -> list[float] | None:
    """Quantiles (default q10/q50/q90) of e / h^p (default sqrt(h)) over errors whose target month is in
    (o - window, o]; window 0 = all."""
    lo_t = C.month_add(o, -window) if window else None
    s = []
    for (o2, h), e in errs.items():
        t = C.month_add(o2, h)
        if t <= o and (lo_t is None or t > lo_t):
            s.append(e[which] / hpow(h, p))
    if len(s) < MIN_POOL:
        return None
    return [C.quantile(s, q) for q in levels]


def log_interval_score(q: list[float], h: int, e: float) -> float:
    """Interval score (Gneiting and Raftery 2007) of the central 80% interval on the log scale,
    from the error e = log(actual / point): proper, scale-free, rewards calibration and sharpness."""
    lo, hi = q[0] * math.sqrt(h), q[2] * math.sqrt(h)
    return (hi - lo) + (2 / IS_ALPHA) * ((lo - e) if e < lo else (e - hi) if e > hi else 0.0)


def choose_window(errs: dict, o: str, windows: list[int], cache: dict | None = None) -> dict[str, Any]:
    """Calibration window chosen online: lowest mean log interval score over the evaluations already
    resolved at o (targets <= o), compared on evaluations every window can issue; all history (0)
    until 12 such evaluations exist."""
    cache = {} if cache is None else cache
    scores = {w: [] for w in windows}
    for (o2, h), e in errs.items():
        if C.month_add(o2, h) > o:
            continue
        qs = {}
        for w in windows:
            if (o2, w) not in cache:
                cache[(o2, w)] = pooled_quantiles(errs, o2, w)
            qs[w] = cache[(o2, w)]
        if any(v is None for v in qs.values()):
            continue
        for w in windows:
            scores[w].append(log_interval_score(qs[w], h, e[0]))
    n = len(scores[windows[0]])
    if n < MIN_POOL:
        return {"window": 0, "evaluations": n, "mean_score": None}
    mean = {w: sum(v) / n for w, v in scores.items()}
    best = min(windows, key=lambda w: (mean[w], windows.index(w)))
    return {"window": best, "evaluations": n, "mean_score": {str(w): C.rnd(v, 4) for w, v in mean.items()}}


def _sigma(errs: dict, o: str, win: int, cache: dict) -> float | None:
    """RMS of the selected model's 1-step log errors with targets in (o - win, o]: its volatility at o."""
    key = ("sigma", o, win)
    if key not in cache:
        lo = C.month_add(o, -win)
        v = [e[0] ** 2 for (o2, h), e in errs.items() if h == 1 and lo < C.month_add(o2, 1) <= o]
        cache[key] = math.sqrt(sum(v) / len(v)) if len(v) >= 6 else None
    return cache[key]


def _wquantile(vals: list[float], ws: list[float], q: float) -> float:
    pairs = sorted(zip(vals, ws))
    tot, c = sum(ws), 0.0
    for v, w in pairs:
        c += w
        if c >= q * tot:
            return v
    return pairs[-1][0]


def candidate_quantiles(errs: dict, o: str, cand: str, which: int, cache: dict) -> list[float] | None:
    """q10/q50/q90 multipliers of sqrt(h) for one interval candidate at origin o (errors with target <= o only).

    wN: pooled e/sqrt(h) over the last N months of targets. studN: e / (sigma_o' sqrt(h)), each error divided by the
    model's 1-step volatility at its own origin (window N), pooled over all history, rescaled by the volatility at o
    (studentised / normalised conformal). ewN: all history, weights halving every N months of target age."""
    key = ("cand", cand, o, which)
    if key in cache:
        return cache[key]
    kind, n = cand.rstrip("0123456789"), int(cand.lstrip("abcdefghijklmnopqrstuvwxyz"))
    out = None
    if kind == "w":
        out = pooled_quantiles(errs, o, n, which)
    elif kind == "stud":
        s_o = _sigma(errs, o, n, cache)
        if s_o:
            z = []
            for (o2, h), e in errs.items():
                if C.month_add(o2, h) <= o:
                    s2 = _sigma(errs, o2, n, cache)
                    if s2:
                        z.append(e[which] / (s2 * math.sqrt(h)))
            if len(z) >= MIN_POOL:
                out = [C.quantile(z, q) * s_o for q in (0.1, 0.5, 0.9)]
    elif kind == "ew":
        vals, ws = [], []
        for (o2, h), e in errs.items():
            t = C.month_add(o2, h)
            if t <= o:
                vals.append(e[which] / math.sqrt(h))
                ws.append(0.5 ** (C.month_diff(t, o) / n))
        if len(vals) >= MIN_POOL:
            out = [_wquantile(vals, ws, q) for q in (0.1, 0.5, 0.9)]
    else:
        raise C.EngineError(f"unknown interval candidate {cand!r}")
    cache[key] = out
    return out


def meta_calibration(errs: dict, o: str, cfg: dict, cache: dict | None = None) -> dict[str, Any]:
    """online_meta: at origin o, the candidate with the lowest mean log interval score on the evaluations already
    resolved (target <= o) that every candidate can issue; the default candidate until min_resolved exist.
    Rule fixed before its final-set evaluation (reports/MODEL_REPAIR_REPORT_ROUND2_2026-12-10.md)."""
    cache = {} if cache is None else cache
    ic = interval_cfg(cfg)["meta"]
    cands, default, need = ic["candidates"], ic["default"], ic["min_resolved"]
    scores = {c: [] for c in cands}
    for (o2, h), e in errs.items():
        if C.month_add(o2, h) > o:
            continue
        qs = {c: candidate_quantiles(errs, o2, c, 0, cache) for c in cands}
        if any(v is None for v in qs.values()):
            continue
        for c in cands:
            scores[c].append(log_interval_score(qs[c], h, e[0]))
    n = len(scores[cands[0]])
    mean = {c: sum(v) / n for c, v in scores.items()} if n else {}
    chosen = min(cands, key=lambda c: (mean[c], cands.index(c))) if n >= need else default
    qm, qc = candidate_quantiles(errs, o, chosen, 0, cache), candidate_quantiles(errs, o, chosen, 1, cache)
    if qm is None or qc is None:
        chosen = default
        qm, qc = candidate_quantiles(errs, o, chosen, 0, cache), candidate_quantiles(errs, o, chosen, 1, cache)
    if qm is None or qc is None:
        raise C.EngineError(f"interval calibration: fewer than {MIN_POOL} calibration errors before {o}")
    return {"window": chosen, "candidate": chosen, "evaluations": n,
            "mean_score": {c: C.rnd(v, 4) for c, v in mean.items()} if n >= need else None,
            "monthly_q": qm, "cumulative_q": qc, "pool_size": sum(1 for (o2, h) in errs if C.month_add(o2, h) <= o)}


def interval_calibration(errs: dict, o: str, cfg: dict, cache: dict | None = None) -> dict[str, Any]:
    method = interval_cfg(cfg)["method"]["value"]
    if method == "online_meta":
        return meta_calibration(errs, o, cfg, cache)
    if method == "pooled_level":
        return level_calibration(errs, o, cfg)
    return pooled_calibration(errs, o, cfg, cache)


def level_calibration(errs: dict, o: str, cfg: dict) -> dict[str, Any]:
    """pooled_level (experimental, Dec 2026 interval study): q_L / q50 / q_(1-L) of e / h^p over a fixed window.
    Bands are P50 x exp(q h^p); wider than online_meta (see forecast.interval.pooled_level)."""
    pc = interval_cfg(cfg)["pooled_level"]
    lv, p, w = pc["tail_level"]["value"], pc["horizon_exponent"]["value"], pc["window_months"]["value"]
    levels = (lv, 0.5, 1 - lv)
    qm = pooled_quantiles(errs, o, w, 0, p, levels)
    qc = pooled_quantiles(errs, o, w, 1, p, levels)
    if qm is None or qc is None:
        raise C.EngineError(f"pooled_level intervals: fewer than {MIN_POOL} calibration errors before {o}")
    return {"window": w, "evaluations": None, "mean_score": None, "horizon_exponent": p, "monthly_q": qm, "cumulative_q": qc,
            "pool_size": sum(1 for (o2, h) in errs if C.month_add(o2, h) <= o)}


def pooled_calibration(errs: dict, o: str, cfg: dict, cache: dict | None = None) -> dict[str, Any]:
    windows = interval_cfg(cfg)["windows_months"]["value"]
    pick = choose_window(errs, o, windows, cache)
    qm = pooled_quantiles(errs, o, pick["window"], 0)
    qc = pooled_quantiles(errs, o, pick["window"], 1)
    if qm is None or qc is None:
        raise C.EngineError(f"pooled intervals: fewer than {MIN_POOL} calibration errors before {o}")
    return {**pick, "monthly_q": qm, "cumulative_q": qc, "pool_size": sum(1 for (o2, h) in errs if C.month_add(o2, h) <= o)}


def wls_reconcile(total: float, parts: dict[str, float], var: dict[str, float]) -> tuple[float, dict[str, float]]:
    """One-level WLS (MinT with structural variance) reconciliation: the discrepancy total - sum(parts)
    is shared in proportion to each series' variance, so the reconciled total equals the sum of parts."""
    d = total - sum(parts.values())
    v = sum(var.values())
    if not v:
        return sum(parts.values()), dict(parts)
    return total - d * var["_total"] / v, {k: p + d * var[k] / v for k, p in parts.items()}


def test_a(months: list[str], y: list[float], models: dict[str, Callable], selected: str, cfg: dict) -> dict:
    """Design doc test A: fit to Dec 2024, predict 2025; beat 'repeat last year' and a straight line."""
    end = cfg["forecast"]["test_a"]["train_end"]
    idx = {m: i for i, m in enumerate(months)}
    n = idx[end] + 1
    actual = y[n : n + 12]
    res = {}
    for name in list(models) + ([selected] if selected.startswith("ENS(") else []):
        fc = predict(name, models, y[:n], months[:n], 12)
        res[name] = {
            "annual_forecast": C.rnd(sum(fc), 1),
            "annual_error_pct": C.rnd(100 * (sum(fc) - sum(actual)) / sum(actual), 3),
            "monthly_wape": C.rnd(sum(abs(a - f) for a, f in zip(actual, fc)) / sum(actual), 4),
        }
    sel = res[selected]["monthly_wape"]
    return {
        "test": "Design doc Table 10 test A: fit to Dec 2024, predict 2025; beat 'repeat last year' (M0) and a straight-line trend (M5)",
        "train_end": end,
        "actual_2025_total": sum(actual),
        "results": res,
        "selected_model": selected,
        "passed": sel < res["M0"]["monthly_wape"] and sel < res["M5"]["monthly_wape"],
    }


# ---------------------------------------------------------------------- demand evidence
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def read_state_class_month(path, year: int) -> dict[tuple[str, str], int]:
    """All-fuel registrations by vehicle class x month from a VAHAN state class x month export (S29)."""
    from evinfra.analysis import build_district_table as bdt

    rows = bdt.read_xlsx_rows(path)
    header = next((r for r in rows if r.get("C", "").strip() == "JAN"), None)
    if header is None:
        raise C.EngineError(f"{path}: month header row not found")
    cols = {col: name.strip() for col, name in header.items() if name.strip() in MONTHS}
    out = {}
    for r in rows:
        cls = (r.get("B") or "").strip()
        if not cls or not (r.get("A") or "").strip().isdigit():
            continue
        for col, mon in cols.items():
            v = (r.get(col) or "").replace(",", "").strip()
            if v:
                out[(cls, f"{year}-{MONTHS.index(mon) + 1:02d}")] = int(v)
    return out


def rolling_growth(months: list[str], y: list[float]) -> list[dict]:
    out = []
    for i in range(23, len(y)):
        prev, cur = sum(y[i - 23 : i - 11]), sum(y[i - 11 : i + 1])
        out.append({"month": months[i], "rolling_12m": cur, "growth_vs_prior_12m": C.rnd(cur / prev - 1, 4) if prev else None})
    return out


def registration_spikes(inp, cfg: dict, months: list[str], bev: Counter | None = None) -> list[dict]:
    """Candidate bulk/fleet registration months per RTO, classified with a confidence label.

    A candidate is an RTO-month with >= spike_min_registrations BEV and either (a) > spike_ratio x the RTO's trailing
    12-month median (previous rule) or (b) its ratio >= spike_relative_ratio x the statewide ratio for the same month.
    Flags never remove or change registrations; they are prompts to check."""
    de = cfg["demand_evidence"]
    if bev is None:
        bev = Counter()
        for r in inp.s35:
            bev[(r["rto_code"], C.month_key(r["month_end_date"]))] += int(r["bev_registrations"])
    transport = set(de["transport_classes"]["value"])
    tr = Counter()
    for r in inp.s35:
        if r["vehicle_class"] in transport:
            tr[(r["rto_code"], C.month_key(r["month_end_date"]))] += int(r["bev_registrations"])
    state = [sum(v for (_, m_), v in bev.items() if m_ == m) for m in months]
    deadline = {C.month_add(b["date"], -1) for b in de["policy_breaks"] if b.get("date")}
    k_abs, k_rel, n_min = de["spike_ratio"]["value"], de["spike_relative_ratio"]["value"], de["spike_min_registrations"]["value"]
    rule = de["spike_rule"]["value"]
    out = []
    for rto in sorted({k_[0] for k_ in bev}):
        ys = [bev.get((rto, m), 0) for m in months]
        ts = [tr.get((rto, m), 0) for m in months]
        for i in range(12, len(ys)):
            med = C.quantile(ys[i - 12 : i], 0.5)
            s_med = C.quantile(state[i - 12 : i], 0.5)
            if ys[i] < n_min or med <= 0 or s_med <= 0:
                continue
            ratio, s_ratio = ys[i] / med, state[i] / s_med
            rel = ratio / s_ratio
            if not (ratio > k_abs or rel >= k_rel):
                continue
            excess = ys[i] - med
            t_excess = ts[i] - C.quantile(ts[i - 12 : i], 0.5)
            t_share = max(0.0, min(1.0, t_excess / excess)) if excess > 0 else None
            if rel < k_rel:
                cls = "market-wide surge (statewide registrations rose in the same month)"
                conf = "high" if months[i] in deadline else "medium"
            elif t_share is not None and t_share >= 0.5:
                cls, conf = "possible fleet or commercial batch (transport classes carry most of the excess)", "medium"
            else:
                cls, conf = "unexplained local spike (possible dealer, institutional or reporting batch)", "low"
            out.append({"rto": rto, "month": months[i], "bev": ys[i], "trailing_12m_median": med,
                        "ratio_to_own_median": C.rnd(ratio, 3), "statewide_ratio": C.rnd(s_ratio, 3), "relative_ratio": C.rnd(rel, 3),
                        "transport_share_of_excess": C.rnd(t_share, 3) if t_share is not None else None,
                        "month_before_policy_break": months[i] in deadline,
                        "classification": cls, "confidence": conf,
                        "possible_bulk": (ratio > k_abs) if rule == "absolute" else (rel >= k_rel)})
    return out


def demand_evidence(inp, cfg: dict, months: list[str]) -> dict:
    de = cfg["demand_evidence"]
    # EV share of all registrations by RTO (S35 BEV / S26 all-fuel; months without S26 rows stay missing)
    allfuel = {}
    for r in inp.s26:
        if r["rto_has_rows_in_month"] == "yes" and r["all_fuel_total_published"] not in ("", None):
            allfuel[(r["rto_code"], C.month_key(r["month_end_date"]))] = int(r["all_fuel_total_published"])
    # S29 all-fuel office exports (2026-10-26) fill office-months absent from S26; overlaps are compared, S26 kept
    supplement, overlap = {}, []
    d29 = C.input_path(cfg, "S29_allfuel_office_dir", inp.root)
    for f in sorted(d29.glob("KA*_20*.xlsx")):
        rto, yr = f.stem.split("_")
        inp.paths[f"S29_allfuel_{f.stem}"] = f  # each workbook is hashed into the provenance
        tot = Counter()
        for (_, m), v in read_state_class_month(f, int(yr)).items():
            tot[m] += v
        for m, v in tot.items():
            if (rto, m) in allfuel:
                overlap.append(allfuel[(rto, m)] == v)
            elif m in months:
                supplement[(rto, m)] = v
    allfuel.update(supplement)
    bev = Counter()
    for r in inp.s35:
        bev[(r["rto_code"], C.month_key(r["month_end_date"]))] += int(r["bev_registrations"])
    last12 = months[-12:]
    rto_share = {}
    missing = {}
    for rto in sorted({k[0] for k in allfuel} | {k[0] for k in bev}, key=lambda c: int("".join(ch for ch in c if ch.isdigit()) or 0)):
        num = sum(bev.get((rto, m), 0) for m in last12 if (rto, m) in allfuel)
        den = sum(allfuel[(rto, m)] for m in last12 if (rto, m) in allfuel)
        miss = [m for m in last12 if (rto, m) not in allfuel]
        if miss:
            missing[rto] = miss
        rto_share[rto] = {"bev_last12_months_with_denominator": num, "all_fuel_last12": den,
                          "ev_share": C.rnd(num / den, 5) if den else None, "months_without_denominator": len(miss)}
    shares = sorted(v["ev_share"] for v in rto_share.values() if v["ev_share"] is not None)
    q1, q3 = C.quantile(shares, 0.25), C.quantile(shares, 0.75)
    k = de["head_office_share_outlier_iqr"]["value"]
    fence = q3 + k * (q3 - q1)
    head_office = sorted(r for r, v in rto_share.items() if v["ev_share"] is not None and v["ev_share"] > fence)
    spikes = registration_spikes(inp, cfg, months, bev)
    # transport (hire, passenger-service, goods) share of BEV registrations per RTO, last 12 months, by vehicle class
    tcls = set(de["transport_classes"]["value"])
    t12, a12 = Counter(), Counter()
    for r in inp.s35:
        if C.month_key(r["month_end_date"]) in last12:
            a12[r["rto_code"]] += int(r["bev_registrations"])
            if r["vehicle_class"] in tcls:
                t12[r["rto_code"]] += int(r["bev_registrations"])
    transport_share = {k: {"bev_last12": a12[k], "transport_class_bev": t12[k], "share": C.rnd(t12[k] / a12[k], 4) if a12[k] else None}
                       for k in sorted(a12, key=lambda c: int("".join(ch for ch in c if ch.isdigit()) or 0))}
    # EV share by segment, statewide (S29 class x month, all fuels; 2025 and Jan-Sep 2026)
    seg_share = {}
    try:
        allc = {}
        for key, yr in (("S29_class_2025", 2025), ("S29_class_2026", 2026)):
            allc.update(read_state_class_month(inp._path(key), yr))
        bev_cls = Counter()
        for r in inp.s35:
            bev_cls[(r["vehicle_class"], C.month_key(r["month_end_date"]))] += int(r["bev_registrations"])
        for seg, spec in C.segment_items(cfg):
            for label, ms in (("2025", [m for m in months if m.startswith("2025")]), ("2026_jan_sep", [m for m in months if m.startswith("2026")])):
                den = sum(allc.get((c_, m), 0) for c_ in spec["classes"] for m in ms)
                num = sum(bev_cls.get((c_, m), 0) for c_ in spec["classes"] for m in ms)
                seg_share.setdefault(seg, {})[label] = {"bev": num, "all_fuel": den, "ev_share": C.rnd(num / den, 5) if den else None}
        seg_status = C.OBSERVED
    except C.EngineError as exc:
        seg_status = f"unavailable: {exc}"
    y_state = monthly_series(inp.s35, months=months)[1]
    growth = rolling_growth(months, y_state)
    seg_growth = {}
    for seg, spec in C.segment_items(cfg):
        if True:
            g = rolling_growth(months, monthly_series(inp.s35, classes=set(spec["classes"]), months=months)[1])
            seg_growth[seg] = g[-1] if g else None
    jumps = [(growth[i]["growth_vs_prior_12m"] or 0) - (growth[i - 1]["growth_vs_prior_12m"] or 0) for i in range(1, len(growth))]
    j = max(range(len(jumps)), key=lambda i: (jumps[i], -i)) + 1 if jumps else None
    return {
        "ev_share_by_rto_last_12_months": rto_share,
        "ev_share_rto_months_without_denominator": missing,
        "ev_share_rto_coverage": {
            "offices": len(rto_share), "complete_last_12": sum(1 for v in rto_share.values() if not v["months_without_denominator"]),
            "denominator_months_from_s29_supplement": len([k for k in supplement if k[1] in last12]),
            "s26_s29_overlap_months_identical": f"{sum(overlap)}/{len(overlap)}",
            "note": "RTO EV shares use S26 all-fuel totals, with office-months absent from S26 taken from the S29 all-fuel office exports. "
                    "A share is computed only over months with a denominator; offices with missing months are listed, never extrapolated. "
                    "The statewide EV share comes from the S29 state class x month export (complete), not from summing offices."},
        "head_office_anomaly": {"rule": f"EV share > Q3 + {k} x IQR across RTOs", "fence": C.rnd(fence, 5), "flagged_rtos": head_office,
                                 "note": "Flags offices whose EV share is far above peers (possible fleet or head-office registration). A flag is a prompt to check, not a finding."},
        "transport_class_share_by_rto_last_12_months": transport_share,
        "transport_class_share_note": "Transport = VAHAN classes for hire, passenger service or goods (demand_evidence.transport_classes). Ownership (private, company, government) is not published and is not inferred.",
        "bulk_registration_spikes": spikes,
        "bulk_registration_summary": {
            "rule": de["spike_rule"]["value"], "candidates": len(spikes),
            "possible_bulk": sum(s["possible_bulk"] for s in spikes),
            "by_classification": dict(Counter(s["classification"] for s in spikes)),
            "note": "Candidates and flags never remove registrations; totals are unchanged. VAHAN dashboard aggregates carry no owner, "
                    "dealer or fleet identity, so 'possible bulk' is a prompt to check, not a finding."},
        "ev_share_by_segment_statewide": seg_share,
        "ev_share_by_segment_status": seg_status,
        "rolling_12m_growth_statewide": growth,
        "rolling_12m_growth_latest_by_segment": seg_growth,
        "largest_increase_in_rolling_growth": growth[j]["month"] if j is not None else None,
        "policy_breaks": de["policy_breaks"],
        "demand_levels": de["demand_levels"],
        "blocked_dimensions": cfg["segments"]["blocked_dimensions"],
        "status": C.OBSERVED,
    }


# ---------------------------------------------------------------------- run
# ---------------------------------------------------------------------- bulk registration events (intermittent series)
def adi(ys: list[float]) -> float | None:
    """Syntetos-Boylan average demand interval: months per non-zero month."""
    nz = sum(1 for v in ys if v > 0)
    return len(ys) / nz if nz else None


def bulk_events(inp: Any, cfg: dict, months: list[str], classes: set[str]) -> list[dict]:
    """Single-office batches in one segment: an RTO-month with >= min_size registrations and >= ratio x (the office's
    trailing 12-month median + 1); contiguous flagged months at one office form one event, sized by the excess."""
    be = cfg["forecast"]["bulk_events"]
    by = defaultdict(Counter)
    for r in inp.s35:
        if r["vehicle_class"] in classes:
            by[r["rto_code"]][C.month_key(r["month_end_date"])] += int(r["bev_registrations"])
    events = []
    for rto in sorted(by):
        ys = [by[rto].get(m, 0) for m in months]
        cur = None
        for i, v in enumerate(ys):
            med = C.quantile(ys[max(0, i - 12):i], 0.5) if i else 0.0
            if v >= be["min_size"] and v >= be["ratio"] * (med + 1):
                if cur is None:
                    cur = {"rto": rto, "months": [], "registrations": 0, "excess_by_month": {}}
                    events.append(cur)
                cur["months"].append(months[i])
                cur["registrations"] += v
                cur["excess_by_month"][months[i]] = v - med
            else:
                cur = None
    for ev in events:
        ev["excess"] = C.rnd(sum(ev["excess_by_month"].values()), 1)
    return events


def nb_quantile(r: float, p: float, q: float) -> int:
    """Quantile of the negative binomial number of failures with shape r and success probability p."""
    k, cdf = 0, 0.0
    while True:
        cdf += math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1) + r * math.log(p) + k * math.log1p(-p))
        if cdf >= q - 1e-12 or k > 10_000:
            return k
        k += 1


def bulk_event_model(inp: Any, cfg: dict, months: list[str], ys: list[float], classes: set[str]) -> dict | None:
    """Baseline-plus-events model for intermittent series (ADI > adi_threshold) holding at least one bulk event.

    Event counts follow a Poisson process whose rate has the Jeffreys posterior Gamma(n + 1/2, T months), so the count
    in the next k months is negative binomial (shape n + 1/2, p = T / (T + k)); event size = mean observed excess."""
    be = cfg["forecast"]["bulk_events"]
    a = adi(ys)
    if be["value"] != "compound_poisson" or a is None or a <= be["adi_threshold"]:
        return None
    events = bulk_events(inp, cfg, months, classes)
    if not events:
        return None
    excess = Counter()
    for ev in events:
        for m, x in ev["excess_by_month"].items():
            excess[m] += x
    adjusted = [max(0.0, v - excess.get(m, 0.0)) for m, v in zip(months, ys)]
    return {"adi": C.rnd(a, 3), "events": events, "adjusted": adjusted, "shape": len(events) + 0.5, "months_observed": len(months),
            "mean_size": sum(ev["excess"] for ev in events) / len(events)}


def apply_bands(res: dict, cfg: dict) -> None:
    """Fill p10/p50/p90, the cumulative-flow band (cum_*) and the plan-horizon cumulatives from the
    path's central values. pooled_sqrt_h: monthly band = P50 x exp((q - q50) sqrt(h)) and the
    cumulative band from the cumulative-error quantiles (not a sum of monthly P10/P90, which assumes
    every month misses in the same direction); empirical_by_horizon keeps the previous sums.
    pooled P50 is the model point (after reconciliation)."""
    pooled = res["interval_method"] != "empirical_by_horizon"
    horizons = cfg["forecast"]["horizons"]
    ev = res.get("_events")  # bulk-event component (intermittent series): its expected volume is part of P50
    c = [0.0, 0.0, 0.0]
    base = 0.0
    for p in res["forecast"]:
        # Beyond the validated horizon the relative band is held at its 12-month value: growth of the
        # error beyond 12 months cannot be measured from 57 months and is not extrapolated (scenario).
        r = math.sqrt(min(p["horizon"], horizons))
        if pooled:
            r = hpow(min(p["horizon"], horizons), res["interval_calibration"].get("horizon_exponent", 0.5))
            qm, qc = res["interval_calibration"]["monthly_q"], res["interval_calibration"]["cumulative_q"]
            p50 = p["_p50"]
            # band = P50 x exp(q x sqrt(h)), as validated; min/max 0 keeps P10 <= P50 <= P90
            p["p10"], p["p50"], p["p90"] = (C.rnd(p50 * math.exp(min(qm[0], 0.0) * r), 1), C.rnd(p50, 1),
                                            C.rnd(p50 * math.exp(max(qm[2], 0.0) * r), 1))
            c[1] += p["p50"]
            base = c[1] - (ev["rate"] * ev["size"] * p["horizon"] if ev else 0.0)
            c[0], c[2] = base * math.exp(min(qc[0], 0.0) * r), base * math.exp(max(qc[2], 0.0) * r)
            if ev:  # baseline band plus negative-binomial event-count quantiles x mean event size (clipped to keep order)
                pk = ev["months_observed"] / (ev["months_observed"] + p["horizon"])
                c[0] = min(c[1], c[0] + ev["size"] * nb_quantile(ev["shape"], pk, 0.1))
                c[2] = max(c[1], c[2] + ev["size"] * nb_quantile(ev["shape"], pk, 0.9))
        else:
            c = [c[0] + p["p10"], c[1] + p["p50"], c[2] + p["p90"]]
        p["cum_p10"], p["cum_p50"], p["cum_p90"] = (C.rnd(v, 1) for v in c)
    end = res["forecast"][0]["month"] if res["forecast"] else None
    obs = res["observed_cumulative_from_2022_01"]
    cum = {}
    for hz in cfg["forecast"]["plan_horizons"]:
        last = [p for p in res["forecast"] if p["month"] <= hz][-1]
        cum[hz] = {q: C.rnd(obs + last[f"cum_{q}"], 0) for q in ("p10", "p50", "p90")}
        cum[hz]["status"] = C.MODELLED if end and C.month_diff(C.month_add(end, -1), hz) <= horizons else C.SCENARIO
    res["cumulative_registrations_at_horizon"] = cum


def forecast_series(name: str, months: list[str], y: list[float], cfg: dict, models: dict,
                    errs_fn: Callable[[str], dict] | None = None) -> dict[str, Any]:
    """errs_fn(selected model) -> calibration errors; needed only by the pooled interval method."""
    fc_cfg = cfg["forecast"]
    origins = C.month_range(fc_cfg["origins"]["first"], fc_cfg["origins"]["last"])
    horizons = fc_cfg["horizons"]
    if not months or months[0] > C.month_add(origins[0], -(2 * SEASON - 1)):
        raise C.EngineError(f"{name}: insufficient history; at least 24 months are needed before the first origin {origins[0]}")
    if months[-1] < C.month_add(origins[-1], horizons):
        raise C.EngineError(f"{name}: series ends {months[-1]}, before the last backtest target {C.month_add(origins[-1], horizons)}")
    rows = rolling_backtest(months, y, origins, horizons, models)
    sel = select(rows, months, y, origins)
    eq = error_quantiles(sel["selected_rows"], horizons, fc_cfg["interval_quantiles"])
    end = months[-1]
    total_h = C.month_diff(end, fc_cfg["scenario_end"])
    point = predict(sel["selected"], models, y, months, total_h)
    method = interval_cfg(cfg)["method"]["value"]
    if method not in interval_cfg(cfg)["method"]["options"]:
        raise C.EngineError(f"forecast.interval.method {method!r} not in {interval_cfg(cfg)['method']['options']}")
    errs = None
    if method != "empirical_by_horizon":
        if errs_fn is None:
            raise C.EngineError(f"{name}: forecast.interval.method {method} needs calibration errors")
        errs = errs_fn(sel["selected"])
    cal = interval_calibration(errs, end, cfg) if errs is not None else None
    path = []
    for h in range(1, total_h + 1):
        row = {"month": C.month_add(end, h), "horizon": h, "model_point": C.rnd(point[h - 1], 1),
               "status": C.MODELLED if h <= horizons else C.SCENARIO}
        if cal:
            row["_p50"] = point[h - 1]  # nested tests: a median-bias adjustment made P50 less accurate in 10 of 11 series
        else:
            b = band(point[h - 1], h, eq, horizons)
            row |= {"p10": C.rnd(b["p10"], 1), "p50": C.rnd(b["p50"], 1), "p90": C.rnd(b["p90"], 1)}
        path.append(row)
    observed_cum = sum(y)
    annual_obs = Counter()
    for m, v in zip(months, y):
        annual_obs[m[:4]] += v
    res = {
        "series": name,
        "observed": [{"month": m, "value": v} for m, v in zip(months, y)],
        "observed_annual": {k: v for k, v in sorted(annual_obs.items())},
        "observed_cumulative_from_2022_01": observed_cum,
        "backtest_scores": sel["scores"],
        "ranking": sel["ranking"],
        "ensemble_candidate": sel["ensemble_candidate"],
        "selected_model": sel["selected"],
        "selected_beats_seasonal_naive": sel["beats_seasonal_naive"],
        "selected_mase_below_1": sel["mase_below_1"],
        "error_quantiles_by_horizon": {str(h): {k: C.rnd(v, 5) for k, v in q.items()} for h, q in eq.items()},
        "forecast": path,
        "interval_method": method,
        "p50_note": ("P50 = the model point (no median-bias adjustment: in nested tests on 2020-2024 and 2024-2026 it made P50 less "
                     "accurate in 10 of 11 series), then reconciled so the segments sum to the statewide path; P10/P90 = P50 x "
                     "exp(q x sqrt(min(h, 12))) from pooled nested log errors (interval_calibration)."
                     if cal else
                     "P50 = model point x exp(median backtest log error at the same horizon). The median error was learned on origins 2024-09 to 2025-09, whose targets include the 2026 acceleration, so P50 assumes that bias persists; model_point is the unadjusted forecast."),
        "_rows": rows,
        "_selected_rows": sel["selected_rows"],
    }
    if cal:
        res["interval_calibration"] = {"method": method, "chosen": cal["window"],
                                       "rule": ("online: lowest mean log interval score on resolved evaluations among "
                                                + ", ".join(interval_cfg(cfg)["meta"]["candidates"]) if method == "online_meta"
                                                else "EXPERIMENTAL: pooled q_L/q_(1-L) of e / h^p over a fixed window "
                                                "(forecast.interval.pooled_level); wider than online_meta" if method == "pooled_level"
                                                else "pooled sqrt(h) quantiles over the configured window (0 = all history)"),
                                       "scores": cal["mean_score"], "evaluations": cal["evaluations"],
                                       "pool_size": cal["pool_size"],
                                       "monthly_q": [C.rnd(v, 5) for v in cal["monthly_q"]], "cumulative_q": [C.rnd(v, 5) for v in cal["cumulative_q"]]}
        if method == "pooled_level":  # only this method changes the exponent; other outputs stay as before
            res["interval_calibration"]["horizon_exponent"] = cal["horizon_exponent"]
            res["p50_note"] = res["p50_note"].replace("exp(q x sqrt(min(h, 12)))", f"exp(q x min(h, 12)^{cal['horizon_exponent']})")
        res["_errs"] = errs
    apply_bands(res, cfg)
    return res


def local_growth(ys: list[float], y_state: list[float], z: float) -> dict[str, Any]:
    """Unit growth relative to the state: share momentum = share of statewide registrations in the last 12
    months / share in the 12 before, a Welch t statistic on the monthly shares, and the log momentum with its
    delta-method variance (inputs to the empirical-Bayes factor, eb_local_growth). significant_factor is the
    momentum where |t| >= z, else 1 (round-1 rule, trend_method = local_significant)."""
    n = len(ys)
    last = [ys[t] / y_state[t] for t in range(n - 12, n) if y_state[t]]
    prev = [ys[t] / y_state[t] for t in range(n - 24, n - 12) if y_state[t]]
    s_prev = sum(ys[n - 24 : n - 12]) / max(1e-9, sum(y_state[n - 24 : n - 12]))
    mean = lambda v: sum(v) / len(v)  # noqa: E731
    if len(last) < 2 or len(prev) < 2 or s_prev <= 0 or mean(last) <= 0 or mean(prev) <= 0:
        return {"share_momentum": None, "t": None, "class": "unknown (too little history)", "significant_factor": 1.0,
                "_log": None, "_var": None}
    var = lambda v: sum((x - mean(v)) ** 2 for x in v) / (len(v) - 1)  # noqa: E731
    se = math.sqrt(var(last) / len(last) + var(prev) / len(prev))
    t = (mean(last) - mean(prev)) / se if se > 0 else 0.0
    m = (sum(ys[n - 12 :]) / sum(y_state[n - 12 :])) / s_prev
    return {"share_momentum": C.rnd(m, 4), "t": C.rnd(t, 3), "significant_factor": C.rnd(m if abs(t) >= z else 1.0, 4),
            "_log": math.log(mean(last) / mean(prev)), "_var": var(last) / len(last) / mean(last) ** 2 + var(prev) / len(prev) / mean(prev) ** 2}


def eb_local_growth(stats: dict[str, dict], cfg: dict) -> dict[str, Any]:
    """Empirical-Bayes shrinkage of log share momentum toward 0 (= in line with the state, by definition of shares):
    log m_u ~ N(theta_u, v_u), theta_u ~ N(0, tau2); tau2 = max(0, mean(log m^2) - mean(v)) (method of moments).
    Posterior mean B_u log m_u, B_u = tau2 / (tau2 + v_u); the class needs the 90% posterior interval to exclude 0.
    Fills factor (per region_states.trend_method), eb_factor, shrinkage and class in place; returns tau2."""
    method = cfg["region_states"]["trend_method"]["value"]
    ok = {u: s for u, s in stats.items() if s["_log"] is not None}
    tau2 = max(0.0, sum(s["_log"] ** 2 for s in ok.values()) / len(ok) - sum(s["_var"] for s in ok.values()) / len(ok)) if ok else 0.0
    for u, s in stats.items():
        if s["_log"] is None:
            s.update(eb_factor=1.0, shrinkage=None, factor=1.0)
        else:
            b = tau2 / (tau2 + s["_var"]) if tau2 + s["_var"] > 0 else 0.0
            post, sd = b * s["_log"], math.sqrt(b * s["_var"])
            s["eb_factor"], s["shrinkage"] = C.rnd(math.exp(post), 4), C.rnd(b, 4)
            s["class"] = ("gaining share" if post - 1.645 * sd > 0 else "losing share" if post + 1.645 * sd < 0
                          else "in line with the state")
            s["factor"] = {"local_eb": s["eb_factor"], "local_significant": s["significant_factor"]}.get(method, 1.0)
        s.pop("_log"), s.pop("_var")
    return {"method": method, "tau2_log_momentum": C.rnd(tau2, 6), "units_with_history": len(ok)}


def unit_forecasts(inp: Any, cfg: dict, state: dict, months: list[str], models: dict) -> dict[str, Any]:
    """District-unit (registering-office) forecasts: trailing share x statewide, vs per-unit naive."""
    units = inp.units()
    unit_series = {k: monthly_series(inp.s35, rtos=set(u["rtos"]), months=months)[1] for k, u in units.items()}
    y_state = [o["value"] for o in state["observed"]]
    win = cfg["forecast"]["rto_share_window_months"]
    origins = C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"])
    idx = {m: i for i, m in enumerate(months)}
    err_share = err_naive = denom = 0.0
    share_err_pp = []
    for o in origins:
        n = idx[o] + 1
        st_fc = predict(state["selected_model"], models, y_state[:n], months[:n], 12)
        st_tr = sum(y_state[n - win : n])
        h = 12
        t = idx[C.month_add(o, h)]
        for k, ys in unit_series.items():
            share = sum(ys[n - win : n]) / st_tr
            f_share = share * st_fc[h - 1]
            f_naive = ys[n - SEASON + ((h - 1) % SEASON)]
            err_share += abs(ys[t] - f_share)
            err_naive += abs(ys[t] - f_naive)
            denom += ys[t]
            share_err_pp.append(100 * (share - ys[t] / y_state[t]))
    wape_share, wape_naive = err_share / denom, err_naive / denom
    method = "share" if wape_share <= wape_naive else "unit_seasonal_naive"
    # Forecast: trailing share x statewide band (share method), cumulative at plan horizons.
    n = len(months)
    st_tr = sum(y_state[n - win :])
    out_units = {}
    z = cfg["region_states"]["trend_method"]["z"]
    for k, ys in unit_series.items():
        share = sum(ys[n - win :]) / st_tr
        last12 = sum(ys[n - win :])
        nxt = [p for p in state["forecast"] if p["horizon"] <= 12]
        cum = {hz: {q: C.rnd(sum(ys) + share * (v[q] - state["observed_cumulative_from_2022_01"]), 0)
                    for q in ("p10", "p50", "p90")} | {"status": v["status"]}
               for hz, v in state["cumulative_registrations_at_horizon"].items()}
        out_units[k] = {
            "name": units[k]["name"],
            "rtos": units[k]["rtos"],
            "crosswalk_basis": units[k]["basis"],
            "observed_cumulative_from_2022_01": sum(ys),
            "observed_last_12_months": last12,
            "trailing_share": C.rnd(share, 6),
            "next_12_months_p50": C.rnd(share * nxt[-1]["cum_p50"], 0),
            "next_12_months_p10": C.rnd(share * nxt[-1]["cum_p10"], 0),
            "next_12_months_p90": C.rnd(share * nxt[-1]["cum_p90"], 0),
            "cumulative_at_horizon": cum,
            "local_growth": local_growth(ys, y_state, z),
        }
    eb = eb_local_growth({k: v["local_growth"] for k, v in out_units.items()}, cfg)
    return {
        "level": "29 crosswalk units (registering office grouped by the Transport Department's official district grouping, S30/S31)",
        "caveat": "Registrations are counted at the registering office; Vahan allows registration at any office in Karnataka (S30 section 3.3). Unit values are not where vehicles are used or charged.",
        "test_b": {
            "test": "Design doc Table 10 test B: predicted unit shares versus actual (h = 12, 13 origins)",
            "wape_share_method_h12": C.rnd(wape_share, 4),
            "wape_unit_seasonal_naive_h12": C.rnd(wape_naive, 4),
            "share_error_pp_mean_abs": C.rnd(sum(abs(e) for e in share_err_pp) / len(share_err_pp), 4),
            "share_error_pp_max_abs": C.rnd(max(abs(e) for e in share_err_pp), 4),
            "method_kept": method,
        },
        "units": out_units,
        "local_growth_model": eb,
    }


def attach_events(res: dict, evm: dict, months: list[str], ys: list[float], cfg: dict) -> None:
    """Re-anchor a segment fitted on its event-adjusted series to the actual observations and add the event process."""
    rate = evm["shape"] / evm["months_observed"]
    res["_events"] = {"rate": rate, "size": evm["mean_size"], "shape": evm["shape"], "months_observed": evm["months_observed"]}
    for p in res["forecast"]:
        p["_p50"] += rate * evm["mean_size"]
    res["observed"] = [{"month": m, "value": v} for m, v in zip(months, ys)]
    res["observed_cumulative_from_2022_01"] = sum(ys)
    annual = Counter()
    for m, v in zip(months, ys):
        annual[m[:4]] += v
    res["observed_annual"] = dict(sorted(annual.items()))
    res["bulk_events"] = {
        "model": "baseline forecast on the event-adjusted series + bulk events as a Poisson process (Jeffreys rate posterior "
                 "Gamma(n + 1/2, T)); P50 adds the expected event volume, P10/P90 add negative-binomial count quantiles x mean size",
        "adi": evm["adi"], "events": [{k: v for k, v in e.items() if k != "excess_by_month"} for e in evm["events"]],
        "rate_per_month_posterior_mean": C.rnd(rate, 5), "mean_event_size": C.rnd(evm["mean_size"], 1),
        "months_observed": evm["months_observed"],
        "caveat": "event rate and size rest on the events observed since 2022; with one event the recurrence rate is close to unknown",
    }
    apply_bands(res, cfg)


def run(inp: Any) -> dict[str, Any]:
    cfg = inp.cfg
    models = model_functions(cfg)
    months, y = monthly_series(inp.s35)
    pooled = interval_cfg(cfg)["method"]["value"] != "empirical_by_horizon"
    horizons = cfg["forecast"]["horizons"]

    def series(name: str, ys: list[float], classes: set[str] | None) -> tuple[dict, dict | None]:
        em, ey = extended_series(inp, cfg, months, ys, classes) if pooled else (months, ys)
        res = forecast_series(name, months, ys, cfg, models,
                              lambda sel: calibration_errors(months, ys, em, ey, sel, models, horizons))
        return res, res.pop("_errs", None)

    state, state_errs = series("statewide_bev", y, None)
    state["test_a"] = test_a(months, y, models, state["selected_model"], cfg)
    state["range_honesty"] = range_honesty(months, y, state["selected_model"], models, cfg, state_errs)
    segments = {}
    for seg, spec in C.segment_items(cfg):
        _, ys = monthly_series(inp.s35, classes=set(spec["classes"]), months=months)
        evm = bulk_event_model(inp, cfg, months, ys, set(spec["classes"])) if pooled else None
        res, _ = series(seg, evm["adjusted"] if evm else ys, set(spec["classes"]))
        if evm:
            attach_events(res, evm, months, ys, cfg)
        res["public_planning"] = spec["public_planning"]
        res["charger_family"] = spec["charger_family"]
        res["_last12"] = sum(ys[-12:])
        segments[seg] = res
    rec_method = cfg["forecast"]["reconciliation"]["value"]
    if rec_method not in cfg["forecast"]["reconciliation"]["options"]:
        raise C.EngineError(f"forecast.reconciliation {rec_method!r} not in {cfg['forecast']['reconciliation']['options']}")
    if rec_method == "wls_structural":
        if not pooled:
            raise C.EngineError("forecast.reconciliation wls_structural needs a calibrated interval method (pooled_sqrt_h, online_meta or pooled_level)")
        # variance proportional to the squared trailing-12-month mean level (structural scaling)
        var = {"_total": (sum(y[-12:]) / 12) ** 2} | {k: (s["_last12"] / 12) ** 2 for k, s in segments.items()}
        for i, p in enumerate(state["forecast"]):
            tot, parts = wls_reconcile(p["_p50"], {k: s["forecast"][i]["_p50"] for k, s in segments.items()}, var)
            p["_p50"] = tot
            for k, v in parts.items():
                segments[k]["forecast"][i]["_p50"] = max(0.0, v)
        for s in [state, *segments.values()]:
            apply_bands(s, cfg)
    for s in [state, *segments.values()]:
        s.pop("_last12", None)
        s.pop("_events", None)
        for p in s["forecast"]:
            p.pop("_p50", None)
    evidence = demand_evidence(inp, cfg, months)
    seg_sum = sum(s["observed_cumulative_from_2022_01"] for s in segments.values())
    units = unit_forecasts(inp, cfg, state, months, models)
    backtest_table = [{k: v for k, v in r.items()} for r in state.pop("_rows")]
    state.pop("_selected_rows")
    for s in segments.values():
        s.pop("_rows")
        s.pop("_selected_rows")
        s.pop("observed")
    coherence = {}
    for hz in cfg["forecast"]["plan_horizons"]:
        coherence[hz] = {
            "statewide_p50": state["cumulative_registrations_at_horizon"][hz]["p50"],
            "sum_of_segment_p50": C.rnd(sum(s["cumulative_registrations_at_horizon"][hz]["p50"] for s in segments.values()), 0),
        }
    trend = cfg["forecast"]["long_horizon_trend"]
    return {
        "stage": "2_forecast",
        "schema_version": "2.0.0",
        "title": "Battery-EV registration forecast (Karnataka)",
        "input": "S35 battery-EV registrations by RTO x vehicle class x month (VAHAN dashboard, ELECTRIC(BOV) + PURE EV)",
        "units_note": "New registrations (flows), not active fleet stock. Cumulative values from Jan 2022 are a fleet proxy that omits earlier EVs and ignores retirements.",
        "models": MODEL_NAMES,
        "backtest_design": {
            "origins": C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"]),
            "horizons": cfg["forecast"]["horizons"],
            "refit_each_origin": True,
            "metric": "MASE (scale = in-sample seasonal-naive MAE of the training window); WAPE secondary",
            "leakage_rule": "training window ends at the origin; target months are strictly later",
        },
        "statewide": state,
        "segments": segments,
        "segment_sum_check": {
            "observed_sum_of_segments": seg_sum,
            "observed_statewide": state["observed_cumulative_from_2022_01"],
            "equal": seg_sum == state["observed_cumulative_from_2022_01"],
            "forecast_coherence": coherence,
            "reconciliation": rec_method,
            "note": ("Segment and statewide P50 paths are reconciled month by month (WLS, variance = squared trailing-12 mean "
                     "level), so the segment P50s sum to the statewide P50 (up to rounding). P10/P90 are quantiles and do not add."
                     if rec_method == "wls_structural" else
                     "Segments are forecast independently; their sum is reported beside the statewide forecast, not forced to match."),
        },
        "long_horizon_trend": {
            "method": trend["value"], "status": trend["status"], "validation": trend["validation"],
            "applies_after_horizon_months": cfg["forecast"]["horizons"],
            "segments": [k for k, s in segments.items() if "M3" in s["selected_model"]],
            "note": trend["note"],
        },
        "district_units": units,
        "demand_evidence": evidence,
        "backtest_table": backtest_table,
        "status": C.MODELLED,
    }
