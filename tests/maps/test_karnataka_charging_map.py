"""Tests for src/maps/build_karnataka_charging_map.py (standard library only).

Run from the project root:
    python3 -m unittest discover -s tests/maps -v

The browser test uses a local Chrome/Chromium in headless mode with a
throwaway profile. Set EVINFRA_CHROME to its executable to override the
search; the test is skipped when no browser is found.
"""

from __future__ import annotations

import csv
import hashlib
import html as htmlmod
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "maps"))
import build_karnataka_charging_map as bm  # noqa: E402

SNAPSHOT_BDT = ROOT / "data/reference/original_repo_snapshot/ev-infra-main/src/evinfra/analysis/build_district_table.py"


def read_csv(rel: str) -> list[dict[str, str]]:
    with (ROOT / rel).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_chrome() -> str | None:
    candidates = [os.environ.get("EVINFRA_CHROME", "")]
    candidates += [
        str(Path.home() / "Desktop/Google Chrome.app/Contents/MacOS/Google Chrome"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        str(Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    ]
    return next((c for c in candidates if c and Path(c).is_file()), None)


class MapBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = {rel: sha(ROOT / rel) for rel in bm.INPUTS.values()}
        cls.legacy_outputs = {
            rel: sha(ROOT / rel) for rel in (
                "outputs/maps/karnataka_ev_charging_map.html",
                "outputs/maps/karnataka_ev_charging_map_build_report.json",
            )
        }
        cls.html, cls.payload, cls.report = bm.build(ROOT)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        (cls.out / bm.OUTPUT_HTML).write_bytes(cls.html)
        cls.ocm_csv = read_csv(bm.INPUTS["ocm_sites"])
        cls.con_csv = read_csv(bm.INPUTS["ocm_connections"])
        cls.exc_csv = read_csv(bm.INPUTS["ocm_excluded"])
        cls.osm_csv = read_csv(bm.INPUTS["osm_points"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # ---- inputs
    def test_inputs_match_register_and_are_unchanged(self):
        table = bm.registered_checksums(ROOT)
        for rel in bm.INPUTS.values():
            self.assertEqual(sha(ROOT / rel), table[rel], rel)
            self.assertEqual(sha(ROOT / rel), self.before[rel], f"{rel} changed during the build")

    def test_district_reader_matches_original_project_code(self):
        spec = importlib.util.spec_from_file_location("snapshot_bdt", SNAPSHOT_BDT)
        mod = importlib.util.module_from_spec(spec)
        saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # never write into the read-only snapshot
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.dont_write_bytecode = saved
        zp = ROOT / bm.INPUTS["districts_2011"]
        self.assertEqual(bm.read_census_districts(zp), mod.read_boundaries(zp, "29"))

    # ---- what is plotted
    def test_counts_and_ids(self):
        self.assertEqual([r["id"] for r in self.payload["ocm"]], [r["ocm_id"] for r in self.ocm_csv])
        self.assertEqual([r["id"] for r in self.payload["osm"]], [r["inventory_id"] for r in self.osm_csv])
        self.assertEqual(len(self.payload["ocm"]), 386)
        self.assertEqual(len(self.payload["osm"]), 67)
        self.assertEqual(len(self.payload["districts"]), 30)
        self.assertEqual(self.report["records_plotted"], {"OCM": 386, "OSM": 67})

    def test_no_records_outside_karnataka(self):
        excluded = {r["ocm_id"] for r in self.exc_csv}
        self.assertEqual(len(excluded), 21)
        self.assertFalse(excluded & {r["id"] for r in self.payload["ocm"]})
        self.assertEqual(self.report["exclusions"]["excluded_by_map"], [])
        state = bm.read_state_boundary(ROOT / bm.INPUTS["state_boundary"])
        for r in self.payload["ocm"] + self.payload["osm"]:
            self.assertTrue(bm.in_polygons(float(r["longitude"]), float(r["latitude"]), state), r["id"])
        # and the excluded records really are outside it
        for r in self.exc_csv:
            self.assertFalse(bm.in_polygons(float(r["longitude"]), float(r["latitude"]), state), r["ocm_id"])

    def test_ocm_details_match_source_tables(self):
        cons = {}
        for c in self.con_csv:
            cons.setdefault(c["ocm_id"], []).append(c)
        mapping = {
            "uuid": "ocm_uuid", "title": "title", "address_line1": "address_line1", "town": "town",
            "postcode": "postcode", "state_as_recorded": "state_or_province_as_recorded",
            "latitude": "latitude", "longitude": "longitude", "operator": "operator",
            "usage_type": "usage_type", "status_type": "status_type", "number_of_points": "number_of_points",
            "data_provider": "data_provider", "data_provider_licence": "data_provider_licence",
            "date_last_status_update": "date_last_status_update", "date_last_verified": "date_last_verified",
            "date_created": "date_created", "source_file": "source_file",
        }
        for rec, row in zip(self.payload["ocm"], self.ocm_csv):
            for k, col in mapping.items():
                self.assertEqual(rec[k], row[col], (rec["id"], k))
            want = [{k: c[k] for k in rec["connections"][0]} for c in cons[rec["id"]]] if rec["connections"] else []
            self.assertEqual(rec["connections"], want, rec["id"])
            self.assertEqual(len(rec["connections"]), int(row["connections_listed"]))

    def test_osm_details_match_s11(self):
        for rec, row in zip(self.payload["osm"], self.osm_csv):
            for k in ("latitude", "longitude", "name", "operator", "brand", "access_tag", "access_class", "fee",
                      "capacity_tag", "socket_tags", "output_tags", "source_record_id", "osm_last_edited"):
                self.assertEqual(rec[k], row[k], (rec["id"], k))
            self.assertEqual(rec["district_2011_code"], row["census_2011_district_code"])
            self.assertEqual(rec["district_lgd_name"], row["lgd_district_name"])
            self.assertEqual(rec["operational_status"], "")  # OSM has no status; must stay missing

    def test_sources_kept_separate(self):
        ocm_ids = {r["id"] for r in self.payload["ocm"]}
        osm_ids = {r["id"] for r in self.payload["osm"]}
        self.assertFalse(ocm_ids & osm_ids)
        pairs = {(p["ocm_id"], p["osm_id"]) for p in self.report["cross_source_pairs_within_radius"]["pairs"]}
        from_ocm = {(r["id"], n["id"]) for r in self.payload["ocm"] for n in r["near_other_source"]}
        from_osm = {(n["id"], r["id"]) for r in self.payload["osm"] for n in r["near_other_source"]}
        self.assertEqual(pairs, from_ocm)
        self.assertEqual(pairs, from_osm)
        self.assertEqual(len(pairs), 13)

    def test_flagged_edge_cases(self):
        flags = self.report["flags"]
        self.assertEqual(flags["ocm_not_in_any_2011_district_polygon"], ["308716"])
        rec = next(r for r in self.payload["ocm"] if r["id"] == "308716")
        self.assertEqual(rec["district_2011_code"], "")
        self.assertTrue(rec["flags"])

    # ---- the HTML file
    def test_html_embeds_exact_payload_and_is_self_contained(self):
        text = self.html.decode("utf-8")
        m = re.search(r'<script type="application/json" id="map-data">(.*?)</script>', text, re.S)
        self.assertIsNotNone(m)
        self.assertEqual(json.loads(m.group(1)), json.loads(json.dumps(self.payload)))
        self.assertNotIn("__MAP_DATA_JSON__", text)
        self.assertNotRegex(text, r'(?i)(src|href)\s*=\s*["\']?(https?:)?//')
        self.assertNotRegex(text, r"(?i)@import|url\(|fetch\(|XMLHttpRequest")
        self.assertNotIn("innerHTML", text)
        self.assertIn('id="controls"', text)
        self.assertIn('class="map-shell"', text)
        self.assertIn('id="info-panel"', text)
        self.assertIn('prefers-reduced-motion', text)

    def test_redesign_has_distinct_output_names_and_preserves_fallback(self):
        self.assertEqual(bm.OUTPUT_HTML, "karnataka_ev_charging_map_redesign.html")
        self.assertEqual(bm.OUTPUT_REPORT, "karnataka_ev_charging_map_redesign_build_report.json")
        for rel, before in self.legacy_outputs.items():
            self.assertEqual(sha(ROOT / rel), before, f"fallback changed: {rel}")

    def test_write_guard_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.html"
            self.assertEqual(bm.write_new(p, b"a"), "created")
            self.assertEqual(bm.write_new(p, b"a"), "unchanged")
            with self.assertRaises(bm.MapBuildError):
                bm.write_new(p, b"b")
            self.assertEqual(p.read_bytes(), b"a")

    def test_saved_output_is_reproducible(self):
        saved = ROOT / "outputs/maps" / bm.OUTPUT_HTML
        if not saved.exists():
            self.skipTest("outputs/maps has not been generated yet")
        self.assertEqual(saved.read_bytes(), self.html)

    # ---- in a real browser
    def _chrome_dom(self, fragment: str, window_size: str = "1400,900") -> str:
        chrome = find_chrome()
        if not chrome:
            self.skipTest("no local Chrome/Chromium found")
        url = (self.out / bm.OUTPUT_HTML).as_uri() + fragment
        with tempfile.TemporaryDirectory() as profile:
            res = subprocess.run(
                [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                 "--disable-background-networking", "--disable-extensions", "--disable-sync",
                 "--disable-component-update", f"--user-data-dir={profile}", f"--window-size={window_size}",
                 "--virtual-time-budget=5000", "--dump-dom", url],
                capture_output=True, text=True, timeout=120,
            )
        self.assertEqual(res.returncode, 0, res.stderr[-2000:])
        return res.stdout

    def test_browser_selftest(self):
        dom = self._chrome_dom("#selftest")
        self.assertIn('data-selftest="done"', dom, "self-test did not run (JavaScript error?)")
        m = re.search(r'<pre id="selftest-result" hidden="">(.*?)</pre>', dom, re.S)
        result = json.loads(htmlmod.unescape(m.group(1)))
        c = result["checks"]
        self.assertEqual(c["district_paths"], 30)
        self.assertEqual(c["district_paths_with_area"], 30)
        self.assertTrue(200 < c["map_px"][0] < 3000 and 200 < c["map_px"][1] < 3000, c["map_px"])
        self.assertEqual(c["markers"], {"ocm": 386, "osm": 67})
        self.assertEqual(c["visible_initial"], {"ocm": 386, "osm": 67})
        self.assertEqual(c["visible_ocm_off"], {"ocm": 0, "osm": 67})
        self.assertEqual(c["visible_osm_off"], {"ocm": 386, "osm": 0})
        self.assertEqual(c["visible_both_off"], {"ocm": 0, "osm": 0})
        self.assertEqual(c["visible_restored"], {"ocm": 386, "osm": 67})
        self.assertEqual(c["district_paths_visible_when_off"], 0)
        self.assertEqual(c["district_paths_visible_when_on"], 30)
        self.assertEqual(c["state_paths_visible_when_off"], 0)
        self.assertEqual(c["state_paths_visible_when_on"], 1)
        self.assertEqual(result["interactions"]["search_matches"], 1)
        self.assertTrue(result["interactions"]["search_finds_record"])
        self.assertTrue(result["interactions"]["status_filter_reduces"])
        self.assertTrue(result["interactions"]["access_filter_reduces"])
        self.assertTrue(result["interactions"]["hover_card"])
        self.assertTrue(result["interactions"]["hover_dismisses"])
        self.assertTrue(result["interactions"]["focus_card"])
        self.assertTrue(result["interactions"]["keyboard_opens_panel"])
        self.assertTrue(result["interactions"]["pinned_survives_pointerleave"])
        self.assertTrue(result["interactions"]["close_button_closes"])
        self.assertTrue(result["interactions"]["click_pins_panel"])
        self.assertTrue(result["interactions"]["click_pin_survives_pointerleave"])
        self.assertTrue(result["interactions"]["escape_closes"])
        self.assertTrue(result["interactions"]["keyboard_focusable"])
        self.assertTrue(result["interactions"]["zero_kept_distinct"])
        self.assertEqual(len(result["layout"]["columns"].split()), 3)

        excluded = {r["ocm_id"] for r in self.exc_csv}
        self.assertEqual(result["rendered_ids"]["ocm"], [r["ocm_id"] for r in self.ocm_csv])
        self.assertEqual(result["rendered_ids"]["osm"], [r["inventory_id"] for r in self.osm_csv])
        self.assertFalse(excluded & set(result["rendered_ids"]["ocm"]))

        src_rows = {("OCM", r["ocm_id"]): r for r in self.ocm_csv} | {("OSM", r["inventory_id"]): r for r in self.osm_csv}
        ncons = {}
        for c2 in self.con_csv:
            ncons[c2["ocm_id"]] = ncons.get(c2["ocm_id"], 0) + 1
        for src, rid, lon, lat in result["marker_coords"]:
            row = src_rows[(src, rid)]
            self.assertAlmostEqual(lon, float(row["longitude"]), places=5)
            self.assertAlmostEqual(lat, float(row["latitude"]), places=5)
        self.assertEqual(len(result["panels"]), 386 + 67)
        for p in result["panels"]:
            row = src_rows[(p["src"], p["id"])]
            self.assertEqual(p["coordinates"], f'{row["latitude"]}, {row["longitude"]}')
            if p["src"] == "OCM":
                self.assertEqual(p["source_badge"], "Open Charge Map")
                self.assertEqual(p["panel_id"], "OCM ID " + p["id"])
                self.assertEqual(p["title"], row["title"])
                self.assertEqual(p["operator"], row["operator"] or "Not recorded")
                self.assertEqual(p["status"], row["status_type"])
                self.assertEqual(p["connector_rows"], ncons.get(p["id"], 0))
                self.assertEqual(p["licence"], row["data_provider_licence"])
            else:
                self.assertEqual(p["source_badge"], "OpenStreetMap")
                self.assertEqual(p["panel_id"], "Inventory ID " + p["id"])
                self.assertEqual(p["title"], row["name"] or "No name tag in OSM")
                self.assertEqual(p["operator"], row["operator"] or "Not tagged")
                self.assertEqual(p["connector_rows"], 0)
                self.assertEqual(p["operational"], "Not recorded: OSM does not show whether a charger works")
                self.assertEqual(p["socket_tags"], "Not tagged in OSM")

    def test_browser_deep_link_shows_flagged_record(self):
        dom = self._chrome_dom("#show=OCM:308716")
        m = re.search(r'<section id="details"[^>]*>(.*?)</section>', dom, re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("hidden", dom[m.start():m.start() + 60])
        body = htmlmod.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
        self.assertIn("OCM ID 308716", body)
        self.assertIn("not inside any Census 2011 district polygon", body)
        self.assertIn("Crowd-sourced. Not independently verified", body)

    def test_browser_mobile_layout_keeps_map_and_panels_available(self):
        dom = self._chrome_dom("#selftest", "390,850")
        self.assertIn('data-selftest="done"', dom, "mobile self-test did not run (JavaScript error?)")
        m = re.search(r'<pre id="selftest-result" hidden="">(.*?)</pre>', dom, re.S)
        result = json.loads(htmlmod.unescape(m.group(1)))
        self.assertEqual(len(result["layout"]["columns"].split()), 1)
        self.assertGreater(result["layout"]["map_width"], 300)
        self.assertTrue(result["layout"]["controls_present"])
        self.assertTrue(result["layout"]["information_panel_present"])


if __name__ == "__main__":
    unittest.main()
