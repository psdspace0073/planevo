"""Phase A VAHAN pull: all-fuel registrations by Karnataka office x vehicle class x month.

Reuses the request, parsing and export helpers of
src/evinfra/ingestion/fetch_vahan_dashboard.py, which is not changed (public VAHAN dashboard
report view; no login, no CAPTCHA when checked). That script hard-codes the JSF component
IDs seen on 26 Oct 2026 (state j_idt37, value type j_idt27, refresh j_idt68); by 30 Oct they
had changed (j_idt36, j_idt28, j_idt66). This wrapper therefore finds the IDs on the page
each session: the select that lists "KA", the select that offers "A" (Actual Value) and the
button that renders "groupingTable". Pull: every Karnataka office x calendar year
2022-2026, Y = Vehicle Class, X = Month Wise, no fuel filter (all fuels). This is the denominator for the EV share of new
registrations; it is not a fleet (stock) measure.

Safeguards added by this wrapper:
- requests spaced by at least 2 s (--delay, minimum 2.0);
- every response is checked before use: the first page must be the JSF report view, each
  ajax reply a JSF partial response, each export an xlsx. Anything else (error page,
  CAPTCHA, block, unexpected HTML) stops the run at once; the first 2,000 bytes are saved
  to data/interim/validation/vahan_phase_a_stop_response.txt;
- no retries: one attempt per run. Rerunning resumes from the manifest (files already
  saved are skipped, never fetched twice, never overwritten).

Files go to data/raw/vahan/vahan_dashboard_ka_allfuel_class_month_2022-2026/ with the
fetcher's manifest.json (URL, filters, office, year, retrieval time, SHA-256, bytes).
`--provenance` writes provenance.csv beside them (adds the data-row count of each file).

    python src/evinfra/validation/fetch_vahan_allfuel_phase_a.py [--limit N] [--delay 2]
    python src/evinfra/validation/fetch_vahan_allfuel_phase_a.py --provenance
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import json
import re
import sys
import zipfile
from pathlib import Path

from evinfra.ingestion import fetch_vahan_dashboard as fvd

JOB = "allfuel_class_month_all"
OUT = fvd.ROOT / "data" / "raw" / "vahan" / "vahan_dashboard_ka_allfuel_class_month_2022-2026"
STOP_FILE = fvd.ROOT / "data" / "interim" / "validation" / "vahan_phase_a_stop_response.txt"
MIN_DELAY = 2.0
FIRST = "KA45"  # fetched first: its 2025 all-fuel export from 26 Oct exists for comparison


class StopPull(RuntimeError):
    pass


def check_response(data: bytes, items, ajax: bool) -> None:
    """Raise StopPull unless the response is the kind this request should return."""
    head = data[:4000].decode("utf-8", "replace")
    if items is None:
        ok = "javax.faces.ViewState" in head or "javax.faces.ViewState" in data.decode(
            "utf-8", "replace"
        )
    elif ajax:
        ok = "<partial-response" in head and "<error>" not in head
    else:
        ok = data.startswith(b"PK")
    captcha = not data.startswith(b"PK") and re.search(r"captcha", head, re.IGNORECASE)
    if not ok or captcha:
        STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
        STOP_FILE.write_bytes(data[:2000])
        raise StopPull(f"unexpected response (saved first 2,000 bytes to {STOP_FILE})")


class GuardedSession(fvd.Session):
    """fvd.Session with response checks; keeps the first page to find component IDs."""

    def __init__(self, delay: float):
        self.delay = delay
        jar = fvd.http.cookiejar.CookieJar()
        self.opener = fvd.urllib.request.build_opener(fvd.urllib.request.HTTPCookieProcessor(jar))
        self.page = self._open(None).decode("utf-8", "replace")
        self.fields = fvd.form_fields(self.page)
        self.view_state = fvd.view_state(self.page)
        self.ids = component_ids(self.page)

    def _open(self, items, ajax=False):
        data = fvd.Session._open(self, items, ajax)
        check_response(data, items, ajax)
        return data


def component_ids(page: str) -> dict[str, str]:
    ids = {}
    for m in re.finditer(r'<select[^>]*id="([^"]+)_input"[^>]*>(.*?)</select>', page, re.DOTALL):
        values = re.findall(r'<option value="([^"]*)"', m.group(2))
        if "KA" in values and "AP" in values:
            ids["state"] = m.group(1)
        if values[-1:] == ["A"] or ("A" in values and "T" in values):
            ids["value_type"] = m.group(1)
    for m in re.finditer(r'<button id="([^"]+)"[^>]*onclick="([^"]*)"', page):
        if "groupingTable" in m.group(2):
            ids["refresh"] = m.group(1)
            ids["refresh_render"] = html.unescape(
                re.search(r"u:&quot;(.*?)&quot;", m.group(2)).group(1)
            )
    if set(ids) != {"state", "value_type", "refresh", "refresh_render"}:
        raise StopPull(f"could not identify page components: {ids}")
    return ids


def run(out: Path, delay: float, limit: int | None = None) -> dict:
    """Same steps as fvd.run, with IDs found on the page and no fuel filter."""
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {"dataset_id": "proposed S36", "source_url": fvd.URL, "job": JOB, "files": {}}
    )
    session = GuardedSession(delay)
    ids = session.ids
    states = session.change(ids["state"], fvd.STATE, "selectedRto yaxisVar")
    session.fields[f"{ids['value_type']}_input"] = "A"  # Actual Value
    offices = fvd.parse_offices(fvd.select_options(states, "selectedRto"))
    if not offices:
        raise StopPull("no Karnataka offices listed")
    manifest.update(
        {
            "offices": offices,
            "component_ids": ids,
            "settings": {
                "type": "Actual Value",
                "state": "Karnataka",
                "y_axis": "Vehicle Class",
                "x_axis": "Month Wise",
                "year_type": "Calendar Year",
                "fuel_filter": "none (all fuels)",
            },
        }
    )
    order = sorted(offices, key=lambda o: (o["rto_code"] != FIRST, o["rto_code"]))
    done, current = 0, None
    for office in order:
        for year in fvd.YEARS:
            name = f"{office['rto_code']}_{year}.xlsx"
            if name in manifest["files"] and (out / name).exists():
                continue
            if limit is not None and done >= limit:
                return {"fetched": done, "files": len(manifest["files"])}
            if office is not current:
                session.change("selectedRto", office["value"], "yaxisVar")
                session.change("yaxisVar", "Vehicle Class", "xaxisVar")
                session.change("xaxisVar", "Month Wise", "multipleYear")
                session.change("selectedYearType", "C", "selectedYear")
                current = office
            session.change("selectedYear", year, "selectedYear")
            session.ajax(ids["refresh"], ids["refresh_render"])
            data, title = session.export()
            fvd.check_title(title, office["rto_code"], year)
            path = out / name
            if path.exists() and path.read_bytes() != data:
                raise StopPull(f"{path} exists with different content; not overwritten")
            path.write_bytes(data)
            manifest["files"][name] = {
                "rto_code": office["rto_code"],
                "office_value": office["value"],
                "year": year,
                "title": title,
                "retrieved_at": fvd.datetime.now(fvd.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "sha256": fvd.hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            }
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            done += 1
            print(f"{name}: {title}", flush=True)
    return {"fetched": done, "files": len(manifest["files"])}


def xlsx_rows(data: bytes) -> int:
    """Rows in the first sheet (all rows, including the title and header rows)."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    return len(re.findall(r"<row[ >]", sheet))


def provenance(out: Path = OUT) -> Path:
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    path = out / "provenance.csv"
    rows = []
    for name, f in sorted(manifest["files"].items()):
        rows.append(
            {
                "file": name,
                "source_url": manifest["source_url"],
                "filters": "state=Karnataka; office={}; y=Vehicle Class; x=Month Wise; "
                "calendar year {}; type=Actual Value; fuel=none (all fuels)".format(
                    f["rto_code"], f["year"]
                ),
                "retrieved_at": f["retrieved_at"],
                "sha256": f["sha256"],
                "sheet_rows": str(xlsx_rows((out / name).read_bytes())),
                "export_title": f["title"],
            }
        )
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path.write_text(buf.getvalue(), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--delay", type=float, default=MIN_DELAY)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--provenance", action="store_true")
    args = parser.parse_args(argv)
    if args.provenance:
        print(provenance())
        return 0
    if args.delay < MIN_DELAY:
        parser.error(f"--delay must be at least {MIN_DELAY}")
    try:
        result = run(OUT, args.delay, args.limit)
    except (StopPull, fvd.DashboardError, OSError) as exc:
        print(f"STOPPED: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
