"""Regional growth classification study (Dec 2026 repair round 2, issue G).

    PYTHONPATH=src python -m evinfra.prediction.regional_trend_study            # write; refuse to replace a differing file
    PYTHONPATH=src python -m evinfra.prediction.regional_trend_study --check

Compares the unit trend signals (statewide_inherited, local_significant, local_eb) on test B (13 rolling origins,
unit forecasts at h = 12 and over the next 12 months), their persistence across data cut-offs, and the rising /
falling counts across thresholds. Uses forecast.local_growth and forecast.eb_local_growth. Writes
outputs/region/regional_trend_study.json.
"""

from __future__ import annotations

import argparse
import copy
import sys
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import forecast as F
from evinfra.prediction import ingest

OUT = "outputs/region/regional_trend_study.json"
METHODS = ("statewide_inherited", "local_significant", "local_eb")


def factors_at(cfg: dict, U: dict, y: list[float], n: int, method: str) -> tuple[dict, dict]:
    c2 = copy.deepcopy(cfg)
    c2["region_states"]["trend_method"]["value"] = method
    z = cfg["region_states"]["trend_method"]["z"]
    st = {k: F.local_growth(ys[:n], y[:n], z) for k, ys in U.items()}
    F.eb_local_growth(st, c2)
    return {k: v["factor"] for k, v in st.items()}, {k: v["class"] for k, v in st.items()}


def spearman(a: dict, b: dict) -> float:
    ks = sorted(a)
    ra = {k: r for r, k in enumerate(sorted(ks, key=lambda k: (a[k], k)))}
    rb = {k: r for r, k in enumerate(sorted(ks, key=lambda k: (b[k], k)))}
    n = len(ks)
    return 1 - 6 * sum((ra[k] - rb[k]) ** 2 for k in ks) / (n * (n * n - 1))


def build() -> dict[str, Any]:
    cfg = C.load_config()
    inp = ingest.Inputs(cfg, load_spatial=False)
    models = F.model_functions(cfg)
    months, y = F.monthly_series(inp.s35)
    units = inp.units()
    U = {k: F.monthly_series(inp.s35, rtos=set(u["rtos"]), months=months)[1] for k, u in units.items()}
    idx = {m: i for i, m in enumerate(months)}
    fc = F.run(inp)
    sel = fc["statewide"]["selected_model"]
    origins = C.month_range(cfg["forecast"]["origins"]["first"], cfg["forecast"]["origins"]["last"])
    test_b = {}
    for meth in METHODS:
        e1 = d1 = e12 = d12 = 0.0
        for o in origins:
            n = idx[o] + 1
            pt = F.predict(sel, models, y[:n], months[:n], 12)
            fa, _ = factors_at(cfg, U, y, n, meth)
            for k, ys in U.items():
                sh = sum(ys[n - 12 : n]) / sum(y[n - 12 : n])
                t = idx[C.month_add(o, 12)]
                e1 += abs(ys[t] - sh * fa[k] * pt[11])
                d1 += ys[t]
                e12 += abs(sum(ys[n : n + 12]) - sh * fa[k] * sum(pt))
                d12 += sum(ys[n : n + 12])
        test_b[meth] = {"wape_month_h12": C.rnd(e1 / d1, 4), "wape_next_12_months": C.rnd(e12 / d12, 4)}
    cuts = ["2025-09", "2026-03", months[-1]]
    persistence, classes_by_cut = {}, {}
    for meth in ("local_significant", "local_eb"):
        fs = {c: factors_at(cfg, U, y, idx[c] + 1, meth) for c in cuts}
        persistence[meth] = {"spearman_12_months": C.rnd(spearman(fs[cuts[0]][0], fs[cuts[2]][0]), 3),
                             "spearman_6_months": C.rnd(spearman(fs[cuts[1]][0], fs[cuts[2]][0]), 3),
                             "class_agreement_6_months": C.rnd(sum(fs[cuts[1]][1][k] == fs[cuts[2]][1][k] for k in U) / len(U), 3)}
        classes_by_cut[meth] = {c: {cl: sum(1 for v in fs[c][1].values() if v == cl) for cl in ("gaining share", "in line with the state", "losing share")}
                                for c in cuts}
    n = len(months)
    sweep = {}
    for meth in METHODS:
        fa, _ = factors_at(cfg, U, y, n, meth)
        ratios = {k: fc["district_units"]["units"][k]["next_12_months_p50"] * fa[k] / sum(U[k][-12:]) for k in U}
        sweep[meth] = {"trend_ratio_range": [C.rnd(min(ratios.values()), 3), C.rnd(max(ratios.values()), 3)],
                       "distinct_ratios": len({C.rnd(v, 3) for v in ratios.values()}),
                       "rising_at_threshold": {str(t): sum(1 for v in ratios.values() if v > t) for t in (0.9, 1.0, 1.1, 1.15, 1.2, 1.3)}}
    yoy = {k: C.rnd(sum(ys[-12:]) / sum(ys[-24:-12]), 3) for k, ys in U.items()}
    return {
        "title": "Regional growth classification study (issue G, round 2)",
        "built_by": "PYTHONPATH=src python -m evinfra.prediction.regional_trend_study",
        "engine_method": cfg["region_states"]["trend_method"]["value"],
        "test_b": test_b,
        "persistence": persistence,
        "classes_by_cutoff": classes_by_cut,
        "threshold_sweep": sweep,
        "observed_unit_yoy_growth": {"min": min(yoy.values()), "max": max(yoy.values()), "units_above_1": sum(1 for v in yoy.values() if v > 1)},
        "local_growth_model": fc["district_units"]["local_growth_model"],
        "finding": ("Local share momentum is mostly real signal (empirical-Bayes between-unit variance) but persists weakly; empirical-Bayes "
                    "shrinkage is the best of the three on monthly test B and beats the hard threshold on both metrics, while no local "
                    "term is best for 12-month totals. Every unit grew year on year, so 'rising' in absolute terms is true almost "
                    "everywhere; the informative signal is relative (gaining / in line / losing share), which is near-term."),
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
