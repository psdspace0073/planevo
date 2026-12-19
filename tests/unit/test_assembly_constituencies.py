"""S70 Assembly Constituency boundaries: source fidelity, projection, and no EV values attached."""

from __future__ import annotations

import hashlib
import json
import unittest

from evinfra.analysis import build_assembly_constituencies as B
from evinfra.prediction import common as C

GEO, SUMMARY = B.OUT / "S70_ka_assembly_constituencies.geojson", B.OUT / "S70_summary.json"


class ProjectionTests(unittest.TestCase):
    def test_central_meridian_and_round_trip(self):
        x, y = B.to_utm(75.0, 0.0)
        self.assertAlmostEqual(x, 500000.0, places=6)
        self.assertAlmostEqual(y, 0.0, places=6)
        # meridian arc equator to 15 N on WGS 84 = 1,658,989.589 m (Krueger / Helmert series), times 0.9996
        self.assertAlmostEqual(B.to_utm(75.0, 15.0)[1], 1658989.589 * 0.9996, delta=0.01)
        for lon, lat in ((74.1, 11.6), (77.6, 12.97), (78.6, 18.4)):
            a, b = B.to_lonlat(*B.to_utm(lon, lat))
            self.assertAlmostEqual(a, lon, places=8)
            self.assertAlmostEqual(b, lat, places=8)


class GeometryTests(unittest.TestCase):
    SQ = [(0, 0), (0, 1000), (1000, 1000), (1000, 0), (0, 0)]  # clockwise

    def test_hole_crossing_and_overlap_are_found(self):
        hole = [(250, 250), (750, 250), (750, 750), (250, 750), (250, 250)]
        self.assertEqual([len(p) for p in B.polygons([self.SQ, hole])], [2])
        self.assertEqual(B.crossings([self.SQ]), 0)
        self.assertEqual(B.crossings([[(0, 0), (100, 100), (100, 0), (0, 100), (0, 0)]]), 1)
        shifted = [(x + 600, y) for x, y in self.SQ]
        once, twice, pairs = B.coverage(B.scan({"a": [self.SQ], "b": [shifted]})[1])
        self.assertEqual((once, twice, dict(pairs)), (1600.0, 400.0, {("a", "b"): 400.0}))

    def test_uncovered_space_is_a_hole(self):
        inner = [(250, 250), (750, 250), (750, 750), (250, 750), (250, 250)]
        outlines, holes = B.boundary_loops([e for r in (self.SQ, inner) for e in zip(r, r[1:])])
        self.assertEqual((outlines, holes), ([1.0], [0.25]))


@unittest.skipUnless(SUMMARY.exists() and B.RAW.exists(), "S70 not built")
class OutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = json.loads(SUMMARY.read_text(encoding="utf-8"))
        cls.acs, _ = B.read_acs()
        cls.feats = json.loads(GEO.read_text(encoding="utf-8"))["features"]

    def test_raw_hash_and_provenance(self):
        src = self.s["source"]
        self.assertEqual(hashlib.sha256(B.RAW.read_bytes()).hexdigest(), src["sha256"])
        self.assertTrue(src["source_url"].startswith("https://kgis.ksrsac.in/"))
        self.assertIn("NON-COMMERCIAL", self.s["licence"]["status"])

    def test_identifiers_attributes_and_vertices_preserved(self):
        self.assertEqual(len(self.feats), 224)
        for a, f in zip(self.acs, self.feats):
            self.assertEqual({k: v for k, v in f["properties"].items() if k != "area_km2"}, a["attrs"])
            self.assertEqual(sum(len(r) for p in f["geometry"]["coordinates"] for r in p), sum(len(r) for r in a["rings"]))

    def test_topology(self):
        v = self.s["validation"]
        self.assertEqual((v["acs_with_crossing_edges"], v["unclosed_or_short_rings"], v["blank_attributes"]), ({}, 0, 0))
        self.assertLess(v["overlap_km2"], 0.01)
        self.assertTrue(all(h < 0.01 for h in v["holes_km2"]))

    def test_no_ev_values_by_constituency(self):
        bundle = json.loads((C.ROOT / "outputs/dynamic/engine_bundle.json").read_text(encoding="utf-8"))
        ac = bundle["assembly_constituencies"]
        self.assertEqual(ac["columns"], ["name", "ac_code", "pc_code", "rings"])
        self.assertEqual(len(ac["rows"]), 224)
        self.assertFalse({k for f in self.feats for k in f["properties"]} & {"bev_registrations", "registrations", "demand", "chargers"})


if __name__ == "__main__":
    unittest.main()
