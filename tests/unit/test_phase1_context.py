"""Phase 1 context (S69): build reproducibility, data checks, baseline defaults, option logic and exports.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_phase1_context -v
"""

from __future__ import annotations

import csv
import io
import json
import unittest
from pathlib import Path

from evinfra.analysis import build_phase1_context as B
from evinfra.prediction import common as C
from evinfra.prediction import decision, gaps, planner as PL

ROOT = Path(__file__).resolve().parents[2]
CFG = C.load_config()
SUMMARY = ROOT / "data/processed/S69_summary.json"
STUDY = ROOT / "outputs/phase1/phase1_context_study.json"
BASE_STUDY = ROOT / "outputs/phase1/phase1_integration_study.json"


def rows(name: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO((ROOT / "data/processed" / name).read_text(encoding="utf-8"))))


class BuildTests(unittest.TestCase):
    @unittest.skipUnless(B.ACQ.exists() and (B.ACQ / "C_economic_activity/ghsl").exists(), "Phase 1 acquisition folder not present")
    def test_s69_outputs_reproduce(self):
        files = B.build()
        for name, data in files.items():
            self.assertEqual((ROOT / "data" / "processed" / name).read_bytes(), data, name)

    def test_summary_counts_and_checks(self):
        s = json.loads(SUMMARY.read_text(encoding="utf-8"))["outputs"]
        pub = s["S69_kgis_public_candidates.csv"]
        self.assertEqual(pub["rows"], sum(pub["by_kind"].values()))
        self.assertEqual(set(pub["by_kind"]), set(B.KINDS))
        ctx = s["S69_point_context.csv"]
        # every location gets a GHSL value (Karnataka lies inside tiles R7_C26 and R8_C26)
        self.assertEqual(ctx["non_blank_counts"]["ghsl_nres_m2_within_500m_2020"], ctx["rows"])
        self.assertEqual(ctx["non_blank_counts"]["ghsl_smod_2020"], ctx["rows"])
        eco = s["S69_district_economy.csv"]
        self.assertEqual(eco["rows"], 31)
        self.assertEqual(eco["unmatched_lgd"], [])
        self.assertTrue(eco["table_1_9"]["bengaluru_urban_pci_855960"])
        self.assertTrue(eco["table_1_9"]["kalaburagi_pci_144449"])
        self.assertAlmostEqual(eco["table_1_9"]["gddp_share_sum"], 100.0, delta=0.5)
        self.assertEqual(eco["table_8_7_units_total_verified"], 31)
        urb = s["S69_ghsl_urban_cells.csv"]
        self.assertTrue(all(int(k) >= B.SMOD_URBAN_MIN for k in urb["by_class"]))

    def test_economy_rows(self):
        r = {x["district"]: x for x in rows("S69_district_economy.csv")}
        self.assertEqual(r["Bengaluru Urban"]["gddp_share_pct"], "40.4")
        self.assertEqual(r["Bengaluru Urban"]["per_capita_income_rs"], "855960")
        self.assertEqual(r["Kalaburagi"]["per_capita_income_rs"], "144449")
        # unverifiable employment totals stay blank instead of guessed
        for x in r.values():
            if x["msme_employment_total_found_in_table_text"] == "no":
                self.assertEqual(x["msme_employment_dec2025"], "")

    def test_mollweide_round_trip(self):
        for lat, lon in ((12.97, 77.59), (17.9, 74.2), (11.6, 78.5)):
            x, y = B.moll(lon, lat)
            la, lo = B.inv_moll(x, y)
            self.assertAlmostEqual(la, lat, places=9)
            self.assertAlmostEqual(lo, lon, places=9)

    def test_segment_distance(self):
        # 0.01 deg of latitude is about 1,105.7 m on the segment's perpendicular
        d = B.seg_dist_m(12.01, 77.0, (76.99, 12.0), (77.01, 12.0))
        self.assertAlmostEqual(d, 1105.74, delta=1.0)
        self.assertAlmostEqual(B.seg_dist_m(12.0, 77.0, (77.0, 12.0), (77.0, 12.0)), 0.0)


class OptionTests(unittest.TestCase):
    def test_defaults_are_the_previous_baseline(self):
        self.assertEqual(CFG["planner"]["candidate_sources"]["value"], "osm")
        self.assertEqual(CFG["decision"]["land_screen"]["value"], "off")
        self.assertEqual(CFG["norms"]["urban_basis"]["value"], "osm_proxy")
        self.assertIn("ghsl_smod", CFG["norms"]["urban_basis"]["options"])

    def test_land_screen_labels(self):
        base = {"kind": "fuel", "category": "C", "govt_land_pct": None}
        self.assertEqual(PL.land_screen(base, CFG), "no government parcel recorded")
        self.assertEqual(PL.land_screen({**base, "govt_land_pct": 20.0}, CFG), "not public")
        self.assertEqual(PL.land_screen({**base, "govt_land_pct": 50.0}, CFG), "government land (50% of parcel)")
        self.assertEqual(PL.land_screen({**base, "kind": "stu_depot"}, CFG), "public premise")
        self.assertEqual(PL.land_screen({**base, "kind": "parking", "category": "B"}, CFG), "public premise")
        self.assertEqual(PL.land_screen({**base, "kind": "parking", "category": "C"}, CFG), "no government parcel recorded")
        self.assertTrue(PL.land_screen_pass({**base, "govt_land_pct": 100.0}, CFG))
        self.assertFalse(PL.land_screen_pass({**base, "govt_land_pct": 49.9}, CFG))

    def test_urban_basis_smod(self):
        v = {"amenities": 0, "city_town": False, "anchor_km": None, "smod": 30}
        self.assertFalse(gaps.is_urban(v, 5, 3))
        self.assertTrue(gaps.is_urban(v, 5, 3, "ghsl_smod"))
        self.assertFalse(gaps.is_urban({**v, "smod": None}, 5, 3, "ghsl_smod"))
        with self.assertRaises(C.EngineError):
            gaps.is_urban({"amenities": 0, "city_town": True, "anchor_km": 1}, 5, 3, "ghsl_smod")

    def test_export_columns_append_only(self):
        cols = decision.PROPOSAL_COLUMNS
        self.assertEqual(cols[36], "checks_before_building")  # the original 37
        self.assertEqual(cols[37:49][-1], "kiadb_estate")       # then the 12 S68 columns
        self.assertEqual(cols[49], "land_screen")               # then S69
        self.assertEqual(len(cols), 60)


@unittest.skipUnless(STUDY.exists() and BASE_STUDY.exists(), "studies not built")
class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = json.loads(STUDY.read_text(encoding="utf-8"))
        cls.b = json.loads(BASE_STUDY.read_text(encoding="utf-8"))

    def test_baseline_unchanged(self):
        for k in ("sites", "objective", "public_cost_inr_lakh", "underserved_settlements_reached", "chosen_candidate_ids"):
            self.assertEqual(self.s["baseline"][k], self.b["baseline"][k], k)
        self.assertEqual(self.s["baseline"]["sites"], 612)  # 620 before the public-access rule of 2026-12-13

    def test_options_change_outputs(self):
        k = self.s["kgis_public_candidates"]
        self.assertGreater(k["added"], 0)
        self.assertNotEqual(k["portfolio"]["chosen_candidate_ids"], self.s["baseline"]["chosen_candidate_ids"])
        self.assertTrue(any(x in k["portfolio"]["by_kind"] for x in B.KINDS))
        ls = self.s["land_screen"]["osm"]
        self.assertGreater(ls["excluded"], 0)
        self.assertEqual(set(ls["portfolio"]["land_screen"]), {"public premise", "government land"})
        u = self.s["urban_basis"]
        self.assertEqual(u["ghsl_smod"]["urban_cells"], u["smod_cells"])
        self.assertTrue(all(int(c) >= CFG["norms"]["urban_basis"]["smod_min_class"] for c in u["smod_by_class"]))


if __name__ == "__main__":
    unittest.main()
