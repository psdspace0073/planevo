"""Study outputs must come from the current engine (issue J): each records C.engine_stamp(), and a stamp
differing from the current config or engine source means the study predates the engine and must be rebuilt
(python -m evinfra.prediction.<study> --force). Fast: no study is rerun."""

from __future__ import annotations

import json
import unittest

from evinfra.prediction import common as C

STUDIES = {
    "capacity_model_study": "outputs/capacity/capacity_model_study.json",
    "demand_evidence_comparison": "outputs/demand/demand_evidence_comparison.json",
    "supply_evidence_comparison": "outputs/supply/supply_evidence_comparison.json",
    "population_comparison": "outputs/population/population_weighting_comparison.json",
    "timing_region_study": "outputs/timing/timing_region_study.json",
    "prediction_archive": "outputs/archive/prediction_archive.json",
    "forecast_method_study": "outputs/forecast/forecast_method_study.json",
    "matching_study": "outputs/supply/matching_validation_study.json",
    "lev_consistency_study": "outputs/capacity/lev_consistency_study.json",
    "car_requirement_study": "outputs/capacity/car_requirement_study.json",
    "planner_method_study": "outputs/planner/planner_method_study.json",
    "regional_trend_study": "outputs/region/regional_trend_study.json",
    "phase1_integration_study": "outputs/phase1/phase1_integration_study.json",
    "phase1_context_study": "outputs/phase1/phase1_context_study.json",
}


class StudyFreshnessTests(unittest.TestCase):
    def test_every_study_was_built_from_the_current_engine(self):
        now = C.engine_stamp()
        stale = []
        for name, rel in STUDIES.items():
            path = C.ROOT / rel
            if not path.exists():
                stale.append(f"{name}: missing")
                continue
            stamp = json.loads(path.read_text(encoding="utf-8")).get("engine_stamp")
            if stamp != now:
                stale.append(f"{name}: {'no stamp' if stamp is None else 'built from another engine/config'}")
        self.assertEqual(stale, [], "stale studies: rebuild with --force")

    def test_stamp_ignores_line_endings(self):
        a = C.engine_stamp()
        self.assertEqual(set(a), {"config_sha256", "engine_code_sha256"})
        self.assertEqual(a, C.engine_stamp())


if __name__ == "__main__":
    unittest.main()
