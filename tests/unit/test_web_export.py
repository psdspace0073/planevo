"""Read-only tests for the Day 2 local JSON export and module wiring."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from web_export import build_web_data as export


def s26_row(
    month: str,
    code: str,
    name: str,
    bov: str,
    pure: str,
    bev: str,
    has_rows: str = "yes",
) -> dict[str, str]:
    return {
        "month_end_date": month,
        "rto_code": code,
        "rto_name": name,
        "electric_bov": bov,
        "pure_ev": pure,
        "strong_hybrid_ev": "",
        "plug_in_hybrid_ev": "",
        "ev_bov_plus_pure_published": bev,
        "all_fuel_total_published": "100" if has_rows == "yes" else "",
        "source_rows": "2" if has_rows == "yes" else "0",
        "rto_has_rows_in_month": has_rows,
    }


class WebExportTests(unittest.TestCase):
    def test_json_output_structure_and_catalogue_statuses(self):
        catalogue = export.build_evidence_catalogue()
        demand = export.build_observed_demand()
        self.assertEqual(catalogue["schema_version"], 1)
        self.assertIn("sources", catalogue)
        self.assertIn("statewide_monthly", demand)
        self.assertIn("annual_rto", demand)
        self.assertIn("publication_gaps", demand)
        source_by_id = {source["source_id"]: source for source in catalogue["sources"]}
        self.assertEqual(source_by_id["S13"]["record_count"], 407)
        self.assertEqual(source_by_id["S25"]["record_count"], 42)
        self.assertEqual(source_by_id["S28"]["availability_status"], "partial")
        self.assertFalse(source_by_id["S28"]["used_for_demand"])
        self.assertIn("S31", source_by_id)
        self.assertIsNone(source_by_id["S31"]["record_count"])

    def test_statewide_sum_uses_only_published_values_and_keeps_gaps(self):
        rows = [
            s26_row("2025-01-31", "KA1", "One RTO", "10", "", "10"),
            s26_row("2025-01-31", "KA2", "Two RTO", "", "", "", "yes"),
            s26_row("2025-02-28", "KA1", "One RTO", "", "", "", "no"),
            s26_row("2025-02-28", "KA2", "Two RTO", "5", "3", "8"),
        ]
        demand = export.build_observed_demand_from_rows(rows)
        jan, feb = demand["statewide_monthly"]
        self.assertEqual(jan["published_bev_sum"], 10)
        self.assertEqual(jan["rto_months_without_published_bev"], 1)
        self.assertEqual(jan["rto_months_with_unpublished_bev_component"], 2)
        self.assertTrue(jan["publication_gaps_present"])
        self.assertEqual(feb["published_bev_sum"], 8)
        self.assertEqual(feb["rto_months_without_source_rows"], 1)
        self.assertEqual(feb["rto_months_with_published_bev"], 1)
        missing = demand["publication_gaps"]["missing_rto_month_observations"]
        self.assertEqual(len(missing), 3)
        self.assertTrue(any(reason.startswith("No S24 source rows") for row in missing for reason in row["reasons"]))
        self.assertTrue(any(reason.startswith("No published Electric") for row in missing for reason in row["reasons"]))

    def test_rto_annual_rows_are_searchable_and_no_other_geography_is_exported(self):
        rows = [
            s26_row("2025-01-31", "KA1", "Bengaluru Central", "10", "", "10"),
            s26_row("2025-01-31", "KA2", "Mysuru", "2", "1", "3"),
            s26_row("2026-01-31", "KA1", "Bengaluru Central", "4", "", "4"),
            s26_row("2026-01-31", "KA2", "Mysuru", "", "", "", "no"),
        ]
        demand = export.build_observed_demand_from_rows(rows)
        annual = demand["annual_rto"]
        mysuru = [r for r in annual if r["rto_code"] == "KA2"]
        self.assertEqual(len(mysuru), 2)
        selected_rto = [row for row in annual if row["year"] == 2026 and row["rto_code"] == "KA2"]
        self.assertEqual(len(selected_rto), 1)
        self.assertEqual(selected_rto[0]["published_bev_sum"], None)
        self.assertTrue(all(r["rto_code"].startswith("KA") for r in annual))
        self.assertEqual({r["rto_name"] for r in mysuru}, {"Mysuru"})
        serialized = json.dumps(demand)
        self.assertNotIn("Telangana", serialized)
        self.assertFalse(any("district" in key.lower() for row in annual for key in row))
        self.assertFalse(demand["provenance"]["district_mapping_applied"])
        self.assertFalse(demand["provenance"]["telangana_rows_exported"])

    def test_2026_is_labelled_partial_and_s28_zero_fills_are_excluded(self):
        rows = [
            s26_row("2025-01-31", "KA1", "One RTO", "1", "1", "2"),
            s26_row("2026-01-31", "KA1", "One RTO", "1", "", "1"),
            s26_row("2026-02-28", "KA1", "One RTO", "2", "", "2"),
        ]
        demand = export.build_observed_demand_from_rows(rows)
        latest_year_rows = [r for r in demand["statewide_monthly"] if r["month_end_date"].startswith("2026")]
        self.assertEqual({r["calendar_year_status"] for r in latest_year_rows}, {"partial year"})
        self.assertEqual(demand["time_coverage"]["latest_available_month"], "2026-02-28")
        self.assertEqual(demand["time_coverage"]["calendar_year_2026_status"], "partial through 2026-02; no later S26 month is available")
        source = next(s for s in export.build_evidence_catalogue()["sources"] if s["source_id"] == "S28")
        self.assertFalse(source["used_for_demand"])
        self.assertIn("counts blank S26 cells as zero", " ".join(source["limitations"]))

    def test_frontend_modules_load_the_exported_json_and_have_module_targets(self):
        root = Path(__file__).resolve().parents[2]
        evidence_js = (root / "src/modules/evidence.js").read_text(encoding="utf-8")
        demand_js = (root / "src/modules/demand.js").read_text(encoding="utf-8")
        app_js = (root / "src/app.js").read_text(encoding="utf-8")
        index = (root / "index.html").read_text(encoding="utf-8")
        self.assertIn("evidence_catalogue.json", evidence_js)
        self.assertIn("observed_demand.json", demand_js)
        self.assertIn("evidence-module", app_js)
        self.assertIn("demand-module", app_js)
        self.assertIn('id="evidence-module"', index)
        self.assertIn('id="demand-module"', index)
        # Overhaul Portion 1: both modules sit in the Evidence & Data section, reached from the top navigation
        self.assertIn('href="#evidence-data"', index)
        self.assertLess(index.index('id="evidence-data"'), index.index('id="demand-module"'))
        self.assertIn("row.rto_code === selectedCode", demand_js)
        self.assertIn("${row.rto_code} ${row.rto_name}`.toLowerCase().includes(query)", demand_js)
        self.assertIn('option.textContent += " · partial"', demand_js)

    def test_export_writer_never_overwrites_different_existing_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "observed_demand.json"
            output.write_bytes(b"existing artifact")
            with self.assertRaises(FileExistsError):
                export.write_new(output, b"new artifact")
            self.assertEqual(output.read_bytes(), b"existing artifact")


if __name__ == "__main__":
    unittest.main()
