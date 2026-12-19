"""Portion 8: candidate premise taxonomy (P64, S72 commercial hosts) and officer locks (P65), Python side.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_portion8 -v
"""

from __future__ import annotations

import copy
import json
import unittest
from collections import Counter

from evinfra.prediction import common as C
from evinfra.prediction import eligibility as EL
from evinfra.prediction import planner as PL

CFG = C.load_config(C.CONFIG_PATH)
S72 = C.ROOT / CFG["inputs"]["S72_commercial_premises"]
PARITY = C.ROOT / "outputs/dynamic/portion8_parity_python.json"


class Taxonomy(unittest.TestCase):
    def test_default_is_the_four_round1_types(self):
        self.assertEqual(CFG["planner"]["premise_types"]["value"], ["fuel", "parking", "bus_station", "government"])

    def test_each_kind_has_one_type(self):
        kinds = Counter(k for t in CFG["planner"]["premise_types"]["types"].values() for k in t["kinds"])
        self.assertEqual([k for k, n in kinds.items() if n > 1], [])

    def test_government_kinds_match_category_a_rule(self):
        self.assertEqual(CFG["planner"]["premise_types"]["types"]["government"]["kinds"], CFG["planner"]["category_rules"]["govt_amenities_category_a"])

    def test_legacy_kgis_key_and_previous_switch(self):
        c = copy.deepcopy(CFG)
        c["planner"]["premise_types"]["value"] = ["fuel", "kgis_public"]
        self.assertEqual(PL.selected_types(c), {"fuel", "kgis_public", "kgis_bus", "rail_metro", "depot"})
        c["planner"]["premise_types"]["value"] = ["fuel"]
        c["planner"]["candidate_sources"]["value"] = "osm_and_kgis_public"
        self.assertEqual(PL.selected_types(c), {"fuel", "kgis_bus", "rail_metro", "depot"})

    def test_commercial_category_is_c_with_a_clause(self):
        cc = CFG["planner"]["premise_types"]["commercial_category"]
        self.assertEqual(cc["value"], "C")
        self.assertIn("S52", cc["source"])


class S72Dataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(S72.read_text(encoding="utf-8"))
        cls.props = [f["properties"] for f in cls.doc["features"]]

    def test_every_premise_type_is_in_the_taxonomy(self):
        kinds = set(PL.premise_type_of(CFG))
        self.assertTrue({p["premise_type"] for p in self.props} <= kinds)

    def test_ids_unique_and_coordinates_in_karnataka_bbox(self):
        self.assertEqual(len({p["premise_id"] for p in self.props}), len(self.props))
        for f in self.doc["features"]:
            lon, lat = f["geometry"]["coordinates"]
            self.assertTrue(73.9 < lon < 78.7 and 11.4 < lat < 18.6, (lon, lat))

    def test_counts_and_left_out_are_recorded(self):
        self.assertEqual(sum(self.doc["counts"].values()), len(self.props))
        self.assertTrue(any(k.startswith("no size evidence") for k in self.doc["left_out"]))

    def test_nothing_invented(self):
        for p in self.props:
            self.assertEqual(p["ownership"], "private_commercial")
            self.assertIn("presumed", p["ownership_basis"])
            self.assertNotIn("footfall", p)
            if p["footprint_m2"] is not None:
                self.assertGreater(p["footprint_m2"], 0)


class Eligibility(unittest.TestCase):
    rx = EL.compile_rules(CFG["planner"]["eligibility"])

    def test_open_commercial_is_eligible_gated_is_unconfirmed(self):
        for k in ("mall", "market", "retail_centre", "wayside"):
            self.assertEqual(EL.classify(k, {"name": "X"}, None, self.rx)[0], "eligible", k)
        for k in ("hotel", "office_park"):
            self.assertEqual(EL.classify(k, {"name": "X Tech Park Campus"}, None, self.rx)[:2], ("unconfirmed", "private_host_access"), k)

    def test_private_access_tag_and_restricted_land_still_exclude(self):
        self.assertEqual(EL.classify("mall", {"name": "X", "access": "private"}, None, self.rx)[0], "excluded")
        self.assertEqual(EL.classify("market", {"name": "X"}, "defence", self.rx)[0], "excluded")


@unittest.skipUnless(PARITY.exists(), "run python -m evinfra.prediction.portion8_parity first")
class PlannerVariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = json.loads(PARITY.read_text(encoding="utf-8"))["variants"]

    def test_default_has_no_commercial_site_and_all_types_adds_them(self):
        self.assertFalse(any(x.startswith("KA-COMM-") for x in self.v["default"]["chosen_candidate_ids"]))
        self.assertTrue(any(x.startswith("KA-COMM-") for x in self.v["all_types"]["chosen_candidate_ids"]))
        self.assertGreater(self.v["all_types"]["pool"], self.v["default"]["pool"])

    def test_commercial_only_is_commercial(self):
        self.assertTrue(all(x.startswith("KA-COMM-") for x in self.v["commercial_only"]["chosen_candidate_ids"]))

    def test_locks(self):
        v = self.v["lock_mall_and_exclude_two"]
        self.assertEqual(len(v["locked_planned"]), 1)
        self.assertFalse(set(v["browser"]["plan.locks"]["excluded"]) & set(v["chosen_candidate_ids"]))
        self.assertEqual(self.v["lock_mall_type_not_selected"]["locked_planned"], [])
        self.assertEqual(len(self.v["lock_mall_type_not_selected"]["warned_ids"]), 1)
        self.assertEqual(self.v["lock_hotel_access_unconfirmed"]["locked_planned"], [])
        over = self.v["locks_over_budget"]
        self.assertLessEqual(over["public_cost_inr_lakh"], 100)
        self.assertTrue(over["warned_ids"])


if __name__ == "__main__":
    unittest.main()
