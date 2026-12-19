"""P1_P2_TRACEABILITY.md stays complete and honest: every P1/P2 question once, allowed statuses, real parameters and tests."""

from __future__ import annotations

import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATUSES = ("Implemented", "Partially implemented", "Specified, not implemented", "Blocked", "Unsupported")


def rows(text: str, columns: int) -> list[list[str]]:
    out = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in text.splitlines() if re.match(r"\| [A-K]\d+ \|", ln)]
    return [r for r in out if len(r) == columns]


def coverage(matrix: list[list[str]]) -> str:
    lines = ["| Status | P1 | P2 | Total |", "|---|---|---|---|"]
    for s in STATUSES:
        n = Counter(r[1] for r in matrix if r[9] == s)
        lines.append(f"| {s} | {n['P1']} | {n['P2']} | {sum(n.values())} |")
    n = Counter(r[1] for r in matrix)
    return "\n".join([*lines, f"| **All** | **{n['P1']}** | **{n['P2']}** | **{len(matrix)}** |"])


class TraceabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / "P1_P2_TRACEABILITY.md").read_text(encoding="utf-8")
        cls.matrix = rows(cls.text, 11)

    def test_every_p1_p2_question_once_with_its_priority(self):
        officer = rows((ROOT / "OFFICER_QUESTIONS_AND_PRODUCT_GAPS.md").read_text(encoding="utf-8"), 5)
        want = {r[0]: p for r in officer if (p := r[2].replace("*", "")) in ("P1", "P2")}
        self.assertEqual(Counter(r[0] for r in self.matrix), Counter(want.keys()))
        self.assertEqual({r[0]: r[1] for r in self.matrix}, want)

    def test_statuses_tests_and_parameters_are_real(self):
        engine = (ROOT / "src/engine/engine-core.js").read_text(encoding="utf-8")
        tests = dict(re.findall(r"`([\w-]+)` = `([^`]+)`", self.text))
        for path in tests.values():
            self.assertTrue((ROOT / path).exists(), path)
        for r in self.matrix:
            self.assertIn(r[9], STATUSES, r[0])
            for p in re.findall(r"`([\w.]+)`", r[4]):
                self.assertIn(f'id: "{p}"', engine, f"{r[0]}: {p}")
            named = [t.strip() for t in r[8].split(",") if t.strip() != "—"]
            self.assertLessEqual(set(named), set(tests), r[0])
            if r[9] == "Implemented":
                self.assertTrue(named and r[7] != "—", f"{r[0]} is called implemented without a view or a test")
            else:
                self.assertNotEqual(r[10], "—", f"{r[0]}: say what is missing")

    def test_coverage_table_matches_the_rows(self):
        self.assertIn(coverage(self.matrix), self.text)


if __name__ == "__main__":
    unittest.main()
