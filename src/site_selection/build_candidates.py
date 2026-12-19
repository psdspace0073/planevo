#!/usr/bin/env python3
"""Build qualitative infrastructure-investigation zones from verified coverage.

Only districts with no assigned S13/S11 records in the Day 3 snapshot become
investigation zones. The actual Census 2011 district geometry is retained;
no point, centroid, station location, or investment score is invented.

Run from project root: python3 src/site_selection/build_candidates.py
"""

from __future__ import annotations

import hashlib
import importlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MAP_MODULE = ROOT / "src" / "maps"


def _map_builder():
    if str(MAP_MODULE) not in sys.path:
        sys.path.insert(0, str(MAP_MODULE))
    return importlib.import_module("build_karnataka_charging_map")


def _sha(source: Path | bytes) -> str:
    data = source if isinstance(source, bytes) else source.read_bytes()
    return hashlib.sha256(data).hexdigest()


def _rings_to_coordinates(rings: list[list[float]]) -> list[list[list[float]]]:
    output = []
    for flat in rings:
        ring = [[flat[index], flat[index + 1]] for index in range(0, len(flat), 2)]
        if ring and ring[0] != ring[-1]:
            ring.append(ring[0])
        output.append(ring)
    return output


def build_candidate_outputs(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    coverage_path = root / "outputs/gap_analysis/coverage_analysis.json"
    if not coverage_path.is_file():
        raise FileNotFoundError("Run src/gap_analysis/build_gap_analysis.py before candidate generation")
    coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
    builder = _map_builder()
    _html, map_payload, map_report = builder.build(root=root)
    counts = {
        row["census_2011_district_code"]: row
        for row in coverage["districts"]
    }
    map_districts = {district["code"]: district for district in map_payload["districts"]}
    if set(counts) != set(map_districts):
        raise ValueError("Day 3 district summary and checksum-verified map boundaries do not match")

    candidate_codes = {
        code for code, row in counts.items()
        if row["evidence_status"] == "no_records_in_selected_snapshots"
    }
    features = []
    candidates = []
    for code, district in sorted(map_districts.items(), key=lambda pair: pair[1]["name_2011"]):
        is_candidate = code in candidate_codes
        props = {
            "census_2011_district_code": code,
            "census_2011_district_name": district["name_2011"],
            "lgd_name_reference": district["lgd_name"],
            "boundary_note": district["note"],
            "feature_role": "candidate_investigation_zone" if is_candidate else "context_district_boundary",
            "candidate_id": f"KA-INVESTIGATE-CENSUS2011-{code}" if is_candidate else None,
            "ocm_records_assigned": district["ocm_records"],
            "osm_records_assigned": district["osm_records"],
            "interpretation": (
                "No records in the selected snapshots; investigate evidence completeness. This is not proof of no chargers or a confirmed shortage."
                if is_candidate else
                "Context boundary only; record presence does not establish sufficiency or operational coverage."
            ),
        }
        features.append(
            {
                "type": "Feature",
                "id": code,
                "properties": props,
                "geometry": {"type": "Polygon", "coordinates": _rings_to_coordinates(district["rings"])},
            }
        )
        if is_candidate:
            coverage_row = counts[code]
            candidates.append(
                {
                    "candidate_id": props["candidate_id"],
                    "candidate_name": f"{district['name_2011']} Census 2011 district investigation zone",
                    "candidate_type": "evidence_verification_zone",
                    "priority_label": "Investigate source coverage first",
                    "investment_priority": None,
                    "geographic_unit": "Census 2011 district polygon; not a current district or site parcel",
                    "census_2011_district_code": code,
                    "district_name_2011": district["name_2011"],
                    "lgd_name_reference": district["lgd_name"],
                    "latitude": None,
                    "longitude": None,
                    "point_coordinates_available": False,
                    "geometry_feature_id": code,
                    "candidate_generation_method": "Select a Census 2011 district only when the checksum-verified Day 3 coverage result has zero assigned S13 OCM and S11 OSM records. Preserve its actual boundary polygon as an investigation zone; create no centroid or point site.",
                    "supporting_datasets": [
                        "outputs/gap_analysis/coverage_analysis.json",
                        "data/interim/S13_ocm_karnataka_poi_flat.csv",
                        "data/processed/S11_karnataka_charger_inventory.csv",
                        "data/reference/district_boundaries/datameet maps master Districts-Census_2011.zip",
                        "data/processed/S09_karnataka_district_indicators.csv",
                    ],
                    "evidence_supporting_consideration": [
                        f"No OCM record assigned in the {coverage_path.name} snapshot (count {coverage_row['ocm_record_count']}).",
                        f"No OSM record assigned in the {coverage_path.name} snapshot (count {coverage_row['osm_record_count']}).",
                        "The Day 3 spatial assignment reuses the existing map builder's point-in-polygon matching against Census 2011 district geometry.",
                    ],
                    "known_infrastructure_nearby": "No S13/S11 records are assigned inside this polygon in the selected snapshots. Proximity outside the boundary, completeness of either source, and operational status are not assessed.",
                    "data_limitations": [
                        "No records in these source snapshots does not mean no chargers exist and is not a confirmed infrastructure shortage.",
                        "OCM and OSM are not complete or independently field-verified inventories; mapped counts are not unique physical stations.",
                        "Boundary vintage is Census 2011; it is not a current district boundary or parcel geometry.",
                        "No RTO-to-district join or EV-demand measure is applied.",
                        "No traffic, land availability, permits, grid headroom, utilization, or site cost evidence is available.",
                    ],
                    "confidence": {
                        "snapshot_record_absence": "High for the checksum-verified selected files and point-in-polygon method.",
                        "actual_infrastructure_shortage": "Not assessed; current evidence is insufficient.",
                    },
                    "field_verification_requirements": [
                        "Reconcile with current official and local charger inventories, then conduct field checks.",
                        "Confirm public access, operating state, connectors, rated power, and actual availability at any site found.",
                        "Obtain parcel availability, ownership, permitting and lease information before proposing a site.",
                        "Obtain utility-confirmed connection capacity, upgrade scope and cost; OSM power features are not a grid-feasibility check.",
                        "Collect common-geography demand, traffic/access and charging-utilization evidence before adequacy assessment.",
                    ],
                }
            )

    input_hashes = {entry["path"]: entry["sha256"] for entry in map_report["inputs"]}
    analysis = {
        "schema_version": 1,
        "geography": "Karnataka investigation zones; Census 2011 district polygons",
        "candidate_count": len(candidates),
        "selection_type": "Qualitative evidence-verification shortlist; not numerical site ranking or investment recommendation.",
        "weights": None,
        "weight_sensitivity": "Not applicable: available indicators do not support a defensible numerical investment score. No weights or ranking sensitivity are fabricated.",
        "score_interpretation": "No numerical priority score or probability of success is calculated.",
        "demand_join_applied": False,
        "demand_join_reason": "S26 is RTO-level; no authoritative RTO geography or resolved RTO-to-district crosswalk is available.",
        "candidate_zones": candidates,
        "methodology": {
            "method": "Promote only district polygons with zero S13 and zero S11 assigned records in the Day 3 coverage snapshot to an evidence-verification zone.",
            "inputs": ["Day 3 gap analysis output", "S13 OCM", "S11 OSM", "Census 2011 district polygons", "S09 district-name cross-reference"],
            "limitations": [
                "The method identifies a source-coverage gap, not an infrastructure gap or investment need.",
                "It omits demand, traffic, access, grid, land, permitting, cost and operation dimensions.",
                "No candidate point coordinates are generated; zone geometry is the historical district polygon.",
            ],
        },
        "provenance": {
            "builder": "src/site_selection/build_candidates.py",
            "day3_coverage_sha256": _sha(coverage_path),
            "map_builder_inputs_sha256": input_hashes,
        },
    }
    geojson = {
        "type": "FeatureCollection",
        "name": "Karnataka candidate investigation zones and Census 2011 context boundaries",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": features,
        "metadata": {
            "boundary_vintage": "Census 2011",
            "source": "Existing checksum-verified map builder district geometry",
            "licence_note": "Project has not verified the boundary source licence/retrieval details; review before redistribution.",
            "candidate_count": len(candidates),
            "geometry_note": "Only candidate-investigation zones are highlighted. Context district polygons are not candidate sites.",
        },
    }
    return {"candidate_analysis.json": analysis, "candidate_zones.geojson": geojson}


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
    out_dir = out_dir or root / "outputs/site_selection"
    results = {}
    for filename, payload in build_candidate_outputs(root).items():
        data = serialize(payload)
        results[filename] = {
            "status": write_new(out_dir / filename, data),
            "bytes": len(data),
            "sha256": _sha(data),
        }
    return results


if __name__ == "__main__":
    for name, result in build().items():
        print(f"{result['status']:9s} outputs/site_selection/{name} sha256={result['sha256']} bytes={result['bytes']}")
