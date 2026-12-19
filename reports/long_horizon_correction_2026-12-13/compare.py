"""Before/after comparison of the long-horizon trend correction (forecast.long_horizon_trend).

    PYTHONPATH=src python reports/long_horizon_correction_2026-12-13/compare.py

Reads before/ (engine outputs saved before the change) and the current outputs; writes comparison.json.
The retrospective errors use months already examined in earlier studies: they describe, they do not validate.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evinfra.prediction import common as C, forecast as F, ingest  # noqa: E402

YEARS = ("2026", "2027", "2028", "2029", "2030")
SEGS = {"car_private": {"MOTOR CAR"}, "e_auto": {"THREE WHEELER (PASSENGER)", "THREE WHEELER (PERSONAL)"}}
load = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))


def annual(s):
    obs = s["observed_annual"]
    return {y: round(obs.get(y, 0) + sum(p["p50"] for p in s["forecast"] if p["month"][:4] == y)) for y in YEARS}


def flat(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from flat(v, f"{path}.{k}" if path else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from flat(v, f"{path}.{i}")
    else:
        yield path, o


def main():
    cfg = C.load_config()
    inp = ingest.Inputs(cfg, C.ROOT, load_spatial=False)
    old, new = load(HERE / "before/demand_forecast.json"), load(C.OUT_DIR / "demand_forecast.json")
    out = {"status": "provisional; independent validation pending", "annual_p50": {}, "retrospective_already_examined_months": {}}
    for k in ("statewide", *new["segments"]):
        a, b = (d["statewide"] if k == "statewide" else d["segments"][k] for d in (old, new))
        out["annual_p50"][k] = {"model": b["selected_model"], "observed_2025": b["observed_annual"]["2025"], "before": annual(a), "after": annual(b)}

    months, _ = F.monthly_series(inp.s35)
    grid = cfg["forecast"]["ets_grid"]
    market = {y: F.read_state_class_month(C.input_path(cfg, f"S29_class_{y}", C.ROOT), int(y)) for y in ("2025", "2026")}
    for seg, classes in SEGS.items():
        y = F.monthly_series(inp.s35, classes=classes, months=months)[1]
        x = [[1.0, float(t)] + F._month_dummies(m) for t, m in enumerate(months)]
        b = F.ols(x, [math.log(max(v, 1.0)) for v in y])[1]
        comp = {"M3 compounding": F.m3_loglinear(y, months, 51), "M3 corrected": F.m3_loglinear(y, months, 51, 12),
                "M5 linear": F.m5_linear(y, months, 51), "M2 damped (not used here)": F.m2_damped_hw(y, months, 51, grid)}
        out.setdefault("diagnosis", {})[seg] = {
            "m3_fitted_growth_per_year": round(math.exp(12 * b), 3), "observed_annual": new["segments"][seg]["observed_annual"],
            "component_2030_registrations": {n: round(sum(v for k, v in enumerate(p, 1) if C.month_add(months[-1], k)[:4] == "2030")) for n, p in comp.items()}}
        res = {}
        for h in (12, 18, 24, 30, 33):
            e = {"before": [0.0, 0.0], "after": [0.0, 0.0], "repeat_last_year": [0.0, 0.0]}
            act, n_o = 0.0, 0
            for n in range(24, len(y) - h + 1):
                yy, mm, a = y[:n], months[:n], y[n + h - 1]
                m5 = F.m5_linear(yy, mm, h)[-1]
                f = {"before": (F.m3_loglinear(yy, mm, h)[-1] + m5) / 2, "after": (F.m3_loglinear(yy, mm, h, 12)[-1] + m5) / 2,
                     "repeat_last_year": F.m0_seasonal_naive(yy, mm, h)[-1]}
                for k, v in f.items():
                    e[k][0] += abs(v - a)
                    e[k][1] += v - a
                act, n_o = act + a, n_o + 1
            res[h] = {"origins": n_o, **{k: {"wape": round(v[0] / act, 3), "bias": round(v[1] / act, 3)} for k, v in e.items()}}
        out["retrospective_already_examined_months"][seg] = res
        tot = {y: sum(v for (c, _), v in market[y].items() if c in classes) for y in market}
        out.setdefault("plausibility_all_fuel_market", {})[seg] = {
            "all_fuel_registrations_2025": tot["2025"], "ev_share_2025": round(new["segments"][seg]["observed_annual"]["2025"] / tot["2025"], 4),
            "share_2030_if_market_stays_at_2025_size": {w: round(out["annual_p50"][seg][w]["2030"] / tot["2025"], 4) for w in ("before", "after")},
            "note": "check only; not used to choose or tune the method"}

    out["downstream_numeric_changes"] = {}
    for f in ("engine_summary", "requirements", "decision_support"):
        a, b = dict(flat(load(HERE / f"before/{f}.json"))), dict(flat(load(C.OUT_DIR / f"{f}.json")))
        ch = {k: [a[k], b[k]] for k in a if k in b and a[k] != b[k] and "sha256" not in k and "provenance" not in k}
        out["downstream_numeric_changes"][f] = {"changed": len(ch), "of": len(a), "changes": ch if f == "engine_summary" else dict(list(ch.items())[:60])}
    (HERE / "comparison.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k in ("annual_p50", "diagnosis", "retrospective_already_examined_months", "plausibility_all_fuel_market"):
        print(k, json.dumps(out[k], indent=None))
    for f, v in out["downstream_numeric_changes"].items():
        print(f, v["changed"], "of", v["of"])
        for k, c in list(v["changes"].items())[:45]:
            print("  ", k, c[0], "->", c[1])


if __name__ == "__main__":
    main()
