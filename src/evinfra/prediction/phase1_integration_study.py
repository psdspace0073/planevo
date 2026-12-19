"""Phase 1 integration study (S68 K-GIS layers): what the new grid, transformer and urban options change.

Runs the Python planner at the production budget (pure planner, no verification or redundancy ladder) for the
baseline and each new option, and records the statistics the browser engine must reproduce (tests/js/parity.mjs):
  grid basis  (decision.grid_basis / grid.basis): risk bands; distance filter (grid.maxSubKm) at 5 km per basis
  DT screen   (grid.dtScreen): BESCOM candidates without a DT rated >= decision.dt_screen.rating_min within 250 / 500 m
  urban basis (norms.urban_basis / norm.urbanBasis): urban cells, gap cells, portfolio
Writes outputs/phase1/phase1_integration_study.json (stamped; --check compares; --force replaces).

    PYTHONPATH=src python -m evinfra.prediction.phase1_integration_study [--check|--force]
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

OUT = "outputs/phase1/phase1_integration_study.json"
BASES = ("osm", "kptcl_existing", "kptcl_with_proposed")
FILTER_KM = 5
DT_RADII = (250, 500)


def portfolio(inp, cfg, sites, pin, unit_demand, cands) -> dict:
    pr = PL.run_planner(inp, cfg, sites, pin, unit_demand, "efficiency", cfg["planner"]["budgets_inr_lakh"]["value"], cands=cands)
    ch = pr["result"]["chosen"]
    m = PL.measures(pr["problem"], ch, pr["du"], pin, sites)
    chosen = [pr["cands"][i] for i in ch]
    return {"sites": m["sites"], "objective": m["objective"], "public_cost_inr_lakh": m["public_cost_inr_lakh"],
            "underserved_settlements_reached": m["underserved_settlements_reached"],
            "urban_gap_cells_covered": m["urban_gap_cells_covered"], "corridor_gap_km_closed": m["corridor_gap_km_closed"],
            "grid_risk_bands": {b: dict(sorted(Counter(PL.grid_risk(c[PL.GRID_KM[b]], {**cfg, "decision": {**cfg["decision"], "grid_basis": {"value": b}}})
                                                       .split(" ")[0] for c in chosen).items())) for b in BASES},
            "chosen_candidate_ids": sorted(c["candidate_id"] for c in chosen)}


def build() -> dict[str, Any]:
    cfg = C.load_config()
    for path, base in ((("decision", "grid_basis"), "osm"), (("norms", "urban_basis"), "osm_proxy")):
        if cfg[path[0]][path[1]]["value"] != base:
            raise C.EngineError(f"{'.'.join(path)} must be the baseline ({base}) for this study")
    inp = ingest.Inputs(cfg, C.ROOT)
    if not inp.s68:
        raise C.EngineError("S68 layers are not loaded (run evinfra.analysis.build_phase1_layers)")
    sites, _, _ = supply.run(inp)
    fc = forecast.run(inp)
    _, pin = gaps.run(inp, sites)
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    cands, _ = PL.build_candidates(inp, cfg, sites)
    out: dict[str, Any] = {"candidates": len(cands), "budget_inr_lakh": cfg["planner"]["budgets_inr_lakh"]["value"]}
    out["baseline"] = portfolio(inp, cfg, sites, pin, unit_demand, cands)

    # ---- grid basis: candidate bands and the distance filter
    out["grid_basis"] = {}
    for b in BASES:
        km = [c[PL.GRID_KM[b]] for c in cands]
        keep = [c for c, k in zip(cands, km) if k is not None and k <= FILTER_KM]
        out["grid_basis"][b] = {
            "candidate_bands": dict(sorted(Counter(PL.grid_risk(k, cfg).split(" ")[0] for k in km).items())),
            "median_km": C.quantile([k for k in km if k is not None], 0.5),
            f"filter_{FILTER_KM}km": {"excluded": len(cands) - len(keep),
                                      "portfolio": portfolio(inp, cfg, sites, pin, unit_demand, keep)}}

    # ---- BESCOM DT screen
    rm = cfg["decision"]["dt_screen"]["rating_min"]
    bescom = [c for c in cands if c["escom"] == "BESCOM"]
    covered = [c for c in bescom if c["dt_section_dts"]]
    out["dt_screen"] = {"rating_min_unit_not_stated": rm, "candidates_in_bescom": len(bescom),
                        "candidates_in_sections_with_dt_data": len(covered),
                        "candidates_with_any_dt_within_2km": sum(1 for c in bescom if c["dt_m"] is not None),
                        "labels_all_candidates": dict(sorted(Counter(PL.dt_screen(c, cfg) for c in cands).items()))}
    for r in DT_RADII:
        keep = [c for c in cands if c["escom"] != "BESCOM" or not c["dt_section_dts"]
                or (c["dt_rated_m"] is not None and c["dt_rated_m"] <= r)]
        out["dt_screen"][f"radius_{r}m"] = {"excluded": len(cands) - len(keep),
                                           "portfolio": portfolio(inp, cfg, sites, pin, unit_demand, keep)}

    # ---- urban basis
    cell_km = cfg["norms"]["urban_cell_km"]["value"]
    k, r = cfg["norms"]["urban_proxy_amenity_min"]["value"], cfg["norms"]["urban_anchor_radius_km"]["value"]
    pub = SUP.supply_filter(sites, "all_public")
    proxy = {c for c, v in pin["cells"].items() if gaps.is_urban(v, k, r)}
    ulb = {c for c, v in pin["cells"].items() if gaps.is_urban(v, k, r, "kgis_ulb")}
    out["urban_basis"] = {"proxy_cells_inside_ulb": len(proxy & ulb), "proxy_cells_outside_ulb": len(proxy - ulb),
                          "ulb_cells_not_proxy": len(ulb - proxy)}
    for basis in ("osm_proxy", "kgis_ulb"):
        g2 = gaps.urban_gap(pin["cells"], pub, k, cell_km, r, basis)
        c2 = copy.deepcopy(cfg)
        c2["norms"]["urban_basis"]["value"] = basis
        out["urban_basis"][basis] = {"urban_cells": g2["urban_cells"], "gap_cells": len(g2["gap_cells"]),
                                     "portfolio": portfolio(inp, c2, sites, pin, unit_demand, cands)}
    out["notes"] = [
        "Pure planner at the production budget with default parameters; filters remove candidates before selection, as the browser marks them ineligible.",
        "Grid layers are distance screens only: no substation MVA, feeder or transformer loading, or headroom is published.",
        "BESCOM DT rating has no stated unit; candidates outside BESCOM, or in the 192 of 539 BESCOM sections with no DT in the layer (most of Bengaluru's core), are not screened (no DT data).",
        "K-GIS ULB limits include large rural tracts; the urban requirement under kgis_ulb is a literal reading of S33 11(1)(a) over ULB jurisdictions.",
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
