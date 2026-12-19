"""S48 supply evidence: rated kW, availability, matching radius, lifecycle, transcribed measurements, browser parity.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_supply_evidence -v
"""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from evinfra.analysis import build_supply_evidence as M
from evinfra.prediction import common as C
from evinfra.prediction import supply

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "configs" / "prediction_engine.json").read_text(encoding="utf-8"))
S48 = ROOT / "data" / "processed" / "S48_summary.json"
BUNDLE = ROOT / "outputs" / "dynamic" / "engine_bundle.json"
NODE = shutil.which("node")
BASELINE_REV = "f3e0fad"


def git_json(rev: str, path: str) -> dict:
    return json.loads(subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT, capture_output=True, check=True, encoding="utf-8").stdout)


class RuleTests(unittest.TestCase):
    def test_rated_ranges_follow_the_standards(self):
        self.assertEqual(supply.rated_range("LEV AC Charge point", CFG), (0, 7))
        self.assertEqual(supply.rated_range("LEV DC Charge Point (IS-17017-2-6)", CFG), (0, 12))
        self.assertEqual(supply.rated_range("CCS-II", CFG), (25, 250))
        self.assertEqual(supply.rated_range("Bharat DC-001", CFG), (10, 15))
        self.assertEqual(supply.rated_range("Bharat AC-001", CFG), (3, 10))
        self.assertIsNone(supply.rated_range("Unknown plug", CFG))

    def test_lifecycle_never_claims_operation_without_evidence(self):
        base = {"access": "public_listed", "ocm_reported_status": None}
        self.assertEqual(supply.lifecycle(base), "listed (unverified)")
        self.assertEqual(supply.lifecycle({**base, "ocm_reported_status": "Operational"}), "listed (unverified)")
        self.assertEqual(supply.lifecycle({**base, "ocm_reported_status": "Not Operational"}), "reported not operational (crowd)")
        self.assertEqual(supply.lifecycle({**base, "access": "restricted"}), "listed, restricted access")

    def test_pair_labels_use_operators_not_place_names(self):
        self.assertEqual(M.label_pair({"jio-bp"}, {"Reliance BP"}, {"jio-bp"}, "Jio BP Hub"), "same")
        self.assertEqual(M.label_pair({"bpcl"}, {"BPCL"}, {"statiq"}, "Nagalakshmi Fuel Station"), "same")
        self.assertEqual(M.label_pair({"ather"}, {"Ather"}, {"zeon"}, "GT World Mall"), "different")
        self.assertEqual(M.label_pair(set(), {"UJOY"}, {"zeon"}, "x"), "unclear")

    def test_transcribed_bescom_figures_reproduce_the_stated_rate(self):
        for k in ("LT-6(c)", "LT-6(c) under HT"):
            v = M.BESCOM_FY24[k]
            self.assertAlmostEqual(v["revenue_cr"] / v["sales_mu"] * 10, v["stated_arr_rs_per_unit"], delta=0.01)


@unittest.skipUnless(S48.exists(), "S48 not built")
class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = json.loads(S48.read_text(encoding="utf-8"))

    def test_availability_config_equals_the_karnataka_evidence(self):
        a, av = self.s["availability"], CFG["energy"]["availability"]
        self.assertEqual((av["low"], av["base"], av["high"]), (round(a["karnataka_low"], 4), a["karnataka_pooled"], round(a["karnataka_high"], 4)))
        omc = next(r for r in a["records"] if r["id"] == "omc_ka_2026-03")
        self.assertEqual((omc["operational"], omc["stations"]), (2039, 2400))

    def test_previous_supply_values_are_the_previous_engine(self):
        old = git_json(BASELINE_REV, "configs/prediction_engine.json")
        self.assertEqual(CFG["energy"]["previous_supply_assumptions"]["availability"], old["energy"]["availability"])
        self.assertEqual(CFG["energy"]["previous_supply_assumptions"]["charger_kw_basis"], "class")

    def test_matching_radius_is_the_validated_one(self):
        self.assertEqual(self.s["matching"]["chosen"]["radius_m"], CFG["supply"]["match_radius_m"]["value"])
        rows = list(csv.DictReader(open(ROOT / "data/processed/S48_match_validation.csv", encoding="utf-8")))
        f1 = {int(r["radius_m"]): float(r["f1"]) for r in rows if r["source"] == "OCM"}
        self.assertEqual(max(f1, key=f1.get), 100)

    def test_ratings_agree_with_ocm_kw_for_dc_cars(self):
        dc = self.s["rating_agreement_bee_vs_ocm"]["dc_car"]
        self.assertGreaterEqual(dc["share"], 0.85)
        self.assertGreaterEqual(dc["site_class_pairs"], 50)

    def test_lifecycle_counts_cover_every_site(self):
        rows = list(csv.DictReader(open(ROOT / "data/processed/S48_site_lifecycle.csv", encoding="utf-8")))
        self.assertEqual(sum(self.s["lifecycle_counts"].values()), len(rows))
        self.assertNotIn("operational", {r["lifecycle"] for r in rows})


@unittest.skipUnless(NODE and BUNDLE.exists(), "node or bundle missing")
class BrowserTests(unittest.TestCase):
    def test_previous_supply_set_changes_capacity_only_through_kw_and_availability(self):
        script = (
            "import { readFileSync } from 'node:fs';"
            "import { createEngine } from './src/engine/engine-core.js';"
            "const e = createEngine(JSON.parse(readFileSync('outputs/dynamic/engine_bundle.json','utf8')));"
            "const d = e.defaults(); const ev = e.run(d).out, pr = e.run({ ...d, 'supply.paramSet': 'assumption' }).out;"
            "console.log(JSON.stringify({ def: d['supply.paramSet'], ev: ev.statewide.now.car.capacity, pr: pr.statewide.now.car.capacity,"
            " dem: [ev.statewide.now.car.demand, pr.statewide.now.car.demand] }));"
        )
        res = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=600)
        self.assertEqual(res.returncode, 0, res.stderr[-1500:])
        o = json.loads(res.stdout)
        self.assertEqual(o["def"], "evidence")
        self.assertEqual(o["dem"][0], o["dem"][1])  # demand never depends on the supply set
        self.assertNotEqual(o["ev"], o["pr"])


if __name__ == "__main__":
    unittest.main()
