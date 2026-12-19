"""Validity tests for the VAHAN-derived data in the repository (S01, S27, S35) and the
Phase A all-fuel exports in data/raw/vahan/ (skipped until all 340 files are present)."""

from __future__ import annotations

import hashlib
import json

import pytest

from evinfra.validation import vahan_checks as vc

needs_s35 = pytest.mark.skipif(not vc.S35.exists(), reason="S35 not built (data/processed)")


@pytest.fixture(scope="module")
def s35():
    return vc.load_s35()


@needs_s35
def test_s35_structure(s35):
    assert not vc.missing_columns(s35, ["month_end_date", "rto_code", "vehicle_class", "count"])
    assert vc.bad_rto_codes(s35) == []
    assert vc.negative_counts(s35) == []
    assert vc.duplicate_keys(s35, ("month_end_date", "rto_code", "vehicle_class")) == []
    months = {r["month_end_date"] for r in s35}
    assert min(months) == "2022-01-31" and max(months) == vc.LAST_COMPLETE


@needs_s35
def test_s35_keeps_car_and_cab_classes_separate(s35):
    classes = {r["vehicle_class"] for r in s35}
    assert {"MOTOR CAR", "MOTOR CAB", "MAXI CAB"} <= classes


def test_detects_slice_config_merging_cars_and_cabs():
    """Known defect (code, not data): the slice config groups MOTOR CAR with cab classes."""
    params = json.loads(vc.SLICE_PARAMS.read_text(encoding="utf-8"))
    assert vc.car_cab_merged(params["served_vehicle_type"]["vahan_classes"])


@pytest.mark.skipif(not vc.S01.exists(), reason="S01 missing")
def test_s01_bov_and_pure_ev_add_to_total():
    assert all(vc.fuel_total_consistent(r) for r in vc.read_csv(vc.S01))


@pytest.mark.skipif(not vc.S27.exists(), reason="S27 missing")
def test_s27_karnataka_has_separate_car_and_cab_classes():
    s27 = vc.load_s27_ka()
    classes = {r["vehicle_class"] for r in s27}
    assert {"MOTOR CAR", "MOTOR CAB", "MAXI CAB", "LUXURY CAB"} <= classes
    assert vc.bad_rto_codes(s27) == []
    assert vc.negative_counts(s27) == []


PHASE_A_FILES = 340  # complete pull; tests run on whatever subset is present


def phase_a_files() -> int:
    m = vc.PHASE_A / "manifest.json"
    return len(json.loads(m.read_text(encoding="utf-8"))["files"]) if m.exists() else 0


needs_phase_a = pytest.mark.skipif(
    phase_a_files() == 0, reason="no Phase A exports in data/raw/vahan/ yet"
)


@pytest.fixture(scope="module")
def phase_a():
    rows, manifest = vc.load_phase_a()
    return [r for r in rows if r["month_end_date"] <= vc.LAST_COMPLETE], manifest


@needs_phase_a
def test_phase_a_files_match_manifest_hashes(phase_a):
    _, manifest = phase_a
    for name, f in manifest["files"].items():
        data = (vc.PHASE_A / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == f["sha256"], name
        assert f"({f['year']})" in f["title"] and f["rto_code"] in f["title"]
    assert manifest["settings"]["fuel_filter"] == "none (all fuels)"


@needs_phase_a
def test_phase_a_structure_and_continuity(phase_a):
    rows, _ = phase_a
    assert vc.bad_rto_codes(rows) == []
    assert vc.negative_counts(rows) == []
    assert vc.duplicate_keys(rows, ("month_end_date", "rto_code", "vehicle_class")) == []


@needs_phase_a
@needs_s35
def test_bev_never_exceeds_all_fuel(phase_a, s35):
    rows, manifest = phase_a
    have = {(f["rto_code"], f["year"]) for f in manifest["files"].values()}
    key = ("month_end_date", "rto_code", "vehicle_class")
    allfuel = vc.sum_by(rows, key)
    fetched = [r for r in s35 if (r["rto_code"], r["month_end_date"][:4]) in have]
    over = [k for k, v in vc.sum_by(fetched, key).items() if v > allfuel.get(k, 0)]
    assert over == [], over[:10]


@needs_phase_a
def test_phase_a_fills_s27_gap_for_ka16_april_2026(phase_a):
    rows, manifest = phase_a
    if not any(f["rto_code"] == "KA16" and f["year"] == "2026" for f in manifest["files"].values()):
        pytest.skip("KA16 2026 not fetched")
    total = sum(
        int(r["count"])
        for r in rows
        if r["rto_code"] == "KA16" and r["month_end_date"] == "2026-04-30"
    )
    assert total == 3560  # equals S24's fuel-type total; S27 has no rows for this office-month
