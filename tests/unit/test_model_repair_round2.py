"""Regression tests for the round-2 model repair (issues A, C, D, F, G)."""

from __future__ import annotations

import copy
import math
import unittest

from evinfra.prediction import common as C
from evinfra.prediction import forecast as F
from evinfra.prediction import requirements as R

CFG = C.load_config()


class MetaIntervalTests(unittest.TestCase):
    def errs(self, scale_by_origin):
        out = {}
        for i, o in enumerate(C.month_range("2023-01", "2024-12")):
            s = scale_by_origin(i)
            for h in range(1, 13):
                out[(o, h)] = ((-1) ** (i + h) * s * math.sqrt(h), (-1) ** (i + h) * s * 0.5 * math.sqrt(h))
        return out

    def test_meta_uses_default_until_enough_resolved(self):
        e = self.errs(lambda i: 0.1)
        cal = F.meta_calibration(e, "2023-08", CFG)
        self.assertEqual(cal["candidate"], CFG["forecast"]["interval"]["meta"]["default"])

    def test_studentised_rescales_by_current_volatility(self):
        # volatility doubles in the second year: studentised quantiles follow today's volatility
        e = self.errs(lambda i: 0.05 if i < 12 else 0.1)
        cache = {}
        q = F.candidate_quantiles(e, "2025-01", "stud12", 0, cache)
        sigma = F._sigma(e, "2025-01", 12, cache)
        self.assertAlmostEqual(sigma, 0.1, places=6)
        self.assertGreater(q[2], 0)
        self.assertLess(q[0], 0)

    def test_unknown_candidate_is_an_error(self):
        with self.assertRaises(C.EngineError):
            F.candidate_quantiles({}, "2025-01", "xx3", 0, {})


class BulkEventTests(unittest.TestCase):
    def test_negative_binomial_quantile(self):
        # r = 1 is geometric: P(N <= k) = 1 - (1 - p)^(k + 1)
        self.assertEqual(F.nb_quantile(1.0, 0.5, 0.5), 0)
        self.assertEqual(F.nb_quantile(1.0, 0.5, 0.74), 1)
        self.assertEqual(F.nb_quantile(1.0, 0.5, 0.9), 3)

    class Inp:
        def __init__(self, rows):
            self.s35 = rows

    def rows(self, counts):
        months = C.month_range("2024-01", "2025-12")
        out = []
        for i, m in enumerate(months):
            for rto, c in counts(i).items():
                out.append({"rto_code": rto, "vehicle_class": "ADAPTED VEHICLE", "month_end_date": m + "-28", "bev_registrations": str(c)})
        return months, out

    def test_single_office_batch_is_one_event(self):
        months, rows = self.rows(lambda i: {"KA01": 2 if i % 2 else 0, "KA11": 150 if i in (20, 21) else 0})
        ev = F.bulk_events(self.Inp(rows), CFG, months, {"ADAPTED VEHICLE"})
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["rto"], ev[0]["months"], ev[0]["excess"]), ("KA11", [months[20], months[21]], 300.0))

    def test_smooth_series_is_not_decomposed(self):
        months, rows = self.rows(lambda i: {"KA01": 5, "KA11": 150 if i == 20 else 0})
        ys = [5.0 + (150.0 if i == 20 else 0.0) for i in range(len(months))]
        self.assertIsNone(F.bulk_event_model(self.Inp(rows), CFG, months, ys, {"ADAPTED VEHICLE"}))  # ADI = 1

    def test_event_band_keeps_order_and_adds_expected_volume(self):
        res = {"interval_method": "online_meta", "observed_cumulative_from_2022_01": 500,
               "interval_calibration": {"monthly_q": [-0.3, 0.0, 0.5], "cumulative_q": [-0.2, 0.0, 0.4]},
               "_events": {"rate": 1.5 / 57, "size": 371.0, "shape": 1.5, "months_observed": 57},
               "forecast": [{"month": C.month_add("2026-09", h), "horizon": h, "_p50": 5.0 + 1.5 / 57 * 371.0} for h in range(1, 52)]}
        F.apply_bands(res, CFG)
        for p in res["forecast"]:
            self.assertLessEqual(p["cum_p10"], p["cum_p50"])
            self.assertLessEqual(p["cum_p50"], p["cum_p90"])
        last = res["forecast"][-1]
        self.assertAlmostEqual(last["cum_p50"], 51 * round(5.0 + 1.5 / 57 * 371.0, 1), delta=0.1)  # sum of 1-dp monthly P50s
        self.assertGreater(last["cum_p90"] - last["cum_p50"], 371.0)  # at least one more event at P90


class EmpiricalBayesTests(unittest.TestCase):
    def test_pure_noise_shrinks_to_one(self):
        st = {u: {"_log": x, "_var": 1.0, "significant_factor": 1.0} for u, x in (("a", 0.1), ("b", -0.1))}
        F.eb_local_growth(st, CFG)
        self.assertEqual({v["eb_factor"] for v in st.values()}, {1.0})
        self.assertEqual({v["class"] for v in st.values()}, {"in line with the state"})

    def test_precise_signal_is_kept(self):
        st = {u: {"_log": x, "_var": 1e-6, "significant_factor": 1.0} for u, x in (("a", 0.3), ("b", -0.3), ("c", 0.0))}
        F.eb_local_growth(st, CFG)
        self.assertAlmostEqual(st["a"]["eb_factor"], math.exp(0.3), places=3)
        self.assertEqual((st["a"]["class"], st["b"]["class"]), ("gaining share", "losing share"))


class EquityPriorityTests(unittest.TestCase):
    def problem(self, b):
        from evinfra.prediction import planner as PL
        cands = [{"candidate_id": f"c{i}", "category": "C"} for i in range(2)]
        # c0 brings a populous partly served settlement closer; c1 reaches an under-served one
        cover = [{"corridor": [], "urban": [], "settlement": [], "access": [(0, 1.0)]},
                 {"corridor": [], "urban": [], "settlement": [1], "access": [(1, 9.0)]}]
        du = {"corridor": {}, "urban": {}, "settlement": {1: 1.0}, "equity_priority": b,
              "access": {"w": {0: 10.0, 1: 1.0}, "cur": {0: 5.0, 1: 10.0}}}
        return PL.Problem(cands, cover, du, {"corridor": 1.0, "urban": 1.0, "settlement": 1.0}, [1.0] * 2, [0.0] * 2, None)

    def test_zero_is_the_access_objective_and_one_is_coverage_only(self):
        from evinfra.prediction import planner as PL
        p0, p1, p5 = self.problem(0.0), self.problem(1.0), self.problem(0.5)
        self.assertEqual(p0.scale["settlement"], 0.0)
        self.assertEqual(p1.scale_access, 0.0)
        self.assertEqual(PL.greedy(p0, 1.0)["chosen"], [0])  # efficiency picks the access gain
        self.assertEqual(PL.greedy(p1, 1.0)["chosen"], [1])  # full equity picks the under-served settlement
        # 50%: each family carries half the settlement weight
        self.assertAlmostEqual(p5.objective([0]) + p5.objective([1]), 0.5 * (40 / 60) + 0.5 * (1 / 60) + 0.5)  # access total = 10 x 5 + 1 x 10

    def test_default_config_is_zero(self):
        self.assertEqual(CFG["planner"]["coverage"]["equity_priority"]["value"], 0.0)


class RequirementTests(unittest.TestCase):
    def test_unit_sum_does_not_net_across_units(self):
        site = {"access": "public_listed", "chargers": {"dc_car": 40}, "rated_kw": {"dc_car": 2400.0}, "unit_key": "A",
                "confidence": {"existence": 1.0, "public": 1.0}}
        fleet = {"car_private": 20000.0}
        cfg = copy.deepcopy(CFG)
        state = R.requirement_alloc({"car_private": 40000.0}, [site], cfg, "base", "central")["car"]["additional_chargers"]
        units = R.requirement_unit_sum({"A": fleet, "B": fleet}, {"A": [site], "B": []}, cfg, "base", "central")
        self.assertGreater(units["car"], state)
        self.assertEqual(units["units_short_car"], 1 if R.requirement_alloc(fleet, [site], cfg, "base", "central")["car"]["additional_chargers"] == 0 else 2)

    def test_inventory_check_flags_impossible_demand(self):
        def row(key, d, n):
            return {"unit_key": key, "demand_to_capacity_central": {"car": 0.5, "lev": d / max(n, 1)}, "last_12_months": 1000,
                    "next_12_months_p50": 1100, "compatible_chargers_listed": {"car": 5, "lev": 5},
                    "demand_kwh_day_base": {"car": 10.0, "lev": d},
                    "capacity_measures_central_kwh_day": {"car": {"nameplate": 100.0}, "lev": {"nameplate": n}}}
        rows = [row("A", 500.0, 100.0), row("B", 50.0, 100.0), row("C", 40.0, 100.0)]
        th = {k: v["value"] for k, v in CFG["region_states"]["thresholds"].items() if "value" in v}
        R.classify_region_states(rows, th)
        self.assertTrue(rows[0]["region_state"]["lev"]["state"].startswith("Unknown (listed inventory"))
        self.assertFalse(rows[1]["region_state"]["lev"]["state"].startswith("Unknown"))
        R.classify_region_states(rows, th | {"inventory_check": 0})
        self.assertFalse(rows[0]["region_state"]["lev"]["state"].startswith("Unknown"))


if __name__ == "__main__":
    unittest.main()
