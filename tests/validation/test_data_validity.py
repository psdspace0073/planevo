"""Validity tests on charger, geography, indicator, road, candidate, policy and selection data.

Tests named test_detects_* pin a known defect reported in docs/audits/; they pass while the
defect exists and will fail once it is fixed, as a prompt to update the audit.
"""

from __future__ import annotations

import pytest

from evinfra.analysis import build_district_table as bdt
from evinfra.validation import data_checks as dc

needs = pytest.mark.skipif(
    not all(p.exists() for p in (dc.S16, dc.S18, dc.S19, dc.S11, dc.S09, dc.S06)),
    reason="processed or raw data not present",
)


@pytest.fixture(scope="module")
def s18():
    return dc.read_csv(dc.S18)


@pytest.fixture(scope="module")
def s11():
    return dc.read_csv(dc.S11)


# ---------------------------------------------------------------- chargers


@needs
def test_bee_counts_are_rows_not_stations(s18):
    s16 = dc.entry_counts(dc.read_csv(dc.S16))
    assert s16 == {"entries": 39641, "distinct_coordinates": 29117}
    ka = dc.entry_counts(s18)
    assert ka["entries"] == 8246 and ka["distinct_coordinates"] < ka["entries"]
    assert len(dc.read_csv(dc.S19)) <= ka["distinct_coordinates"]


@needs
def test_karnataka_invalid_coordinates_are_flagged_not_used(s18):
    problems = dc.coordinate_problems(s18)
    assert "zero_zero" not in problems
    flagged = [r for r in s18 if r["coordinate_status"] != "valid"]
    assert len(flagged) == 14
    assert all(not r["lgd_district_code_by_point"] for r in flagged)
    valid = [r for r in s18 if r["coordinate_status"] == "valid"]
    assert all(r["lgd_district_code_by_point"] for r in valid)


@needs
def test_no_bee_row_claims_an_operating_status(s18):
    assert all(not r["operational_status"] for r in s18)


@needs
def test_detects_connector_label_case_variants(s18):
    variants = dc.connector_counts(s18)["case_variants"]
    assert "chademo" in variants


def test_detects_slice_misclassifying_upper_case_chademo():
    """Known defect: the slice's e-4W rule is case-sensitive, so 'CHAdeMO' becomes unknown."""
    import json

    from evinfra.scoring import build_karnataka_planning_slice as ps

    rules = json.loads(dc.SLICE_PARAMS.read_text(encoding="utf-8"))["bee_e4w_compatibility"]
    assert ps.e4w_state("CHAdeMo", rules) == "confirmed"
    assert ps.e4w_state("CHAdeMO", rules) == "unknown"


@needs
def test_detects_battery_swap_records_in_charger_set(s11):
    swaps = dc.swap_records(s11)
    assert len(swaps) == 11
    assert sum(s["compat_motorcar"] == "unknown" for s in swaps) == 3


@needs
def test_bengaluru_urban_dominates_listed_rows(s18):
    share = dc.district_share(s18, dc.BENGALURU_URBAN, "lgd_district_code_by_point")
    assert share["of"] == 8232 and 0.75 < share["share"] < 0.80


# ---------------------------------------------------------------- geography


@needs
def test_lgd_vs_census_districts():
    g = dc.ka_districts()
    assert g["lgd_districts"] == 31 and g["census_2011_polygons"] == 30
    assert g["lgd_without_census_code"] == ["Vijayanagar"]
    assert g["open_rings"] == 0


def test_crosswalk_maps_every_rto_without_splits():
    cw = dc.crosswalk_summary()
    assert cw["rtos"] == 67 and cw["unmapped"] == []
    assert set(cw["combined_units"]) == {"542;630", "528;738"}
    rows = dc.read_csv(dc.CROSSWALK)
    assert len({r["rto_code_vahan"] for r in rows}) == len(rows)  # no RTO split across rows


@needs
def test_point_in_polygon_gives_one_district(s18):
    polys = bdt.read_boundaries(dc.RAW / "district_boundaries" / bdt.BOUNDARIES.name, "29")
    pts = [
        (float(r["longitude"]), float(r["latitude"]))
        for r in s18[:500]
        if r["coordinate_status"] == "valid"
    ]
    assert all(a is not None for a in bdt.assign_points(pts, polys))  # raises if >1 polygon


# ---------------------------------------------------------------- indicators


@needs
def test_census_totals_reconcile():
    c = dc.census_totals()
    assert c["district_sum"] == c["s04_state_total"] == 61095297
    assert c["rural_plus_urban_mismatch"] == []
    assert c["districts_without_census"] == ["Vijayanagar"]


@needs
def test_s09_matches_dictionary_and_has_no_zero_filled_gaps():
    s = dc.s09_dictionary()
    assert s["columns_match_dictionary"]
    assert s["percent_columns_over_100"] == []
    assert set(s["zero_valued_cells"]) <= {"osm_mapped_charging_records"}  # true zero counts
    assert {"Ballari", "Vijayanagar"} <= set(s["boundary_notes"])


def test_mission_antyodaya_is_not_used_as_road_network():
    code = dc.SLICE_CODE.read_text(encoding="utf-8")
    assert "ma2020" not in code


# ---------------------------------------------------------------- roads and candidates


@pytest.mark.skipif(not dc.S05.exists() or not dc.S23_ROADS.exists(), reason="road layers missing")
def test_s05_is_points_and_s23_has_lines():
    r = dc.roads()
    assert r["s05_geometry"] == {"Point": 31883}
    assert set(r["s23_geometry"]) == {"LineString"}
    assert r["s23_nh275_ways"] > 0


@pytest.mark.skipif(not dc.SLICE_CANDIDATES.exists(), reason="slice outputs not built")
def test_detects_unbranded_candidates_defaulting_to_category_c():
    c = dc.slice_candidate_categories()
    assert c["category_c_without_brand"] == 45
    assert c["selected_category_c_without_brand"] == 3


# ---------------------------------------------------------------- policy and selection


def test_category_c_gets_no_equipment_subsidy_and_benchmark_split():
    p = dc.subsidy_rules()
    assert p["category_c_evse_share"] == 0.0
    assert p["categories"]["B"] == {
        **p["categories"]["B"],
        "upstream_share": 0.8,
        "evse_share": 0.7,
    }
    assert p["benchmark_total_inr_lakh"] == 13.29  # 6.04 upstream (grid) + 7.25 EVSE
    assert not p["category_a_modelled"]


@pytest.mark.skipif(not dc.SLICE_SENSITIVITY.exists(), reason="sensitivity output missing")
def test_detects_distance_objective_and_non_binding_budget():
    s = dc.selection_facts()
    assert "nearest_e4w_charger_km" in s["objective_sort_line"]
    assert s["budget_binding_by_variant"]["V0_baseline"] == "no"
    assert "confirmed_not" in s["unknown_blocks_line"]  # unknown blocks in the only scenario
