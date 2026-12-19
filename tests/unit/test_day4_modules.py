"""Day 4 qualitative candidate-zone and illustrative finance checks."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from financial_model import build_financial_model as finance
from site_selection import build_candidates as sites

ROOT = Path(__file__).resolve().parents[2]


class Day4ModulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = sites.build_candidate_outputs(ROOT)
        cls.model = finance.build_model_payload()

    def test_candidate_is_gadag_evidence_review_zone_without_fake_point_or_score(self):
        analysis = self.site["candidate_analysis.json"]
        self.assertEqual(analysis["candidate_count"], 1)
        candidate = analysis["candidate_zones"][0]
        self.assertEqual(candidate["district_name_2011"], "Gadag")
        self.assertEqual(candidate["candidate_type"], "evidence_verification_zone")
        self.assertIsNone(candidate["latitude"])
        self.assertIsNone(candidate["longitude"])
        self.assertIsNone(candidate["investment_priority"])
        self.assertFalse(analysis["demand_join_applied"])
        self.assertIsNone(analysis["weights"])
        self.assertIn("not a confirmed infrastructure shortage", " ".join(candidate["data_limitations"]))

    def test_zone_geojson_retains_census_geometry_and_has_no_telangana(self):
        geojson = self.site["candidate_zones.geojson"]
        self.assertEqual(geojson["metadata"]["boundary_vintage"], "Census 2011")
        feature = next(item for item in geojson["features"] if item["properties"]["feature_role"] == "candidate_investigation_zone")
        self.assertEqual(feature["properties"]["census_2011_district_name"], "Gadag")
        self.assertEqual(feature["geometry"]["type"], "Polygon")
        self.assertGreater(len(feature["geometry"]["coordinates"][0]), 100)
        self.assertNotIn("Telangana", json.dumps(geojson))

    def test_finance_calculation_formula_and_missingness(self):
        config = dict(finance.CONFIGURATIONS["ac_2port"])
        common = dict(finance.COMMON_DEFAULTS)
        scenario = dict(finance.SCENARIOS[1])
        result = finance.calculate_scenario(config, common, scenario)["financial_metrics"]
        self.assertAlmostEqual(result["initial_capex_inr"], 800_000)
        self.assertAlmostEqual(result["annual_energy_delivered_kwh"], 14.8 * 24 * 330 * 0.16)
        self.assertAlmostEqual(result["annual_revenue_inr"], result["annual_energy_delivered_kwh"] * 17)
        self.assertAlmostEqual(result["annual_opex_inr"], sum(result["annual_opex_breakdown_inr"].values()))
        self.assertAlmostEqual(result["annual_operating_margin_inr"], result["annual_revenue_inr"] - result["annual_opex_inr"])
        zero_price = {**scenario, "electricity_purchase_tariff_inr_per_kwh": 0.0, "charging_tariff_inr_per_kwh": 0.0}
        zero_result = finance.calculate_scenario(config, common, zero_price)
        self.assertEqual(zero_result["calculation_status"], "illustrative_only_not_bankable")
        self.assertEqual(zero_result["financial_metrics"]["annual_revenue_inr"], 0)
        config["hardware_cost_inr"] = None
        missing = finance.calculate_scenario(config, common, scenario)
        self.assertEqual(missing["calculation_status"], "incomplete_inputs")
        self.assertIsNone(missing["financial_metrics"])
        self.assertIn("hardware_cost_inr", missing["missing_inputs"])

    def test_finance_scenario_and_sensitivity_structure(self):
        self.assertEqual(set(self.model["configurations"]), {"ac_2port", "dc_1port", "mixed_ac_dc"})
        self.assertEqual([scenario["id"] for scenario in self.model["scenarios"]], ["conservative", "base", "optimistic"])
        self.assertEqual(self.model["model_status"], "illustrative_only_not_bankable")
        self.assertIsNone(self.model["input_register"][0]["source_date"])
        for config_id in self.model["configurations"]:
            sensitivity = self.model["sensitivity_by_configuration_and_scenario"][config_id]["base"]
            self.assertEqual(len(sensitivity["utilisation"]), 6)
            self.assertEqual(len(sensitivity["capital_cost_multiplier"]), 5)
            self.assertEqual(len(sensitivity["electricity_purchase_tariff"]), 5)
            self.assertEqual(len(sensitivity["charging_tariff"]), 5)

    def test_frontend_is_linked_to_local_exports_and_discloses_limitations(self):
        # Overhaul Portion 1: the candidate-zone section is removed (module kept); the stand-alone financial calculator is
        # integrated into Scenario Workspace Phase 4 as "Operator economics (illustrative)" and its section removed.
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "src/app.js").read_text(encoding="utf-8")
        site_module = (ROOT / "src/modules/site-selection.js").read_text(encoding="utf-8")
        econ_module = (ROOT / "src/modules/operator-economics.js").read_text(encoding="utf-8")
        workspace = (ROOT / "src/modules/scenario-workspace.js").read_text(encoding="utf-8")
        self.assertNotIn('id="site-selection-module"', page)
        self.assertNotIn('id="financial-model-module"', page)
        self.assertNotIn("initFinancialModelModule", app)
        self.assertFalse((ROOT / "src/modules/financial-model.js").exists(), "the disconnected calculator module is removed after integration")
        self.assertIn("/outputs/site_selection/candidate_analysis.json", site_module)
        self.assertIn("/outputs/site_selection/candidate_zones.geojson", site_module)
        self.assertIn("/outputs/financial_model/scenario_model.json", econ_module)
        self.assertIn("Operator economics (illustrative)", workspace)
        self.assertIn("not a forecast, profitability finding or bankable estimate", workspace)
        self.assertIn("No records in these source snapshots does not mean no chargers exist", json.dumps(self.site))
        self.assertIn("Do not treat results as a forecast", self.model["warning"])
        self.assertIn('status: "invalid"', econ_module)

    def test_builders_refuse_to_overwrite_modified_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            out = Path(temporary)
            first = sites.build(root=ROOT, out_dir=out / "sites")
            self.assertTrue(all(item["status"] == "created" for item in first.values()))
            second = sites.build(root=ROOT, out_dir=out / "sites")
            self.assertTrue(all(item["status"] == "unchanged" for item in second.values()))
            model_out = out / "finance"
            self.assertEqual(finance.build(model_out)["scenario_model.json"]["status"], "created")
            self.assertEqual(finance.build(model_out)["scenario_model.json"]["status"], "unchanged")
            (model_out / "scenario_model.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                finance.build(model_out)


if __name__ == "__main__":
    unittest.main()
