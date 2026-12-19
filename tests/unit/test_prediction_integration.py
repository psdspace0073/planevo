"""Integration, end-to-end, data-integrity, reproducibility and interface tests for the engine.

These need the processed datasets in data/ (gitignored) and are skipped when they are absent.
One full in-memory rebuild runs per test class; the saved outputs/prediction/ files must be
byte-identical to it (reproducibility), and the documented entry point must succeed.

Run: PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_prediction_integration -v
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evinfra.prediction import common as C
from evinfra.prediction import pipeline as P

ROOT = C.ROOT
OUT = C.OUT_DIR
NEEDED = [ROOT / "data" / "processed" / "S35_ka_bev_rto_class_month.csv", ROOT / "data" / "processed" / "S19_karnataka_bee_pcs_sites.csv"]
BBOX = C.load_config()["state"]["bbox"]


def have_data() -> bool:
    return all(p.exists() for p in NEEDED)


@unittest.skipUnless(have_data(), "processed datasets not present (data/ is gitignored)")
class EngineIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        res = P.build()
        cls.payloads = res["payloads"]
        cls.man, cls.checks = P.manifest(cls.payloads, res["provenance"])

    # ---------------- reproducibility
    def test_saved_outputs_are_byte_identical_to_a_fresh_build(self):
        for name, obj in self.payloads.items():
            path = OUT / name
            self.assertTrue(path.exists(), f"{name} missing; run the pipeline")
            want = obj if isinstance(obj, bytes) else C.serialize(obj)
            self.assertEqual(path.read_bytes(), want, f"{name} differs from a fresh build")
        self.assertEqual((OUT / "run_manifest.json").read_bytes(), C.serialize(self.man))
        self.assertEqual((OUT / "checksums_sha256.txt").read_bytes(), self.checks)

    def test_checksums_file_matches_files_on_disk(self):
        for line in (OUT / "checksums_sha256.txt").read_text(encoding="utf-8").splitlines():
            digest, rel = line.split("  ", 1)
            self.assertEqual(C.sha256_file(ROOT / rel), digest, rel)

    # ---------------- schema and claim integrity
    def test_every_stage_has_status_and_provenance_and_no_forbidden_fields(self):
        for name, obj in self.payloads.items():
            if name.endswith(".geojson") or isinstance(obj, bytes):
                continue
            self.assertIn("provenance", obj, name)
            self.assertIn("config_sha256", obj["provenance"], name)
            text = C.serialize(obj).decode("utf-8")
            for bad in C.FORBIDDEN_FIELDS:
                self.assertNotIn(f'"{bad}"', text, name)
            if name not in ("supply_sites.json", "engine_summary.json"):
                self.assertIn(obj.get("status"), C.STATUSES, name)

    def test_inputs_are_hashed_and_policy_pdfs_match_the_register(self):
        audit = self.payloads["data_audit.json"]
        for k, v in audit["datasets"]["policy_pdfs"].items():
            self.assertTrue(v["matches_register_or_pin"], k)
        hashes = audit["provenance"]["inputs_sha256"]
        for rel, digest in hashes.items():
            self.assertEqual(C.sha256_file(ROOT / rel), digest, rel)

    # ---------------- data integrity
    def test_registration_input_integrity(self):
        s35 = self.payloads["data_audit.json"]["datasets"]["S35"]
        self.assertEqual(s35["months_present"], 57)
        self.assertEqual(s35["months_missing_from_range"], [])
        self.assertEqual(s35["duplicate_keys"], 0)
        self.assertEqual(s35["negative_values"], 0)
        fc = self.payloads["demand_forecast.json"]
        annual = fc["statewide"]["observed_annual"]
        self.assertEqual([annual[y] for y in ("2022", "2023", "2024", "2025", "2026")],
                         [95770, 152715, 179238, 203698, 232343])  # S35 summary / statewide VAHAN export
        self.assertTrue(fc["segment_sum_check"]["equal"])

    def test_supply_lineage_counts_and_bounds(self):
        sup = self.payloads["supply_summary.json"]
        self.assertEqual(sup["lineage_check"]["BEE"]["expected"], 6056)
        self.assertEqual(sup["lineage_check"]["OCM"]["expected"], 386)
        self.assertEqual(sup["lineage_check"]["OSM"]["expected"], 67)
        self.assertEqual(sum(sup["grades"].values()), sup["sites"])
        self.assertLessEqual(sup["build_stats"]["link_distance_m_max"]["BEE-OCM"], 100.0)
        radii = [r["grade_A"] for r in sup["radius_sensitivity"]]
        self.assertEqual(radii, sorted(radii), "grade-A count must grow with the link radius")
        cols = self.payloads["supply_sites.json"]["columns"]
        ilat, ilon = cols.index("lat"), cols.index("lon")
        for row in self.payloads["supply_sites.json"]["rows"]:
            self.assertTrue(BBOX["lat_min"] <= row[ilat] <= BBOX["lat_max"] and BBOX["lon_min"] <= row[ilon] <= BBOX["lon_max"])
        # Gadag (Census 2011 code 561 = LGD 537) has BEE listings, so the old "no records" zone is superseded
        self.assertEqual(sup["by_unit"]["537"]["grade_B"], 16)

    def test_no_telangana_or_out_of_state_records(self):
        for name in ("supply_sites.json", "portfolio.json"):
            text = C.serialize(self.payloads[name]).decode("utf-8")
            self.assertNotIn("Telangana", text, name)

    # ---------------- forecasting: leakage and validation
    def test_backtest_has_all_folds_and_no_leakage(self):
        fc = self.payloads["demand_forecast.json"]
        rows = fc["backtest_table"]
        self.assertEqual(len({r["origin"] for r in rows}), 13)
        self.assertEqual(len(rows), 13 * 12 * 6)
        for r in rows:
            self.assertEqual(r["train_last_month"], r["origin"])
            self.assertGreater(r["target_month"], r["origin"])
        st = fc["statewide"]
        self.assertTrue(st["selected_beats_seasonal_naive"])
        self.assertIn("passed", st["test_a"])
        self.assertIn("passed", st["range_honesty"])
        for p in st["forecast"]:
            self.assertLessEqual(p["p10"], p["p50"])
            self.assertLessEqual(p["p50"], p["p90"])
            self.assertEqual(p["status"], C.MODELLED if p["horizon"] <= 12 else C.SCENARIO)

    def test_units_cover_every_registration(self):
        units = self.payloads["demand_forecast.json"]["district_units"]["units"]
        self.assertEqual(len(units), 29)
        total = sum(u["observed_cumulative_from_2022_01"] for u in units.values())
        self.assertEqual(total, self.payloads["demand_forecast.json"]["statewide"]["observed_cumulative_from_2022_01"])

    # ---------------- gaps
    def test_gap_layers_are_consistent(self):
        g = self.payloads["gap_layers.json"]
        runs = g["g1_corridor"]["runs"]
        for d in ("all_public", "car_capable", "dc_car"):
            gaps = [runs[f"{d}|all|S{s}"]["gap_km"] for s in (15, 20, 25)]
            self.assertEqual(gaps, sorted(gaps, reverse=True), "a longer spacing cannot create more gap km")
            self.assertGreaterEqual(runs[f"{d}|gradeA|S20"]["gap_km"], runs[f"{d}|all|S20"]["gap_km"])
        self.assertGreaterEqual(runs["dc_car|all|S20"]["gap_km"], runs["car_capable|all|S20"]["gap_km"])
        self.assertGreaterEqual(runs["car_capable|all|S20"]["gap_km"], runs["all_public|all|S20"]["gap_km"])
        seg_km = sum(s["gap_km"] for s in g["g1_corridor"]["segments"])
        self.assertAlmostEqual(seg_km, runs["dc_car|all|S20"]["gap_km"], delta=1.0)
        self.assertEqual(len(g["district_rollup"]["rows"]), 31)
        for fam, v in g["rank_stability"].items():
            self.assertEqual(v["publish"], "ranks" if v["median_spearman"] >= 0.8 else "tertiles", fam)

    # ---------------- requirements
    def test_requirement_is_max_of_norm_and_energy(self):
        rq = self.payloads["requirements.json"]
        for r in rq["requirement_car_family"].values():
            self.assertEqual(r["requirement_2027_12"], max(r["norm_sites_corridor_plus_urban"], r["energy_additional_car_chargers_2027_12"]))
        e = rq["energy_requirement"]["2027-12"]
        self.assertLessEqual(e["central_low"]["car"]["additional_chargers"], e["base"]["car"]["additional_chargers"])
        self.assertLessEqual(e["base"]["car"]["additional_chargers"], e["central_high"]["car"]["additional_chargers"])
        for row in rq["district_units"]["rows"]:
            for fam in ("car", "lev"):
                self.assertIn("state", row["region_state"][fam])

    # ---------------- planner
    def test_portfolio_is_feasible_deterministic_and_beats_baselines(self):
        pl = self.payloads["portfolio.json"]
        for mode, pf in pl["portfolios"].items():
            m = pf["measures"]
            self.assertLessEqual(m["public_cost_inr_lakh"], pf["budget_inr_lakh"] + 1e-6, mode)
            self.assertTrue(m["category_cap"]["within_cap"], mode)
            self.assertGreater(m["objective"], pf["baselines"]["random"]["objective_p95"], mode)
        sites = pl["sites"]["efficiency"]
        self.assertEqual(len({s["candidate_id"] for s in sites}), len(sites))
        for s in sites:
            self.assertEqual(s["tier"], "model-selected candidate")
            self.assertTrue(BBOX["lat_min"] <= s["lat"] <= BBOX["lat_max"])
            c = s["cost_inr_lakh"]
            self.assertAlmostEqual(c["public_cost"] + c["operator_contribution"], c["total_project_cost"], places=3)
        total = sum(s["cost_inr_lakh"]["public_cost"] for s in sites)
        self.assertAlmostEqual(total, pl["portfolios"]["efficiency"]["measures"]["public_cost_inr_lakh"], places=1)
        for row in pl["budget_curve"]:
            self.assertTrue(row["efficiency"]["beats_random_p95"], row["budget_inr_lakh"])

    # ---------------- backtest
    def test_backtest_follows_preregistration_and_reports_verdict(self):
        bt = self.payloads["planner_backtest.json"]
        pre = json.loads((ROOT / "configs" / "prediction_backtest_preregistration.json").read_text(encoding="utf-8"))
        self.assertEqual(bt["preregistration"]["rule"], pre["pass_rule"])
        self.assertEqual(len(bt["seeds"]), 5)
        expect = bt["primary_condition_met"] and bt["secondary_condition"]["met"]
        self.assertEqual(bt["verdict"], "PASS" if expect else "FAIL")
        lo, hi = bt["pooled_efficiency"]["bootstrap_95ci"]
        self.assertLessEqual(lo, bt["pooled_efficiency"]["ratio_planner_to_random"])
        self.assertLessEqual(bt["pooled_efficiency"]["ratio_planner_to_random"], hi)
        for s in bt["seeds"]:
            self.assertIn("no hidden site", s["leakage_check"])

    # ---------------- national
    def test_national_layer_reconciles(self):
        nat = self.payloads["national_indicators.json"]
        self.assertTrue(nat["reconciles_to_s16_rows"])
        self.assertEqual(nat["totals"]["bee_rows"], 39641)
        self.assertEqual(nat["unmatched"], {"in_bee_only": [], "in_s24_only": []})
        self.assertEqual(nat["karnataka"]["bee_rows"], 8246)

    # ---------------- gap closure (Design doc methodology)
    def test_five_independent_gap_flags_per_unit_and_family(self):
        ds = self.payloads["decision_support.json"]
        rows = ds["gap_register"]["rows"]
        self.assertEqual(len(rows), 29 * 2)
        for r in rows:
            self.assertEqual(set(r["flags"]), {"access", "capacity", "reliability", "resilience", "policy"})
            self.assertNotIn("score", r)
            self.assertIsNone(r["flags"]["reliability"]["value"], "uptime must never be invented")

    def test_capacity_scenarios_ordered_and_allocation_conserves_energy(self):
        rq = self.payloads["requirements.json"]
        cs = rq["capacity_scenarios"]
        for fam in ("car", "lev"):
            self.assertLessEqual(cs["low"]["capacity_kwh_day_by_family"][fam], cs["central"]["capacity_kwh_day_by_family"][fam])
            self.assertLessEqual(cs["central"]["capacity_kwh_day_by_family"][fam], cs["high"]["capacity_kwh_day_by_family"][fam])
        for hz, block in rq["energy_requirement"].items():
            if hz.startswith("_"):
                continue
            for r in block.values():
                if isinstance(r, dict) and "allocation_check" in r:
                    self.assertAlmostEqual(r["allocation_check"]["total_kwh_day"], r["allocation_check"]["allocated_plus_unallocated_kwh_day"], delta=0.2)
        unit_central = sum(r["capacity_kwh_day"]["central"]["car"] for r in rq["district_units"]["rows"])
        self.assertLessEqual(unit_central, cs["central"]["capacity_kwh_day_by_family"]["car"] * 1.000001 + 1)
        for r in rq["district_units"]["rows"]:
            for fam in ("car", "lev"):
                st = r["region_state"][fam]
                self.assertTrue("pressure" in st or st["state"].startswith("Unknown"))
        self.assertTrue(rq["demand_driver_register"]["double_counting_check"]["each_parameter_driven_once"])

    def test_validation_matrix_covers_round1_tests(self):
        vm = self.payloads["decision_support.json"]["validation_matrix"]
        names = [v["test"][0] for v in vm[:7]]
        self.assertEqual(names, list("ABCDEFG"))
        by = {v["test"][0]: v["outcome"] for v in vm[:7]}
        self.assertTrue(by["C"].startswith("BLOCKED"))
        self.assertTrue(by["E"].startswith("BLOCKED"))
        self.assertEqual(by["F"], "PASS" if self.payloads["demand_forecast.json"]["statewide"]["range_honesty"]["passed"] else "FAIL")

    def test_intervention_portfolios_within_budget_and_proposals_complete(self):
        ds = self.payloads["decision_support.json"]
        for mode, p in ds["intervention_portfolios"].items():
            self.assertTrue(p["within_budget"], mode)
            self.assertLessEqual(p["total_public_cost_inr_lakh"], p["budget_inr_lakh"] + 1e-6)
        import csv as _csv
        import io as _io
        rows = list(_csv.DictReader(_io.StringIO(self.payloads["proposal_export.csv"].decode("utf-8"))))
        self.assertEqual(len(rows), ds["proposal_export"]["rows"])
        for mode in ("efficiency", "equity"):
            ids = [r["candidate_id"] for r in rows if r["mode"] == mode]
            self.assertEqual(len(ids), len(set(ids)), "a premise is proposed once per mode")
        for r in rows:
            for k in ("lat", "lon", "osm_id", "total_project_cost_inr_lakh", "public_cost_inr_lakh", "grid_connection_risk", "tier", "conditions"):
                self.assertNotEqual(r[k], "", k)
            self.assertAlmostEqual(float(r["public_cost_inr_lakh"]) + float(r["operator_contribution_inr_lakh"]), float(r["total_project_cost_inr_lakh"]), places=2)
        tc = list(_csv.DictReader(_io.StringIO(self.payloads["test_c_audit_sample.csv"].decode("utf-8"))))
        self.assertEqual(len(tc), 180)
        self.assertTrue(all(r["label_working"] == "" for r in tc), "labels must stay blank until hand-checked")

    def test_compliance_report_and_travel_time_kept_separate(self):
        g = self.payloads["gap_layers.json"]
        cr = g["compliance_report"]
        for k in ("urban_1km_grid_2024", "highway_20km_2024", "heavy_duty_100km_2024", "karnataka_intercity_50km", "norm_2022_comparison"):
            self.assertIn(k, cr)
        self.assertEqual(cr["highway_20km_2024"]["sites_needed_both_sides"], 2 * cr["highway_20km_2024"]["sites_needed_one_side"])
        tt = g["g3b_travel_time"]
        self.assertEqual(tt["status"], C.MODELLED)
        shares = [tt["thresholds_min"][k]["share_beyond"] for k in ("15", "30", "60")]
        self.assertEqual(shares, sorted(shares, reverse=True))
        self.assertEqual(g["population_weighting"]["status"], "implemented")  # S37 WorldPop (was blocked before S37)
        self.assertEqual(g["settlement_weighting"]["active"], "population")
        t10 = g["g3_access"]["runs"][f"car_capable|all|f{C.load_config()['access']['detour_factor']['value']}"]["thresholds"]["10"]
        self.assertTrue({"place_weighted_share_beyond", "population_share_beyond", "population_beyond", "population_raw_share_beyond"} <= set(t10))

    # ---------------- entry point
    def test_documented_entry_point_check_mode(self):
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
        res = subprocess.run([sys.executable, "-m", "evinfra.prediction.pipeline", "--check"], cwd=ROOT, env=env, check=False,
                             capture_output=True, text=True, timeout=900)
        self.assertEqual(res.returncode, 0, res.stderr[-1500:])
        self.assertIn("CHECK PASSED", res.stderr)


def find_browser() -> str | None:
    import shutil
    for c in (os.environ.get("EVINFRA_CHROME", ""), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome", "/usr/bin/chromium"):
        if c and Path(c).exists():
            return c
    for name in ("google-chrome", "chromium", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    return None


@unittest.skipUnless((OUT / "engine_summary.json").exists(), "engine outputs not built")
class InterfaceTests(unittest.TestCase):
    def test_frontend_reads_engine_outputs_only(self):
        # Overhaul Portion 1: the static "Predict, diagnose, plan and prove" section was removed after its unique evidence
        # moved into the Scenario Workspace (src/modules/workspace-evidence.js, labelled static).
        js = (ROOT / "src" / "modules" / "workspace-evidence.js").read_text(encoding="utf-8")
        for url in re.findall(r'"(/outputs/[^"]+)"', js):
            self.assertTrue((ROOT / url.lstrip("/")).exists(), url)
        self.assertNotIn("innerHTML", js, "data must be inserted as text, never as markup")
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('id="prediction-engine-module"', html)
        self.assertNotIn("initPredictionEngineModule", (ROOT / "src" / "app.js").read_text(encoding="utf-8"))
        self.assertFalse((ROOT / "src" / "modules" / "prediction-engine.js").exists())

    def test_module_renders_in_headless_browser(self):
        browser = find_browser()
        if not browser:
            self.skipTest("no local Chrome/Chromium found")
        import importlib.util
        import threading
        # The project's HTTP/1.1 server: the HTTP/1.0 `python -m http.server` intermittently drops
        # large concurrent fetches in Chrome on Windows (see scripts/serve_local.py).
        spec = importlib.util.spec_from_file_location("serve_local", ROOT / "scripts" / "serve_local.py")
        serve_local = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(serve_local)
        serve_local.Handler.log_message = lambda *a, **k: None
        server = serve_local.make_server(0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                res = subprocess.run(
                    [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                     "--disable-background-networking", "--disable-extensions", "--disable-sync",
                     f"--user-data-dir={tmp}", "--window-size=1400,900",
                     "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                     "--virtual-time-budget=30000", "--dump-dom", f"http://127.0.0.1:{server.server_address[1]}/index.html"],
                    check=False, capture_output=True, text=True, encoding="utf-8", timeout=300)
        finally:
            server.shutdown()
        dom = res.stdout
        summary = json.loads((OUT / "engine_summary.json").read_text(encoding="utf-8"))
        # The migrated static evidence is read into the live workspace: site stability (default configuration) fills the
        # Portfolio sites table and the district-unit view; the full evidence renders on demand in Advanced validation.
        self.assertIn("Stability (default config, static)", dom)
        self.assertRegex(dom, r"\d+% \((stable|moderately stable|sensitive)\)")
        self.assertIn("Advanced validation &amp; reliability", dom)
        self.assertNotIn("Engine outputs not available", dom)
        self.assertNotIn("could not load", dom, "another module failed to load its data")
        self.assertEqual(summary["backtest"]["verdict"], "FAIL")  # shown verdict-first in Advanced validation


if __name__ == "__main__":
    unittest.main()
