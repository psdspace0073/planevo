# Planevo: EV charging infrastructure planning for Karnataka

**Live demo: https://planevo-karnataka.vercel.app** (open it and choose *Scenario Workspace*)

Planevo helps a transport department, an ESCOM or a city decide **where public EV chargers should go, how many, by when, and at what cost**. It joins vehicle registrations, charger listings, population, roads, the power grid and land use into one planning engine. You change an assumption, the whole plan recalculates in the browser, and every number on screen can be traced back to the source file it came from.

Karnataka is the pilot state. The pipeline is built state by state, so other states can follow with the same code.

---

## What makes it different

- **Honest about the data.** A listed charger is not an operational charger. A registering office (RTO) is not a district, and a modelled estimate is not an observation. Planevo keeps these apart all the way through. Missing months stay missing rather than becoming zeros, and every assumption is labelled as one.
- **The whole engine runs in your browser.** The forecasting, gap, capacity and site-selection stages are re-implemented in JavaScript as a cached dependency graph. Moving a slider re-runs only the stages that depend on it, usually in under a second. A parity suite checks that the browser engine gives the same answers as the Python reference engine.
- **One page, no install, no server.** `scripts/build_site.py` packs the whole site and all its data into a folder that opens by double-click. The data file carries the SHA-256 of every source output.
- **An AI assistant that cannot invent numbers.** The planning assistant (Gemini) only translates a request such as "plan 1,250 sites, balanced, ready by Dec 2027" into engine settings. You see the proposed settings and confirm them, and then the engine does every calculation. The model's text never reaches the results.
- **Built for officers, with depth for analysts.** *Simple* mode is five cards: Where, How much, What matters most, By when, Which sites. *Analyst* mode exposes the full five-phase parameter set, where each parameter carries its source, range and status.
- **Plain Python and plain JavaScript.** The engine and builders use only the Python standard library, and the frontend has no framework and no build step beyond a small bundler script.

## Features

| Area | What you can do |
|---|---|
| **Scenario workspace** | Set the area (state, district units, an ESCOM area, a town or one highway corridor), the limit (a budget, a number of sites or a coverage goal), the priority (efficiency, balanced or equity), the planning horizon and the allowed site types. The plan, map and numbers update live. |
| **Map** | District-unit colouring by shortage, demand, access or spend, with layers for planned sites, chargers, highway gaps, towns without chargers, under-served settlements, population, KPTCL substations, industrial estates and transport premises. Includes view presets, *Hide all layers* and *Reset* controls, and a street basemap. |
| **Numbers at a glance and Act first** | A verdict on whether the plan keeps up with demand, the date demand overtakes capacity, and a ranked list of the district units that must decide now, with the reason for each. |
| **Intelligence lookup** | 87 read-only metrics for any district, town, highway or custom area, in ten categories: charging infrastructure, EV registrations, current demand, gaps, access, grid, urban statistics, mobility centres, employment and charger financials. |
| **Compare plans** | Up to three independently editable copies of a plan side by side (for example *least cost for 75% reach* against *fair spread*), with adopt-back. |
| **Financial plan** | Capital cost by site and unit, PM E-DRIVE category splits, the public money needed, field-verification cost, and operator economics at the KERC EV tariff, kept separate from capital totals. |
| **Corridor planning and upgrade or build** | Close fast-charging gaps along a named highway in one or both directions, and choose between upgrading listed sites and building new ones. |
| **Premise eligibility and site locks** | Sites must be on eligible premises. By default these are fuel stations, public parking, bus stations and government premises. You can also allow K-GIS bus terminals, railway and metro stations and depots, plus optional commercial hosts such as malls, markets and highway dhabas. An officer can lock or exclude a site with a recorded reason. |
| **Decision file** | Re-runs the plan under every assumption range and reports the sites chosen under every assumption, the cost of each rule, and the data most worth requesting from ESCOMs. |
| **Evidence and data** | A catalogue of every source with its licence, coverage, retrieval date and limits, and a **Download the data** panel: open-licence files with size and SHA-256 come straight from the project's GitHub release, and every other source links to its publisher. |

## Headline results (Karnataka, current engine run)

Every figure below is checked against `outputs/prediction/engine_summary.json` by `tests/unit/test_doc_numbers.py`, so the README cannot drift from the engine.

| Step | Result |
|---|---|
| Forecast | Next 12 months: 334,193<!--n:forecast.next_12_months.p50:int--> new battery-EV registrations (median). The backtest-selected model scores MASE 0.635<!--n:forecast.mean_mase:f3--> against 1.065<!--n:forecast.seasonal_naive_mase:f3--> for a seasonal-naive baseline. The 80% range covered 67.5%<!--n:forecast.test_f_coverage:pct1--> of held-out months, so the interval is still too narrow. |
| Supply | 6,384<!--n:supply.sites:int--> evidence-graded charging sites (BEE, Open Charge Map, OpenStreetMap), of which 1,501<!--n:supply.car_capable_public_sites:int--> are public and car-capable. These are listed sites, not confirmed operational ones. |
| Gaps | 31.0%<!--n:gaps.dc_compliant_share:pct1--> of highway length meets the 20 km fast-charger spacing norm. 718<!--n:gaps.urban_gap_cells:int--> urban 1 km cells have no charger, and 52.4%<!--n:gaps.car_access_beyond_10km_share:pct1--> of settlements are more than 10 km from a car-capable site. |
| Requirement | 1,942<!--n:requirements.car_family.base.requirement_2027_12:int--> additional car-charging sites needed by Dec 2027 in the base case (central range 1,413<!--n:requirements.car_family.central_low.requirement_2027_12:int-->–3,495<!--n:requirements.car_family.central_high.requirement_2027_12:int-->). |
| Plan | 612<!--n:portfolio_efficiency.sites:int--> candidate sites for an illustrative ₹50 crore budget. The planner's objective is 1.086<!--n:portfolio_efficiency.objective:f3--> against 0.438<!--n:portfolio_efficiency.best_baseline_objective:f3--> for the best simple rule. |
| Validation | Pre-registered holdout backtest: **FAIL**<!--n:backtest.verdict:str-->. The planner found 1.46<!--n:backtest.ratio_planner_to_random:f2-->× more of the sites that later appeared than random placement did. That is clearly above 1, but short of the 1.5× bar set in advance. |

The failures are reported as they are. Every site is a model-selected candidate, not an approved, available or operational location.

## How it works

```
data/raw  (VAHAN, BEE, OCM, OSM, WorldPop, Census, K-GIS, KPTCL, KERC ...)   gitignored, licence-bound
   │  src/evinfra/analysis/build_*   evidence builders: each checks hashes, never overwrites, writes data/processed/S##_*
   ▼
src/evinfra/prediction/             Python reference engine
   forecast → supply → gaps → capacity → requirements → candidates → planner → decision support
   │  python -m evinfra.prediction.dynamic_bundle
   ▼
outputs/dynamic/engine_bundle.json  everything the browser engine needs
   ▼
src/engine/engine-core.js           the same stages as a cached dependency graph (parity-tested against Python)
src/modules/*.js                    workspace, map, lookup, compare, financial plan, decision file, assistant
   │  python scripts/build_site.py
   ▼
dist/                               one self-contained page + one data file (SHA-256 per source)
```

- **Demand.** VAHAN battery-EV registrations (`Electric(BOV)` + `Pure EV`; hybrids kept separate) by registering office and month. A backtested model is chosen per vehicle segment, and population (WorldPop 2025, scaled to Census 2011 district shares) places demand inside each district unit.
- **Supply.** BEE charger rows (8,246 in Karnataka), Open Charge Map and OpenStreetMap are matched within 100 m (the radius with the best F1 score on labelled pairs) and graded by evidence. Availability shares come from reported Karnataka operating data.
- **Capacity.** A layered model gives nameplate, operational and practical capacity, with practical capacity limited by Erlang-C queueing at a busy-hour waiting standard. Demand above practical capacity sets the shortage date.
- **Siting.** A budgeted greedy planner scores candidate premises in efficiency or equity mode, with grid screening against KPTCL substations, a district minimum, eligibility rules and officer locks.
- **Timing.** The decision date is the shortage date minus the lead time. Lead times and grid-connection limits come from programme records and KERC regulations.

The full method, assumptions and limits are in [`MODEL_AND_METHODOLOGY.md`](MODEL_AND_METHODOLOGY.md), and every parameter is in [`PARAMETER_REGISTER.md`](PARAMETER_REGISTER.md).

## Run it yourself

**Just use it:** open the [live demo](https://planevo-karnataka.vercel.app).

**Run locally** (Python 3.11+ and nothing else). The repository already contains the engine outputs the site needs:

```sh
python scripts/serve_local.py            # http://127.0.0.1:8000
```

**Build the single-folder site** that opens by double-click:

```sh
python scripts/build_site.py             # writes dist/ ; --check compares without writing
```

**Optional extras:**

- **Planning assistant:** set `GEMINI_API_KEY` and `EVINFRA_GEMINI_MODEL` in the environment or a `.env` file, then start `serve_local.py`. The key stays on the server.
- **Basemap:** both maps draw a built-in road map (OpenStreetMap major roads, cities and towns). No street tiles are downloaded, so no key or network is needed. To add a tile provider, put its URL template in `PROVIDERS` in `src/modules/basemap.js`.
- **Hosted with the assistant:** the live demo runs the same `/api/assistant` handler as a small serverless function, so the key never reaches the browser.

**Rebuild from raw data.** The raw and processed datasets are not in this repository; several are large or licence-bound. Each source's URL, retrieval date, licence and builder are listed in [`configs/source_register.csv`](configs/source_register.csv). With `data/` in place:

```sh
PYTHONPATH=src python -m evinfra.prediction.pipeline --check     # rebuild in memory, exit 1 if any output differs
PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle       # browser engine bundle
```

Every builder refuses to overwrite a different existing output unless it is given `--force`.

**Download or publish the data.** The data held in this project, about 1.4 GB in 170 files from 58 sources, is on the [`data-2026-12-19` release](https://github.com/psdspace0073/planevo/releases/tag/data-2026-12-19). On the site, open a source card on Evidence & Data and use its Download section. Each file has its SHA-256 and a preview of its first rows. A few copyrighted or restricted sources are not copied (see [Data and attribution](#data-and-attribution)), and their cards link to the publisher. To publish more data:

1. Put the file in `data/` and add its row to `configs/source_register.csv`.
2. Add its source ID to `sources` in `configs/data_release.json`. If its licence is not stated or not confirmed, also add the ID to `unconfirmed_terms`. If it is copyrighted or restricted, add it to `withheld` with the reason instead.
3. Run `python scripts/publish_data.py`, which uploads the new files (needs the GitHub CLI) and updates `outputs/web/data_downloads.json`.
4. Rebuild the site.

## Tests

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_*.py'
node tests/js/parity.mjs                  # browser engine = Python engine
node scripts/qa_site.mjs                  # headless-Chrome checks of the built site (needs Chrome)
```

Without the raw datasets, tests that rebuild from `data/` error or skip. One parity check also reads an older commit that this repository's history does not contain. See [`TESTING_AND_VALIDATION.md`](TESTING_AND_VALIDATION.md) for what each suite covers.

## Repository layout

| Path | Contents |
|---|---|
| `index.html`, `src/modules/`, `src/engine/` | the web app: pages, workspace, map, and the browser engine |
| `src/evinfra/` | Python: ingestion, evidence builders, prediction engine, validation |
| `configs/` | engine configuration, source register, RTO-to-district crosswalk |
| `outputs/` | generated engine outputs that the site reads |
| `reports/`, `docs/` | evidence, validation and method reports |
| `scripts/` | local server, site builder, browser QA |
| `tests/` | Python unit tests and JavaScript parity checks |

## Known limits

- No recovered source gives operating status, sessions or uptime per charger, so capacity uses reported statewide availability shares.
- Demand is observed per registering office (RTO). District units are groups of RTOs on Census 2011 polygons, and demand is never split below them.
- Grid screening uses distance to substations. Spare transformer capacity and feeder load are not known.
- Long-horizon forecasts beyond 12 months are provisional, and the backtest verdict above stands as reported.

The open items are tracked in [`reports/OUTSTANDING_SHORTCOMINGS.md`](reports/OUTSTANDING_SHORTCOMINGS.md).

## Data and attribution

Sources include VAHAN (MoRTH), the BEE public charging-station list, Open Charge Map, OpenStreetMap (ODbL), WorldPop 2025 (CC BY 4.0), Census 2011, LGD, K-GIS/KSRSAC layers, KPTCL, KERC tariff orders and MHI programme records. Each source's terms are recorded in `configs/source_register.csv`. Assembly Constituency boundaries (K-GIS) are non-commercial and are **not** included in this repository or the built site. Third-party fonts and design references are listed in [`NOTICE.md`](NOTICE.md).

**Redistribution and takedown.** The data release mixes two kinds of source:

- **Open licence.** OpenStreetMap (ODbL), India Data Portal (ODC-BY) and WorldPop (CC BY 4.0) files are redistributed under those licences. Keep the attribution each one asks for.
- **Terms not stated or not confirmed.** This covers the sources listed in `unconfirmed_terms` in `configs/data_release.json`: government web pages, gazettes and orders, the BEE list, VAHAN exports, KPTCL and ESCOM documents, K-GIS layers, published reports from ICCT, WRI, CEEW and IEEFA, and the tables derived from them. Their publishers have not stated reuse terms, or the terms have not been confirmed. They are shared in good faith, unmodified, for non-commercial research, reference and the reproducibility of this project's results.
  - All rights stay with the original publishers. Inclusion here grants no licence, and the MIT License does not cover them.
  - Cite the publisher, and check their terms before any further reuse, especially commercial use.
  - **If you hold rights in any of these files and want it removed, open an issue on this repository, and the file will be taken down from the release and the site.**

Copyrighted or restricted sources are not redistributed at all: the CSTEP reports (S38, S44, S45), a news article (S50), a company web page (S53) and the K-GIS Assembly Constituency outlines (S70).

The data is provided as-is, without warranty of accuracy, completeness or fitness for any purpose.

## Licence

The code is released under the [MIT License](LICENSE). The data keeps its own terms: files under `outputs/` and `data/` derived from third-party sources (for example OpenStreetMap under ODbL, WorldPop under CC BY 4.0) are covered by those sources' licences, not by MIT.
