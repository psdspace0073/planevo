"""S46: Karnataka demand evidence for the prediction engine (derived; every value traced to an acquired file).

    PYTHONPATH=src python -m evinfra.analysis.build_demand_evidence           # writes data/processed/S46_*
    PYTHONPATH=src python -m evinfra.analysis.build_demand_evidence --check   # compare, write nothing

Inputs (all in data/raw, never modified):
  S29 VAHAN dashboard batches (2026-12-07): statewide BEV class x month 2003-2021, per-office BEV class x month
      2012-2021, BEV maker x month per vehicle class 2022-2026, BEV vehicle category x month 2022-2026.
  S38 CSTEP (2024) Bengaluru 2030: EV charging demand and infrastructure - 2023 survey of Bengaluru EV owners:
      daily km (DVKT) distributions and main charging location per segment (Appendix 1, Figures 52-55, 72-77).
  S39 MHI PM E-DRIVE approved models (certified kWh/100 km per model/variant, e-2W and e-3W).
  S40 ICCT Global Automaker Rating 2025 data (manufacturer sales-weighted certified WLTP Wh/km, cars).

Outputs (new files, never overwritten when different):
  S46_demand_parameters.csv            one row per (parameter, segment): low/base/high, unit, basis, source, method
  S46_ka_bev_pre2022_state_class_month.csv   statewide BEV registrations by class and month, 2003-01..2021-12
  S46_ka_bev_pre2022_rto_class_year.csv      BEV registrations by office, class and year, 2012-2021
  S46_ka_bev_maker_mix.csv             BEV registrations by class and maker, 2022-01..2026-09
  S46_pmedrive_models.csv              parsed S39 list (one row per model/variant)
  S46_vahan_class_segment_map.csv      VAHAN vehicle class -> engine segment, with the VAHAN category check
  S46_summary.json                     provenance, methods, validation and what stays an assumption

Chart values from S38 are transcribed from the PDF's text layer (content-stream order: values follow the category
order printed under each chart; checked against the report's own sentences, e.g. "87% of e-3Ws travelled between 50
and 120 km"). Counts are used where the chart prints them (personal e-2W n=200, personal e-car n=111).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from evinfra.analysis import build_ka_ev_class_rto_month as B

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
CONFIG = ROOT / "configs" / "prediction_engine.json"
S38 = "data/raw/S38_cstep_bengaluru2030_ev_charging_demand_infrastructure_2024-11.pdf"
S39 = "data/raw/S39_mhi_pmedrive_approved_models_2026-12-07.html"
S40 = "data/raw/S40_icct_global_automaker_rating_2025_data.xlsx"
BATCH = {
    "state_history": "S29_vahan_dashboard_ka_state_bev_class_month_history_2026-12-07",
    "office_history": "S29_vahan_dashboard_ka_bev_class_month_history_2026-12-07",
    "maker": "S29_vahan_dashboard_ka_state_bev_maker_month_by_class_2026-12-07",
    "category": "S29_vahan_dashboard_ka_state_bev_category_month_2026-12-07",
}
LAST_MONTH = (2026, 9)  # engine's last observed month (S35)
SEGMENTS = ("two_wheeler", "two_wheeler_hire", "car_private", "car_cab", "e_auto")

# ---- S38 transcriptions (page numbers are PDF pages) -------------------------------------------------------------
# daily km bins: (lower, upper or None for open-ended, share)
DVKT = {
    "two_wheeler": {"respondents": "personal e-2W", "ref": "Figure 52, p. 50", "bins": [(0, 10, .29), (10, 25, .31), (25, 50, .32), (50, 75, .08), (75, None, .01)]},
    "car_private": {"respondents": "personal e-car", "ref": "Figure 53, p. 50", "bins": [(0, 10, .07), (10, 25, .20), (25, 50, .41), (50, 75, .23), (75, None, .10)]},
    "two_wheeler_hire": {"respondents": "commercial e-2W", "ref": "Figure 72, p. 56", "bins": [(0, 50, .26), (50, 70, .24), (70, 90, .40), (90, 120, .08), (120, 200, .02)]},
    "e_auto": {"respondents": "commercial e-3W", "ref": "Figure 73, p. 56", "bins": [(0, 50, .05), (50, 70, .38), (70, 90, .13), (90, 120, .36), (120, 200, .08)]},
    "car_cab": {"respondents": "commercial e-car", "ref": "Figure 74, p. 56", "bins": [(0, 50, .00), (50, 70, .19), (70, 90, .30), (90, 120, .40), (120, 200, .11)]},
}
OPEN_BIN_FACTOR = 2.0  # an open "more than X km" bin is bounded at 2X for the upper mean (method choice, reported)
# main charging location: public respondents / n (n printed for personal; commercial n not published per segment)
CHARGING = {
    "two_wheeler": {"ref": "Figure 54, p. 50 (counts 88 home, 84 public, 28 workplace)", "home": 88, "public": 84, "workplace": 28, "n": 200, "n_basis": "printed"},
    "car_private": {"ref": "Figure 55, p. 51 (counts 60 home, 46 public, 5 workplace)", "home": 60, "public": 46, "workplace": 5, "n": 111, "n_basis": "printed"},
    "two_wheeler_hire": {"ref": "Figure 75, p. 56 (38% company charging, 40% public, 18% home, 4% company swapping)", "public_share": .40, "n": 33, "n_basis": "approximation: Table 2 reports 100+ commercial respondents across e-2W, e-3W, e-car; split evenly"},
    "e_auto": {"ref": "Figure 76, p. 57 (26% company charging, 8% public, 10% home, 56% company swapping)", "public_share": .08, "n": 33, "n_basis": "approximation (as above)"},
    "car_cab": {"ref": "Figure 77, p. 57 (68% company charging, 9% public, 9% home, 15% company swapping)", "public_share": .09, "n": 33, "n_basis": "approximation (as above)"},
}
# ICCT GAR manufacturer names for VAHAN car makers (substring of the VAHAN maker name -> GAR OEM)
GAR_OEM = [("TATA", "Tata Motors"), ("MAHINDRA", "Mahindra"), ("MG MOTOR", "SAIC"), ("BYD", "BYD"), ("HYUNDAI", "Hyundai-Kia"),
           ("KIA", "Hyundai-Kia"), ("BMW", "BMW"), ("MERCEDES", "Mercedes-Benz"), ("STELLANTIS", "Stellantis"), ("CITROEN", "Stellantis"),
           ("VOLVO", "Geely"), ("MARUTI", "Suzuki"), ("TOYOTA", "Toyota"), ("TESLA", "Tesla"), ("VOLKSWAGEN", "VW"), ("SKODA", "VW"),
           ("AUDI", "VW"), ("PORSCHE", "VW"), ("RENAULT", "Renault"), ("NISSAN", "Nissan"), ("HONDA", "Honda")]
SEGMENT_CLASSES = {"two_wheeler": ["M-CYCLE/SCOOTER", "MOPED"], "two_wheeler_hire": ["MOTOR CYCLE/SCOOTER-USED FOR HIRE"],
                   "car_private": ["MOTOR CAR"], "car_cab": ["MOTOR CAB", "MAXI CAB"], "e_auto": ["THREE WHEELER (PASSENGER)"]}
CATEGORY_CHECKS = [  # VAHAN vehicle category (transport T / non-transport NT) vs the classes the engine maps under it
    ("TWO WHEELER(T)", ["MOTOR CYCLE/SCOOTER-USED FOR HIRE", "MOTOR CYCLE/SCOOTER-SIDECAR(T)", "MOTOR CYCLE/SCOOTER-WITH TRAILER"]),
    ("TWO WHEELER(NT)", ["M-CYCLE/SCOOTER", "MOPED", "MOTORISED CYCLE (CC > 25CC)", "M-CYCLE/SCOOTER-WITH SIDE CAR"]),
    ("LIGHT MOTOR VEHICLE", ["MOTOR CAR"]),
    ("LIGHT PASSENGER VEHICLE", ["MOTOR CAB", "MAXI CAB"]),
    ("THREE WHEELER(T)", ["THREE WHEELER (PASSENGER)", "THREE WHEELER (GOODS)", "E-RICKSHAW(P)", "E-RICKSHAW WITH CART (G)"]),
]
PM_SEGMENT = {"two_wheeler": ("e-2W", None), "two_wheeler_hire": ("e-2W", None), "e_auto": ("e-3W", "L5")}


class EvidenceError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wilson(k: float, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def binned_mean(bins: list[tuple]) -> tuple[float, float, float]:
    """(lower-edge mean, midpoint mean, upper-edge mean) of a binned distribution; shares renormalised to 1."""
    tot = sum(s for *_, s in bins)
    lo = mid = hi = 0.0
    for a, b, s in bins:
        b = b if b is not None else a * OPEN_BIN_FACTOR
        lo, mid, hi = lo + a * s, mid + (a + b) / 2 * s, hi + b * s
    return lo / tot, mid / tot, hi / tot


def norm_maker(name: str) -> str:
    s = re.sub(r"[^A-Z0-9 ]", " ", name.upper())
    drop = {"PVT", "PRIVATE", "LTD", "LIMITED", "INDIA", "CO", "COMPANY", "THE", "AND", "P", "L"}
    return " ".join(w for w in s.split() if w not in drop)


# ---- readers ------------------------------------------------------------------------------------------------------
def month_rows(directory: Path, pattern: str) -> dict[str, dict]:
    """{file name: {(month, label): count}} for month-wise exports (class or maker or category in column B)."""
    if not directory.exists():
        raise EvidenceError(f"missing batch {directory.name}")
    return {p.name: B.read_export(p) for p in sorted(directory.glob(pattern))}


def year_of(name: str) -> int:
    return int(re.search(r"_(\d{4})\.xlsx$", name).group(1))


def in_window(year: int, month: int) -> bool:
    return (2022, 1) <= (year, month) <= LAST_MONTH


def read_pmedrive(path: Path) -> list[dict]:
    t = path.read_text(encoding="utf-8", errors="replace")
    head = re.compile(r'<tr[^>]*>\s*<td[^>]*>\s*(\d+)\s*</td>' + r'\s*<td[^>]*>(.*?)</td>' * 8, re.S)
    marks = [(m.start(), [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in m.groups()]) for m in head.finditer(t)]
    out = []
    for i, (start, g) in enumerate(marks):
        block = t[start:marks[i + 1][0] if i + 1 < len(marks) else len(t)]
        kv = {}
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", block, re.S):
            cells = [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split()) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
            if len(cells) == 2:
                kv.setdefault(cells[0], cells[1])

        def num(key):
            v = next((v for k, v in kv.items() if k.startswith(key)), "")
            try:
                return float(v.replace(",", ""))
            except ValueError:
                return None
        out.append({"sno": int(g[0]), "oem": g[1], "model": g[2], "variant": g[3], "segment": g[4], "cmvr_category": g[5],
                    "valid_from": g[6], "valid_upto": g[7], "status": g[8], "range_km": num("Range"),
                    "kwh_per_100km": num("Electric Energy consumption"), "battery_kwh": num("Battery Capacity")})
    if len(out) < 1000:
        raise EvidenceError(f"S39: only {len(out)} model records parsed")
    return out


def read_gar(path: Path) -> dict[str, dict]:
    z = zipfile.ZipFile(path)
    wb = z.read("xl/workbook.xml").decode()
    rels = {b: a for a, b in re.findall(r'Target="([^"]+)"[^>]*Id="([^"]+)"', z.read("xl/_rels/workbook.xml.rels").decode())}
    rels.update(dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', z.read("xl/_rels/workbook.xml.rels").decode())))
    sid = dict(re.findall(r'<sheet name="([^"]+)"[^>]*r:id="([^"]+)"', wb))["Energy consumption"]
    ss = [html.unescape(re.sub(r"<[^>]+>", "", x)) for x in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    sheet = z.read("xl/" + rels[sid].replace("/xl/", "").lstrip("/")).decode()
    out = {}
    for r in re.findall(r"<row[^>]*>(.*?)</row>", sheet, re.S):
        vals = [ss[int(v)] if 't="s"' in a and v else v for _, a, v in
                re.findall(r'<c r="([A-Z]+\d+)"([^>]*?)(?:/>|>(?:<f>[^<]*</f>)?(?:<v>([^<]*)</v>)?</c>)', r)]
        vals = [v for v in vals if v not in ("", None)]
        if len(vals) >= 3:
            try:
                out[vals[0]] = {"wh_per_km_2025_original": float(vals[1]), "wh_per_km_2025_adjusted": float(vals[2])}
            except ValueError:
                continue
    if "Tata Motors" not in out:
        raise EvidenceError("S40: no Tata Motors row in the Energy consumption sheet")
    return out


# ---- build --------------------------------------------------------------------------------------------------------
def build(root: Path = ROOT) -> dict[str, bytes]:
    cfg = json.loads((root / "configs" / "prediction_engine.json").read_text(encoding="utf-8"))
    seg_classes = {s: v["classes"] for s, v in cfg["segments"].items() if isinstance(v, dict) and "classes" in v}
    seg_of_class = {c: s for s, cl in seg_classes.items() for c in cl}
    raw = root / "data" / "raw"

    # 1. pre-2022 registered stock (statewide monthly by class; office x class x year)
    state = month_rows(raw / BATCH["state_history"], "KA_all_*.xlsx")
    state_rows, state_tot = [], Counter()
    years_seen = sorted({year_of(n) for n in state})
    if years_seen != list(range(2003, 2022)):
        raise EvidenceError(f"statewide history years {years_seen[0]}-{years_seen[-1]} incomplete")
    for name, d in state.items():
        y = year_of(name)
        for (m, cl), v in sorted(d.items()):
            if v:
                state_rows.append({"month_end_date": B.month_end(y, m), "vehicle_class": cl, "bev_registrations": v})
                state_tot[(y, cl)] += v
    office = {}
    for d in sorted(raw.glob(BATCH["office_history"] + "*")):  # the batch and its parallel _partN folders
        for name, rows in month_rows(d, "KA*_20*.xlsx").items():
            if name in office:
                raise EvidenceError(f"{name} fetched twice ({d.name})")
            office[name] = rows
    listed = json.loads((raw / BATCH["office_history"] / "manifest.json").read_text(encoding="utf-8"))["offices"]
    missing = [f"{o['rto_code']}_{y}.xlsx" for o in listed for y in range(2012, 2022) if f"{o['rto_code']}_{y}.xlsx" not in office]
    if missing:
        raise EvidenceError(f"office history incomplete: {len(missing)} of {10 * len(listed)} exports missing (e.g. {missing[:3]})")
    office_rows, office_tot = [], Counter()
    for name, d in office.items():
        rto, y = name.split("_")[0], year_of(name)
        per = Counter()
        for (m, cl), v in d.items():
            per[cl] += v
        for cl, v in sorted(per.items()):
            if v:
                office_rows.append({"year": y, "rto_code": rto, "vehicle_class": cl, "bev_registrations": v})
                office_tot[(y, cl)] += v
    office_years = sorted({r["year"] for r in office_rows})
    recon = []
    for y in range(2012, 2022):
        s = sum(v for (yy, _), v in state_tot.items() if yy == y)
        o = sum(v for (yy, _), v in office_tot.items() if yy == y)
        recon.append({"year": y, "statewide": s, "sum_of_offices": o, "difference": s - o})

    # 2. maker mix per class, 2022-01..2026-09
    maker = month_rows(raw / BATCH["maker"], "KA_all_*.xlsx")
    mix = defaultdict(Counter)
    for name, d in maker.items():
        y = year_of(name)
        cl_slug = name[len("KA_all_"):-len(f"_{y}.xlsx")]
        cl = next(c for c in sum(SEGMENT_CLASSES.values(), []) if re.sub(r"[^A-Z0-9]+", "-", c).strip("-") == cl_slug)
        for (m, mk), v in d.items():
            if in_window(y, m):
                mix[cl][mk] += v
    mix_rows = [{"vehicle_class": cl, "maker": mk, "bev_registrations_2022_01_to_2026_09": v, "share_of_class": round(v / sum(c.values()), 6)}
                for cl, c in sorted(mix.items()) for mk, v in c.most_common() if v]

    # 3. certified energy per km
    pm = read_pmedrive(root / S39)
    gar = read_gar(root / S40)
    pm_by = defaultdict(list)
    for r in pm:
        if r["kwh_per_100km"] and 0 < r["kwh_per_100km"] < 50:
            pm_by[(norm_maker(r["oem"]), r["segment"])].append(r)
    kwh, kwh_detail = {}, {}
    prev = cfg["energy"].get("previous_assumptions", cfg["energy"])["kwh_per_km"]
    for seg, classes in SEGMENT_CLASSES.items():
        c = Counter()
        for cl in classes:
            c.update(mix.get(cl, Counter()))
        total = sum(c.values())
        used, lo, mid, hi, matched = [], 0.0, 0.0, 0.0, 0
        for mk, v in c.most_common():
            if seg in PM_SEGMENT:
                pseg, cmvr = PM_SEGMENT[seg]
                models = [r for r in pm_by.get((norm_maker(mk), pseg), []) if cmvr is None or r["cmvr_category"] == cmvr]
                if not models:
                    continue
                vals = sorted(r["kwh_per_100km"] / 100 for r in models)
                vmin, vmed, vmax, label = vals[0], vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2, vals[-1], f"{len(vals)} PM E-DRIVE model-variants"
            else:
                oem = next((g for key, g in GAR_OEM if key in mk.upper()), None)
                if oem is None or oem not in gar:
                    continue
                vmin = vmed = vmax = gar[oem]["wh_per_km_2025_original"] / 1000
                label = f"ICCT GAR 2025 {oem} (sales-weighted certified WLTP)"
            matched += v
            lo, mid, hi = lo + v * vmin, mid + v * vmed, hi + v * vmax
            used.append({"maker": mk, "registrations": v, "share": round(v / total, 4), "kwh_per_km_min": round(vmin, 4),
                         "kwh_per_km_median": round(vmed, 4), "kwh_per_km_max": round(vmax, 4), "source": label})
        if not matched:
            raise EvidenceError(f"{seg}: no maker matched a certified source")
        cert = (lo / matched, mid / matched, hi / matched)
        kwh[seg] = cert
        kwh_detail[seg] = {"registrations": total, "matched_share": round(matched / total, 4), "makers_used": used[:12],
                           "makers_used_count": len(used)}

    # 4. parameter table
    params = []
    # the values the engine used before S46 (energy.previous_assumptions once the config holds the evidence)
    before = cfg["energy"].get("previous_assumptions", cfg["energy"])
    hb_before = before["p_without_home"] if "p_without_home" in before else next(v for v in cfg["scenario_variables"] if v["id"] == "home_charging_blocked")["p_without_home"]

    def add(param, seg, lo, base, hi, unit, basis, source, method, **extra):
        params.append({"parameter": param, "segment": seg, "low": round(lo, 4), "base": round(base, 4), "high": round(hi, 4), "unit": unit,
                       "basis": basis, "source": source, "method": method, "previous_low": extra.get("prev", {}).get("low", ""),
                       "previous_base": extra.get("prev", {}).get("base", ""), "previous_high": extra.get("prev", {}).get("high", ""),
                       "previous_basis": extra.get("prev", {}).get("basis", ""), "notes": extra.get("notes", "")})

    for seg in SEGMENTS:
        d = DVKT[seg]
        lo, mid, hi = binned_mean(d["bins"])
        add("energy.km_per_day", seg, lo, mid, hi, "km/day", "surveyed", f"S38 {d['ref']} ({d['respondents']}, Bengaluru 2023)",
            f"mean of the binned distribution at bin lower edges / midpoints / upper edges; open bin bounded at {OPEN_BIN_FACTOR:g}x its lower edge",
            prev=before["km_per_day"][seg],
            notes="Bengaluru respondents; statewide use assumes the same daily distance outside Bengaluru")
    for seg in SEGMENTS:
        lo, mid, hi = kwh[seg]
        p = prev[seg]
        top = max(hi, p["high"])
        add("energy.kwh_per_km", seg, lo, mid, top, "kWh/km", "certified",
            ("S39 PM E-DRIVE certified kWh/100 km" if seg in PM_SEGMENT else "S40 ICCT GAR 2025 certified WLTP Wh/km") + " weighted by S29 Karnataka maker mix 2022-01..2026-09",
            "low = maker-weighted minimum certified model value, base = maker-weighted median model value (cars: OEM average), high = max(maker-weighted maximum, previous assumption high)",
            prev=p, notes=(f"certified test-cycle values; matched {kwh_detail[seg]['matched_share']:.0%} of the segment's registrations. "
                           + ("High bound keeps the previous assumption because no real-world consumption data were acquired." if top > hi else "")))
    for seg in SEGMENTS:
        c = CHARGING[seg]
        if "public" in c:
            k, n = c["public"], c["n"]
            p = k / n
        else:
            p, n = c["public_share"], c["n"]
            k = p * n
        lo, hi = wilson(k, n)
        add("energy.public_share", seg, lo, p, hi, "share of charging energy", "surveyed", f"S38 {c['ref']}",
            f"share of respondents whose main charging location is a public station, used as the public energy share; low/high = Wilson 95% interval, n={n} ({c['n_basis']})",
            prev=before["public_share"][seg],
            notes="stated main location, not metered energy; company/employer hubs and swapping stations are not public charging")
    tw, car = CHARGING["two_wheeler"], CHARGING["car_private"]
    pool = (tw["public"] + car["public"]) / (tw["public"] + tw["workplace"] + car["public"] + car["workplace"])
    hb = next(v for v in cfg["scenario_variables"] if v["id"] == "home_charging_blocked")
    add("scenario_variables.home_charging_blocked.p_without_home", "car_private+two_wheeler", min(tw["public"] / (tw["public"] + tw["workplace"]), car["public"] / (car["public"] + car["workplace"])),
        pool, max(tw["public"] / (tw["public"] + tw["workplace"]), car["public"] / (car["public"] + car["workplace"])), "public share of energy for owners without home charging",
        "surveyed", "S38 Figures 54-55 (personal owners whose main location is not home: public vs workplace)",
        "pooled public / (public + workplace) over personal e-2W and e-car respondents; low/high = the two segments",
        prev={"base": hb_before["value"], "basis": hb_before["basis"]},
        notes=f"share of personal owners not mainly charging at home: e-2W {1 - tw['home'] / tw['n']:.2f}, e-car {1 - car['home'] / car['n']:.2f}")

    # 5. class -> segment map with the VAHAN category check
    cat = month_rows(raw / BATCH["category"], "KA_all_*.xlsx")
    cat_tot = Counter()
    for name, d in cat.items():
        y = year_of(name)
        for (m, label), v in d.items():
            if in_window(y, m):
                cat_tot[label] += v
    s35 = list(csv.DictReader(open(root / "data/processed/S35_ka_bev_rto_class_month.csv", encoding="utf-8")))
    class_tot = Counter()
    for r in s35:
        class_tot[r["vehicle_class"]] += int(r["bev_registrations"])
    map_rows = [{"vehicle_class": cl, "segment": seg_of_class.get(cl, ""), "charger_family": cfg["segments"][seg_of_class[cl]]["charger_family"] if cl in seg_of_class else "",
                 "public_planning": cfg["segments"][seg_of_class[cl]]["public_planning"] if cl in seg_of_class else "",
                 "bev_registrations_2022_01_to_2026_09": v} for cl, v in class_tot.most_common()]
    unmapped = [r["vehicle_class"] for r in map_rows if not r["segment"]]
    checks = []
    for category, classes in CATEGORY_CHECKS:
        ct, kt = cat_tot.get(category, 0), sum(class_tot.get(c, 0) for c in classes)
        checks.append({"vahan_category": category, "category_bev_registrations": ct, "classes": classes, "class_bev_registrations": kt,
                       "difference": ct - kt, "relative_difference": round((ct - kt) / kt, 4) if kt else None})

    # 6. summary
    pre_by_seg = Counter()
    for (y, cl), v in state_tot.items():
        pre_by_seg[seg_of_class.get(cl, "(unmapped)")] += v
    summary = {
        "dataset_id": "S46",
        "title": "Karnataka demand evidence for the prediction engine (derived)",
        "inputs": {**{k: {"path": f"data/raw/{v}" + ("[_partN]" if k == "office_history" else ""),
                          "files": sum(len(list(d.glob("*.xlsx"))) for d in raw.glob(v + ("*" if k == "office_history" else "")))} for k, v in BATCH.items()},
                   **{sid: {"path": p, "sha256": sha256(root / p)} for sid, p in (("S38", S38), ("S39", S39), ("S40", S40))}},
        "registered_stock_before_2022": {
            "statewide_total_2003_2021": sum(state_tot.values()),
            "by_segment": dict(pre_by_seg.most_common()),
            "by_year": {y: sum(v for (yy, _), v in state_tot.items() if yy == y) for y in range(2003, 2022)},
            "office_years": [office_years[0], office_years[-1]] if office_years else None,
            "office_reconciliation": recon,
            "note": "VAHAN dashboard BEV (ELECTRIC(BOV) + PURE EV) registrations; registered, not active: deregistrations are not published by fuel."},
        "energy_per_km": kwh_detail,
        "segments": {"unmapped_classes": unmapped, "category_checks_2022_01_to_2026_09": checks,
                     "vahan_category_totals_2022_01_to_2026_09": dict(cat_tot.most_common()),
                     "note": "Category exports come from a later dashboard pull (2026-12-07) than S35 (2026-10-26); small differences include late entries."},
        "survey": {"source": "S38", "year": 2023, "geography": "Bengaluru", "personal_n": {"two_wheeler": 200, "car_private": 111},
                   "commercial_n": "100+ across e-2W, e-3W, e-car (Table 2); per-segment n not published",
                   "open_bin_factor": OPEN_BIN_FACTOR},
        "still_assumptions": [
            "Active fleet: deregistration/scrappage by fuel is not published; retirement stays the scenario control demand.retirement.",
            "Real-world energy per km: only certified test-cycle values were acquired; the high bound keeps the previous assumption where it exceeds them.",
            "Daily km and public share outside Bengaluru: the only Karnataka survey is Bengaluru (2023).",
            "Owner type (company car vs private car) and transport/non-transport within a class: not split beyond VAHAN class.",
        ],
    }
    def to_csv(rows):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        return buf.getvalue().encode("utf-8")
    pm_rows = [{k: ("" if v is None else v) for k, v in r.items()} for r in pm]
    return {
        "S46_demand_parameters.csv": to_csv(params),
        "S46_ka_bev_pre2022_state_class_month.csv": to_csv(state_rows),
        "S46_ka_bev_pre2022_rto_class_year.csv": to_csv(office_rows) if office_rows else b"",
        "S46_ka_bev_maker_mix.csv": to_csv(mix_rows),
        "S46_pmedrive_models.csv": to_csv(pm_rows),
        "S46_vahan_class_segment_map.csv": to_csv(map_rows),
        "S46_summary.json": (json.dumps(summary, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    files = build()
    if not files["S46_ka_bev_pre2022_rto_class_year.csv"]:
        print("office history batch is empty; refusing to write", file=sys.stderr)
        return 1
    bad = 0
    for name, data in files.items():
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
