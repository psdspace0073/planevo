"""Long-horizon correction of M3 (forecast.long_horizon_trend): reports/LONG_HORIZON_FORECAST_CORRECTION_2026-12-13.md."""

from __future__ import annotations

import copy
import json
import math
import unittest

from evinfra.prediction import common as C
from evinfra.prediction import forecast as F

CFG = C.load_config()
BEFORE = C.ROOT / "reports/long_horizon_correction_2026-12-13/before/demand_forecast.json"


class M3LinearAfterTests(unittest.TestCase):
    def setUp(self):
        self.months = C.month_range("2022-01", "2026-09")
        self.y = [50 * math.exp(0.04 * t) * (1.3 if m.endswith("-03") else 1.0) for t, m in enumerate(self.months)]

    def test_first_year_unchanged_then_constant_yearly_increment(self):
        exp, lin = F.m3_loglinear(self.y, self.months, 51), F.m3_loglinear(self.y, self.months, 51, 12)
        self.assertEqual(exp[:12], lin[:12])
        for k in range(12):
            steps = [lin[k + 12 * (j + 1)] - lin[k + 12 * j] for j in range((51 - k - 1) // 12)]
            for s in steps:  # the increment is the one fitted for the last exponential year
                self.assertAlmostEqual(s, exp[k] * (1 - math.exp(-12 * 0.04)), places=4)
        self.assertLess(lin[-1], exp[-1])

    def test_falling_trend_is_left_alone_and_stays_positive(self):
        y = [5000 * math.exp(-0.05 * t) for t in range(len(self.months))]
        self.assertEqual(F.m3_loglinear(y, self.months, 51), F.m3_loglinear(y, self.months, 51, 12))

    def test_unknown_option_is_an_error(self):
        cfg = copy.deepcopy(CFG)
        cfg["forecast"]["long_horizon_trend"]["value"] = "typo"
        with self.assertRaises(C.EngineError):
            F.model_functions(cfg)


class SavedForecastTests(unittest.TestCase):
    """Saved outputs before and after: only months 13+ move, and the affected segments are labelled provisional."""

    @classmethod
    def setUpClass(cls):
        if not BEFORE.exists():
            raise unittest.SkipTest("preserved previous forecast not present")
        cls.old = json.loads(BEFORE.read_text(encoding="utf-8"))
        cls.new = json.loads((C.OUT_DIR / "demand_forecast.json").read_text(encoding="utf-8"))

    def test_validated_months_models_and_backtests_identical(self):
        pairs = [(self.old["statewide"], self.new["statewide"])] + [(v, self.new["segments"][k]) for k, v in self.old["segments"].items()]
        for a, b in pairs:
            self.assertEqual(a["forecast"][:12], b["forecast"][:12], a["series"])
            for key in ("selected_model", "backtest_scores", "interval_calibration"):
                self.assertEqual(a[key], b[key], a["series"])
        self.assertEqual(self.old["statewide"]["range_honesty"], self.new["statewide"]["range_honesty"])

    def test_only_car_and_auto_use_m3_and_are_labelled(self):
        t = self.new["long_horizon_trend"]
        self.assertEqual(sorted(t["segments"]), ["car_private", "e_auto"])
        self.assertEqual((t["method"], t["status"]), ("linear_after_validated", "provisional"))
        self.assertIn("pending", t["validation"])
        self.assertNotIn("M3", self.new["statewide"]["selected_model"])

    def test_segments_still_sum_to_the_state(self):
        for i, p in enumerate(self.new["statewide"]["forecast"]):
            self.assertAlmostEqual(p["p50"], sum(s["forecast"][i]["p50"] for s in self.new["segments"].values()), delta=1.0)


if __name__ == "__main__":
    unittest.main()
