"""Build the self-contained website: one page, one database file, opens by double-click or from any static host.

    python scripts/build_site.py            # writes dist/
    python scripts/build_site.py --check    # rebuilds in memory and compares with dist/ (exit 1 on difference)

dist/
  index.html          the whole site (every module, both maps, the scenario workspace)
  voltplan-data.js    the single database: every outputs/ file the site reads, with its SHA-256
  app.bundle.js       all ES modules bundled into one classic script (file:// cannot load ES modules)
  src/*.css, public/images/*

Stadia street tiles for everyone: put a Stadia Maps API key in outputs/maps/basemap_config.js (gitignored; copy
src/maps/basemap_config.example.js) and rebuild. The key is built into dist/, so the BEE map shows Stadia tiles
wherever the folder is opened or hosted; without it, only localhost and Stadia-registered domains get them.

The database is generated from outputs/ and nothing in outputs/ is written. The data files to include are found
by scanning index.html and src/ for "outputs/..." references, so a new module's data is picked up automatically.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
MARKER = ".voltplan-build"  # dist/ is only ever replaced if this builder created it
ASSETS = ["src/styles.css", "src/scenario-workspace.css", "src/design-system.css", "src/scalability-roadmap.css", "public/images/ev-charging-hero.jpg",
          "public/fonts/inter-latin-wght-normal.woff2", "public/fonts/space-grotesk-latin-wght-normal.woff2"]  # brand fonts (SIL OFL 1.1, NOTICE.md)
OUTPUT_REF = re.compile(r"""["'(]/?(outputs/[^"'()\s*]+\.(?:json|geojson|html|csv))["')]""")
IMPORT = re.compile(r'^import \{([^}]*)\} from "([^"]+)";\s*$', re.M)
EXPORT_DECL = re.compile(r"^export (async function\*?|function\*?|const|let|class) ([A-Za-z_$][\w$]*)", re.M)
# The BEE map optionally loads a local Stadia key file; inside the single-file site that request would only 404,
# so the tag is replaced by the key itself (when one is configured) or removed.
STRIP_FROM_MAPS = '<script src="basemap_config.js"></script>'
# Assembly Constituency outlines (S70, K-GIS) stay out of dist/: the licence is non-commercial and does not clearly allow
# redistribution. The map layer is shown as unavailable there. Remove this only after KSRSAC confirms permission.
# Private builds only: EVINFRA_DIST_INCLUDE_ASSEMBLY=1 (environment or the gitignored .env) or --include-assembly keeps them, for a
# copy that is not shared or committed. The default stays excluded, and --exclude-assembly forces it for a copy that will be shared.
BUNDLE, RESTRICTED_LAYER = "outputs/dynamic/engine_bundle.json", "assembly_constituencies"
KEY_FILE = ROOT / "outputs" / "maps" / "basemap_config.js"  # gitignored; format in src/maps/basemap_config.example.js
HOW_TO_OPEN = """Planevo - Karnataka EV charging infrastructure planning (self-contained site)

Open:   double-click index.html (Chrome, Edge or Firefox). No install, server or internet needed.
Share:  send this whole folder (zip it), or upload it unchanged to any static host
        (GitHub Pages, Netlify, Vercel, S3, an intranet web server); index.html is the one link.

Contents
  index.html        the site: every module, both charger maps, the five-phase scenario workspace
  voltplan-data.js  the single database every module reads (all data files, with SHA-256 of each source)
  app.bundle.js     the application code
  src/, public/     styles and the hero image

Internet is used for one thing: Stadia street tiles behind the BEE map and the workspace map. If this folder was built with a Stadia API
key they load everywhere (from disk or any web address); otherwise only on localhost or a domain registered with
Stadia Maps. Wherever they cannot load (no key, offline) both maps draw their built-in road map (OpenStreetMap major
roads, cities and towns) instead. Nothing else needs a network connection.

Scenarios you save are kept in this browser only (localStorage); use Export JSON in the workspace to keep them.
Rebuild from the repository with: python scripts/build_site.py
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def module_scripts(html: str) -> list[str]:
    return re.findall(r'<script type="module" src="([^"]+)"></script>', html)


def data_files(html: str) -> list[str]:
    texts = [html] + [p.read_text(encoding="utf-8") for p in sorted((ROOT / "src").rglob("*.js"))]
    found = sorted({m for t in texts for m in OUTPUT_REF.findall(t)})
    missing = [f for f in found if not (ROOT / f).is_file()]
    if missing:
        raise SystemExit(f"referenced data files are missing: {missing}")
    return found


def stadia_key() -> str:
    """The Stadia key from outputs/maps/basemap_config.js, or "" when none is configured."""
    if not KEY_FILE.is_file():
        return ""
    m = re.search(r"""stadiaApiKey\s*:\s*["']([^"']*)["']""", KEY_FILE.read_text(encoding="utf-8"))
    key = m.group(1).strip() if m else ""
    if key and not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", key):  # it is written into a page: plain key characters only
        raise SystemExit(f"{KEY_FILE}: stadiaApiKey has unexpected characters; paste only the key")
    return key


ENV_FILE = ROOT / ".env"  # gitignored; the same file scripts/serve_local.py reads


def gemini_config() -> dict[str, str] | None:
    """GEMINI_API_KEY and EVINFRA_GEMINI_MODEL from the environment or .env (the environment wins), or None.

    Built into dist/voltplan-data.js so the planning assistant reaches Gemini from the page with no server and no prompt.
    dist/ is gitignored; anyone given a copy of dist/ can read this key. The key is never printed."""
    import os
    vals = {}
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            name, eq, value = line.strip().removeprefix("export ").partition("=")
            if eq and name.strip() in ("GEMINI_API_KEY", "EVINFRA_GEMINI_MODEL"):
                vals[name.strip()] = value.strip().strip("\"'")
    key = (os.environ.get("GEMINI_API_KEY") or vals.get("GEMINI_API_KEY", "")).strip()
    model = (os.environ.get("EVINFRA_GEMINI_MODEL") or vals.get("EVINFRA_GEMINI_MODEL", "")).strip()
    if not key or not model:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{20,200}", key):  # written into a script: plain key characters only
        raise SystemExit(f"{ENV_FILE}: GEMINI_API_KEY has unexpected characters; paste only the key")
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,80}", model):
        raise SystemExit(f"{ENV_FILE}: EVINFRA_GEMINI_MODEL has unexpected characters")
    return {"key": key, "model": model}


def include_assembly() -> bool:
    """True when this machine's .env or environment opts in to keeping the S70 outlines in dist/ (private builds only)."""
    import os
    v = os.environ.get("EVINFRA_DIST_INCLUDE_ASSEMBLY")
    if v is None and ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            name, eq, value = line.strip().removeprefix("export ").partition("=")
            if eq and name.strip() == "EVINFRA_DIST_INCLUDE_ASSEMBLY":
                v = value.strip().strip("\"'")
    return (v or "").lower() in ("1", "true", "yes")


def build_database(files: list[str], key: str = "", gemini: dict[str, str] | None = None, keep_restricted: bool = False) -> str:
    db = {"format": "voltplan-db/1", "sha256": {}, "files": {}}
    key_tag = f'<script>window.EVINFRA_BASEMAP_CONFIG={{stadiaApiKey:"{key}"}};</script>' if key else ""
    for rel in files:
        raw = (ROOT / rel).read_bytes()
        db["sha256"][rel] = sha256(raw)  # hash of the source file in outputs/, before any change below
        text = raw.decode("utf-8")
        if rel.endswith(".html"):
            text = text.replace(STRIP_FROM_MAPS, key_tag)
        if rel.endswith((".json", ".geojson")):
            data = json.loads(text)  # fail the build on a corrupt data file rather than in the browser
            if rel == BUNDLE and data.get(RESTRICTED_LAYER) and not keep_restricted:
                data[RESTRICTED_LAYER] = None
                text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        db["files"][rel] = text
    body = json.dumps(db, ensure_ascii=False, separators=(",", ":"))
    # the workspace street map (src/modules/basemap.js) reads the same key; dist/ is gitignored because of it
    key_js = f'window.EVINFRA_BASEMAP_CONFIG={{stadiaApiKey:"{key}"}};\n' if key else ""
    # the planning assistant (src/modules/assistant-panel.js) calls Gemini from the page with this key when no server provides Gemini
    key_js += f"window.EVINFRA_ASSISTANT_CONFIG={json.dumps({'gemini': gemini})};\n" if gemini else ""
    return "// Planevo database: generated by scripts/build_site.py from outputs/. Do not edit.\n" + key_js + "window.VOLTPLAN_DB=" + body + ";\n"


def bundle(entries: list[str]) -> str:
    """Bundle named-import/export ES modules into one classic script; anything fancier fails loudly."""
    order: list[Path] = []
    seen: set[Path] = set()

    def visit(path: Path, stack: tuple[Path, ...]) -> None:
        if path in stack:
            raise SystemExit(f"import cycle: {' -> '.join(p.name for p in stack + (path,))}")
        if path in seen:
            return
        src = path.read_text(encoding="utf-8")
        for _, spec in IMPORT.findall(src):
            visit((path.parent / spec).resolve(), stack + (path,))
        seen.add(path)
        order.append(path)

    for e in entries:
        visit((ROOT / e).resolve(), ())

    parts = ['"use strict";', "const __m = {};"]
    for path in order:
        rel = path.relative_to(ROOT).as_posix()
        src = path.read_text(encoding="utf-8")
        exports = EXPORT_DECL.findall(src)
        body = EXPORT_DECL.sub(lambda m: f"{m.group(1)} {m.group(2)}", src)
        body = IMPORT.sub(lambda m: "const { " + re.sub(r"\s+as\s+", ": ", m.group(1).strip()) + " } = __m[" + json.dumps((path.parent / m.group(2)).resolve().relative_to(ROOT).as_posix()) + "];", body)
        leftovers = re.findall(r"^\s*(?:import\b|export\b).*", body, re.M)
        if leftovers or "import.meta" in body or re.search(r"\bimport\(", body):
            raise SystemExit(f"{rel}: unsupported module syntax for the bundler: {leftovers[:3]}")
        names = ", ".join(name for _, name in exports)
        parts.append(f"// ---- {rel}\n__m[{json.dumps(rel)}] = (() => {{\n{body}\nreturn {{ {names} }};\n}})();")
    return "\n".join(parts) + "\n"


def build(include_restricted: bool | None = None) -> dict[str, bytes]:
    if include_restricted is None:
        include_restricted = include_assembly()
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    entries = module_scripts(html)
    if not entries:
        raise SystemExit("index.html has no module scripts to bundle")
    out: dict[str, bytes] = {}
    first = f'<script type="module" src="{entries[0]}"></script>'
    page = html.replace(first, '<script defer src="voltplan-data.js"></script>\n    <script defer src="app.bundle.js"></script>')
    for e in entries[1:]:
        page = page.replace(f'<script type="module" src="{e}"></script>', "")
    page = re.sub(r"[ \t]*<script data-dev-only>.*?</script>\n", "", page, flags=re.S)  # dist/ already opens from disk
    page = re.sub(r'[ \t]*<link rel="preload" as="font"[^>]*>\n', "", page)  # fonts are inlined in the dist stylesheet
    page = re.sub(r"\n\s*\n(\s*<link)", r"\n\1", page)
    if 'type="module"' in page or re.search(r'(href|src)="/(?!/)', page):
        raise SystemExit("dist/index.html still has a module script or a root-absolute path")
    out["index.html"] = page.encode("utf-8")
    out["voltplan-data.js"] = build_database(data_files(html), stadia_key(), gemini_config(), include_restricted).encode("utf-8")
    out["app.bundle.js"] = bundle(entries).encode("utf-8")
    for a in ASSETS:
        out[a] = (ROOT / a).read_bytes()
    # Chrome refuses font files over file:// (CORS, origin null): the stylesheet carries the fonts inline instead
    css = out["src/design-system.css"].decode("utf-8")
    for f in [a for a in ASSETS if a.endswith(".woff2")]:
        css = css.replace(f'url("../{f}")', f'url("data:font/woff2;base64,{base64.b64encode(out.pop(f)).decode()}")')
    if ".woff2\")" in css:
        raise SystemExit("design-system.css refers to a font that is not inlined")
    out["src/design-system.css"] = css.encode("utf-8")
    out["HOW_TO_OPEN.txt"] = HOW_TO_OPEN.encode("utf-8")
    out[MARKER] = ("built by scripts/build_site.py; safe to delete and rebuild\n").encode("utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare a fresh build with dist/ and write nothing")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--include-assembly", action="store_true", help="keep the S70 Assembly Constituency outlines (private copy only; licence is non-commercial)")
    g.add_argument("--exclude-assembly", action="store_true", help="remove them even if .env opts in (for a copy that will be shared)")
    args = ap.parse_args()
    keep = True if args.include_assembly else False if args.exclude_assembly else None
    files = build(keep)
    if args.check:
        bad = [k for k, v in files.items() if not (DIST / k).is_file() or (DIST / k).read_bytes() != v]
        print("dist/ is up to date" if not bad else f"dist/ differs: {bad}")
        return 1 if bad else 0
    if DIST.exists():
        if not (DIST / MARKER).is_file():
            raise SystemExit(f"{DIST} exists but was not created by this builder; refusing to replace it")
        shutil.rmtree(DIST)
    for rel, data in files.items():
        (DIST / rel).parent.mkdir(parents=True, exist_ok=True)
        (DIST / rel).write_bytes(data)
    db = json.loads(files["voltplan-data.js"].decode("utf-8").split("window.VOLTPLAN_DB=", 1)[1].rstrip().rstrip(";"))
    size = sum(len(v) for v in files.values())
    print(f"wrote {DIST} ({len(files)} files, {size / 1e6:.1f} MB); database holds {len(db['files'])} data files:")
    for rel, h in db["sha256"].items():
        print(f"  {h[:12]}  {rel}")
    print("Stadia key: built in from outputs/maps/basemap_config.js - street tiles load wherever dist/ is opened"
          if stadia_key() else
          "Stadia key: none - street tiles only on localhost or a Stadia-registered domain (see outputs/maps/basemap_config.js)")
    g = gemini_config()
    print(f"Gemini key: built in from .env (model {g['model']}) - the planning assistant works wherever dist/ is opened; do not share dist/ outside people allowed to use this key"
          if g else
          "Gemini key: none - the planning assistant works only through scripts/serve_local.py with GEMINI_API_KEY and EVINFRA_GEMINI_MODEL set")
    print("Assembly Constituencies (S70, K-GIS, non-commercial): INCLUDED - private copy only; do not share or commit this dist/"
          if (keep if keep is not None else include_assembly()) else
          "Assembly Constituencies (S70): excluded (licence does not clearly allow redistribution)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
