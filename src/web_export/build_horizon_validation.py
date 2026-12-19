"""Forecast reliability per planning horizon, for the horizon dropdown (Portion 5, parameter 11).

Reads the rolling-origin backtest reports/forecast_validation_2026-12-13/horizon_validation.json (statewide, variant D) and
classifies every horizon by the project's acceptance rule: the forecast must beat repeat-last-year (M0) on WAPE. No absolute
WAPE threshold exists in the project, so none is invented. Status per horizon h (months after the last observed month):
  validated    beats M0 on at least MIN_TEST held-out (TEST) origins  (the report's bar: h18, 9 origins)
  indicative   beats M0 on 1 to MIN_TEST - 1 TEST origins
  outside      TEST origins exist and M0 is better
  insufficient no TEST origin; only origins inside the model-selection window were scored
  unvalidated  not scorable at all
Output: outputs/web/horizon_validation.json.  PYTHONPATH=src python src/web_export/build_horizon_validation.py [--check] [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "reports/forecast_validation_2026-12-13/horizon_validation.json"
OUT = ROOT / "outputs/web/horizon_validation.json"
MIN_TEST = 9
MAX_H = 60


def classify(test: dict | None, every: dict | None) -> str:
    if test and test["origins"] > 0:
        if not test["beats_m0"]:
            return "outside"
        return "validated" if test["origins"] >= MIN_TEST else "indicative"
    return "insufficient" if every and every["origins"] > 0 else "unvalidated"


def build() -> dict:
    raw = SRC.read_bytes()
    v = json.loads(raw)
    test, every, car = v["D_test_origins"]["_state"], v["D_all_origins"]["_state"], v["D_all_origins"]["car_private"]
    rows = []
    for h in range(1, MAX_H + 1):
        t, a, c = test.get(str(h)), every.get(str(h)), car.get(str(h))
        rows.append({"h": h, "status": classify(t, a),
                     "test": None if not t else {"origins": t["origins"], "wape": t["wape"], "m0_wape": t["m0_wape"], "bias": t["bias"]},
                     "all": None if not a else {"origins": a["origins"], "wape": a["wape"], "m0_wape": a["m0_wape"]},
                     "car_private_beats_m0": None if not c else c["beats_m0"]})
    return {"title": "Forecast reliability by planning horizon (statewide)", "data_last_month": v["data_last_month"], "rule": v["acceptance_rule"],
            "min_test_origins": MIN_TEST, "series": "statewide BEV registrations, deployed model (variant D)",
            "source": {"path": SRC.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(raw).hexdigest(), "generated": v["generated"],
                       "report": "reports/FORECAST_HORIZON_VALIDATION_2026-12-13.md"},
            "limits": ["Statewide only: segment and district-unit forecasts are scored separately; private cars stop beating repeat-last-year after 24 months.",
                       "TEST origins were examined once on 2026-12-10, so they are not an untouched holdout.",
                       "Validation ends at 33 months; nothing beyond it can be scored with the production window."],
            "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    data = (json.dumps(build(), ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    same = OUT.exists() and OUT.read_bytes() == data
    if a.check or (OUT.exists() and not same and not a.force):
        print("identical" if same else "differs or missing")
        return 0 if same else 1
    OUT.write_bytes(data)
    print(f"wrote {OUT.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
