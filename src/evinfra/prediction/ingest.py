"""Stage 0: load every engine input once, validate it, and write a data audit.

Checks per dataset: presence, SHA-256, required columns, row/feature counts, missing key
fields, duplicate keys, coordinate validity and Karnataka bounds, temporal coverage, and the
pinned hashes of the policy PDFs. Problem records are counted and reported, never dropped
silently; each later stage states which records it uses.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import geo

S35_COLUMNS = ("month_end_date", "rto_code", "vehicle_class", "bev_registrations")
S26_COLUMNS = ("month_end_date", "rto_code", "ev_bov_plus_pure_published", "rto_has_rows_in_month")
S18_COLUMNS = (
    "source_row_id", "latitude", "longitude", "charger_type", "charger_rating_value",
    "connector_count", "coordinate_status", "site_id", "census_2011_district_code_by_point",
    "lgd_district_code_by_point", "govt_private", "cpo_name",
)
S19_COLUMNS = ("site_id", "latitude", "longitude", "source_rows", "connectors", "site_cluster_25m")
S11_COLUMNS = ("inventory_id", "latitude", "longitude", "compat_motorcar", "access_class")
CROSSWALK_COLUMNS = ("rto_code_vahan", "lgd_district_code", "status")


class Inputs:
    """Validated in-memory inputs shared by all stages."""

    def __init__(self, cfg: dict, root: Path = C.ROOT, load_spatial: bool = True):
        self.cfg = cfg
        self.root = root
        self.paths: dict[str, Path] = {}
        self.audit: dict[str, Any] = {}
        self._load(load_spatial)

    # ------------------------------------------------------------------ loading
    def _path(self, key: str) -> Path:
        p = C.input_path(self.cfg, key, self.root)
        self.paths[key] = p
        return p

    def _load(self, load_spatial: bool) -> None:
        cfg = self.cfg
        self.s35 = C.read_csv(self._path("S35"))
        C.require_columns(self.s35, S35_COLUMNS, "S35")
        self.s26 = C.read_csv(self._path("S26"))
        C.require_columns(self.s26, S26_COLUMNS, "S26")
        self.crosswalk = C.read_csv(self._path("crosswalk"))
        C.require_columns(self.crosswalk, CROSSWALK_COLUMNS, "crosswalk")
        self.s09 = C.read_csv(self._path("S09"))
        C.require_columns(self.s09, ("lgd_district_code", "census_2011_district_code"), "S09")
        # S46 BEV registrations before 2022 (VAHAN dashboard, S29 history batches): added to the fleet when
        # energy.fleet_basis = registered_stock, and the calibration history of the pooled forecast intervals.
        # Required in those cases; never silently dropped. Not spatial, so loaded in both modes.
        self.pre2022_state: list[dict] = []
        self.pre2022_rto: list[dict] = []
        if cfg["energy"]["fleet_basis"]["value"] == "registered_stock" or (self.root / cfg["inputs"]["S46_pre2022_state"]).exists():
            self.pre2022_state = C.read_csv(self._path("S46_pre2022_state"))
            C.require_columns(self.pre2022_state, ("month_end_date", "vehicle_class", "bev_registrations"), "S46 state history")
            self.pre2022_rto = C.read_csv(self._path("S46_pre2022_rto"))
            C.require_columns(self.pre2022_rto, ("year", "rto_code", "vehicle_class", "bev_registrations"), "S46 office history")
        if not load_spatial:
            return
        self.s18 = C.read_csv(self._path("S18"))
        C.require_columns(self.s18, S18_COLUMNS, "S18")
        self.s19 = C.read_csv(self._path("S19"))
        C.require_columns(self.s19, S19_COLUMNS, "S19")
        self.s11 = C.read_csv(self._path("S11"))
        C.require_columns(self.s11, S11_COLUMNS, "S11")
        with open(self._path("S13_export"), encoding="utf-8") as f:
            self.s13_export = json.load(f)
        if "OCM" not in self.s13_export.get("sources", {}):
            raise C.EngineError("S13 export has no OCM records block")
        self.ocm = self.s13_export["sources"]["OCM"]["records"]
        self.roads = C.read_geojson_features(self._path("S23_roads"))
        self.settlements = C.read_geojson_features(self._path("S23_settlements"))
        # S37 WorldPop population per in-state settlement (estimate). Required for population weighting; loaded for
        # side-by-side reporting whenever present. A missing file under population weighting is an error, never a fallback.
        self.settlement_population: dict[str, float] | None = None  # census-scaled (default population weighting)
        self.settlement_population_raw: dict[str, float] | None = None  # WorldPop as published
        basis = cfg["access"]["settlement_weighting"]["value"]
        if basis.startswith("population") or (self.root / cfg["inputs"]["S37_settlement_population"]).exists():
            rows = C.read_csv(self._path("S37_settlement_population"))
            C.require_columns(rows, ("osm_id", "population_2025", "population_2025_census_scaled", "flag"), "S37")
            self.settlement_population = {r["osm_id"]: float(r["population_2025_census_scaled"]) for r in rows}
            self.settlement_population_raw = {r["osm_id"]: float(r["population_2025"]) for r in rows}
            with open(self._path("S37_summary"), encoding="utf-8") as f:
                self.s37_summary = json.load(f)
        self.amenities = C.read_geojson_features(self._path("S23_amenities"))
        self.fuel = C.read_geojson_features(self._path("S23_fuel"))
        self.parking = C.read_geojson_features(self._path("S23_parking"))
        self.restricted_zones = geo.PolygonLayer(C.read_geojson_features(self._path("S71_restricted_zones")), "zone")
        self.ineligible_candidates: list[dict] = []  # premises the eligibility rule left out of the last build_candidates
        self.power_points = C.read_geojson_features(self._path("S23_power_points"))
        # S68 Phase 1 K-GIS layers (build_phase1_layers). Required when a selected basis uses them; otherwise loaded
        # when present for side-by-side attributes. Never silently replaced by the OSM proxies.
        need = cfg["decision"]["grid_basis"]["value"] != "osm" or cfg["norms"]["urban_basis"]["value"] != "osm_proxy"
        self.s68 = None
        if need or (self.root / cfg["inputs"]["S68_summary"]).exists():
            kp = C.read_csv(self._path("S68_kptcl_substations"))
            C.require_columns(kp, ("name", "voltage_kv", "status", "lat", "lon"), "S68 KPTCL")
            dt = C.read_csv(self._path("S68_bescom_dt"))
            C.require_columns(dt, ("lat", "lon", "rating_unit_not_stated", "feeder_name", "substation_name"), "S68 BESCOM DT")
            self.s68 = {
                "kptcl": [{**r, "lat": float(r["lat"]), "lon": float(r["lon"]), "voltage_kv": int(r["voltage_kv"])} for r in kp],
                "dt": [(float(r["lat"]), float(r["lon"]), float(r["rating_unit_not_stated"]) if r["rating_unit_not_stated"] else None,
                        r["feeder_name"], r["substation_name"]) for r in dt],
                "ulb": geo.PolygonLayer(C.read_geojson_features(self._path("S68_ulb_towns")), "name"),
                "kiadb": geo.PolygonLayer(C.read_geojson_features(self._path("S68_kiadb")), "name"),
                "escom": geo.PolygonLayer(C.read_geojson_features(self._path("S68_escom_sections")), "section"),
            }
            self._path("S68_summary")
        # S69 Phase 1 context (build_phase1_context): K-GIS public premises, evidence at candidate locations, GHSL SMOD
        # urban cells, GHSL built-up grid, district economy. Required when an option uses it; otherwise loaded when present.
        need69 = (cfg["planner"]["candidate_sources"]["value"] != "osm" or cfg["norms"]["urban_basis"]["value"] == "ghsl_smod"
                  or cfg["decision"]["land_screen"]["value"] != "off")
        self.s69 = None
        if need69 or (self.root / cfg["inputs"]["S69_summary"]).exists():
            pub = C.read_csv(self._path("S69_public_candidates"))
            C.require_columns(pub, ("candidate_id", "kind", "lat", "lon", "category", "category_basis"), "S69 public candidates")
            ctx = C.read_csv(self._path("S69_point_context"))
            C.require_columns(ctx, ("point_key", "govt_land_pct_of_parcel", "bescom_ug11kv_m", "ghsl_smod_2020"), "S69 point context")
            uc = C.read_csv(self._path("S69_urban_cells"))
            self.s69 = {
                "public": [{**r, "lat": float(r["lat"]), "lon": float(r["lon"])} for r in pub],
                "context": {r["point_key"]: r for r in ctx},
                "urban_cells": {(int(r["cx"]), int(r["cy"])): int(r["smod_2020"]) for r in uc},
                "nres_grid": C.read_csv(self._path("S69_nres_grid")),
                "economy": C.read_csv(self._path("S69_district_economy")),
            }
            self._path("S69_summary")
        self.districts = geo.DistrictLocator(self._path("S20"), cfg["state"]["lgd_state_code"])
        for key in ("S33", "S34_guidelines", "S34_faq"):
            self._path(key)

    # ------------------------------------------------------------------ helpers
    def census_to_lgd(self) -> dict[str, str]:
        return {
            r["census_2011_district_code"]: r["lgd_district_code"]
            for r in self.s09
            if r["census_2011_district_code"]
        }

    def lgd_names(self) -> dict[str, str]:
        return {r["lgd_district_code"]: r["lgd_district_name"] for r in self.s09}

    def units(self) -> dict[str, dict]:
        """Crosswalk units: key = LGD code string (e.g. '542;630'), with RTOs and names."""
        names = self.lgd_names()
        out: dict[str, dict] = {}
        for r in self.crosswalk:
            if not r["status"].startswith("verified_official"):
                raise C.EngineError(f"Crosswalk row {r['rto_code_vahan']} is not verified")
            key = r["lgd_district_code"]
            u = out.setdefault(
                key,
                {"lgd_codes": key.split(";"), "name": " + ".join(names.get(c, c) for c in key.split(";")),
                 "rtos": [], "basis": r["status"]},
            )
            u["rtos"].append(r["rto_code_vahan"])
        for u in out.values():
            u["rtos"].sort(key=lambda c: int(re.sub(r"\D", "", c) or 0))
        return dict(sorted(out.items()))

    def rto_to_unit(self) -> dict[str, str]:
        return {r: k for k, u in self.units().items() for r in u["rtos"]}

    def census_to_unit(self) -> dict[str, str]:
        lgd_to_unit = {c: k for k, u in self.units().items() for c in u["lgd_codes"]}
        return {cen: lgd_to_unit[lgd] for cen, lgd in self.census_to_lgd().items() if lgd in lgd_to_unit}


# ---------------------------------------------------------------------- audit
def _coord_audit(points: list[tuple[float | None, float | None]], bbox: dict) -> dict[str, int]:
    out = Counter()
    for lat, lon in points:
        if lat is None or lon is None:
            out["missing"] += 1
        elif not geo.valid_wgs84(lat, lon):
            out["invalid_range"] += 1
        elif lat == lon:
            out["lat_equals_lon"] += 1
        elif not geo.in_bbox(lat, lon, bbox):
            out["outside_state_bbox"] += 1
        else:
            out["valid_in_bbox"] += 1
    return dict(sorted(out.items()))


def _float(v: Any) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_audit(inp: Inputs) -> dict[str, Any]:
    cfg = inp.cfg
    bbox = cfg["state"]["bbox"]
    datasets: dict[str, Any] = {}

    # S35 battery-EV by RTO x class x month (primary demand input)
    months = sorted({C.month_key(r["month_end_date"]) for r in inp.s35})
    keys = Counter((r["month_end_date"], r["rto_code"], r["vehicle_class"]) for r in inp.s35)
    negatives = sum(1 for r in inp.s35 if int(r["bev_registrations"]) < 0)
    expected_months = C.month_range(months[0], months[-1])
    monthly_total = Counter()
    for r in inp.s35:
        monthly_total[C.month_key(r["month_end_date"])] += int(r["bev_registrations"])
    datasets["S35"] = {
        "role": "primary demand input (observed registrations by registering office)",
        "rows": len(inp.s35),
        "columns": list(inp.s35[0].keys()),
        "first_month": months[0],
        "last_month": months[-1],
        "months_present": len(months),
        "months_missing_from_range": [m for m in expected_months if m not in months],
        "rtos": len({r["rto_code"] for r in inp.s35}),
        "vehicle_classes": len({r["vehicle_class"] for r in inp.s35}),
        "duplicate_keys": sum(v - 1 for v in keys.values() if v > 1),
        "negative_values": negatives,
        "missing_key_fields": sum(1 for r in inp.s35 if not all(r[c] for c in S35_COLUMNS)),
        "zero_rows_note": "S35 stores non-zero cells only; an absent RTO x class x month cell is a published zero in the VAHAN export (S29), not a missing value.",
        "statewide_total": sum(monthly_total.values()),
        "min_month_total": min(monthly_total.values()),
        "max_month_total": max(monthly_total.values()),
    }

    # S26 (cross-check only)
    s26_blank = sum(1 for r in inp.s26 if r["rto_has_rows_in_month"] != "yes")
    datasets["S26"] = {
        "role": "cross-check of S35 monthly totals (S24-derived; 33 RTO-months unpublished)",
        "rows": len(inp.s26),
        "rto_months_without_source_rows": s26_blank,
    }
    s26_month = Counter()
    for r in inp.s26:
        if r["ev_bov_plus_pure_published"] not in ("", None):
            s26_month[C.month_key(r["month_end_date"])] += int(r["ev_bov_plus_pure_published"])
    diffs = {m: monthly_total[m] - s26_month.get(m, 0) for m in months}
    datasets["S26"]["s35_minus_s26_by_month_abs_max"] = max(abs(v) for v in diffs.values())
    datasets["S26"]["s35_minus_s26_total"] = sum(diffs.values())

    # Crosswalk
    cw_rtos = {r["rto_code_vahan"] for r in inp.crosswalk}
    s35_rtos = {r["rto_code"] for r in inp.s35}
    datasets["crosswalk"] = {
        "role": "official registering-office grouping (S30 Tables 27-29, verified S31)",
        "rows": len(inp.crosswalk),
        "units": len(inp.units()),
        "statuses": dict(Counter(r["status"] for r in inp.crosswalk)),
        "s35_rtos_not_in_crosswalk": sorted(s35_rtos - cw_rtos),
        "crosswalk_rtos_without_s35_rows": sorted(cw_rtos - s35_rtos),
    }

    if hasattr(inp, "s18"):
        pts = [(_float(r["latitude"]), _float(r["longitude"])) for r in inp.s18]
        ids = Counter(r["source_row_id"] for r in inp.s18)
        datasets["S18"] = {
            "role": "BEE listed charger rows (charger entries, not stations)",
            "rows": len(inp.s18),
            "duplicate_source_row_ids": sum(v - 1 for v in ids.values() if v > 1),
            "coordinate_status": dict(Counter(r["coordinate_status"] for r in inp.s18)),
            "coordinates": _coord_audit(pts, bbox),
            "charger_types": dict(Counter(r["charger_type"] for r in inp.s18).most_common()),
            "rows_with_operating_status": sum(1 for r in inp.s18 if r.get("operational_status")),
            "exact_duplicate_rows_flagged": sum(
                1 for r in inp.s18 if int(r.get("exact_duplicate_group_size") or 1) > 1
            ),
            "rating_unit_note": "BEE charger and connector ratings carry no stated unit.",
        }
        site_ids = Counter(r["site_id"] for r in inp.s19)
        datasets["S19"] = {
            "role": "BEE candidate physical sites (distinct valid coordinates)",
            "rows": len(inp.s19),
            "duplicate_site_ids": sum(v - 1 for v in site_ids.values() if v > 1),
            "coordinates": _coord_audit([(_float(r["latitude"]), _float(r["longitude"])) for r in inp.s19], bbox),
            "site_clusters_25m": len({r["site_cluster_25m"] for r in inp.s19}),
        }
        datasets["S11"] = {
            "role": "OSM charging records (Karnataka)",
            "rows": len(inp.s11),
            "coordinates": _coord_audit([(_float(r["latitude"]), _float(r["longitude"])) for r in inp.s11], bbox),
        }
        ocm_ids = Counter(r["record_id"] for r in inp.ocm)
        datasets["S13"] = {
            "role": "Open Charge Map records (Karnataka), read from the committed Day 3 export because the raw S13 snapshot is not present in this checkout",
            "rows": len(inp.ocm),
            "export_snapshot_date": inp.s13_export["sources"]["OCM"].get("snapshot_date"),
            "raw_sha256_recorded_in_export": inp.s13_export.get("provenance", {}).get("input_sha256", {}).get(
                "data/raw/S13_ocm_karnataka_poi_polygon_2026-11-29.json"
            ),
            "duplicate_record_ids": sum(v - 1 for v in ocm_ids.values() if v > 1),
            "coordinates": _coord_audit(
                [(_float(r["coordinates"]["latitude"]), _float(r["coordinates"]["longitude"])) for r in inp.ocm], bbox
            ),
            "reported_status_crowd_sourced": dict(
                Counter(r["attributes"].get("reported_status") or "missing" for r in inp.ocm)
            ),
        }
        for name, feats in (
            ("S23_roads", inp.roads), ("S23_settlements", inp.settlements), ("S23_amenities", inp.amenities),
            ("S23_fuel", inp.fuel), ("S23_parking", inp.parking), ("S23_power_points", inp.power_points),
        ):
            ids = Counter(f["properties"].get("@id") for f in feats)
            datasets[name] = {
                "features": len(feats),
                "outside_admin_boundary_flagged": sum(
                    1 for f in feats if f["properties"].get("@outside_admin_boundary")
                ),
                "geometry_types": dict(Counter(f["geometry"]["type"] for f in feats)),
                "duplicate_osm_ids": sum(v - 1 for v in ids.values() if v > 1),
            }
        if inp.settlement_population is not None:
            s37 = inp.s37_summary
            datasets["S37"] = {
                "role": "WorldPop 2025 population allocated to in-state S23 settlements (modelled estimate)",
                "raster": {k: s37["raster"][k] for k in ("path", "sha256", "resolution", "epsg", "year")},
                "licence": s37["source"]["licence"],
                "settlements": len(inp.settlement_population),
                "settlements_without_population": sum(1 for v in inp.settlement_population.values() if v == 0),
                "population_inside_state": s37["totals"]["population_inside_state"],
                "unallocated": s37["totals"]["unallocated"],
                "conservation_ok": s37["conservation"]["ok"],
                "status": C.MODELLED,
            }
        datasets["S20"] = {
            "role": "Census 2011 district polygons (datameet)",
            "polygons": len(inp.districts.polygons),
            "crs": "WGS84 lon/lat (EPSG:4326), as read from the shapefile",
            "note": "30 polygons; Vijayanagar (LGD 738) has no 2011 polygon and stays inside Ballari.",
        }
        reg = {r["dataset_id"]: r for r in C.read_csv(inp.root / "configs" / "source_register.csv")}
        policy = {}
        for key, rid in (("S33", "S33"), ("S34_guidelines", "S34"), ("S34_faq", "S34")):
            digest = C.sha256_file(inp.paths[key])
            policy[key] = {"sha256": digest, "matches_register_or_pin": digest in reg.get(rid, {}).get("sha256", "")
                           or digest == inp.cfg["pinned_sha256"].get(key)}
            if not policy[key]["matches_register_or_pin"]:
                raise C.EngineError(f"{key} hash {digest} does not match the source register")
        datasets["policy_pdfs"] = policy

    return {
        "stage": "0_ingest",
        "title": "Engine input audit",
        "datasets": datasets,
        "missing_is_not_zero": "Blank source values stay blank; S28 zero-filled values are never read by the engine.",
        "status": C.OBSERVED,
        "provenance": C.provenance(C.CONFIG_PATH, inp.paths, inp.root),
    }
