"""Tests for the RECREATED_FROM_OFFICIAL_SOURCE S26/S28 builders (added 2026-11-30).

Synthetic fixtures check the rules: Karnataka only, blanks stay blank in S26, absent
RTO-months are kept as "no" rows, hybrids are separate from BEV, and outputs are never
overwritten. A final test checks the real recorded hashes when the project data exist.
"""

from __future__ import annotations

import csv
import io

import pytest

from evinfra.analysis import recreate_s26_vahan_rto_month as s26r
from evinfra.analysis import recreate_s28_vahan_aggregates as s28r

HEADER = ["id", "date", "state_name", "state_code", "rto", "rto_code", "registration_type", "registrations"]


def write_s24(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for i, r in enumerate(rows, 1):
            w.writerow([i, *r])


def default_rows():
    ka = ("Karnataka", "29")
    return [
        # KA1, Jan: BOV and petrol only (Pure EV not published)
        ("2022-01-31", *ka, "Central RTO", "KA1", "Electric(BOV)", 10),
        ("2022-01-31", *ka, "Central RTO", "KA1", "Petrol", 90),
        # KA1, Feb: BOV, Pure EV, strong hybrid
        ("2022-02-28", *ka, "Central RTO", "KA1", "Electric(BOV)", 5),
        ("2022-02-28", *ka, "Central RTO", "KA1", "Pure EV", 7),
        ("2022-02-28", *ka, "Central RTO", "KA1", "Strong Hybrid EV", 3),
        ("2022-02-28", *ka, "Central RTO", "KA1", "Petrol", 85),
        # KA10, Jan only: Feb absent from the source
        ("2022-01-31", *ka, "Other RTO", "KA10", "Diesel", 40),
        # Another state: must be ignored
        ("2022-01-31", "Goa", "30", "Panaji RTO", "GA1", "Electric(BOV)", 999),
    ]


@pytest.fixture
def s24(tmp_path):
    path = tmp_path / "s24.csv"
    write_s24(path, default_rows())
    return path


def table(data: bytes):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"))))


def test_s26_rows_blanks_and_absent_months(s24):
    data, report = s26r.build(s24)
    rows = table(data)
    assert [r["rto_code"] for r in rows] == ["KA1", "KA1", "KA10", "KA10"]  # numeric order
    jan, feb, other_jan, other_feb = rows
    assert jan["electric_bov"] == "10" and jan["pure_ev"] == ""  # not published -> blank
    assert jan["ev_bov_plus_pure_published"] == "10"
    assert jan["all_fuel_total_published"] == "100"
    assert feb["ev_bov_plus_pure_published"] == "12"  # hybrids excluded from BEV
    assert feb["strong_hybrid_ev"] == "3" and feb["plug_in_hybrid_ev"] == ""
    assert other_jan["ev_bov_plus_pure_published"] == ""  # no EV label at all -> blank
    assert other_feb["rto_has_rows_in_month"] == "no"
    assert other_feb["source_rows"] == "0"
    assert all(other_feb[c] == "" for c in ("electric_bov", "all_fuel_total_published"))
    assert report["rto_months_without_rows"] == 1
    assert report["rto_months_without_rows_by_rto"] == {"KA10": 1}


def test_s26_ignores_other_states(s24):
    data, report = s26r.build(s24)
    assert b"GA1" not in data and b"999" not in data
    assert report["karnataka_source_rows"] == 7


def test_s26_rejects_duplicate_rows_and_bad_state_code(tmp_path):
    rows = default_rows()
    path = tmp_path / "dup.csv"
    write_s24(path, rows + [rows[0]])
    with pytest.raises(s26r.RecreationError, match="Duplicate"):
        s26r.build(path)
    bad = [("2022-01-31", "Karnataka", "99", "X RTO", "KA2", "Petrol", 1)]
    write_s24(path, bad)
    with pytest.raises(s26r.RecreationError, match="state_code"):
        s26r.build(path)


def test_s28_monthly_and_annual(s24):
    s26_bytes, _ = s26r.build(s24)
    out = s28r.build(s26_bytes)
    monthly = table(out[s28r.MONTHLY])
    assert monthly[0]["bev"] == "10" and monthly[0]["pure_ev"] == "0"  # documented limitation
    assert monthly[1]["rtos_with_rows"] == "1" and monthly[1]["rtos_without_rows"] == "1"
    annual = {r["rto_code"]: r for r in table(out[s28r.ANNUAL])}
    assert annual["KA1"]["bev"] == "22" and annual["KA1"]["hybrids"] == "3"
    assert annual["KA1"]["share_of_state_bev"] == "1.0000"
    assert annual["KA10"]["months_with_rows"] == "1"
    assert annual["KA10"]["year_complete_in_source"] == "no"  # 2 of 12 months in source
    assert annual["KA10"]["bev_share_of_all_fuel"] == "0.0000"
    assert "district" not in ",".join(s28r.ANNUAL_COLUMNS)


def test_write_new_never_overwrites(tmp_path):
    p = tmp_path / "out" / "x.csv"
    assert s26r.write_new(p, b"a") == "created"
    assert s26r.write_new(p, b"a") == "unchanged"
    with pytest.raises(s26r.RecreationError, match="not overwriting"):
        s26r.write_new(p, b"b")
    assert p.read_bytes() == b"a"


@pytest.mark.skipif(not s26r.S24.exists(), reason="project S24 not present")
def test_real_data_matches_recorded_hashes():
    s26_bytes, _ = s26r.build()
    assert s26r.sha256_bytes(s26_bytes) == s26r.recorded_hash()
    expected = s28r.recorded_hashes()
    for name, data in s28r.build(s26_bytes).items():
        assert s26r.sha256_bytes(data) == expected[name], name
