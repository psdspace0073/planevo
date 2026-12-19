"""Serve the project locally over HTTP/1.1 (standard library only).

    python scripts/serve_local.py            # http://127.0.0.1:8000/
    python scripts/serve_local.py --port 8080

`python -m http.server` speaks HTTP/1.0 and closes the connection after every response. On
Windows, with several large JSON files fetched at once, Chrome intermittently reported
"Failed to fetch" for multi-megabyte files (observed on 4 Dec 2026 in headless Chrome 158;
verified fixed by this keep-alive HTTP/1.1 server). Serves the repository root read-only.

Also answers the planning assistant at /api/assistant (src/evinfra/assistant/providers.py): GET lists providers and whether
they are set up, POST interprets one sentence. Keys come from this process's environment, or from the gitignored .env file
in the project folder (NAME=value lines), and are never sent to the browser. Hidden files and folders are never served.

The assistant's audit record is shared by everyone using this server: /api/assistant/log appends each exchange to
outputs/assistant/audit_log.jsonl (gitignored; one JSON object per line, never rewritten) and GET returns the latest
state of each exchange. --no-assistant turns the record off, so browser tests leave nothing behind.
"""

from __future__ import annotations

import argparse
import datetime
import functools
import http.server
import json
import os
import sys
import threading
from pathlib import Path
from typing import ClassVar

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evinfra.assistant import providers  # noqa: E402

MAX_BODY = 200_000
AUDIT = {"path": ROOT / "outputs" / "assistant" / "audit_log.jsonl", "on": True}
AUDIT_FIELDS = ("id", "at", "request", "provider", "model", "intent", "changes", "alternative", "problems", "questions", "limits", "fallback", "error",
                "confirmed", "run", "vintage", "config", "result", "before")
AUDIT_LOCK = threading.Lock()


def audit_append(entry, path: Path | None = None) -> dict:
    """Append one exchange (known fields only) to the shared record. Lines are only ever added."""
    if not isinstance(entry, dict) or not isinstance(entry.get("id"), str) or not entry["id"] or len(entry["id"]) > 64:
        raise ValueError("an entry needs an id")
    row = {k: entry[k] for k in AUDIT_FIELDS if k in entry}
    if not isinstance(row.get("request", ""), str):
        raise ValueError("request must be text")
    row["received"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    path = path or AUDIT["path"]
    with AUDIT_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def audit_read(path: Path | None = None, limit: int = 200) -> list[dict]:
    """Latest state of each exchange (later lines with the same id add to earlier ones), newest last."""
    path = path or AUDIT["path"]
    if not path.is_file():
        return []
    merged: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue  # a torn last line from a crash is skipped, not fatal
        if isinstance(row, dict) and isinstance(row.get("id"), str):
            merged[row["id"]] = {**merged.pop(row["id"], {}), **row}
    return list(merged.values())[-limit:]


def load_env(path: Path = ROOT / ".env") -> list[str]:
    """Set the assistant's variables from a NAME=value file. Other names are ignored; a variable already set wins."""
    if not path.is_file():
        return []
    known, found = {v for p in providers.PROVIDERS.values() for v in (p.key_var, p.model_var)}, []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, eq, value = line.strip().removeprefix("export ").partition("=")
        name, value = name.strip(), value.strip().strip("\"'")
        if eq and name in known and value and not os.environ.get(name):
            os.environ[name] = value
            found.append(name)
    return found


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    extensions_map: ClassVar[dict[str, str]] = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".geojson": "application/geo+json", ".json": "application/json", ".js": "text/javascript"}

    def _json(self, code: int, obj) -> None:
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_head(self):
        # GET and HEAD of files both pass here. resolve() also expands Windows short names such as ENV~1
        rel = os.path.relpath(Path(self.translate_path(self.path)).resolve(), Path(self.directory).resolve())
        if any(part.startswith(".") and part != "." for part in Path(rel).parts):
            self.send_error(404)
            return None
        return super().send_head()

    def do_GET(self) -> None:
        if self.path == "/api/assistant":
            self._json(200, {"providers": providers.status(), "audit": AUDIT["on"]})
        elif self.path == "/api/assistant/log":
            self._json(200, {"entries": audit_read() if AUDIT["on"] else [], "on": AUDIT["on"]})
        else:
            super().do_GET()

    def do_POST(self) -> None:
        n = self.headers.get("Content-Length", "")
        # JSON from this page only: another site cannot send this content type here without a preflight, which is not answered
        if self.path not in ("/api/assistant", "/api/assistant/log") or self.headers.get_content_type() != "application/json" or not n.isdigit() or int(n) > MAX_BODY:
            if n.isdigit() and int(n) <= MAX_BODY:
                self.rfile.read(int(n))  # an unread body makes Windows reset the connection before the answer arrives
            self.close_connection = True
            self._json(400, {"error": "Not accepted."})
            return
        try:
            body = json.loads(self.rfile.read(int(n)))
            if self.path == "/api/assistant/log":
                if not AUDIT["on"]:
                    self._json(403, {"error": "The shared record is off on this server."})
                else:
                    audit_append(body)
                    self._json(200, {"ok": True})
                return
            self._json(200, providers.handle(body))
        except ValueError as e:  # includes json.JSONDecodeError
            self._json(400, {"error": "Not valid JSON." if isinstance(e, json.JSONDecodeError) else str(e)})
        except providers.ProviderError as e:
            self._json(503, {"error": str(e)})


def make_server(port: int = 8000, host: str = "127.0.0.1", root: Path = ROOT) -> http.server.ThreadingHTTPServer:
    return http.server.ThreadingHTTPServer((host, port), functools.partial(Handler, directory=str(root)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--root", type=Path, default=ROOT, help="folder to serve, e.g. dist (default: the repository)")
    ap.add_argument("--no-assistant", action="store_true", help="ignore provider keys (browser tests never call a live model)")
    args = ap.parse_args()
    root = args.root.resolve()
    if args.no_assistant:
        AUDIT["on"] = False
        for p in providers.PROVIDERS.values():
            os.environ.pop(p.key_var, None)
    else:
        load_env()
    srv = make_server(args.port, args.host, root)
    print(f"Serving {root} at http://{args.host}:{args.port}/  (Ctrl+C to stop)")
    ready = [p["id"] for p in providers.status() if p["configured"]]
    print(f"Assistant: {', '.join(ready) if ready else 'built-in reader only (no provider key and model set)'}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
