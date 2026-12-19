"""D7 (upgrade or build) and D10 (corridor planning) engine checks, and the licence guard on the distributable build."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NODE = shutil.which("node")
BUNDLE = ROOT / "outputs" / "dynamic" / "engine_bundle.json"


@unittest.skipUnless(NODE and BUNDLE.exists(), "node or bundle missing")
class PlanningOptionTests(unittest.TestCase):
    def test_independent_engine_checks(self):
        res = subprocess.run([NODE, "tests/js/d7_d10_check.mjs", "--json"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=600)
        out = json.loads(res.stdout)
        self.assertEqual(out["failures"], [])
        self.assertGreaterEqual(out["total"], 45)


@unittest.skipUnless(BUNDLE.exists(), "bundle missing")
class LicenceGuardTests(unittest.TestCase):
    def test_constituency_outlines_never_enter_the_distributable_site(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_site
        rel = build_site.BUNDLE
        if not json.loads(BUNDLE.read_text(encoding="utf-8")).get(build_site.RESTRICTED_LAYER):
            self.skipTest("this copy holds no S70 outlines (public repository)")
        text = build_site.build_database([rel])
        db = json.loads(text[text.index("window.VOLTPLAN_DB=") + len("window.VOLTPLAN_DB="):].rstrip().rstrip(";"))
        self.assertIsNone(json.loads(db["files"][rel])[build_site.RESTRICTED_LAYER])
        self.assertNotIn("Gundlupet", json.dumps(json.loads(db["files"][rel])["districts"]))


if __name__ == "__main__":
    unittest.main()
