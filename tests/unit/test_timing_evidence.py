"""Tests for the timing, region-classification and unblocked-capability work of 2026-12-09 (S62-S66, H5/H7, A2, A5, F8).

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_timing_evidence -v
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from evinfra.prediction import common as C  # noqa: E402
from evinfra.prediction import forecast, prediction_archive, requirements as R  # noqa: E402

CFG = json.loads((ROOT / "configs" / "prediction_engine.json").read_text(encoding="utf-8"))
PROC = ROOT / "data" / "processed"


def rows_of(name: str) -> list[dict]:
    with open(PROC / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class EvidenceFilesTest(unittest.TestCase):
    @unittest.skipIf(shutil.which("pdftotext") is None, "pdftotext needed to re-verify transcriptions")
    def test_s65_rebuild_matches(self):
        from evinfra.analysis import build_timing_evidence as B
        files, _ = B.build()
        for name, data in files.items():
            self.assertEqual((PROC / name).read_bytes(), data, name)

    def test_raw_documents_have_manifests(self):
        for p in (ROOT / "data" / "raw").glob("S6[234]_*"):
            if not p.name.endswith(".manifest.json"):
                m = json.loads(p.with_name(p.name + ".manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(m["bytes"], p.stat().st_size)


class PolicyBreaksTest(unittest.TestCase):
    def test_every_break_is_dated_from_an_original_document(self):
        breaks = CFG["demand_evidence"]["policy_breaks"]
        self.assertEqual([b["date"] for b in breaks], ["2023-06", "2024-04", "2024-10"])
        for b in breaks:
            self.assertEqual(b["basis"], "officially_reported")
            self.assertIn("S.O.", b["instrument"])
            self.assertTrue(b["break_test"].startswith("S66 test"))
        s65 = {r["model_month"] for r in rows_of("S65_policy_breaks.csv")}
        self.assertEqual(s65, {b["date"] for b in breaks})


class ConnectionDeadlinesTest(unittest.TestCase):
    def test_karnataka_values_match_the_regulation_rows(self):
        dl = CFG["decision"]["connection_deadlines_days"]
        rows = rows_of("S65_connection_deadlines.csv")
        kerc = {(r["supply_case"], r["applies_to"]): r["days"] for r in rows if r["instrument"].startswith("KERC (Rights")}
        ka = dl["applicable_in_karnataka"]
        self.assertEqual([ka["existing_network"][k] for k in ("metro", "other_municipal", "rural")],
                         [int(kerc[("existing network", a)]) for a in ("Metro cities", "other Municipal areas", "rural areas")])
        self.assertEqual(ka["extension_of_mains"]["hv_11kv"], int(kerc[("extension of distribution mains", "11 kV supply (HT)")]))
        self.assertIsNone(ka["new_substation"]["days"])
        self.assertFalse(dl["central_maximum"]["hilly_rural_applies_to_karnataka"])
        self.assertEqual(dl["previous"]["basis"], "cited_unverified")


class LeadTimeTest(unittest.TestCase):
    def test_selector_and_previous_values(self):
        lt = C.lead_time(CFG)
        self.assertEqual((lt["selected"], lt["low"], lt["base"], lt["high"]), ("programme_evidence", 12, 24, 36))
        prev = json.loads(json.dumps(CFG))
        prev["region_states"]["lead_time_months"]["basis_selected"] = "previous_assumption"
        self.assertEqual([C.lead_time(prev)[k] for k in ("low", "base", "high")], [6, 12, 18])

    def test_evidence_rows_support_the_bounds(self):
        lead = {r["observation"][:20]: r for r in rows_of("S65_lead_time_evidence.csv")}
        plan = next(r for k, r in lead.items() if "planned" in r["observation"])
        obs = next(r for r in lead.values() if r["share_complete"] and float(r["share_complete"]) > 0)
        self.assertAlmostEqual(float(plan["months"]), 12, delta=0.5)
        self.assertGreater(float(obs["months"]), 35)
        self.assertLess(float(obs["share_complete"]), 1)


def unit(key, ratio_car, last12, next12, chargers=5):
    return {"unit_key": key, "demand_to_capacity_central": {"car": ratio_car, "lev": ratio_car}, "last_12_months": last12,
            "next_12_months_p50": next12, "compatible_chargers_listed": {"car": chargers, "lev": chargers}}


class RegionStateTest(unittest.TestCase):
    TH = {"pressure_quantile": 0.5, "capacity_insufficient_ratio": 1.0, "rising_ratio": 1.0,
          "min_registrations_last_12m": 300, "min_listed_chargers": 1}

    def test_borderline_flag_never_changes_state(self):
        rows = [unit("a", 0.2, 1000, 1200), unit("b", 0.5, 1000, 1010), unit("c", 0.52, 1000, 900), unit("d", 2.0, 1000, 1500)]
        plain = [dict(r) for r in rows]
        R.classify_region_states(plain, self.TH)
        R.classify_region_states(rows, self.TH, {"pressure_relative": 0.1, "trend_ratio": 0.05})
        for a, b in zip(plain, rows):
            self.assertEqual(a["region_state"]["car"]["state"], b["region_state"]["car"]["state"])
        flags = {r["unit_key"]: r["region_state"]["car"]["borderline"] for r in rows}
        self.assertIn("trend", flags["b"])
        self.assertIn("pressure", flags["b"])
        self.assertEqual(flags["d"], [])

    def test_minimum_thresholds_make_units_unknown(self):
        rows = [unit("a", 0.2, 100, 200), unit("b", 0.5, 1000, 1200, chargers=0), unit("c", 0.6, 1000, 1200)]
        R.classify_region_states(rows, self.TH)
        self.assertTrue(rows[0]["region_state"]["car"]["state"].startswith("Unknown"))
        self.assertTrue(rows[1]["region_state"]["car"]["state"].startswith("Unknown"))
        self.assertFalse(rows[2]["region_state"]["car"]["state"].startswith("Unknown"))


def spike_inputs(series: dict[str, list[int]], months: list[str], cls: str = "M-CYCLE/SCOOTER") -> SimpleNamespace:
    s35 = [{"rto_code": rto, "month_end_date": f"{m}-28", "vehicle_class": cls, "bev_registrations": str(v)}
           for rto, ys in series.items() for m, v in zip(months, ys)]
    return SimpleNamespace(s35=s35)


class SpikeRuleTest(unittest.TestCase):
    MONTHS = [f"2023-{i:02d}" for i in range(1, 13)] + [f"2024-{i:02d}" for i in range(1, 7)]

    def cfg(self, rule):
        c = json.loads(json.dumps(CFG))
        c["demand_evidence"]["spike_rule"]["value"] = rule
        return c

    def test_market_wide_surge_is_not_bulk_and_local_spike_is(self):
        base = [100] * 18
        a, b, c = list(base), list(base), list(base)
        for ys in (a, b):
            ys[14] = 400            # 2024-03: every office surges (pre-deadline month)
        c[14] = 400
        c[15] = 100
        local = list(base)
        local[16] = 500             # 2024-05: one office only
        flat = {f"KA{20 + i}": list(base) for i in range(20)}  # a state has many offices; one office barely moves the total
        for ys in flat.values():
            ys[14] = 400
        inp = spike_inputs({"KA01": a, "KA02": b, "KA03": c, "KA04": local, **flat}, self.MONTHS)
        rel = forecast.registration_spikes(inp, self.cfg("relative_to_state"), self.MONTHS)
        absr = forecast.registration_spikes(inp, self.cfg("absolute"), self.MONTHS)
        by = {(s["rto"], s["month"]): s for s in rel}
        self.assertFalse(by[("KA01", "2024-03")]["possible_bulk"])
        self.assertEqual(by[("KA01", "2024-03")]["confidence"], "high")  # month before the 2024-04 gazetted break
        self.assertTrue(by[("KA04", "2024-05")]["possible_bulk"])
        self.assertTrue(all(s["possible_bulk"] for s in absr))
        total = sum(int(r["bev_registrations"]) for r in inp.s35)
        self.assertEqual(total, sum(sum(v) for v in (a, b, c, local, *flat.values())))  # flags never change registrations

    def test_transport_class_spike_is_labelled_fleet(self):
        base = [100] * 18
        hire = [0] * 18
        hire[16] = 600
        inp = spike_inputs({"KA09": base}, self.MONTHS)
        inp.s35 += spike_inputs({"KA09": hire}, self.MONTHS, "MOTOR CYCLE/SCOOTER-USED FOR HIRE").s35
        inp.s35 += spike_inputs({f"KA{20 + i}": base for i in range(20)}, self.MONTHS).s35
        sp = forecast.registration_spikes(inp, CFG, self.MONTHS)
        s = next(x for x in sp if x["rto"] == "KA09")
        self.assertTrue(s["classification"].startswith("possible fleet"))


class CoverageAndDimensionsTest(unittest.TestCase):
    def test_ev_share_coverage_complete_and_labelled(self):
        de = json.loads((ROOT / "outputs" / "prediction" / "demand_forecast.json").read_text(encoding="utf-8"))["demand_evidence"]
        cov = de["ev_share_rto_coverage"]
        self.assertEqual(cov["complete_last_12"], cov["offices"])
        self.assertEqual(de["ev_share_rto_months_without_denominator"], {})
        self.assertGreater(cov["denominator_months_from_s29_supplement"], 0)
        self.assertIn("never extrapolated", cov["note"])

    def test_owner_type_stays_unavailable(self):
        bd = CFG["segments"]["blocked_dimensions"]
        self.assertTrue(bd["owner_type"].startswith("unavailable"))
        self.assertTrue(bd["transport_category"].startswith("available"))


class ArchiveDriftTest(unittest.TestCase):
    def snap(self, label, observed, p50, shares):
        return {"snapshot": label, "inputs_sha256": {"x": label}, "config_sha256": label, "selected_model": "M",
                "observed": observed, "statewide_p50": p50, "next_12_p50_total": 1.0, "unit_trailing_share": shares,
                "region_state_counts": None, "lead_time_months": None}

    def test_forecast_error_only_when_measurable(self):
        a = self.snap("a", {"2026-08": 10, "2026-09": 10}, {"2026-10": 12, "2026-11": 12}, {"u": 0.5})
        b = self.snap("b", {"2026-08": 10, "2026-09": 11, "2026-10": 10}, {"2026-11": 12}, {"u": 0.6})
        d = prediction_archive.drift(a, b)
        self.assertEqual(d["demand_forecast_error"]["months"], ["2026-10"])
        self.assertAlmostEqual(d["demand_forecast_error"]["mape"], 0.2)
        self.assertEqual(d["registration_pattern"]["months_revised"], {"2026-09": [10, 11]})
        self.assertEqual(d["input_data_drift"]["changed"], ["x"])
        same = prediction_archive.drift(a, a)
        self.assertTrue(str(same["demand_forecast_error"]).startswith("not measurable"))
        self.assertTrue(same["charger_utilisation_change"].startswith("unavailable"))


class FinancialTariffTest(unittest.TestCase):
    def test_kerc_tariff_and_fixed_charge(self):
        sys.path.insert(0, str(ROOT / "src"))
        from financial_model import build_financial_model as F
        cfg = F.CONFIGURATIONS["dc_1port"]
        for sc in F.SCENARIOS:
            self.assertEqual(sc["electricity_purchase_tariff_inr_per_kwh"], 4.5)
            m = F.calculate_scenario(cfg, F.COMMON_DEFAULTS, sc)["financial_metrics"]
            self.assertAlmostEqual(m["annual_opex_breakdown_inr"]["electricity_fixed_charge"], 70 * 60 * 12)
            self.assertAlmostEqual(m["annual_opex_inr"], sum(m["annual_opex_breakdown_inr"].values()), places=1)
        self.assertEqual(F.PREVIOUS_PURCHASE_TARIFF_INR_PER_KWH["base"], 9.0)


if __name__ == "__main__":
    unittest.main()
