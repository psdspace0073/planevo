"""S46 demand evidence: estimators, config = evidence, baseline = the previous engine, fleet basis, browser parity.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_demand_evidence -v
"""

from __future__ import annotations

import copy
import csv
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

from evinfra.analysis import build_demand_evidence as M
from evinfra.prediction import common as C

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "configs" / "prediction_engine.json").read_text(encoding="utf-8"))
PARAMS = ROOT / CFG["inputs"]["S46_parameters"]
SUMMARY = ROOT / CFG["inputs"]["S46_summary"]
BUNDLE = ROOT / "outputs" / "dynamic" / "engine_bundle.json"
# bundle saved before the long-horizon trend correction (forecast.long_horizon_trend = compounding)
BUNDLE_COMPOUNDING = ROOT / "reports" / "long_horizon_correction_2026-12-13" / "before" / "engine_bundle.json"
NODE = shutil.which("node")
BASELINE_REV = "f3e0fad"  # last commit before S46 (energy factors and fleet proxy as previously assumed)


def git_json(rev: str, path: str) -> dict:
    return json.loads(subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT, capture_output=True, check=True, encoding="utf-8").stdout)


class EstimatorTests(unittest.TestCase):
    def test_binned_mean_edges_and_open_bin(self):
        lo, mid, hi = M.binned_mean([(0, 10, 0.5), (10, None, 0.5)])
        self.assertEqual((lo, mid, hi), (5.0, 10.0, 15.0))  # open bin 10..20 at OPEN_BIN_FACTOR 2
        lo, mid, hi = M.binned_mean([(0, 10, 1), (10, 20, 1)])  # shares renormalised
        self.assertEqual((lo, mid, hi), (5.0, 10.0, 15.0))

    def test_wilson_interval(self):
        lo, hi = M.wilson(84, 200)
        self.assertAlmostEqual(lo, 0.3537, places=4)
        self.assertAlmostEqual(hi, 0.4893, places=4)
        self.assertEqual(M.wilson(0, 10)[0], 0.0)

    def test_maker_names_normalise_across_sources(self):
        self.assertEqual(M.norm_maker("ATHER ENERGY LTD"), M.norm_maker("Ather Energy Limited"))
        self.assertEqual(M.norm_maker("OLA ELECTRIC TECHNOLOGIES PVT LTD"), M.norm_maker("OLA ELECTRIC TECHNOLOGIES PRIVATE LIMITED"))

    def test_survey_transcriptions_match_the_reports_own_sentences(self):
        d = M.DVKT
        self.assertAlmostEqual(sum(s for a, b, s in d["e_auto"]["bins"] if a >= 50 and b <= 120), 0.87)  # "87% of e-3Ws travelled between 50 and 120 km"
        self.assertAlmostEqual(sum(s for a, b, s in d["car_cab"]["bins"] if a >= 70), 0.81)  # "81% e-cars travelled more than 70 km"
        self.assertAlmostEqual(sum(s for a, b, s in d["two_wheeler_hire"]["bins"] if b <= 90), 0.90)  # "90% of e-2Ws travelled 90 km or less"
        for seg, c in M.CHARGING.items():
            if "n" in c and "public" in c:
                self.assertEqual(c["home"] + c["public"] + c["workplace"], c["n"], seg)


@unittest.skipUnless(PARAMS.exists() and SUMMARY.exists(), "S46 not built")
class EvidenceDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(csv.DictReader(open(PARAMS, encoding="utf-8")))
        cls.s = json.loads(SUMMARY.read_text(encoding="utf-8"))

    def test_config_values_are_the_s46_values(self):
        hb = next(v for v in CFG["scenario_variables"] if v["id"] == "home_charging_blocked")
        for r in self.rows:
            if r["parameter"].startswith("energy."):
                blk = CFG["energy"][r["parameter"].split(".")[1]][r["segment"]]
                got = (blk["low"], blk["base"], blk["high"])
            else:
                got = (hb["p_without_home"]["low"], hb["p_without_home"]["value"], hb["p_without_home"]["high"])
            self.assertEqual(got, (float(r["low"]), float(r["base"]), float(r["high"])), r["parameter"] + " " + r["segment"])
            self.assertLessEqual(float(r["low"]), float(r["base"]))
            self.assertLessEqual(float(r["base"]), float(r["high"]))
        self.assertEqual(len(self.rows), 16)

    def test_previous_assumptions_are_the_previous_engine(self):
        old = git_json(BASELINE_REV, "configs/prediction_engine.json")
        prev = CFG["energy"]["previous_assumptions"]
        for k in C.DEMAND_FACTORS:
            self.assertEqual(prev[k], old["energy"][k], k)
        old_hb = next(v for v in old["scenario_variables"] if v["id"] == "home_charging_blocked")
        self.assertEqual(prev["p_without_home"], old_hb["p_without_home"])
        swapped = C.apply_parameter_set(copy.deepcopy(CFG) | {"energy": {**copy.deepcopy(CFG["energy"]), "parameter_set": {**CFG["energy"]["parameter_set"], "value": "assumption"}}})
        self.assertEqual(swapped["energy"]["km_per_day"], old["energy"]["km_per_day"])

    def test_previous_columns_are_the_previous_assumptions(self):
        prev = CFG["energy"]["previous_assumptions"]
        for r in self.rows:
            if r["parameter"].startswith("energy."):
                old = prev[r["parameter"].split(".")[1]][r["segment"]]
                self.assertEqual((float(r["previous_low"]), float(r["previous_base"]), float(r["previous_high"])), (old["low"], old["base"], old["high"]), r["segment"])
                self.assertEqual(r["previous_basis"], old["basis"])
            else:
                self.assertEqual(float(r["previous_base"]), prev["p_without_home"]["value"])

    def test_segment_map_agrees_with_vahan_categories(self):
        checks = self.s["segments"]["category_checks_2022_01_to_2026_09"]
        self.assertEqual(len(checks), 5)
        for c in checks:
            self.assertLess(abs(c["relative_difference"]), 0.01, c["vahan_category"])
        self.assertEqual(self.s["segments"]["unmapped_classes"], [])

    def test_pre2022_stock_reconciles(self):
        pre = self.s["registered_stock_before_2022"]
        self.assertEqual(sum(pre["by_year"].values()), pre["statewide_total_2003_2021"])
        rows = list(csv.DictReader(open(ROOT / CFG["inputs"]["S46_pre2022_state"], encoding="utf-8")))
        self.assertEqual(sum(int(r["bev_registrations"]) for r in rows), pre["statewide_total_2003_2021"])
        self.assertTrue(all(r["month_end_date"] < "2022-01-01" for r in rows))
        for r in pre["office_reconciliation"]:  # offices summed vs statewide, per year 2012-2021
            self.assertLessEqual(abs(r["difference"]), max(25, 0.02 * r["statewide"]), r)

    def test_energy_per_km_matches_most_registrations(self):
        for seg, share in ((s, d["matched_share"]) for s, d in self.s["energy_per_km"].items()):
            self.assertGreater(share, 0.45 if seg == "two_wheeler_hire" else 0.85, seg)


@unittest.skipUnless(NODE and BUNDLE.exists() and PARAMS.exists(), "node, bundle or S46 missing")
class BrowserTests(unittest.TestCase):
    def test_baseline_combination_reproduces_the_previous_engine(self):
        old = git_json(BASELINE_REV, "outputs/prediction/requirements.json")
        end = max(k for k in old["energy_requirement"] if k[:2] == "20" and k < "2027")
        script = (
            "import { readFileSync } from 'node:fs';"
            "import { createEngine, kpis } from './src/engine/engine-core.js';"
            "const e = createEngine(JSON.parse(readFileSync(process.env.ENGINE_BUNDLE,'utf8')));"
            "const d = e.defaults(); const out = {};"
            "for (const [ps, fb] of [['assumption','since_2022'],['evidence','registered_stock'],['evidence','since_2022']]) {"
            " const prev = ps === 'assumption';"
            " const o = e.run({ ...d, 'demand.paramSet': ps, 'demand.fleetBasis': fb, 'supply.paramSet': prev ? 'assumption' : d['supply.paramSet'], 'cap.model': prev ? 'observed_utilisation' : d['cap.model'], 'demand.interval': prev ? 'empirical' : d['demand.interval'], 'cap.aggregation': prev ? 'state' : d['cap.aggregation'] }).out, k = kpis(o);"
            " out[ps + '|' + fb] = { car: o.statewide.now.car.demand, lev: o.statewide.now.lev.demand, req: k.requirement, fleet: k.horizonFleet, hz: o.statewide.horizon.car.demand }; }"
            "out.def = [d['demand.paramSet'], d['demand.fleetBasis']];"
            "console.log(JSON.stringify(out));"
        )

        def run(bundle):
            res = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                 timeout=600, env={**os.environ, "ENGINE_BUNDLE": str(bundle)})
            self.assertEqual(res.returncode, 0, res.stderr[-1500:])
            return json.loads(res.stdout)

        o = run(BUNDLE)
        self.assertEqual(o["def"], ["evidence", "registered_stock"])
        b = o["assumption|since_2022"]
        self.assertAlmostEqual(b["car"], old["energy_requirement"][end]["base"]["car"]["demand_kwh_day"], delta=0.1)
        self.assertAlmostEqual(b["lev"], old["energy_requirement"][end]["base"]["lev"]["demand_kwh_day"], delta=0.1)
        # 2027-12 is forecast month 15. With the compounding trend the previous forecast fleet reproduces exactly; the current
        # bundle uses the corrected private-car path (months 13+), so it must be lower.
        previous = old["energy_requirement"]["2027-12"]["base"]["car"]["demand_kwh_day"]
        self.assertLess(b["hz"], previous)
        if BUNDLE_COMPOUNDING.exists():
            self.assertAlmostEqual(run(BUNDLE_COMPOUNDING)["assumption|since_2022"]["hz"], previous, delta=0.1)
        # the requirement differs only through listed supply: attribute-aware matching (Dec 2026, supply.match_rule) no longer
        # merges co-located operators, which the browser cannot switch back (sites come from the bundle); more supply, lower need
        self.assertLessEqual(b["req"], old["requirement_car_family"]["base"]["requirement_2027_12"])
        self.assertGreaterEqual(b["req"], old["requirement_car_family"]["base"]["requirement_2027_12"] - 50)
        self.assertGreater(o["evidence|registered_stock"]["fleet"], o["evidence|since_2022"]["fleet"])  # pre-2022 stock added


if __name__ == "__main__":
    unittest.main()
