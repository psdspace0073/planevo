"""Dynamic scenario engine: bundle determinism, JS-vs-Python parity, interface contract.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_dynamic_engine -v

The browser engine (src/engine/engine-core.js) must reproduce the Python engine's saved outputs at
the baseline; tests/js/parity.mjs does the comparison in Node and is run here as a subprocess.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "outputs" / "dynamic" / "engine_bundle.json"
PRED = ROOT / "outputs" / "prediction"
NODE = shutil.which("node")


@unittest.skipUnless(BUNDLE.exists() and (PRED / "requirements.json").exists(), "bundle or engine outputs not built")
class BundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = json.loads(BUNDLE.read_text(encoding="utf-8"))

    def test_bundle_is_karnataka_only_and_complete(self):
        b = self.b
        self.assertEqual(len(b["units"]), 29)
        self.assertEqual(len(b["districts"]), 30)
        for block in ("sites", "candidates", "samples", "settlements"):
            lat = b[block]["columns"].index("lat")
            lon = b[block]["columns"].index("lon")
            for r in b[block]["rows"]:
                self.assertTrue(11.0 < r[lat] < 19.0 and 73.5 < r[lon] < 79.0, f"{block} point outside Karnataka bbox: {r[:3]}")
        self.assertNotIn("Telangana", json.dumps(b["units"]))

    def test_no_forbidden_fields(self):
        text = BUNDLE.read_text(encoding="utf-8")
        for bad in ("operational_status_confirmed", "uptime", "utilisation_observed", "is_operational"):
            self.assertNotIn(f'"{bad}"', text)

    def test_interval_study_is_honest(self):
        st = self.b["interval_study"]
        emp = st["methods"]["empirical_q10_q90"]
        self.assertEqual((emp["inside"], emp["evaluations"]), (81, 126), "must reproduce the previous engine's test F (64.3%)")
        chosen = st["methods"][st["chosen_for_dynamic_engine"]]
        self.assertEqual(st["chosen_for_dynamic_engine"], self.b["config"]["forecast"]["interval"]["method"]["value"])
        self.assertEqual(chosen["evaluations"], 126)  # same evaluation pairs as the previous method
        self.assertEqual(st["meets_register_target"], 0.75 <= chosen["coverage"] <= 0.85)
        exp = st["methods"]["pooled_level (experimental)"]  # experimental option: reproduces the 2026-12-10 interval study
        self.assertEqual((exp["inside"], exp["evaluations"]), (99, 126))
        self.assertNotEqual(st["chosen_for_dynamic_engine"], "pooled_level")  # never the default

    def test_bands_ordered_and_cumulative_monotone(self):
        rows = [r for seg in self.b["forecast"]["segments"].values() for r in seg["rows"]] + self.b["forecast"]["statewide_paths"]["rows"]
        for r in rows:
            for lo, mid, hi in ((1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12), (13, 14, 15), (16, 17, 18)):
                self.assertLessEqual(r[lo], r[mid] + 1e-6)
                self.assertLessEqual(r[mid], r[hi] + 1e-6)
        for seg in self.b["forecast"]["segments"].values():
            cum = [r[5] for r in seg["rows"]]
            self.assertEqual(cum, sorted(cum))  # cumulative P50 never falls


@unittest.skipUnless(NODE and BUNDLE.exists() and (PRED / "requirements.json").exists(), "node or outputs missing")
class ParityTests(unittest.TestCase):
    def test_browser_engine_matches_python_engine(self):
        res = subprocess.run([NODE, "tests/js/parity.mjs", "--json"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=900)
        out = json.loads(res.stdout)
        failed = [c for c in out["checks"] if not c["ok"]]
        self.assertEqual(failed, [], f"{len(failed)} parity checks failed")
        self.assertGreaterEqual(out["passed"], 50)
        budget = next(r for r in out["incremental"] if r["label"] == "budget 7500")
        # Overhaul Portion 2: the Impact-tab "impact" stage (E2-E9) follows the planner; no other stage may recompute
        self.assertEqual(budget["recomputed"], ["planner", "impact"], "a budget change must recompute the planner (and its Impact outputs) only")


class InterfaceTests(unittest.TestCase):
    def test_workspace_is_wired_and_safe(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="scenario-workspace"', html)
        self.assertIn('href="src/scenario-workspace.css"', html)
        self.assertIn("initScenarioWorkspace", (ROOT / "src" / "app.js").read_text(encoding="utf-8"))
        for f in ("src/modules/scenario-workspace.js", "src/modules/scenario-map.js", "src/engine/engine-core.js"):
            js = (ROOT / f).read_text(encoding="utf-8")
            self.assertNotIn("innerHTML", js, f"{f}: data must be inserted as text")
            for url in re.findall(r'"(/outputs/[^"]+)"', js):
                self.assertTrue((ROOT / url.lstrip("/")).exists(), f"{f} fetches missing {url}")

    @unittest.skipUnless(NODE, "node not found")
    def test_register_controls_exist_and_phases_follow_dependencies(self):
        script = (
            "import { readFileSync } from 'node:fs';"
            "import { createEngine } from './src/engine/engine-core.js';"
            "import { REGISTER } from './src/engine/register-coverage.js';"
            "const e = createEngine(JSON.parse(readFileSync('outputs/dynamic/engine_bundle.json','utf8')));"
            "const ids = new Set(e.PARAMS.map((p) => p.id));"
            "console.log(JSON.stringify({ n: REGISTER.length, missing: REGISTER.filter((r) => r[2] === 'control' && !ids.has(r[3])).map((r) => r[0]),"
            " kinds: [...new Set(REGISTER.map((r) => r[2]))] }));"
        )
        if not BUNDLE.exists():
            self.skipTest("bundle not built")
        res = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300)
        out = json.loads(res.stdout)
        self.assertEqual(out["n"], 82)
        self.assertEqual(out["missing"], [])
        self.assertLessEqual(set(out["kinds"]), {"control", "output", "readonly", "blocked"})


if __name__ == "__main__":
    unittest.main()
