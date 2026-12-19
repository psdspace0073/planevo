"""Validity checks for VAHAN-derived registration tables (standard library only).

Rows are dicts with at least: month_end_date (YYYY-MM-DD), rto_code, vehicle_class, count.
Counts are NEW registrations in a month (a flow), never a fleet (stock).

Functions return lists of problems (empty = pass) or small result dicts, so tests and the
audit report can use them. Rules that need a judgement are stated in their docstrings.

Command line (writes data/interim/validation/ only):
    python src/evinfra/validation/vahan_checks.py
        -> vahan_check_results.json, s35_cumulative_bev_rto_class_2022_2026.csv
"""

from __future__ import annotations

import csv
import io
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
VAL = ROOT / "data" / "interim" / "validation"
PHASE_A = RAW / "vahan" / "vahan_dashboard_ka_allfuel_class_month_2022-2026"
S35 = PROC / "S35_ka_bev_rto_class_month.csv"
S27 = RAW / "S27_idp_vahan_registrations_by_vehicle_class_2026-10-25.csv"
S01 = RAW / "S01_vahan_karnataka_ev_registrations_2022-2026.csv.csv"
S28_MONTHLY = PROC / "S28_ka_ev_monthly_state.csv"
SLICE_PARAMS = ROOT / "configs" / "planning_slice_parameters.json"
LAST_COMPLETE = "2026-09-30"
RTO_RE = re.compile(r"^KA\d{1,2}$")
CAR = "MOTOR CAR"
CABS = {"MOTOR CAB", "MAXI CAB", "LUXURY CAB"}
BEV_LABELS = {"ELECTRIC(BOV)", "PURE EV"}
HYBRID_LABELS = {"PLUG-IN HYBRID EV", "STRONG HYBRID EV"}


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- generic checks


def missing_columns(rows: list[dict], required: list[str]) -> list[str]:
    return [c for c in required if not rows or c not in rows[0]]


def bad_rto_codes(rows: list[dict], field: str = "rto_code") -> list[str]:
    return sorted({r[field] for r in rows if not RTO_RE.match(r[field])})


def negative_counts(rows: list[dict], field: str = "count") -> list[dict]:
    return [r for r in rows if int(r[field]) < 0]


def duplicate_keys(rows: list[dict], keys: tuple[str, ...]) -> list[tuple]:
    seen, dups = set(), []
    for r in rows:
        k = tuple(r[x] for x in keys)
        if k in seen:
            dups.append(k)
        seen.add(k)
    return dups


def month_gaps(rows: list[dict], first: str, last: str) -> dict[str, list[str]]:
    """Per RTO, months between first and last (inclusive) with no row at all.

    Only meaningful for tables that keep zero rows. S35 omits zero cells by design, so for
    S35 a "gap" means zero battery-EV registrations, not a missing month.
    """
    months = month_range(first, last)
    have: dict[str, set] = defaultdict(set)
    for r in rows:
        have[r["rto_code"]].add(r["month_end_date"])
    return {rto: [m for m in months if m not in got] for rto, got in sorted(have.items())}


def month_range(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last[:7]:
        out.append(month_end(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def month_end(y: int, m: int) -> str:
    days = [
        31,
        29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ]
    return f"{y:04d}-{m:02d}-{days[m - 1]:02d}"


def spikes(
    rows: list[dict], factor: float = 3.0, window: int = 3, min_count: int = 30
) -> list[dict]:
    """Flag RTO-class-months whose count exceeds `factor` x the median of the neighbouring
    months (up to `window` before and after, the month itself excluded; missing months count
    as 0 within the RTO's observed range). Only counts >= min_count are flagged, so small
    numbers (e.g. 2 after a run of 0s) are not reported as spikes. Rule chosen for this audit.
    """
    series: dict[tuple, dict[str, int]] = defaultdict(dict)
    for r in rows:
        series[(r["rto_code"], r["vehicle_class"])][r["month_end_date"]] = int(r["count"])
    out = []
    for (rto, vclass), s in series.items():
        months = month_range(min(s), max(s))
        values = [s.get(m, 0) for m in months]
        for i, v in enumerate(values):
            if v < min_count:
                continue
            nb = values[max(0, i - window) : i] + values[i + 1 : i + 1 + window]
            if nb and v > factor * max(statistics.median(nb), 1):
                out.append(
                    {
                        "rto_code": rto,
                        "vehicle_class": vclass,
                        "month_end_date": months[i],
                        "count": v,
                        "neighbour_median": statistics.median(nb),
                    }
                )
    return out


def car_cab_merged(classes: list[str]) -> bool:
    """True if one group mixes MOTOR CAR (mostly private) with cab classes (transport)."""
    upper = {c.upper() for c in classes}
    return CAR in upper and bool(upper & CABS)


def fuel_total_consistent(row: dict[str, str]) -> bool:
    """S01-style row: ELECTRIC(BOV) + PURE EV must equal Total (no double count)."""
    return int(row["ELECTRIC(BOV)"]) + int(row["PURE EV"]) == int(row["Total"])


def sum_by(rows: list[dict], keys: tuple[str, ...], field: str = "count") -> dict[tuple, int]:
    out: dict[tuple, int] = defaultdict(int)
    for r in rows:
        out[tuple(r[k] for k in keys)] += int(r[field])
    return dict(out)


def compare(a: dict, b: dict) -> dict:
    keys = set(a) | set(b)
    diffs = {k: (a.get(k, 0), b.get(k, 0)) for k in keys if a.get(k, 0) != b.get(k, 0)}
    return {
        "keys": len(keys),
        "equal": len(keys) - len(diffs),
        "differ": len(diffs),
        "max_abs_diff": max((abs(x - y) for x, y in diffs.values()), default=0),
        "net_diff_a_minus_b": sum(x - y for x, y in diffs.values()),
        "examples": sorted(diffs.items())[:5],
    }


# ---------------------------------------------------------------- loaders


def load_s35(path: Path = S35) -> list[dict]:
    return [
        {
            "month_end_date": r["month_end_date"],
            "rto_code": r["rto_code"],
            "vehicle_class": r["vehicle_class"],
            "count": r["bev_registrations"],
        }
        for r in read_csv(path)
    ]


def load_s27_ka(path: Path = S27) -> list[dict]:
    """S27 (India Data Portal): all fuels; registration_type holds the vehicle class."""
    out = []
    for r in read_csv(path):
        if r["state_name"] != "Karnataka":
            continue
        out.append(
            {
                "month_end_date": r["date"],
                "rto_code": r["rto_code"],
                "vehicle_class": r["registration_type"].upper(),
                "transport_group": r["vehicle_class"],
                "count": r["registrations"],
            }
        )
    return out


def load_phase_a(directory: Path = PHASE_A) -> tuple[list[dict], dict]:
    """Long rows from the Phase A all-fuel exports (zero cells kept), plus the manifest."""
    from evinfra.analysis import build_ka_ev_class_rto_month as s35b

    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for name, f in sorted(manifest["files"].items()):
        year = int(f["year"])
        for (month, vclass), v in s35b.read_export(directory / name).items():
            rows.append(
                {
                    "month_end_date": month_end(year, month),
                    "rto_code": f["rto_code"],
                    "vehicle_class": vclass,
                    "count": str(v),
                }
            )
    return rows, manifest


# ---------------------------------------------------------------- derived output


def cumulative_by_rto_class(rows: list[dict], last: str = LAST_COMPLETE) -> list[dict]:
    totals = sum_by([r for r in rows if r["month_end_date"] <= last], ("rto_code", "vehicle_class"))
    first = min(r["month_end_date"] for r in rows)
    return [
        {
            "rto_code": rto,
            "vehicle_class": vclass,
            "cumulative_bev_registrations": str(n),
            "period": f"{first[:7]} to {last[:7]}",
            "label": "cumulative registrations since 2022, an upper bound on active fleet, not stock",
        }
        for (rto, vclass), n in sorted(totals.items(), key=lambda kv: (int(kv[0][0][2:]), kv[0][1]))
    ]


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main() -> int:
    VAL.mkdir(parents=True, exist_ok=True)
    s35 = load_s35()
    results: dict = {
        "s35": {
            "rows": len(s35),
            "months": [
                min(r["month_end_date"] for r in s35),
                max(r["month_end_date"] for r in s35),
            ],
            "rtos": len({r["rto_code"] for r in s35}),
            "classes": sorted({r["vehicle_class"] for r in s35}),
            "bad_rto_codes": bad_rto_codes(s35),
            "negatives": len(negative_counts(s35)),
            "duplicate_keys": len(
                duplicate_keys(s35, ("month_end_date", "rto_code", "vehicle_class"))
            ),
            "spikes": spikes(s35),
        }
    }
    s28 = {r["month_end_date"]: int(r["bev"]) for r in read_csv(S28_MONTHLY)}
    s35_state = {k[0]: v for k, v in sum_by(s35, ("month_end_date",)).items()}
    results["s35"]["state_monthly_vs_s28"] = compare(
        s35_state, {k: v for k, v in s28.items() if k in s35_state or k <= LAST_COMPLETE}
    )
    params = json.loads(SLICE_PARAMS.read_text(encoding="utf-8"))
    results["slice_classes"] = {
        "classes": params["served_vehicle_type"]["vahan_classes"],
        "car_cab_merged": car_cab_merged(params["served_vehicle_type"]["vahan_classes"]),
    }
    results["s01_fuel_rows_consistent"] = {
        r[next(iter(r))]: fuel_total_consistent(r) for r in read_csv(S01)
    }
    (VAL / "s35_cumulative_bev_rto_class_2022_2026.csv").write_text(
        to_csv(cumulative_by_rto_class(s35)), encoding="utf-8"
    )
    if (PHASE_A / "manifest.json").exists():
        rows, manifest = load_phase_a()
        rows = [r for r in rows if r["month_end_date"] <= LAST_COMPLETE]
        s27 = load_s27_ka()
        key = ("month_end_date", "rto_code", "vehicle_class")
        # Only office-years present in Phase A are compared (the pull may be partial).
        have = {(f["rto_code"], f["year"]) for f in manifest["files"].values()}

        def fetched(r: dict) -> bool:
            return (r["rto_code"], r["month_end_date"][:4]) in have

        allfuel = sum_by(rows, key)
        s27_tot = sum_by([r for r in s27 if fetched(r)], key)
        results["phase_a"] = {
            "files": len(manifest["files"]),
            "offices_with_files": len({r for r, _ in have}),
            "rows_to_last_complete_month": len(rows),
            "bad_rto_codes": bad_rto_codes(rows),
            "negatives": len(negative_counts(rows)),
            "duplicate_keys": len(duplicate_keys(rows, key)),
            "month_gaps": {
                k: v for k, v in month_gaps(rows, "2022-01-31", LAST_COMPLETE).items() if v
            },
            "vs_s27_rto_class_month": compare(
                {k: v for k, v in allfuel.items() if v},
                {k: v for k, v in s27_tot.items() if v},
            ),
            "bev_exceeds_allfuel": [
                k
                for k, v in sum_by([r for r in s35 if fetched(r)], key).items()
                if v > allfuel.get(k, 0)
            ][:20],
        }
    (VAL / "vahan_check_results.json").write_text(
        json.dumps(results, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(
        json.dumps({k: v for k, v in results.items() if k != "s35"}, indent=2, default=str)[:3000]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
