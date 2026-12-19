"""Tests for the Design doc gap-closure capabilities (synthetic inputs, standard library only).

Covers compatible-capacity allocation and scenarios, evidence confidence, region-state thresholds,
the demand-driver register, road-network travel time, preselected planning, the intervention
ladder, demand-evidence helpers and the decision exports.
Run: PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_prediction_gap_closure -v
"""

from __future__ import annotations

import csv
import io
import math
import unittest

from evinfra.prediction import common as C
from evinfra.prediction import decision as D
from evinfra.prediction import forecast as F
from evinfra.prediction import network as NET
from evinfra.prediction import planner as PL
from evinfra.prediction import requirements as R
from evinfra.prediction import supply as SUP

CFG = C.load_config()
PREV = C.load_config()  # previous capacity formula P x H x u x a x weight (hand-calculated tests)
PREV["energy"]["capacity_model"]["value"] = "observed_utilisation"


def site(i, classes, n=1, conf=0.5, access="public_listed", status=None, unit="U", lat=12.0, lon=77.0):
    chargers = {c: n for c in classes}
    return {"site_id": f"S{i}", "lat": lat, "lon": lon, "classes": list(classes), "chargers": chargers, "connectors": chargers,
            "access": access, "grade": "B", "sources": ["BEE"], "unit_key": unit, "census_code": "1",
            "car_capable": any(c in SUP.CAR_CLASSES for c in classes), "dc_car": "dc_car" in classes,
            "ocm_reported_status": status, "confidence": {"combined": conf, "existence": 1.0, "public": conf}, "cpo": ["X"], "lineage": {"BEE": [f"S{i}"], "OCM": [], "OSM": []}}


class CapacityAllocationTests(unittest.TestCase):
    def test_allocation_never_double_counts(self):
        sites = [site(1, ["dc_car"], 2), site(2, ["lev"], 3), site(3, ["ac_car", "lev"], 1), site(4, ["legacy_dc"], 1)]
        dem = {"car_private": 100.0, "car_cab": 300.0, "two_wheeler": 50.0, "two_wheeler_hire": 0.0, "e_auto": 50.0}
        for cs in R.CAP_SCENARIOS:
            al = R.allocate_capacity(sites, dem, CFG, cs)
            self.assertAlmostEqual(sum(al["by_segment"].values()) + al["unallocated_kwh_day"], al["total_kwh_day"], places=6)
        al = R.allocate_capacity(sites, dem, CFG, "central")
        # car energy split 1:3 between private and cab, in proportion to demand
        self.assertAlmostEqual(al["by_segment"]["car_cab"] / al["by_segment"]["car_private"], 3.0, places=6)

    def test_legacy_connectors_are_not_car_capacity_in_base(self):
        dem = {"car_private": 10.0, "car_cab": 10.0}
        base = R.allocate_capacity([site(1, ["legacy_dc"], 1)], dem, CFG, "central")
        self.assertEqual(sum(base["by_segment"].values()), 0.0)
        self.assertGreater(base["unallocated_kwh_day"], 0)
        high = R.allocate_capacity([site(1, ["legacy_dc"], 1)], dem, CFG, "high")
        self.assertGreater(sum(high["by_segment"].values()), 0.0)

    def test_hand_calculated_charger_energy(self):
        e = PREV["energy"]
        al = R.allocate_capacity([site(1, ["dc_car"], 1, conf=0.5)], {"car_private": 1.0}, PREV, "central")
        want = 1 * e["charger_kw"]["dc_car"]["base"] * e["hours_per_day"]["base"] * e["utilisation"]["base"] * e["availability"]["base"] * 0.5
        self.assertAlmostEqual(al["total_kwh_day"], want, places=9)

    def test_hand_calculated_layered_measures(self):
        e, cm = CFG["energy"], CFG["energy"]["capacity_model"]
        al = R.allocate_capacity([site(1, ["dc_car"], 1, conf=0.5)], {"car_private": 1.0}, CFG, "central")
        a, p = e["availability"]["base"], min(e["charger_kw"]["dc_car"]["base"], cm["vehicle_power_kw"]["dc_car"]["car_private"]["base"])
        occ = min(e["hours_per_day"]["base"] / 24, cm["service_wait_probability"]["base"] / cm["peak_factor"]["car"])  # c = 1: rho* = P(wait)
        m = {k: sum(v.values()) for k, v in al["by_measure"].items()}
        self.assertAlmostEqual(m["nameplate"], 0.5 * 60 * 24, places=6)
        self.assertAlmostEqual(m["operational"], 0.5 * a * e["hours_per_day"]["base"] * p, places=6)
        self.assertAlmostEqual(m["practical"], 0.5 * a * 24 * p * occ, places=6)
        self.assertAlmostEqual(al["total_kwh_day"], m["practical"], places=9)

    def test_capacity_scenarios_are_ordered_and_restricted_excluded(self):
        sites = [site(i, ["dc_car"], 1, conf=c) for i, c in enumerate((0.2, 0.45, 0.6, 0.9))]
        sites.append(site(9, ["dc_car"], 5, conf=1.0, access="restricted"))
        dem = {"car_private": 1.0}
        caps = {cs: R.allocate_capacity(sites, dem, CFG, cs)["total_kwh_day"] for cs in R.CAP_SCENARIOS}
        self.assertLessEqual(caps["low"], caps["central"])
        self.assertLessEqual(caps["central"], caps["high"])
        self.assertEqual(R.site_weight(sites[-1], CFG, "high"), 0.0)
        self.assertEqual(R.site_weight(sites[0], CFG, "low"), 0.0)
        self.assertEqual(R.site_weight(sites[3], CFG, "low"), 1.0)

    def test_requirement_by_class_and_allocation_check(self):
        fleet = {"car_cab": 1000.0, "car_private": 0.0, "two_wheeler": 0.0, "two_wheeler_hire": 0.0, "e_auto": 0.0}
        r = R.requirement_alloc(fleet, [site(1, ["dc_car"], 10, conf=1.0)], PREV, "base", "central")
        e = PREV["energy"]
        cap = 10 * 60 * e["hours_per_day"]["base"] * e["utilisation"]["base"] * e["availability"]["base"]
        demand = 1000 * e["km_per_day"]["car_cab"]["base"] * e["kwh_per_km"]["car_cab"]["base"] * e["public_share"]["car_cab"]["base"]
        c_new = 60 * e["hours_per_day"]["base"] * e["utilisation"]["base"] * e["availability"]["base"]
        self.assertEqual(r["car"]["additional_chargers"], math.ceil(max(0.0, demand - cap) / c_new))
        self.assertEqual(r["car"]["additional_chargers_by_class"]["dc_car_60kW"], r["car"]["additional_chargers"])
        self.assertGreater(r["car"]["additional_chargers_by_class"]["ac_car_7.4kW_equivalent"], r["car"]["additional_chargers"])
        self.assertEqual(r["allocation_check"]["total_kwh_day"], r["allocation_check"]["allocated_plus_unallocated_kwh_day"])


class ConfidenceTests(unittest.TestCase):
    def base(self, **kw):
        s = {"sources": ["BEE"], "access": "public_listed", "record_dates": ["2025-10-26"], "ocm_reported_status": None,
             "district_disagree": False, "in_exact_duplicate_group": False, "ocm_usage": None}
        s.update(kw)
        return SUP.evidence_confidence(s, CFG)

    def test_fault_reports_reduce_and_restricted_zeroes(self):
        self.assertLess(self.base(ocm_reported_status="Not Operational")["combined"], self.base()["combined"])
        self.assertEqual(self.base(access="restricted")["combined"], 0.0)
        self.assertGreater(self.base(sources=["BEE", "OCM"])["existence"], self.base()["existence"])

    def test_age_decay_is_monotone(self):
        old = self.base(record_dates=["2020-01-01"])["freshness"]
        new = self.base(record_dates=["2026-11-01"])["freshness"]
        self.assertLess(old, new)
        self.assertLessEqual(new, 1.0)

    def test_location_doubts_reduce_location_score(self):
        self.assertLess(self.base(district_disagree=True)["location"], 1.0)


class DriverRegisterTests(unittest.TestCase):
    def test_every_round1_driver_present_once_and_no_double_counting(self):
        reg = R.driver_register(CFG)
        names = [d["driver"] for d in reg["drivers"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), 16)
        self.assertTrue(reg["double_counting_check"]["each_parameter_driven_once"])
        self.assertEqual(set(reg["by_effect"]), {"creates", "moves", "converts", "limits"})
        for v in CFG["scenario_variables"]:
            self.assertIn("basis", v)
            self.assertIn("unit", v)

    def test_home_charging_scenario_changes_only_its_segments(self):
        c2 = R.with_home_blocked(CFG, 0.2)
        for seg in ("car_private", "two_wheeler"):
            self.assertGreater(c2["energy"]["public_share"][seg]["base"], CFG["energy"]["public_share"][seg]["base"])
        self.assertEqual(c2["energy"]["public_share"]["car_cab"]["base"], CFG["energy"]["public_share"]["car_cab"]["base"])


class RegionStateTests(unittest.TestCase):
    def test_all_eight_states_and_thresholds_are_configured(self):
        self.assertEqual(len(set(R.REGION_STATE.values())), 8)
        th = CFG["region_states"]["thresholds"]
        for k in ("pressure_quantile", "capacity_insufficient_ratio", "rising_ratio", "min_registrations_last_12m", "min_listed_chargers"):
            self.assertIn("value", th[k])


class NetworkTests(unittest.TestCase):
    def test_dijkstra_travel_time_on_a_hand_built_network(self):
        # an L-shaped primary road: A(12.0,77.0) -> B(12.0,77.1) -> C(12.1,77.1)
        roads = [{"geometry": {"coordinates": [[77.0, 12.0], [77.1, 12.0]]}, "properties": {"highway": "primary"}},
                 {"geometry": {"coordinates": [[77.1, 12.0], [77.1, 12.1]]}, "properties": {"highway": "primary"}}]
        speeds = CFG["access"]["travel_time"]["speeds_kmh"]
        g = NET.build_graph(roads, speeds)
        self.assertEqual(len(g["pts"]), 3)
        self.assertEqual(g["edges"], 2)
        mins = NET.travel_minutes(g, [(12.0, 77.0)], [(12.1, 77.1)], 1.3, speeds["off_network"])
        from evinfra.prediction import geo
        via = (geo.haversine_km(12.0, 77.0, 12.0, 77.1) + geo.haversine_km(12.0, 77.1, 12.1, 77.1)) / speeds["primary"] * 60
        direct = geo.haversine_km(12.0, 77.0, 12.1, 77.1) * 1.3 / speeds["off_network"] * 60
        self.assertAlmostEqual(mins[0], min(via, direct), places=6)
        self.assertEqual(NET.travel_minutes(g, [], [(12.0, 77.0)], 1.3, 15), [None])


class PreselectedPlannerTests(unittest.TestCase):
    def test_preselected_sites_are_kept_and_budget_holds(self):
        cands = [{"candidate_id": f"c{i}", "category": "C", "lat": 12, "lon": 77, "nearest_car_site_km": 1, "nearest_substation_km": 1,
                  "unit_key": "U", "kind": "fuel"} for i in range(4)]
        cover = [{"corridor": [], "urban": [], "settlement": s} for s in ([0, 1], [2, 3], [0, 1, 2], [4])]
        du = {"corridor": {}, "urban": {}, "settlement": {u: 1.0 for u in range(5)}}
        pb = PL.Problem(cands, cover, du, {"corridor": 1, "urban": 1, "settlement": 1}, [1.0] * 4, [0.8] * 4, None)
        res = PL.greedy(pb, 2.0, preselected=[3])
        self.assertIn(3, res["chosen"])
        self.assertEqual(res["chosen"][0], 3)
        self.assertLessEqual(len(res["chosen"]), 2)
        with self.assertRaises(C.EngineError):
            PL.greedy(pb, 0.5, preselected=[3])

    def test_stability_classes_and_grid_risk(self):
        self.assertEqual(PL.stability_class(0.9), "stable")
        self.assertEqual(PL.stability_class(0.6), "moderately stable")
        self.assertEqual(PL.stability_class(0.1), "sensitive")
        self.assertEqual(PL.grid_risk(1.0, CFG), "low")
        self.assertEqual(PL.grid_risk(50.0, CFG), "high")
        self.assertTrue(PL.grid_risk(None, CFG).startswith("unknown"))

    def test_bus_station_category_from_name(self):
        rules = CFG["planner"]["category_rules"]
        cat, basis = PL.categorise("bus_station", {"name": "Kalaghatgi KSRTC Bus Stand"}, rules)
        self.assertEqual(cat, "B")
        self.assertIn("verify", basis)


class InterventionTests(unittest.TestCase):
    def test_ladder_maps_problems_to_interventions(self):
        sites = [site(1, ["legacy_dc"]), site(2, ["dc_car"], status="Not Operational"), site(3, ["dc_car"], access="restricted")]
        lad = D.ladder(CFG, sites, [])
        kinds = {x["intervention"] for x in lad}
        self.assertIn("upgrade obsolete connector to CCS-II", kinds)
        self.assertIn("repair plus maintenance contract", kinds)
        self.assertIn("extend public access hours", kinds)
        self.assertIn("energise / complete grid connection", kinds)
        for x in lad:
            self.assertIn("owner", x)

    def test_severity_bands(self):
        bands = {"high": 0.5, "medium": 0.25}
        self.assertEqual(D.severity(0.6, bands), "high")
        self.assertEqual(D.severity(0.3, bands), "medium")
        self.assertEqual(D.severity(0.1, bands), "low")
        self.assertEqual(D.severity(None, bands), "unknown")
        self.assertEqual(D.severity(0.2, {"high": 0.3, "medium": 0.6}, higher_is_worse=False), "high")

    def test_csv_export_keeps_missing_as_blank(self):
        data = D.to_csv([{"a": 1, "b": None}], ("a", "b"))
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
        self.assertEqual(rows[0], {"a": "1", "b": ""})


class DemandEvidenceTests(unittest.TestCase):
    def test_rolling_growth_by_hand(self):
        months = C.month_range("2022-01", "2023-12")
        y = [10.0] * 12 + [20.0] * 12
        g = F.rolling_growth(months, y)
        self.assertEqual(len(g), 1)
        self.assertEqual(g[0]["growth_vs_prior_12m"], 1.0)

    def test_segments_cover_round1_table3(self):
        segs = dict(C.segment_items(CFG))
        for k in ("two_wheeler", "e_auto", "e_rickshaw", "car_private", "car_cab", "bus", "goods"):
            self.assertIn(k, segs)
        classes = [c for _, v in C.segment_items(CFG) for c in v["classes"]]
        self.assertEqual(len(classes), len(set(classes)), "a VAHAN class must belong to one segment only")
        self.assertFalse(segs["e_rickshaw"]["public_planning"])
        self.assertIn("owner_type", CFG["segments"]["blocked_dimensions"])


if __name__ == "__main__":
    unittest.main()
