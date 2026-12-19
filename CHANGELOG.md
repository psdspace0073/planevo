# Changelog

Changes to methods, data and generated outputs. Details are in `OVERHAUL_IMPLEMENTATION_LOG.md` and the linked reports. Nothing here is committed unless git says so.

## 2026-12-14

### Intelligence Lookup in the Scenario Workspace (user request)
- New "Lookup" view beside Compare mode, Saved plans and History (`src/modules/lookup.js`). It follows the hierarchy of `mermaid-diagram (3).png`: a geography selector (district, town, industrial estate, ESCOM, highway, custom map circle), ten categories A–J, G's five nested groups and 87 metrics, each shown with its own map, table, chart or number.
- Read-only: it uses the workspace's baseline engine run and the bundle, never the edited scenario.
- `src/modules/scenario-map.js` gained a generic `lookup` overlay and `valueSpec()`. No second mapping system was added.
- New builder `src/evinfra/analysis/build_lookup_layers.py` writes `outputs/lookup/lookup_layers.json`, re-packed from existing S23/S72/S18/S19/S09/S68 tables; no download.
- Metric-by-metric audit: `LOOKUP_DATA_INTEGRATION_GAPS.md`.
- Tests: `node scripts/qa_lookup.mjs` (25/25) and `python -m unittest tests.unit.test_lookup_layers`.
- `scripts/qa_design_system.mjs` now waits 3.6 s for the page-transition curtain, which was lengthened to about 3 s.

### Separate pages with line-art transitions (user request)
- **Added:** `src/modules/page-views.js`. The landing page (hero, listed-to-usable, scale-up, CTA, FAQ), Scenario Workspace and Evidence & Data are now separate pages, chosen by the URL hash (`#scenario-workspace`, `#evidence-data`; Back and Forward work). The site is still one document, so `dist/` opens from disk. Between pages a navy curtain rises, the line illustration draws in (design system p.25 Storyboard B; p.07 line set) under the page title, and the curtain lifts away (after the Endel manifesto). Reduced motion gets a plain fade. Any `scrollIntoView` aimed at another page switches pages first (command bar, keys 1–3, decision notice). The landing hero draws the same line scene on load. Inactive pages are parked off-screen and hidden, not `display:none`, so the workspace map still paints the landing preview.
- **Changed:** the Uiverse pill style now applies to every button, primaries included (Cloud at rest, Cobalt-700 fill on hover; selected states stay filled). The "Street map" checkbox is removed, so the street map is always on. `dist/` inlines the two fonts in its stylesheet, because Chrome blocks font files over `file://`.
- **Tests:** `qa_design_system` 26/26, `qa_portion7` 21/21, `qa_portion8` 19/19, `qa_basemap` 20/20, `qa_site` 42/42 (dist, file:// and HTTP). `qa_portion5` 34/35 and `qa_portion1` 40/41 fail only on their earlier failures. Updated QA expectations: the keyboard "3" check waits for the transition, and the qa_portion1 token check expects the pill buttons.

### Button hover fill (user request)
- **Changed:** every text button is now a pill. On hover or keyboard focus, a cobalt-700 fill slides in from the left over 700 ms and the label turns white (after uiverse.io nathAd17/heavy-warthog-57, without its arrow). The rule is at the end of `design-system.css`. Info "i" buttons, the mobile menu toggle, map controls and disabled buttons are left out. Reduced motion turns the animation off. The arrows are gone from the hero CTA, "Back" and "Save snapshot & next".

### Design system completion (Terminal 2, user request)
- **Added:** Inter and Space Grotesk are bundled (`public/fonts/`, SIL OFL; `NOTICE.md`). The page previously fell back to the system font.
- **Changed:** every colour in `styles.css` and `scenario-workspace.css` is a brand token. Text uses the text-safe shades, and the chart series use brand hues; red, teal and purple are gone. Text is at least 11 px outside charts. Space Grotesk is used only at 18 px and above, and no serif is left. Controls are at least 32 px (40 on tablet, 44 on mobile).
- **Added to the top bar:** a breadcrumb (map extent), a Low / Central / High scenario switch (= Forecast Level P10 / P50 / P90), Search (Ctrl+K command bar: Go to, Actions, Ask Copilot) and the data as-of date. An EV Copilot entry (/) opens the planning assistant.
- **Added:** keyboard map (1-3, /, ?, Esc), toasts for saved plans, the tile-assembly loader for the first engine load, and a decision-date notification (Snooze 7 days). The map gets "View as table", and the chart toggles now read "View data".
- **Added to the landing page:** the "listed to usable" waterfall (operating status is shown as unknown, never zero), the scale-up tile cartogram (only Karnataka live), a call to action with a line illustration, and an FAQ. The hero action is an explore pill.
- **Not built:** see `OVERHAUL_IMPLEMENTATION_LOG.md`, "Design-system completion".

## 2026-12-13

### Portion 8: premise types and candidate locks (Terminal 3)
- **Added: commercial charging hosts** as candidate premise types: malls, large retail complexes, office and IT parks, large hotels, markets, highway services and dhabas (855 premises from OpenStreetMap, new dataset S72). Off by default; the default plan is unchanged.
- **Changed:** K-GIS public premises are three types (bus terminals, railway and metro stations, depots and truck terminals); older saved plans are translated.
- **Added:** each candidate shows its premise type, presumed ownership and hosting status. A private site is never shown as deployable until a host agreement and public access are recorded.
- **Added: Modify Candidate Sites** on the map: lock or exclude sites with a reason, review, Save or Cancel. Replaces the one-click buttons. Python now honours premise types, locks and exclusions too.

### Portion 6: Phase 3-4 parameters (Terminal 1)
- **Changed: Charging Supply Confidence** (was "Capacity evidence scenario") now also drives district-unit states, capacity bands and decision dates; before, they always used the central capacity. Central gives the same results as before.
- **Removed:** the separate availability control (it follows supply confidence) and, from the interface, the capacity-model and utilisation controls (the layered model is always used).
- **Changed:** queue waiting limit and viability are percentage sliders (1-100%); road detour factor and minimum nearby amenities are continuous sliders, amenities with a custom value; GST takes a custom rate.
- **Added:** EV retirement works in the Python engine too. At 10% the Dec 2027 fleet is 22% lower; the requirement stays norm-bound at 1,942.
- **Changed:** new car-charger technology now changes Python costs and capacity too; the planned chargers are shown in site details, the Portfolio table, the CSV and the map legend.
- **Changed:** corridor sides is a One side / Both sides toggle; minimum registrations appears only when the data contain units it affects.
- **Renamed:** Requirement Pooling, Inventory Check, Local EV Growth Trend.

### Portion 5 closed (third session)
- **Added: Infrastructure Edit Mode** on the map: remove, upgrade or commission, with pending changes, Save and Cancel. Off by default; scenario only.
- **Changed:** a commissioned site now has the planner's configuration (one 60 kW car charger, two 12 kW light-EV chargers).
- **Added:** Python honours the assess-at date, the adoption adjustment, the vehicle categories, per-category public shares and scenario edits; a parity check compares 12 such variants with the browser.
- **Changed:** per-unit extra chargers are labelled with the date of the fleet they use.
- **Added:** plans saved before these changes are translated on load, and the translation is reported.
- **Changed:** the Impact tiles state the statewide validated horizon from the backtest (to 2028-03).

### Portion 4 closed; Portion 5 started (second session)
- **Added: planning by ESCOM area** (BESCOM, MESCOM, HESCOM, GESCOM, as groups of district units) **and by town** (`plan.town`, K-GIS urban local body). CESC cannot be planned as an area: its sections are not held.
- **Added: Compare mode.** Two or three independently editable plans side by side, each with its own engine run; the workspace plan changes only when a view is adopted.
- **Added:** an entered value for highway spacing, access threshold and substation distance, labelled "(entered)".
- **Added:** a shared assistant record on the local server (`outputs/assistant/audit_log.jsonl`, gitignored, lines only ever added).
- **Changed: "Chargers Included in Count"** (B: BEE-listed, C: crowd map, Private) replaces the evidence-grade and restricted-access controls. The default (B + C) gives the same plan as before. Saved plans keep everything except the old grade setting.
- **Removed:** the separate working-share input. The supply evidence set is the only source of the working share; no default result changed.
- **Changed:** Low DC charger power is labelled 30 kW, the value the calculation always used (it said 25).
- **Renamed:** EV Adoption Scenario Adjustment, Settlement Prioritisation, Forecast Level (three positions: the engine has no other percentiles), Forecast Interval Method (shown where it has an effect), Vehicle Categories Included in Public Demand.
- **Added:** ★ beside planning horizons that the rolling-origin backtest does not validate: 2028-12, 2029-12 and 2030-12. The default 2027-12 is validated.
- **Added:** an optional public charging share level per vehicle category (S38 gives one per category).
- **Corrected:** the settlement-prioritisation reference figures are those of the current 610-site plan (75.72 lakh people), not the older 7.70 million.

### Portion 3 closed; Portion 4 started
- **Changed: the standard plan is now 610 sites (was 622).** Prisons, defence land, police compounds, restricted campuses and premises without recorded public access are no longer chosen automatically. `reports/PREMISES_ELIGIBILITY_2026-12-13.md`.
- **Added:** Simple view beside the Analyst view; planning for chosen districts; coverage goals; the Decision file tab (file note, robust sites, what would change the plan, cost of each rule, data worth asking for, work packets, list review, commitments); "Which charger count to quote"; a planning assistant.
- The assistant works with built-in rules. Gemini can be connected with a key and is then the default (tried live with 10 requests); Groq has not been tested live.
- Committing a site or ruling it out now needs a reason.
- The planner's own holdout test moved from 1.47 to 1.46 (bar 1.50, still not met). The figure is no longer typed into interface text.

### Added (Portion 3: D7, D10)
- **Corridor planning (D10).** Plan one highway, or a section between two towns, as a planning scope: N sites, each direction or either side. Shown in the Highways tab, Phase 5, the map, the Impact tiles and the exports.
- **Upgrade or build (D7).** Listed sites can compete with new sites for the same budget. A new tab compares the options by priority, budget and grid cost.
- **Site target.** The planner can stop at N sites (question D2). Also new: an optional weight for car capacity shortfall.
- `P1_P2_TRACEABILITY.md`: 60 questions with status, data, view and test.

### Changed
- `dist/` no longer contains the Assembly Constituency outlines, because the K-GIS licence does not clearly allow redistribution. The layer shows as unavailable there.
- Plans that cover different areas are no longer compared with each other in the Impact tiles or on the map.
- The engine bundle also holds road-side geometry, and grid distance and ESCOM for listed sites. With the new options off, all results are unchanged.

### Corrected
- The 16 known unit-test errors are not all missing raw data: 12 are because `pytest` is not installed, 2 need S13 and 2 need a missing checksums file.


### Changed earlier the same day
- **Private-car and e-auto forecasts beyond 12 months (provisional, not independently validated).** The log-linear model no longer compounds growth after month 12. Private cars in 2030: 164,743 → 83,186. e-autos: 59,286 → 30,280. Base-case extra car chargers in 2030: 5,648 → 3,572. Months 1–12 and the selected sites are unchanged. The previous method stays available as `forecast.long_horizon_trend = compounding`. Report: `reports/LONG_HORIZON_FORECAST_CORRECTION_2026-12-13.md`.
- Regenerated: engine bundle, `outputs/prediction/`, parity report and the 14 engine-stamped studies. Previous copies: `reports/long_horizon_correction_2026-12-13/before/`.

### Added
- **Assembly Constituency boundaries (S70, K-GIS):** 224 constituencies, validated, as a separate map layer that is off by default. Non-commercial licence. No EV figures by constituency. Report: `reports/ASSEMBLY_CONSTITUENCY_BOUNDARIES_2026-12-13.md`.

### Portion 7 (Terminal 2, not yet closed)
- **Budget or target (P55):** ₹50 crore is now labelled as an illustrative reference until a budget is entered. A number of sites or a coverage goal is no longer capped by the budget: the plan reports the estimated money needed (not approved funding). New setting `plan.budgetEntered`.
- **Planning priority (P57-58):** Efficiency, **Balanced** (new: Efficiency objective with 50% equity priority) and Equity. The equity slider says when it has no effect.
- **District minimum (P62)** and **untagged fuel category (P49)** now work in the Python engine too, with the same results as the browser. Short units are reported per unit with a reason; stations given B by the setting are labelled as assumed.
- Substation layer options numbered (P50). Default plan unchanged (610 sites).

