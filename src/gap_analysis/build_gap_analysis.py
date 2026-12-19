#!/usr/bin/env python3
"""Export a reproducible, source-separated Karnataka charger coverage analysis.

The map builder supplies checksum-verified source rows and Census 2011
point-in-polygon attribution. This script counts mapped records and evidence
completeness only; it does not estimate operational supply or demand gaps.

Run from the project root: python3 src/gap_analysis/build_gap_analysis.py
"""

from __future__ import annotations

import hashlib
import importlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MAP_MODULE = ROOT / "src" / "maps"
OUTPUT_NAMES = ("charging_inventory.json", "coverage_analysis.json")


def _map_builder():
    if str(MAP_MODULE) not in sys.path:
        sys.path.insert(0, str(MAP_MODULE))
    return importlib.import_module("build_karnataka_charging_map")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _value(value: Any) -> Any:
    """Convert an empty source value to JSON null while retaining zero."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return value


def _missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _source_quality(records: list[dict[str, Any]], fields: dict[str, str]) -> dict[str, Any]:
    total = len(records)
    aliases = {
        "connector_records": "connectors",
        "capacity": "capacity_tag_vehicle_places_as_tagged",
        "access": "access_tag",
        "output": "output_tags",
        "max_connection_power_kw": "max_connection_power_kw_as_reported",
    }

    def value_for(record: dict[str, Any], key: str) -> Any:
        if key in record:
            return record[key]
        if key in record.get("attributes", {}):
            return record["attributes"][key]
        if key in record.get("geography", {}):
            return record["geography"][key]
        alias = aliases.get(key, key)
        return record.get("attributes", {}).get(alias, record.get("geography", {}).get(alias))

    return {
        "record_count": total,
        "fields": {
            key: {
                "label": label,
                "recorded_count": sum(not _missing(value_for(record, key)) for record in records),
                "missing_count": sum(_missing(value_for(record, key)) for record in records),
                "missing_fraction": (
                    sum(_missing(value_for(record, key)) for record in records) / total if total else None
                ),
            }
            for key, label in fields.items()
        },
    }


def _clean_ocm(record: dict[str, Any]) -> dict[str, Any]:
    connectors = record.get("connections") or []
    fields = {
        "operator": record.get("operator"),
        "address": record.get("address_line1"),
        "town": record.get("town"),
        "postcode": record.get("postcode"),
        "reported_status": record.get("status_type"),
        "max_connection_power_kw": record.get("max_connection_power_kw"),
        "number_of_points": record.get("number_of_points"),
        "connector_records": connectors if connectors else None,
    }
    missing_attributes = [name for name, value in fields.items() if _missing(value)]
    return {
        "source_id": "S13 / OCM",
        "source": "Open Charge Map",
        "record_id": str(record["id"]),
        "coordinates": {"latitude": record["lat"], "longitude": record["lon"]},
        "geography": {
            "address": _value(record.get("address_line1")),
            "town": _value(record.get("town")),
            "postcode": _value(record.get("postcode")),
            "state_as_recorded": _value(record.get("state_as_recorded")),
            "census_2011_district_code": _value(record.get("district_2011_code")),
            "census_2011_district_name": _value(record.get("district_2011_name")),
            "lgd_district_name_reference": _value(record.get("district_lgd_name")),
            "district_assignment_note": record.get("flags") or [],
        },
        "attributes": {
            "name": _value(record.get("title")),
            "operator": _value(record.get("operator")),
            "reported_status": _value(record.get("status_type")),
            "status_verification": "crowd-sourced; not independently verified",
            "usage_type": _value(record.get("usage_type")),
            "number_of_points": _value(record.get("number_of_points")),
            "connections_listed": len(connectors),
            "max_connection_power_kw_as_reported": _value(record.get("max_connection_power_kw")),
            "connectors": [
                {
                    "connection_id": _value(connector.get("connection_id")),
                    "type": _value(connector.get("connection_type")),
                    "level": _value(connector.get("level")),
                    "current_type": _value(connector.get("current_type")),
                    "power_kw_as_reported": _value(connector.get("power_kw")),
                    "amps": _value(connector.get("amps")),
                    "voltage": _value(connector.get("voltage")),
                    "quantity": _value(connector.get("quantity")),
                    "reported_status": _value(connector.get("status_type")),
                }
                for connector in connectors
            ],
        },
        "missing_attributes": missing_attributes,
        "possible_cross_source_overlaps": record.get("near_other_source") or [],
        "provenance": {
            "source_file": record.get("source_file"),
            "data_provider": _value(record.get("data_provider")),
            "licence": _value(record.get("data_provider_licence")),
            "date_created": _value(record.get("date_created")),
            "date_last_status_update": _value(record.get("date_last_status_update")),
            "date_last_verified_as_recorded": _value(record.get("date_last_verified")),
            "source_sha256": record.get("source_sha256"),
        },
    }


def _clean_osm(record: dict[str, Any]) -> dict[str, Any]:
    fields = {
        "name": record.get("name"),
        "operator": record.get("operator"),
        "access": record.get("access_tag"),
        "capacity": record.get("capacity_tag"),
        "output": record.get("output_tags"),
        "operational_status": record.get("operational_status"),
    }
    return {
        "source_id": "S11 / OSM",
        "source": "OpenStreetMap",
        "record_id": str(record["id"]),
        "source_record_id": _value(record.get("source_record_id")),
        "coordinates": {"latitude": record["lat"], "longitude": record["lon"]},
        "geography": {
            "census_2011_district_code": _value(record.get("district_2011_code")),
            "census_2011_district_name": _value(record.get("district_2011_name")),
            "lgd_district_name_reference": _value(record.get("district_lgd_name")),
            "coordinate_basis": _value(record.get("coordinate_basis")),
            "district_assignment_note": record.get("flags") or [],
        },
        "attributes": {
            "name": _value(record.get("name")),
            "operator": _value(record.get("operator")),
            "brand": _value(record.get("brand")),
            "element_type": _value(record.get("osm_element_type")),
            "access_tag": _value(record.get("access_tag")),
            "access_class": _value(record.get("access_class")),
            "fee": _value(record.get("fee")),
            "capacity_tag_vehicle_places_as_tagged": _value(record.get("capacity_tag")),
            "socket_tags": _value(record.get("socket_tags")),
            "output_tags": _value(record.get("output_tags")),
            "battery_swapping_tag": _value(record.get("battery_swapping_tag")),
            "operational_status": _value(record.get("operational_status")),
            "compatibility": {
                "motorcar": _value(record.get("compat_motorcar")),
                "motorcycle": _value(record.get("compat_motorcycle")),
                "scooter": _value(record.get("compat_scooter")),
                "bicycle": _value(record.get("compat_bicycle")),
            },
        },
        "missing_attributes": [name for name, value in fields.items() if _missing(value)],
        "possible_same_source_overlap_flags": record.get("possible_duplicate_of") or [],
        "possible_cross_source_overlaps": record.get("near_other_source") or [],
        "provenance": {
            "source_file": "data/processed/S11_karnataka_charger_inventory.csv",
            "source_ids": _value(record.get("source_ids")),
            "osm_version": _value(record.get("osm_version")),
            "osm_last_edited": _value(record.get("osm_last_edited")),
            "check_date": _value(record.get("check_date")),
            "licence": "ODbL 1.0",
        },
    }


def build_gap_analysis(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    """Return stable output payloads. No files are written by this function."""
    builder = _map_builder()
    _html, map_payload, build_report = builder.build(root=root)
    ocm = [_clean_ocm(record) for record in map_payload["ocm"]]
    osm = [_clean_osm(record) for record in map_payload["osm"]]
    records_by_source = {"OCM": ocm, "OSM": osm}

    input_hashes = {entry["path"]: entry["sha256"] for entry in build_report["inputs"]}
    inventory = {
        "schema_version": 1,
        "geography": "Karnataka source records only; OCM and OSM remain separate",
        "record_count_note": "These are mapped source records, not unique physical charging stations or confirmed operational assets.",
        "source_counts": {
            "OCM": len(ocm),
            "OSM": len(osm),
            "combined_source_records_not_unique_stations": len(ocm) + len(osm),
        },
        "possible_cross_source_overlaps": {
            "count": len(build_report["cross_source_pairs_within_radius"]["pairs"]),
            "radius_m": build_report["cross_source_pairs_within_radius"]["radius_m"],
            "pairs": build_report["cross_source_pairs_within_radius"]["pairs"],
            "interpretation": "Proximity flags only; no records were merged and no pair is confirmed to be the same physical site.",
        },
        "coordinate_reference": "Latitude/longitude as recorded in OCM or S11; no coordinate transformation applied in this export.",
        "district_assignment": {
            "method": "Point-in-polygon using the existing map builder and Census 2011 district polygons.",
            "boundary_dataset": "data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip",
            "boundary_count": len(map_payload["districts"]),
            "limitations": [
                "District attribution refers to 2011 Census polygons, not current district boundaries.",
                "Vijayanagar was created after the boundary vintage and cannot be separated from 2011 Ballari.",
                "Points not inside a Census 2011 district polygon remain unassigned.",
                "A district point match describes the record coordinate, not operational service coverage.",
                "The project has not verified the district-boundary source licence or retrieval details; review terms before redistributing derived spatial products.",
            ],
        },
        "sources": {
            "OCM": {
                "source_id": "S13",
                "source_file": "data/interim/S13_ocm_karnataka_poi_flat.csv",
                "connector_file": "data/interim/S13_ocm_karnataka_connections_flat.csv",
                "excluded_out_of_state_file": "data/interim/S13_ocm_excluded_outside_karnataka.csv",
                "snapshot_date": "2026-11-29",
                "record_created_date_range": "2018-05-04–2026-09-23",
                "records": ocm,
            },
            "OSM": {
                "source_id": "S11",
                "source_file": "data/processed/S11_karnataka_charger_inventory.csv",
                "snapshot_date": "2026-10-25",
                "record_last_edited_date_range": "2017-12-27–2026-09-29",
                "records": osm,
            },
        },
        "provenance": {"builder": "src/maps/build_karnataka_charging_map.py", "input_sha256": input_hashes},
    }

    district_rows = []
    assigned = {source: Counter() for source in records_by_source}
    quality_by_district: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: {"OCM": [], "OSM": []})
    unassigned = {"OCM": [], "OSM": []}
    for source, records in records_by_source.items():
        for record in records:
            geography = record["geography"]
            code = geography["census_2011_district_code"]
            if code is None:
                unassigned[source].append(record["record_id"])
            else:
                assigned[source][code] += 1
                quality_by_district[code][source].append(record)

    for district in sorted(map_payload["districts"], key=lambda item: item["name_2011"]):
        code = district["code"]
        ocm_count, osm_count = assigned["OCM"][code], assigned["OSM"][code]
        district_rows.append(
            {
                "census_2011_district_code": code,
                "census_2011_district_name": district["name_2011"],
                "lgd_name_reference": district["lgd_name"],
                "boundary_note": district["note"],
                "ocm_record_count": ocm_count,
                "osm_record_count": osm_count,
                "combined_record_count_not_unique_sites": ocm_count + osm_count,
                "evidence_status": (
                    "records_present_in_selected_snapshots"
                    if ocm_count + osm_count
                    else "no_records_in_selected_snapshots"
                ),
                "interpretation": (
                    "At least one source record is spatially assigned here; this does not establish complete or operational coverage."
                    if ocm_count + osm_count
                    else "No OCM/OSM records in these snapshots were assigned here; this is an evidence gap, not proof of no chargers or a confirmed shortage."
                ),
            }
        )

    districts_with_records = sum(row["combined_record_count_not_unique_sites"] > 0 for row in district_rows)
    no_record_districts = [
        row["census_2011_district_name"] for row in district_rows if row["combined_record_count_not_unique_sites"] == 0
    ]
    coverage = {
        "schema_version": 1,
        "geography": "Census 2011 districts and mapped Karnataka charger-record coordinates only",
        "overview": {
            "ocm_source_records": len(ocm),
            "osm_source_records": len(osm),
            "district_polygons": len(district_rows),
            "districts_with_records_in_either_snapshot": districts_with_records,
            "districts_with_no_records_in_either_snapshot": len(no_record_districts),
            "district_names_with_no_records_in_either_snapshot": no_record_districts,
            "unassigned_ocm_records": len(unassigned["OCM"]),
            "unassigned_osm_records": len(unassigned["OSM"]),
        },
        "districts": district_rows,
        "unassigned_records": unassigned,
        "source_quality": {
            "OCM": _source_quality(
                ocm,
                {
                    "operator": "Operator",
                    "town": "Town/locality",
                    "reported_status": "Reported status (crowd-sourced)",
                    "max_connection_power_kw": "Maximum connection power (OCM-reported kW)",
                    "number_of_points": "Number of charging points",
                    "connector_records": "Connector records present",
                },
            ),
            "OSM": _source_quality(
                osm,
                {
                    "operator": "Operator",
                    "access": "Access tag",
                    "capacity": "Capacity tag (vehicle places, not kW)",
                    "output": "Output/power tags",
                    "operational_status": "Operational status",
                },
            ),
        },
        "district_quality": {
            code: {
                source: _source_quality(
                    quality_by_district[code][source],
                    ({"operator": "Operator", "reported_status": "Reported status", "connector_records": "Connector records"}
                     if source == "OCM" else
                     {"operator": "Operator", "access": "Access tag", "capacity": "Capacity tag (vehicle places, not kW)"}),
                )
                for source in ("OCM", "OSM")
            }
            for code in sorted(quality_by_district)
        },
        "concentration": {
            "method": "Sort Census 2011 districts by source-specific assigned record count; share denominator is records assigned to a district.",
            "denominators": {source: sum(assigned[source].values()) for source in records_by_source},
            "top_districts_by_source": {
                source: [
                    {
                        "census_2011_district_code": row["census_2011_district_code"],
                        "census_2011_district_name": row["census_2011_district_name"],
                        "record_count": row[f"{source.lower()}_record_count"],
                        "share_of_district_assigned_records": (
                            row[f"{source.lower()}_record_count"] / sum(assigned[source].values())
                            if sum(assigned[source].values()) else None
                        ),
                    }
                    for row in sorted(
                        district_rows,
                        key=lambda item: (-item[f"{source.lower()}_record_count"], item["census_2011_district_name"]),
                    )[:5]
                ]
                for source in records_by_source
            },
            "caveat": "Concentration of mapped source records only; overlapping records are retained and the inventory may be incomplete.",
        },
        "indicators": [
            {
                "id": "recorded_source_records",
                "definition": "Count of rows in each source layer that pass the existing map builder's Karnataka checks.",
                "formula": "Number of retained source records, separately for OCM and OSM.",
                "inputs": ["S13", "S11", "existing checksum-verified map builder"],
                "assumptions": ["Source table row is the counting unit; no deduplication or cross-source merge."],
                "limitations": ["Not unique physical chargers, not an operational count, not a complete inventory."],
                "confidence": "High for row counts in these source files; low for real-world inventory completeness.",
            },
            {
                "id": "district_record_presence",
                "definition": "Whether at least one source record is assigned to a Census 2011 district polygon.",
                "formula": "Point-in-polygon coordinate match; report source-specific counts and unassigned records.",
                "inputs": ["S13 coordinates", "S11 coordinates", "Census 2011 district polygons"],
                "assumptions": ["Existing map-builder boundary and point-in-polygon method is reused unchanged."],
                "limitations": ["2011 geography; coordinate/boundary uncertainty; presence is not adequacy and absence is not proof of no chargers."],
                "confidence": "Moderate for record-to-2011-polygon attribution; low for current geographic coverage or adequacy conclusions.",
            },
            {
                "id": "source_record_concentration",
                "definition": "Relative distribution of district-assigned source records within each source layer.",
                "formula": "Source-specific district record count / total records from that source assigned to a district polygon.",
                "inputs": ["S13 coordinates and records", "S11 coordinates and records", "Census 2011 district polygons"],
                "assumptions": ["OCM and OSM records stay separate.", "Unassigned records are excluded from the denominator and reported separately."],
                "limitations": ["The share describes source-record concentration, not demand, need, service coverage, station uniqueness, or sufficiency."],
                "confidence": "High for shares among included assigned records; low for interpreting those shares as real-world infrastructure concentration.",
            },
            {
                "id": "source_attribute_completeness",
                "definition": "Recorded versus missing selected source attributes within the retained rows.",
                "formula": "Count nonblank source values and blank values; missing fraction = missing count / source record count.",
                "inputs": ["S13", "S11"],
                "assumptions": ["Blank source fields are missing/unrecorded, not zero or false."],
                "limitations": ["Completeness refers only to the fields in these snapshots; populated values are not independently verified."],
                "confidence": "High for blank/nonblank counts in the local files.",
            },
            {
                "id": "districts_without_selected_source_records",
                "definition": "District polygons with zero OCM and zero OSM records assigned in the selected snapshots.",
                "formula": "OCM district count + OSM district count = 0.",
                "inputs": ["S13", "S11", "Census 2011 district polygons"],
                "assumptions": ["Only records retained by the existing Karnataka map process are counted."],
                "limitations": ["Evidence gap requiring verification; not proof of zero operational chargers or a confirmed infrastructure shortage."],
                "confidence": "High for absence in these snapshots; no confidence claim about actual charger absence.",
            },
        ],
        "comparisons_omitted": [
            {
                "comparison": "EV registrations by district versus chargers by district",
                "reason": "S26 is RTO-level. No authoritative RTO boundary or resolved RTO-to-district mapping is present; an inferred join or ratio would be unsupported.",
                "registration_source": "outputs/web/observed_demand.json (S26/S24, 67 RTOs)",
                "charger_source": "This export (S13 and S11, district-assigned records)",
            },
            {
                "comparison": "District demand versus unique operational charger capacity",
                "reason": "No common geographic unit, confirmed unique-site inventory, verified operating status, or consistent power/capacity measure is available.",
            },
        ],
        "rto_demand_reference": {
            "path": "outputs/web/observed_demand.json",
            "geography": "RTO-level registrations are separate from these district-level charger-record summaries; no join is applied.",
            "district_mapping_applied": False,
            "demand_to_charger_ratio_calculated": False,
        },
        "provenance": {"builder": "src/gap_analysis/build_gap_analysis.py", "input_sha256": input_hashes},
    }
    return {"charging_inventory.json": inventory, "coverage_analysis.json": coverage}


def serialize(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write_new(path: Path, data: bytes) -> str:
    if path.exists():
        if path.read_bytes() == data:
            return "unchanged"
        raise FileExistsError(f"Refusing to overwrite different existing output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    return "created"


def build(root: Path = ROOT, out_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    out_dir = out_dir or root / "outputs" / "gap_analysis"
    results = {}
    for filename, payload in build_gap_analysis(root).items():
        data = serialize(payload)
        results[filename] = {
            "status": write_new(out_dir / filename, data),
            "bytes": len(data),
            "sha256": _sha256(data),
        }
    return results


if __name__ == "__main__":
    for filename, result in build().items():
        print(f"{result['status']:9s} outputs/gap_analysis/{filename} sha256={result['sha256']} bytes={result['bytes']}")
