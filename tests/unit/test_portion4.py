"""Portion 4: shared Simple/Analyst translation, decision support, assistant calculation parity, charger counts."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NODE = shutil.which("node")


@unittest.skipUnless(NODE and (ROOT / "outputs/dynamic/engine_bundle.json").exists(), "node or bundle missing")
class NodeChecks(unittest.TestCase):
    def run_node(self, script: str, least: int) -> None:
        res = subprocess.run([NODE, f"tests/js/{script}", "--json"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=600)
        out = json.loads(res.stdout)
        self.assertEqual(out["failures"], [])
        self.assertGreaterEqual(out["total"], least)

    def test_decision_support_and_simple_view(self):
        self.run_node("decision_support_check.mjs", 22)

    def test_assistant_gives_the_same_plan_as_manual_settings(self):
        self.run_node("assistant_parity.mjs", 42)


class SourceTests(unittest.TestCase):
    def test_charger_counts_come_from_the_held_files(self):
        res = subprocess.run([sys.executable, "src/web_export/build_charger_counts.py", "--check"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_no_key_or_html_injection_in_the_new_interface(self):
        for f in ("src/assistant/assistant-core.js", "src/modules/assistant-panel.js", "src/modules/simple-view-panel.js", "src/modules/decision-file.js", "src/modules/charger-counts.js"):
            js = (ROOT / f).read_text(encoding="utf-8")
            for bad in ("innerHTML", "insertAdjacentHTML", "API_KEY", "eval("):
                self.assertNotIn(bad, js, f)


if __name__ == "__main__":
    unittest.main()
