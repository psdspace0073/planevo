"""Layered capacity model (energy.capacity_model): queueing, vehicle power, measures, bands and the study output."""

import copy
import json
import unittest

from evinfra.prediction import capacity_model_study as S
from evinfra.prediction import common as C
from evinfra.prediction import requirements as R

REQ = C.ROOT / "outputs/prediction/requirements.json"
STUDY = C.ROOT / "outputs/capacity/capacity_model_study.json"
SUPPLY = C.ROOT / "outputs/supply/supply_evidence_comparison.json"


class Queueing(unittest.TestCase):
    def test_erlang_c_known_values(self):
        self.assertAlmostEqual(R.erlang_c(1, 0.3), 0.3, places=12)  # M/M/1: P(wait) = rho
        self.assertAlmostEqual(R.erlang_c(2, 1.0), 1 / 3, places=12)  # textbook M/M/2 at 1 erlang

    def test_max_occupancy_inverts_erlang_c_and_pools(self):
        for p in (0.2, 0.3, 0.5):
            self.assertAlmostEqual(R.max_occupancy(1, p), p, places=9)
        rho = [R.max_occupancy(c, 0.3) for c in (1, 2, 4, 8, 16)]
        self.assertEqual(rho, sorted(rho))  # more guns, higher occupancy at the same wait
        self.assertAlmostEqual(R.erlang_c(4, rho[2] * 4), 0.3, places=6)
        self.assertEqual(R.max_occupancy(3, 0.0), 0.0)


class Measures(unittest.TestCase):
    cfg = C.load_config()

    def test_delivered_power_is_capped_by_vehicle_and_gun(self):
        dem = {"car_private": 1.0, "car_cab": 0.0}
        self.assertEqual(R.delivered_kw("dc_car", 60.0, ["car_private", "car_cab"], dem, self.cfg), 25)  # vehicle limits
        self.assertEqual(R.delivered_kw("dc_car", 20.0, ["car_private"], dem, self.cfg), 20)  # gun limits
        self.assertEqual(R.delivered_kw("dc_car", 0.0, ["car_private"], dem, self.cfg), 0.0)
        hi = copy.deepcopy(self.cfg)
        hi["energy"]["capacity_model"]["levels"]["power"] = "high"
        self.assertEqual(R.delivered_kw("dc_car", 60.0, ["car_private"], dem, hi), 60.0)  # null vehicle power = gun rating
        mix = R.delivered_kw("dc_car", 60.0, ["car_private", "car_cab"], {"car_private": 1.0, "car_cab": 1.0}, self.cfg)
        self.assertAlmostEqual(mix, 2 / (1 / 25 + 1 / 50))  # time-weighted (harmonic) mean

    def test_listing_weight_excludes_working_status(self):
        site = {"access": "public_listed", "confidence": {"existence": 0.9, "public": 0.9, "freshness": 0.5, "working": 0.7, "location": 0.8, "combined": 0.2268}}
        self.assertAlmostEqual(R.site_weight(site, self.cfg, "central"), 0.81)
        self.assertEqual(R.site_weight(site, self.cfg, "low"), 1.0)  # 0.81 >= low_min_weight 0.8
        prev = copy.deepcopy(self.cfg)
        prev["energy"]["capacity_model"]["value"] = "observed_utilisation"
        self.assertEqual(R.site_weight(site, prev, "central"), 0.2268)

    def test_bands(self):
        m = {"nameplate": 1000.0, "operational": 300.0, "practical": 150.0}
        self.assertEqual(R.capacity_band(301, m, self.cfg), "exceeds operational capacity")
        self.assertEqual(R.capacity_band(200, m, self.cfg), "above practical capacity")
        self.assertEqual(R.capacity_band(100, m, self.cfg), "within practical capacity")  # 10% of nameplate >= 9%
        self.assertEqual(R.capacity_band(50, m, self.cfg), "below viability utilisation")
        self.assertEqual(R.capacity_band(5, {"nameplate": 0.0, "operational": 0.0, "practical": 0.0}, self.cfg), "no compatible capacity listed")


class SavedOutputs(unittest.TestCase):
    req = json.loads(REQ.read_text(encoding="utf-8"))
    study = json.loads(STUDY.read_text(encoding="utf-8"))

    def test_engine_runs_layered_and_measures_are_ordered(self):
        self.assertEqual(self.req["capacity_model"]["value"], "layered")
        for hz, block in self.req["energy_requirement"].items():
            if hz.startswith("_"):
                continue
            for f in ("car", "lev"):
                m = block["base"][f]["measures"]
                self.assertLessEqual(m["practical_kwh_day"], m["operational_kwh_day"] + 0.1)
                self.assertLessEqual(m["operational_kwh_day"], m["nameplate_kwh_day"] + 0.1)
                self.assertAlmostEqual(block["base"][f]["allocated_capacity_kwh_day"], m["practical_kwh_day"], delta=0.11)

    def test_infeasible_demand_is_not_a_build_count(self):
        for hz, block in self.req["energy_requirement"].items():
            if hz.startswith("_"):
                continue
            for f in ("car", "lev"):
                m = block["base"][f]["measures"]
                if m["band"] == "exceeds operational capacity":
                    self.assertTrue(m["requirement_reading"].startswith("not a build count"))

    def test_config_constants_equal_the_study_derivation(self):
        d = self.study["derived_constants"]
        self.assertTrue(self.study["config_matches_derivation"])
        cfg = C.load_config()
        again = S.derive(cfg, d["segment_demand_mix_kwh_day"])
        self.assertEqual(again["peak_factor"], d["peak_factor"])
        self.assertEqual(again["e2w_public_power_kw"], cfg["energy"]["capacity_model"]["vehicle_power_kw"]["lev"]["two_wheeler"]["base"])

    def test_layered_model_reproduces_the_supply_evidence_run(self):
        # both studies run the current engine (layered capacity); before Dec 2026 the supply comparison predated the
        # layered model and this test compared it with observed_utilisation instead (issue J)
        lay = self.study["units"]["layered"]["requirement_car_family_base"]
        sup = json.loads(SUPPLY.read_text(encoding="utf-8"))["requirement_car_family_base"]["evidence"]
        self.assertEqual(lay["requirement_2027_12"], sup["requirement_2027_12"])
        self.assertEqual(lay["requirement_2030_12"], sup["requirement_2030_12"])

    def test_previous_capacity_contradicts_bescom_metered_energy(self):
        b = self.study["bescom_fy24_car_test"]
        self.assertLess(b["previous_capacity_to_metered_lt"], 1.0)  # 'capacity' below energy already metered
        self.assertGreater(b["layered_practical_to_metered_lt"], 1.0)

    def test_edge_cases_do_not_raise(self):
        for c in self.study["edge_cases"]:
            self.assertFalse(str(c["result"]).startswith("RAISES"), c)


if __name__ == "__main__":
    unittest.main()
