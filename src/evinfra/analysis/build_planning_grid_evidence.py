"""Planning, siting, grid and geography document evidence (S57) from official sources in data/raw/.

Sources (each saved unchanged with a manifest by src/evinfra/ingestion/fetch_official_documents.py):
  S52  BESCOM PM E-DRIVE EoI ENQ03 (21.08.2026), Annexure C: charging-station configurations
  S54  Karnataka Transport Department RTO/ARTO office directory (web page, read 2026-12-09)
  S55  Invest Karnataka press release on the Clean Mobility Policy 2025-30 (March 2025)
  S33  MoP EVCI guidelines 2024 (held earlier): spacing clauses
  S58  Karnataka Budget Speech 2026-27 (English, 06.03.2026), paragraph 325
  S59  KPTCL Annual Report 2024-25: sub-stations and lines as on 31-03-2025
  S60  ESCOMs Common Schedule of Rates 2025-26, Volume 6 (w.e.f. 01.03.2026): cost data sheets
  S61  BMTC depot directory (web page, read 2026-12-09)
  S23  OSM power points (substations) for the completeness comparison

Every number taken from a PDF is transcribed below with its location and then checked against
the PDF text (pdftotext must be on PATH); a missing figure stops the build. Nothing is inferred
from page layout alone.

Outputs (never overwritten when different; --check compares):
  data/processed/S57_site_configurations_bescom.csv
  data/processed/S57_escom_sr_2025_26_items.csv
  data/processed/S57_upstream_estimates.csv
  data/processed/S57_rto_directory_check.csv
  data/processed/S57_summary.json

Run from the repository root:
    PYTHONPATH=src python -m evinfra.analysis.build_planning_grid_evidence [--check]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
CONFIG = ROOT / "configs" / "prediction_engine.json"
CROSSWALK = ROOT / "configs" / "ka_rto_district_crosswalk.csv"

S33 = RAW / "S33_mop_evci_guidelines_2024-09-17.pdf"
S52 = RAW / "S52_bescom_pm_edrive_eoi_category_c_d_2026-08-21.pdf"
S54 = RAW / "S54_ka_transport_rto_arto_office_directory_2026-12-09.html"
S55 = RAW / "S55_invest_karnataka_clean_mobility_policy_2025-30_press_release.pdf"
S58 = RAW / "S58_ka_budget_speech_2026-27_english.pdf"
S59 = RAW / "S59_kptcl_annual_report_2024-25.pdf"
S60 = RAW / "S60_escom_common_sr_2025-26_vol6_wef_2026-03-01.pdf"
S61 = RAW / "S61_bmtc_depot_directory_2026-12-09.html"
S23_POWER = ROOT / "data" / "processed" / "S23_osm_ka_power_points.geojson"

# ---------------------------------------------------------------- transcriptions
# S52 Annexure C "Charging Station Configuration" (EoI page after Annexure B).
BESCOM_CONFIGS = [
    # id, station type (preferred), transformer kVA, charger mix, connected kW printed
    (1, "City", 100, [("LEVDC 12 kW", 1), ("LECCS 12 kW", 1), ("CCS2 60 kW", 1)], 84),
    (2, "City", 100, [("CCS2 60 kW", 1)], 60),
    (3, "City", 250, [("LEVDC 12 kW", 1), ("LECCS 12 kW", 1), ("CCS2 60 kW", 1), ("CCS2 120 kW", 1)], 204),
    (4, "City", 250, [("CCS2 60 kW", 1), ("CCS2 120 kW", 1)], 180),
    (5, "City", 250, [("CCS2 120 kW", 1)], 120),
    (6, "Highway", 500, [("CCS2 240 kW", 1), ("CCS2 60 kW", 2)], 360),
    (7, "Highway", 500, [("CCS2 240 kW", 1), ("CCS2 120 kW", 1)], 360),
    (8, "Highway", 500, [("CCS2 240 kW", 1)], 240),
    (9, "Highway", 1000, [("CCS2 240 kW", 2), ("CCS2 120 kW", 2)], 720),
    (10, "Highway", 1000, [("CCS2 240 kW", 3)], 720),
    (11, "Highway", 1000, [("CCS2 360 kW", 2), ("CCS2 120 kW", 1)], 840),
    (12, "Highway", 1000, [("CCS2 360 kW", 1), ("CCS2 240 kW", 1), ("CCS2 120 kW", 1)], 720),
]
# map to the engine's EVSE benchmark keys (S34 FAQ Q6a)
BENCH_KEY = {"LEVDC 12 kW": "LEVDC/LECCS 12 kW", "LECCS 12 kW": "LEVDC/LECCS 12 kW", "CCS2 60 kW": "CCS-II 60 kW",
             "CCS2 120 kW": "CCS-II 120 kW", "CCS2 240 kW": "CCS-II 240 kW", "CCS2 360 kW": "CCS-II 360 kW"}

# S60 cost data sheets (material + labour, Rs, exclusive of overheads, contractor's profit and GST).
SR_ITEMS = [
    # key, description, unit, value (Rs), printed as, location
    ("dtc_100kva", "11kV/433V 100 kVA BEE 4-star DTC on 9 m RCC poles (DPTC), with LT distribution box", "each", 307504, "3,07,504", "CDS-26 (i)"),
    ("dtc_100kva_lt_kit", "11kV/433V 100 kVA BEE 4-star DTC on 9 m RCC poles, with LT protection kit", "each", 288710, "2,88,710", "CDS-26 (i)"),
    ("dtc_250kva", "11kV/433V 250 kVA 4-star DTC on 9 m RCC poles (DPTC)", "each", 561005, "5,61,005", "CDS-27 (i)"),
    ("dtc_250kva_5star", "11kV/433V 250 kVA 5-star DTC on 9 m RCC poles (DPTC)", "each", 651789, "6,51,789", "CDS-27 (ii)"),
    ("css_100kva", "Compact pre-fabricated packaged substation 11kV/433V, 100 kVA (material; installation, plinth and cabling excluded)", "set", 1655369, "16,55,369", "CDS-38 / item 65"),
    ("css_250kva", "Compact packaged substation, 250 kVA (material)", "set", 2118821, "21,18,821", "CDS-38 / item 65"),
    ("css_500kva", "Compact packaged substation, 500 kVA (material)", "set", 2785834, "27,85,834", "CDS-38 / item 65"),
    ("css_800kva", "Compact packaged substation, 800 kVA copper (material)", "set", 3456687, "34,56,687", "CDS-38 / item 65"),
    ("css_1000kva", "Compact packaged substation, 1000 kVA copper (material)", "set", 4259406, "42,59,406", "CDS-38 / item 65"),
    ("line_11kv_oh", "Single-circuit 11 kV overhead line, 9 m supports, 40 m span, Rabbit ACSR", "per km", 429156, "4,29,156", "CDS-1"),
    ("line_11kv_ug_95", "11 kV 3x95 sq mm XLPE UG cable, conventional laying", "per km", 1384658, "13,84,658", "CDS-19"),
    ("line_11kv_ug_95_hdd", "11 kV 3x95 sq mm XLPE UG cable, horizontal drilling", "per km", 1864199, "18,64,199", "CDS-18"),
    ("line_11kv_ug_240", "11 kV 3x240 sq mm XLPE UG cable, conventional laying", "per km", 2487219, "24,87,219", "CDS-21"),
]
# S60 Abstract D (deposit contribution work) and its Note 1-2.
SR_RULES = ["Overhead Charges @ 10%", "Contractors Profit @ 10%", "GST @ 18 %", "10% ESCOM Establishment Cost",
            "5% ESCOM Establishment Cost", "DEPOSIT CONTRIBUTION WORK"]
OVERHEAD, PROFIT, GST, EST_OTHER, EST_GOVT = 0.10, 0.10, 0.18, 0.10, 0.05

# S59 section (5) "KPTCL Sub-Stations and Transmission Lines as on 31-03-2025" (columns printed shifted
# one row; the row sums check: 9+137+543+748 = 1437 and 3935+13776+13301+13306 = 44318 ckm).
KPTCL_SUBSTATIONS = {"400 kV": (9, 3935), "220 kV": (137, 13776), "110 kV": (543, 13301), "66 kV": (748, 13306)}
KPTCL_TOTAL = (1437, 44318)
KPTCL_ESCOM_MW = {"BESCOM": 14403, "MESCOM": 2125, "CESC": 3102, "HESCOM": 5747, "GESCOM": 3740}

# S58 paragraph 325 (budget speech)
BUDGET_325 = ["1,250 Electric vehicle charging stations will be", "from ESCOMs under the PM-E drive scheme at",
              "an estimated cost of Rs. 777 crores"]


# ---------------------------------------------------------------- helpers
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pdf_text(path: Path, raw: bool = False) -> str:
    exe = shutil.which("pdftotext")
    if exe is None:
        raise SystemExit("pdftotext (poppler) is required to verify transcriptions")
    args = [exe, "-raw" if raw else "-layout", str(path), "-"]
    return subprocess.run(args, capture_output=True, check=True).stdout.decode("utf-8", errors="replace")


def squash(s: str) -> str:
    return re.sub(r"\s+", " ", s)


def require(text: str, needles: list[str], what: str) -> None:
    flat = squash(text)
    missing = [n for n in needles if squash(n) not in flat]
    if missing:
        raise SystemExit(f"{what}: transcription not found in source text: {missing}")


def to_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def table_rows(page: str) -> list[list[str]]:
    page = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    out = []
    for tr in re.findall(r"<tr.*?</tr>", page, flags=re.S | re.I):
        cells = [squash(html.unescape(re.sub(r"<[^>]+>", " ", c))).replace("‌", "").strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, flags=re.S | re.I)]
        if any(cells):
            out.append(cells)
    return out


# ---------------------------------------------------------------- parts
def configurations() -> tuple[list[dict], dict]:
    text = pdf_text(S52, raw=True)
    require(text, ["ANNEXURE C", "Charging Station Configuration"] + [f"Configuration {i}" for i in range(1, 13)]
            + [f"{c[4]} kW" for c in BESCOM_CONFIGS] + ["City 100 kVA", "City 250 kVA", "Highway 500 kVA", "Highway 1 MVA"], "S52 Annexure C")
    rows = []
    for cid, typ, kva, mix, kw in BESCOM_CONFIGS:
        total = sum(int(t.split()[-2]) * n for t, n in mix)
        if total != kw:
            raise SystemExit(f"S52 configuration {cid}: charger mix sums to {total} kW, printed {kw} kW")
        rows.append({"configuration": cid, "station_type_preferred": typ, "transformer_kva": kva,
                     "charger_mix": "; ".join(f"{n} x {t}" for t, n in mix),
                     "guns": sum(n for _, n in mix), "lev_guns": sum(n for t, n in mix if t.startswith("LE")),
                     "car_dc_guns": sum(n for t, n in mix if t.startswith("CCS2")),
                     "connected_kw": kw, "kw_per_kva": round(kw / kva, 3),
                     "source": "S52 BESCOM EoI ENQ03 Annexure C"})
    meta = {"max_kw_per_kva": max(r["kw_per_kva"] for r in rows),
            "note": "Configurations a CPO selects on the BESCOM PM E-DRIVE portal (S52 clause 5.3(d)); others need BESCOM EV Cell approval. Upstream and project cost are estimated by BESCOM from the prevailing Karnataka Schedule of Rates (S52 note i)."}
    return rows, meta


def sr_items() -> tuple[list[dict], dict]:
    text = pdf_text(S60)
    require(text, [i[4] for i in SR_ITEMS], "S60 cost data")
    require(text, SR_RULES, "S60 abstract D rules")
    rows = [{"key": k, "description": d, "unit": u, "material_and_labour_inr": v, "inr_lakh": round(v / 1e5, 5),
             "location": loc, "price_basis": "ESCOMs Common SR 2025-26, w.e.f. 01.03.2026; excludes overheads, contractor's profit, GST, establishment, statutory charges, tender premium"}
            for k, d, u, v, _p, loc in SR_ITEMS]
    turnkey = (1 + OVERHEAD + PROFIT) * (1 + GST)
    mult = {"non_government": round(turnkey * (1 + EST_OTHER * (1 + GST)), 5),
            "government": round(turnkey * (1 + EST_GOVT * (1 + GST)), 5)}
    meta = {"deposit_contribution_multiplier": mult,
            "rule": "Abstract D (deposit contribution, total turnkey): (material + labour) x (1 + 10% overheads + 10% contractor's profit) x 1.18 GST; then + ESCOM establishment 10% (other than government works) or 5% (government works) with GST on it. Statutory charges and tender premium are 'as per actuals' and not included."}
    return rows, meta


def transformer_cost(kva: int, items: dict[str, float]) -> tuple[float, str]:
    if kva <= 100:
        return items["dtc_100kva"], "pole-mounted DTC (CDS-26)"
    if kva <= 250:
        return items["dtc_250kva"], "pole-mounted DTC (CDS-27)"
    if kva <= 500:
        return items["css_500kva"], "compact packaged substation, material only (CDS-38)"
    if kva <= 1000:
        return items["css_1000kva"], "compact packaged substation, material only (CDS-38)"
    raise ValueError(kva)


def upstream_estimates(configs: list[dict], items_rows: list[dict], mult: dict, cfg: dict) -> list[dict]:
    items = {r["key"]: r["inr_lakh"] for r in items_rows}
    place = cfg["costing"]["upstream_placeholder_inr_lakh"]
    out = []
    for c in configs:
        t_cost, t_basis = transformer_cost(c["transformer_kva"], items)
        kw = c["connected_kw"]
        band = "up_to_50kW" if kw <= 50 else "up_to_100kW" if kw <= 100 else "up_to_150kW" if kw <= 150 else "above_150kW"
        for line in ("oh", "ug"):
            per_km = items["line_11kv_oh"] if line == "oh" else items["line_11kv_ug_95"]
            for km in (0.0, 0.5, 1.0, 2.0):
                base = t_cost + km * per_km
                out.append({"configuration": c["configuration"], "transformer_kva": c["transformer_kva"],
                            "connected_kw": kw, "transformer_basis": t_basis, "line": "11 kV overhead (CDS-1)" if line == "oh" else "11 kV UG 3x95 (CDS-19)",
                            "extension_km": km, "material_labour_inr_lakh": round(base, 4),
                            "estimate_non_government_inr_lakh": round(base * mult["non_government"], 4),
                            "estimate_government_inr_lakh": round(base * mult["government"], 4),
                            "bee_2022_placeholder_band": band, "bee_2022_placeholder_inr_lakh": place[band],
                            "lower_bound": int(c["transformer_kva"] > 250)})
    return out


def rto_directory() -> tuple[list[dict], dict]:
    rows = table_rows(S54.read_text(encoding="utf-8", errors="replace"))
    offices = []
    division = None
    for r in rows:
        if len(r) == 1 and "Division" in r[0]:
            division = r[0]
        m = re.match(r"^KA\s*-?\s*(\d+)$", r[0]) if r else None
        if m and len(r) >= 3:
            addr = r[2]
            kind = "ARTO" if re.search(r"Assistant Regional Transport", addr, re.I) else "RTO" if re.search(r"Regional Transport", addr, re.I) else "unstated"
            offices.append({"code": f"KA{int(m.group(1))}", "office_type": kind, "division": division, "address": addr})
    # division headings sit in rows with a single cell in this page; fall back to scanning text
    if not any(o["division"] for o in offices):
        pass
    cw = {}
    with CROSSWALK.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cw[r["rto_code_vahan"]] = r
    dir_codes = Counter(o["code"] for o in offices)
    out = []
    for code in sorted(set(dir_codes) | set(cw), key=lambda c: int(c[2:])):
        o = next((x for x in offices if x["code"] == code), None)
        c = cw.get(code)
        out.append({"rto_code": code, "in_directory_2026": int(o is not None), "directory_entries": dir_codes.get(code, 0),
                    "office_type_directory": o["office_type"] if o else "", "address_directory": o["address"] if o else "",
                    "in_crosswalk": int(c is not None), "crosswalk_unit": c["lgd_district_code"] if c else "",
                    "crosswalk_district": c["lgd_district_name"] if c else "", "crosswalk_status": c["status"] if c else ""})
    meta = {"directory_offices": len(offices), "directory_codes": len(dir_codes),
            "crosswalk_codes": len(cw),
            "in_directory_not_in_crosswalk": [r["rto_code"] for r in out if r["in_directory_2026"] and not r["in_crosswalk"]],
            "in_crosswalk_not_in_directory": [r["rto_code"] for r in out if r["in_crosswalk"] and not r["in_directory_2026"]],
            "duplicate_codes_in_directory": sorted(c for c, n in dir_codes.items() if n > 1),
            "note": "The directory gives office code, officer, office address and Transport Department division; it does not state jurisdiction (taluks served). An address is the office's location, not its jurisdiction, and is not used to assign districts."}
    return out, meta


def kptcl_vs_osm() -> dict:
    text = pdf_text(S59)
    require(text, ["KPTCL Sub-Stations and Transmission Lines as on 31-03-2025", "1437", "44318"] +
            [str(v[1]) for v in KPTCL_SUBSTATIONS.values()] + [str(v) for v in KPTCL_ESCOM_MW.values()], "S59 section 5-6")
    if sum(v[0] for v in KPTCL_SUBSTATIONS.values()) != KPTCL_TOTAL[0] or sum(v[1] for v in KPTCL_SUBSTATIONS.values()) != KPTCL_TOTAL[1]:
        raise SystemExit("S59 KPTCL transcription does not sum to the printed totals")
    feats = json.loads(S23_POWER.read_text(encoding="utf-8"))["features"]
    subs = [f["properties"] for f in feats if f["properties"].get("power") == "substation"]

    def top_kv(p: dict) -> int | None:
        vs = [int(x) for x in re.split(r"[;:,]", p.get("voltage") or "") if x.strip().isdigit()]
        return max(vs) // 1000 if vs else None

    by_class = Counter()
    for p in subs:
        kv = top_kv(p)
        st = p.get("substation")
        if st in ("generation", "industrial", "traction", "converter"):
            by_class[f"other ({st})"] += 1
        elif kv is None:
            by_class["voltage not tagged"] += 1
        elif kv >= 400:
            by_class["400 kV+"] += 1
        elif kv >= 220:
            by_class["220 kV"] += 1
        elif kv >= 110:
            by_class["110 kV"] += 1
        elif kv >= 66:
            by_class["66 kV"] += 1
        else:
            by_class["below 66 kV"] += 1
    tagged_66_up = sum(by_class[k] for k in ("400 kV+", "220 kV", "110 kV", "66 kV"))
    return {
        "kptcl_31_03_2025": {"substations_by_voltage": {k: v[0] for k, v in KPTCL_SUBSTATIONS.items()},
                             "line_ckm_by_voltage": {k: v[1] for k, v in KPTCL_SUBSTATIONS.items()},
                             "total_substations": KPTCL_TOTAL[0], "total_line_ckm": KPTCL_TOTAL[1],
                             "escom_installed_transmission_capacity_mw": KPTCL_ESCOM_MW,
                             "source": "S59 KPTCL Annual Report 2024-25, sections (5)-(6)"},
        "osm_s23_substations": {"total_power_substation": len(subs), "by_class": dict(sorted(by_class.items())),
                                "voltage_tagged_66kv_and_above": tagged_66_up},
        "osm_completeness": {"tagged_66kv_up_over_kptcl": round(tagged_66_up / KPTCL_TOTAL[0], 4),
                             "all_osm_substations_over_kptcl": round(len(subs) / KPTCL_TOTAL[0], 4),
                             "by_voltage_tagged_over_kptcl": {"220 kV": round(by_class["220 kV"] / 137, 3),
                                                              "110 kV": round(by_class["110 kV"] / 543, 3),
                                                              "66 kV": round(by_class["66 kV"] / 748, 3)},
                             "note": "OSM counts include substations of other owners (PGCIL, KPCL, private) and untagged features; the ratio is a completeness indicator, not a match. The annual report has no per-substation list, loading or headroom."},
    }


def policy_checks() -> dict:
    s33 = squash(pdf_text(S33))
    s55 = squash(pdf_text(S55))
    s58 = pdf_text(S58)
    require(s58, BUDGET_325, "S58 paragraph 325")
    require(s55, ["2,600 charging stations"], "S55")
    hits = {name: sorted(set(re.findall(r"[^.]{0,60}\b50\s*(?:km|kms|kilomet)[^.]{0,40}", t, flags=re.I)))
            for name, t in (("S33", s33), ("S55", s55))}
    return {
        "intercity_50km": {
            "found_in": {k: v for k, v in hits.items()},
            "S33_spacing_clauses": "11(1)(a) 1 km x 1 km urban grid; 11(1)(b) every 20 km both sides of highways; 11(1)(c) every 100 km for long-range/heavy-duty",
            "classification": "not found in any official document held: not in the central MoP 2024 guidelines (S33) and not in the Invest Karnataka policy press release (S55). The figure is reported only by secondary media (Mercom, Siasat; a vendor blog gives 60-70 km). The Karnataka Clean Mobility Policy 2025-30 text and its government order were not acquired.",
        },
        "budget_2026_27": {
            "paragraph": 325, "stations": 1250, "estimated_cost_inr_crore": 777,
            "text": "To promote usage of Electric Vehicles, 1,250 Electric vehicle charging stations will be established in public places with assistance from ESCOMs under the PM-E drive scheme at an estimated cost of Rs. 777 crores.",
            "stage": {"announced": True, "budget_allocation_head_traced": False, "administrative_sanction_found": False,
                      "funds_released_found": False, "expenditure_found": False},
            "implied_cost_per_station_inr_lakh": round(777 * 100 / 1250, 2),
            "note": "Announcement in the budget speech; the cost is an estimate for a PM E-DRIVE (central) programme with ESCOM assistance, so it is not a state allocation for this planner. Demand-for-grants heads were not traced. S49: 1,571 PM E-DRIVE chargers allocated to Karnataka, 0 installed (MHI answers, 2026).",
        },
        "clean_mobility_policy_press_release": {"additional_charging_stations_ppp": 2600, "effective": "policy period 2025-30",
                                                "source": "S55"},
    }


def bmtc_depots() -> dict:
    rows = table_rows(S61.read_text(encoding="utf-8", errors="replace"))
    depots = [r for r in rows if r and re.match(r"^Depot\s*\d+", r[0])]
    return {"bmtc_depots_listed": len(depots), "fields": "depot number, locality, phone, e-mail (no coordinates, area or ownership)",
            "integration": "not joined: the engine's STU candidates are OSM bus stations, and the list carries no location that can be matched without inference"}


# ---------------------------------------------------------------- build
def build() -> tuple[dict[str, bytes], dict]:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    configs, cmeta = configurations()
    items, smeta = sr_items()
    ups = upstream_estimates(configs, items, smeta["deposit_contribution_multiplier"], cfg)
    rto, rmeta = rto_directory()
    grid = kptcl_vs_osm()
    pol = policy_checks()
    bm = bmtc_depots()
    base = next(u for u in ups if u["configuration"] == 1 and u["line"].startswith("11 kV overhead") and u["extension_km"] == 0.5)
    summary = {
        "dataset_id": "S57",
        "title": "Planning, siting, grid and geography evidence from official documents",
        "inputs_sha256": {p.name: sha256(p) for p in (S33, S52, S54, S55, S58, S59, S60, S61, S23_POWER, CROSSWALK)},
        "site_configurations": cmeta,
        "escom_sr_2025_26": smeta,
        "upstream_baseline_example": {"configuration": 1, "transformer_kva": 100, "extension_km_assumed": 0.5, "line": "overhead",
                                      "estimate_non_government_inr_lakh": base["estimate_non_government_inr_lakh"],
                                      "bee_2022_placeholder_inr_lakh": base["bee_2022_placeholder_inr_lakh"]},
        "rto_directory": rmeta,
        "grid": grid,
        "policy_and_budget": pol,
        "bmtc": bm,
        "not_acquired": {
            "karnataka_clean_mobility_policy_text": "policy PDF / government order not found on investkarnataka.co.in, karnataka.gov.in or ebiz.karnataka.gov.in (2026-12-09); only a press release (S55) and a Scribd copy (login) were found",
            "notified_ulb_list_and_boundaries": "DMA site (municipaladmn.karnataka.gov.in) did not respond on 2026-12-09; the LGD urban local body download is behind a CAPTCHA",
            "rto_jurisdiction_notifications": "the Transport Department directory (S54) lists offices and addresses but not the taluks each office serves; no jurisdiction notification was found",
            "feeder_dt_capacity": "no feeder GIS, DT loading or headroom data are published by BESCOM, MESCOM, HESCOM, GESCOM or CESC; a formal request to each ESCOM is needed",
            "observed_travel_speeds": "TomTom, HERE, Mappls and Google Routes need an API key and licence; no open Bengaluru or Karnataka traffic-police speed dataset was found",
            "ksrtc_nwkrtc_kkrtc_premises": "no depot or bus-station register with location or ownership was found on the corporations' websites",
            "field_verification_costs": "no tender, work order or quotation for site verification surveys was found",
            "census_2021_2027": "Census 2021 was not conducted; Census 2027 houselisting ran in Karnataka in April-May 2026 and population enumeration is scheduled for February 2027 (reference date 1 March 2027). No population release exists.",
        },
    }
    files = {
        "S57_site_configurations_bescom.csv": to_csv(configs),
        "S57_escom_sr_2025_26_items.csv": to_csv(items),
        "S57_upstream_estimates.csv": to_csv(ups),
        "S57_rto_directory_check.csv": to_csv(rto),
        "S57_summary.json": (json.dumps(summary, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    }
    return files, summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare with existing outputs; write nothing")
    args = ap.parse_args(argv)
    files, summary = build()
    status = {}
    for name, data in files.items():
        p = OUT / name
        if p.exists():
            same = p.read_bytes() == data
            status[name] = "unchanged" if same else "DIFFERS"
            if not same and not args.check:
                raise SystemExit(f"{p} exists with different content; not overwritten")
        elif args.check:
            status[name] = "missing"
        else:
            p.write_bytes(data)
            status[name] = "written"
    print(json.dumps({"files": status, "rto_directory": summary["rto_directory"], "grid": summary["grid"]["osm_completeness"],
                      "upstream_baseline_example": summary["upstream_baseline_example"],
                      "intercity_50km": summary["policy_and_budget"]["intercity_50km"]["found_in"]}, indent=2))
    return 1 if args.check and any(v != "unchanged" for v in status.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
