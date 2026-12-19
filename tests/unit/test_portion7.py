"""Portion 7: P49 untagged fuel category and P62 district-unit floor in the Python planner (evinfra.prediction.planner).

Browser/Python parity of whole plans: outputs/dynamic/planner_variant_parity_python.json, compared by tests/js/portion7_check.mjs.
"""

from __future__ import annotations

import copy
import json
import unittest

from evinfra.prediction import common as C
from evinfra.prediction import planner as PL

CFG = C.load_config()
PARITY = C.ROOT / "outputs/dynamic/planner_variant_parity_python.json"


def cfg_with(**planner):
    c = copy.deepcopy(CFG)
    for k, v in planner.items():
        c["planner"][k] = {"value": v}
    return c


class _Problem:
    """Smallest stand-in for PL.Problem: each candidate covers its own item, gain = weight."""

    def __init__(self, cands, weights, costs):
        self.cands, self.w, self.costs = cands, weights, costs

    def start(self):
        return set()

    def gain(self, i, covered):
        return 0.0 if i in covered else self.w[i]


def cand(cid, unit):
    return {"candidate_id": cid, "unit_key": unit}


class SwitchTests(unittest.TestCase):
    def test_defaults_leave_the_planner_unchanged(self):
        self.assertEqual(PL.unit_floor(CFG), 0)
        self.assertEqual(PL.untagged_fuel_category(CFG), "C")
        self.assertNotIn("unit_floor", CFG["planner"])  # read with defaults: the config file and engine stamps are untouched

    def test_bad_values_are_refused(self):
        for v in (-1, 11, 2.5, True, "3"):
            with self.assertRaises(C.EngineError):
                PL.unit_floor(cfg_with(unit_floor=v))
        for v in ("A", "X", None):
            with self.assertRaises(C.EngineError):
                PL.untagged_fuel_category(cfg_with(untagged_fuel_category=v))

    def test_only_untagged_fuel_stations_take_the_assumed_category(self):
        rules = CFG["planner"]["category_rules"]
        self.assertEqual(PL.categorise("fuel", {}, rules), ("C", PL.UNTAGGED_FUEL_C))
        brand = next(iter(rules["psu_omc_brands"]))
        self.assertEqual(PL.categorise("fuel", {"brand": brand}, rules)[0], "B")
        self.assertEqual(PL.categorise("fuel", {"brand": "Shell"}, rules)[0], "C")
        self.assertIn("assumed", PL.UNTAGGED_FUEL_B)  # model-assigned, never presented as observed


class FloorTests(unittest.TestCase):
    def setUp(self):
        self.cands = [cand("c1", "u1"), cand("c2", "u1"), cand("c3", "u1"), cand("c4", "u2"), cand("c5", None)]
        self.pb = _Problem(self.cands, [1.0, 3.0, 2.0, 5.0, 9.0], [1.0, 1.0, 1.0, 1.0, 1.0])

    def test_zero_floor_adds_nothing_and_reports_nothing(self):
        self.assertEqual(PL.floor_picks(self.pb, [], 0, ["u1", "u2"]), [])
        self.assertIsNone(PL.floor_report(self.pb, [], 0, ["u1", "u2"]))

    def test_best_value_first_counting_sites_already_preselected(self):
        self.assertEqual(PL.floor_picks(self.pb, [], 2, ["u1", "u2"]), [1, 2, 3])
        self.assertEqual(PL.floor_picks(self.pb, [1], 2, ["u1", "u2"]), [2, 3])  # one u1 site already there (a back-up)

    def test_a_unit_without_enough_premises_is_reported_short_not_met(self):
        r = PL.floor_report(self.pb, [1, 2, 3], 2, ["u1", "u2"])
        u1, u2 = r["units"]
        self.assertEqual((u1["achieved"], u1["met"], u1["reason"]), (2, True, None))
        self.assertEqual((u2["achieved"], u2["met"]), (1, False))
        self.assertIn("only 1 eligible", u2["reason"])
        self.assertEqual(r["units_short"], 1)

    def test_a_unit_short_because_of_money_says_so(self):
        r = PL.floor_report(self.pb, [1], 2, ["u1"])
        self.assertEqual(r["units"][0]["reason"], "the budget ran out before the floor was reached")


@unittest.skipUnless(PARITY.exists(), "planner variants not built (python -m evinfra.prediction.planner_variant_parity)")
class SavedVariantTests(unittest.TestCase):
    def test_variants_cover_every_value_and_are_consistent(self):
        v = json.loads(PARITY.read_text(encoding="utf-8"))["variants"]
        self.assertTrue({"floor_3", "floor_10_budget_1000", "floor_3_budget_500", "fuel_b", "fuel_b_floor_3", "ladder_floor_3"} <= set(v))
        for name, r in v.items():
            self.assertEqual(r["sites"], len(r["chosen_candidate_ids"]), name)
            self.assertEqual(sum(r["categories"].values()), r["sites"], name)
            if r["floor"]:
                self.assertTrue(all(u["met"] == (u["achieved"] >= u["requested"]) and (u["met"] or u["reason"]) for u in r["floor"]["units"]), name)
        self.assertGreater(v["fuel_b"]["assumed_b"], 0)
        self.assertGreater(v["floor_3_budget_500"]["floor"]["units_short"], 0)
        self.assertEqual(v["floor_3"]["floor"]["units_short"], 0)


if __name__ == "__main__":
    unittest.main()
