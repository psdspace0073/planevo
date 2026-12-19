"""Prediction archive and drift monitor (register H5/H7).

Collects every committed version of outputs/prediction/demand_forecast.json and requirements.json from git
history, plus the current working-tree outputs, into one archive with: snapshot time (commit date, or
'working tree'), engine configuration hash, input dataset hashes, forecast horizon, statewide and unit
predictions, region-state counts and decision lead time. Drift is reported only where it is measurable:

  input-data drift          changed input hashes between consecutive snapshots
  model or rule change      configuration hash changes and the selected model
  registration pattern      observed statewide series revised for months both snapshots observed
  spatial distribution      change in unit trailing shares (sum of absolute differences)
  demand forecast error     earlier P50 vs later observed months (needs a later observed end)
  utilisation / reliability unavailable: no charger session or status time series is held

    PYTHONPATH=src python -m evinfra.prediction.prediction_archive          # writes outputs/archive/prediction_archive.json
    PYTHONPATH=src python -m evinfra.prediction.prediction_archive --check
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import Any

from evinfra.prediction import common as C

OUT = "outputs/archive/prediction_archive.json"
FC = "outputs/prediction/demand_forecast.json"
RQ = "outputs/prediction/requirements.json"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=C.ROOT, capture_output=True, check=True, text=True, encoding="utf-8").stdout


def snapshot(label: str, when: str, fc: dict, rq: dict | None) -> dict[str, Any]:
    sw = fc["statewide"]
    units = fc["district_units"]["units"]
    du = (rq or {}).get("district_units", {})
    lead = None
    if du.get("rows"):
        lead = du["rows"][0]["shortage"]["car"].get("lead_time_months")
    return {
        "snapshot": label, "time": when,
        "config_sha256": fc["provenance"]["config_sha256"],
        "inputs_sha256": fc["provenance"]["inputs_sha256"],
        "observed_start": sw["observed"][0]["month"], "observed_end": sw["observed"][-1]["month"],
        "forecast_horizon_end": sw["forecast"][-1]["month"],
        "selected_model": sw["selected_model"],
        "observed": {o["month"]: o.get("value", o.get("bev")) for o in sw["observed"]},
        "statewide_p50": {f["month"]: f["p50"] for f in sw["forecast"]},
        "next_12_p50_total": C.rnd(sum(f["p50"] for f in sw["forecast"][:12]), 1),
        "unit_trailing_share": {k: v["trailing_share"] for k, v in units.items()},
        "unit_next_12_p50": {k: v["next_12_months_p50"] for k, v in units.items()},
        "region_state_counts": du.get("region_state_counts"),
        "lead_time_months": lead,
    }


def drift(a: dict, b: dict) -> dict[str, Any]:
    ia, ib = a["inputs_sha256"], b["inputs_sha256"]
    common = sorted(set(a["observed"]) & set(b["observed"]))
    revised = {m: [a["observed"][m], b["observed"][m]] for m in common if a["observed"][m] != b["observed"][m]}
    later = [m for m in a["statewide_p50"] if m in b["observed"] and m not in a["observed"]]
    err = None
    if later:
        ape = [abs(b["observed"][m] - a["statewide_p50"][m]) / b["observed"][m] for m in later if b["observed"][m]]
        err = {"months": later, "mape": C.rnd(sum(ape) / len(ape), 4) if ape else None}
    units = set(a["unit_trailing_share"]) & set(b["unit_trailing_share"])
    return {
        "from": a["snapshot"], "to": b["snapshot"],
        "input_data_drift": {"changed": sorted(k for k in set(ia) & set(ib) if ia[k] != ib[k]),
                             "added": sorted(set(ib) - set(ia)), "removed": sorted(set(ia) - set(ib))},
        "model_or_rule_change": {"config_changed": a["config_sha256"] != b["config_sha256"],
                                 "selected_model": [a["selected_model"], b["selected_model"]]},
        "registration_pattern": {"months_compared": len(common), "months_revised": revised},
        "prediction_change": {"next_12_p50_total": [a["next_12_p50_total"], b["next_12_p50_total"]],
                              "region_state_counts": [a["region_state_counts"], b["region_state_counts"]],
                              "lead_time_months": [a["lead_time_months"], b["lead_time_months"]]},
        "spatial_distribution": {"units_compared": len(units),
                                 "sum_abs_share_change": C.rnd(sum(abs(a["unit_trailing_share"][u] - b["unit_trailing_share"][u]) for u in units), 6)},
        "demand_forecast_error": err or "not measurable: the later snapshot observes no month the earlier one forecast",
        "charger_utilisation_change": "unavailable: no per-charger session or energy time series is held",
        "infrastructure_reliability_change": "unavailable: no timestamped operational-status history is held",
    }


def build() -> dict[str, Any]:
    snaps = []
    for line in reversed(git("log", "--format=%h %cI", "--", FC).split("\n")):
        if not line.strip():
            continue
        rev, when = line.split()
        fc = json.loads(git("show", f"{rev}:{FC}"))
        try:
            rq = json.loads(git("show", f"{rev}:{RQ}"))
        except subprocess.CalledProcessError:
            rq = None
        snaps.append(snapshot(rev, when, fc, rq))
    cur_fc = json.loads((C.ROOT / FC).read_text(encoding="utf-8"))
    cur_rq = json.loads((C.ROOT / RQ).read_text(encoding="utf-8"))
    snaps.append(snapshot("working tree", "uncommitted", cur_fc, cur_rq))
    return {
        "title": "Prediction archive and drift monitor (H5/H7)",
        "snapshots": snaps,
        "drift": [drift(snaps[i], snaps[i + 1]) for i in range(len(snaps) - 1)],
        "backtesting_status": ("Every snapshot observes 2022-01 to " + snaps[-1]["observed_end"] + "; realised forecast error is first measurable "
                               "when a snapshot observes a later month (2026-10 onward). Within-sample backtests remain in demand_forecast.json."),
        "sources_not_available": ["saved browser scenario snapshots (held in the user's browser only)", "CPO session or status records (A14, A15, C10)"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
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
