"""Build S65: timing evidence (connection deadlines, policy-break dates, programme milestones, lead-time stages).

Sources (each saved unchanged with a manifest by src/evinfra/ingestion/fetch_official_documents.py S62 S63 S64):
  S62  Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E), 22-02-2024 (eGazette);
       MoP draft Amendment Rules 2026 (unnumbered, "to be published"); KERC (Rights of Consumers, SoP and
       allied matters) Regulations 2022 (07.10.2022); KERC draft Electricity Supply Regulations 2026; KERC
       regulations index page (read 2026-12-09).
  S63  eGazette: S.O. 2526(E) 25-06-2021 (FAME-II validity to 31-03-2024); S.O. 2235(E) 19-05-2023 (e-2W
       incentive cut from 01-06-2023); S.O. 1334(E) 13-03-2024 (EMPS 2024, 01-04-2024 to 31-07-2024);
       S.O. 3009(E) 26-07-2024 (EMPS extended to 30-09-2024).
  S64  PIB release 28-03-2023: Rs 800 crore sanctioned to IOCL/BPCL/HPCL for 7,432 public charging
       stations, "expected to be completed by March 2024".
  Held: S34 (PM E-DRIVE EV PCS guidelines), S49 (MHI parliamentary answers), S52 (BESCOM EoI), S58 (budget).

Every transcribed figure is checked against the PDF/HTML text (needs pdftotext); the build stops if a needle
is missing. Outputs (never overwritten when different; --check compares):
  data/processed/S65_connection_deadlines.csv
  data/processed/S65_policy_breaks.csv
  data/processed/S65_programme_milestones.csv
  data/processed/S65_lead_time_evidence.csv
  data/processed/S65_summary.json

Usage:
    PYTHONPATH=src python -m evinfra.analysis.build_timing_evidence [--check]
"""

from __future__ import annotations

import argparse
import html
import json
import re
from datetime import date
from pathlib import Path

from evinfra.analysis.build_planning_grid_evidence import pdf_text, require, sha256, squash, to_csv

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

ROC24 = RAW / "S62_mop_electricity_rights_of_consumers_amendment_rules_2024_gsr125e.pdf"
ROC26 = RAW / "S62_mop_electricity_rights_of_consumers_amendment_rules_2026_draft.pdf"
SOP22 = RAW / "S62_kerc_rights_of_consumers_sop_regulations_2022.pdf"
ESR26 = RAW / "S62_kerc_draft_electricity_supply_regulations_2026.pdf"
KERC_IDX = RAW / "S62_kerc_regulations_index_2026-12-09.html"
SO2526 = RAW / "S63_mhi_fame2_extension_so2526e_2021-06-25.pdf"
SO2235 = RAW / "S63_mhi_fame2_e2w_incentive_so2235e_2023-05-19.pdf"
SO1334 = RAW / "S63_mhi_emps_2024_so1334e_2024-03-13.pdf"
SO3009 = RAW / "S63_mhi_emps_2024_extension_so3009e_2024-07-26.pdf"
PIB23 = RAW / "S64_pib_mhi_fame2_omc_7432_evpcs_sanction_2023-03-28.html"
S34 = RAW / "S34_mhi_pm_edrive_ev_pcs_operational_guidelines_2025-09-26.pdf"
S49_1523 = RAW / "S49_mhi_rajya_sabha_uq1523_2025-12-12.pdf"
S49_3911 = RAW / "S49_mhi_rajya_sabha_uq3911_2026-03-27.pdf"
S49_227 = RAW / "S49_mhi_lok_sabha_sq227_2026-08-04.pdf"
S52 = RAW / "S52_bescom_pm_edrive_eoi_category_c_d_2026-08-21.pdf"
S58 = RAW / "S58_ka_budget_speech_2026-27_english.pdf"

# ---------------------------------------------------------------- connection deadlines
# (instrument, status, clause, supply case, applies_to, days, day_type, milestone, needles in the source text)
DEADLINES = [
    ("MoP Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E)", "in_force_from_2024-02-22", "rule 4(11)",
     "existing network", "metropolitan areas", 3, "days (maximum the State Commission may specify)",
     "new connection or modification, after an application complete in all respects", ROC24,
     ["not exceeding three days in metropolitan areas, seven days in other municipal areas and fifteen days in rural areas"]),
    ("MoP Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E)", "in_force_from_2024-02-22", "rule 4(11)",
     "existing network", "other municipal areas", 7, "days (maximum the State Commission may specify)",
     "new connection or modification, after an application complete in all respects", ROC24, []),
    ("MoP Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E)", "in_force_from_2024-02-22", "rule 4(11)",
     "existing network", "rural areas", 15, "days (maximum the State Commission may specify)",
     "new connection or modification, after an application complete in all respects", ROC24, []),
    ("MoP Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E)", "in_force_from_2024-02-22", "rule 4(11) first proviso",
     "existing network", "rural areas of States/UTs having hilly terrain (not Karnataka in the 2026 draft's list)", 30, "days",
     "new connection or modification", ROC24, ["having hilly terrain", "shall not exceed thirty days"]),
    ("MoP Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E)", "in_force_from_2024-02-22", "rule 4(11) second proviso",
     "extension of distribution mains or new substation", "all areas", 90, "days",
     "supply after the extension or commissioning", ROC24, ["within a period not exceeding ninety days"]),
    ("MoP Electricity (Rights of Consumers) Amendment Rules 2024, G.S.R. 125(E)", "in_force_from_2024-02-22", "rule 4(15)",
     "separate EV charging connection", "on request of an association, owner or any other consumer", None, "as rule 4(11)",
     "separate connection for an EV charging system", ROC24,
     ["shall provide a separate connection for supply of electricity for Electric Vehicle charging",
      "in accordance with the sub-rule 11 of Rule 4"]),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(4)", "existing network", "Metro cities", 7, "clear working days", "supply after receipt of the application", SOP22,
     ['"days" for the purpose of these Regulations, means clear working days',
      "shall give supply of electricity within 7 (seven) days of receipt of the application in Metro cities, 15 (fifteen) days of receipt of the application in respect of other Municipal areas and 30 (thirty) days"]),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(4)", "existing network", "other Municipal areas", 15, "clear working days", "supply after receipt of the application", SOP22, []),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(4)", "existing network", "rural areas", 30, "clear working days", "supply after receipt of the application", SOP22, []),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(5)(a)", "extension of distribution mains", "LT supply", 45, "clear working days", "supply from date of receipt of the application", SOP22,
     ["Low Tension (LT) supply 45 days", "11 kV supply (HT) 60 days", "33 kV supply (HT) 90 days", "Extra High Tension (EHT) supply 180 days"]),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(5)(a)", "extension of distribution mains", "11 kV supply (HT)", 60, "clear working days", "supply from date of receipt of the application", SOP22, []),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(5)(a)", "extension of distribution mains", "33 kV supply (HT)", 90, "clear working days", "supply from date of receipt of the application", SOP22, []),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(5)(a)", "extension of distribution mains", "EHT supply", 180, "clear working days", "supply from date of receipt of the application", SOP22, []),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(5)(b)", "new substation", "all", None, "no fixed period: as envisaged by the approved DPR/estimate", "commence supply", SOP22,
     ["within the period as envisaged by the respective DPRs"]),
    ("KERC (Rights of Consumers, SoP and allied matters) Regulations 2022", "in_force_from_2022-10-07 (no amendment in the KERC index read 2026-12-09)",
     "reg. 3(5)(c)", "extension self-executed by the applicant", "all", 7, "clear working days", "supply from intimation of readiness", SOP22,
     ["within 07 (seven) days from date of receipt of the intimation"]),
    ("KERC draft Electricity Supply Regulations 2026", "draft (comments and public hearing 2026; not notified)", "draft reg. 4.2",
     "existing network", "Metro cities", 3, "working days", "give supply on receipt of an application", ESR26,
     ["In Metro cities in 3 (three) working days", "In Other Municipal areas in 7 (Seven) working days",
      "In Rural areas in 15 (Fifteen) working days", "where construction of substation is required, supply shall be provided within 24 (twenty four) months"]),
    ("KERC draft Electricity Supply Regulations 2026", "draft (comments and public hearing 2026; not notified)", "draft reg. 4.2",
     "existing network", "Other Municipal areas", 7, "working days", "give supply on receipt of an application", ESR26, []),
    ("KERC draft Electricity Supply Regulations 2026", "draft (comments and public hearing 2026; not notified)", "draft reg. 4.2",
     "existing network", "Rural areas", 15, "working days", "give supply on receipt of an application", ESR26, []),
    ("KERC draft Electricity Supply Regulations 2026", "draft (comments and public hearing 2026; not notified)", "draft reg. 4.2 proviso",
     "extension of service lines", "all", 90, "days", "provide supply", ESR26, ["within ninety 90 (ninety) days"]),
    ("KERC draft Electricity Supply Regulations 2026", "draft (comments and public hearing 2026; not notified)", "draft reg. 4.2 proviso",
     "construction of substation", "all", 730, "days (24 months)", "provide supply", ESR26, []),
    ("MoP draft Electricity (Rights of Consumers) Amendment Rules 2026", "draft (unnumbered; would come into force 2027-04-01)", "draft rule 4(11)",
     "existing network", "metropolitan and municipal corporation areas", 3, "days (maximum the State Commission may specify)",
     "new connection or modification", ROC26,
     ["not exceeding three days in metropolitan and municipal corporation areas", "They shall come into force on 1st April, 2027",
      "Himachal Pradesh, Manipur, Meghalaya, Mizoram, Nagaland, Sikkim, Tripura"]),
]

# ---------------------------------------------------------------- policy breaks
# (break id, model month = first month affected, event, instrument, notification date, gazette publication date,
#  effective date, categories, source files, needles)
POLICY_BREAKS = [
    ("e2w_incentive_cut", "2023-06", "FAME-II e-2W demand incentive cut (Rs 15,000 to Rs 10,000 per kWh; cap 40% to 15% of ex-factory price)",
     "S.O. 2235(E)", "2023-05-19", "2023-05-21", "2023-06-01 (e-2W registered on or after)",
     "electric two-wheelers (FAME-II eligible models)", [SO2235],
     ["S.O. 2235(E)", "with effect from 1st June, 2023", "registered on or after 1st June, 2023", "demand Incentive will be @ Rs.10,000/-"]),
    ("fame2_end", "2024-04", "FAME-II scheme period ends (1 Apr 2019 to 31 Mar 2024)",
     "S.O. 2526(E) (validity to 31-03-2024); confirmed in S.O. 1334(E) para 2", "2021-06-25", "2021-06-25", "2024-04-01 (no FAME-II incentive after 31-03-2024)",
     "e-2W, e-3W, e-4W commercial, e-buses (FAME-II demand incentives)", [SO2526, SO1334],
     ["S.O. 2526(E)", "up to 31st March 2024", "for the period from 1st April, 2019 to 31st March 2024"]),
    ("emps_2024_start", "2024-04", "EMPS 2024 begins (e-2W Rs 5,000/kWh up to Rs 10,000 per EV; e-3W incl. e-rickshaw/e-cart)",
     "S.O. 1334(E)", "2024-03-13", "2024-03-13", "2024-04-01",
     "e-2W, e-3W (L5), e-rickshaw and e-cart", [SO1334],
     ["S.O. 1334(E)", "w.e.f. 1st April 2024 till 31st July 2024"]),
    ("emps_2024_end_pm_edrive_start", "2024-10", "EMPS 2024 ends (extended to 30 Sep 2024); PM E-DRIVE begins 1 Oct 2024",
     "S.O. 3009(E) (EMPS extension); S.O. 4259(E) 29-09-2024 (PM E-DRIVE, cited in S34)", "2024-07-26", "2024-07-26", "2024-10-01",
     "e-2W, e-3W, e-ambulances, e-trucks, e-buses (PM E-DRIVE)", [SO3009, S34],
     ["S.O. 3009(E)", "w.e.f. 1st April 2024 till 30th September 2024"]),
]

# ---------------------------------------------------------------- programme milestones (G2-G4) and lead-time evidence
STAGES = ["proposed", "administrative_approval", "funding_sanctioned", "tender_published", "contract_awarded", "work_order_issued",
          "site_handed_over", "grid_application_submitted", "grid_connection_released", "installation_completed",
          "inspection_completed", "commissioned", "operational", "delayed_cancelled_decommissioned"]

PROGRAMMES = [
    {"programme_id": "FAME2_OMC_EVPCS_2023", "scheme": "FAME-II (capital subsidy to OMCs)", "implementing_agency": "IOCL, BPCL, HPCL",
     "geography": "India (Karnataka share of the 7,432 not stated)", "capacity": "7,432 stations (5,662 x 50/60 kW, 1,770 x 100/120 kW)",
     "funding": "Rs 800 crore sanctioned (MHI)",
     "stages": {"funding_sanctioned": "2023-03-28 (S64)",
                "operational": "national: 6,645 operational of 9,332 FAME-II sanctioned on 2026-03-01 (S49 RS UQ3911); Karnataka: 751 installed on 2025-12-12 (S49 RS UQ1523), 788 on 2026-07-01 (S49 LS SQ227)"},
     "planned_completion": "2024-03 (S64: 'expected to be completed by March 2024')",
     "sources": "S64; S49"},
    {"programme_id": "PMEDRIVE_EVPCS_KA", "scheme": "PM E-DRIVE EV public charging", "implementing_agency": "BESCOM (state nodal agency) and CPOs",
     "geography": "Karnataka", "capacity": "1,571 chargers allocated (S49 LS SQ227)", "funding": "allocated (amount for Karnataka not stated in held sources)",
     "stages": {"proposed": "scheme notified 2024-09-29 (S.O. 4259(E), cited in S34); EV PCS guidelines 2025-09-26 (S34)",
                "funding_sanctioned": "1,571 chargers allocated, as on 2026-07-22 (S49 LS SQ227)",
                "tender_published": "BESCOM EoI for Category C/D, 2026-08-21 (S52)",
                "installation_completed": "0 installed as on 2026-07-22 (S49 LS SQ227: no chargers installed)"},
     "planned_completion": "not stated", "sources": "S34; S49; S52"},
    {"programme_id": "KA_BUDGET_2026_27_PARA325", "scheme": "Karnataka Budget 2026-27 para 325 (under PM E-DRIVE through ESCOMs)",
     "implementing_agency": "ESCOMs", "geography": "Karnataka", "capacity": "1,250 stations", "funding": "Rs 777 crore estimated (announced, not sanctioned)",
     "stages": {"proposed": "announced in the 2026-27 budget speech (S58)"},
     "planned_completion": "not stated", "sources": "S58"},
]

PROG_NEEDLES = [
    (PIB23, ["7,432", "expected to be completed by March 2024", "sanction of Rs. 800 crores", "Posted On: 28 MAR 2023"]),
    (S49_3911, ["6,645", "9,332", "01.03.2026"]),
    (S49_1523, ["751"]),
    (S49_227, ["788", "1,571", "no chargers have been installed"]),
    (S52, ["Expression of Interest"]),
    (S58, ["1,250 Electric vehicle charging stations will be", "an estimated cost of Rs. 777 crores"]),
]


def months_between(a: str, b: str) -> float:
    da, db = date.fromisoformat(a), date.fromisoformat(b)
    return round((db - da).days / 30.4375, 1)


def html_text(path: Path) -> str:
    t = path.read_text(encoding="utf-8", errors="replace")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    return squash(html.unescape(re.sub(r"<[^>]+>", " ", t)))


def text_of(path: Path) -> str:
    return html_text(path) if path.suffix == ".html" else pdf_text(path, raw=True)


def deadlines() -> tuple[list[dict], dict]:
    texts = {}
    rows = []
    for inst, status, clause, case, applies, days, dtype, milestone, src, needles in DEADLINES:
        texts.setdefault(src, text_of(src))
        if needles:
            require(texts[src], needles, f"{inst} {clause}")
        rows.append({"instrument": inst, "status": status, "clause": clause, "supply_case": case, "applies_to": applies,
                     "days": "" if days is None else days, "day_type": dtype, "milestone": milestone, "source_file": src.name})
    idx = html_text(KERC_IDX)
    sop_rows = len(re.findall(r"Rights of Consumers Relating to Supply of Electricity", idx))
    sop_amend = bool(re.search(r"Rights of Consumers[^|]{0,200}Amendment", idx))
    meta = {"kerc_index_sop_entries": sop_rows, "kerc_index_sop_amendment_listed": sop_amend,
            "karnataka_conflict": "KERC SoP 2022 (in force) allows 7/15/30 clear working days; the central rules as amended on 2024-02-22 cap "
                                  "what the Commission may specify at 3/7/15 days. No KERC amendment is listed in the KERC regulations index "
                                  "(read 2026-12-09); the KERC draft ESR 2026 proposes 3/7/15 working days. A press report (Deccan Herald, April 2024) "
                                  "of a KERC order reducing 7 to 3 days was not traced to an order or notification and is not used.",
            "milestone_note": "Every deadline runs from an application complete in all respects to release of supply; none covers land, tender, "
                              "installation or commissioning. Working/clear-working days are converted to months at 21 working days per month "
                              "(shortcut: calendar conversion, no holiday calendar)."}
    return rows, meta


def policy_breaks() -> list[dict]:
    rows = []
    for bid, month, event, inst, notified, published, effective, cats, srcs, needles in POLICY_BREAKS:
        text = " ".join(text_of(s) for s in srcs)
        require(text, needles, bid)
        rows.append({"break_id": bid, "model_month": month, "event": event, "instrument": inst, "notification_date": notified,
                     "gazette_publication_date": published, "effective_date": effective, "categories_affected": cats,
                     "source_files": "; ".join(s.name for s in srcs), "basis": "officially_reported"})
    return rows


def programmes() -> tuple[list[dict], list[dict]]:
    for src, needles in PROG_NEEDLES:
        require(text_of(src), needles, src.name)
    rows = []
    for p in PROGRAMMES:
        row = {k: p[k] for k in ("programme_id", "scheme", "implementing_agency", "geography", "capacity", "funding")}
        row.update({s: p["stages"].get(s, "") for s in STAGES})
        row["stages_documented"] = sum(1 for s in STAGES if p["stages"].get(s))
        row["planned_completion"] = p["planned_completion"]
        row["sources"] = p["sources"]
        rows.append(row)
    lead = [
        {"observation": "FAME-II OMC tranche: planned sanction-to-completion", "geography": "India", "start": "2023-03-28", "end": "2024-03-31",
         "months": months_between("2023-03-28", "2024-03-31"), "measure": "planned (official target)", "share_complete": "",
         "censoring": "", "source": "S64"},
        {"observation": "FAME-II: share of sanctioned stations operational 35 months after the OMC sanction", "geography": "India",
         "start": "2023-03-28", "end": "2026-03-01", "months": months_between("2023-03-28", "2026-03-01"),
         "measure": "observed aggregate (all FAME-II sanctions, not only the 2023 tranche)", "share_complete": round(6645 / 9332, 4),
         "censoring": "28.8% not operational at this date (right-censored)", "source": "S49 RS UQ3911; S64"},
        {"observation": "FAME-II Karnataka installed count still rising", "geography": "Karnataka", "start": "2025-12-12", "end": "2026-07-01",
         "months": months_between("2025-12-12", "2026-07-01"), "measure": "observed: 751 -> 788 installed (+37)", "share_complete": "",
         "censoring": "Karnataka sanctioned count not stated", "source": "S49 RS UQ1523; S49 LS SQ227"},
        {"observation": "PM E-DRIVE Karnataka: guidelines to first installation", "geography": "Karnataka", "start": "2025-09-26", "end": "2026-07-22",
         "months": months_between("2025-09-26", "2026-07-22"), "measure": "observed: 0 of 1,571 allocated installed", "share_complete": 0.0,
         "censoring": "right-censored (no installation yet)", "source": "S34; S49 LS SQ227"},
    ]
    return rows, lead


def build() -> tuple[dict[str, bytes], dict]:
    dl, dmeta = deadlines()
    pb = policy_breaks()
    prog, lead = programmes()
    inputs = [ROC24, ROC26, SOP22, ESR26, KERC_IDX, SO2526, SO2235, SO1334, SO3009, PIB23, S34, S49_1523, S49_3911, S49_227, S52, S58]
    summary = {
        "dataset_id": "S65",
        "title": "Timing evidence: connection deadlines, policy-break dates, programme milestones and lead-time observations",
        "inputs_sha256": {p.name: sha256(p) for p in inputs},
        "connection_deadlines": {"rows": len(dl), **dmeta},
        "policy_breaks": {"rows": len(pb), "model_months": sorted({r["model_month"] for r in pb}),
                          "note": "Dates are from the original gazette notifications (eGazette copies). FAME-II end and EMPS start fall in the same "
                                  "month (2024-04); EMPS end and PM E-DRIVE start in 2024-10."},
        "programme_milestones": {"programmes": len(prog), "stages": STAGES,
                                 "stage_coverage": {r["programme_id"]: f"{r['stages_documented']}/{len(STAGES)}" for r in prog},
                                 "note": "Programme-level records only. No project-level record (site, work order, demand note, energisation or "
                                         "commissioning date) was found for any Karnataka public charging project; the matching identifier "
                                         "across portals is therefore the programme, not the site."},
        "lead_time_evidence": {"observations": len(lead),
                               "finding": "The only dated plan (FAME-II OMC tranche, 12 months) was not met: 35 months after the sanction 71.2% "
                                          "of FAME-II sanctioned stations were operational nationally. PM E-DRIVE had installed none in Karnataka "
                                          "about 10 months after its guidelines. Statutory connection deadlines (KERC SoP 2022: 7-30 clear working "
                                          "days on the existing network, 45-90 for LT/11 kV/33 kV extensions) are an order of magnitude shorter "
                                          "than the programme delays, so the grid connection stage alone does not explain them.",
                               "not_available": "project-level milestone dates; Karnataka-specific sanctioned count for FAME-II; delays by project "
                                                "type, location or connection complexity; cancelled projects"},
    }
    files = {
        "S65_connection_deadlines.csv": to_csv(dl),
        "S65_policy_breaks.csv": to_csv(pb),
        "S65_programme_milestones.csv": to_csv(prog),
        "S65_lead_time_evidence.csv": to_csv(lead),
        "S65_summary.json": (json.dumps(summary, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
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
    print(json.dumps({"files": status, "connection_deadlines": summary["connection_deadlines"],
                      "programme_stage_coverage": summary["programme_milestones"]["stage_coverage"]}, indent=2))
    return 1 if args.check and any(v != "unchanged" for v in status.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
