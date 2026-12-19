"""Phase 1 context study (S69): what the K-GIS public premises, the public land screen and the GHSL urban basis change.

Runs the Python planner at the production budget (pure planner, no verification or redundancy ladder) for the
baseline and each new option, and records what the browser engine must reproduce (tests/js/parity.mjs):
  candidate sources (planner.candidate_sources / plan.kinds + "kgis_public"): K-GIS transport premises as candidates
  land screen       (decision.land_screen / land.screen): public premise or government land only
  urban basis       (norms.urban_basis = ghsl_smod / norm.urbanBasis): GHSL SMOD 2020 urban cells
It also profiles the baseline portfolio against the S69 evidence (land, network, activity), which changes nothing.
Writes outputs/phase1/phase1_context_study.json (stamped; --check compares; --force replaces).

    PYTHONPATH=src python -m evinfra.prediction.phase1_context_study [--check|--force]
"""

from __future__ import annotations

import argparse
import copy
import sys
from collections import Counter
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import forecast, gaps, ingest, planner as PL, supply
from evinfra.prediction import supply as SUP

OUT = "outputs/phase1/phase1_context_study.json"


def portfolio(inp, cfg, sites, pin, unit_demand, cands) -> dict:
    pr = PL.run_planner(inp, cfg, sites, pin, unit_demand, "efficiency", cfg["planner"]["budgets_inr_lakh"]["value"], cands=cands)
    ch = pr["result"]["chosen"]
    m = PL.measures(pr["problem"], ch, pr["du"], pin, sites)
    chosen = [pr["cands"][i] for i in ch]
    return {"sites": m["sites"], "objective": m["objective"], "public_cost_inr_lakh": m["public_cost_inr_lakh"],
            "underserved_settlements_reached": m["underserved_settlements_reached"],
            "urban_gap_cells_covered": m["urban_gap_cells_covered"], "corridor_gap_km_closed": m["corridor_gap_km_closed"],
            "by_kind": dict(sorted(Counter(c["kind"] for c in chosen).items())),
            "land_screen": dict(sorted(Counter(PL.land_screen(c, cfg).split(" (")[0] for c in chosen).items())),
            "chosen_candidate_ids": sorted(c["candidate_id"] for c in chosen)}


def profile(chosen: list[dict]) -> dict:
    """Evidence profile of a set of sites (counts; nothing here changes a decision)."""
    n = len(chosen)

    def share(pred):
        k = sum(1 for c in chosen if pred(c))
        return {"n": k, "share": C.rnd(k / n, 4) if n else None}
    nres = sorted(c["nres_2020"] for c in chosen if c["nres_2020"] is not None)
    return {"sites": n,
            "govt_land_pct_ge_50": share(lambda c: c["govt_land_pct"] is not None and c["govt_land_pct"] >= 50),
            "in_located_survey_parcel": share(lambda c: c["govt_land_pct"] is not None),
            "bescom_ug11kv_within_250m": share(lambda c: c["ug11kv_m"] is not None and c["ug11kv_m"] <= 250),
            "ipds_dt_within_250m": share(lambda c: c["ipds_dt_m"] is not None and c["ipds_dt_m"] <= 250),
            "transport_hub_within_1km": share(lambda c: c["hub_m"] is not None and c["hub_m"] <= 1000),
            "ghsl_smod_urban": share(lambda c: c["smod"] is not None and c["smod"] >= 21),
            "nres_m2_within_500m_median": C.quantile(nres, 0.5) if nres else None,
            "nres_m2_within_500m_p90": C.quantile(nres, 0.9) if nres else None}


# How each Phase 1 dataset is used (engineering judgement; the portal's Evidence section renders this register)
REGISTER = [
    # (dataset, source, coverage, engine use, role, status, limitation)
    ("KPTCL substations, existing and proposed (S68)", "K-GIS KPTCL layers", "statewide 66-765 kV; 1,158 existing, 419 proposed",
     "grid-risk band and distance filter (grid.basis, grid.maxSubKm); site attribute", "screening criterion", "integrated",
     "location and voltage only; no MVA, loading or headroom; proposed stations undated"),
    ("BESCOM distribution transformers (S68)", "K-GIS BESCOM_V1", "BESCOM area; 192 of 539 sections without data",
     "transformer screen (grid.dtScreen); site attribute", "screening criterion", "integrated", "nameplate rating, unit not stated; loading unknown"),
    ("ESCOM O&M sections (S68)", "K-GIS ESCOM boundaries", "4 of 5 ESCOMs (CESC absent)", "site attribution; DT data coverage", "context layer", "integrated", "CESC area unattributed"),
    ("Urban local body boundaries (S68)", "K-GIS towns", "319 ULBs", "urban basis kgis_ulb; map layer", "planning variable (option)", "integrated", "jurisdiction, not a gazette notification"),
    ("KIADB industrial estates (S68)", "K-GIS KIADB", "232 estates", "site attribute; map layer", "context layer", "integrated", "plot allotment not used in the engine"),
    ("K-GIS public transport premises (S69)", "K-GIS KSRTC assets, terminals, S67 depots, KSRTC vacant land, railway and metro stations",
     "statewide; 989 premises, 744 new candidates", "optional candidate source (plan.kinds kgis_public); public land screen; map layer", "candidate source (option)", "integrated",
     "ownership, free access and consent unverified; metro operational status unverified"),
    ("Government land parcels (S69)", "K-GIS Govt Land Extent (752,102 survey parcels)", "statewide; 64,674 parcels without geometry",
     "public land screen (land.screen); site attribute", "screening criterion (option)", "integrated", "ownership share only; not legal availability (E2 blocked)"),
    ("BESCOM 11 kV underground cables (S69)", "K-GIS Energy/UG_Network (185,077 segments)", "BESCOM underground network",
     "site attribute (distance, feeder)", "context / validation input", "integrated", "underground only; no loading; complements the DT layer in Bengaluru's core"),
    ("IPDS distribution transformers (S69)", "K-GIS Escom_CI/IPDS (20,590)", "ESCOM IPDS towns", "site attribute (distance)", "context", "integrated", "no rating published"),
    ("GHSL SMOD 2020 urban classes (S69)", "EC JRC GHSL R2023A (CC BY 4.0)", "statewide, 1 km", "urban basis ghsl_smod (classes >= norms.urban_basis.smod_min_class); site attribute",
     "planning variable (option)", "integrated", "built-up and population density, not jurisdiction"),
    ("GHSL non-residential built-up 2010/2020 (S69)", "EC JRC GHSL R2023A (CC BY 4.0)", "statewide, 100 m", "site attribute (within 500 m, growth); 2 km map layer",
     "demand context (not a demand value)", "integrated", "modelled surface; no validated link to charging demand"),
    ("District economy 2024-25 (S69)", "DES Economic Survey of Karnataka 2025-26, Tables 1.9 and 8.7", "31 districts",
     "unit choropleths (GSDP share, MSME per 1,000 people); site context", "context layer", "integrated", "district level; PCI shown for single-district units only"),
    ("GHSL residential/non-residential 10 m (BUILT-C 2018)", "EC JRC GHSL R2023A", "statewide tiles held", "not used", "held for validation", "acquired, not integrated",
     "duplicates the 100 m NRES signal at higher cost; candidate validation input"),
    ("ESA WorldCover 2021 (10 m)", "ESA (CC BY 4.0)", "7 tiles, statewide", "not used", "held for validation", "acquired, not integrated", "land-cover class only; GHSL already carries built-up"),
    ("VIIRS night lights 2014/2019/2024", "OpenGeoHub derivative of EOG VNL (CC BY 4.0)", "global 500 m", "not used", "held for validation", "acquired, not integrated",
     "collinear with population and built-up; no validated link to demand"),
    ("K-GIS settlement footprints, master-plan land use (partial)", "K-GIS settlement and Masterplan layers", "57% / 17% downloaded; counts complete",
     "not used", "pending", "partial", "incomplete geometry; WorldCover/GHSL cover the statewide role"),
    ("KIADB plots, rail/metro/bus hubs, bus stops, NH/SH polygons", "K-GIS", "statewide", "hubs used via S69 premises; others not used", "context", "partly integrated",
     "bus stops and road surfaces add little over S23 roads and premises"),
    ("AAI airport traffic, India Tourism Statistics 2026, Bhuvan LULC statistics", "AAI, Ministry of Tourism, NRSC", "airport-wise / state-level", "not used", "context documents",
     "acquired, not integrated", "no located or district-level series to join"),
    ("Substation/feeder headroom, DT loading, traffic counts, district tourism", "KPTCL, ESCOMs, NHAI/PWD, Tourism Dept", "none", "not available", "official request needed",
     "unavailable", "not published"),
]


def register(cfg: dict) -> list[dict]:
    keys = ("dataset", "source", "coverage", "engine_use", "role", "status", "limitation")
    return [dict(zip(keys, r)) for r in REGISTER]


def build() -> dict[str, Any]:
    cfg = C.load_config()
    for path, base in ((("decision", "grid_basis"), "osm"), (("norms", "urban_basis"), "osm_proxy"),
                       (("planner", "candidate_sources"), "osm"), (("decision", "land_screen"), "off")):
        if cfg[path[0]][path[1]]["value"] != base:
            raise C.EngineError(f"{'.'.join(path)} must be the baseline ({base}) for this study")
    inp = ingest.Inputs(cfg, C.ROOT)
    if not inp.s69:
        raise C.EngineError("S69 layers are not loaded (run evinfra.analysis.build_phase1_context)")
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    _, pin = gaps.run(inp, sites)
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    cands, excl = PL.build_candidates(inp, cfg, sites)
    out: dict[str, Any] = {"candidates": len(cands), "budget_inr_lakh": cfg["planner"]["budgets_inr_lakh"]["value"]}
    out["baseline"] = portfolio(inp, cfg, sites, pin, unit_demand, cands)
    pos = {c["candidate_id"]: c for c in cands}
    out["baseline_evidence_profile"] = profile([pos[i] for i in out["baseline"]["chosen_candidate_ids"]])
    out["all_candidates_evidence_profile"] = profile(cands)

    # ---- K-GIS public premises as candidates
    ck = copy.deepcopy(cfg)
    ck["planner"]["candidate_sources"]["value"] = "osm_and_kgis_public"
    cands_k, excl_k = PL.build_candidates(inp, ck, sites)
    added = [c for c in cands_k if c["candidate_id"] not in pos]
    out["kgis_public_candidates"] = {"premises": len(inp.s69["public"]), "added": len(added),
                                     "added_by_kind": dict(sorted(Counter(c["kind"] for c in added).items())),
                                     "excluded": {k: v for k, v in excl_k.items() if k.startswith("kgis")},
                                     "portfolio": portfolio(inp, ck, sites, pin, unit_demand, cands_k)}

    # ---- public land screen (with and without the K-GIS premises)
    labels = Counter(PL.land_screen(c, cfg).split(" (")[0] for c in cands)
    keep = [c for c in cands if PL.land_screen_pass(c, cfg)]
    keep_k = [c for c in cands_k if PL.land_screen_pass(c, ck)]
    out["land_screen"] = {"govt_land_pct_min": cfg["decision"]["land_screen"]["govt_land_pct_min"],
                          "labels_all_candidates": dict(sorted(labels.items())),
                          "osm": {"excluded": len(cands) - len(keep), "portfolio": portfolio(inp, cfg, sites, pin, unit_demand, keep)},
                          "osm_and_kgis_public": {"excluded": len(cands_k) - len(keep_k),
                                                  "portfolio": portfolio(inp, ck, sites, pin, unit_demand, keep_k)}}

    # ---- GHSL SMOD urban basis
    cell_km = cfg["norms"]["urban_cell_km"]["value"]
    k, r = cfg["norms"]["urban_proxy_amenity_min"]["value"], cfg["norms"]["urban_anchor_radius_km"]["value"]
    pub = SUP.supply_filter(sites, "all_public")
    proxy = {c for c, v in pin["cells"].items() if gaps.is_urban(v, k, r)}
    smod = {c for c, v in pin["cells"].items() if gaps.is_urban(v, k, r, "ghsl_smod")}
    ulb = {c for c, v in pin["cells"].items() if "ulb" in v and gaps.is_urban(v, k, r, "kgis_ulb")}
    out["urban_basis"] = {"smod_cells": len(smod), "proxy_cells_in_smod": len(proxy & smod), "proxy_cells_not_smod": len(proxy - smod),
                          "smod_cells_not_proxy": len(smod - proxy), "smod_cells_in_ulb": len(smod & ulb), "ulb_cells": len(ulb),
                          "smod_by_class": dict(sorted(Counter(str(pin["cells"][c]["smod"]) for c in smod).items()))}
    g2 = gaps.urban_gap(pin["cells"], pub, k, cell_km, r, "ghsl_smod")
    c2 = copy.deepcopy(cfg)
    c2["norms"]["urban_basis"]["value"] = "ghsl_smod"
    out["urban_basis"]["ghsl_smod"] = {"urban_cells": g2["urban_cells"], "gap_cells": len(g2["gap_cells"]),
                                       "portfolio": portfolio(inp, c2, sites, pin, unit_demand, cands)}
    out["datasets"] = register(cfg)
    out["notes"] = [
        "Pure planner at the production budget with default parameters; filters remove candidates before selection, as the browser marks them ineligible.",
        "K-GIS premises are modelled Category B; ownership, free public access and consent are not established.",
        "The land screen tests ownership recorded in K-GIS survey parcels (or a public premise), not legal availability (register E2 stays blocked).",
        "GHSL SMOD classes follow built-up and population density (Degree of Urbanisation), not jurisdiction or notification.",
        "The evidence profile counts only; no S69 attribute changes a demand value or the objective.",
    ]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    C.setup_logging()
    data = C.serialize({**build(), "engine_stamp": C.engine_stamp()})
    path = C.ROOT / OUT
    if args.check:
        same = path.exists() and path.read_bytes() == data
        print("unchanged" if same else "DIFFERS")
        return 0 if same else 1
    if path.exists() and path.read_bytes() != data and not args.force:
        print(f"{OUT} exists with different content; use --force to replace it")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
