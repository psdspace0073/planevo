"""Documentation drift gate: numbers marked in the delivery documents must equal engine outputs.

A marker follows the number it checks: `0.635<!--n:forecast.mean_mase:f3-->`. The key is a
dotted path into outputs/prediction/engine_summary.json (list items by index). Formats:
int (thousands separators), f1-f4 (decimals), pct0/pct1 (x100 with %), str (exact text).
"""

from __future__ import annotations

import json
import re
import unittest

from evinfra.prediction import common as C

DOCS = ("MODEL_AND_METHODOLOGY.md", "FINAL_IMPLEMENTATION_AND_VERIFICATION_REPORT.md", "README.md",
        "TESTING_AND_VALIDATION.md", "ARCHITECTURE.md", "PREDICTION_ENGINE_GAP_CLOSURE_REPORT.md")
MARK = re.compile(r"([\w.,%\-]+?)\**<!--n:([\w.\-]+):(\w+)-->")


def lookup(data, key):
    for part in key.split("."):
        data = data[int(part)] if isinstance(data, list) else data[part]
    return data


def render(value, fmt: str) -> str:
    if fmt == "int":
        return f"{round(value):,}"
    if fmt.startswith("pct"):
        return f"{100 * value:.{int(fmt[3:])}f}%"
    if fmt.startswith("f"):
        return f"{value:.{int(fmt[1:])}f}"
    if fmt == "str":
        return str(value)
    raise ValueError(f"unknown format {fmt}")


SUMMARY = C.OUT_DIR / "engine_summary.json"


@unittest.skipUnless(SUMMARY.exists(), "engine outputs not built")
class DocNumberTests(unittest.TestCase):
    def test_marked_numbers_match_engine_outputs(self):
        summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
        checked = 0
        for name in DOCS:
            path = C.ROOT / name
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            for m in MARK.finditer(text):
                shown, key, fmt = m.group(1), m.group(2), m.group(3)
                expected = render(lookup(summary, key), fmt)
                self.assertEqual(shown, expected, f"{name}: {key} shows {shown}, outputs say {expected}")
                checked += 1
        self.assertGreater(checked, 20, "too few marked numbers found; markers may be malformed")

    def test_render_formats(self):
        self.assertEqual(render(1315310.0, "int"), "1,315,310")
        self.assertEqual(render(0.3043, "pct1"), "30.4%")
        self.assertEqual(render(0.63496, "f3"), "0.635")
        self.assertEqual(render("FAIL", "str"), "FAIL")


if __name__ == "__main__":
    unittest.main()
