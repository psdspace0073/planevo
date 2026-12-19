"""Geography & access and planning, siting & grid evidence (S54-S61): config equals the evidence builds."""

from __future__ import annotations

import csv
import json
import unittest

from evinfra.prediction import common as C
from evinfra.prediction import costing
from evinfra.prediction import gaps as G

PROCESSED = C.ROOT / "data" / "processed"
S56 = PROCESSED / "S56_summary.json"
S57 = PROCESSED / "S57_summary.json"
S57_ITEMS = PROCESSED / "S57_escom_sr_2025_26_items.csv"
S57_CONFIGS = PROCESSED / "S57_site_configurations_bescom.csv"


def cfg() -> dict:
    return json.loads(C.CONFIG_PATH.read_text(encoding="utf-8"))


@unittest.skipUnless(S56.exists(), "S56 not built")
class RoadNetworkEvidenceTests(unittest.TestCase):
    def test_detour_factor_equals_routed_calibration(self):
        s = json.loads(S56.read_text(encoding="utf-8"))["calibrated_detour_factor"]
        d = cfg()["access"]["detour_factor"]
        self.assertEqual(d["value"], s["value"])
        self.assertEqual(d["sensitivity"], [s["p25"], s["value"], s["p75"]])
        self.assertEqual(d["previous_value"], 1.3)

    def test_oneway_halving_only_for_paired_carriageways(self):
        c = cfg()
        self.assertEqual(c["norms"]["oneway_centreline_factor"]["applies_to"], "paired")

        def way(i, coords, ow):
            return {"properties": {"@id": f"way/{i}", "ref": "NH 48", "highway": "trunk", "oneway": ow},
                    "geometry": {"type": "LineString", "coordinates": coords}}
        # two carriageways 25 m apart running opposite ways, plus a lone one-way street far away
        roads = [way(1, [[77.0, 12.0], [77.0, 12.02]], "yes"),
                 way(2, [[77.00023, 12.02], [77.00023, 12.0]], "yes"),
                 way(3, [[77.5, 12.5], [77.5, 12.52]], "yes")]
        s = G.road_samples(roads, c)
        by_way = {}
        for x in s:
            by_way.setdefault(x["way"], []).append(x["len_km"] / x["raw_len_km"])
        self.assertTrue(all(abs(r - 0.5) < 1e-9 for r in by_way["way/1"] + by_way["way/2"]))
        self.assertTrue(all(abs(r - 1.0) < 1e-9 for r in by_way["way/3"]))


@unittest.skipUnless(S57.exists(), "S57 not built")
class PlanningGridEvidenceTests(unittest.TestCase):
    def test_site_configuration_is_bescom_configuration_1(self):
        rows = list(csv.DictReader(S57_CONFIGS.read_text(encoding="utf-8").splitlines()))
        c1 = next(r for r in rows if r["configuration"] == "1")
        self.assertEqual(c1["connected_kw"], "84")
        sc = cfg()["planner"]["site_configuration"]
        self.assertEqual(sc["evse"], [{"type": "CCS-II 60 kW", "count": 1}, {"type": "LEVDC/LECCS 12 kW", "count": 2}])
        self.assertEqual(sc["transformer_kva"], int(c1["transformer_kva"]))
        self.assertEqual(sum(int(t["type"].split()[-2]) * t["count"] for t in sc["evse"]), 84)

    def test_sr_upstream_values_equal_s57(self):
        items = {r["key"]: float(r["inr_lakh"]) for r in csv.DictReader(S57_ITEMS.read_text(encoding="utf-8").splitlines())}
        sr = cfg()["costing"]["upstream_escom_sr_2025_26"]
        for kva, key in (("100", "dtc_100kva"), ("250", "dtc_250kva"), ("500", "css_500kva"), ("1000", "css_1000kva")):
            self.assertEqual(sr["transformer_inr_lakh"][kva], items[key])
        self.assertEqual(sr["line_11kv_overhead_inr_lakh_per_km"], items["line_11kv_oh"])
        s = json.loads(S57.read_text(encoding="utf-8"))
        self.assertEqual(sr["deposit_multiplier"], s["escom_sr_2025_26"]["deposit_contribution_multiplier"]["non_government"])
        self.assertEqual(sr["max_kw_per_kva"], s["site_configurations"]["max_kw_per_kva"])

    def test_sr_upstream_estimate(self):
        c = cfg()
        sr = c["costing"]["upstream_escom_sr_2025_26"]
        up, kva = costing.upstream_estimate(c, 84)
        expect = sr["deposit_multiplier"] * (sr["transformer_inr_lakh"]["100"] + sr["extension_km"]["value"] * sr["line_11kv_overhead_inr_lakh_per_km"])
        self.assertAlmostEqual(up, expect, places=9)
        self.assertEqual(kva, 100)
        self.assertEqual(costing.upstream_estimate(c, 204)[1], 250)
        self.assertEqual(costing.upstream_estimate(c, 360)[1], 500)
        self.assertEqual(costing.upstream_estimate(c, 840)[1], 1000)
        site = costing.site_cost(c, "C")
        self.assertAlmostEqual(site["upstream_estimate"], round(up, 4), places=4)
        old = json.loads(json.dumps(c))
        old["costing"]["upstream_basis"]["value"] = "bee_2022_placeholder"
        self.assertEqual(costing.site_cost(old, "C")["upstream_estimate"], c["costing"]["upstream_placeholder_inr_lakh"]["up_to_100kW"])

    def test_intercity_norm_not_attributed_to_policy(self):
        ic = cfg()["norms"]["intercity_fast_km"]
        self.assertEqual(ic["basis"], "secondary_report_unverified")
        s = json.loads(S57.read_text(encoding="utf-8"))["policy_and_budget"]["intercity_50km"]["found_in"]
        self.assertEqual(s, {"S33": [], "S55": []})

    def test_rto_directory_matches_crosswalk_codes(self):
        r = json.loads(S57.read_text(encoding="utf-8"))["rto_directory"]
        self.assertEqual(r["directory_codes"], r["crosswalk_codes"])
        self.assertEqual(r["in_directory_not_in_crosswalk"], [])
        self.assertEqual(r["in_crosswalk_not_in_directory"], [])

    def test_budget_evidence_is_announcement_only(self):
        b = cfg()["planner"]["budgets_inr_lakh"]
        self.assertEqual(b["value"], 5000)
        self.assertEqual(b["basis"], "planner_input")
        self.assertEqual(b["evidence"]["karnataka_budget_2026_27_para_325"]["stage"], "announced")


if __name__ == "__main__":
    unittest.main()
