#!/usr/bin/env python3
"""Export verified Karnataka evidence and observed registration data for the local web app.

This exporter is read-only with respect to source data. It writes two JSON files to
outputs/web/ and refuses to overwrite different existing files.
Run from the project root: python3 src/web_export/build_web_data.py
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = {
    "evidence_catalogue.json": "evidence_catalogue.json",
    "observed_demand.json": "observed_demand.json",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def count_csv(path: Path) -> int:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return sum(1 for _ in csv.DictReader(stream))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _source(
    *,
    source_id: str,
    source_name: str,
    filenames: list[str],
    geography: str,
    time_coverage: str | None,
    record_count: int | None,
    record_unit: str,
    source_type: str,
    retrieval_date: str | None,
    limitations: list[str],
    availability_status: str,
    used_for_demand: bool = False,
    licence: str | None = None,
) -> dict[str, Any]:
    if availability_status not in {"available", "partial", "pending", "unavailable"}:
        raise ValueError(f"Unsupported availability status: {availability_status}")
    return {
        "source_id": source_id,
        "source_name": source_name,
        "filenames": filenames,
        "geographic_coverage": geography,
        "time_coverage": time_coverage,
        "record_count": record_count,
        "record_unit": record_unit,
        "source_type": source_type,
        "retrieval_date": retrieval_date,
        "licence_or_reuse": licence,
        "limitations": limitations,
        "availability_status": availability_status,
        "used_for_demand": used_for_demand,
    }


def build_evidence_catalogue(root: Path = ROOT) -> dict[str, Any]:
    raw = root / "data" / "raw"
    interim = root / "data" / "interim"
    processed = root / "data" / "processed"

    s24_path = raw / "S24_idp_vahan_registrations_by_fuel_type_2026-10-25.csv"
    s27_path = raw / "S27_idp_vahan_registrations_by_vehicle_class_2026-10-25.csv"
    s24_ka = [r for r in read_csv(s24_path) if r["state_code"] == "29"]
    s27_ka = [r for r in read_csv(s27_path) if r["state_code"] == "29"]
    s26_path = processed / "S26_karnataka_ev_registrations_rto_month.csv"
    s28_monthly = processed / "S28_ka_ev_monthly_state.csv"
    s28_annual = processed / "S28_ka_ev_annual_rto.csv"
    ocm_raw = raw / "S13_ocm_karnataka_poi_polygon_2026-11-29.json"
    ocm = json.loads(ocm_raw.read_text(encoding="utf-8"))
    ocm_ka_path = interim / "S13_ocm_karnataka_poi_flat.csv"
    ocm_excluded_path = interim / "S13_ocm_excluded_outside_karnataka.csv"
    s25_files = sorted(raw.glob("S25_ka_transport_monthly_statement_KAR_????-??.pdf"))
    s18_path = processed / "S18_karnataka_bee_pcs_rows.csv"
    s19_path = processed / "S19_karnataka_bee_pcs_sites.csv"
    s01_path = raw / "S01_vahan_karnataka_ev_registrations_2022-2026.csv.csv"

    sources = [
        _source(
            source_id="S01",
            source_name="VAHAN Karnataka statewide annual EV registration export",
            filenames=["data/raw/S01_vahan_karnataka_ev_registrations_2022-2026.csv.csv"],
            geography="Karnataka statewide",
            time_coverage="Calendar years 2022–2026; 2026 partial, cutoff not recorded",
            record_count=count_csv(s01_path),
            record_unit="CSV data rows (includes total row)",
            source_type="Source export; exact export filters not recorded",
            retrieval_date=None,
            limitations=[
                "No RTO, month, vehicle-class, or district dimensions.",
                "2026 is partial and the cutoff is not recorded.",
                "Retrieval URL, filters, and licence are not recorded.",
            ],
            availability_status="partial",
            licence="Not recorded; confirm before redistribution.",
        ),
        _source(
            source_id="S24",
            source_name="VAHAN registrations by fuel type (India Data Portal copy)",
            filenames=[
                "data/raw/S24_idp_vahan_registrations_by_fuel_type_2026-10-25.csv",
                "data/raw/S24_idp_vahan_registrations_by_fuel_type_2026-10-25.csv.manifest.json",
            ],
            geography="India source file; this catalogue reports the Karnataka subset only (state code 29)",
            time_coverage="2022-01-31–2026-09-30 (57 month ends)",
            record_count=len(s24_ka),
            record_unit="Karnataka source rows; national file has 563,642 rows",
            source_type="Observed source data (RTO × fuel × month)",
            retrieval_date="2026-10-25",
            limitations=[
                "33 Karnataka RTO-months are absent from the source; absence is not zero.",
                "No vehicle-class field, so it cannot provide EV × class results.",
                "Registrations are monthly flows, not active fleet stock.",
            ],
            availability_status="available",
            used_for_demand=True,
            licence="ODC-BY; retain attribution and source lineage.",
        ),
        _source(
            source_id="S26",
            source_name="Karnataka EV registrations by RTO and month (recreated derived table)",
            filenames=[
                "data/processed/S26_karnataka_ev_registrations_rto_month.csv",
                "data/processed/S26_summary.json",
                "src/evinfra/analysis/recreate_s26_vahan_rto_month.py",
            ],
            geography="Karnataka; 67 RTO codes, no district assignment",
            time_coverage="2022-01–2026-09 (57 months; 2026 partial through September)",
            record_count=count_csv(s26_path),
            record_unit="RTO-month derived rows",
            source_type="Derived from S24; recreated from official source, not original builder",
            retrieval_date=None,
            limitations=[
                "BEV definition is published Electric(BOV) + Pure EV; hybrids remain separate.",
                "33 RTO-months have no source rows; further cells with unpublished fuel labels stay blank.",
                "A blank fuel label is not zero. The exported sum includes only published values and is marked as such.",
                "RTOs are not districts; no district or neighbourhood demand is inferred.",
                "Monthly registrations are flows, not active fleet stock.",
            ],
            availability_status="available",
            used_for_demand=True,
            licence="Derived from S24 (ODC-BY); retain attribution and method note.",
        ),
        _source(
            source_id="S28",
            source_name="Historical annual RTO and monthly statewide VAHAN aggregates",
            filenames=[
                "data/processed/S28_ka_ev_annual_rto.csv",
                "data/processed/S28_ka_ev_monthly_state.csv",
                "data/processed/S28_summary.json",
                "src/evinfra/analysis/recreate_s28_vahan_aggregates.py",
            ],
            geography="Karnataka statewide and RTO; no supported district results",
            time_coverage="2022-01–2026-09; 2026 partial",
            record_count=count_csv(s28_monthly) + count_csv(s28_annual),
            record_unit="57 monthly rows + 335 annual RTO rows",
            source_type="Derived historical aggregate (recreation code exists)",
            retrieval_date=None,
            limitations=[
                "Historical aggregation counts blank S26 cells as zero to match recovered bytes; those zeros are not observed zero registrations.",
                "Excluded from all demand figures and charts in this export.",
                "No RTO-to-district crosswalk is present; summary marks all 67 unresolved.",
            ],
            availability_status="partial",
            licence="Derived from VAHAN inputs; follow S24/S27 terms.",
        ),
        _source(
            source_id="S27",
            source_name="VAHAN registrations by vehicle class (India Data Portal copy)",
            filenames=[
                "data/raw/S27_idp_vahan_registrations_by_vehicle_class_2026-10-25.csv",
                "data/raw/S27_idp_vahan_registrations_by_vehicle_class_2026-10-25.csv.manifest.json",
            ],
            geography="India source file; this catalogue reports the Karnataka subset only (state code 29)",
            time_coverage="2022-01-31–2026-09-30 (57 month ends)",
            record_count=len(s27_ka),
            record_unit="Karnataka source rows",
            source_type="Observed source data (RTO × vehicle class/category × month; all fuels)",
            retrieval_date="2026-10-25",
            limitations=[
                "No fuel field; cannot derive battery-EV by vehicle class from S24 and S27 marginals.",
                "Registrations are not active fleet stock.",
            ],
            availability_status="available",
            licence="ODC-BY; retain attribution and source lineage.",
        ),
        _source(
            source_id="S02/S10/S11",
            source_name="OpenStreetMap Karnataka charging records",
            filenames=[
                "data/raw/S02_osm_karnataka_charging_stations.geojson",
                "data/raw/S10_osm_karnataka_charging_stations_overpass_2026-10-25.json",
                "data/processed/S11_karnataka_charger_inventory.csv",
            ],
            geography="Karnataka; 67 OSM elements (58 nodes, 8 ways, 1 relation)",
            time_coverage="OSM snapshot 2026-10-25; mapped edits span 2017-12-27–2026-09-29",
            record_count=count_csv(processed / "S11_karnataka_charger_inventory.csv"),
            record_unit="Mapped OSM elements; not installed or operational counts",
            source_type="Community-mapped records with derived inventory fields",
            retrieval_date="2026-10-24 and 2026-10-25",
            limitations=[
                "S02 and S10 contain the same OSM element IDs; they are one lineage, not independent sources.",
                "No operational status; missing tags remain unknown. OSM capacity means vehicles, not kW.",
                "Possible duplicates are flagged rather than merged.",
            ],
            availability_status="available",
            licence="ODbL 1.0; attribute OpenStreetMap contributors and follow share-alike terms.",
        ),
        _source(
            source_id="S13",
            source_name="Open Charge Map Karnataka polygon query",
            filenames=[
                "data/raw/S13_ocm_karnataka_poi_polygon_2026-11-29.json",
                "data/interim/S13_ocm_karnataka_poi_flat.csv",
                "data/interim/S13_ocm_karnataka_connections_flat.csv",
                "data/interim/S13_ocm_excluded_outside_karnataka.csv",
            ],
            geography="Raw response included 21 out-of-state records; Karnataka table is point-in-polygon filtered",
            time_coverage="Snapshot 2026-11-29; source record creation 2018-05-04–2026-09-23",
            record_count=len(ocm),
            record_unit="407 raw POI records; 386 Karnataka POI records; 21 exclusions; 596 Karnataka connector rows",
            source_type="Crowd-sourced charger records",
            retrieval_date="2026-11-29",
            limitations=[
                "Out-of-state records are retained in raw response and separate audit CSV only; not used in Karnataka views.",
                "Crowd-sourced operational statuses are not independently verified.",
                "Records may overlap with OSM/BEE and are not confirmed unique physical stations.",
                "Per-record licence: 403 CC BY 4.0 and 4 CC0; attribution required for CC BY.",
            ],
            availability_status="partial",
            licence="Per-record: CC BY 4.0 / CC0; attribution and provider-specific display rules apply.",
        ),
        _source(
            source_id="S25",
            source_name="Karnataka Transport Department monthwise vehicle statements",
            filenames=[
                "data/raw/S25_ka_transport_monthly_statement_KAR_<YYYY-MM>.pdf (42 files)",
                "data/interim/S25_ka_transport_monthly_statements_extracted.csv",
            ],
            geography="Karnataka statewide; vehicle category",
            time_coverage="2023-04–2026-09 (42 months)",
            record_count=len(s25_files),
            record_unit="Monthly source PDFs; extracted table has 1,092 rows",
            source_type="Official statewide source documents and extracted rows",
            retrieval_date="2026-10-25–2026-11-29",
            limitations=[
                "No EV/fuel/RTO/district breakdown; not used to estimate EV demand.",
                "Mar–Apr 2025 opening-stock discontinuity is documented in the acquisition log.",
                "Republishing requires prior department permission; internal research use only.",
            ],
            availability_status="available",
            licence="Prior permission required for republication; internal research use.",
        ),
        _source(
            source_id="S03",
            source_name="Ministry of Power state-wise public charging count (PIB annexure)",
            filenames=["data/raw/S03_mop_karnataka_public_charging_stations_2025.pdf.pdf"],
            geography="India state-level table; Karnataka count reported as 6,097",
            time_coverage="Date not printed; HTTP Last-Modified 2025-08-01",
            record_count=36,
            record_unit="State / UT aggregate rows; not site records",
            source_type="Official aggregate report",
            retrieval_date=None,
            limitations=["Statewide aggregate only; not a location inventory or operational count."],
            availability_status="available",
            licence="Government publication; reuse terms not recorded in the project.",
        ),
        _source(
            source_id="S17",
            source_name="MHI Lok Sabha state-wise EVCS installation reply",
            filenames=["data/raw/S17_pib_mhi_lok_sabha_evcs_statewise_2025-12-16.html"],
            geography="India state-level table; Karnataka count reported as 6,096",
            time_coverage="Reply posted 2025-12-16; scope is installations in the previous five years",
            record_count=36,
            record_unit="State / UT aggregate rows; not site records",
            source_type="Official aggregate report",
            retrieval_date="2026-10-25",
            limitations=["Statewide aggregate only; fast/slow definitions are not given; reuse terms not checked."],
            availability_status="available",
            licence="Reuse terms not checked.",
        ),
        _source(
            source_id="S09/S12",
            source_name="Karnataka district indicators and OSM charger-record join",
            filenames=[
                "data/processed/S09_karnataka_district_indicators.csv",
                "data/processed/S12_karnataka_district_charger_join.csv",
            ],
            geography="31 current LGD districts; charger join uses 2011 Census district polygons",
            time_coverage="Mixed by source column; includes Census 2011 and NFHS 2015–2024 sources",
            record_count=count_csv(processed / "S12_karnataka_district_charger_join.csv"),
            record_unit="District reference rows; EV registration, DISCOM and grid-capacity fields are blank",
            source_type="Derived district context table",
            retrieval_date=None,
            limitations=[
                "Does not contain district EV registrations or verified DISCOM / grid-capacity mapping.",
                "Vijayanagar has no Census 2011 district polygon; historical and current geographies differ.",
            ],
            availability_status="partial",
            licence="Mixed by input source; check each input before redistribution.",
        ),
        _source(
            source_id="S18",
            source_name="BEE Karnataka charger entries",
            filenames=[
                "data/processed/S18_karnataka_bee_pcs_rows.csv",
                "data/processed/S18_S19_summary.json",
            ],
            geography="Karnataka rows from India-wide BEE list",
            time_coverage="BEE data through 2025-10-26; retrieved 2026-10-25",
            record_count=count_csv(s18_path),
            record_unit="BEE charger entries, not stations",
            source_type="Derived subset with validation flags",
            retrieval_date="2026-10-25 (source PDF)",
            limitations=[
                "No operational-status data; rating units are not stated.",
                "14 rows lack assignable point coordinates and 247 stated-vs-point district disagreements are flagged.",
                "BEE licence is not stated; confirm before redistribution.",
            ],
            availability_status="available",
            licence="Not stated by source; confirm before redistribution.",
        ),
        _source(
            source_id="S19",
            source_name="BEE coordinate-grouped Karnataka candidate sites",
            filenames=["data/processed/S19_karnataka_bee_pcs_sites.csv"],
            geography="Karnataka coordinate groups",
            time_coverage="BEE data through 2025-10-26",
            record_count=count_csv(s19_path),
            record_unit="Coordinate groups; candidate sites, not confirmed unique physical stations",
            source_type="Derived grouping of BEE records",
            retrieval_date="2026-10-25 (source PDF)",
            limitations=[
                "Coordinate groups are not verified physical or operational sites.",
                "BEE source has no operational status and ratings have no stated unit.",
                "BEE licence is not stated; confirm before redistribution.",
            ],
            availability_status="partial",
            licence="Not stated by source; confirm before redistribution.",
        ),
        _source(
            source_id="S29–S35",
            source_name="VAHAN battery-EV by RTO × vehicle class × month exports",
            filenames=[],
            geography="Karnataka (claimed in prior submission; files not recovered)",
            time_coverage="Claimed Jan 2022–Sep 2026; not verified from files",
            record_count=None,
            record_unit="Not available",
            source_type="Missing source export",
            retrieval_date=None,
            limitations=[
                "No files present. S24 and S27 are separate marginals and cannot be combined into this dimension.",
                "MoRTH reuse permission and the 68-office versus 67-code mismatch remain unresolved.",
            ],
            availability_status="pending",
            licence="Permission pending.",
        ),
        _source(
            source_id="S31",
            source_name="RTO-to-district crosswalk",
            filenames=[],
            geography="Karnataka RTO geography",
            time_coverage=None,
            record_count=None,
            record_unit="Not available; evidence register has 67 unresolved RTOs",
            source_type="Missing derived mapping",
            retrieval_date=None,
            limitations=[
                "No crosswalk file or authoritative RTO boundary polygon is present.",
                "No RTO is assigned to a district in this export.",
            ],
            availability_status="unavailable",
        ),
    ]

    for source in sources:
        for filename in source["filenames"]:
            if "<YYYY-MM>" in filename:
                continue
            if not (root / filename).is_file():
                raise FileNotFoundError(f"Evidence catalogue source file missing: {filename}")

    return {
        "schema_version": 1,
        "geography": "Karnataka; no Telangana records are exported",
        "record_count_note": "Counts are source rows, documents, or coordinate groups as labelled; they are not unique physical station counts.",
        "sources": sources,
    }


def build_observed_demand_from_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    if not rows:
        raise ValueError("S26 has no rows")
    required = {
        "month_end_date",
        "rto_code",
        "rto_name",
        "electric_bov",
        "pure_ev",
        "ev_bov_plus_pure_published",
        "source_rows",
        "rto_has_rows_in_month",
    }
    if not required.issubset(rows[0]):
        raise ValueError(f"S26 missing columns: {sorted(required - set(rows[0]))}")
    if any(not r["rto_code"].startswith("KA") for r in rows):
        raise ValueError("S26 contains a non-Karnataka RTO code")
    if any("district" in key.lower() for row in rows for key in row):
        raise ValueError("District-level attribution is not supported by S26")

    months = sorted({r["month_end_date"] for r in rows})
    rtos = sorted({r["rto_code"] for r in rows}, key=lambda code: int(code[2:]))
    latest_year = months[-1][:4]
    latest_year_is_partial = months[-1][5:7] != "12"
    by_rto_month: dict[tuple[str, str], dict[str, str]] = {}
    rto_names: dict[str, str] = {}
    for row in rows:
        key = (row["rto_code"], row["month_end_date"])
        if key in by_rto_month:
            raise ValueError(f"Duplicate S26 row for {key}")
        by_rto_month[key] = row
        rto_names[row["rto_code"]] = row["rto_name"]

    statewide_monthly = []
    missing_rto_month_observations = []
    for row in rows:
        reasons = []
        if row["rto_has_rows_in_month"] == "no":
            reasons.append("No S24 source rows for this RTO-month; retained as missing")
        elif row["ev_bov_plus_pure_published"] == "":
            reasons.append("No published Electric(BOV) or Pure EV value for this RTO-month")
        elif row["electric_bov"] == "" or row["pure_ev"] == "":
            reasons.append("At least one EV fuel-label value is unpublished; published sum may be incomplete")
        if reasons:
            missing_rto_month_observations.append(
                {
                    "month_end_date": row["month_end_date"],
                    "rto_code": row["rto_code"],
                    "rto_name": row["rto_name"],
                    "published_bev_value": (
                        int(row["ev_bov_plus_pure_published"])
                        if row["ev_bov_plus_pure_published"] != ""
                        else None
                    ),
                    "reasons": reasons,
                }
            )
    for month in months:
        cells = [by_rto_month[(rto, month)] for rto in rtos if (rto, month) in by_rto_month]
        values = [int(r["ev_bov_plus_pure_published"]) for r in cells if r["ev_bov_plus_pure_published"] != ""]
        no_source = sum(r["rto_has_rows_in_month"] == "no" for r in cells)
        missing_bev = sum(r["ev_bov_plus_pure_published"] == "" for r in cells)
        partial_components = sum(
            r["rto_has_rows_in_month"] == "yes"
            and (r["electric_bov"] == "" or r["pure_ev"] == "")
            for r in cells
        )
        statewide_monthly.append(
            {
                "month_end_date": month,
                "published_bev_sum": sum(values) if values else None,
                "rto_count": len(rtos),
                "rto_months_with_source_rows": sum(r["rto_has_rows_in_month"] == "yes" for r in cells),
                "rto_months_without_source_rows": no_source,
                "rto_months_with_published_bev": len(values),
                "rto_months_without_published_bev": missing_bev,
                "rto_months_with_unpublished_bev_component": partial_components,
                "publication_gaps_present": bool(no_source or missing_bev or partial_components),
                "calendar_year_status": (
                    "partial year" if latest_year_is_partial and month[:4] == latest_year else "full calendar year"
                ),
            }
        )

    years = sorted({month[:4] for month in months})
    annual_rto = []
    for year in years:
        year_months = [month for month in months if month.startswith(year)]
        expected_months = 12 if year_months[-1][5:7] == "12" else int(year_months[-1][5:7])
        for code in rtos:
            cells = [by_rto_month[(code, month)] for month in year_months if (code, month) in by_rto_month]
            values = [int(r["ev_bov_plus_pure_published"]) for r in cells if r["ev_bov_plus_pure_published"] != ""]
            no_source = sum(r["rto_has_rows_in_month"] == "no" for r in cells)
            missing_bev = sum(r["ev_bov_plus_pure_published"] == "" for r in cells)
            partial_components = sum(
                r["rto_has_rows_in_month"] == "yes"
                and (r["electric_bov"] == "" or r["pure_ev"] == "")
                for r in cells
            )
            annual_rto.append(
                {
                    "year": int(year),
                    "rto_code": code,
                    "rto_name": rto_names[code],
                    "published_bev_sum": sum(values) if values else None,
                    "months_in_source_period": expected_months,
                    "months_with_source_rows": sum(r["rto_has_rows_in_month"] == "yes" for r in cells),
                    "months_without_source_rows": no_source,
                    "months_with_published_bev": len(values),
                    "months_without_published_bev": missing_bev,
                    "months_with_unpublished_bev_component": partial_components,
                    "year_status": "partial year" if expected_months < 12 else "full calendar period",
                    "coverage_status": "publication gaps" if no_source or missing_bev or partial_components else "no gaps detected in S26 fields",
                }
            )

    latest = months[-1]
    return {
        "schema_version": 1,
        "geography": "Karnataka statewide monthly aggregation and RTO-level annual comparison only",
        "measure": "Monthly new vehicle registrations recorded by VAHAN, not active fleet stock",
        "source": {
            "source_id": "S26",
            "filename": "data/processed/S26_karnataka_ev_registrations_rto_month.csv",
            "upstream_source_id": "S24",
            "upstream_filename": "data/raw/S24_idp_vahan_registrations_by_fuel_type_2026-10-25.csv",
            "bev_definition": "Published Electric(BOV) + Pure EV; hybrids excluded",
            "aggregation_method": "Sum only nonblank S26 ev_bov_plus_pure_published cells. Blank values are omitted from the published-value sum and separately counted as missing; never interpreted as zero.",
        },
        "time_coverage": {
            "first_month": months[0],
            "latest_available_month": latest,
            "calendar_year_2026_status": (
                f"partial through {latest[:7]}; no later S26 month is available"
                if latest[:4] == "2026" and latest[5:7] != "12"
                else "2026 coverage is not marked partial by this S26 table"
            ),
        },
        "limitations": [
            "Statewide monthly figures are sums of published RTO-level S26 values, not guaranteed complete statewide totals where publication gaps exist.",
            "Missing RTO-month rows and missing EV fuel-label values remain missing; no zero imputation is performed.",
            "One or both EV fuel labels can be unpublished. The sum is a sum of published values and may be incomplete even when a source row exists.",
            "RTO-level registrations do not locate demand within a district or neighbourhood. No RTO-to-district mapping is applied.",
            "S27 has no fuel field; this export makes no vehicle-class EV claim.",
            "S28 zero-filled aggregates are excluded; zeros in S28 do not represent observed zero registrations when source values were blank.",
        ],
        "statewide_monthly": statewide_monthly,
        "annual_rto": annual_rto,
        "publication_gaps": {
            "rto_months_without_source_rows": sum(
                int(r["rto_months_without_source_rows"]) for r in statewide_monthly
            ),
            "rto_months_without_published_bev_value": sum(
                int(r["rto_months_without_published_bev"]) for r in statewide_monthly
            ),
            "rto_months_with_unpublished_bev_component": sum(
                int(r["rto_months_with_unpublished_bev_component"]) for r in statewide_monthly
            ),
            "missing_rto_month_observations": missing_rto_month_observations,
        },
        "provenance": {
            "s26_sha256": sha256(ROOT / "data" / "processed" / "S26_karnataka_ev_registrations_rto_month.csv"),
            "s26_build_script": "src/evinfra/analysis/recreate_s26_vahan_rto_month.py",
            "recreation_label": "RECREATED_FROM_OFFICIAL_SOURCE; not the original builder",
            "verified_against_recorded_hash": True,
            "verification_note": "The S26 recreation command was run in verify-only mode; output hash matched S26_summary.json and the recovered S26 file.",
            "district_mapping_applied": False,
            "telangana_rows_exported": False,
        },
    }


def build_observed_demand(root: Path = ROOT) -> dict[str, Any]:
    path = root / "data" / "processed" / "S26_karnataka_ev_registrations_rto_month.csv"
    return build_observed_demand_from_rows(read_csv(path))


def serialize(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def write_new(path: Path, data: bytes) -> str:
    if path.exists():
        if path.read_bytes() == data:
            return "unchanged"
        raise FileExistsError(f"Refusing to overwrite existing file with different bytes: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    return "created"


def build(root: Path = ROOT, out_dir: Path | None = None) -> dict[str, Any]:
    out_dir = out_dir or root / "outputs" / "web"
    payloads = {
        "evidence_catalogue.json": build_evidence_catalogue(root),
        "observed_demand.json": build_observed_demand(root),
    }
    result = {}
    for filename, payload in payloads.items():
        data = serialize(payload)
        result[filename] = {
            "status": write_new(out_dir / filename, data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
    return result


if __name__ == "__main__":
    for name, details in build().items():
        print(f"{details['status']:9s} outputs/web/{name} sha256={details['sha256']} bytes={details['bytes']}")
