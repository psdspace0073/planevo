# Day 5 final validation and demo readiness

**Date:** 2026-11-30  
**Scope:** Final validation of the Karnataka Planevo prototype. No raw or processed source dataset was modified. No dependency was installed.

## 1. Final module inventory

| Module | Implementation / local output | Validation status and boundary |
|---|---|---|
| Evidence | `src/modules/evidence.js`; `outputs/web/evidence_catalogue.json` | Source inventory, availability/search filters, coverage, counts and limitations. Data is local; metadata may describe national source coverage, but no Telangana records are exported. |
| Observed Demand | `src/modules/demand.js`; `outputs/web/observed_demand.json` | Karnataka monthly published BEV-value sums and annual RTO comparisons from S26/S24; Jan 2022–Sep 2026, with 2026 partial and missing publication values preserved. Registrations are flows, not fleet stock. No district join. |
| Gap Analysis | `src/modules/gap-analysis.js`; `outputs/gap_analysis/coverage_analysis.json` and `charging_inventory.json` | OCM and OSM source records remain separate. Census 2011 record coverage and source-attribute completeness are shown; no adequacy score or demand-to-charger ratio. |
| Site Selection | `src/modules/site-selection.js`; `outputs/site_selection/candidate_analysis.json` and `candidate_zones.geojson` | One Gadag Census 2011 district investigation zone based on zero assigned OCM and OSM records in selected snapshots. No candidate point, parcel, demand join, ranking or shortage claim. |
| Financial Model | `src/modules/financial-model.js`; `outputs/financial_model/scenario_model.json` | Editable illustrative AC, DC and mixed configurations, three scenarios, cost breakdown and sensitivity. All default financial inputs are unsourced; outputs are not forecasts, viability findings or bankable estimates. |
| Karnataka Map | Link in `index.html` and app navigation to `outputs/maps/karnataka_ev_charging_map_redesign.html`; original fallback also present | Existing OCM/OSM map layers remain distinct. The existing tests check record counts, source separation, payload and fallback integrity. Three headless Chrome checks remain blocked by Chrome aborting before DOM output (see tests below). |

## 2. Pre-change project audit

The required source-of-truth, recovery, validation and Day 4 reports were reviewed. All five local data modules are imported and initialized by `src/app.js`; the map is linked from the workspace and map module. The corresponding generated JSON/GeoJSON files exist. The landing page contains all module sections and map links. Local paths are used for module data and the hero image.

Data checks confirmed the demand export is Karnataka statewide/RTO-level, its latest month is September 2026, and its provenance says no Telangana rows were exported. The charger inventory contains 386 OCM and 67 OSM records under separate source keys; the total 453 is a record count, not a unique-station count. Gap output says no RTO-to-district mapping was applied. The Gadag output is explicitly an evidence-verification zone. S28 zero-fill limitations remain disclosed in the demand output and source documentation.

## 3. Stabilization change

The finance page previously labeled utilization as a percentage without explaining the nameplate-energy assumption. The visible disclaimer now states that annual energy uses rated kW × 24 hours × operating days × utilization, and that utilization is not observed occupancy, demand or availability. The finance calculator status now distinguishes invalid values from blank inputs and tells the user to correct out-of-range assumptions. The inputs and calculation method were not changed.

## 4. Financial model verification

The model uses these formulas:

- Initial CAPEX = (hardware + civil/installation + connection/upgrade) × capital-cost multiplier.
- Annual energy = total rated kW × 24 hours/day × operating days/year × utilization fraction.
- Revenue = annual energy × charging tariff.
- Electricity purchase cost = annual energy × purchase tariff.
- Maintenance = scenario-adjusted hardware CAPEX × maintenance rate.
- OPEX = electricity cost + maintenance + annual software + annual lease.
- Operating margin = gross charging revenue − modeled OPEX.
- Simple payback = initial CAPEX / operating margin, only for a positive margin.
- Break-even utilization covers modeled lease, software and maintenance against the tariff spread before CAPEX; it is null for a nonpositive tariff spread or zero annual capacity.

Independent arithmetic reproduced all nine configuration/scenario results and all **189 sensitivity points** (nine scenarios × 21 points). This included CAPEX, energy, revenue, electricity cost, maintenance, lease, software, OPEX, margin, payback, break-even and sensitivity outputs. Zero values remain numeric; blank inputs return incomplete calculations. A zero/nonpositive tariff spread does not yield a break-even utilization.

All cost, tariff, utilization, lease, maintenance and software defaults are project-authored placeholders with no verified source, geography or date. Revenue is gross modeled charging revenue. Positive margins in some illustrative cases are not evidence of commercial viability. The model excludes taxes, financing, demand charges, time-of-use effects, downtime, payment fees, grid feasibility and quoted connection costs, land acquisition, lifecycle effects and other local operating terms.

## 5. Tests and validation commands

The project `.venv` was present and contained pytest 9.2.0. No installation was needed.

### Full suite

```sh
.venv/bin/python -m pytest -q
```

**Result:** 143 passed, 3 failed, 0 skipped (146 total). The three failures are `test_browser_deep_link_shows_flagged_record`, `test_browser_mobile_layout_keeps_map_and_panels_available`, and `test_browser_selftest`. Each invokes the local Google Chrome 158 headless binary, which exits `-6` with empty stderr before returning a DOM. The failures are environmental browser-startup failures; they do not establish that those browser behaviors pass.

### Map tests

```sh
.venv/bin/python -m pytest tests/maps -q
```

**Result:** 12 passed, 3 failed, 0 skipped. The same three headless Chrome checks fail with exit code `-6`. Other map build, source-count, payload, data, and fallback tests pass.

### Export and Day 4 focused suites

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests/unit -p 'test_web_export.py' -v
```

**Result:** 6 passed.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests/unit -p 'test_gap_analysis.py' -v
```

**Result:** 8 passed.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -m unittest discover -s tests/unit -p 'test_day4_modules.py' -v
```

**Result before the Day 5 copy change:** 6 passed. After the copy change, the full pytest run above includes these tests and passed them. The test asserts that the utilization disclosure is visible in the page and that invalid-input state messaging exists in the finance module.

### Export reproducibility and source integrity

```sh
python3 src/web_export/build_web_data.py
python3 src/gap_analysis/build_gap_analysis.py
python3 src/site_selection/build_candidates.py
python3 src/financial_model/build_financial_model.py
```

All four builders reported **unchanged** outputs on the final run, including the two web exports, two gap outputs, two candidate outputs and finance model output. Each refuses to overwrite different generated bytes.

```sh
shasum -a 256 -c data/metadata/checksums_sha256.txt
```

**Result:** return code 0; 301 checksum entries verified, 0 failures. This includes the registered source artifacts and Day 4 generated outputs. No data builder rewrote a source dataset.

Additional read-only validation independently checked the candidate count and geography, source separation, Karnataka demand scope, no RTO-to-district join, all 18 page links and direct frontend selectors. A generated “show more” selector in the gap module is created dynamically and was treated accordingly. These checks passed.

## 6. Browser and local-resource verification

The local server was started on `127.0.0.1:8000`. A read-only HTTP smoke check fetched the landing page, five frontend modules, generated evidence/demand/gap/candidate/finance files, the map HTML and hero image: **16 of 16 returned HTTP 200**.

This was not a browser interaction test. Chrome’s three test invocations abort before DOM output. The in-app browser runtime also failed to initialize in this environment (`missing field sandboxPolicy`). Therefore no browser console inspection, interactive filter/calculator exercise, or desktop/mobile visual inspection was completed. Responsive layout and interaction behavior remain to be rehearsed in a working local browser.

## 7. Files changed for Day 5

- `index.html` — made the utilization/nameplate-energy explanation visible in the finance disclaimer.
- `src/modules/financial-model.js` — distinguishes invalid assumptions from incomplete inputs in its live status message.
- `tests/unit/test_day4_modules.py` — verifies the visible utilization explanation and invalid-input message are present.
- `README.md` — clarified build/start commands, `.venv` test invocation, and links to the demo and validation reports.
- `reports/demo_script.md` — added the staged presentation script and claim guide.
- `reports/day5_final_validation.md` — this report.

No other frontend modules, source records, raw data, processed data, map files, or unrelated project files were changed for Day 5.

## 8. Known limitations and remaining blockers

- **Browser release gate:** rerun the three Chrome checks and manually inspect the local page in a working browser. Verify console/network logs, controls and calculator input changes, plus desktop/mobile layout. The local HTTP checks only verify file serving.
- Candidate zone is based on selected source snapshots, not current verified infrastructure or demonstrated shortage. Census 2011 geography is historical; boundary redistribution terms remain unresolved.
- VAHAN observations remain RTO-level. No authoritative RTO boundaries/crosswalk or district demand estimate is present. Missing S26 cells remain missing; 2026 is partial through September. S28 is excluded from observed demand due to its zero-fill limitation.
- OCM/OSM data may be incomplete; status is not independently verified. Records remain source-specific and not confirmed unique physical stations.
- Financial assumptions are unsourced illustrations. Verified vendor, utility, land and operating terms are required before investment use.
- Optimization, proposal generation, site suitability and field validation are not implemented.

## 9. Startup instructions

From the project root, regenerate local outputs and start the server:

```sh
python3 src/web_export/build_web_data.py
python3 src/gap_analysis/build_gap_analysis.py
python3 src/site_selection/build_candidates.py
python3 src/financial_model/build_financial_model.py
python3 -m http.server 8000
```

Open <http://localhost:8000> and stop the server with Ctrl+C. If the project `.venv` is available, run tests with `.venv/bin/python -m pytest -q`.

**Demo script:** `reports/demo_script.md`.

## 10. Readiness assessment

**Data and build readiness: good for a scoped prototype demonstration. Browser readiness: not fully verified in this execution environment.** All generated exports rebuild byte-identically, source checksums pass, local page/data assets are served, and the full suite has 143 passing tests. The three Chrome startup failures remain open. Present the product as an evidence-review prototype with explicit source limits and illustrative finance scenarios; do not claim construction-ready locations, validated adequacy, or bankable investment recommendations.

