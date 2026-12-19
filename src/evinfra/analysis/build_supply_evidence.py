"""S48: Karnataka supply evidence (ratings, hours, utilisation, availability, confidence, matching, lifecycle).

    PYTHONPATH=src python -m evinfra.analysis.build_supply_evidence           # writes data/processed/S48_*
    PYTHONPATH=src python -m evinfra.analysis.build_supply_evidence --check   # compare, write nothing

Inputs: the engine's own supply inputs (S18/S19 BEE, OCM export, S11 OSM, S23 OSM) and acquired documents:
  S47 KERC tariff orders (BESCOM FY24 EV-category metered sales; MESCOM FY24/FY25 EV installations)
  S49 MHI parliamentary answers (OMC stations installed/operational; FAME-II; PM E-DRIVE allocations)
  S50 Citizen Matters (BESCOM EV Mithra app, 14 Jan 2025)   S51 IEEFA (2026)   S52 BESCOM PM E-DRIVE EoI (2026)
  S53 Tata Power FY26 report page (company-wide EZ Charge sessions and energy)
Figures quoted from PDFs are transcribed constants with page references; each is checked against an arithmetic
identity printed in the same source where one exists (e.g. revenue / sales = stated average realisation rate).

Outputs (new files, never overwritten when different):
  S48_rating_validation.csv       BEE rating values by charger type vs standard ranges; BEE vs OCM kW at linked sites
  S48_match_pairs.csv             every BEE-OCM / BEE-OSM pair within 500 m with evidence and label
  S48_match_validation.csv        precision / recall of mutual-nearest matching at each radius
  S48_site_lifecycle.csv          strongest evidence-supported lifecycle class per supply site
  S48_state_lifecycle.csv         Karnataka state-level ledger (allocated, tendered, installed, operational)
  S48_summary.json                every measurement, its source, and the 2W/3W utilisation anomaly tests
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from evinfra.prediction import common as C
from evinfra.prediction import ingest, supply

OUT = C.ROOT / "data" / "processed"

# ---- transcribed measurements (source, page) ------------------------------------------------------------------
BESCOM_FY24 = {  # S47 KERC Tariff Order 2025, Appendix 1A, BESCOM reply to objection 45 (p. 322)
    "LT-6(c)": {"installations": 645, "sales_mu": 9.04, "revenue_cr": 5.35, "stated_arr_rs_per_unit": 5.92},
    "LT-6(c) under HT": {"installations": 51, "sales_mu": 34.95, "revenue_cr": 20.63, "stated_arr_rs_per_unit": 5.90},
    "period": "FY2023-24 (Apr 2023 - Mar 2024)",
    "scope": "BESCOM area (8 Census 2011 districts). LT-6(c)/HT tariff covers EV charging stations including battery swapping stations and BMTC/KSRTC/NEKRTC depot charging (tariff schedule), so HT includes depot and fleet charging.",
}
MESCOM_EV_INSTALLATIONS = {"FY24_actual": 61, "FY25_actual": 251, "source": "S47 KERC APR FY2024-25 MESCOM order, replies to preliminary observations (p. 14)"}
AVAILABILITY_EVIDENCE = [  # station-level operating shares; each is a point-in-time operator or app status, not uptime
    {"id": "bescom_app_2025-01", "stations": 310, "operational": 166, "date": "2025-01-14", "geography": "Bengaluru (BESCOM stations)",
     "method": "journalist check of the BESCOM EV Mithra app; several app-'functional' stations found closed on visit", "source": "S50", "karnataka": True},
    {"id": "omc_ka_2026-03", "stations": 2400, "operational": 2039, "date": "2026-03-01", "geography": "Karnataka (IOCL, BPCL, HPCL stations)",
     "method": "Oil Marketing Company self-reported operational count, Rajya Sabha UQ 3910 annexure", "source": "S49", "karnataka": True},
    {"id": "fame2_india_2026-03", "stations": 9332, "operational": 6645, "date": "2026-03-01", "geography": "India (FAME-II sanctioned)",
     "method": "MHI reply, Rajya Sabha UQ 3911", "source": "S49", "karnataka": False},
    {"id": "omc_india_2026-03", "stations": 27737, "operational": 22753, "date": "2026-03-01", "geography": "India (OMC stations)",
     "method": "Rajya Sabha UQ 3910 annexure total", "source": "S49", "karnataka": False},
    {"id": "ieefa_delhi_2024", "stations": None, "operational": None, "share": 0.16, "date": "2024", "geography": "Delhi (sample)",
     "method": "IEEFA 2024 field study cited in S51: ~84% of examined chargers not functional", "source": "S51", "karnataka": False},
]
STATE_LEDGER = [  # Karnataka public charging lifecycle, state level (no site-level registry with status is public)
    {"stage": "allocated (sanctioned)", "count": 1571, "unit": "chargers", "scheme": "PM E-DRIVE", "as_on": "2026-07-22", "source": "S49 LS SQ 227 Table-3"},
    {"stage": "tendered (proposal aggregation, EoI)", "count": None, "unit": "EoI for Cat C/D", "scheme": "PM E-DRIVE", "as_on": "2026-08-21", "source": "S52 BESCOM EoI ENQ03"},
    {"stage": "installed", "count": 0, "unit": "chargers", "scheme": "PM E-DRIVE", "as_on": "2026-07-22", "source": "S49 LS SQ 227 ('no chargers have been installed')"},
    {"stage": "sanctioned and installed", "count": 751, "unit": "stations", "scheme": "FAME-II (OMC)", "as_on": "2025-12-12", "source": "S49 RS UQ 1523"},
    {"stage": "installed", "count": 788, "unit": "stations", "scheme": "FAME-II", "as_on": "2026-07-01", "source": "S49 LS SQ 227 Table-2"},
    {"stage": "installed", "count": 2400, "unit": "stations", "scheme": "OMC (all programmes)", "as_on": "2026-03-01", "source": "S49 RS UQ 3910"},
    {"stage": "decommissioned", "count": 0, "unit": "stations", "scheme": "OMC (all programmes)", "as_on": "2026-03-01", "source": "S49 RS UQ 3910 (Karnataka total = sum of years)"},
    {"stage": "operational (operator-reported)", "count": 2039, "unit": "stations", "scheme": "OMC (all programmes)", "as_on": "2026-03-01", "source": "S49 RS UQ 3910"},
    {"stage": "registered public stations (BHEL dashboard)", "count": 6805, "unit": "stations", "scheme": "all", "as_on": "2026-03-31", "source": "S49 LS SQ 227 part (e)"},
    {"stage": "listed (BEE)", "count": 8246, "unit": "charger rows", "scheme": "all", "as_on": "2025-10-26", "source": "S15/S18 BEE list"},
    {"stage": "EV-tariff connections (BESCOM)", "count": 696, "unit": "installations (645 LT + 51 HT)", "scheme": "all", "as_on": "FY2023-24", "source": "S47 KERC TO 2025 p. 322"},
    {"stage": "EV-tariff connections (MESCOM)", "count": 251, "unit": "installations", "scheme": "all", "as_on": "FY2024-25", "source": "S47 KERC APR MESCOM"},
]
TATA_POWER = {"sessions": 3_022_000, "energy_mu": 259.64, "public_semi_public_fleet_points": 5800, "bus_points": 1200, "period": "not stated (FY26 integrated report)",
              "source": "S53", "note": "company-wide India; a utilisation cannot be derived without the charger kW mix and the period"}
STANDARD_KW = {  # S33 Annexure I (p. 14) and S34 Table 1: power ranges per connector standard (kW)
    "LEV AC": (0, 7), "LEV DC": (0, 12), "Bharat AC-001": (3, 10), "Type-II AC": (3.3, 22), "Bharat DC-001": (10, 15), "CCS": (25, 250), "CHAdeMO": (25, 62.5)}
DESK_LABELS = {  # pairs read by hand (names, operators, addresses; not field-verified), key = record|BEE site
    **{k: "same" for k in ("309015|KA-BEE-S05756", "308661|KA-BEE-S01537", "308921|KA-BEE-S01525", "309317|KA-BEE-S01515", "309069|KA-BEE-S05948",
                           "308984|KA-BEE-S05813", "309340|KA-BEE-S01517", "309097|KA-BEE-S01532", "308998|KA-BEE-S06053", "309024|KA-BEE-S05849",
                           "309158|KA-BEE-S01541", "308782|KA-BEE-S01596", "308917|KA-BEE-S01524", "308994|KA-BEE-S01521", "309228|KA-BEE-S06049",
                           "KA-OSM-W1334165085|KA-BEE-S01515", "309016|KA-BEE-S05248", "308964|KA-BEE-S01529", "309337|KA-BEE-S01519",
                           "309186|KA-BEE-S01540", "KA-OSM-W1353053241|KA-BEE-S01540", "308661|KA-BEE-S01513")},
    **{k: "different" for k in ("308806|KA-BEE-S01459", "308722|KA-BEE-S00009", "308644|KA-BEE-S00038", "308925|KA-BEE-S00011", "309330|KA-BEE-S00044",
                                "308762|KA-BEE-S00011", "308760|KA-BEE-S00011", "103607|KA-BEE-S01396", "309300|KA-BEE-S00032", "103611|KA-BEE-S01482",
                                "481506|KA-BEE-S00944", "309336|KA-BEE-S00059", "309337|KA-BEE-S00059", "309277|KA-BEE-S01453", "309277|KA-BEE-S01442",
                                "309277|KA-BEE-S05823", "308814|KA-BEE-S00002", "308802|KA-BEE-S01383", "309336|KA-BEE-S01519",
                                "KA-OSM-N12100028686|KA-BEE-S01622", "309014|KA-BEE-S05839", "309330|KA-BEE-S01530", "309301|KA-BEE-S01141",
                                "308903|KA-BEE-S00513", "308882|KA-BEE-S05770")},
}
# operator evidence lives in the engine (supply.py) so the matcher and this builder share one definition
BRANDS, AGGREGATORS, OMC = supply.BRANDS, supply.AGGREGATORS, supply.OMC
brands, label_pair = supply.brands, supply.label_pair
RADII = (10, 25, 50, 75, 100, 150, 200, 300)
BESCOM_DISTRICT_NAMES = ("bangalore", "bangalore rural", "ramanagara", "kolar", "chikkaballapura", "tumkur", "chitradurga", "davanagere")


def haversine_m(a, b, c, d) -> float:
    p = math.radians
    x = math.sin((p(c) - p(a)) / 2) ** 2 + math.cos(p(a)) * math.cos(p(c)) * math.sin((p(d) - p(b)) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(x))


def to_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def build() -> dict[str, bytes]:
    cfg = C.load_config()
    inp = ingest.Inputs(cfg, C.ROOT)
    rows_by_site = defaultdict(list)
    for r in inp.s18:
        rows_by_site[r["site_id"]].append(r)

    # ---------------- P1 ratings: BEE values vs standard ranges and vs OCM kW at linked sites
    by_type = defaultdict(Counter)
    for r in inp.s18:
        by_type[r["charger_type"]][r["charger_rating_value"] or ""] += 1
    rating_rows = []
    for t, c in sorted(by_type.items(), key=lambda x: -sum(x[1].values())):
        std = next((v for k, v in STANDARD_KW.items() if t.upper().startswith(k.upper()) or (k == "CCS" and t.startswith("CCS")) or
                    (k == "LEV AC" and "LEV AC" in t) or (k == "LEV DC" and "LEV DC" in t) or (k == "CHAdeMO" and t.lower().startswith("chademo"))), None)
        n = sum(c.values())
        within = sum(v for val, v in c.items() if val and std and std[0] <= float(val) <= std[1])
        rating_rows.append({"charger_type": t, "engine_class": supply.bee_class(t, cfg), "rows": n,
                            "values": " ".join(f"{k or 'blank'}:{v}" for k, v in c.most_common()),
                            "standard_range_kw": f"{std[0]}-{std[1]}" if std else "", "rows_within_standard_range": within if std else "",
                            "share_within": round(within / n, 4) if std else ""})
    sites, stats = supply.build_sites(inp)
    ocm = {r["record_id"]: r for r in inp.ocm}
    agree = Counter()
    for s in sites:
        if "BEE" not in s["sources"] or not s["lineage"]["OCM"]:
            continue
        rec = ocm[s["lineage"]["OCM"][0]]
        okw = defaultdict(set)
        for cn in rec["attributes"]["connectors"]:
            try:
                v = float(cn.get("power_kw_as_reported") or 0)
            except ValueError:
                continue
            if v > 0:
                okw[supply.OCM_TYPE_CLASS.get(cn["type"], "unknown")].add(v)
        bkw = defaultdict(set)
        for sid in s["lineage"]["BEE"]:
            for r in rows_by_site[sid]:
                v = float(r["charger_rating_value"] or 0)
                if v > 0:
                    bkw[supply.bee_class(r["charger_type"], cfg)].add(v)
        for cls in set(okw) & set(bkw):
            ok = any(abs(x - y) / y <= 0.10 for x in okw[cls] for y in bkw[cls])
            agree[(cls, "agree" if ok else "differ")] += 1
    rating_agreement = {cls: {"site_class_pairs": agree[(cls, "agree")] + agree[(cls, "differ")], "agree_within_10pct": agree[(cls, "agree")],
                              "share": round(agree[(cls, "agree")] / (agree[(cls, "agree")] + agree[(cls, "differ")]), 4)}
                        for cls in sorted({k for k, _ in agree})}

    # ---------------- P6 matching: candidate pairs within 500 m, labels, radius evaluation
    bee_pts = [(s["site_id"], float(s["latitude"]), float(s["longitude"])) for s in inp.s19]
    others = [("OCM", r["record_id"], float(r["coordinates"]["latitude"]), float(r["coordinates"]["longitude"]),
               r["attributes"].get("operator") or "", r["attributes"].get("name") or "", r["geography"].get("address") or "") for r in inp.ocm]
    others += [("OSM", r["inventory_id"], float(r["latitude"]), float(r["longitude"]), r.get("operator") or "", r.get("name") or "", "") for r in inp.s11]
    pairs = []
    for kind, rid, la, lo, op, name, addr in others:
        for sid, a, b in bee_pts:
            if abs(a - la) > 0.005 or abs(b - lo) > 0.006:
                continue
            d = haversine_m(a, b, la, lo)
            if d > 500:
                continue
            cpos = {r["cpo_name"] for r in rows_by_site[sid] if r["cpo_name"]}
            bb = set().union(*(brands(c) for c in cpos)) if cpos else set()
            auto = label_pair(bb, cpos, brands(op) | brands(name), name)
            key = f"{rid}|{sid}"
            pairs.append({"source": kind, "record": rid, "bee_site": sid, "distance_m": round(d, 1), "bee_cpo": "; ".join(sorted(cpos)),
                          "bee_location": rows_by_site[sid][0]["location"][:120], "other_operator": op, "other_name": name[:80],
                          "other_address": addr[:120], "auto_label": auto, "desk_label": DESK_LABELS.get(key, ""),
                          "label": DESK_LABELS.get(key, auto)})
    missing = set(DESK_LABELS) - {f"{p['record']}|{p['bee_site']}" for p in pairs}
    if missing:
        raise C.EngineError(f"desk-labelled pairs not found among candidates: {sorted(missing)[:3]}")
    lab = {(p["record"], p["bee_site"]): p["label"] for p in pairs}
    true_by_record = defaultdict(set)
    for p in pairs:
        if p["label"] == "same":
            true_by_record[p["record"]].add(p["bee_site"])
    eval_rows = []
    bee_xy = [(a, b) for _, a, b in bee_pts]
    for kind in ("OCM", "OSM"):
        pts = [(la, lo) for k, _, la, lo, *_ in others if k == kind]
        ids = [rid for k, rid, *_ in others if k == kind]
        for r in RADII:
            links = supply._mutual_links(bee_xy, pts, r / 1000)
            tp = fp = unk = 0
            for j, (i, _) in links.items():
                lbl = lab.get((ids[j], bee_pts[i][0]), "unclear")
                tp += lbl == "same"
                fp += lbl == "different"
                unk += lbl == "unclear"
            recs_true = [rid for rid in ids if true_by_record.get(rid)]
            found = sum(1 for j, (i, _) in links.items() if bee_pts[i][0] in true_by_record.get(ids[j], set()))
            eval_rows.append({"source": kind, "radius_m": r, "links": len(links), "links_labelled_same": tp, "links_labelled_different": fp,
                              "links_unclear": unk, "precision_on_labelled": round(tp / (tp + fp), 4) if tp + fp else "",
                              "records_with_a_true_match": len(recs_true), "true_matches_recovered": found,
                              "recall": round(found / len(recs_true), 4) if recs_true else ""})
    # choose the radius with the highest F1 on OCM (the larger labelled set); ties go to the smaller radius
    for e in eval_rows:
        p_, r_ = e["precision_on_labelled"], e["recall"]
        e["f1"] = round(2 * p_ * r_ / (p_ + r_), 4) if p_ != "" and r_ != "" and p_ + r_ else ""
    ocm_rows = [e for e in eval_rows if e["source"] == "OCM" and e["f1"] != ""]
    chosen = max(ocm_rows, key=lambda e: (e["f1"], -e["radius_m"]))

    # ---------------- P7 lifecycle per site
    life_rows = []
    for s in sites:
        st, cls = s.get("ocm_reported_status"), supply.lifecycle(s)
        ev = {"reported not operational (crowd)": "OCM status", "reported temporarily unavailable (crowd)": "OCM status",
              "listed, restricted access": "OCM usage type / OSM access tag"}.get(
            cls, "+".join(s["sources"]) + (" (OCM status 'Operational' is a crowd default: 338 of 386 records share 2025 status dates)" if st == "Operational" else ""))
        life_rows.append({"site_id": s["site_id"], "sources": "+".join(s["sources"]), "grade": s["grade"], "lifecycle": cls, "evidence": ev,
                          "ocm_reported_status": st or "", "cpo": "; ".join(s["cpo"])[:80]})

    # ---------------- P3 utilisation: BESCOM metered EV-category energy vs BEE-rated kW in BESCOM districts
    s09 = {r["census_2011_district_code"]: r["census_2011_name"] for r in C.read_csv(C.input_path(cfg, "S09")) if r["census_2011_district_code"]}
    bescom_codes = {c for c, n in s09.items() if n.lower() in BESCOM_DISTRICT_NAMES}
    kw_all = sum(float(r["charger_rating_value"] or 0) for r in inp.s18 if r["coordinate_status"] == "valid" and r["census_2011_district_code_by_point"] in bescom_codes)
    rows_bescom = sum(1 for r in inp.s18 if r["coordinate_status"] == "valid" and r["census_2011_district_code_by_point"] in bescom_codes)
    for k in ("LT-6(c)", "LT-6(c) under HT"):
        v = BESCOM_FY24[k]
        if abs(v["revenue_cr"] / v["sales_mu"] * 10 - v["stated_arr_rs_per_unit"]) > 0.01:
            raise C.EngineError(f"BESCOM FY24 {k}: revenue / sales does not reproduce the stated rate")
    lt, ht = BESCOM_FY24["LT-6(c)"]["sales_mu"], BESCOM_FY24["LT-6(c) under HT"]["sales_mu"]
    utilisation = {
        "bescom_fy24": BESCOM_FY24,
        "bee_rows_in_bescom_districts": rows_bescom, "bee_rated_value_sum_in_bescom_districts": round(kw_all, 1),
        "lt_kwh_per_day": round(lt * 1e6 / 365), "lt_plus_ht_kwh_per_day": round((lt + ht) * 1e6 / 365),
        "lt_kwh_per_installation_per_day": round(lt * 1e6 / 365 / BESCOM_FY24["LT-6(c)"]["installations"], 1),
        "implied_utilisation_24h": {"lt_only": round(lt * 1e6 / (kw_all * 8760), 4), "lt_plus_ht": round((lt + ht) * 1e6 / (kw_all * 8760), 4)},
        "formula": "metered EV-category kWh in the year / (sum of BEE-listed rated kW in BESCOM's 8 districts x 8,760 h); station-level, 24-hour basis",
        "caveats": ["BEE list is Oct 2025, later than FY24, so the denominator holds chargers installed after FY24 (understates utilisation)",
                    "LT-6(c) counts only chargers on an EV tariff connection; chargers on a host's commercial connection (e.g. at shops, offices) are not metered here",
                    "HT includes depot and fleet charging (overstates public use)", "BEE ratings are treated as kW (see rating_validation)"],
        "mescom_ev_installations": MESCOM_EV_INSTALLATIONS, "tata_power_company_wide": TATA_POWER,
    }

    # ---------------- P4 availability evidence
    ka = [a for a in AVAILABILITY_EVIDENCE if a["karnataka"]]
    for a in AVAILABILITY_EVIDENCE:
        if a.get("stations"):
            a["share"] = round(a["operational"] / a["stations"], 4)
    pooled = sum(a["operational"] for a in ka) / sum(a["stations"] for a in ka)
    availability = {"records": AVAILABILITY_EVIDENCE, "karnataka_low": min(a["share"] for a in ka), "karnataka_high": max(a["share"] for a in ka),
                    "karnataka_pooled": round(pooled, 4),
                    "definition": "share of listed stations reported operational at a point in time (operator or app status); not time-weighted uptime and not connector-level",
                    "ocm_status_counts": dict(Counter(r["attributes"].get("reported_status") for r in inp.ocm)),
                    "ocm_status_update_years": dict(Counter((r["provenance"].get("date_last_status_update") or "")[:4] for r in inp.ocm))}

    # ---------------- P2 hours: advertised opening hours
    osm = json.loads((C.ROOT / "data/processed/S23_osm_ka_charging_stations.geojson").read_text(encoding="utf-8"))["features"]
    hours = {"osm_stations": len(osm), "osm_with_opening_hours": sum(1 for f in osm if f["properties"].get("opening_hours")),
             "osm_opening_hours_values": dict(Counter(f["properties"]["opening_hours"] for f in osm if f["properties"].get("opening_hours"))),
             "bee_fields": "none (S15 BEE list has no hours)", "ocm_fields": "none in the held export",
             "note": "no Karnataka source gives operating hours or connector uptime for more than one station"}

    # ---------------- P5 confidence dimensions: observable evidence rates
    grades = Counter(s["grade"] for s in sites)
    conf = {"grades": dict(grades),
            "bee_sites_corroborated_by_ocm_or_osm": sum(1 for s in sites if "BEE" in s["sources"] and len(s["sources"]) > 1),
            "bee_sites": sum(1 for s in sites if "BEE" in s["sources"]),
            "bee_rows_district_disagree": sum(1 for r in inp.s18 if r.get("district_check") == "disagree"),
            "bee_rows_coordinate_status": dict(Counter(r["coordinate_status"] for r in inp.s18)),
            "bee_rows_in_exact_duplicate_groups": sum(1 for r in inp.s18 if int(r.get("exact_duplicate_group_size") or 1) > 1),
            "record_date_bee": cfg["supply"]["confidence"]["freshness"]["bee_record_date"],
            "access_classes": dict(Counter(s["access"] for s in sites)),
            "note": "Evidence rates, not probabilities: no ground-truth field sample exists to calibrate scores for existence, working status or location."}

    # ---------------- anomaly tests (2W/3W demand vs listed LEV capacity)
    lev_rows = [r for r in inp.s18 if r["coordinate_status"] == "valid" and supply.bee_class(r["charger_type"], cfg) == "lev"]
    lev_kw = sum(float(r["charger_rating_value"] or 0) for r in lev_rows)
    anomaly = {"lev_rows": len(lev_rows), "lev_rated_kw_sum": round(lev_kw, 1),
               "lev_nameplate_kwh_per_day_24h": round(lev_kw * 24),
               "lev_rows_by_cpo_top": dict(Counter(r["cpo_name"] for r in lev_rows).most_common(6)),
               "standard_max_kw_lev_dc": 12, "lev_nameplate_if_all_at_12kw_kwh_per_day": round(len(lev_rows) * 12 * 24)}
    summary = {"dataset_id": "S48", "title": "Karnataka supply evidence (derived)",
               "rating_agreement_bee_vs_ocm": rating_agreement, "matching": {"chosen": chosen, "rule": "highest F1 (precision on labelled links x recall of records with a labelled true match) on OCM; ties to the smaller radius. Precision is capped near 0.73-0.78 at every radius by co-located operators, which distance cannot separate",
                                                                              "desk_labels": len(DESK_LABELS), "pairs": len(pairs), "labels": dict(Counter(p["label"] for p in pairs))},
               "hours": hours, "utilisation": utilisation, "availability": availability, "confidence_evidence": conf,
               "lifecycle_counts": dict(Counter(r["lifecycle"] for r in life_rows)), "state_ledger": STATE_LEDGER, "lev_anomaly_inputs": anomaly,
               "supply_stats": stats}
    return {"S48_rating_validation.csv": to_csv(rating_rows), "S48_match_pairs.csv": to_csv(sorted(pairs, key=lambda p: (p["record"], p["distance_m"]))),
            "S48_match_validation.csv": to_csv(eval_rows), "S48_site_lifecycle.csv": to_csv(life_rows),
            "S48_state_lifecycle.csv": to_csv(STATE_LEDGER),
            "S48_summary.json": (json.dumps(summary, indent=2, ensure_ascii=False, default=str) + "\n").encode("utf-8")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    bad = 0
    for name, data in build().items():
        path = OUT / name
        same = path.exists() and path.read_bytes() == data
        if args.check:
            print(("unchanged " if same else "DIFFERS   ") + name)
            bad += not same
        elif path.exists() and not same:
            print(f"{name} exists with different content; not overwritten")
            bad += 1
        elif not same:
            path.write_bytes(data)
            print("created   " + name)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
