"""Overhaul Portion 2: Impact tab (six tiles, E1-E10), map improvements, planning views and district budget planning.

Static checks plus the Node verification of the new engine outputs (tests/js/impact_check.mjs). Browser behaviour:
scripts/qa_portion2.mjs.
"""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = (ROOT / "src" / "engine" / "engine-core.js").read_text(encoding="utf-8")
TILES = (ROOT / "src" / "modules" / "impact-tiles.js").read_text(encoding="utf-8")
MAP = (ROOT / "src" / "modules" / "scenario-map.js").read_text(encoding="utf-8")
SW = (ROOT / "src" / "modules" / "scenario-workspace.js").read_text(encoding="utf-8")


class ImpactTabTests(unittest.TestCase):
    def test_six_tiles_and_no_kpi_cards(self):
        for t in ("t1(", "t2(", "t3(", "t4(", "t5(", "t6("):
            self.assertIn(f"function {t}", TILES)
        self.assertNotIn("KPI_DEFS.map", SW)

    def test_wording_rules(self):
        self.assertIn("Modelled, unvalidated: ", TILES)
        self.assertIn("not approved", TILES)
        self.assertIn("If sanctioned in", TILES)
        self.assertIn("not statutory or official deadlines", TILES)
        self.assertIn("Not a rerun", TILES)
        self.assertNotRegex(TILES, r"selected sites (are|become) operational")

    def test_engine_nodes_added_without_touching_existing_outputs(self):
        self.assertIn('node("trajectory"', ENGINE)
        self.assertIn('node("impact"', ENGINE)
        self.assertIn('"planner", "trajectory", "impact", "scope", "corridorPlan"]) out[n]', ENGINE)

    def test_stale_and_failed_states(self):
        for s in ('setImpactStatus("updating")', 'setImpactStatus("failed"', "stampOf(state.params)"):
            self.assertIn(s, SW)


class MapTests(unittest.TestCase):
    def test_semantic_palette_and_quantile_classes(self):
        self.assertIn("quantile classes (equal numbers of units)", MAP)
        self.assertNotIn("#3c8a4c", MAP)  # previous green magnitude ramp removed
        self.assertIn('case "demandCar"', MAP)
        self.assertIn('case "demandLev"', MAP)

    def test_dynamic_points_of_failure_clusters_labels(self):
        self.assertIn("function criticalSites(out, params)", MAP)
        self.assertNotIn("M.b.critical_sites) {", MAP)
        self.assertIn('kind: "cluster"', MAP)
        self.assertIn("function drawLabels", MAP)

    def test_views_tabs_and_caps(self):
        for v in ("highway", "plan", "eligibility", "feasibility", "district"):
            self.assertIn(f"{v}: [", SW)
        self.assertIn('["budget", "District budget"], ["highways", "Highways"]', SW)
        self.assertIn('id: "plan.unitCaps"', ENGINE)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class ImpactEngineTests(unittest.TestCase):
    def test_impact_outputs_match_independent_engine_runs(self):
        r = subprocess.run(["node", str(ROOT / "tests" / "js" / "impact_check.mjs")], capture_output=True, text=True, encoding="utf-8", timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        self.assertIn('"failed": 0', r.stdout)


if __name__ == "__main__":
    unittest.main()
