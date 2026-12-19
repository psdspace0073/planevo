"""Read-only repository scan for the data validity audit.

Writes to data/interim/validation/ only:
    repo_inventory.csv        every file (excluding .git, .venv, __pycache__, .ruff_cache,
                              .pytest_cache) with size and modification time (UTC)
    geography_mentions.csv    lines that mention Telangana-era or Karnataka terms
    raw_vs_register.csv       every file under data/raw/ against configs/source_register.csv:
                              register ID (by file-name prefix), recomputed SHA-256, whether
                              the hash appears in the register row, double extensions
    register_fields.csv       per register row: empty required fields and listed files missing

Nothing outside data/interim/validation/ is written. Standard library only.

    python src/evinfra/validation/repo_scan.py
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "interim" / "validation"
RAW = ROOT / "data" / "raw"
REGISTER = ROOT / "configs" / "source_register.csv"
SKIP_DIRS = {".git", ".venv", "__pycache__", ".ruff_cache", ".pytest_cache"}
TEXT_SUFFIXES = {".md", ".py", ".csv", ".json", ".toml", ".txt", ".yaml", ".yml"}
GEO_TERMS = re.compile(
    r"Telangana|TGREDCO|TGSPDCL|TGNPDCL|\bTS-|\bTG-|Hyderabad|Karnataka|BESCOM|Mysuru",
    re.IGNORECASE,
)
TELANGANA = re.compile(r"Telangana|TGREDCO|TGSPDCL|TGNPDCL|\bTS-|\bTG-|Hyderabad", re.IGNORECASE)
REQUIRED = [
    "source_url",
    "retrieved_at",
    "license_or_terms",
    "sha256",
    "status",
    "local_filename",
]
# Large raw data files whose text lines are data, not statements about the project.
GEO_SCAN_EXCLUDE = ("data/raw/", "data/interim/S16", "data/processed/", "data/interim/validation/")


def files() -> list[Path]:
    out = []
    for path in ROOT.rglob("*"):
        if path.is_file() and not SKIP_DIRS & set(path.relative_to(ROOT).parts):
            out.append(path)
    return sorted(out)


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write(name: str, rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    (OUT / name).write_text(buf.getvalue(), encoding="utf-8")


def inventory(all_files: list[Path]) -> list[dict]:
    rows = []
    for p in all_files:
        st = p.stat()
        rows.append(
            {
                "path": rel(p),
                "bytes": st.st_size,
                "modified_utc": datetime.fromtimestamp(st.st_mtime, UTC).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
            }
        )
    return rows


def geography(all_files: list[Path]) -> list[dict]:
    rows = []
    for p in all_files:
        r = rel(p)
        if p.suffix.lower() not in TEXT_SUFFIXES or r.startswith(GEO_SCAN_EXCLUDE):
            continue
        if r.startswith("_") or "manual inspection reports" in r:
            continue
        try:
            text = p.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if GEO_TERMS.search(line):
                rows.append(
                    {
                        "path": r,
                        "line": n,
                        "telangana_term": "yes" if TELANGANA.search(line) else "no",
                        "text": line.strip()[:300],
                    }
                )
    rows.extend(
        {"path": rel(p), "line": 0, "telangana_term": "filename", "text": p.name}
        for p in all_files
        if TELANGANA.search(p.name)
    )
    return rows


def register_rows() -> list[dict[str, str]]:
    with open(REGISTER, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def raw_vs_register(reg: list[dict[str, str]]) -> list[dict]:
    by_id = {r["dataset_id"]: r for r in reg}
    rows = []
    for p in sorted(RAW.rglob("*")):
        if not p.is_file():
            continue
        r = rel(p)
        top = p.relative_to(RAW).parts[0]
        m = re.match(r"(S\d+)_", top)
        rid = m.group(1) if m else ""
        digest = sha256(p)
        row = by_id.get(rid)
        reg_text = " ".join(row.values()) if row else ""
        name_listed = bool(row) and (
            p.name in row["local_filename"] or top in row["local_filename"]
        )
        hash_listed = digest in row["sha256"] if row else False
        manifest_hash = ""
        if p.parent != RAW and (p.parent / "manifest.json").exists() and p.suffix != ".json":
            manifest_hash = (
                "yes"
                if digest in (p.parent / "manifest.json").read_text(encoding="utf-8")
                else "no"
            )
        sidecar = Path(str(p) + ".manifest.json")
        if sidecar.exists():
            manifest_hash = "yes" if digest in sidecar.read_text(encoding="utf-8") else "no"
        suffixes = [s.lower() for s in p.suffixes]
        rows.append(
            {
                "path": r,
                "bytes": p.stat().st_size,
                "register_id": rid,
                "register_row_exists": "yes" if row else "no",
                "file_or_folder_named_in_register": "yes" if name_listed else "no",
                "sha256": digest,
                "sha256_in_register_row": "yes" if hash_listed else "no",
                "sha256_in_batch_or_sidecar_manifest": manifest_hash,
                "double_extension": "yes"
                if len(suffixes) >= 2 and suffixes[-1] == suffixes[-2]
                else "no",
                "register_mentions_name": "yes" if p.name in reg_text else "no",
            }
        )
    return rows


def register_fields(reg: list[dict[str, str]]) -> list[dict]:
    rows = []
    for r in reg:
        empty = [k for k in REQUIRED if not r.get(k, "").strip()]
        count = (r.get("row_count") or "").strip() or (r.get("feature_count") or "").strip()
        if not count:
            empty.append("row_count/feature_count")
        listed = re.findall(
            r"(?:data|configs)/[\w./ ()-]+?\.(?:csv|json|pdf|geojson|xlsx|html|pbf|zip|txt|md5|poly)",
            r["local_filename"],
        )
        missing = [f for f in listed if not (ROOT / f).exists()]
        rows.append(
            {
                "dataset_id": r["dataset_id"],
                "status": r["status"],
                "empty_fields": ";".join(empty),
                "licence": r["license_or_terms"][:120],
                "listed_files_missing": ";".join(missing),
            }
        )
    return rows


def main() -> int:
    all_files = files()
    reg = register_rows()
    write("repo_inventory.csv", inventory(all_files))
    write("geography_mentions.csv", geography(all_files))
    write("raw_vs_register.csv", raw_vs_register(reg))
    write("register_fields.csv", register_fields(reg))
    print(f"files: {len(all_files)}; outputs in {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
