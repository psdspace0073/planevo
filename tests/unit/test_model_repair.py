"""Regression tests for the December 2026 model repair (issues A, B, E, G, H)."""

from __future__ import annotations

import copy
import math
import unittest

from evinfra.prediction import common as C
from evinfra.prediction import forecast as F
from evinfra.prediction import planner as PL
from evinfra.prediction import supply

CFG = C.load_config()


class IntervalTests(unittest.TestCase):
    def setUp(self):
        # origin -> horizon errors; targets 2024-02 .. 2024-13
        self.errs = {("2024-01", h): (0.1 * h, 0.05 * h) for h in range(1, 13)}
        self.errs |= {("2023-01", h): (-0.1 * h, -0.05 * h) for h in range(1, 13)}

    def test_pooled_quantiles_use_only_resolved_targets(self):
        # at origin 2024-03 only 2023-01 errors (targets 2023-02..2024-01) and 2024-01 h=1,2 are resolved
        q = F.pooled_quantiles(self.errs, "2024-03", 0)
        self.assertIsNotNone(q)
        resolved = [e[0] / math.sqrt(h) for (o, h), e in self.errs.items() if C.month_add(o, h) <= "2024-03"]
        self.assertEqual(len(resolved), 14)
        self.assertAlmostEqual(q[1], C.quantile(resolved, 0.5))
        self.assertIsNone(F.pooled_quantiles(self.errs, "2023-03", 0))  # fewer than MIN_POOL resolved

    def test_window_excludes_old_targets(self):
        q_all = F.pooled_quantiles(self.errs, "2025-06", 0)
        q_win = F.pooled_quantiles(self.errs, "2025-06", 12)
        self.assertIsNone(q_win)  # only 2024-01 targets after 2024-06: 7 < MIN_POOL
        self.assertIsNotNone(q_all)

    def test_interval_score(self):
        q = [-0.1, 0.0, 0.1]
        self.assertAlmostEqual(F.log_interval_score(q, 4, 0.0), 0.4)  # inside: width only (2 x 0.1 x 2)
        self.assertAlmostEqual(F.log_interval_score(q, 4, 0.3), 0.4 + 10 * 0.1)  # 0.1 above the bound, penalty 2/0.2

    def test_wls_reconcile_is_coherent_and_variance_weighted(self):
        tot, parts = F.wls_reconcile(100.0, {"a": 60.0, "b": 30.0}, {"_total": 4.0, "a": 4.0, "b": 2.0})
        self.assertAlmostEqual(tot, sum(parts.values()))
        self.assertAlmostEqual(tot, 100 - 10 * 4 / 10)
        self.assertAlmostEqual(parts["b"], 30 + 10 * 2 / 10)

    def test_apply_bands_ordered_and_held_beyond_horizon(self):
        res = {"interval_method": "pooled_sqrt_h", "observed_cumulative_from_2022_01": 1000,
               "interval_calibration": {"monthly_q": [-0.2, 0.0, 0.3], "cumulative_q": [-0.1, 0.0, 0.2]},
               "forecast": [{"month": C.month_add("2026-09", h), "horizon": h, "_p50": 100.0} for h in range(1, 52)]}
        F.apply_bands(res, CFG)
        for p in res["forecast"]:
            self.assertLessEqual(p["p10"], p["p50"])
            self.assertLessEqual(p["p50"], p["p90"])
            self.assertLessEqual(p["cum_p10"], p["cum_p50"])
            self.assertLessEqual(p["cum_p50"], p["cum_p90"])
        f = res["forecast"]
        self.assertEqual(f[11]["p90"], f[40]["p90"])  # monthly band held at its 12-month width
        cum = res["cumulative_registrations_at_horizon"]["2030-12"]
        self.assertEqual(cum["p50"], 1000 + 5100)

    def test_local_growth_significance(self):
        state = [1000.0] * 24
        flat = [100.0] * 24
        # round 2: local_growth gives the significance-gated factor; classes come from eb_local_growth
        self.assertEqual(F.local_growth(flat, state, 1.96)["significant_factor"], 1.0)
        lg = F.local_growth([50.0 + (t % 3) for t in range(12)] + [150.0 + (t % 3) for t in range(12)], state, 1.96)
        self.assertGreater(lg["t"], 1.96)
        self.assertGreater(lg["significant_factor"], 2.5)
        noisy = F.local_growth([100.0 + 40 * (-1) ** t for t in range(24)], state, 1.96)  # no share change
        self.assertEqual(noisy["significant_factor"], 1.0)


class PlannerAccessTests(unittest.TestCase):
    def problem(self):
        cands = [{"candidate_id": f"c{i}", "category": "C"} for i in range(3)]
        cover = [{"corridor": [], "urban": [], "settlement": [], "access": [(0, 2.0), (1, 4.0)]},
                 {"corridor": [], "urban": [], "settlement": [], "access": [(1, 1.0)]},
                 {"corridor": [], "urban": [], "settlement": [], "access": []}]
        du = {"corridor": {}, "urban": {}, "settlement": {}, "access": {"w": {0: 1.0, 1: 2.0}, "cur": {0: 10.0, 1: 5.0}}}
        return PL.Problem(cands, cover, du, {"corridor": 1.0, "urban": 1.0, "settlement": 1.0}, [1.0] * 3, [0.0] * 3, None)

    def test_objective_equals_greedy_gains(self):
        pb = self.problem()
        res = PL.greedy(pb, 2.0)
        self.assertEqual(res["chosen"], [0, 1])
        self.assertAlmostEqual(pb.objective(res["chosen"]), sum(res["gains"].values()))
        # max reduction = 1x10 + 2x5 = 20; site 0 gains 1x8 + 2x1 = 10, then site 1 gains 2x3 = 6
        self.assertAlmostEqual(pb.objective([0]), 10 / 20)
        self.assertAlmostEqual(pb.objective([0, 1]), 16 / 20)
        self.assertAlmostEqual(pb.objective([2]), 0.0)

    def test_single_site_objective_matches_gain(self):
        pb = self.problem()
        for i in range(3):
            self.assertAlmostEqual(pb.objective([i]), pb.gain(i, pb.start()))


class MatchingTests(unittest.TestCase):
    def cfg(self, rule):
        c = copy.deepcopy(CFG)
        c["supply"]["match_rule"]["value"] = rule
        return c

    def test_veto_blocks_co_located_competitors(self):
        a = [(12.97, 77.59)]
        b = [(12.97005, 77.59)]  # ~5.6 m away
        rel = {(0, 0): "different"}
        aware = supply.match_links(a, b, lambda i, j: rel[(i, j)], self.cfg("attribute_aware"), 0.1)
        dist = supply.match_links(a, b, lambda i, j: rel[(i, j)], self.cfg("distance_only"), 0.1)
        self.assertEqual(aware, {})
        self.assertIn(0, dist)

    def test_operator_agreement_links_and_unclear_falls_back_to_distance(self):
        a = [(12.97, 77.59), (12.98, 77.60)]
        b = [(12.97005, 77.59), (12.98005, 77.60)]
        rel = {(0, 0): "same", (1, 1): "unclear", (0, 1): "different", (1, 0): "different"}
        links = supply.match_links(a, b, lambda i, j: rel[(i, j)], self.cfg("attribute_aware"), 0.1)
        self.assertEqual({j: i for j, (i, _) in links.items()}, {0: 0, 1: 1})

    def test_operator_relation(self):
        self.assertEqual(supply.operator_relation(["Tata Power"], "Tata Power", "Hotel"), "same")
        self.assertEqual(supply.operator_relation(["Ather"], "Zeon Charging", "Paakashala"), "different")
        self.assertEqual(supply.operator_relation(["UJOY"], "Zeon Charging", "x"), "unclear")


if __name__ == "__main__":
    unittest.main()
