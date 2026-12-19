"""S37 WorldPop population: reader, clipping, allocation, engine weighting and the browser engine.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_population -v
"""

from __future__ import annotations

import csv
import json
import random
import shutil
from array import array
import subprocess
import tempfile
import unittest
from pathlib import Path

from evinfra.analysis import build_worldpop_population as wp
from evinfra.analysis.geotiff import GeoTiff
from evinfra.prediction import common as C
from evinfra.prediction import gaps

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "configs" / "prediction_engine.json").read_text(encoding="utf-8"))
S37_CSV = ROOT / CFG["inputs"]["S37_settlement_population"]
S37_SUMMARY = ROOT / CFG["inputs"]["S37_summary"]
S37_GRID = ROOT / CFG["inputs"]["S37_population_grid"]
BUNDLE = ROOT / "outputs" / "dynamic" / "engine_bundle.json"
NODE = shutil.which("node")


def _pip(x: float, y: float, rings) -> bool:  # brute-force even-odd reference
    inside = False
    for ring in rings:
        n = len(ring)
        for i in range(n):
            (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % n]
            if (y1 <= y < y2 or y2 <= y < y1) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside


class ReaderAndMaskTests(unittest.TestCase):
    def test_geotiff_reader_is_exact_for_libtiff_files(self):
        from PIL import Image
        random.seed(7)
        w, h = 123, 77
        vals = [0.0 if random.random() < 0.5 else random.random() * 99 for _ in range(w * h)]
        im = Image.new("F", (w, h))
        im.putdata(vals)
        from PIL import TiffImagePlugin
        info = TiffImagePlugin.ImageFileDirectory_v2()
        info[33550] = (0.5, 0.25, 0.0); info.tagtype[33550] = 12
        info[33922] = (0.0, 0.0, 0.0, 70.0, 20.0, 0.0); info.tagtype[33922] = 12
        info[34735] = (1, 1, 0, 1, 2048, 0, 1, 4326); info.tagtype[34735] = 3
        with tempfile.TemporaryDirectory() as tmp:
            for comp in ("raw", "tiff_lzw", "tiff_adobe_deflate"):
                p = Path(tmp) / f"{comp}.tif"
                im.save(p, compression=comp, tiffinfo=info)
                g = GeoTiff(p)
                got = [v for b in g.blocks() for v in b.values]
                ref = list(array("f", Image.open(p).tobytes()))  # mode F: native float32 pixels
                self.assertEqual(got, ref, comp)
                self.assertEqual(g.epsg, 4326)
                self.assertEqual(g.pixel_centre(0, 0), (20.0 - 0.125, 70.25))
                self.assertEqual(g.window(19.0, 71.0, 19.5, 72.0), (2, 2, 5, 5))
                g.close()

    def test_row_mask_matches_brute_force_with_holes(self):
        outer = [(0, 0), (10, 0), (10, 10), (0, 10)]
        hole = [(3, 3), (7, 3), (5, 8)]
        island = [(12, 1), (15, 1), (15, 4)]
        rings = [outer, hole, island]
        lat_of_row = lambda r: 11.0 - (r + 0.5) * 0.37  # noqa: E731
        m = wp.RowMask(rings, lat_of_row, 0, 32)
        random.seed(1)
        for _ in range(3000):
            r = random.randrange(32)
            x = random.uniform(-1, 16)
            self.assertEqual(m.inside(r, x), _pip(x, lat_of_row(r), rings), (r, x))

    def test_spearman(self):
        self.assertEqual(wp.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertEqual(wp.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)


class UnitShiftTests(unittest.TestCase):
    def test_unassigned_candidate_does_not_crash_and_stays_separate(self):
        from evinfra.prediction import population_comparison as pc
        new = [{"unit_key": "U1"}, {"unit_key": None}, {"unit_key": None}]
        old = [{"unit_key": "U1"}, {"unit_key": "U2"}]
        self.assertEqual(pc._unit_shift(new, old), {"U2": -1, "unassigned": 2})


class SettlementWeightTests(unittest.TestCase):
    feats = [
        {"properties": {"@id": "node/1", "place": "city", "name": "A"}, "geometry": {"coordinates": [77.0, 13.0]}},
        {"properties": {"@id": "node/2", "place": "hamlet", "name": "B"}, "geometry": {"coordinates": [77.1, 13.1]}},
        {"properties": {"@id": "node/3", "place": "town", "@outside_admin_boundary": True}, "geometry": {"coordinates": [80.0, 13.0]}},
    ]
    weights = {"city": 10, "town": 5, "hamlet": 0.5}

    def test_both_weightings_and_active_selection(self):
        pop = {"node/1": 5000.0, "node/2": 0.0}
        a = gaps.settlement_points(self.feats, self.weights, pop, "population")
        b = gaps.settlement_points(self.feats, self.weights, pop, "place_type")
        self.assertEqual([p["id"] for p in a], ["node/1", "node/2"])  # out-of-state settlement excluded
        self.assertEqual([p["weight"] for p in a], [5000.0, 0.0])
        self.assertEqual([p["weight"] for p in b], [10.0, 0.5])
        self.assertEqual([p["place_weight"] for p in a], [p["place_weight"] for p in b])

    def test_missing_population_is_an_error_not_a_fallback(self):
        with self.assertRaises(C.EngineError):
            gaps.settlement_points(self.feats, self.weights, {"node/1": 1.0}, "population")
        with self.assertRaises(C.EngineError):
            gaps.settlement_points(self.feats, self.weights, None, "population")
        with self.assertRaises(C.EngineError):
            gaps.settlement_points(self.feats, self.weights, {"node/1": 1.0, "node/2": 2.0}, "households")

    def test_access_shares_report_every_weighting(self):
        pts = gaps.settlement_points(self.feats, self.weights, {"node/1": 900.0, "node/2": 100.0}, "population")
        out = gaps.access_shares([5.0, 50.0], pts, 1.0, [10])["10"]
        self.assertEqual(out["settlements_beyond"], 1)
        self.assertEqual(out["place_weighted_share_beyond"], C.rnd(0.5 / 10.5, 4))
        self.assertEqual(out["population_beyond"], 100.0)
        self.assertEqual(out["population_share_beyond"], 0.1)


@unittest.skipUnless(S37_SUMMARY.exists() and S37_CSV.exists(), "S37 not built")
class S37DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = json.loads(S37_SUMMARY.read_text(encoding="utf-8"))
        cls.rows = list(csv.DictReader(open(S37_CSV, encoding="utf-8")))

    def test_conservation_and_no_double_counting(self):
        t = self.s["totals"]
        self.assertTrue(self.s["conservation"]["ok"])
        self.assertTrue(self.s["conservation"]["census_scaled_ok"])
        scaled = sum(float(r["population_2025_census_scaled"]) for r in self.rows)
        self.assertAlmostEqual(scaled, self.s["census_scaled"]["allocated"], delta=0.05 * len(self.rows) + 1)
        alloc = sum(float(r["population_2025"]) for r in self.rows)
        self.assertAlmostEqual(alloc, t["allocated"], delta=0.05 * len(self.rows) + 1)  # 0.1 rounding per row
        self.assertAlmostEqual(t["allocated"] + t["unallocated"], t["population_inside_state"], delta=1)
        self.assertEqual(len({r["osm_id"] for r in self.rows}), len(self.rows))
        self.assertTrue(all(float(r["population_2025"]) >= 0 for r in self.rows))
        grid = sum(float(r["population_2025"]) for r in csv.DictReader(open(S37_GRID, encoding="utf-8")))
        self.assertAlmostEqual(grid, t["population_inside_state"], delta=0.05 * 60000 + 1)

    def test_every_in_state_settlement_has_a_row(self):
        feats = C.read_geojson_features(ROOT / CFG["inputs"]["S23_settlements"])
        ids = {f["properties"]["@id"] for f in feats if not f["properties"].get("@outside_admin_boundary")}
        self.assertEqual(ids, {r["osm_id"] for r in self.rows})

    def test_plausible_against_census_and_licensed(self):
        v = self.s["validation"]
        # raw WorldPop district totals diverge from Census 2011 (a reported finding), but a misread grid would not
        # correlate at all; the census-scaled variant reproduces 2011 shares x the statewide ratio exactly
        self.assertGreater(v["district_ratio_2025_to_2011"]["spearman_worldpop_vs_census2011"], 0.5)
        self.assertTrue(0.9 < v["district_ratio_2025_to_2011"]["median"] < 1.5)
        g = self.s["census_scaled"]["statewide_ratio_worldpop_to_census_2011"]
        for d in v["districts"]:
            self.assertAlmostEqual(d["census_scaled_2025"], d["census_2011_population"] * g, delta=1e-4 * d["census_2011_population"] + 1)  # g stored to 4 dp
        self.assertAlmostEqual(self.s["census_scaled"]["allocated"] + self.s["census_scaled"]["unallocated"],
                               self.s["totals"]["population_inside_state"], delta=1)
        self.assertTrue(0.9 * v["census_2011_state_total"] < self.s["totals"]["population_inside_state"] < 1.5 * v["census_2011_state_total"])
        self.assertEqual(self.s["raster"]["epsg"], 4326)
        self.assertIn("CC BY 4.0", self.s["source"]["licence"])
        self.assertEqual(self.s["raster"]["year"], 2025)


@unittest.skipUnless(BUNDLE.exists() and S37_SUMMARY.exists(), "bundle or S37 missing")
class BundleTests(unittest.TestCase):
    def test_bundle_carries_both_weightings(self):
        b = json.loads(BUNDLE.read_text(encoding="utf-8"))
        cols = b["settlements"]["columns"]
        self.assertEqual(cols[6:], ["place_weight", "population", "population_raw"])
        self.assertTrue(all(r[7] is not None and r[7] >= 0 and r[8] is not None and r[8] >= 0 for r in b["settlements"]["rows"]))
        self.assertEqual(set(b["redundancy_candidates_by_weighting"]), {"population", "population_raw", "place_type"})
        self.assertEqual(b["redundancy_candidates"], b["redundancy_candidates_by_weighting"][b["settlements"]["weighting"]])
        self.assertTrue(b["population"]["validation"]["conservation_ok"])


@unittest.skipUnless(NODE and BUNDLE.exists() and S37_SUMMARY.exists(), "node, bundle or S37 missing")
class BrowserEngineTests(unittest.TestCase):
    def test_weighting_moves_locations_not_totals(self):
        script = (
            "import { readFileSync } from 'node:fs';"
            "import { createEngine, kpis } from './src/engine/engine-core.js';"
            "const e = createEngine(JSON.parse(readFileSync('outputs/dynamic/engine_bundle.json','utf8')));"
            "const d = e.defaults(); const a = e.run(d).out; const ka = kpis(a);"
            "const b = e.run({ ...d, 'demand.weighting': 'place_type' }).out; const kb = kpis(b);"
            "let popB = 0; for (let i = 0; i < e.M.P.n; i++) if (a.access.under[i]) popB += e.M.P.pop[i];"
            "console.log(JSON.stringify({ def: d['demand.weighting'], ka, kb, popB, same: [...a.planner.chosenIds].filter((x) => b.planner.chosenIds.has(x)).length }));"
        )
        res = subprocess.run([NODE, "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=600)
        self.assertEqual(res.returncode, 0, res.stderr[-1500:])
        o = json.loads(res.stdout)
        self.assertEqual(o["def"], "population")
        for k in ("horizonFleet", "demandCarKwh", "demandLevKwh", "capacityCarKwh", "requirement", "criticalUnits", "shortNowCar", "accessShare", "peopleBeyond"):
            self.assertEqual(o["ka"][k], o["kb"][k], f"{k} must not depend on the settlement weighting")
        self.assertAlmostEqual(o["ka"]["peopleBeyond"], o["popB"], places=3)
        self.assertGreater(o["ka"]["peopleBeyond"], 0)


if __name__ == "__main__":
    unittest.main()
