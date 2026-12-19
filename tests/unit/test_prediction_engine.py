"""Unit, mathematical, statistical, geospatial and adversarial tests for evinfra.prediction.

All tests here use synthetic inputs and the standard library only; they do not need data/.
Run: PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_prediction_engine -v
"""

from __future__ import annotations

import copy
import itertools
import math
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from evinfra.prediction import common as C
from evinfra.prediction import costing as COST
from evinfra.prediction import forecast as F
from evinfra.prediction import gaps as G
from evinfra.prediction import geo
from evinfra.prediction import national as N
from evinfra.prediction import planner as PL
from evinfra.prediction import requirements as R
from evinfra.prediction import supply as SUP

CFG = C.load_config()


def site(i, lat, lon, classes=("dc_car",), grade="B", access="public_listed"):
    cls = list(classes)
    return {"site_id": f"S{i}", "lat": lat, "lon": lon, "classes": cls, "grade": grade, "access": access,
            "car_capable": any(c in SUP.CAR_CLASSES for c in cls), "dc_car": "dc_car" in cls,
            "chargers": {c: 1 for c in cls}, "connectors": {c: 1 for c in cls}, "unit_key": "U",
            "census_code": "1", "ocm_reported_status": None, "dc_rows_ge_heavy_duty": 0}


# ---------------------------------------------------------------------------- geometry
class GeoTests(unittest.TestCase):
    def test_haversine_matches_independent_formula(self):
        # spherical law of cosines as an independent implementation
        def slc(a, b, c, d):
            p1, p2, dl = math.radians(a), math.radians(c), math.radians(d - b)
            return geo.EARTH_RADIUS_KM * math.acos(
                min(1, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)))
        for a, b, c, d in [(12.9716, 77.5946, 12.2958, 76.6394), (15.0, 75.0, 16.0, 75.0), (11.5, 74.0, 18.4, 78.5)]:
            self.assertAlmostEqual(geo.haversine_km(a, b, c, d), slc(a, b, c, d), delta=slc(a, b, c, d) * 1e-3)
        self.assertAlmostEqual(geo.haversine_km(15, 75, 16, 75), math.pi * geo.EARTH_RADIUS_KM / 180, places=6)
        self.assertEqual(geo.haversine_km(14, 76, 14, 76), 0.0)

    def test_spatial_index_matches_brute_force_and_respects_max_km(self):
        rng = random.Random(7)
        pts = [(rng.uniform(11.5, 18.5), rng.uniform(74, 78.5)) for _ in range(800)]
        pts += [(12.97 + rng.uniform(-0.05, 0.05), 77.59 + rng.uniform(-0.05, 0.05)) for _ in range(800)]
        idx = geo.SpatialIndex(pts)
        for _ in range(120):
            q = (rng.uniform(11.5, 18.5), rng.uniform(74, 78.5))
            d, i = min((geo.haversine_km(q[0], q[1], p[0], p[1]), j) for j, p in enumerate(pts))
            hit = idx.nearest(q[0], q[1], 1000)
            self.assertEqual(hit[0], i)
            self.assertAlmostEqual(hit[1], d, places=9)
            # regression: the nearest search must never return a point beyond max_km
            small = idx.nearest(q[0], q[1], max_km=0.1)
            self.assertTrue(small is None or small[1] <= 0.1)
            within = sorted(j for j, _ in idx.within(q[0], q[1], 25))
            self.assertEqual(within, sorted(j for j, p in enumerate(pts) if geo.haversine_km(q[0], q[1], p[0], p[1]) <= 25))

    def test_empty_index(self):
        idx = geo.SpatialIndex([])
        self.assertIsNone(idx.nearest(12, 77))
        self.assertEqual(idx.within(12, 77, 10), [])

    def test_walk_pieces_preserve_length_and_order(self):
        coords = [[77.0, 12.0], [77.01, 12.0], [77.05, 12.03], [77.2, 12.1]]
        pieces = G.walk_pieces(coords, 1.0)
        self.assertAlmostEqual(sum(p[2] for p in pieces), geo.line_length_km(coords), places=6)
        for a, b in itertools.pairwise(pieces):
            self.assertAlmostEqual(a[1][0], b[0][0], places=9)  # consecutive pieces share endpoints
        self.assertTrue(all(0.5 <= p[2] <= 1.5 for p in pieces))
        self.assertEqual(G.walk_pieces([[77, 12], [77, 12]], 1.0), [])

    def test_grid_cell_round_trip(self):
        for lat, lon in [(12.97, 77.59), (17.3, 76.8), (11.9, 75.1)]:
            cell = geo.grid_cell(lat, lon, 1.0)
            clat, clon = geo.cell_centre(cell, 1.0)
            self.assertEqual(geo.grid_cell(clat, clon, 1.0), cell)
            self.assertLess(geo.haversine_km(lat, lon, clat, clon), 0.75)


# ---------------------------------------------------------------------------- statistics helpers
class StatsTests(unittest.TestCase):
    def test_quantile_spearman_jaccard(self):
        self.assertEqual(C.quantile([1, 2, 3, 4], 0.5), 2.5)
        self.assertEqual(C.quantile([5], 0.9), 5)
        self.assertAlmostEqual(C.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(C.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertIsNone(C.spearman([1, 1, 1], [1, 2, 3]))
        self.assertEqual(C.jaccard({1, 2}, {2, 3}), 1 / 3)
        self.assertEqual(C.jaccard(set(), set()), 1.0)
        with self.assertRaises(C.EngineError):
            C.quantile([], 0.5)

    def test_ols_recovers_known_coefficients(self):
        x = [[1.0, float(t), float(t % 3)] for t in range(20)]
        y = [2 + 0.5 * r[1] - 1.5 * r[2] for r in x]
        b = F.ols(x, y)
        for got, want in zip(b, [2, 0.5, -1.5]):
            self.assertAlmostEqual(got, want, places=9)

    def test_month_helpers(self):
        self.assertEqual(C.month_add("2024-11", 3), "2025-02")
        self.assertEqual(C.month_add("2024-01", -1), "2023-12")
        self.assertEqual(C.month_diff("2026-09", "2027-12"), 15)
        self.assertEqual(len(C.month_range("2022-01", "2026-09")), 57)


# ---------------------------------------------------------------------------- forecasting
def synthetic(n=57, start="2022-01", growth=0.02, seed=3, noise=0.0):
    rng = random.Random(seed)
    months = C.month_range(start, C.month_add(start, n - 1))
    season = [1.0, 0.8, 1.2, 0.9, 0.95, 1.0, 1.0, 1.05, 1.0, 1.25, 1.0, 0.85]
    y = [1000 * math.exp(growth * t) * season[int(m[5:7]) - 1] * (1 + noise * rng.uniform(-1, 1)) for t, m in enumerate(months)]
    return months, y


class ForecastTests(unittest.TestCase):
    def test_seasonal_naive_repeats_last_year(self):
        months, y = synthetic()
        self.assertEqual(F.m0_seasonal_naive(y, months, 12), y[-12:])
        self.assertEqual(F.m0_seasonal_naive(y, months, 13)[12], y[-12])

    def test_linear_and_loglinear_are_exact_on_their_own_processes(self):
        months = C.month_range("2022-01", "2025-12")
        lin = [100 + 5 * t for t in range(len(months))]
        for k, v in enumerate(F.m5_linear(lin, months, 6), 1):
            self.assertAlmostEqual(v, 100 + 5 * (len(months) - 1 + k), places=6)
        months, y = synthetic(n=48, noise=0.0)
        truth = synthetic(n=60, noise=0.0)[1][48:]
        for got, want in zip(F.m3_loglinear(y, months, 12), truth):
            self.assertAlmostEqual(got / want, 1.0, places=6)

    def test_models_return_positive_finite_forecasts(self):
        months, y = synthetic(noise=0.1)
        for name, fn in F.model_functions(CFG).items():
            fc = fn(y, months, 24)
            self.assertEqual(len(fc), 24, name)
            self.assertTrue(all(math.isfinite(v) and v >= 0 for v in fc), name)

    def test_sparse_series_do_not_crash(self):
        months = C.month_range("2022-01", "2026-09")
        y = [0.0] * 30 + [float(t % 3) for t in range(27)]
        for name, fn in F.model_functions(CFG).items():
            fc = fn(y, months, 12)
            self.assertTrue(all(math.isfinite(v) for v in fc), name)

    def test_rolling_backtest_never_uses_future_data(self):
        months, y = synthetic(noise=0.05)
        models = F.model_functions(CFG)
        origins = C.month_range("2024-09", "2025-09")
        rows = F.rolling_backtest(months, y, origins, 12, models)
        self.assertEqual(len(rows), 13 * 12 * len(models))
        for r in rows:
            self.assertEqual(r["train_last_month"], r["origin"])
            self.assertGreater(r["target_month"], r["origin"])
        # poisoning every value after an origin must not change that origin's forecasts
        o = "2024-12"
        cut = months.index(o) + 1
        y2 = y[:cut] + [v * 50 for v in y[cut:]]
        a = {(r["model"], r["horizon"]): r["forecast"] for r in F.rolling_backtest(months, y, [o], 12, models)}
        b = {(r["model"], r["horizon"]): r["forecast"] for r in F.rolling_backtest(months, y2, [o], 12, models)}
        self.assertEqual(a, b)

    def test_mase_and_selection(self):
        months, y = synthetic(noise=0.03)
        scale = F.mase_scale(y)
        self.assertAlmostEqual(scale, sum(abs(y[t] - y[t - 12]) for t in range(12, len(y))) / (len(y) - 12))
        rows = F.rolling_backtest(months, y, C.month_range("2024-09", "2025-09"), 12, F.model_functions(CFG))
        sel = F.select(rows, months, y, C.month_range("2024-09", "2025-09"))
        self.assertIn(sel["selected"], set(F.MODEL_NAMES) | {f"ENS({a}+{b})" for a in F.MODEL_NAMES for b in F.MODEL_NAMES})
        best = min(v["mean_mase"] for v in sel["scores"].values())
        chosen = sel["ensemble_candidate"]["score"]["mean_mase"] if sel["selected"].startswith("ENS") else sel["scores"][sel["selected"]]["mean_mase"]
        self.assertLessEqual(chosen, best + 1e-12)

    def test_bands_are_ordered_and_widen_beyond_validated_horizon(self):
        eq = {h: {"q10": -0.1 - 0.01 * h, "q50": 0.0, "q90": 0.1 + 0.01 * h, "n": 13} for h in range(1, 13)}
        b12 = F.band(100, 12, eq, 12)
        b24 = F.band(100, 24, eq, 12)
        self.assertLess(b12["p10"], b12["p50"])
        self.assertLess(b12["p50"], b12["p90"])
        self.assertGreater(b24["p90"] - b24["p10"], b12["p90"] - b12["p10"])

    def test_insufficient_history_is_a_clear_error(self):
        months, y = synthetic(n=30, start="2024-01")
        with self.assertRaises(C.EngineError):
            F.forecast_series("short", months, y, CFG, F.model_functions(CFG))

    def test_absent_s35_cells_are_published_zeros_not_missing(self):
        rows = [{"month_end_date": "2022-01-31", "rto_code": "KA1", "vehicle_class": "MOTOR CAR", "bev_registrations": "3"},
                {"month_end_date": "2022-03-31", "rto_code": "KA1", "vehicle_class": "MOTOR CAR", "bev_registrations": "2"}]
        months, y = F.monthly_series(rows)
        self.assertEqual(months, ["2022-01", "2022-02", "2022-03"])
        self.assertEqual(y, [3.0, 0.0, 2.0])


# ---------------------------------------------------------------------------- supply
class SupplyTests(unittest.TestCase):
    def test_connector_classes(self):
        self.assertEqual(SUP.bee_class("CCS-II", CFG), "dc_car")
        self.assertEqual(SUP.bee_class("Bharat DC-001", CFG), "legacy_dc")
        self.assertEqual(SUP.bee_class("Type-II AC", CFG), "ac_car")
        self.assertEqual(SUP.bee_class("LEV AC Charge point", CFG), "lev")
        self.assertEqual(SUP.bee_class("something new", CFG), "unknown")

    def test_mutual_links_are_within_radius_and_one_to_one(self):
        a = [(12.0, 77.0), (12.0, 77.01), (13.0, 77.0)]
        b = [(12.0003, 77.0), (12.0, 77.0102), (13.5, 77.0)]
        links = SUP._mutual_links(a, b, 0.1)
        self.assertEqual({j: i for j, (i, _) in links.items()}, {0: 0, 1: 1})
        self.assertTrue(all(d <= 0.1 for _, d in links.values()))
        self.assertEqual(len({i for i, _ in links.values()}), len(links))

    def test_supply_filter_excludes_restricted_and_respects_grade(self):
        sites = [site(1, 12, 77), site(2, 12, 77.1, access="restricted"), site(3, 12, 77.2, ("lev",), grade="A")]
        self.assertEqual([s["site_id"] for s in SUP.supply_filter(sites, "all_public")], ["S1", "S3"])
        self.assertEqual([s["site_id"] for s in SUP.supply_filter(sites, "dc_car")], ["S1"])
        self.assertEqual([s["site_id"] for s in SUP.supply_filter(sites, "all_public", grade_a_only=True)], ["S3"])
        with self.assertRaises(C.EngineError):
            SUP.supply_filter(sites, "nonsense")


# ---------------------------------------------------------------------------- gaps (property tests)
def corridor_samples(n=60, lat=13.0, lon0=76.0, step=0.009):
    return [{"corridor": "NH1", "lat": lat, "lon": lon0 + i * step, "len_km": 1.0, "raw_len_km": 1.0,
             "piece": ((lat, lon0 + i * step), (lat, lon0 + (i + 1) * step)), "way": "w"} for i in range(n)]


class GapTests(unittest.TestCase):
    def test_adding_a_site_never_lengthens_corridor_gap(self):
        samples = corridor_samples()
        rng = random.Random(11)
        sites = []
        prev = sum(s["len_km"] for s, g in zip(samples, G.corridor_gaps(samples, sites, 20, 1.0)["gap"]) if g)
        self.assertAlmostEqual(prev, 60.0)
        for i in range(8):
            sites.append(site(i, 13.0 + rng.uniform(-0.005, 0.005), 76.0 + rng.uniform(0, 0.55)))
            cur = sum(s["len_km"] for s, g in zip(samples, G.corridor_gaps(samples, sites, 20, 1.0)["gap"]) if g)
            self.assertLessEqual(cur, prev + 1e-9)
            prev = cur

    def test_site_off_corridor_does_not_count(self):
        samples = corridor_samples()
        far = [site(1, 13.2, 76.25)]  # ~22 km north of the road
        res = G.corridor_gaps(samples, far, 20, 1.0)
        self.assertTrue(all(res["gap"]))

    def test_gap_segments_split_at_covered_stretch(self):
        samples = corridor_samples()
        res = G.corridor_gaps(samples, [site(1, 13.0, 76.27)], 20, 1.0)
        segs = G.gap_segments(samples, res["gap"], 1.5)
        self.assertEqual(len(segs), 2)
        covered = sum(1 for g in res["gap"] if not g)
        self.assertGreaterEqual(covered, 18)  # +-10 km around the site
        self.assertEqual(sum(len(s) for s in segs) + covered, len(samples))
        self.assertEqual(sum(math.ceil(len(s) * 1.0 / 20) for s in segs), 2)

    def test_urban_gap_counts_and_monotonicity(self):
        cells = {(0, 0): {"amenities": 10, "city_town": False, "anchor_km": 1.0},
                 (0, 1): {"amenities": 2, "city_town": True, "anchor_km": 0.0},
                 (5, 5): {"amenities": 50, "city_town": False, "anchor_km": 30.0}}
        lat, lon = geo.cell_centre((0, 0), 1.0)
        none = G.urban_gap(cells, [], 5, 1.0, 3)
        self.assertEqual(none["urban_cells"], 2)  # the far amenity cluster is not urban
        one = G.urban_gap(cells, [site(1, lat, lon)], 5, 1.0, 3)
        self.assertEqual(len(one["gap_cells"]), len(none["gap_cells"]) - 1)

    def test_access_is_monotone_in_supply_and_threshold(self):
        rng = random.Random(5)
        pts = [{"id": i, "place": "village", "lat": 13 + rng.uniform(0, 0.5), "lon": 76 + rng.uniform(0, 0.5), "weight": 1.0}
               for i in range(200)]
        sites = [site(i, 13 + rng.uniform(0, 0.5), 76 + rng.uniform(0, 0.5)) for i in range(10)]
        full = G.access_shares(G.nearest_distances(pts, sites), pts, 1.3, [5, 10, 20])
        fewer = G.access_shares(G.nearest_distances(pts, sites[:5]), pts, 1.3, [5, 10, 20])
        for t in ("5", "10", "20"):
            self.assertGreaterEqual(fewer[t]["share_beyond"], full[t]["share_beyond"])
        self.assertGreaterEqual(full["5"]["share_beyond"], full["10"]["share_beyond"])
        self.assertGreaterEqual(full["10"]["share_beyond"], full["20"]["share_beyond"])

    def test_corridor_key(self):
        pat = CFG["norms"]["road_ref_pattern"]
        self.assertEqual(G.corridor_key("NH 48;AH47", pat), "NH48")
        self.assertEqual(G.corridor_key("SH-17", pat), "SH17")
        self.assertIsNone(G.corridor_key("MDR 5", pat))
        self.assertIsNone(G.corridor_key(None, pat))


# ---------------------------------------------------------------------------- costing
class CostingTests(unittest.TestCase):
    def test_hand_calculated_category_splits(self):
        g = CFG["costing"]["gst_rate_on_evse"]["value"]
        evse_incl = 3.40 + 2 * 1.60  # BESCOM Configuration 1: CCS-II 60 kW + LEVDC 12 kW + LECCS 12 kW (S52)
        sr = CFG["costing"]["upstream_escom_sr_2025_26"]  # ESCOMs SR 2025-26: 100 kVA DTC + 0.5 km 11 kV line, deposit work
        up = sr["deposit_multiplier"] * (sr["transformer_inr_lakh"]["100"] + 0.5 * sr["line_11kv_overhead_inr_lakh_per_km"])
        c = COST.site_cost(CFG, "C")
        self.assertAlmostEqual(c["total_project_cost"], up + evse_incl, places=4)
        self.assertAlmostEqual(c["public_cost"], 0.8 * up, places=4)
        b = COST.site_cost(CFG, "B")
        self.assertAlmostEqual(b["public_cost"], 0.8 * up + 0.7 * evse_incl / (1 + g), places=4)
        a = COST.site_cost(CFG, "A")
        self.assertAlmostEqual(a["public_cost"], up + evse_incl / (1 + g), places=4)
        for x in (a, b, c):
            self.assertAlmostEqual(x["public_cost"] + x["operator_contribution"], x["total_project_cost"], places=3)
            self.assertLessEqual(x["eligible_subsidy_modelled"], x["total_project_cost"])

    def test_unknown_category_and_cap(self):
        with self.assertRaises(C.EngineError):
            COST.site_cost(CFG, "Z")
        self.assertTrue(COST.category_cap_check({"A": 2, "B": 8}, 0.2)["within_cap"])
        self.assertFalse(COST.category_cap_check({"A": 3, "B": 7}, 0.2)["within_cap"])


# ---------------------------------------------------------------------------- requirements
class RequirementTests(unittest.TestCase):
    def test_energy_formulas_by_hand(self):
        e = CFG["energy"]
        per = e["km_per_day"]["car_cab"]["base"] * e["kwh_per_km"]["car_cab"]["base"] * e["public_share"]["car_cab"]["base"]
        self.assertAlmostEqual(R.segment_demand_kwh(100, "car_cab", CFG, "base"), 100 * per)
        a = e["availability"]["base"]
        self.assertAlmostEqual(R.charger_energy(60, CFG, "base"), 60 * 18 * 0.05 * a)
        fleet = {"car_cab": 1000.0, "car_private": 0.0}
        out = R.energy_requirement(fleet, Counter({"dc_car": 10}), CFG, "base")["car"]
        demand = 1000 * per
        cap = 10 * 60 * 18 * 0.05 * a
        self.assertAlmostEqual(out["demand_kwh_day"], demand, places=1)
        self.assertAlmostEqual(out["listed_capacity_kwh_day"], cap, places=1)
        self.assertEqual(out["additional_chargers"], math.ceil(max(0.0, demand - cap) / (60 * 18 * 0.05 * a)))

    def test_no_requirement_when_capacity_exceeds_demand(self):
        out = R.energy_requirement({"car_private": 1.0}, Counter({"dc_car": 1000}), CFG, "base")["car"]
        self.assertEqual(out["additional_chargers"], 0)

    def test_region_state_table_is_complete(self):
        self.assertEqual(len(R.REGION_STATE), 8)
        self.assertEqual(len({v[0] for v in R.REGION_STATE.values()}), 8)


# ---------------------------------------------------------------------------- planner
def toy_problem(costs, covers, cats=None, cap=None, budget_weights=None):
    cands = [{"candidate_id": f"c{i:02d}", "category": (cats[i] if cats else "C"), "lat": 12.0, "lon": 77.0 + i * 0.01,
              "nearest_car_site_km": i, "nearest_substation_km": 1.0, "unit_key": "U", "kind": "fuel"}
             for i in range(len(costs))]
    units = sorted({u for c in covers for u in c})
    du = {"corridor": {}, "urban": {}, "settlement": {u: 1.0 for u in units}}
    cover = [{"corridor": [], "urban": [], "settlement": c} for c in covers]
    return PL.Problem(cands, cover, du, {"corridor": 1, "urban": 1, "settlement": 1}, costs, [c * 0.8 for c in costs], cap)


class PlannerTests(unittest.TestCase):
    def test_budget_never_exceeded_and_gains_recompute(self):
        rng = random.Random(2)
        covers = [sorted(rng.sample(range(60), rng.randint(1, 12))) for _ in range(40)]
        costs = [rng.uniform(1, 10) for _ in range(40)]
        pb = toy_problem(costs, covers)
        for budget in (5, 15, 40, 1000):
            res = PL.greedy(pb, budget)
            self.assertLessEqual(sum(costs[i] for i in res["chosen"]), budget + 1e-9)
            if res["used"] == "greedy":
                self.assertAlmostEqual(sum(res["gains"].values()), res["objective"], places=9)

    def test_best_single_fallback(self):
        # c00: cost 1, covers 2 (ratio 2); c01: cost 10, covers 10 (ratio 1). Greedy takes c00
        # first, after which c01 no longer fits the budget of 10; the best single site wins.
        pb = toy_problem([1.0, 10.0], [[0, 1], list(range(2, 12))])
        res = PL.greedy(pb, 10.0)
        self.assertAlmostEqual(res["greedy_objective"], 2 / 12)
        self.assertEqual(res["used"], "best_single")
        self.assertEqual(res["chosen"], [1])
        self.assertAlmostEqual(res["objective"], 10 / 12)

    def test_greedy_meets_the_approximation_bound_on_small_instances(self):
        import itertools
        rng = random.Random(9)
        for _ in range(25):
            covers = [sorted(rng.sample(range(15), rng.randint(1, 5))) for _ in range(8)]
            costs = [rng.randint(1, 5) for _ in range(8)]
            pb = toy_problem([float(c) for c in costs], covers)
            budget = 8.0
            opt = 0.0
            for r in range(1, 9):
                for combo in itertools.combinations(range(8), r):
                    if sum(costs[i] for i in combo) <= budget:
                        opt = max(opt, pb.objective(list(combo)))
            res = PL.greedy(pb, budget)
            self.assertGreaterEqual(res["objective"] + 1e-12, 0.5 * (1 - 1 / math.e) * opt)

    def test_deterministic_and_tie_break_by_id(self):
        pb = toy_problem([1.0, 1.0, 1.0], [[0, 1], [2, 3], [0, 1]])
        a = PL.greedy(pb, 2.0)
        b = PL.greedy(pb, 2.0)
        self.assertEqual(a["chosen"], b["chosen"])
        self.assertEqual(sorted(a["chosen"]), [0, 1])  # c00 beats its tie twin c02

    def test_category_a_cap_is_respected(self):
        covers = [[i] for i in range(10)]
        cats = ["A"] * 6 + ["C"] * 4
        pb = toy_problem([1.0] * 10, covers, cats=cats, cap=0.2)
        res = PL.greedy(pb, 10.0)
        a = sum(pb.subsidy[i] for i in res["chosen"] if cats[i] == "A")
        tot = sum(pb.subsidy[i] for i in res["chosen"])
        self.assertLessEqual(a, 0.2 * tot + 1e-9)

    def test_categorise(self):
        rules = CFG["planner"]["category_rules"]
        self.assertEqual(PL.categorise("fuel", {"brand": "Indian Oil"}, rules)[0], "B")
        self.assertEqual(PL.categorise("fuel", {"brand": "Shell"}, rules)[0], "C")
        self.assertEqual(PL.categorise("fuel", {}, rules)[0], "C")
        self.assertEqual(PL.categorise("bus_station", {"operator": "KSRTC"}, rules)[0], "B")
        self.assertEqual(PL.categorise("townhall", {}, rules)[0], "A")
        self.assertEqual(PL.categorise("parking", {"operator": "BBMP"}, rules)[0], "B")


# ---------------------------------------------------------------------------- adversarial / I-O
class AdversarialTests(unittest.TestCase):
    def test_missing_columns_and_empty_inputs(self):
        with self.assertRaises(C.EngineError):
            C.require_columns([], ["a"], "empty")
        with self.assertRaises(C.EngineError):
            C.require_columns([{"a": 1}], ["a", "b"], "partial")

    def test_missing_input_file_is_a_clear_error(self):
        cfg = copy.deepcopy(CFG)
        cfg["inputs"]["S35"] = "data/processed/does_not_exist.csv"
        with self.assertRaises(C.EngineError) as ctx:
            C.input_path(cfg, "S35")
        self.assertIn("nothing is substituted", str(ctx.exception))

    def test_write_guard_and_nan_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            self.assertEqual(C.write_output(p, {"a": 1}), "written")
            self.assertEqual(C.write_output(p, {"a": 1}), "unchanged")
            with self.assertRaises(C.EngineError):
                C.write_output(p, {"a": 2})
            self.assertEqual(C.write_output(p, {"a": 2}, force=True), "replaced")
        with self.assertRaises(ValueError):
            C.serialize({"x": float("nan")})
        with self.assertRaises(C.EngineError):
            C.rnd(float("inf"))

    def test_status_vocabulary(self):
        self.assertEqual(C.tagged(1, C.OBSERVED)["status"], "observed")
        with self.assertRaises(C.EngineError):
            C.tagged(1, "operational")

    def test_duplicate_and_extreme_inputs_in_planner(self):
        # duplicated candidates add nothing once one copy is chosen; huge costs are skipped
        pb = toy_problem([1.0, 1.0, 1e9], [[0, 1, 2], [0, 1, 2], list(range(50))])
        res = PL.greedy(pb, 5.0)
        self.assertEqual(len(res["chosen"]), 1)

    def test_national_state_aliases(self):
        self.assertEqual(N.canonical("Andaman & Nicobar"), N.canonical("Andaman & Nicobar Island"))
        self.assertEqual(N.canonical("Uttrakhand"), "Uttarakhand")
        self.assertEqual(N.canonical("Tamil nadu"), N.canonical("Tamil Nadu"))
        self.assertEqual(N.canonical("UT OF D&NH AND D&D"), N.canonical("Ut Of Dnh And Dd"))


if __name__ == "__main__":
    unittest.main()
