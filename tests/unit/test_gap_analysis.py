"""Tests for the transparent Day 3 infrastructure coverage export."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from gap_analysis import build_gap_analysis as gap


class GapAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payloads = gap.build_gap_analysis()
        cls.inventory = cls.payloads["charging_inventory.json"]
        cls.coverage = cls.payloads["coverage_analysis.json"]

    def test_sources_remain_separate_and_possible_overlaps_are_not_duplicates(self):
        inventory = self.inventory
        self.assertEqual(inventory["source_counts"]["OCM"], 386)
        self.assertEqual(inventory["source_counts"]["OSM"], 67)
        self.assertEqual(len(inventory["sources"]["OCM"]["records"]), 386)
        self.assertEqual(len(inventory["sources"]["OSM"]["records"]), 67)
        self.assertEqual(inventory["possible_cross_source_overlaps"]["count"], 13)
        self.assertIn("no pair is confirmed", inventory["possible_cross_source_overlaps"]["interpretation"])
        self.assertIn("not unique physical", inventory["record_count_note"])
        self.assertNotIn("unique_station_count", inventory["source_counts"])

    def test_blank_attributes_remain_null_and_zero_is_not_missing(self):
        ocm = self.inventory["sources"]["OCM"]["records"]
        osm = self.inventory["sources"]["OSM"]["records"]
        self.assertTrue(any(row["attributes"]["operator"] is None for row in ocm))
        self.assertTrue(any(row["attributes"]["capacity_tag_vehicle_places_as_tagged"] is None for row in osm))
        self.assertEqual(gap._value("0"), "0")
        self.assertIsNone(gap._value(""))
        self.assertEqual(self.coverage["source_quality"]["OCM"]["fields"]["max_connection_power_kw"]["missing_count"], 2)
        self.assertEqual(self.coverage["source_quality"]["OSM"]["fields"]["operational_status"]["missing_count"], 67)

    def test_defensible_district_matching_uses_map_builder_boundaries(self):
        coverage = self.coverage
        districts = coverage["districts"]
        self.assertEqual(len(districts), 30)
        self.assertEqual(coverage["overview"]["districts_with_no_records_in_either_snapshot"], 1)
        self.assertEqual(coverage["overview"]["district_names_with_no_records_in_either_snapshot"], ["Gadag"])
        for source, expected_total in (("OCM", 386), ("OSM", 67)):
            field = f"{source.lower()}_record_count"
            assigned_total = sum(district[field] for district in districts)
            unassigned = coverage["overview"][f"unassigned_{source.lower()}_records"]
            self.assertEqual(assigned_total + unassigned, expected_total)
        self.assertEqual(coverage["overview"]["unassigned_ocm_records"], 1)
        self.assertEqual(coverage["overview"]["unassigned_osm_records"], 0)
        self.assertIn("Point-in-polygon", self.inventory["district_assignment"]["method"])

    def test_no_demand_district_join_or_demand_charger_ratio(self):
        reference = self.coverage["rto_demand_reference"]
        self.assertFalse(reference["district_mapping_applied"])
        self.assertFalse(reference["demand_to_charger_ratio_calculated"])
        self.assertTrue(any("RTO-level" in item["reason"] for item in self.coverage["comparisons_omitted"]))
        self.assertFalse(any("demand_to_charger_ratio" in key for key in self.coverage))

    def test_provenance_confidence_and_missingness_method_are_disclosed(self):
        self.assertIn("input_sha256", self.inventory["provenance"])
        self.assertEqual(set(self.inventory["sources"]), {"OCM", "OSM"})
        indicators = self.coverage["indicators"]
        self.assertEqual(len(indicators), 5)
        for indicator in indicators:
            self.assertTrue(indicator["definition"])
            self.assertTrue(indicator["formula"])
            self.assertTrue(indicator["inputs"])
            self.assertTrue(indicator["assumptions"])
            self.assertTrue(indicator["limitations"])
            self.assertTrue(indicator["confidence"])
        missingness = next(item for item in indicators if item["id"] == "source_attribute_completeness")
        self.assertIn("not zero", missingness["assumptions"][0])

    def test_karnataka_only_and_no_telangana_records(self):
        serialized = json.dumps(self.inventory, ensure_ascii=False)
        self.assertNotIn("Telangana", serialized)
        all_records = self.inventory["sources"]["OCM"]["records"] + self.inventory["sources"]["OSM"]["records"]
        self.assertEqual(len(all_records), 453)
        self.assertEqual(len({(row["source_id"], row["record_id"]) for row in all_records}), 453)

    def test_frontend_loads_exported_files_and_reuses_existing_map(self):
        root = Path(__file__).resolve().parents[2]
        module = (root / "src/modules/gap-analysis.js").read_text(encoding="utf-8")
        app = (root / "src/app.js").read_text(encoding="utf-8")
        page = (root / "index.html").read_text(encoding="utf-8")
        self.assertIn("/outputs/gap_analysis/coverage_analysis.json", module)
        self.assertIn("/outputs/gap_analysis/charging_inventory.json", module)
        self.assertIn("initGapAnalysisModule", app)
        self.assertIn('id="gap-analysis-module"', page)
        self.assertIn('data-db-src="outputs/maps/karnataka_ev_charging_map_redesign.html"', page)
        self.assertIn("gap-record-search", page)

    def test_export_is_reproducible_and_refuses_different_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            out_dir = Path(temporary)
            first = gap.build(out_dir=out_dir)
            second = gap.build(out_dir=out_dir)
            self.assertEqual({key: value["sha256"] for key, value in first.items()}, {key: value["sha256"] for key, value in second.items()})
            self.assertTrue(all(value["status"] == "created" for value in first.values()))
            self.assertTrue(all(value["status"] == "unchanged" for value in second.values()))
            target = out_dir / "coverage_analysis.json"
            target.write_text("{}\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                gap.write_new(target, b"different\n")
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {})


if __name__ == "__main__":
    unittest.main()
