"""Publish the open-licence data files as GitHub Release assets and write the download index the site reads.

    python scripts/publish_data.py              # upload missing files, then write outputs/web/data_downloads.json
    python scripts/publish_data.py --dry-run    # list what would be uploaded; write the index only

Which files: configs/data_release.json (a source ID set to true publishes every file the source register lists
for it; a list publishes only those files). Every register row appears in the index: published sources with their
files, size and SHA-256; the rest with a link to the publisher. To add data: put the file in data/, list it in
configs/source_register.csv, add its source ID here, and run this script. Needs the GitHub CLI (gh), logged in.
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "configs/source_register.csv"
RELEASE = ROOT / "configs/data_release.json"
INDEX = ROOT / "outputs/web/data_downloads.json"


def register_files(field: str) -> list[str]:
    """Paths named in a register row's local_filename: ';'-separated paths or globs; '.manifest.json' companions added."""
    out: list[str] = []
    for part in (p.strip() for p in field.split(";")):
        if not part or " " in part:  # prose such as "manifest: same name + .manifest.json"
            continue
        for f in sorted(glob.glob(str(ROOT / part))) if "*" in part else [str(ROOT / part)]:
            rel = Path(f).relative_to(ROOT).as_posix()
            if Path(f).is_file() and rel not in out:
                out.append(rel)
    for rel in list(out):
        if (ROOT / f"{rel}.manifest.json").is_file() and f"{rel}.manifest.json" not in out:
            out.append(f"{rel}.manifest.json")
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


PREVIEW_ROWS, PREVIEW_COLS, CELL = 5, 8, 80


def _cell(v) -> str:
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= CELL else s[: CELL - 1] + "…"


def _table(records: list[dict]) -> dict:
    cols: list[str] = []
    for r in records:
        cols += [k for k in r if k not in cols]
    cols = cols[:PREVIEW_COLS]
    return {"columns": cols, "rows": [[_cell(r.get(c, "")) for c in cols] for r in records]}


def preview(path: Path) -> dict | None:
    """The first rows of a published file for the site's card preview: a table for CSV, GeoJSON and JSON, lines for text."""
    ext = path.name.lower()
    try:
        if ext.endswith(".csv"):
            with path.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                return _table([row for _, row in zip(range(PREVIEW_ROWS), reader)]) if reader.fieldnames else None
        if ext.endswith((".json", ".geojson")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("features"), list):
                return _table([{"geometry": (f.get("geometry") or {}).get("type", ""), **(f.get("properties") or {})} for f in data["features"][:PREVIEW_ROWS]])
            rows = data if isinstance(data, list) else next((v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict)), None)
            if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                return _table(rows[:PREVIEW_ROWS])
            if isinstance(data, dict):  # a summary or manifest: one row per top-level field
                return {"columns": ["field", "value"], "rows": [[k, _cell(v)] for k, v in list(data.items())[:12]]}
            return None
        if ext.endswith((".txt", ".md5", ".poly")):
            with path.open(encoding="utf-8", errors="replace") as f:
                return {"lines": [_cell(line.rstrip("\n")) for _, line in zip(range(8), f)]}
    except (UnicodeDecodeError, json.JSONDecodeError, csv.Error):
        return None
    return None  # PDF, raster, PBF, HTML: no preview


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def build_index(rows: list[dict], cfg: dict) -> tuple[dict, list[Path]]:
    base = f"https://github.com/{cfg['repo']}/releases/download/{cfg['tag']}/"
    chosen, sources, uploads = cfg["sources"], {}, []
    for r in rows:
        sid = r["dataset_id"].strip()
        s = sources.setdefault(sid, {"id": sid, "name": r["dataset_name"], "publisher": r["publisher"], "licence": r["license_or_terms"],
                                     "source_url": r["source_url"], "format": r["format"], "geography": r["geography"], "period": r["period"],
                                     "retrieved_at": r["retrieved_at"], "status": r["status"], "limitations": r["limitations"], "files": []})
        pick = chosen.get(sid)
        files = register_files(r["local_filename"]) if pick else []
        if isinstance(pick, list):
            files = [f for f in files if f in pick or f.removesuffix(".manifest.json") in pick]
        for rel in files:
            p = ROOT / rel
            s["files"].append({"name": p.name, "bytes": p.stat().st_size, "sha256": sha256(p), "url": base + p.name, "preview": preview(p)})
            uploads.append(p)
    names = [p.name for p in uploads]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:  # release assets are flat: two files with one name would overwrite each other
        raise SystemExit(f"duplicate file names across sources: {sorted(dupes)}")
    missing = sorted(set(chosen) - set(sources))
    if missing:
        raise SystemExit(f"configs/data_release.json names sources not in the register: {missing}")
    unconfirmed, withheld = set(cfg.get("unconfirmed_terms", [])), cfg.get("withheld", {})
    if unconfirmed - set(chosen) or set(withheld) & set(chosen):
        raise SystemExit("unconfirmed_terms must be chosen sources, and a withheld source cannot be chosen")
    for s in sources.values():
        if chosen.get(s["id"]) and not s["files"]:
            raise SystemExit(f"{s['id']} is chosen for release but none of its files is held locally")
        s["terms_confirmed"] = bool(s["files"]) and s["id"] not in unconfirmed
        s["note"] = None if s["files"] else withheld.get(s["id"], "No file is held in this project. Get it from the publisher.")
    index = {"release": {"repo": cfg["repo"], "tag": cfg["tag"], "url": f"https://github.com/{cfg['repo']}/releases/tag/{cfg['tag']}"},
             "files": len(uploads), "bytes": sum(p.stat().st_size for p in uploads), "sources": list(sources.values())}
    return index, uploads


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="upload nothing; write the index only")
    args = ap.parse_args()
    cfg = json.loads(RELEASE.read_text(encoding="utf-8"))
    rows = list(csv.DictReader(REGISTER.open(encoding="utf-8-sig")))
    index, uploads = build_index(rows, cfg)
    if not args.dry_run:
        repo, tag = cfg["repo"], cfg["tag"]
        try:
            have = {a["name"]: a["size"] for a in json.loads(gh("release", "view", tag, "-R", repo, "--json", "assets"))["assets"]}
        except subprocess.CalledProcessError:
            gh("release", "create", tag, "-R", repo, "--title", f"Planevo data {tag.removeprefix('data-')}", "--notes", cfg["release_notes"])
            have = {}
        todo = [p for p in uploads if have.get(p.name) != p.stat().st_size]
        for i, p in enumerate(todo, 1):
            print(f"upload {i}/{len(todo)}  {p.name}  ({p.stat().st_size / 1e6:.1f} MB)", flush=True)
            gh("release", "upload", tag, "-R", repo, str(p), "--clobber")
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{index['files']} files, {index['bytes'] / 1e6:.0f} MB in {sum(1 for s in index['sources'] if s['files'])} of "
          f"{len(index['sources'])} sources; index written to {INDEX.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
