"""Phase 1 integration (S68 K-GIS layers): build reproducibility, baseline defaults, switch logic and exports.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_phase1_integration -v
"""

from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

from evinfra.analysis import build_phase1_layers as B
from evinfra.prediction import common as C
from evinfra.prediction import decision, gaps, geo, planner as PL
from evinfra.prediction.dynamic_bundle import simplify

ROOT = Path(__file__).resolve().parents[2]
CFG = C.load_config()


class BuildTests(unittest.TestCase):
    @unittest.skipUnless(B.ACQ.exists(), "Phase 1 acquisition folder not present")
    def test_s68_outputs_reproduce(self):
        files = B.build()
        for name, data in files.items():
            self.assertEqual((ROOT / "data" / "processed" / name).read_bytes(), data, name)

    def test_summary_counts(self):
        s = json.loads((ROOT / "data/processed/S68_summary.json").read_text(encoding="utf-8"))["outputs"]
        self.assertEqual(s["S68_kptcl_substations.csv"]["by_status_voltage"],
                         {"existing|110": 437, "existing|220": 111, "existing|400": 17, "existing|66": 590, "existing|765": 3,
                          "proposed|110": 191, "proposed|220": 58, "proposed|400": 12, "proposed|66": 158})
        self.assertEqual(s["S68_bescom_distribution_transformers.csv"]["rows"], 119734)
        self.assertEqual(s["S68_ulb_towns.geojson"]["features"], 319)
        self.assertEqual(s["S68_escom_sections.geojson"]["by_type"], {"BESCOM": 539, "HESCOM": 323, "MESCOM": 257, "GESCOM": 247})
        for v in s.values():
            inside = v.get("inside_karnataka_bbox") or v.get("vertices_inside_karnataka_bbox")
            a, b = inside.split("/")
            self.assertEqual(a, b)


class SwitchTests(unittest.TestCase):
    def test_defaults_are_the_previous_baseline(self):
        self.assertEqual(CFG["decision"]["grid_basis"]["value"], "osm")
        self.assertEqual(CFG["norms"]["urban_basis"]["value"], "osm_proxy")
        self.assertEqual(set(CFG["decision"]["grid_basis"]["options"]), set(PL.GRID_KM))

    def test_grid_risk_follows_basis(self):
        c = {"nearest_substation_km": 1.0, "kptcl_km": 12.0, "kptcl_any_km": 4.0}
        for basis, band in (("osm", "low"), ("kptcl_existing", "high"), ("kptcl_with_proposed", "medium")):
            cfg = {**CFG, "decision": {**CFG["decision"], "grid_basis": {"value": basis}}}
            self.assertEqual(PL.grid_risk(PL.grid_km(c, cfg), cfg), band)
        cfg = {**CFG, "decision": {**CFG["decision"], "grid_basis": {"value": "kptcl_existing"}}}
        self.assertEqual(PL.grid_risk(None, cfg), "unknown (no KPTCL substation (existing) within 100 km)")

    def test_dt_screen_never_fails_without_data(self):
        r = CFG["decision"]["dt_screen"]["radius_m"]
        self.assertEqual(PL.dt_screen({"escom": "MESCOM"}, CFG), "no DT data (outside BESCOM)")
        self.assertEqual(PL.dt_screen({"escom": None}, CFG), "no DT data (outside BESCOM)")
        self.assertEqual(PL.dt_screen({"escom": "BESCOM", "dt_section_dts": 0, "dt_rated_m": None}, CFG), "no DT data (section not in the DT layer)")
        self.assertEqual(PL.dt_screen({"escom": "BESCOM", "dt_section_dts": 5, "dt_rated_m": r}, CFG), "pass")
        self.assertEqual(PL.dt_screen({"escom": "BESCOM", "dt_section_dts": 5, "dt_rated_m": r + 1}, CFG), "fail")
        self.assertEqual(PL.dt_screen({"escom": "BESCOM", "dt_section_dts": 5, "dt_rated_m": None}, CFG), "fail")

    def test_urban_basis(self):
        v = {"amenities": 0, "city_town": False, "anchor_km": None, "ulb": "MYSURU"}
        self.assertFalse(gaps.is_urban(v, 5, 3))
        self.assertTrue(gaps.is_urban(v, 5, 3, "kgis_ulb"))
        self.assertFalse(gaps.is_urban({**v, "ulb": None}, 5, 3, "kgis_ulb"))
        with self.assertRaises(C.EngineError):
            gaps.is_urban({"amenities": 9, "city_town": True, "anchor_km": 1}, 5, 3, "kgis_ulb")


class GeometryTests(unittest.TestCase):
    def test_polygon_layer_holes_and_bbox(self):
        sq = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
        hole = [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]
        L = geo.PolygonLayer([{"geometry": {"type": "Polygon", "coordinates": [sq, hole]}, "properties": {"name": "A"}}], "name")
        self.assertEqual(L.locate(2, 2)["name"], "A")   # (lat, lon)
        self.assertIsNone(L.locate(5, 5))               # inside the hole
        self.assertIsNone(L.locate(11, 5))

    def test_simplify_closed_ring(self):
        ring = [(0, 0), (0.5, 0.0001), (1, 0), (1, 1), (0.5, 1.00001), (0, 1), (0, 0)]
        self.assertEqual(simplify(ring, 0.0003), [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])


class ExportTests(unittest.TestCase):
    def test_previous_columns_unchanged_and_context_appended(self):
        cols = list(decision.PROPOSAL_COLUMNS)
        # S69 columns are appended after these 12 (test_phase1_context checks them)
        self.assertEqual(cols[cols.index("checks_before_building") + 1:cols.index("checks_before_building") + 13],
                         ["grid_basis", "grid_distance_km", "nearest_kptcl_substation_km", "nearest_kptcl_substation_kv",
                          "nearest_kptcl_proposed_km", "bescom_dt_screen", "nearest_bescom_dt_m",
                          "nearest_bescom_dt_rating_unit_not_stated", "escom", "escom_section", "ulb", "kiadb_estate"])

    def test_saved_export_has_context(self):
        rows = list(csv.DictReader(open(ROOT / "outputs/prediction/proposal_export.csv", encoding="utf-8")))
        self.assertTrue(rows)
        self.assertEqual({r["grid_basis"] for r in rows}, {CFG["decision"]["grid_basis"]["value"]})
        self.assertTrue(any(r["nearest_kptcl_substation_km"] for r in rows))


if __name__ == "__main__":
    unittest.main()
