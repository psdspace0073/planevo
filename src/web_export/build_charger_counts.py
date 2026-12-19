"""Why official charger counts for Karnataka differ: one row per published figure, with what it counts, who says so and when.

Every figure is read from a held file, never typed here. Output: outputs/web/charger_counts.json.
    PYTHONPATH=src python src/web_export/build_charger_counts.py [--check] [--force]
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/web/charger_counts.json"
STATE, SUPPLY = ROOT / "data/processed/S48_state_lifecycle.csv", ROOT / "outputs/prediction/supply_summary.json"
REGISTER = ROOT / "configs/source_register.csv"


def register(dataset: str, needle: str) -> dict:
    """The register row that records a figure; fails if the register no longer says it."""
    with open(REGISTER, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["dataset_id"] == dataset and needle in " ".join(r.values()):
                return r
    raise SystemExit(f"{dataset}: {needle!r} is not in the source register")


def build() -> dict:
    with open(STATE, encoding="utf-8", newline="") as f:
        life = {(r["stage"], r["scheme"]): r for r in csv.DictReader(f)}

    def stage(name, scheme):
        r = life[name, scheme]
        return int(r["count"]), r["as_on"], r["source"]
    register("S03", "6,097")
    register("S17", "6,096")
    sup = json.loads(SUPPLY.read_text(encoding="utf-8"))
    bhel, omc_in, omc_up = stage("registered public stations (BHEL dashboard)", "all"), stage("installed", "OMC (all programmes)"), stage("operational (operator-reported)", "OMC (all programmes)")
    fame, pme, bee = stage("installed", "FAME-II"), stage("allocated (sanctioned)", "PM E-DRIVE"), stage("listed (BEE)", "all")
    rows = [
        {"figure": 6097, "counts": "stations", "what": "Public charging stations reported installed in Karnataka", "who": "Ministry of Power", "as_on": "2025-08-01 (file date)", "use": "The official count of stations, with its date", "not": "Not chargers, and not stations that work today", "source": "S03"},
        {"figure": 6096, "counts": "stations", "what": "Stations installed in the last five years", "who": "Ministry of Heavy Industries (PIB)", "as_on": "2025-12-16", "use": "Cross-check on the figure above", "not": "Older stations are outside its definition", "source": "S17"},
        {"figure": bhel[0], "counts": "stations", "what": "Stations registered on the national dashboard", "who": "Lok Sabha answer (MHI)", "as_on": bhel[1], "use": "The most recent official count held", "not": "Registered does not mean working", "source": bhel[2]},
        {"figure": bee[0], "counts": "charger entries", "what": "Rows in the national charger list", "who": "Bureau of Energy Efficiency", "as_on": bee[1], "use": "Counting chargers by type or place", "not": "Not stations: one station can have many rows", "source": bee[2]},
        {"figure": sup["sites"], "counts": "locations", "what": "Distinct places after matching three lists", "who": "This platform (BEE, Open Charge Map, OpenStreetMap)", "as_on": "2025-10-26 to 2026-11-29", "use": "Mapping, gaps and planning", "not": "Not an official count", "source": "Engine supply stage"},
        {"figure": omc_in[0], "counts": "stations", "what": "Oil-company stations installed", "who": "Rajya Sabha answer", "as_on": omc_in[1], "use": "Oil-company outlets only", "not": "Part of the total, never to be added to it", "source": omc_in[2]},
        {"figure": omc_up[0], "counts": "stations", "what": "Of those, reported working", "who": "Rajya Sabha answer", "as_on": omc_up[1], "use": "The only official share of working stations held", "not": "Operator-reported, one date, oil companies only", "source": omc_up[2]},
        {"figure": fame[0], "counts": "stations", "what": "Installed under FAME-II", "who": "Lok Sabha answer (MHI)", "as_on": fame[1], "use": "One scheme's progress", "not": "Part of the total", "source": fame[2]},
        {"figure": pme[0], "counts": "chargers", "what": "Allocated under PM E-DRIVE", "who": "Lok Sabha answer (MHI)", "as_on": pme[1], "use": "What is sanctioned", "not": "None had been installed on that date", "source": pme[2]},
    ]
    return {"title": "Which charger count to quote", "rows": rows, "quote": {"stations": bhel[0], "as_on": bhel[1], "source": f"reply to {register('S49', 'Q.227')['dataset_name'].split(' answered')[0]}", "working": omc_up[0], "of": omc_in[0], "working_as_on": omc_up[1]}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    data = (json.dumps(build(), ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    same = OUT.exists() and OUT.read_bytes() == data
    if a.check or (OUT.exists() and not same and not a.force):
        print("identical" if same else "differs or missing")
        return 0 if same else 1
    OUT.write_bytes(data)
    print(f"wrote {OUT.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
