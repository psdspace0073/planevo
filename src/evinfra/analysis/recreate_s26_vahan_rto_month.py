"""RECREATED_FROM_OFFICIAL_SOURCE: rebuild S26 (Karnataka EV registrations by RTO x month).

This is NOT the original S26 builder. The original script was never recovered (see
data/metadata/karnataka_source_inventory.csv, row K36). This recreation was written on
2026-11-30 from the method recorded in data/processed/S26_summary.json and is accepted
only because its output is byte-identical to the recovered S26 file, whose SHA-256 is
recorded in that summary. Matching bytes show the method reproduces the file; they do
not prove that the original script worked the same way internally.

Input (read-only):
    S24  data/raw/S24_idp_vahan_registrations_by_fuel_type_2026-10-25.csv
         India Data Portal copy of VAHAN, national, RTO x fuel x month (ODC-BY).

Method:
    - Karnataka rows only: state_name == "Karnataka" (case/space-insensitive). Every
      selected row must carry state_code 29. Nothing from another state is read on.
    - One output row per (RTO, month) for all 67 Karnataka RTO codes x 57 months,
      ordered by RTO number then month.
    - electric_bov, pure_ev, strong_hybrid_ev, plug_in_hybrid_ev: the published value for
      that fuel label, or BLANK when the label has no row in that RTO-month. Blank means
      "not published", never zero.
    - ev_bov_plus_pure_published = Electric(BOV) + Pure EV (the project's BEV definition).
      Hybrids are kept separate. Blank only when neither label is published.
    - all_fuel_total_published: the sum over all fuel labels published for that RTO-month.
    - RTO-months with no source rows at all (33: KA45, KA46, KA57) are kept as rows with
      every value blank, source_rows = 0 and rto_has_rows_in_month = no.
    - No district is assigned. An RTO is not a district.

Default is verify-only: build in memory and compare with the recorded hash. Pass
--write to also save the output under data/processed/recreated/ (never overwrites).

Usage (from the project root):
    PYTHONPATH=src python -m evinfra.analysis.recreate_s26_vahan_rto_month [--write]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

LABEL = "RECREATED_FROM_OFFICIAL_SOURCE"
ROOT = Path(__file__).resolve().parents[3]
S24 = ROOT / "data" / "raw" / "S24_idp_vahan_registrations_by_fuel_type_2026-10-25.csv"
ORIGINAL = ROOT / "data" / "processed" / "S26_karnataka_ev_registrations_rto_month.csv"
SUMMARY = ROOT / "data" / "processed" / "S26_summary.json"
OUT_DIR = ROOT / "data" / "processed" / "recreated"
OUT_NAME = "S26_karnataka_ev_registrations_rto_month__recreated.csv"

STATE_NAME = "karnataka"
STATE_CODE = "29"
COLUMNS = [
    "month_end_date",
    "rto_code",
    "rto_name",
    "electric_bov",
    "pure_ev",
    "strong_hybrid_ev",
    "plug_in_hybrid_ev",
    "ev_bov_plus_pure_published",
    "all_fuel_total_published",
    "source_rows",
    "rto_has_rows_in_month",
]
BOV, PURE, STRONG_HYBRID, PLUGIN_HYBRID = (
    "Electric(BOV)",
    "Pure EV",
    "Strong Hybrid EV",
    "Plug-in Hybrid EV",
)


class RecreationError(ValueError):
    """Raised when the input breaks an assumption of the recreated method."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rto_number(code: str) -> int:
    if not code.startswith("KA") or not code[2:].isdigit():
        raise RecreationError(f"Unexpected Karnataka RTO code: {code!r}")
    return int(code[2:])


def read_karnataka_rows(s24: Path) -> list[dict[str, str]]:
    with s24.open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["state_name"].strip().lower() == STATE_NAME]
    if not rows:
        raise RecreationError("No Karnataka rows in S24")
    bad = {r["state_code"] for r in rows} - {STATE_CODE}
    if bad:
        raise RecreationError(f"Karnataka rows with unexpected state_code: {sorted(bad)}")
    return rows


def build(s24: Path = S24) -> tuple[bytes, dict]:
    """Return the S26 CSV bytes and a small build report."""
    rows = read_karnataka_rows(s24)
    names: dict[str, str] = {}
    values: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    for r in rows:
        code, month, label = r["rto_code"], r["date"], r["registration_type"]
        rto_number(code)
        if names.setdefault(code, r["rto"]) != r["rto"]:
            raise RecreationError(f"RTO {code} has more than one name in S24")
        cell = values[(month, code)]
        if label in cell:
            raise RecreationError(f"Duplicate S24 row for {code} {month} {label}")
        cell[label] = int(r["registrations"])

    months = sorted({month for month, _ in values})
    rtos = sorted(names, key=rto_number)

    def published(cell: dict[str, int], label: str) -> str:
        return str(cell[label]) if label in cell else ""

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    absent = []
    for code in rtos:
        for month in months:
            cell = values.get((month, code))
            if cell is None:
                absent.append((code, month))
                writer.writerow([month, code, names[code], "", "", "", "", "", "", "0", "no"])
                continue
            bev = (
                str(cell.get(BOV, 0) + cell.get(PURE, 0)) if (BOV in cell or PURE in cell) else ""
            )
            writer.writerow(
                [
                    month,
                    code,
                    names[code],
                    published(cell, BOV),
                    published(cell, PURE),
                    published(cell, STRONG_HYBRID),
                    published(cell, PLUGIN_HYBRID),
                    bev,
                    str(sum(cell.values())),
                    str(len(cell)),
                    "yes",
                ]
            )
    data = out.getvalue().encode("utf-8")
    absent_by_rto: dict[str, int] = defaultdict(int)
    for code, _ in absent:
        absent_by_rto[code] += 1
    report = {
        "karnataka_source_rows": len(rows),
        "rtos": len(rtos),
        "months": len(months),
        "first_month": months[0],
        "last_month": months[-1],
        "table_rows": len(rtos) * len(months),
        "rto_months_without_rows": len(absent),
        "rto_months_without_rows_by_rto": dict(absent_by_rto),
        "output_sha256": sha256_bytes(data),
    }
    return data, report


def recorded_hash(summary: Path = SUMMARY) -> str:
    return json.loads(summary.read_text(encoding="utf-8"))["output_sha256"]


def write_new(path: Path, data: bytes) -> str:
    """Create ``path``; never overwrite. Identical existing bytes count as done."""
    if path.exists():
        if path.read_bytes() == data:
            return "unchanged"
        raise RecreationError(f"{path} exists with different content; not overwriting")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)
    return "created"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--write", action="store_true", help=f"also save to {OUT_DIR.relative_to(ROOT)}/"
    )
    args = parser.parse_args(argv)

    data, report = build()
    expected = recorded_hash()
    report.update(
        {
            "label": LABEL,
            "input_s24_sha256": sha256_bytes(S24.read_bytes()),
            "recorded_sha256": expected,
            "recovered_file_sha256": sha256_bytes(ORIGINAL.read_bytes()),
            "matches_recorded": report["output_sha256"] == expected,
        }
    )
    if args.write:
        report["write_status"] = write_new(OUT_DIR / OUT_NAME, data)
    json.dump(report, sys.stdout, indent=2)
    print()
    return 0 if report["matches_recorded"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
