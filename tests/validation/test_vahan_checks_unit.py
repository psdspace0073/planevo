"""Unit tests for the VAHAN check functions on small synthetic tables."""

from __future__ import annotations

from evinfra.validation import vahan_checks as vc


def row(month, rto, vclass, count):
    return {"month_end_date": month, "rto_code": rto, "vehicle_class": vclass, "count": str(count)}


def test_rto_codes_negatives_and_duplicates():
    rows = [row("2025-01-31", "KA1", "MOTOR CAR", 5), row("2025-01-31", "KA-01", "MOTOR CAR", -1)]
    rows.append(rows[0])
    assert vc.bad_rto_codes(rows) == ["KA-01"]
    assert len(vc.negative_counts(rows)) == 1
    assert vc.duplicate_keys(rows, ("month_end_date", "rto_code", "vehicle_class"))


def test_month_gaps_and_month_end():
    rows = [row("2024-01-31", "KA1", "X", 1), row("2024-03-31", "KA1", "X", 1)]
    assert vc.month_gaps(rows, "2024-01-31", "2024-03-31") == {"KA1": ["2024-02-29"]}
    assert vc.month_end(2025, 2) == "2025-02-28"


def test_spike_rule_flags_large_jump_only():
    counts = [10, 12, 11, 60, 12, 10, 11]
    rows = [row(vc.month_end(2024, m + 1), "KA1", "X", c) for m, c in enumerate(counts)]
    flagged = vc.spikes(rows)
    assert [f["month_end_date"] for f in flagged] == ["2024-04-30"]
    small = [row(vc.month_end(2024, m + 1), "KA1", "X", c) for m, c in enumerate([0, 0, 0, 5, 0])]
    assert vc.spikes(small) == []  # below the 30-registration minimum


def test_car_cab_merge_detection():
    assert vc.car_cab_merged(["MOTOR CAR", "MOTOR CAB"])
    assert not vc.car_cab_merged(["MOTOR CAR"])
    assert not vc.car_cab_merged(["MOTOR CAB", "MAXI CAB"])


def test_fuel_total_consistency():
    assert vc.fuel_total_consistent({"ELECTRIC(BOV)": "3", "PURE EV": "2", "Total": "5"})
    assert not vc.fuel_total_consistent({"ELECTRIC(BOV)": "3", "PURE EV": "2", "Total": "6"})


def test_compare_and_cumulative_label():
    cmp = vc.compare({("a",): 3, ("b",): 1}, {("a",): 3, ("b",): 2, ("c",): 4})
    assert cmp["equal"] == 1 and cmp["differ"] == 2 and cmp["max_abs_diff"] == 4
    rows = [row("2022-01-31", "KA1", "MOTOR CAR", 2), row("2026-10-31", "KA1", "MOTOR CAR", 9)]
    out = vc.cumulative_by_rto_class(rows, last="2026-09-30")
    assert out[0]["cumulative_bev_registrations"] == "2"  # month after the cut-off excluded
    assert "not stock" in out[0]["label"] and "fleet" not in out[0]["label"].split(",")[0]
