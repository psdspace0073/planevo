"""Forecast accuracy by horizon with the CURRENT production config and engine (Overhaul Portion 3: WAPE recheck and C1).

    PYTHONPATH=src python reports/forecast_validation_2026-12-13/validate_horizons.py

Writes reports/forecast_validation_2026-12-13/horizon_validation.json (refuses to overwrite a differing file).

Method (no new model, no tuning):
- Series: statewide BEV and each configured segment (VAHAN BOV + Pure EV by class), S35 from 2022-01; targets before
  2022 come from the S46 pre-2022 statewide history (same definition), exactly as the engine's extended_series.
- Model: the production selection rule (forecast.rolling_backtest + forecast.select over the configured origins)
  picks one model per series on today's data; that model is then refitted at every past origin.
  This repeats the 2026-12-10 study's "deployed" definition. The selection itself uses data up to 2026-09, so
  horizons whose targets fall in the selection window are not fully out of sample (disclosed in the report).
- D ("deployed"): fit on data from 2022-01 only (as production). Needs 24 months: origins 2023-12 onward,
  horizons 1-33 (targets end 2026-09). TEST = origins 2024-07 onward (the study's split).
- L ("long-history variant"): the same model fitted from 2019-01 (S46 + S35) so origins 2020-12 onward reach
  h = 36, 48 and 60. A different fitting window from production: labelled a variant, not the deployed method.
- Baseline: M0 repeat-last-year (seasonal naive), the engine's acceptance comparator (no absolute WAPE threshold
  is established anywhere in the project; the rule is "beats seasonal naive", MASE < 1).
- Not included: WLS reconciliation (study: statewide WAPE 0.142 -> 0.145) and the bulk-event adjustment of depot
  segments; actual registrations are the target.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from evinfra.prediction import common as C, forecast as F, ingest  # noqa: E402

OUT = Path(__file__).with_name("horizon_validation.json")


def metrics(rows):
    a = sum(r["actual"] for r in rows)
    e = sum(abs(r["actual"] - r["fc"]) for r in rows)
    e0 = sum(abs(r["actual"] - r["m0"]) for r in rows)
    b = sum(r["fc"] - r["actual"] for r in rows)
    if not rows or not a:
        return {"n": len(rows)}
    return {"n": len(rows), "origins": len({r["origin"] for r in rows}), "wape": round(e / a, 4), "bias": round(b / a, 4),
            "m0_wape": round(e0 / a, 4), "beats_m0": e < e0}


def main() -> int:
    cfg = C.load_config(ROOT / "configs" / "prediction_engine.json")
    inp = ingest.Inputs(cfg, ROOT, load_spatial=False)
    models = F.model_functions(cfg)
    months, y_state = F.monthly_series(inp.s35)
    fc = cfg["forecast"]
    sel_origins = C.month_range(fc["origins"]["first"], fc["origins"]["last"])
    series = {"_state": (None, y_state)}
    for seg, spec in C.segment_items(cfg):
        series[seg] = (set(spec["classes"]), F.monthly_series(inp.s35, classes=set(spec["classes"]), months=months)[1])

    rows = {"D": defaultdict(list), "L": defaultdict(list)}
    selected = {}
    for name, (classes, ys) in series.items():
        sel = F.select(F.rolling_backtest(months, ys, sel_origins, fc["horizons"], models), months, ys, sel_origins)["selected"]
        selected[name] = sel
        em, ey = F.extended_series(inp, cfg, months, ys, classes)  # 2019-01 onward, same definition
        idx = {m: i for i, m in enumerate(em)}
        last = em[-1]
        for variant, fit_start, first_origin, hs in (("D", "2022-01", "2023-12", list(range(1, 34))),
                                                     ("L", "2019-01", "2020-12", [1, 3, 6, 12, 18, 24, 36, 48, 60])):
            k0 = idx[fit_start]
            for o in C.month_range(first_origin, C.month_add(last, -1)):
                n = idx[o] + 1
                todo = [h for h in hs if C.month_add(o, h) in idx]
                if not todo:
                    continue
                H = max(todo)
                yh, mh = ey[k0:n], em[k0:n]
                p = F.predict(sel, models, yh, mh, H)
                p0 = F.m0_seasonal_naive(yh, mh, H)
                for h in todo:
                    t = idx[C.month_add(o, h)]
                    rows[variant][name].append({"origin": o, "h": h, "actual": ey[t], "fc": max(0.0, p[h - 1]), "m0": p0[h - 1],
                                                "split": "TEST" if o >= "2024-07" else "VAL" if o >= "2023-01" else "DEV"})

    def by_h(rs, keep=lambda r: True):
        g = defaultdict(list)
        for r in rs:
            if keep(r):
                g[r["h"]].append(r)
        return {h: metrics(v) for h, v in sorted(g.items())}

    segs = [s for s in series if s != "_state"]
    out = {"generated": "2026-12-13", "config": "configs/prediction_engine.json", "data_last_month": months[-1],
           "selected_models": selected, "acceptance_rule": "beats M0 repeat-last-year on WAPE at the horizon (project rule); no absolute WAPE threshold exists",
           "D_all_origins": {}, "D_test_origins": {}, "L_long_history_variant": {}}
    for name in series:
        out["D_all_origins"][name] = by_h(rows["D"][name])
        out["D_test_origins"][name] = by_h(rows["D"][name], lambda r: r["split"] == "TEST")
        out["L_long_history_variant"][name] = by_h(rows["L"][name])
    pooled = [r for s in segs for r in rows["D"][s]]
    out["D_all_origins"]["_segments_pooled"] = by_h(pooled)
    out["D_test_origins"]["_segments_pooled"] = by_h(pooled, lambda r: r["split"] == "TEST")
    out["L_long_history_variant"]["_segments_pooled"] = by_h([r for s in segs for r in rows["L"][s]])

    text = json.dumps(out, indent=1, sort_keys=False)
    if OUT.exists() and OUT.read_text(encoding="utf-8") != text:
        print(f"{OUT} exists with different content; not replaced")
        return 1
    OUT.write_text(text, encoding="utf-8")
    st = out["D_test_origins"]["_state"]
    print("selected:", selected)
    print("statewide D TEST:", {h: (st[h]["wape"], st[h]["m0_wape"], st[h]["origins"]) for h in (1, 3, 6, 12, 18, 24) if h in st})
    pt = out["D_test_origins"]["_segments_pooled"]
    print("segments pooled D TEST:", {h: (pt[h]["wape"], pt[h]["m0_wape"]) for h in (1, 6, 12, 18, 24) if h in pt})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
