"""Portion 5: forecast reliability per horizon is derived from the backtest file by the stated rule, and the output is current."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from web_export import build_horizon_validation as H  # noqa: E402


class HorizonValidationTests(unittest.TestCase):
    def test_output_is_current_and_follows_the_rule(self):
        built = H.build()
        self.assertEqual(json.loads(H.OUT.read_text(encoding="utf-8")), built)
        for r in built["rows"]:
            t = r["test"]
            if r["status"] == "validated":
                self.assertTrue(t and t["origins"] >= H.MIN_TEST and t["wape"] < t["m0_wape"], r["h"])
            if r["status"] in ("insufficient", "unvalidated"):
                self.assertIsNone(t, r["h"])

    def test_classify(self):
        self.assertEqual(H.classify({"origins": 9, "beats_m0": True}, None), "validated")
        self.assertEqual(H.classify({"origins": 8, "beats_m0": True}, None), "indicative")
        self.assertEqual(H.classify({"origins": 20, "beats_m0": False}, None), "outside")
        self.assertEqual(H.classify(None, {"origins": 3}), "insufficient")
        self.assertEqual(H.classify(None, None), "unvalidated")

    def test_report_statuses_agree(self):
        rows = {r["h"]: r["status"] for r in H.build()["rows"]}
        self.assertEqual((rows[12], rows[18], rows[24], rows[30], rows[36]), ("validated", "validated", "indicative", "insufficient", "unvalidated"))


if __name__ == "__main__":
    unittest.main()
