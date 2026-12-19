"""RECREATED_FROM_OFFICIAL_SOURCE: rebuild both S28 tables from S26.

This is NOT the original S28 builder. The original script was never recovered (see
data/metadata/karnataka_source_inventory.csv, row K36). This recreation was written on
2026-11-30 and is accepted only because both outputs are byte-identical to the
recovered S28 files, whose SHA-256 values are recorded in data/processed/S28_summary.json.

The original S28 summary lists three inputs: S26, S27 and ka_rto_district_crosswalk.csv
(not recovered; all 67 RTOs recorded as unresolved). Neither S28 table has a district
column, and S27 is used only in the summary's consistency check. Both tables are
therefore fully determined by S26, and this recreation reads nothing else. No RTO is
assigned to a district.

Inputs (read-only):
    S26 bytes, by default rebuilt in memory from S24 by
    recreate_s26_vahan_rto_month (the full chain from the official source).
    Use --from-recovered-s26 to read data/processed/S26_... instead.

Outputs:
    S28_ka_ev_monthly_state.csv  one row per month (57): statewide sums over the 67 RTOs.
    S28_ka_ev_annual_rto.csv     one row per year x RTO (5 x 67 = 335).

KNOWN LIMITATION, kept on purpose so that the bytes match:
    The statewide and annual sums count a blank S26 cell (fuel label not published, or
    RTO-month absent) as 0. For example, pure_ev is 0 in the 2022 monthly rows, whereas
    S26 leaves those cells blank. Read 0 in these sums as "nothing published", not as an
    observed zero. Use rtos_without_rows (monthly) and months_with_rows (annual) to see
    coverage. year_complete_in_source means that the source has all 12 calendar months
    for that year (2026 has 9). It does NOT mean that this RTO has rows in every month.

Default is verify-only. Pass --write to save outputs under data/processed/recreated/
(never overwrites).

Usage (from the project root):
    PYTHONPATH=src python -m evinfra.analysis.recreate_s28_vahan_aggregates [--write]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

from evinfra.analysis import recreate_s26_vahan_rto_month as s26r

LABEL = s26r.LABEL
ROOT = s26r.ROOT
PROCESSED = ROOT / "data" / "processed"
RECOVERED_S26 = s26r.ORIGINAL
SUMMARY = PROCESSED / "S28_summary.json"
OUT_DIR = s26r.OUT_DIR
MONTHLY = "S28_ka_ev_monthly_state.csv"
ANNUAL = "S28_ka_ev_annual_rto.csv"
OUT_NAMES = {MONTHLY: "S28_ka_ev_monthly_state__recreated.csv", ANNUAL: "S28_ka_ev_annual_rto__recreated.csv"}
REPORT_NAME = "S26_S28_recreation_report.json"

MONTHLY_COLUMNS = [
    "month_end_date",
    "bev",
    "electric_bov",
    "pure_ev",
    "strong_hybrid_ev",
    "plug_in_hybrid_ev",
    "all_fuel_total",
    "rtos_with_rows",
    "rtos_without_rows",
]
ANNUAL_COLUMNS = [
    "year",
    "rto_code",
    "rto_name",
    "months_in_source",
    "months_with_rows",
    "year_complete_in_source",
    "bev",
    "hybrids",
    "all_fuel_total",
    "bev_share_of_all_fuel",
    "share_of_state_bev",
]


def _sum0(rows: list[dict[str, str]], column: str) -> int:
    """Sum of published values; a blank cell adds nothing (see KNOWN LIMITATION)."""
    return sum(int(r[column]) for r in rows if r[column] != "")


def _csv(columns: list[str], rows: list[list]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def build(s26_bytes: bytes) -> dict[str, bytes]:
    """Return {output name: CSV bytes} for both S28 tables."""
    s26 = list(csv.DictReader(io.StringIO(s26_bytes.decode("utf-8"))))
    if not s26 or list(s26[0]) != s26r.COLUMNS:
        raise s26r.RecreationError("S26 input does not have the expected columns")
    months = sorted({r["month_end_date"] for r in s26})
    rtos: list[str] = []
    names: dict[str, str] = {}
    for r in s26:
        if r["rto_code"] not in names:
            rtos.append(r["rto_code"])
            names[r["rto_code"]] = r["rto_name"]
    by_month: dict[str, list[dict[str, str]]] = {m: [] for m in months}
    for r in s26:
        by_month[r["month_end_date"]].append(r)

    monthly = []
    for m in months:
        rs = by_month[m]
        monthly.append(
            [
                m,
                _sum0(rs, "ev_bov_plus_pure_published"),
                _sum0(rs, "electric_bov"),
                _sum0(rs, "pure_ev"),
                _sum0(rs, "strong_hybrid_ev"),
                _sum0(rs, "plug_in_hybrid_ev"),
                _sum0(rs, "all_fuel_total_published"),
                sum(r["rto_has_rows_in_month"] == "yes" for r in rs),
                sum(r["rto_has_rows_in_month"] == "no" for r in rs),
            ]
        )

    years = sorted({m[:4] for m in months})
    annual = []
    for y in years:
        year_months = [m for m in months if m[:4] == y]
        year_rows = [r for m in year_months for r in by_month[m]]
        state_bev = _sum0(year_rows, "ev_bov_plus_pure_published")
        for code in rtos:
            rs = [r for r in year_rows if r["rto_code"] == code]
            bev = _sum0(rs, "ev_bov_plus_pure_published")
            hybrids = _sum0(rs, "strong_hybrid_ev") + _sum0(rs, "plug_in_hybrid_ev")
            all_fuel = _sum0(rs, "all_fuel_total_published")
            annual.append(
                [
                    y,
                    code,
                    names[code],
                    len(year_months),
                    sum(r["rto_has_rows_in_month"] == "yes" for r in rs),
                    "yes" if len(year_months) == 12 else "no",
                    bev,
                    hybrids,
                    all_fuel,
                    f"{bev / all_fuel:.4f}" if all_fuel else "",
                    f"{bev / state_bev:.4f}" if state_bev else "",
                ]
            )
    return {MONTHLY: _csv(MONTHLY_COLUMNS, monthly), ANNUAL: _csv(ANNUAL_COLUMNS, annual)}


def recorded_hashes(summary: Path = SUMMARY) -> dict[str, str]:
    return json.loads(summary.read_text(encoding="utf-8"))["outputs_sha256"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--write", action="store_true", help=f"also save to {OUT_DIR.relative_to(ROOT)}/"
    )
    parser.add_argument(
        "--from-recovered-s26",
        action="store_true",
        help="read the recovered S26 file instead of rebuilding S26 from S24",
    )
    args = parser.parse_args(argv)

    if args.from_recovered_s26:
        s26_bytes, s26_source = RECOVERED_S26.read_bytes(), str(RECOVERED_S26.relative_to(ROOT))
        s26_report = None
    else:
        s26_bytes, s26_report = s26r.build()
        s26_source = "rebuilt in memory from S24 by recreate_s26_vahan_rto_month"
    s26_expected = s26r.recorded_hash()
    outputs = build(s26_bytes)
    expected = recorded_hashes()

    report: dict = {
        "label": LABEL,
        "recreated_on": "2026-11-30",
        "s26_input": s26_source,
        "s26": {
            "output_sha256": s26r.sha256_bytes(s26_bytes),
            "recorded_sha256": s26_expected,
            "matches_recorded": s26r.sha256_bytes(s26_bytes) == s26_expected,
        },
        "s28": {},
        "known_limitations": [
            "S28 sums count blank (not published) S26 cells as 0; kept to match the recovered bytes.",
            "year_complete_in_source refers to calendar months in the source, not RTO coverage.",
            "No district results: the RTO-to-district crosswalk is not recovered (67/67 unresolved).",
            "Not the original builders; byte-identical output does not prove identical internals.",
        ],
    }
    if s26_report:
        report["s26"]["build"] = s26_report
        report["s26"]["input_s24_sha256"] = s26r.sha256_bytes(s26r.S24.read_bytes())
    for name, data in outputs.items():
        report["s28"][name] = {
            "output_sha256": s26r.sha256_bytes(data),
            "recorded_sha256": expected[name],
            "recovered_file_sha256": s26r.sha256_bytes((PROCESSED / name).read_bytes()),
            "matches_recorded": s26r.sha256_bytes(data) == expected[name],
        }
    ok = report["s26"]["matches_recorded"] and all(
        v["matches_recorded"] for v in report["s28"].values()
    )
    report["all_match"] = ok

    if args.write:
        if not ok:
            raise s26r.RecreationError("Hash mismatch; refusing to write recreated outputs")
        written = {s26r.OUT_NAME: s26r.write_new(OUT_DIR / s26r.OUT_NAME, s26_bytes)}
        for name, data in outputs.items():
            written[OUT_NAMES[name]] = s26r.write_new(OUT_DIR / OUT_NAMES[name], data)
        report_bytes = (json.dumps(report, indent=2) + "\n").encode("utf-8")
        written[REPORT_NAME] = s26r.write_new(OUT_DIR / REPORT_NAME, report_bytes)
        report["write_status"] = written
    json.dump(report, sys.stdout, indent=2)
    print()
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
