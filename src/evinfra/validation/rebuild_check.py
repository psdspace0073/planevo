"""Rebuild every derived dataset in an isolated copy and compare it byte-for-byte with the repo.

The repository is never written to: src/, configs/, data/raw/, data/processed/, the
non-validation part of data/interim/, outputs/ and docs/submission/ are copied to
data/interim/validation/rebuild_workspace/, every builder is run there with --force (in
dependency order), and the rebuilt files are compared with the originals by SHA-256 and
size. Line endings are normalised (CRLF to LF) for files under docs/ only, as git may
check those out with CRLF.

Writes data/interim/validation/rebuild_check.json (and .log). The workspace is deleted at
the end unless --keep is given. Standard library only (S31 also needs pdfplumber, which is
installed in .venv as the project's optional 'pdf' extra).

    python src/evinfra/validation/rebuild_check.py [--keep]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VAL = ROOT / "data" / "interim" / "validation"
WS = VAL / "rebuild_workspace"
COPY = [
    "src",
    "configs",
    "pyproject.toml",
    "data/raw",
    "data/processed",
    "outputs",
    "docs/submission",
]
STEPS = [
    ("S09", "src/evinfra/analysis/build_district_table.py", ["--force"]),
    ("S11/S12", "src/evinfra/analysis/build_charger_inventory.py", ["--force"]),
    ("S18/S19", "src/evinfra/analysis/build_bee_inventory.py", ["--force"]),
    ("S23", "src/evinfra/analysis/build_osm_karnataka_layers.py", ["--force"]),
    ("S26", "src/evinfra/analysis/build_ka_ev_registrations.py", ["--force"]),
    ("S28", "src/evinfra/analysis/analyse_ka_ev_registrations.py", ["--force"]),
    ("S31", "src/evinfra/analysis/verify_rto_district_grouping.py", []),
    ("S35", "src/evinfra/analysis/build_ka_ev_class_rto_month.py", ["--force"]),
    ("S32", "src/evinfra/analysis/reconcile_ka_registration_totals.py", ["--force"]),
    ("evidence", "src/evinfra/analysis/build_evidence_package.py", ["--force"]),
    ("slice", "src/evinfra/scoring/build_karnataka_planning_slice.py", ["--force"]),
    ("sensitivity", "src/evinfra/scoring/run_planning_slice_sensitivity.py", []),
]
COMPARE = ["data/processed", "outputs/reports", "docs/submission"]


def digest(path: Path, normalise: bool) -> str:
    data = path.read_bytes()
    if normalise:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def snapshot(base: Path) -> dict[str, str]:
    out = {}
    for sub in COMPARE:
        for p in sorted((base / sub).rglob("*")):
            if p.is_file():
                rel = p.relative_to(base).as_posix()
                out[rel] = digest(p, rel.startswith("docs/"))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args(argv)
    if WS.exists():
        shutil.rmtree(WS)
    for item in COPY:
        src = ROOT / item
        dst = WS / item
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, dst)
    interim = WS / "data" / "interim"
    interim.mkdir(parents=True, exist_ok=True)
    for p in (ROOT / "data" / "interim").iterdir():
        if p.is_file():
            shutil.copy2(p, interim / p.name)
    before = snapshot(ROOT)
    python = sys.executable
    log, steps = [], []
    for name, script, extra in STEPS:
        t0 = time.time()
        proc = subprocess.run(
            [python, "-P", script, *extra],
            check=False,
            cwd=WS,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={
                **os.environ,
                "PYTHONPATH": str(WS / "src"),
                "PYTHONIOENCODING": "utf-8",
            },
        )
        steps.append({"step": name, "exit": proc.returncode, "seconds": round(time.time() - t0, 1)})
        log.append(
            f"== {name} exit {proc.returncode}\n{proc.stdout[-3000:]}\n{proc.stderr[-3000:]}"
        )
    after = snapshot(WS)
    differ = sorted(k for k in before if k in after and before[k] != after[k])
    missing = sorted(k for k in before if k not in after)
    extra = sorted(k for k in after if k not in before)
    result = {
        "steps": steps,
        "files_compared": len([k for k in before if k in after]),
        "identical": len([k for k in before if after.get(k) == before[k]]),
        "differ": differ,
        "missing_in_rebuild": missing,
        "new_in_rebuild": extra,
    }
    (VAL / "rebuild_check.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (VAL / "rebuild_check.log").write_text("\n".join(log), encoding="utf-8")
    if not args.keep:
        shutil.rmtree(WS)
    print(json.dumps(result, indent=2))
    return 0 if not differ and all(s["exit"] == 0 for s in steps) else 1


if __name__ == "__main__":
    raise SystemExit(main())
