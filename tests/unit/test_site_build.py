"""Self-contained site build: one page, one database, no separate pages.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_site_build -v

Browser check of the built site: node scripts/qa_site.mjs
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)


class SiteBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build_site.build(include_restricted=False)  # the shareable default, whatever this machine's .env opts in to
        cls.db = json.loads(cls.files["voltplan-data.js"].decode("utf-8").split("window.VOLTPLAN_DB=", 1)[1].rstrip().rstrip(";"))

    def test_database_holds_every_file_the_site_reads_unchanged(self):
        for path in ("outputs/dynamic/engine_bundle.json", "outputs/web/observed_demand.json", "outputs/financial_model/scenario_model.json", "outputs/prediction/engine_summary.json", "outputs/prediction/decision_support.json"):
            self.assertIn(path, self.db["files"])
        # Overhaul Portion 1: the two stand-alone map pages are on hold (not mounted), so the site no longer ships them
        for path in ("outputs/maps/karnataka_bee_inventory_map.html", "outputs/maps/karnataka_ev_charging_map_redesign.html"):
            self.assertNotIn(path, self.db["files"])
        for path, digest in self.db["sha256"].items():
            self.assertEqual(digest, build_site.sha256((ROOT / path).read_bytes()), path)
            if path == build_site.BUNDLE:  # identical except the one layer whose licence does not allow redistribution (S70)
                shipped, source = json.loads(self.db["files"][path]), json.loads((ROOT / path).read_text(encoding="utf-8"))
                self.assertIsNone(shipped.pop(build_site.RESTRICTED_LAYER))
                source.pop(build_site.RESTRICTED_LAYER)
                self.assertEqual(shipped, source, path)
            elif not path.endswith(".html"):
                self.assertEqual(self.db["files"][path], (ROOT / path).read_bytes().decode("utf-8"), path)

    def test_private_build_keeps_assembly_outlines_only_when_asked(self):
        # opt-in (EVINFRA_DIST_INCLUDE_ASSEMBLY / --include-assembly): the bundle ships unchanged, outlines included
        if not json.loads((ROOT / build_site.BUNDLE).read_text(encoding="utf-8")).get(build_site.RESTRICTED_LAYER):
            self.skipTest("this copy holds no S70 outlines (public repository)")
        files = build_site.build(include_restricted=True)
        db = json.loads(files["voltplan-data.js"].decode("utf-8").split("window.VOLTPLAN_DB=", 1)[1].rstrip().rstrip(";"))
        shipped = json.loads(db["files"][build_site.BUNDLE])
        self.assertTrue(shipped.get(build_site.RESTRICTED_LAYER))
        self.assertEqual(shipped, json.loads((ROOT / build_site.BUNDLE).read_text(encoding="utf-8")))

    def test_page_is_one_file_with_no_separate_pages_or_root_paths(self):
        page = self.files["index.html"].decode("utf-8")
        self.assertNotIn('type="module"', page)
        self.assertNotIn("data-dev-only", page)  # the double-click redirect would send dist/ to itself
        self.assertIsNone(re.search(r'(href|src)="/(?!/)', page))
        self.assertNotIn('target="_blank" rel="noopener">Open full map', page)
        self.assertNotRegex(page, r'<iframe[^>]* src="')
        self.assertEqual(len(re.findall(r'data-db-src="outputs/maps/', page)), 0)  # held map frames are not mounted (Portion 1)

    def test_stadia_key_is_built_into_the_bee_map_only_when_configured(self):
        files = ["outputs/maps/karnataka_bee_inventory_map.html"]
        with_key = build_site.build_database(files, key="abc-123_TESTKEY")
        self.assertIn('window.EVINFRA_BASEMAP_CONFIG={stadiaApiKey:\\"abc-123_TESTKEY\\"};', with_key)
        self.assertNotIn('src=\\"basemap_config.js\\"', with_key)  # the 404-ing key-file tag is replaced
        without = build_site.build_database(files)
        self.assertNotIn("EVINFRA_BASEMAP_CONFIG={", without)
        self.assertNotIn('src=\\"basemap_config.js\\"', without)

    def test_build_is_reproducible(self):
        again = build_site.build(include_restricted=False)  # same setting as setUpClass, whatever this machine's .env opts in to
        self.assertEqual(sorted(again), sorted(self.files))
        self.assertTrue(all(again[k] == self.files[k] for k in again), [k for k in again if again[k] != self.files[k]])  # names only: a byte diff of the bundle takes minutes

    @unittest.skipUnless(shutil.which("node"), "node not found")
    def test_bundle_is_valid_javascript(self):
        with tempfile.TemporaryDirectory() as tmp:
            js = Path(tmp) / "app.bundle.js"
            js.write_bytes(self.files["app.bundle.js"])
            res = subprocess.run([shutil.which("node"), "--check", str(js)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
