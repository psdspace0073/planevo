"""Overhaul Portion 1: portal restructure, workspace consolidation and design-system layer.

Static checks of index.html / src plus the Node check that the integrated operator economics reproduce the former
calculator. Browser behaviour is covered by scripts/qa_portion1.mjs.
"""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "index.html").read_text(encoding="utf-8")
APP = (ROOT / "src" / "app.js").read_text(encoding="utf-8")
SW = (ROOT / "src" / "modules" / "scenario-workspace.js").read_text(encoding="utf-8")


class PortalStructureTests(unittest.TestCase):
    def test_section_order_and_removals(self):
        ids = re.findall(r'<section class="[^"]*" id="([^"]+)"', PAGE)
        order = [i for i in ids if i in ("home", "overview-previews", "scenario-workspace", "evidence-data")]
        self.assertEqual(order, ["home", "overview-previews", "scenario-workspace", "evidence-data"])
        for removed in ("platform", "approach", "modules", "workspace", "bee-map-module", "site-selection-module",
                        "prediction-engine-module", "financial-model-module", "demand-chart", "gap-concentration", "charging-map-frame"):
            self.assertNotIn(f'id="{removed}"', PAGE, removed)

    def test_evidence_and_data_holds_relocated_parts_and_caveats(self):
        start = PAGE.index('id="evidence-data"')
        block = PAGE[start:]
        for part in ("evidence-module", "demand-rto-rows", "gap-quality", "gap-district-rows", "gap-record-rows", "data-quality-module"):
            self.assertIn(part, block, part)
        self.assertIn("No records is not no infrastructure", block)
        self.assertIn("Listed is not operational", block)

    def test_overview_has_no_sample_values_and_reads_the_engine(self):
        self.assertNotIn("Sample value", PAGE)
        overview = (ROOT / "src" / "modules" / "overview.js").read_text(encoding="utf-8")
        self.assertIn("ev:workspace-ready", overview)
        self.assertIn("ev:workspace-ready", SW)
        self.assertIn("initOverview", APP)

    def test_held_maps_are_kept_not_mounted(self):
        for f in ("src/modules/bee-inventory.js", "src/modules/site-selection.js", "outputs/maps/karnataka_bee_inventory_map.html"):
            self.assertTrue((ROOT / f).exists(), f)
        self.assertNotIn("initBeeInventoryModule(", APP)


class WorkspaceConsolidationTests(unittest.TestCase):
    def test_tabs_and_panels(self):
        # 2026-12-14: one navigation above the map (seven sibling views); the former below-map views live inside Portfolio and
        # Geographic distribution with their old keys; the four tabs removed in Portion 1 stay removed
        self.assertIn('const GROUPS_NAV = [["portfolio", "Portfolio", [["sites", "Planned sites"], ["interventions", "Upgrade or build"]]],', SW)
        self.assertIn('["geography", "Geographic distribution", [["units", "District units"], ["budget", "District budget"], ["highways", "Highways"], ["escom", "ESCOM and town"]]],', SW)
        self.assertIn('["finance", "Financial plan"], ["compare", "Compare plans", null, compareBtn], ["plans", "Saved plans", null, plansBtn], ["decision", "Decision file"], ["lookup", "Intelligence lookup", null, lookupBtn]];', SW)
        self.assertNotIn('"Portfolio sites"]', SW)
        for gone in ('"register", "Register coverage"', '"validation", "Forecast & validation"', '"scenarios", "Saved scenarios"', '"history", "Change history"]'):
            self.assertNotIn(gone, SW)
        for needed in ('panelBtn("plans", "Saved plans")', 'panelBtn("history", "History")', "Advanced validation & reliability", "importPlan", "exportSitesCSV", "unitComparison"):
            self.assertIn(needed, SW)

    def test_register_kept_as_internal_documentation(self):
        reg = (ROOT / "src" / "engine" / "register-coverage.js").read_text(encoding="utf-8")
        self.assertGreaterEqual(reg.count('["'), 82)
        self.assertNotIn("register-coverage.js\";", SW.split("// The 82-entry")[0])

    def test_failed_recalculation_is_never_shown_as_current(self):
        self.assertIn("Recalculation failed", SW)
        self.assertRegex(SW, r"try \{ r = engine\.run\(state\.params\); \} catch")

    def test_static_evidence_labelled_and_stamp_checked(self):
        ev = (ROOT / "src" / "modules" / "workspace-evidence.js").read_text(encoding="utf-8")
        self.assertIn("config_sha256", ev)
        self.assertIn("Pre-registered verdict", ev)
        self.assertIn("STATIC · DEFAULT CONFIGURATION", SW)
        self.assertIn("LIVE · ON DEMAND", SW)
        self.assertNotIn("innerHTML", ev)

    def test_migrated_modules_removed(self):
        self.assertFalse((ROOT / "src" / "modules" / "prediction-engine.js").exists())
        self.assertFalse((ROOT / "src" / "modules" / "financial-model.js").exists())


class DesignSystemTests(unittest.TestCase):
    CSS = (ROOT / "src" / "design-system.css").read_text(encoding="utf-8")

    def test_brand_tokens(self):
        for token in ("--color-navy: #101827", "--color-graphite: #1D2B3D", "--color-cobalt: #4B78B8", "--color-copper: #D98558",
                      "--color-cobalt-600: #3F67A0", "--color-cloud: #F5F7FA", "--radius-md: 6px", "--motion-base: 220ms"):
            self.assertIn(token, self.CSS)

    def test_no_hex_colours_outside_the_token_block(self):
        root_end = self.CSS.index("}", self.CSS.index(":root {"))
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,6}\b", self.CSS[root_end:]), [])

    def test_legacy_green_names_remapped(self):
        self.assertIn("--forest: var(--color-cobalt-600)", self.CSS)
        self.assertIn("src/design-system.css", PAGE)
        self.assertIn("src/design-system.css", (ROOT / "scripts" / "build_site.py").read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "node not installed")
class OperatorEconomicsTests(unittest.TestCase):
    def test_integrated_calculator_matches_former_calculator_and_engine(self):
        r = subprocess.run(["node", str(ROOT / "tests" / "js" / "operator_economics_check.mjs")], capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        self.assertIn('"failed": 0', r.stdout)


if __name__ == "__main__":
    unittest.main()
