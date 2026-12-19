"""PM E-DRIVE cost split for a proposed public charging site (S34, read from the PDFs in data/raw).

  total project cost (estimate) = upstream placeholder + EVSE benchmark (incl. GST)
  eligible subsidy (modelled)   = share_upstream x upstream + share_evse x EVSE excl. GST
  public cost                   = eligible subsidy + other public funding
  operator contribution         = total project cost - public cost

Subsidy is a share of min(benchmark, actual) (S34 section 6); no actual quotes are held, so the
benchmark is used and every value is an estimate. EVSE benchmarks are the BEE October 2025
revision quoted in the S34 FAQ (Q6a), which supersedes the August 2022 table (S34 Table 4).
Upstream subsidy now follows the DISCOM demand note (FAQ Q6b), which an ESCOM prepares from the
Karnataka Schedule of Rates (S52 note i). With costing.upstream_basis = escom_sr_2025_26 the upstream
cost is a deposit-contribution estimate from the ESCOMs Common SR 2025-26 (S60, via S57): transformer
sized to the connected load plus an assumed 11 kV line extension, with overheads, contractor's profit,
GST and establishment. bee_2022_placeholder keeps the August 2022 band values. Eligible is not sanctioned.
"""

from __future__ import annotations

from typing import Any

from evinfra.prediction import common as C

CATEGORIES = ("A", "B", "C")


def connected_kw(evse: list[dict]) -> int:
    return sum(int(t["type"].split()[-2]) * t["count"] for t in evse)


def upstream_estimate(cfg: dict, kw: float, extension_km: float | None = None, line: str = "overhead") -> tuple[float | None, int | None]:
    """ESCOMs SR 2025-26 deposit-contribution estimate (INR lakh) and transformer kVA; (None, None) above 1 MVA."""
    sr = cfg["costing"]["upstream_escom_sr_2025_26"]
    sizes = sorted(int(k) for k in sr["transformer_inr_lakh"])
    kva = next((s for s in sizes if kw <= sr["max_kw_per_kva"] * s + 1e-9), None)
    if kva is None:
        return None, None
    km = sr["extension_km"]["value"] if extension_km is None else extension_km
    per_km = sr["line_11kv_overhead_inr_lakh_per_km"] if line == "overhead" else sr["line_11kv_ug_inr_lakh_per_km"]
    return sr["deposit_multiplier"] * (sr["transformer_inr_lakh"][str(kva)] + km * per_km), kva


def default_upstream(cfg: dict, evse: list[dict], band: str) -> tuple[float, str]:
    """Upstream cost of a configuration under costing.upstream_basis, with a label of its basis."""
    cost_cfg = cfg["costing"]
    if cost_cfg.get("upstream_basis", {}).get("value") == "escom_sr_2025_26":
        up, kva = upstream_estimate(cfg, connected_kw(evse))
        if up is not None:
            km = cost_cfg["upstream_escom_sr_2025_26"]["extension_km"]["value"]
            return up, f"ESCOMs SR 2025-26 estimate ({kva} kVA, {km} km 11 kV line assumed)"
    return cost_cfg["upstream_placeholder_inr_lakh"][band], f"2022 benchmark placeholder ({band})"


def site_cost(cfg: dict, category: str, gst_rate: float | None = None,
              upstream_override: float | None = None) -> dict[str, Any]:
    cost_cfg = cfg["costing"]
    plan = cfg["planner"]["site_configuration"]
    if category not in cost_cfg["subsidy_shares"]:
        raise C.EngineError(f"Unknown PM E-DRIVE category {category!r}")
    g = cost_cfg["gst_rate_on_evse"]["value"] if gst_rate is None else gst_rate
    bench = cost_cfg["evse_benchmark_inr_lakh_incl_gst"]
    evse_items = []
    evse_incl = 0.0
    for item in plan["evse"]:
        if item["type"] not in bench:
            raise C.EngineError(f"No benchmark for EVSE type {item['type']}")
        v = bench[item["type"]] * item["count"]
        evse_items.append({"type": item["type"], "count": item["count"], "benchmark_incl_gst": v})
        evse_incl += v
    evse_excl = evse_incl / (1 + g)
    if upstream_override is None:  # the band follows the configuration's connected kW (the browser rule), so a faster car gun moves it
        ckw = connected_kw(plan["evse"])
        band = "up_to_50kW" if ckw <= 50 else "up_to_100kW" if ckw <= 100 else "up_to_150kW" if ckw <= 150 else "above_150kW"
        upstream, up_basis = default_upstream(cfg, plan["evse"], band)
    else:
        upstream, up_basis = upstream_override, "override"
    shares = cost_cfg["subsidy_shares"][category]
    sub_up = shares["upstream"] * upstream
    sub_evse = shares["evse"] * evse_excl
    subsidy = sub_up + sub_evse
    other = cost_cfg["other_public_funding_inr_lakh"]["value"]
    total = upstream + evse_incl
    public = subsidy + other
    if public > total + 1e-9:
        raise C.EngineError("public cost exceeds total project cost")
    return {
        "category": category,
        "evse_items": evse_items,
        "evse_incl_gst": C.rnd(evse_incl, 4),
        "evse_excl_gst": C.rnd(evse_excl, 4),
        "upstream_estimate": C.rnd(upstream, 4),
        "upstream_basis": up_basis,
        "total_project_cost": C.rnd(total, 4),
        "subsidy_upstream": C.rnd(sub_up, 4),
        "subsidy_evse": C.rnd(sub_evse, 4),
        "eligible_subsidy_modelled": C.rnd(subsidy, 4),
        "other_public_funding": C.rnd(other, 4),
        "public_cost": C.rnd(public, 4),
        "operator_contribution": C.rnd(total - public, 4),
        "unit": "INR lakh",
        "status": C.MODELLED,
    }


def superseded_2022_comparison(cfg: dict) -> dict[str, Any]:
    """What the Design doc / planning-slice benchmark (CCS-II 50 kW, Aug 2022) gave, for audit."""
    up, evse = 6.04, 7.25
    return {
        "configuration": "1 x CCS-II 50 kW (Design doc section 3.5; configs/planning_slice_parameters.json)",
        "upstream_2022": up, "evse_2022": evse, "total_2022": up + evse,
        "category_C_public_2022": C.rnd(0.8 * up, 4),
        "category_B_public_2022": C.rnd(0.8 * up + 0.7 * evse, 4),
        "source": "S34 guidelines section 7 Tables 3-4 (BEE, August 2022)",
        "superseded_by": "S34 FAQ Q6 (BEE revision, October 2025): CCS-II 60 kW EVSE 3.40 lakh incl. GST; GST not eligible; upstream per DISCOM demand note",
    }


def official_configurations(cfg: dict) -> list[dict[str, Any]]:
    """Site cost of the 12 BESCOM PM E-DRIVE configurations (S52 Annexure C, via S57) under the same rules."""
    import csv

    path = C.ROOT / "data" / "processed" / "S57_site_configurations_bescom.csv"
    if not path.exists():
        return []
    key = {"LEVDC": "LEVDC/LECCS 12 kW", "LECCS": "LEVDC/LECCS 12 kW"}
    out = []
    for r in csv.DictReader(path.read_text(encoding="utf-8").splitlines()):
        evse = []
        for part in r["charger_mix"].split("; "):
            n, t = part.split(" x ")
            std, kw = t.split()[0], t.split()[1]
            evse.append({"type": key.get(std, f"CCS-II {kw} kW"), "count": int(n)})
        kw_total = connected_kw(evse)
        band = "up_to_50kW" if kw_total <= 50 else "up_to_100kW" if kw_total <= 100 else "up_to_150kW" if kw_total <= 150 else "above_150kW"
        c2 = {**cfg, "planner": {**cfg["planner"], "site_configuration": {**cfg["planner"]["site_configuration"], "evse": evse, "upstream_band": band}}}
        per = {c: site_cost(c2, c) for c in CATEGORIES}
        out.append({"configuration": int(r["configuration"]), "station_type": r["station_type_preferred"],
                    "transformer_kva": int(r["transformer_kva"]), "charger_mix": r["charger_mix"], "connected_kw": kw_total,
                    "upstream_estimate": per["C"]["upstream_estimate"], "upstream_basis": per["C"]["upstream_basis"],
                    "evse_incl_gst": per["C"]["evse_incl_gst"], "total_project_cost": per["C"]["total_project_cost"],
                    "public_cost": {c: per[c]["public_cost"] for c in CATEGORIES},
                    "lower_bound": int(r["transformer_kva"]) > 250})
    return out


def category_cap_check(subsidies_by_category: dict[str, float], cap: float) -> dict[str, Any]:
    total = sum(subsidies_by_category.values())
    a = subsidies_by_category.get("A", 0.0)
    share = a / total if total else 0.0
    return {"category_A_subsidy": C.rnd(a, 4), "total_subsidy": C.rnd(total, 4),
            "category_A_share": C.rnd(share, 4), "cap": cap, "within_cap": share <= cap + 1e-9}


def run(cfg: dict) -> dict[str, Any]:
    cost_cfg = cfg["costing"]
    per_cat = {c: site_cost(cfg, c) for c in CATEGORIES}
    gst_sens = {
        str(g): {c: site_cost(cfg, c, gst_rate=g)["public_cost"] for c in CATEGORIES}
        for g in (cost_cfg["gst_rate_on_evse"]["value"], cost_cfg["gst_rate_on_evse"]["high"])
    }
    plan = cfg["planner"]["site_configuration"]
    up_base = default_upstream(cfg, plan["evse"], plan["upstream_band"])[0]
    up_sens = {
        f"upstream_x{f}": {c: site_cost(cfg, c, upstream_override=f * up_base)["public_cost"] for c in CATEGORIES}
        for f in (0.5, 1.0, 1.5)
    }
    kw0 = connected_kw(plan["evse"])
    sr = cost_cfg["upstream_escom_sr_2025_26"]
    ext_sens = {f"{line}_{km}km": {c: site_cost(cfg, c, upstream_override=upstream_estimate(cfg, kw0, km, line)[0])["public_cost"]
                                   for c in CATEGORIES}
                for line in ("overhead", "underground") for km in sr["extension_km"]["sensitivity"]}
    placeholder = {c: site_cost(cfg, c, upstream_override=cost_cfg["upstream_placeholder_inr_lakh"][plan["upstream_band"]])["public_cost"]
                   for c in CATEGORIES}
    return {
        "stage": "5_costing",
        "title": "PM E-DRIVE cost split per proposed site",
        "site_configuration": cfg["planner"]["site_configuration"],
        "per_category": per_cat,
        "sensitivity_public_cost": {"gst_rate": gst_sens, "upstream_demand_note": up_sens,
                                    "upstream_line_extension": ext_sens, "upstream_bee_2022_placeholder": placeholder},
        "official_configurations": official_configurations(cfg),
        "rules": {
            "subsidy_shares": cost_cfg["subsidy_shares"],
            "subsidy_rule": cost_cfg["subsidy_rule"],
            "category_A_cap": cfg["planner"]["category_a_share_cap"],
            "evse_benchmarks": cost_cfg["evse_benchmark_inr_lakh_incl_gst"],
            "upstream_basis": cost_cfg["upstream_basis"],
            "upstream_escom_sr_2025_26": cost_cfg["upstream_escom_sr_2025_26"],
            "upstream_placeholder": cost_cfg["upstream_placeholder_inr_lakh"],
            "gst_rate_on_evse": cost_cfg["gst_rate_on_evse"],
        },
        "superseded_2022_comparison": superseded_2022_comparison(cfg),
        "labels": [
            "Eligible is not sanctioned: the nodal agency decides the category (S34 FAQ Q2) and MHI may reject locations (FAQ Q13).",
            "Benchmarks, not quotes. Upstream is an ESCOMs SR 2025-26 deposit-contribution estimate with an assumed 0.5 km 11 kV line; the actual demand note decides.",
            "GST on EVSE is taken as 5% (GST Council, verified 4 Dec 2026) and excluded from the subsidy base (FAQ Q6c); 18% is shown as a sensitivity.",
        ],
        "status": C.MODELLED,
    }
