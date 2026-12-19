"""Tests for the BEE Karnataka location map (src/maps/build_karnataka_bee_map.py).

Run:  python -m unittest discover -s tests/maps -p 'test_karnataka_bee_map.py' -v

The browser test runs the page's built-in self-test (#selftest) in a local
headless Chrome/Chromium/Edge with a throwaway profile; it is skipped if none
is found. Set EVINFRA_CHROME to the executable to override the search.
"""

from __future__ import annotations

import csv
import html as htmlmod
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "maps"))

import build_karnataka_bee_map as bee  # noqa: E402
import build_karnataka_charging_map as bm  # noqa: E402

INPUTS_PRESENT = all((ROOT / rel).is_file() for rel in bee.INPUTS.values())


def find_browser() -> str | None:
    candidates = [
        os.environ.get("EVINFRA_CHROME", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    return None


@unittest.skipUnless(INPUTS_PRESENT, "BEE map inputs (S18/S19/S16, boundaries) are not present in this checkout")
class BeeMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hashes_before = {rel: bm.sha256_file(ROOT / rel) for rel in bee.INPUTS.values()}
        cls.html, cls.audit_csv, cls.payload, cls.report = bee.build(ROOT)
        cls.s18 = bm.read_csv(ROOT / bee.INPUTS["bee_rows"])
        cls.s19 = bm.read_csv(ROOT / bee.INPUTS["bee_sites"])
        cls.audit = list(csv.DictReader(io.StringIO(cls.audit_csv.decode("utf-8"))))
        cls.F = {k: i for i, k in enumerate(cls.payload["meta"]["row_fields"])}

    # ---------------------------------------------------------- reconciliation

    def test_counts_reconcile_with_s18_and_s19(self):
        a = self.report["audit"]
        locs, rows = self.payload["locations"], self.payload["rows"]
        self.assertEqual(a["karnataka_bee_rows"], len(self.s18))
        self.assertEqual(a["coordinate_valid_rows_plotted"] + a["rows_excluded"], len(self.s18))
        self.assertEqual(a["coordinate_valid_rows_plotted"], len(rows))
        self.assertEqual(sum(len(l["rows"]) for l in locs), len(rows))
        self.assertEqual(a["plotted_map_locations"], len(locs))
        self.assertEqual(a["rows_excluded"], sum(a["rows_excluded_by_reason"].values()))
        self.assertEqual(a["s19_candidate_sites"], len(self.s19))
        self.assertEqual(a["plotted_locations_with_s19_site_id"], len(self.s19))
        self.assertEqual(a["plotted_locations_with_s19_site_id"] + a["plotted_locations_without_s19_site_id"], len(locs))
        plotted_coords = {(r[self.F["latitude"]], r[self.F["longitude"]]) for r in rows}
        self.assertEqual(len(plotted_coords), len(locs), "one location per distinct printed coordinate pair")

    def test_every_s19_site_is_a_location_with_the_same_coordinates(self):
        by_id = {l["id"]: l for l in self.payload["locations"]}
        for s in self.s19:
            loc = by_id[s["site_id"]]
            self.assertEqual((loc["latitude"], loc["longitude"]), (s["latitude"], s["longitude"]))
            self.assertEqual(len(loc["rows"]), int(s["source_rows"]))
            self.assertEqual(len(loc["nearby_within_25m"]), int(s["nearby_sites_within_25m"]), s["site_id"])

    def test_every_s18_row_is_accounted_for_exactly_once(self):
        self.assertEqual([r["source_row_id"] for r in self.audit], [r["source_row_id"] for r in self.s18])
        plotted = [r for r in self.audit if r["map_status"] == "plotted"]
        excluded = [r for r in self.audit if r["map_status"] == "excluded"]
        self.assertTrue(all(r["map_location_id"] and not r["exclusion_reason"] for r in plotted))
        self.assertTrue(all(r["exclusion_reason"] in bee.EXCLUSION_REASONS and not r["map_location_id"] for r in excluded))
        payload_ids = [r[self.F["source_row_id"]] for r in self.payload["rows"]]
        self.assertEqual(len(payload_ids), len(set(payload_ids)))
        self.assertEqual(set(payload_ids), {r["source_row_id"] for r in plotted})
        self.assertEqual(len(excluded), self.report["audit"]["rows_excluded"])
        self.assertEqual([r["source_row_id"] for r in excluded], [r["source_row_id"] for r in self.report["excluded_rows"]])

    # ---------------------------------------------------------- coordinate validation

    def test_plotted_coordinates_are_the_printed_bee_values_and_valid(self):
        by_row = {r["source_row_id"]: r for r in self.s18}
        F = self.F
        for loc in self.payload["locations"]:
            self.assertTrue(-90 <= loc["lat"] <= 90 and -180 <= loc["lon"] <= 180)
            self.assertNotEqual(loc["lat"], loc["lon"])
            for i in loc["rows"]:
                row = self.payload["rows"][i]
                src = by_row[row[F["source_row_id"]]]
                self.assertEqual((row[F["latitude"]], row[F["longitude"]]), (src["latitude"], src["longitude"]))
                self.assertEqual((loc["latitude"], loc["longitude"]), (src["latitude"], src["longitude"]))
                for field in bee.ROW_FIELDS:
                    self.assertEqual(row[F[field]], src[field], f"{src['source_row_id']}.{field}")

    def test_exclusions_are_justified_by_the_geometry(self):
        state = bm.read_state_boundary(ROOT / bee.INPUTS["state_boundary"])
        districts = bm.read_census_districts(ROOT / bee.INPUTS["districts_2011"])
        for r in self.report["excluded_rows"]:
            lat, lon = float(r["latitude"]), float(r["longitude"])
            if r["exclusion_reason"] == "latitude_equals_longitude":
                self.assertEqual(lat, lon)
            else:
                self.assertEqual(r["exclusion_reason"], "outside_karnataka")
                self.assertFalse(bm.in_polygons(lon, lat, state))
                self.assertFalse(bm.in_polygons(lon, lat, districts))
        for loc in self.payload["locations"]:
            inside_s23 = bool(bm.in_polygons(loc["lon"], loc["lat"], state))
            self.assertEqual(inside_s23, "boundary_disagreement_outside_s23" not in loc["flags"], loc["id"])
            self.assertTrue(inside_s23 or loc["district_2011_code"], loc["id"])

    def test_duplicates_and_suspicious_records_are_flagged_not_removed(self):
        a = self.report["audit"]
        groups = Counter(tuple(r[f] for f in bee.EXACT_DUP_FIELDS) for r in self.s18 if r["source_row_id"] in
                         {x["source_row_id"] for x in self.audit if x["map_status"] == "plotted"})
        self.assertEqual(a["duplicates"]["exact_duplicate_groups_among_plotted_rows"], sum(1 for n in groups.values() if n > 1))
        self.assertEqual(a["duplicates"]["rows_in_exact_duplicate_groups"], sum(n for n in groups.values() if n > 1))
        shared = [l for l in self.payload["locations"] if len(l["rows"]) > 1]
        self.assertEqual(a["duplicates"]["locations_with_more_than_one_row"], len(shared))
        self.assertTrue(all("shared_coordinates" in l["flags"] for l in shared))
        self.assertEqual(a["suspicious"]["rows_stated_district_differs_from_point"],
                         sum(1 for r in self.payload["rows"] if r[self.F["district_check"]] == "disagree"))

    # ---------------------------------------------------------- scope

    def test_no_operational_status_and_no_osm_or_ocm_records(self):
        blob = json.dumps(self.payload)
        self.assertNotIn("operational_status", self.payload["meta"]["row_fields"])
        self.assertNotIn("status_type", blob)
        self.assertNotIn("KA-OSM-", blob)
        self.assertNotIn("ocm_id", blob)
        self.assertNotIn("Telangana", blob)
        self.assertEqual(self.payload["meta"]["source_label"], "Bureau of Energy Efficiency (BEE)")
        self.assertTrue(all(r[self.F["state"]] == "Karnataka" for r in self.payload["rows"]))
        page = self.html.decode("utf-8")
        for word in ("Online", "Offline", "Inactive", "Uptime"):
            self.assertNotIn(word, page)

    def test_html_is_self_contained_apart_from_the_basemap(self):
        page = self.html.decode("utf-8")
        # BEE data is embedded; the only external hosts are the tile provider and the attribution links.
        hosts = set(re.findall(r"https?://([^/\s'\"]+)", page)) - {"www.w3.org", "127.0.0.1:8000"}  # SVG namespace; local-server hint in the notice text
        self.assertEqual(hosts, {"tiles.stadiamaps.com", "stadiamaps.com", "openmaptiles.org", "www.openstreetmap.org"})
        self.assertIsNone(re.search(r'\ssrc\s*=\s*"(https?:)?//', page), "no external scripts, images or frames")
        self.assertNotIn("<link", page)
        self.assertNotIn("fetch(", page)
        self.assertNotIn("url(http", page)
        self.assertEqual(page.count('id="map-data"'), 1)

    # ---------------------------------------------------------- provenance and writing

    def test_inputs_unchanged_and_provenance_checked(self):
        after = {rel: bm.sha256_file(ROOT / rel) for rel in bee.INPUTS.values()}
        self.assertEqual(after, self.hashes_before)
        recorded = {i["key"]: i for i in self.report["inputs"]}
        self.assertEqual(recorded["bee_rows"]["sha256"], bee.S18_SHA256_RECORDED)
        self.assertIn("recorded_hash_check", recorded["bee_staging"])

    def test_write_guard_and_reproducible_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(bee.main(["--out-dir", str(out)]), 0)
            first = {p.name: p.read_bytes() for p in out.iterdir()}
            self.assertEqual(set(first), {bee.OUTPUT_HTML, bee.OUTPUT_REPORT, bee.OUTPUT_AUDIT})
            self.assertEqual(bee.main(["--out-dir", str(out)]), 0)
            self.assertEqual({p.name: p.read_bytes() for p in out.iterdir()}, first)
            (out / bee.OUTPUT_AUDIT).write_text("tampered\n", encoding="utf-8")
            self.assertEqual(bee.main(["--out-dir", str(out)]), 1)
            self.assertEqual((out / bee.OUTPUT_AUDIT).read_text(encoding="utf-8"), "tampered\n")

    def test_committed_outputs_match_a_fresh_build(self):
        saved = ROOT / "outputs" / "maps"
        if not (saved / bee.OUTPUT_HTML).is_file():
            self.skipTest("BEE map outputs have not been generated")
        self.assertEqual((saved / bee.OUTPUT_HTML).read_bytes(), self.html)
        self.assertEqual((saved / bee.OUTPUT_AUDIT).read_bytes(), self.audit_csv)
        self.assertEqual(json.loads((saved / bee.OUTPUT_REPORT).read_text(encoding="utf-8")), json.loads(json.dumps(self.report)))

    # ---------------------------------------------------------- frontend

    def test_bee_map_is_held_and_its_implementation_kept(self):
        # Overhaul Portion 1: the stand-alone BEE map and the OCM/OSM record map are on hold (not mounted); the
        # Scenario Workspace map is the primary map. Their implementations stay available for later evaluation.
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "src/app.js").read_text(encoding="utf-8")
        module = (ROOT / "src/modules/bee-inventory.js").read_text(encoding="utf-8")
        self.assertNotIn('id="bee-map-module"', page)
        self.assertNotIn('id="charging-map-frame"', page)
        self.assertIn("On hold", page)
        self.assertNotIn("initBeeInventoryModule", app)
        self.assertIn("bee-inventory.js", app)  # documented as held
        self.assertIn("/outputs/maps/karnataka_bee_inventory_map_build_report.json", module)

    # ---------------------------------------------------------- browser

    def test_basemap_is_stadia_tiles_under_the_markers_with_attribution(self):
        page = self.html.decode("utf-8")
        self.assertIn("'https://tiles.stadiamaps.com/tiles/osm_bright/{z}/{x}/{y}.png'", page)
        self.assertNotIn("tile.openstreetmap.org", page)  # the OSM volunteer tile server is not used
        for href in ("https://stadiamaps.com/attribution/", "https://openmaptiles.org/", "https://www.openstreetmap.org/copyright"):
            self.assertIn(f'href="{href}"', page)
        tiles, svg, canvas = (page.index('<div id="tiles"'), page.index('<svg id="map"'), page.index('<canvas id="pts"'))
        self.assertLess(tiles, svg)
        self.assertLess(svg, canvas)
        self.assertIn('id="toggle-basemap"', page)
        self.assertIn('id="toggle-districts"', page)
        self.assertIn('id="toggle-state"', page)
        blob = json.dumps(self.payload)
        self.assertNotIn("KA-OSM-", blob)  # basemap only: no OSM charging points join the BEE layer

    def test_basemap_key_is_runtime_configuration_never_in_the_page(self):
        page = self.html.decode("utf-8")
        self.assertIn('<script src="basemap_config.js"></script>', page)  # optional, relative, gitignored
        self.assertIsNone(re.search(r"api_key=[A-Za-z0-9]", page))
        self.assertNotRegex(page, r"stadiaApiKey\s*:\s*['\"][^'\"]+")
        example = (ROOT / "src/maps/basemap_config.example.js").read_text(encoding="utf-8")
        self.assertIn('stadiaApiKey: ""', example)
        ignored = subprocess.run(["git", "check-ignore", "-q", "outputs/maps/basemap_config.js"], cwd=ROOT)
        self.assertEqual(ignored.returncode, 0, "outputs/maps/basemap_config.js must be gitignored")

    def _run_browser(self, fragment: str, over_http: bool = True) -> str:
        """Open the page in headless Chrome with no network access.

        over_http=True serves it from a throwaway 127.0.0.1 server (as a local user would), so tile
        requests are made and fail as they would offline; over_http=False opens it as a file://.
        """
        browser = find_browser()
        if not browser:
            self.skipTest("no local Chrome/Chromium/Edge found")
        import functools
        import http.server
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / bee.OUTPUT_HTML
            page.write_bytes(self.html)
            profile = Path(tmp) / "profile"
            server = None
            if over_http:
                handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=tmp)
                handler.log_message = lambda *a, **k: None
                server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                url = f"http://127.0.0.1:{server.server_address[1]}/{bee.OUTPUT_HTML}" + fragment
            else:
                url = page.as_uri() + fragment
            try:
                res = subprocess.run(
                    [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                     "--disable-background-networking", "--disable-extensions", "--disable-sync",
                     "--disable-component-update", f"--user-data-dir={profile}", "--window-size=1400,900",
                     # No name resolution: tests never contact the tile server (127.0.0.1 still works).
                     "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                     "--virtual-time-budget=30000", "--dump-dom", url],
                    capture_output=True, text=True, encoding="utf-8", timeout=300,
                )
            finally:
                if server:
                    server.shutdown()
        self.assertEqual(res.returncode, 0, res.stderr[-2000:])
        return res.stdout

    def test_markers_render_when_basemap_tiles_are_unavailable(self):
        dom = self._run_browser("")
        status = json.loads(htmlmod.unescape(re.search(r'<pre id="basemap-status" hidden="">(.*?)</pre>', dom, re.S).group(1)))
        self.assertGreater(status["requested"], 0)
        self.assertEqual(status["loaded"], 0)
        self.assertEqual(status["failed"], status["requested"])
        # No tile at all: the built-in road map stands in (no warning box); the credit line says why.
        self.assertIn('<div id="basemap-note" role="status" hidden="">', dom)
        self.assertIn("built-in road map (Stadia street tiles could not load)", dom)
        self.assertIn('class="map-shell no-basemap"', dom)
        n_loc = len(self.payload["locations"])
        self.assertIn(f'id="map-counts">{n_loc:,} of {n_loc:,} locations', dom, "every BEE location is drawn without tiles")

    def test_file_page_without_key_requests_no_tiles_and_explains(self):
        dom = self._run_browser("", over_http=False)
        status = json.loads(htmlmod.unescape(re.search(r'<pre id="basemap-status" hidden="">(.*?)</pre>', dom, re.S).group(1)))
        self.assertEqual((status["requested"], status["skipped"]), (0, "file_without_key"))
        self.assertIn("built-in road map (Stadia street tiles are not authorised for a page opened from disk)", dom)
        self.assertIn('<div id="basemap-note" role="status" hidden="">', dom)
        n_loc = len(self.payload["locations"])
        self.assertIn(f'id="map-counts">{n_loc:,} of {n_loc:,} locations', dom)

    def test_auth_error_tiles_are_detected_not_drawn(self):
        page = self.html.decode("utf-8")
        # Stadia's 401/403 body is a 512 x 512 PNG; only 256 x 256 tiles count as loaded.
        self.assertIn("img.naturalWidth !== 256 || img.naturalHeight !== 256", page)
        self.assertIn("tileStats.auth_failed++", page)
        self.assertIn("tileStats.skipped = 'stadia_rejected_domain'", page)  # a rejected domain stops tile requests

    def test_offline_road_map_is_simplified_osm_major_roads_and_places(self):
        ob = self.payload["offline_basemap"]
        self.assertGreater(len(ob["roads"]["major"]), 1000)
        self.assertGreater(len(ob["roads"]["primary"]), 1000)
        names = {q[0] for q in ob["places"]}
        self.assertTrue({"Mangaluru", "Kalaburagi", "Dharwad"} <= names)
        self.assertEqual({q[3] for q in ob["places"]}, {"city", "town"})
        for line in ob["roads"]["major"][:500] + ob["roads"]["primary"][:500]:
            self.assertEqual(len(line) % 2, 0)
            self.assertTrue(all(73.5 < line[i] < 79.0 and 11.0 < line[i + 1] < 19.0 for i in range(0, len(line), 2)))
        self.assertIn("data/processed/S23_osm_ka_roads_major.geojson", {i["path"] for i in self.report["inputs"]})
        self.assertEqual(bee.simplify_line([[0, 0], [1, 0.0001], [2, 0]], 0.01), [[0, 0], [2, 0]])
        self.assertEqual(len(bee.simplify_line([[0, 0], [1, 1], [2, 0]], 0.01)), 3)

    def test_browser_selftest(self):
        dom = self._run_browser("#selftest")
        self.assertIn('data-selftest="done"', dom, "self-test did not run (JavaScript error?)")
        m = re.search(r'<pre id="selftest-result" hidden="">(.*?)</pre>', dom, re.S)
        result = json.loads(htmlmod.unescape(m.group(1)))
        c, a = result["checks"], self.report["audit"]
        n_loc, n_rows = len(self.payload["locations"]), len(self.payload["rows"])
        self.assertEqual(c["district_paths"], 30)
        self.assertEqual(c["district_paths_with_area"], 30)
        self.assertEqual(c["locations"], n_loc)
        self.assertEqual((c["rows_on_map"], c["rows_unique"]), (n_rows, n_rows))
        self.assertEqual(c["fit_represented"], n_loc, "every location must be drawn (individually or in a group) at the fit view")
        self.assertLess(c["fit_items"], 1000, "the fit view should group points rather than draw thousands")
        self.assertEqual((c["max_zoom_points"], c["max_zoom_groups"]), (n_loc, 0), "every location individually reachable")
        self.assertEqual(c["drawn_when_off"], 0)
        self.assertEqual(c["represented_restored"], n_loc)
        self.assertTrue(c["districts_hidden"] and c["state_hidden"])
        self.assertEqual(c["audit"]["karnataka_bee_rows"], a["karnataka_bee_rows"])
        self.assertEqual(c["audit"]["coordinate_valid_rows_plotted"], a["coordinate_valid_rows_plotted"])
        self.assertEqual(c["audit"]["rows_excluded"], a["rows_excluded"])
        self.assertEqual(c["audit"]["rows_outside_karnataka_boundary"], a["rows_outside_karnataka_boundary"])
        self.assertEqual(c["audit"]["plotted_map_locations"], a["plotted_map_locations"])
        p = c["panels"]
        self.assertEqual((p["checked"], p["rows_checked"], p["mismatch_count"]), (n_loc, n_rows, 0))
        self.assertEqual(p["status_word_hits"], [])
        self.assertEqual(p["station_name_not_available"], n_loc)
        self.assertEqual(p["source_badges"], ["Bureau of Energy Efficiency (BEE)"])
        self.assertEqual(result["rendered_ids"], [l["id"] for l in self.payload["locations"]])
        for key, value in result["interactions"].items():
            if key != "search_matches" and key != "search_result_buttons":
                self.assertTrue(value, key)
        self.assertGreaterEqual(result["interactions"]["search_matches"], 1)
        b = c["basemap"]
        self.assertEqual(b["tile_url"], "https://tiles.stadiamaps.com/tiles/osm_bright/{z}/{x}/{y}.png")
        self.assertFalse(b["key_configured"])
        self.assertLess(b["max_marker_offset_px_z18"], 0.01, "markers sit on the same Web Mercator grid as the tiles")
        self.assertTrue(b["order_tiles_svg_canvas"] and b["tiles_ignore_pointer"] and b["canvas_ignores_pointer"])
        self.assertEqual(b["z_index_tiles_svg_canvas"], ["0", "1", "2"], "tiles below boundaries below BEE markers")
        self.assertGreater(b["tiles_requested_at_fit"], 0)
        self.assertLessEqual(b["tiles_requested_at_fit"], 30, "only tiles for the visible area are requested")
        self.assertTrue(b["tile_srcs_valid"])
        self.assertLessEqual(b["zoom_at_fit"], 8, "fit view shows the whole state")
        self.assertGreaterEqual(b["zoom_at_max"], 18, "zoom reaches street level")
        self.assertEqual(b["attribution"], "© Stadia Maps © OpenMapTiles © OpenStreetMap")
        self.assertEqual(b["attribution_links"], ["https://stadiamaps.com/attribution/", "https://openmaptiles.org/", "https://www.openstreetmap.org/copyright"])
        self.assertTrue(b["hidden_when_off"])
        self.assertEqual(b["represented_without_basemap"], n_loc)


if __name__ == "__main__":
    unittest.main()
