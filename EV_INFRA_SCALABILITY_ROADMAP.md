# EV Infra Platform: Scalability Roadmap

**Date:** 14 December 2026.
**Subject:** EV Infra Map India, the Karnataka pilot (Planevo interface).
**Type:** an audit, research and product-strategy study. Nothing in the prototype was changed for it.

**Method.**
- **Code.** I read the repository: the engine, the modules, the Python pipeline, the configuration, the source register, the generated outputs, and the audit and implementation documents.
- **External.** External claims come from primary sources where I could reach them: official guidelines, gazette text, ministry and agency sites. Secondary sources were used only where no primary source was reachable, and they are marked as such.
- **Not run.** I did not run the test suites for this report. Test and parity figures are quoted from generated reports in the repository (for example `outputs/dynamic/parity_report.json`) and are dated by those files.

**How to read the status labels.** Every capability in this report carries one of five maturity labels. Section 13 also proposes them for the interface.

| Label | Meaning |
|---|---|
| **W: Working** | Implemented end to end on real data, with an automated check in the repository |
| **L: Working, limited** | Works, but with a documented data or method limit that changes how the result may be used |
| **P: Proposed integration** | A source or interface exists outside the project. We have not connected it |
| **F: Future development** | Needs new design and code. Neither the data nor the method is in the project |
| **I: Needs an institutional partner** | Cannot be built without an agreement, data access or a mandate from another body |

---

## 1. Executive summary

**The central question.** How can the Karnataka prototype become a reusable institutional platform for policymakers, ICAT, industry and researchers? And what should we build, integrate or demonstrate to make that adoption credible?

**Short answer.**
- The prototype's lasting asset is not the map. It is a **deterministic, evidence-graded planning engine with a provenance discipline.** It has:
  - one parameter registry (82 browser parameters across five phases);
  - a browser engine that matches the Python pipeline (156 of 156 parity checks passing);
  - hashed inputs, never-overwrite builders and status-tagged outputs;
  - a decision file that shows why each site was chosen and under which assumptions it would drop out.
- Few public tools in India combine these. National portals (BEE EV Yatra, NITI e-AMRIT, the PM E-DRIVE portal) locate chargers or administer subsidy. Dashboards (CEEW-CEF, Climate Trends) track registrations. **None of the platforms reviewed turns registrations, listed supply, norms and subsidy rules into a budgeted, auditable siting plan.**
- **Scale with one engine, not a separate product per stakeholder.** The same engine and data layer should serve everyone. What differs between stakeholders is three things:
  - **(a) access and data permissions:** who sees which layer;
  - **(b) the front door:** an officer planning workspace, a technical compatibility view, a research data release, an industry opportunity view;
  - **(c) the state profile:** boundaries, registration offices, ESCOMs, tariffs and policy rules.
- **Do first, in order.** Seven items carry most of the value (section 15):
  1. Make the source and capability registry complete and machine-readable. S68, S69 and S71 are used by the engine but are missing from `configs/source_register.csv`.
  2. Lift every Karnataka-specific fact into a **state profile**, without changing behaviour.
  3. Make **scenario files** first-class: export, import and headless rerun with hashes.
  4. Align the proposal export with the **PM E-DRIVE Annexure C** proposal format that nodal agencies must file.
  5. Build a **charger–vehicle compatibility registry** from data we already hold. This is the natural bridge to ICAT.
  6. Define a **charger status and verification intake schema** compatible with OCPI and the MHI "National Unified Hub". It stays empty until a partner supplies data.
  7. Publish a **versioned research release** of the redistributable subset only.
- **How to show the roadmap in the prototype.** Use a **Capability Maturity Map with stakeholder lenses** (Option E, section 13). It is generated from the same registry that gates the build, so no "working" badge can appear without a passing check behind it. Partner-dependent items (ICAT, the Unified Hub, ESCOM feeds) appear only as dashed "needs a partner" boxes, never as live features.
- **Risks that decide credibility.**
  - Weak validation: the pre-registered planner backtest fails (ratio 1.46 against a 1.5 target), and forecast intervals under-cover (64.3% empirical, 73.0% conformal, against 80%).
  - Licence limits on redistribution: BEE needs acknowledgement; the OCM licence varies per record; the S70 boundaries are non-commercial only; most Karnataka government documents state no terms.
  - No operating-status data exists anywhere in the project.

  These must be shown, not hidden, before any institution relies on the platform.

---

## 2. Current prototype: capability and parameter audit

### 2.1 What exists, structurally

| Layer | What it is | Evidence in the repository |
|---|---|---|
| Source data | 88 register rows (S01–S72 plus H5), raw files kept unchanged, each with a manifest and SHA-256 | `configs/source_register.csv`, `data/metadata/` |
| Builders | One Python builder per derived dataset. `--check` compares; nothing overwrites | `src/evinfra/analysis/*`, `src/evinfra/ingestion/*` |
| Python engine | Stages 0–8: ingest, supply, forecast, gaps, requirements, costing, planner, backtest, national | `src/evinfra/prediction/pipeline.py`, `ARCHITECTURE.md` |
| Browser engine | The rule-based stages re-implemented as a cached dependency graph. 82 parameters in 5 phases | `src/engine/engine-core.js` (`buildParams`, `createEngine`) |
| Bundle | The Python output packed for the browser | `outputs/dynamic/engine_bundle.json` (built by `evinfra.prediction.dynamic_bundle`) |
| Interface | Scenario Workspace: one navigation above the map; Simple view; Compare; Saved plans; Decision file; Lookup; Financial plan | `src/modules/scenario-workspace.js` (`GROUPS_NAV`), other modules |
| Delivery | `dist/`: one HTML page, one 0.9 MB script, one 22 MB data file. It opens from disk without a network | `scripts/build_site.py`, `dist/` |
| Assistant server | A local server that only parses sentences. Keys stay on the server; there is an append-only audit log | `scripts/serve_local.py`, `src/evinfra/assistant/providers.py` |

### 2.2 Capability inventory by product area

Resolution terms used below:
- **point:** a listed site, settlement or premise;
- **cell:** a 1 km urban grid cell, or a 2 km population cell;
- **unit:** one of 29 district units. These are Census 2011 districts grouped where the RTO crosswalk forces it (Ballari + Vijayanagar, Kolar + Chikkaballapura);
- **corridor:** 1 km road samples on 213 named NH/SH corridors.

| # | Area | What the user can do | Main parameters | Calculation | Data | Resolution | Output | Status | Reusable by another institution unchanged? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Charging supply | See listed public sites graded A/B/C by evidence; include or exclude grades; edit supply as a scenario (remove, upgrade) | `supply.include`, `supply.paramSet`, `supply.kwLevel`, `supply.editsOn/edits` | BEE + OCM + OSM matched within 100 m (validated: best F1 at 100 m); per-row rated kW if within the connector range, otherwise class kW | S15/S18/S19 BEE, S13 OCM, S10/S11 OSM, S48 | point | 6,384 graded sites (README run of 4 Dec 2026); lifecycle per site | **L**: listed ≠ operational; BEE ratings have no stated unit; no site has operating status | Yes, as an evidence-graded inventory method. The data are Karnataka-only |
| 2 | Registrations and demand | Forecast BEV registrations; choose quantile, horizon, segments, demand factors, fleet basis, retirement and adoption scaling | `demand.*` (15 parameters) | Rolling-origin backtest of 6 models (M0–M5), selected by MASE; P10/P50/P90; energy demand D = N·d·e·p | S24/S26/S29/S35 VAHAN; S38 CSTEP survey; S39 MHI certified kWh; S40 ICCT | statewide and unit (RTO grouped by the official crosswalk) | Forecast, segment demand in kWh/day per unit | **L**: intervals under-cover; km/day and public share are assumptions outside Bengaluru; no deregistrations | The method is yes. The factors are Karnataka/Bengaluru-specific |
| 3 | Capacity and standards | Set the service standard, vehicle power, hours, viability and connector compatibility; compare demand with practical capacity | `cap.*` (10), `tech.carKw` | Layered capacity: nameplate N, operational O, practical Q (Erlang-C occupancy at the busy-hour wait limit), throughput T, implied utilisation | S38 peak factors; S48; KERC/BESCOM diagnostic | unit and site class | Bands per unit; extra guns ("not a build count") | **L**: no queue, session or energy data; the service standard is an assumption | Yes. It is the most technically transferable model |
| 4 | Access and gaps | Corridor spacing gaps, urban 1 km grid gaps, settlement access, redundancy and single points of failure | `norm.*`, `access.*` | Corridor chainage against the spacing norm; urban cells without a site; road-equivalent distance (detour 1.32, calibrated on a routed sample) | S21/S23 OSM roads and settlements; S37 WorldPop; S56 | corridor / cell / point | Gap layers; people beyond access | **W**, with one exception: the 50 km intercity norm is a secondary-report value found in no official document | Yes, if the target state has OSM coverage |
| 5 | Region states and timing | Classify units by pressure, capacity shortfall and trend; set lead time and grid delay | `states.*` (6), `delivery.*` | Thresholds (provisional design choices); shortage and decision dates; KERC SoP connection deadlines | S62–S66 | unit | Region state, shortage date, latest decision date | **L**: thresholds are not standards; deadlines are legal maxima, not observed times | Method yes. Deadlines are state-specific |
| 6 | Siting and feasibility | Choose premise types; include unconfirmed access; lock or exclude candidates; record officer access overrides; screen by grid and land | `plan.kinds`, `plan.unconfirmed`, `plan.accessOverrides`, `plan.locks`, `grid.*`, `land.screen` | Candidates from OSM premises and K-GIS (100 m exclusion); eligibility (eligible / unconfirmed / excluded); substation distance; BESCOM transformer screen | S23, S67, S68, S71, S72 | point | Candidate pool with eligibility reasons | **L**: no parcel legal status (E2 blocked); commercial premises are never "available" | Partly. Eligibility rules are generic; the land and grid layers are Karnataka/BESCOM-only |
| 7 | Grid context | Choose the substation layer (OSM, KPTCL existing, KPTCL with proposed); set maximum distance; mark ESCOM-reported constrained units | `grid.basis`, `grid.maxSubKm`, `grid.dtScreen`, `grid.constrained` | Distance screens; upstream cost from the ESCOM SR 2025-26 deposit estimate | S59 KPTCL, S60 SR, S68 transformers (BESCOM only) | point | Grid risk, upstream cost | **L**: no spare capacity or loading; ESCOMs other than BESCOM lack transformer data | Needs DISCOM data per state |
| 8 | Finance and funding | Set GST, upstream cost, other funding and the untagged fuel category; see the PM E-DRIVE category split, public versus operator share and operator economics | `cost.*` (5), `plan.catACap`, `plan.budget*`, `plan.verify*`, `plan.redundancyShare` | BEE Oct 2025 EVSE benchmark; S34 Table 2 shares (A 100/100, B 80/70, C 80/0); KERC LT-6(c)/HT tariff for opex | S34, S52 (BESCOM configurations), S47, S60 | site, aggregated to unit, ESCOM and town | Financial plan with seven reconciliations against engine totals | **L**: installation, civil works, land and contingency not costed; ₹50 crore is a reference, not money | Yes for any PM E-DRIVE nodal agency, after the state tariff is swapped |
| 9 | Portfolio planning | Budgeted, site-target or coverage-goal plans; efficiency, balanced or equity priority; district floor and caps; corridor-only, town-only or area-only scope; upgrade or build | `plan.*` (≈25) | Lazy greedy gain per cost with a guarantee of ≥ ½(1−1/e)·OPT; 5 baselines; 11-variant sensitivity | All of the above | point, aggregated to unit | Planned sites with role, category, cost and reason | **L**: pre-registered holdout backtest **fails** (1.46 against 1.5) | Yes. This is the core reusable service |
| 10 | Scenario comparison | Compare up to 3 engines side by side; adopt settings; save snapshots (browser storage) | — | One engine per view; `diffOutputs`, `kpis` | engine | as above | Side-by-side KPIs and differences | **W** | Yes, but saved plans live only in one browser (`localStorage`) |
| 11 | Decision documentation | Robust sites under five profiles; what would change the answer; packets per agency; review an uploaded site list; prediction archive | — | Reruns only (`decision-support.js`) | engine, `outputs/archive/prediction_archive.json` | site / unit | Printable HTML note; CSV packets; list review | **W** | Yes. This is the strongest institutional feature |
| 12 | Intelligence Lookup | 6 geography types × 10 categories, 87 metrics, on a read-only baseline run | geography, category, metric | Reads the baseline run plus packed layers | S18/S19, S23, S72, S09, S68 | unit / town / KIADB estate / ESCOM / corridor / drawn circle | Number, table, chart, choropleth | **41 W, 34 L, 2 F (easy), 10 unavailable** (`LOOKUP_DATA_INTEGRATION_GAPS.md`) | Yes as a pattern. Its metric list is a ready-made stakeholder question bank |
| 13 | AI assistant | Type a request ("plan 200 sites on NH-48 Bengaluru–Tumakuru"); see the proposed settings; confirm; the engine runs | providers: built-in rule reader, Gemini, Groq | Proposal → `validateChanges` → officer confirms → engine. The model never calculates; its text never reaches results | `simple-view.js` mapping; server audit log | — | Settings proposal | **L**: Gemini tried live on 10 requests (13 Dec 2026); Groq never; browser QA runs with `--no-assistant` | Yes. The pattern (LLM proposes, deterministic engine decides) is the one to keep |
| 14 | National context | State table: BEE rows per 1,000 BEV for 36 states, with anomaly flag | — | S16 × S24 | S16 BEE all-India, S24 | state | `national_indicators.json` | **L**: rows are charger entries, not stations | It is the seed of a cross-state view |
| 15 | Provenance and validation | Every output carries input hashes and the config hash; forbidden fields refused; documentation numbers drift-gated | — | `common.py`, `ingest.py`, `test_doc_numbers` | all | — | `run_manifest.json`, `checksums_sha256.txt`, `data_audit.json` | **W** | Yes, and rare |
| 16 | Delivery | Self-contained `dist/` (opens offline); S70 guard keeps non-commercial outlines out | — | `build_site.py` | all `outputs/` files referenced | — | One page, one database file | **W** | Yes for demonstrations; not for multi-user institutional use |

### 2.3 What is UI-visible but not fully functional

- **Parameters marked as having no independent map representation** (`*` in the workspace). They change numbers, not the map.
- **"Blocked" register entries shown as unavailable**: A2, A5, A14, A15, B8, B14, C10, E2, F8, G2–G4, H5, H7. They are correctly never simulated. They are also the list of what institutional partners would unblock (section 12).
- **Retired controls still present.** `cap.model` "observed_utilisation" and `cap.utilisation` are kept for comparison and labelled "retired".
- **Lookup's ten unavailable metrics.** Six of them are financial records (J2, J3, J6, J8, J9) or land use (G1.1). They show a sentence and no number. That is correct behaviour, but a stakeholder may read the empty slot as a missing feature.

### 2.4 Scattered capabilities that should become platform services

| Service | Where it lives today | Why it should be one service |
|---|---|---|
| **Scenario run** (`params → out`) | `createEngine().run` in the browser; `pipeline.py` in Python | Every workspace, the assistant, Compare, Decision file and Lookup already call it. Making it a headless service lets research, API and batch users call the same engine |
| **Evidence-graded supply** | `supply.py` and the `supply` node | Industry, ICAT and research all need "what is listed, and how sure are we", without planning |
| **Gap and access measurement** | `gaps.py` and the gap nodes, Lookup D/E | Equity research and policy review need it without a budget |
| **Costing under scheme rules** | `costing.py`, `costs` node, `finance-summary.js`, `operator-economics.js` | Four places compute or aggregate money. One scheme-rule service per state and scheme is the scalable form |
| **Source and licence registry** | `source_register.csv`, `file_manifest.csv`, the `build_site.py` S70 guard, module labels | Licence-aware export filtering needs one machine-readable truth |
| **Parameter registry** | `buildParams` (JS), `configs/prediction_engine.json` (basis, source, range), `PARAMETER_REGISTER.md` | Three representations of one thing. A state profile needs one |
| **Decision record** | `decision-file.js`, the assistant `audit_log.jsonl`, the prediction archive | Together they form an audit trail. Institutions need it server-side and attributable |

---

## 3. Existing architecture and technical strengths

Only strengths that the code supports are listed.

1. **Deterministic, reproducible engine.**
   - Outputs contain no timestamps, and every random draw has a fixed seed.
   - `--check` rebuilds in memory and compares bytes.
   - Browser and Python agree on 156 of 156 checks (`outputs/dynamic/parity_report.json`, cold run about 1.1 s).
   - This is the property institutions need most: two agencies with the same inputs get the same plan.
2. **Every parameter carries its evidence basis.** Each config value has a `basis` (clause, observed, cited_unverified, assumption, planner_input), a source and, where uncertain, a low/base/high range. Previous values stay selectable (`paramSet`, `fleetBasis`, `capacity_model`), so a reviewer can see what changed and why.
3. **Missing stays missing.**
   - Forbidden output fields are refused (`operational_status_confirmed`, `uptime`, `utilisation_observed`, `is_operational`).
   - Unpublished RTO-months stay blank. S28's zero-filled values are never used.

   Industry and research users can trust the absence of a number as much as a number.
4. **A real optimiser with honest validation.**
   - Budgeted greedy with a stated approximation guarantee, five baselines, sensitivity runs and a pre-registered holdout.
   - The holdout **fails**, and the README says so.
   - A pre-registered failure, published, is stronger evidence of method integrity than an unreported success.
5. **Policy rules encoded as data.** The following are configuration, not code:
   - PM E-DRIVE category shares and the Category A cap;
   - BESCOM's 12 official site configurations;
   - KERC tariffs and connection deadlines;
   - MoP spacing and grid norms.

   This is what makes a multi-state version possible without forking.
6. **The officer workflow, not just analysis.**
   - Eligibility rules with access and permission records.
   - Candidate locks with reasons.
   - Packets per agency.
   - A review of an externally supplied site list.
   - "What would change the answer."
7. **A safe AI integration pattern.** The language model only proposes settings. `validateChanges` checks them, the officer confirms, and the deterministic engine runs. Provider text never reaches results. Keys live only on the server. This pattern carries over to every stakeholder workspace.
8. **Offline, single-file delivery.** `dist/` runs from `file://` with no network. Both maps draw a built-in OpenStreetMap road map, so the site makes no external request. That suits government demonstration settings with restricted networks.

**Limits found in the same audit** (detail in section 14):
- no server-side state;
- no authentication or roles;
- Karnataka facts spread across code (about 76 Karnataka/ESCOM/KERC/KPTCL references in `configs/prediction_engine.json`, 48 in `engine-core.js`, 39 in `scenario-workspace.js`, 31 in `planner.py`);
- a 22 MB data file shipped to every browser;
- documentation drift: `ARCHITECTURE.md` still names `src/modules/prediction-engine.js`, which no longer exists;
- three processed datasets (S68, S69, S71) that the engine reads but the source register omits.

---

## 4. Stakeholder analysis: policymakers

### 4.1 Who, and what their job actually requires

| Institution | Documented responsibility relevant to us | What they must produce | What our platform already gives them |
|---|---|---|---|
| **State nodal agency** (Karnataka: BESCOM) | Proposes PM E-DRIVE charging stations, files proposals, claims tranches and ensures uptime under MHI's operational guidelines (26 Sep 2025) | Online proposals with a per-site **Annexure C** (state, city, location, lat/lon, connectors and chargers by vehicle type, DISCOM load, upstream and EVSE cost, subsidy by category A/B/C); utilisation certificates; operational data shared with MHI's National Unified Hub [PMED] | Planned sites with category, configuration, costs and subsidy split; `proposal_export.csv` already carries most Annexure C fields (W/L) |
| **Transport department** | Registrations (VAHAN), RTO network, state EV policy delivery | Policy review, district targets | Registrations by unit, forecasts, region states (L) |
| **Energy department / ESCOMs / KERC** | Connections, tariffs, grid capacity; KERC SoP deadlines | Connection planning, tariff orders | Grid screens, upstream cost estimate, deadline encoding (L; BESCOM-only transformer data) |
| **Urban local bodies / district administration** | Land, parking, permissions | Site permissions | Town-scoped plans (`plan.town`), eligibility and permission records (W) |
| **MHI / MoP / BEE (national)** | Scheme design (PM E-DRIVE: Rs 2,000 crore; 22,100 fast chargers for e-4W, 1,800 for e-buses, 48,400 for e-2W/3W [PIB-PMED]); charging guidelines (MoP, 17 Sep 2024); national charger database (BEE EV Yatra) | Allocation across states; monitoring | National state table (L); nothing yet at a multi-state planning level |
| **Other state governments** | Same nodal role under PM E-DRIVE | Same Annexure C proposals | Nothing until a state profile exists (F) |

### 4.2 Needs we can meet and needs we cannot

- **Can meet with modest work:**
  - Annexure C-ready proposal files;
  - district allocation under a budget;
  - equity versus efficiency trade-off shown explicitly;
  - coverage against the MoP norms;
  - a reproducible decision file per plan.
- **Cannot meet without partners:**
  - delivery monitoring: commissioned, energised, uptime;
  - utilisation-based review;
  - grid spare capacity.

  These need the Unified Hub, ESCOM data or programme records (register C10, G2–G4).
- **Multi-state.** A national ministry wants comparable indicators across states, not 36 copies of a Karnataka planner. NITI's India Electric Mobility Index 2025 already scores 36 states and UTs, with 30% weight on charging infrastructure readiness. Press coverage reports Karnataka first on that pillar [IEMI] (secondary; verify against the PDF). Our contribution at national level is **method and auditability**, not another index.

---

## 5. Stakeholder analysis: ICAT

### 5.1 What ICAT documents about itself

- **Legal role.** ICAT is a CMVR-notified independent **type-approval and homologation agency** (MoRTH GSR 276(E), 10 April 2007). It was developed under NATRiP [ICAT-CERT].
- **Services.** Its service pages list certification, testing and validation, powertrain development, calibration, R&D, consultancy and training, including training on EV regulations [ICAT-SERV].
- **Electrical & Electronics Laboratory brochure** [ICAT-EEL]:
  - battery testing: cell and battery cyclers, battery emulators, thermal propagation, crush, nail penetration, fire and immersion tests;
  - standards listed: AIS-038, AIS-156, IS 16893, IEC 62133 and others;
  - **EVSE testing against IS 17017**, with environmental, IP, dielectric and connector probe checks;
  - "EVSE charger testing up to 180 kW conducted at ICAT", partly in-house and partly with an outside agency.
- **Academic links.** ICAT has an MoU with NorthCap University (2022) for courses and research in EVs [ICAT-NCU].
- **Not found on its public pages:** OCPP/OCPI interoperability testing, field charger-reliability programmes, and any public data service. ARAI, not ICAT, publicly reports work towards Open Charge Alliance certification as a charger test lab [ARAI-OCA].

### 5.2 Where our platform complements ICAT, and where it does not

ICAT works at the **vehicle and equipment level**: does this charger or battery meet the standard? Our platform works at the **network level**: where are chargers, what do they serve, and what is missing? The overlap is narrow but real.

| Potential capability | What ICAT would bring | What we bring | Data we hold today | Status |
|---|---|---|---|---|
| **Charger–vehicle compatibility intelligence**: which listed sites can serve which vehicle segments, by connector standard and power | Standard interpretations; test evidence on connector behaviour | Per-row BEE charger standard (S18 `charger_type`); connector-range validation (S48); segment demand; vehicle power assumptions (S38 Table 6); certified kWh/km (S39) | Yes, partly | **L → W** with a registry (section 15, item 5) |
| **Technical specification and standards registry**: which standard applies to which charger class (IS 17017 parts, Bharat AC/DC-001, LEVDC/LECCS, CCS2) | Authoritative mapping | A machine-readable form wired to the engine (`cap.compat`, `CLASS_KW`) | Partly (S33 MoP guidelines, S34 PM E-DRIVE Table 1) | **P** |
| **Performance evidence in planning**: real charging curves and power derating by temperature, instead of assumed vehicle power | Lab test data (aggregated, de-identified by make) | The capacity model already takes vehicle power `p` and the peak factor `k` as parameters | No | **I** |
| **Field reliability and validation**: what share of listed chargers work, and why they fail | Test methods; possibly test campaigns | Stratified field-verification design (`PRODUCT_ROADMAP.md` A5); verification budget in the planner (`plan.verifyShare`) | No | **I** |
| **Geography of testing and certification capacity** | Lab locations, capacity | Mapping | No | F, low value |

### 5.3 Recommendation for ICAT

**Do not offer ICAT the officer planning workspace.** Offer a **technical evidence module** that sits on the shared engine. It would contain:
- the compatibility registry;
- the capacity model with its technical parameters exposed (power, service standard, peak factor);
- a sensitivity view: "how many extra guns per unit if vehicle power is X instead of Y".

**What makes the collaboration credible is a defined data exchange, not a user account.** ICAT supplies aggregated technical parameters with stated test conditions. The platform shows how those parameters change network-level requirements. The exchange is one-way and contains no commercial or make-level data unless ICAT chooses to publish it.

Everything in this section beyond the compatibility registry is **I (needs an institutional partner)**. No ICAT relationship exists today.

---

## 6. Stakeholder analysis: industry

| Actor | What they would use | What we hold | Commercial-sensitivity boundary |
|---|---|---|---|
| **Charge point operators** | Gap layers (corridor, urban, access); unit demand and practical capacity; competitive distribution of listed sites by operator | Gap layers (W); BEE operator names per site (Lookup A2, L) | Show **listed public data only**. Never show operator revenue, utilisation or tariffs unless the operator publishes them |
| **EV makers** | Adoption by segment and unit; charging-access gaps for their customers' segments | VAHAN by class and unit; S29 maker × month exists in raw data but is not used in the interface | Maker-level registration shares are published by VAHAN. Aggregate only; no vehicle-level records |
| **Charging equipment makers** | Requirement by charger class and power level; configuration mix | Requirement ranges, configurations (L) | None |
| **Battery makers** | Segment fleet growth | Forecast by segment (L) | None |
| **Fleet operators** (e-autos, cabs, buses) | Depot versus public charging needs; corridor gaps | Buses and goods vehicles are excluded as depot-charged; S61 BMTC depots held | Fleet routes are private. Only aggregated agency-reported additions (`demand.fleetAdditions`) |
| **DISCOMs** | Where load will arrive; upstream cost | Planned site load and upstream estimate (L) | Feeder loading is DISCOM-confidential; it stays with them |
| **Investors and developers** | Opportunity zones; scheme cost split; operator economics | Category split, operator share, illustrative economics (L, labelled not bankable) | Never present a bankable return |

**Recommendation.** An **industry opportunity view** is a reuse, not a product. It is a filtered, read-only rendering of the gap layers, demand per unit, listed supply by grade, and the scheme cost split. Its value depends on publishing only redistributable layers (section 14.6). Pipeline visibility (who is building where) needs either the PM E-DRIVE portal data or CPO disclosures. That is **I**.

Do not build a "competitor intelligence" tool on top of operator names. BEE operator names are listed data, but ranking operators invites disputes we cannot adjudicate without status data.

---

## 7. Stakeholder analysis: researchers

The prototype is already closer to a research environment than to a dashboard:
- a pre-registered backtest with a hash receipt;
- a 13-origin rolling forecast backtest;
- a forecast horizon validation;
- an interval study (empirical against conformal);
- 14 method and parity studies (`*_study.py`);
- a prediction archive (H5/H7) for future checks against actual outcomes.

| Research need | Present | Gap |
|---|---|---|
| Documented, versioned datasets | Register, manifests, hashes, data dictionary | No public release; licences unchecked for several sources |
| Reproducible scenarios | Deterministic engine; saved plans in the browser | No portable scenario file with config and bundle hashes; no headless run from a file |
| Method disclosure | `MODEL_AND_METHODOLOGY.md`, the evidence reports, the parameter register | Scattered across about 60 Markdown files; no single citable methods note |
| Sensitivity | 11-variant planner sensitivity, tornado, 81-run capacity grid, three weightings | Not exposed as a general "sweep any parameter" service |
| Validation against reality | Pre-registered holdout (fails); forecast backtest; archive | The first true out-of-sample forecast check is after 2026-09 actuals |
| Access | Offline `dist/` | No API; no documented data schema for outside users |

**Recommendation.** A **research release**, made of three things:
1. **A versioned data package.** It holds only redistributable layers: OSM-derived (ODbL), WorldPop (CC BY 4.0), India Data Portal VAHAN derivatives (ODC-BY) and engine outputs. Each carries its licence and hash.
2. **Scenario files plus a headless runner.** Any published figure becomes a file that reruns to the same bytes.
3. **The prediction archive as a public forecast register.** Outcomes are scored as actuals arrive.

This turns the failed backtest and the under-covering intervals into a research asset: an open, falsifiable benchmark. Methodology collaborations (Indian institutes, CSTEP, whose survey S38 already drives the demand factors) are **I**, but the release itself is **W-able** with our own effort.

---

## 8. External platform and institutional benchmarking

| Platform | Owner | What it provides | Users | Access and integration | Better than us at | Gap we can fill |
|---|---|---|---|---|---|---|
| **EV Yatra** | BEE | National online database where CPOs register public chargers free; app with location, charger type, slots, tariff; launched 14 Dec 2022 [BEE-EVY] | Drivers, CPOs | Public app and portal; CPO self-registration | National coverage, CPO-maintained listing | No planning, no gaps, no evidence grading. Our S15 is its published list |
| **PM E-DRIVE portal and planned "National Unified Hub"** | MHI; BHEL as Project Implementation Agency | Single window for nodal-agency proposals and tranche claims. The guidelines direct BHEL to develop a "National Unified Hub and national level mobile app … charger discovery, real-time status updates, slot booking … digital payments", and require nodal agencies to share operational data with it [PMED] | Nodal agencies, MHI | Mandated reporting | Will hold the status and uptime data we lack | Proposal preparation: *where* and *why*, before the portal's *what* and *how much* |
| **e-AMRIT** | NITI Aayog | Awareness portal; charger locator by PIN code; charging cost calculator [EAMRIT] | Public | Public web | Public reach | Not a planning tool |
| **EV charging handbook** | NITI, MoP, DST, BEE, WRI India (2021) | Step-by-step planning method for municipal corporations and DISCOMs [HANDBOOK] | ULBs, DISCOMs | PDF | Institutional method guidance | We implement much of that method as a running engine |
| **India Electric Mobility Index 2025** | NITI Aayog | 36 states/UTs; transport electrification 50%, charging readiness 30%, research and innovation 20% [IEMI] | Policymakers | PDF | National comparability | A state-internal, district-level view the index cannot give |
| **CEEW-CEF Electric Mobility Dashboard** | CEEW | EV volumes at national, state and RTO level, updated fortnightly; charging-station views [CEEW] | Researchers, media | Public web | RTO-level registrations for all states, maintained | No siting, no evidence grading, no budget |
| **Clean Mobility Shift** | Climate Trends | Near-real-time VAHAN EV sales dashboard [CT] | Media, researchers | Public web | Timeliness | Same as CEEW |
| **UEI (Beckn-based)** | Industry alliance (April 2024) | Open network for charger discovery and transactions across CPO apps [UEI] | CPOs, apps | Open protocol | Live interoperability | Possible future source of availability data. Not a planning tool |
| **AFDC Station Locator + API; EVI-Pro Lite** | US DOE / NREL | Station API (all, nearest, by ID; key required); networks feed daily via OCPI; EVI-Pro charging-demand model as an API [AFDC] | Public, planners | Open API | Data API and demand-model API with documentation | Shows the target pattern: a public data API plus a separate model API |
| **AFIR data rules** | European Union | Charge point operators must publish static and dynamic data (status, availability, price) free through National Access Points; DATEX II format from 14 Apr 2026; common EU access point by 31 Dec 2026 [AFIR] | All | Regulation | Mandated status data | A model for what an Indian status-data mandate could require. Our intake schema should be compatible |
| **StandortTOOL** | Germany, Nationale Leitstelle Ladeinfrastruktur | Data-based charging-demand planning to 2030 for municipalities, with nationwide demand maps; free [NLL] | Municipalities, federal ministry | Free web tool | Institutional ownership, national reach, municipal adoption | Closest analogue to our product. It shows the national-centre-plus-municipal-users model works |
| **LEVI fund statistics and allocation method** | UK DfT / OZEV | Published allocation method weighting off-street parking, deprivation and rurality; quarterly charger statistics [LEVI] | Local authorities | Open statistics | Transparent formula-based allocation | Our district floor, caps and equity weight could produce such a formula-based allocation for a state budget |
| **IEA Global EV Data Explorer** | IEA | Country-level EV stock, sales and charging points [IEA] | Researchers | Public | International comparability | Not sub-national |

**Our interpretation.**
1. The **planning layer is the empty space in India.** Discovery (EV Yatra, e-AMRIT, the Unified Hub), registration tracking (CEEW, Climate Trends) and scheme administration (the PM E-DRIVE portal) all exist. A deterministic, auditable "where and why" engine feeding the proposal stage does not.
2. The **status-data layer is about to be filled by MHI**, not by us. Our job is to be ready to consume it (an OCPI-compatible intake), not to compete with it.
3. The **German StandortTOOL** is evidence that a national centre can run one planning tool for many municipalities. That is the long-term model (section 12, Stage 4).

---

## 9. Shared platform capabilities

| Layer | Capability | Classification | Existing reuse | Main new data |
|---|---|---|---|---|
| **A. Common intelligence** | Registrations and adoption (unit level) | Shared foundation | S24/S26/S29/S35 builders, forecast | Per-state VAHAN extracts, RTO crosswalks |
| | Charging inventory, evidence-graded | Shared foundation | `supply.py`, S48 matching | BEE all-India (S16 already held, unfiltered) |
| | Boundaries and geography | Shared foundation | Census 2011 polygons, LGD codes (S06 national), OSM | Per-state current districts, ULBs |
| | Demand estimation | Shared foundation | D = N·d·e·p, S46 | Per-state km/day, public share (surveys) |
| | Access and gaps | Shared foundation | `gaps.py` | OSM per state (available) |
| | Urban, transport, economic context | Shared foundation (thin) | Lookup layers | Per-state equivalents of K-GIS |
| | Grid context | Shared foundation, partner-fed | Substation screens | DISCOM and STU data (I) |
| | Financial and scheme rules | Shared foundation | `costing.py`, PM E-DRIVE shares | State tariffs, state subsidies |
| | Provenance and licence registry | Shared foundation | Register, manifests, hashes | Completion (S68, S69, S71) |
| **B. Planning and decision engine** | Scenario, requirements, siting, budget, comparison, decision file | Shared foundation (one engine) | `engine-core.js`, `pipeline.py`, parity | State profiles |
| **C. Technical and research** | Compatibility registry; standards registry | Shared foundation (data), ICAT-facing view | `cap.compat`, S18 charger types | Standards mapping (P), ICAT test parameters (I) |
| | Validation and backtests; prediction archive | Shared foundation | studies, archive | Actuals as they arrive |
| | Research release, scenario files, headless runner | Workspace and integration | engine | None |
| **D. Industry intelligence** | Opportunity view (read-only gaps, demand, supply) | Separate front door on shared data | gap and supply outputs | None |
| | Pipeline visibility | External integration | — | PM E-DRIVE / CPO data (I) |
| **E. Policy and governance** | Multi-state comparison | Future module | `national.py` | State profiles |
| | Delivery monitoring | External integration | lifecycle, verification design | Unified Hub, ESCOM, programme records (I) |
| | Institutional reporting (Annexure C, decision file) | Shared foundation | `proposal_export.csv`, decision file | None |

**Out of scope** (see also section 15.5):
- a consumer charger-finder app;
- real-time availability display (EV Yatra and the Unified Hub do this);
- vehicle-level or owner-level data;
- operator revenue analytics;
- homologation or test management.

---

## 10. Stakeholder-specific workspaces and modules

All front doors are views on the same engine and data layer. None owns a calculation.

| Front door | Primary users | Contents | Write rights | New code needed |
|---|---|---|---|---|
| **Planning workspace** (exists) | Nodal agency, transport, energy, ULBs | Full five-phase workspace, Financial plan, Decision file, assistant | Plans, locks, access records | Server-side plan storage and roles (Stage 2) |
| **Technical evidence module** | ICAT, standards bodies, equipment makers | Compatibility registry, capacity model with technical parameters, sensitivity | Parameter proposals only (reviewed) | Registry view; sensitivity sweep |
| **Industry opportunity view** | CPOs, makers, investors | Read-only gaps, unit demand, graded listed supply, scheme splits | None | Filtered read-only view; licence filter |
| **Research release** | Academics, think tanks | Data package, scenario files, headless runner, forecast register | Scenario files (their own copies) | Packaging, CLI, docs |
| **Cross-state view** (later) | MHI, MoP, BEE, NITI | State profiles side by side; method-consistent indicators | None | Requires 2 or more state profiles |

---

## 11. Proposed scalable product architecture

```mermaid
flowchart TB
  subgraph SRC["Sources (per state, licence-tagged)"]
    V[VAHAN / India Data Portal]
    B[BEE national list]
    O[OSM / OCM]
    G[Boundaries: LGD, Census, ULB]
    D[DISCOM / STU grid data]
    P[Scheme and tariff documents]
    X[Partner feeds: Unified Hub, ESCOM, ICAT parameters]
  end
  subgraph REG["Registry layer (exists, to be completed)"]
    SR[Source and licence registry]
    PR[Parameter registry with basis and ranges]
    SP[State profile: geography, RTO crosswalk, ESCOMs, rules]
    CR[Capability registry: status + linked checks]
  end
  subgraph ENG["One engine (exists)"]
    PY[Python pipeline: builders, studies, bundle]
    JS[Browser engine: cached graph]
    PY <-->|parity 156/156| JS
  end
  subgraph SVC["Platform services (to extract)"]
    S1[Scenario run: params -> out + hashes]
    S2[Evidence-graded supply]
    S3[Gap and access]
    S4[Scheme costing]
    S5[Decision record]
    S6[Licence-aware export]
  end
  subgraph DOORS["Front doors (views, no calculations)"]
    W1[Planning workspace]
    W2[Technical evidence module]
    W3[Industry opportunity view]
    W4[Research release + CLI]
    W5[Cross-state view]
    W6[Capability maturity map]
  end
  SRC --> REG --> ENG --> SVC --> DOORS
  X -. needs a partner .-> REG
  CR --> W6
  SR --> S6
```

**Design rules:**
1. **One engine.** New stakeholders get views, never forks. Parity tests stay the gate.
2. **State is data.** Every Karnataka fact moves into a state profile; code reads the profile.
3. **Licence travels with the data.** An export or view can include a layer only if its registry entry allows that audience.
4. **Status is evidence.** A capability's maturity label comes from the registry, and the registry links each label to a check.
5. **Partner feeds come in through schemas we define now.** They stay empty until an agreement exists.

---

## 12. Multi-stage scalability roadmap

Stages are ordered by **capability maturity and dependency**, not calendar. Each stage starts when its entry condition is met.

```mermaid
flowchart LR
  S1["Stage 1<br/>Strengthen Karnataka<br/>(own effort)"] -->|entry: registry complete,<br/>state profile extracted,<br/>scenario files| S2["Stage 2<br/>Institutional adoption<br/>(agreements)"]
  S2 -->|entry: one agency using it,<br/>one data-sharing agreement,<br/>server deployment| S3["Stage 3<br/>Multi-state<br/>(2nd state profile)"]
  S3 -->|entry: 3+ states on one engine,<br/>national data feeds,<br/>institutional host| S4["Stage 4<br/>National intelligence<br/>(host institution)"]
  classDef own fill:#e8f5e9,stroke:#2e7d32;
  classDef partner fill:#fff8e1,stroke:#f9a825,stroke-dasharray: 5 5;
  class S1 own; class S2,S3,S4 partner;
```

### Stage 1: Strengthen the current Karnataka platform (feasible with our own effort)

| Item | Build | Reuse | New data | Architecture change | Risk | Value |
|---|---|---|---|---|---|---|
| Registry completion | Add S68, S69, S71 to the source register; add a licence class (redistributable / attribution / restricted / unknown) per source | Register, manifests | None | One column | None | Unblocks licence-aware exports |
| State profile extraction | Move Karnataka constants (ESCOMs, KERC, KPTCL, crosswalk, BESCOM configurations, K-GIS kinds) into one profile file; behaviour unchanged (byte-identical outputs as the test) | `prediction_engine.json`, `--check`, parity | None | Profile loader in Python and JS | Medium: wide refactor; protected by byte checks | Precondition for every later stage |
| Scenario files | Export or import a plan as JSON (params, config hash, bundle hash, engine version); headless rerun in Node | `engine-core.js`, saved plans, `diffOutputs` | None | CLI wrapper | Low | Reproducibility for institutions and research |
| Annexure C alignment | Map `proposal_export.csv` columns to the Annexure C field order; label modelled versus required fields | `proposal_export.csv`, costing | Annexure C text (held in the PM E-DRIVE guidelines) | None | Low | Direct value for the nodal agency |
| Compatibility registry | Charger standard × vehicle segment × power table, from S18, S33, S34, S38, S39; wired to `cap.compat` | S48 range validation | None | Small | Low | The ICAT bridge |
| Status intake schema | OCPI-Locations-like schema for status and verification records (E1–E4 evidence levels from `PRODUCT_ROADMAP.md` A5); empty | Lifecycle model, verification budget | None until a partner | Schema only | Low | Ready for the Unified Hub or ESCOM data |
| Documentation hygiene | Fix `ARCHITECTURE.md` drift; one citable methods note | Existing docs; `test_doc_numbers` | None | None | None | Credibility |
| Validation honesty in the interface | Show the holdout FAIL and interval coverage next to the plan and the forecast | Existing outputs | None | None | Low | Credibility |

**Exit condition:** the registry is complete; a Karnataka state profile reproduces today's outputs byte for byte; any plan can be exported, rerun headless and matched.

### Stage 2: Institutional adoption (needs agreements)

| Item | Build | Partner | Data or agreement | Risk |
|---|---|---|---|---|
| Server deployment for one agency | Small server around the existing static build: login, roles (viewer, planner, approver), server-side plans and decision records, audit log | State nodal agency (BESCOM) or the Transport Department | Hosting inside the government network (NIC/state data centre) or an approved cloud; security audit | Procurement time; CERT-In and state IT security requirements |
| Status and verification feed | Fill the intake schema | MHI (Unified Hub), CPOs, ESCOMs | Data-sharing agreement; the PM E-DRIVE guidelines already oblige nodal agencies to share operational data with the Unified Hub [PMED] | Agreement may not cover third-party reuse |
| ESCOM grid data | Feeder or transformer spare capacity, as a screen only | BESCOM, MESCOM, HESCOM, GESCOM, CESC | Confidential; aggregate to a screen | DISCOM confidentiality |
| ICAT technical exchange | Technical evidence module fed by aggregated test parameters | ICAT | MoU on a parameter exchange; no make-level data unless published | No ICAT engagement exists today |
| Research partnership | Research release reviewed by an institute; joint validation once 2026-09+ actuals arrive | An academic institution or a think tank such as CSTEP | Data-use terms for non-redistributable sources | Licence limits |
| Industry read-only view | Opportunity view on redistributable layers | CPO associations (optional) | None for public layers | Expectation of bankable figures |

### Stage 3: Multi-state expansion (needs a second state)

**What a state needs to supply** (the profile):
- current districts with LGD codes;
- an RTO-to-district crosswalk from an official source (for Karnataka this was rebuilt from the Transport Department annual report);
- DISCOM areas;
- tariff orders and SoP deadlines;
- state subsidy rules;
- K-GIS equivalents where they exist;
- the state's nodal agency.

**What is already national:**
- BEE S16 (all states, unfiltered);
- S24 and S27 VAHAN on the India Data Portal (all states);
- LGD S06;
- OSM;
- WorldPop (India);
- the PM E-DRIVE and MoP rules.

**Architecture changes:**
- **tenant = state profile + data permissions**, one engine version;
- a bundle per state (a 22 MB file per state is acceptable for the planning workspace; not for a national view);
- common schemas for supply, demand, units and plans;
- cross-state comparison only on method-consistent indicators.

**Choosing the second state.** Pick one with strong official data (published RTO-district mapping, active nodal agency) and a different profile from Karnataka. Avoid Telangana for now: this repository's rules keep it out of Karnataka tables, and a separate project exists.

**Risk.** Each state's crosswalk and DISCOM data is a separate negotiation. Multi-state is **not** national: three states on one engine is still a multi-tenant deployment.

### Stage 4: National-scale intelligence platform (needs a host institution)

| Opportunity | Depends on |
|---|---|
| Cross-state benchmarking with district resolution | State profiles for most states; a national host (MHI, BEE, NITI or a designated centre, like Germany's Nationale Leitstelle [NLL]) |
| Delivery monitoring against plans | Unified Hub status data; PM E-DRIVE progress data |
| Longitudinal infrastructure dataset | Regular BEE snapshots (we hold one: 26 Oct 2025); Unified Hub history |
| Industry and research APIs | Licence clearance; national host; API governance |
| Advanced validation | Several years of plan-versus-actual data; the prediction archive pattern extended nationally |

**Value:** a national planning centre's tool, with states as users. **Realism:** this is an institutional decision, not an engineering milestone. We can only make it plausible by finishing Stages 1–3 well.

---

## 13. How to represent the roadmap in the current prototype

### 13.1 Options assessed

Scores run from 1 (poor) to 5 (strong). For effort and overpromising risk, 5 means **low**.

| Option | Usefulness | Clarity | Credibility | Visual complexity (5 = simple) | Effort (5 = low) | Government demonstration | Overpromising risk (5 = low) | Total |
|---|---|---|---|---|---|---|---|---|
| A. Dedicated platform roadmap page | 3 | 4 | 2 | 4 | 4 | 3 | 2 | 22 |
| B. Institutional ecosystem diagram | 3 | 3 | 2 | 2 | 3 | 4 | 1 | 18 |
| C. Capability maturity view | 5 | 4 | 5 | 3 | 3 | 4 | 5 | 29 |
| D. Stakeholder use-case view | 4 | 4 | 3 | 3 | 3 | 4 | 3 | 24 |
| **E. Hybrid: C as the spine, D as lenses, a small B as a header** | **5** | **4** | **5** | **3** | **2** | **5** | **5** | **29** |

**Why A and B lose.** A roadmap page or an ecosystem diagram is a picture of intentions. In front of officials, a box labelled "ICAT workspace" reads as a claim, whatever the caption says.

**Why C wins.** C ties every box to the actual product. E adds what C lacks for a demonstration: "what does this mean for *me*?" It keeps credibility because the lenses only filter the same maturity data.

### 13.2 Recommended design: "Platform capability map"

- **Placement.** One entry on the landing page and in the top navigation, **outside the officer's Scenario Workspace**. An officer planning a budget should not meet partnership boxes mid-task. Inside the workspace, use only small "status" marks that link to the map.
- **Spine.** Five horizontal bands, from bottom to top:
  1. Data and provenance;
  2. Engine;
  3. Planning and decision;
  4. Stakeholder front doors;
  5. Multi-state and national.

  Each capability is a tile.
- **Maturity encoding, shape first and colour second** (matching the design system's evidence states):

  | State | Tile style |
  |---|---|
  | Working (W) | Solid tile, check mark |
  | Working, limited (L) | Solid tile, half-filled mark, with the limit in one line |
  | Proposed integration (P) | Outlined tile |
  | Future development (F) | Dotted tile |
  | Needs an institutional partner (I) | Dashed tile with a handshake mark and the partner's name in the form "needs: ICAT" |

- **Lenses** (buttons): Policymaker, ICAT and technical, Industry, Research, Other states. A lens highlights the tiles relevant to that stakeholder and dims the rest. It never adds tiles.
- **Every W or L tile is live.** Clicking opens the real view: the workspace tab, the Lookup metric or the Decision file. A W tile with no view behind it is not allowed.
- **Every tile shows its evidence.** For example: "Parity 156/156 (`outputs/dynamic/parity_report.json`)", or "Backtest FAIL 1.46 < 1.5".
- **Generated, not hand-written.** Tiles come from the capability registry (section 11). The site build fails if a W or L tile has no linked check, or if any tile names a partner as active without a recorded agreement. This is the same pattern as `test_doc_numbers` and the S70 guard.
- **Header strip** (the B element): a five-box diagram (common intelligence, one engine, front doors, partner feeds, other states). Partner feeds and other states are drawn dashed.

### 13.3 Presentation rule, applied

| Must be shown as | Examples |
|---|---|
| **W** | Scenario engine, parity, budgeted planner, decision file, compare, evidence grading, gap layers |
| **L** | Forecast (intervals under-cover), planner (holdout fails), assistant (live model barely exercised), finance (not bankable; installation and land not costed), Lookup (34 limited metrics) |
| **P** | OCPI-compatible status intake, Annexure C export, standards registry |
| **F** | State profile tenancy, research API, cross-state view |
| **I** | ICAT parameter exchange, Unified Hub status feed, ESCOM grid data, field verification programme, national host |

---

## 14. Technical scalability and governance

| Aspect | Today | Strength or limit | Change needed (incremental) |
|---|---|---|---|
| Modularity | Engine (`src/engine`), modules, Python stages separated; views compute nothing (Financial plan only aggregates) | Strength | Keep. Extract services (section 2.4) as functions, not microservices |
| Frontend and engine separation | Engine is pure JS with no DOM; Python mirror | Strength | Add a Node CLI around `createEngine` for headless runs |
| APIs | None; the assistant endpoint only parses sentences | Limit | Scenario-run API (params → out + hashes) behind auth; read-only data API for redistributable layers |
| Ingestion and validation | Builders with manifests, `--check`, missingness audits | Strength | Per-state builder configuration; scheduled refresh for VAHAN and BEE snapshots |
| Common schemas | Implicit in the bundle (`decodeBundle`) | Limit | Publish JSON Schemas for bundle, scenario and plan |
| Multi-state configuration | Karnataka constants in config and code (counts in section 3) | Main limit | State profile (Stage 1) |
| Multi-tenancy and roles | None; `localStorage`; single user | Limit | Server with roles; tenant = state; plans and decision records stored server-side |
| Sensitive data | No personal data held; no operator-confidential data | Strength | Keep vehicle- and owner-level data out entirely. MoRTH's August 2025 data-sharing policy for the National Transport Repository and the DPDP Rules (notified 13 Nov 2025, phased over about 18 months) both apply if that ever changes [MORTH][DPDP] |
| Auditability | Input and output hashes, run manifest, prediction archive, append-only assistant log | Strength | Attribute decision records to users once roles exist |
| Reproducibility and versioning | Byte-identical outputs; git; checksums | Strength | Version the bundle and the engine together; record both in scenario files |
| Deployment and hosting | Static `dist/` (offline); local Python server for the assistant | Fine for demonstrations; not institutional | Government-hosted deployment for Stage 2 |
| Performance | Cold engine run about 1.1 s; 22 MB data file | Fine per state | Bundle per state; lazy-load Lookup layers; a national view needs aggregated tiles, not raw bundles |
| Security and keys | Keys only on the server; hidden files never served; server binds 127.0.0.1 | Strength | Secrets store, TLS, security audit before any network exposure |
| Licensing | See 14.6 | Mixed | Licence class per source; build-time filter per audience |

### 14.6 Licensing and redistribution: what can go where

| Source | Terms (from `configs/source_register.csv`) | Internal government use | Public or research release |
|---|---|---|---|
| OSM-derived (S10, S11, S21–S23, S56, S72) | ODbL 1.0, share-alike on derived databases | Yes | Yes, with attribution; derived databases must stay ODbL |
| WorldPop S37 | CC BY 4.0 | Yes | Yes, with attribution |
| India Data Portal VAHAN (S24, S27) and derivatives (S26, S28, S35) | ODC-BY | Yes | Yes, with attribution |
| BEE list (S15, S16, S18, S19) | BEE copyright policy: reproduction allowed if accurate, not misleading, source acknowledged; not third-party material | Yes | Probably yes with prominent acknowledgement. Confirm in writing before bulk redistribution |
| Open Charge Map (S13) | Not checked; licence varies per record and provider [OCM] | Yes, for analysis | **No bulk release** until checked per record |
| VAHAN dashboard exports (S01, S29) | Terms not checked | Yes | Aggregates only, after a terms check |
| K-GIS (S67; S68 if K-GIS) | Terms not stated | Yes | **No** until KSRSAC confirms |
| S70 Assembly Constituencies | Non-commercial only | Display, private builds | **No**; the build guard already enforces this |
| CSTEP, ICCT, WRI, CEEW reports (S38, S40–S45) | Copyright or CC BY-SA (unverified) | Factors with citation | Cite values; do not redistribute documents |
| Census 2011 boundaries (S20, DataMeet) | Not verified | Yes | Confirm licence first |
| S68, S69, S71 | **Not in the source register** | — | **Register first** |

**Governance rules to adopt:**
- **Licence-aware build.** Extend the S70 guard into a general rule. Every source has a licence class, and every audience (internal, partner, public) has an allowed set.
- **Aggregation for sensitive inputs.** Grid and operator data received under agreement are shown only as screens or aggregates above an agreed minimum group size.
- **Model transparency.** Each published plan ships with its scenario file, method note and validation status, including failures.
- **Government ownership.** In an institutional deployment, the host owns plans and decision records. The engine and method stay open so that results can be checked independently.

---

## 15. Prioritised recommendations

### 15.1 Scoring

Scale 1–5. For effort and institutional dependency, a higher score is better: 5 means low effort or no dependency.

| # | Recommendation | Stakeholder value | Reuse across stakeholders | Feasibility | Data available | Effort (5 = low) | Dependency (5 = none) | Strategic | Total |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Complete source and licence registry (S68, S69, S71; licence class) | 3 | 5 | 5 | 5 | 5 | 5 | 4 | **32** |
| 2 | State profile extraction (byte-identical) | 4 | 5 | 4 | 5 | 2 | 5 | 5 | **30** |
| 3 | Scenario files + headless rerun | 4 | 5 | 5 | 5 | 4 | 5 | 4 | **32** |
| 4 | Annexure C-aligned proposal export | 5 | 2 | 5 | 4 | 4 | 5 | 4 | **29** |
| 5 | Charger–vehicle compatibility registry | 4 | 4 | 4 | 3 | 3 | 5 | 4 | **27** |
| 6 | OCPI-compatible status and verification intake schema (empty) | 3 | 4 | 5 | 1 | 4 | 5 | 4 | **26** |
| 7 | Research release (redistributable subset) | 3 | 3 | 4 | 4 | 3 | 4 | 4 | **25** |
| 8 | Capability maturity map (section 13) | 4 | 5 | 4 | 5 | 3 | 5 | 4 | **30** |
| 9 | Validation status shown in the interface | 3 | 5 | 5 | 5 | 5 | 5 | 4 | **32** |
| 10 | Server deployment with roles | 5 | 5 | 3 | 5 | 2 | 1 | 5 | 26 |
| 11 | Second-state profile | 5 | 4 | 3 | 2 | 1 | 2 | 5 | 22 |
| 12 | ICAT technical exchange | 3 | 2 | 3 | 1 | 3 | 1 | 4 | 17 |

### 15.2 Lists

**1. High-value improvements to the current prototype (do now, own effort):** items 1, 9, 3, 2, 4, 8, 5, in that order.
- Items 1 and 9 are hours of work and fix credibility.
- Item 3 makes every claim rerunnable.
- Item 2 is the largest, but every later stage depends on it.
- Item 4 is the most direct value for the Karnataka nodal agency.
- Item 8 is how the ambition is shown honestly.
- Item 5 opens the ICAT conversation with something concrete.

**2. Worth showing on the map but not building yet:**
- the technical evidence module;
- the industry opportunity view;
- the cross-state view;
- the research API.

Show each as P or F tiles, with the data each needs listed on the tile.

**3. Needs external partnerships:**
- Unified Hub or CPO status feed (MHI, BHEL, CPOs);
- ESCOM grid capacity (all five ESCOMs);
- ICAT test parameters;
- field verification programme (nodal agency budget);
- server hosting (state IT);
- second-state data (that state's nodal agency and transport department).

**4. Long-term national ambitions:**
- a national planning centre tool with states as users;
- longitudinal infrastructure dataset;
- plan-versus-actual validation at national scale.

**5. Do not pursue:**
- **A consumer charger finder or real-time availability app.** EV Yatra, e-AMRIT and the planned Unified Hub own this.
- **Separate engines or calculation copies per stakeholder.** They would break parity, the main credibility asset.
- **Vehicle-level or owner-level data.** There is a privacy and legal burden, and planning does not need it.
- **Operator rankings, revenue or utilisation analytics on non-published data.** These are commercially sensitive and we cannot verify them.
- **Bankable investment returns.** The finance model is a scheme-rule cost split, not a forecast of profit.
- **A national rollout before a second state works.**
- **Letting the language model calculate or write results.**
- **Our own homologation or test-data system.** That is ICAT's and ARAI's domain.

### 15.3 Concise implementation priority list

1. Register S68, S69, S71; add a licence class to every source.
2. Show the holdout FAIL and interval coverage beside the plan and forecast; fix the `ARCHITECTURE.md` drift.
3. Scenario file export and import, plus a Node headless rerun with hash comparison.
4. Annexure C column mapping in `proposal_export.csv` (modelled fields labelled).
5. Karnataka state profile; prove byte-identical outputs and 156/156 parity.
6. Capability registry → Platform capability map (W, L, P, F, I), with a build check.
7. Charger–vehicle compatibility registry wired to `cap.compat`.
8. Status and verification intake schema (OCPI-Locations-compatible, E1–E4 evidence levels), empty.
9. Research release of the redistributable subset.
10. Then begin the Stage 2 conversations: nodal agency hosting, the Unified Hub data, ICAT.

---

## 16. Risks, dependencies and unresolved questions

| Risk | Effect | Mitigation |
|---|---|---|
| Planner holdout fails; forecast intervals under-cover | An institution may reject the method | Show it; frame plans as candidates for verification; score against actuals after 2026-09 |
| No operating-status data | Supply may be overstated (Karnataka OMC answer: 2,039 of 2,400 stations operational, S49) | Status intake schema; partner feeds; field-verification budget in the planner |
| Licence uncertainty (OCM, K-GIS, VAHAN dashboard, DataMeet) | Blocks public release | Licence classes; build filters; written confirmations |
| Karnataka coupling | Multi-state effort underestimated | State profile with byte-identical tests before any second state |
| RTO-to-district crosswalk needed per state | Demand cannot be placed below the unit | Make "unit" a state-profile concept; never split RTO totals without labelling them as estimates |
| Unified Hub scope and access unknown | Status feed may not be available to third parties | Ask MHI and BHEL; design for OCPI/DATEX-style status anyway |
| Dependence on a few people | Hand-over risk (`CROSS_ACCOUNT_HANDOFF.md`: most of `data/` is gitignored and the working folder is the only complete copy) | Back up `data/`; the registry and build scripts make rebuilds possible, but raw downloads must be preserved |
| Government hosting and security approval | Stage 2 delay | Keep the static offline build as the demonstration channel meanwhile |

**Unresolved questions** (need owners or partners):
1. Will MHI allow state planning tools to read Unified Hub status data, and under what protocol?
2. Which Karnataka body would host an institutional deployment: BESCOM (nodal agency) or the Transport or Energy department?
3. Does BEE permit bulk redistribution of its charger list with acknowledgement?
4. Is ICAT interested in a parameter exchange (vehicle power, charging curves), and can any of it be published?
5. Which state is the best second profile, judged on data availability?
6. Is the S68 BESCOM transformer data from K-GIS, and under what terms?
7. Several external figures in this report come from press coverage: the IEMI 2025 ranks, Karnataka Clean Mobility Policy targets and UEI adoption numbers. Verify them against primary documents before any presentation.

---

## 17. Final product direction

**Position the product as India's open, auditable charging-network planning engine for nodal agencies, with one engine and several front doors.**

- **For policymakers:** it is the step **before** the PM E-DRIVE portal. Where should sites go, why, at what public cost, and how sure are we? The output is a proposal file in the scheme's own format and a decision record that survives audit.
- **For ICAT:** a technical evidence bridge. Its test parameters change network requirements in a visible, reproducible way, without ICAT running a planning tool.
- **For industry:** a read-only, licence-clean view of public gaps, demand and listed supply. No private data in, no private data out.
- **For researchers:** a falsifiable benchmark, with versioned data, scenario files, a public forecast register and published failures.
- **For other states:** the same engine with their own state profile. Being national comes later, through a host institution, and only after several states run on one engine.

**What to build next is the boring infrastructure:** the registry, the state profile, scenario files and the Annexure C export. **What to demonstrate** is the capability map, which separates what works from what needs a partner. **What to integrate** waits for agreements: the status feed, grid data and ICAT parameters. The schemas for them should be ready on our side first.

---

## 18. Sources and references

### Primary and official

- **[PMED]** Ministry of Heavy Industries, *Operational Guidelines for Deployment of EV Public Charging Stations (EV PCS) under the PM E-DRIVE Scheme*, 26 Sep 2025. Steps 3–4 (operational data to the "National Unified Hub", uptime), section 10 (BHEL as PIA; Unified Hub and app), Annexure C (proposal fields), Table 1 (connector standards), highway shortlisting parameters (toll data). https://pmedrive.heavyindustries.gov.in/docs/policy_document/EV%20PCS%20operational%20guidelines_F.pdf
- **[PIB-PMED]** PIB (MHI) on the PM E-DRIVE charging guidelines: Rs 2,000 crore; 22,100 / 1,800 / 48,400 chargers. https://www.pib.gov.in/PressReleasePage.aspx?PRID=2200851. Also All India Radio: https://www.newsonair.gov.in/centre-issues-guidelines-for-rollout-of-72300-ev-charging-stations-under-pm-e-drive/
- **[MOP]** Ministry of Power, *Guidelines for Installation and Operation of EV Charging Infrastructure-2024*, 17 Sep 2024 (held as S33). https://beeindia.gov.in/sites/default/files/Guidelines%20and%20Standards%20for%20EVCI%20dated%2017-09-2024_compressed.pdf. Lok Sabha answer noting encouragement of OCPP, OCPI and UEI: https://eparlib.sansad.in/bitstream/123456789/2985666/1/AS254_WdMGkS.pdf
- **[BEE-EVY]** BEE EV Yatra portal: https://evyatra.beeindia.gov.in; FAQ: https://evyatra.beeindia.gov.in/faq; PIB on CPO registration in the national online database: https://pib.gov.in/PressReleasePage.aspx?PRID=1910392
- **[ICAT-CERT]** ICAT certification (CMVR type-approval agency, GSR 276(E), 10 Apr 2007): https://icat.in/service/certification/
- **[ICAT-SERV]** ICAT services: https://icat.in/services
- **[ICAT-EEL]** ICAT Electrical & Electronics Laboratory brochure (battery and EVSE testing, IS 17017, up to 180 kW): https://icat.in/wp-content/uploads/2022/12/EEL-Brochure-Final.pdf
- **[EAMRIT]** NITI Aayog e-AMRIT: https://e-amrit.niti.gov.in/about-the-portal; charger locator: https://e-amrit.niti.gov.in/charging-station-locators
- **[HANDBOOK]** NITI Aayog et al., *Handbook for EV Charging Infrastructure Implementation* (2021): https://niti.gov.in/sites/default/files/2023-02/EV_Handbook_Final_14Oct.pdf
- **[IEMI]** NITI Aayog, *India Electric Mobility Index 2025*: https://www.niti.gov.in/sites/default/files/2026-09/India-Electric-Mobility-Index-IEMI-2025.pdf. Ranks and weights as reported by All India Radio: https://newsonair.gov.in/delhi-ranks-top-performer-in-electric-mobility-adoption-as-per-iemi-2025/ (verify against the PDF)
- **[MORTH]** MoRTH, *Policy for Data Sharing from National Transport Repository*, Aug 2025: https://morth.nic.in/sites/default/files/circulars_document/Data-Sharing-policy-20082025-merged.pdf
- **[DPDP]** PIB, DPDP Rules 2025 (notified 13 Nov 2025): https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf
- **[AFIR]** EU Implementing Regulation 2025/655 (AFIR data specifications): https://eur-lex.europa.eu/eli/reg_impl/2025/655/oj/eng. Commission observatory: https://alternative-fuels-observatory.ec.europa.eu/general-information/news/european-commission-publishes-delegated-acts-afir-open-consultation
- **[AFDC]** US DOE AFDC station data and API: https://afdc.energy.gov/stations/about; https://developer.nrel.gov/docs/transportation/alt-fuel-stations-v1/all; EVI-Pro Lite API dataset: https://www.osti.gov/dataexplorer/biblio/dataset/1855624
- **[LEVI]** UK DfT, LEVI allocation methodology: https://www.gov.uk/government/publications/local-electric-vehicle-infrastructure-levi-funding-amounts/local-electric-vehicle-infrastructure-levi-funding-allocation-methodology; EV charging infrastructure statistics: https://www.gov.uk/government/statistics/electric-vehicle-charging-infrastructure-statistics-1-october-2026/grant-schemes-for-electric-vehicle-charging-infrastructure-statistics-1-july-2026
- **[NLL]** Nationale Leitstelle Ladeinfrastruktur, planning tools (StandortTOOL): https://nationale-leitstelle.de/en/planen/; https://nationale-leitstelle.de/en/tools-analysen/toolbox/
- **[IEA]** IEA Global EV Data Explorer: https://www.iea.org/data-and-statistics/data-tools/global-ev-data-explorer; GEVO 2025 charging chapter: https://www.iea.org/reports/global-ev-outlook-2025/electric-vehicle-charging
- **[OCPP]** Open Charge Alliance, OCPP 2.1 published as IEC 63584-210:2025: https://openchargealliance.org/ocpp-2-1-edition-1-is-now-officially-published-by-iec-as-iec-63584-210-2025/

### Secondary (used where no primary source was reachable; verify before quoting)

- **[ARAI-OCA]** ARAI, working towards OCA-certified charger test lab: https://www.araiindia.com/archives/capabilities/arai-on-the-verge-of-becoming-worlds-next-oca-certified-ev-charger-test-lab
- **[ICAT-NCU]** ICAT–NorthCap University MoU (2022): https://renewablewatch.in/2022/08/30/icat-sign-mou-with-northcap-university-for-emerging-technologies-especially-in-evs/
- **[CEEW]** CEEW-CEF Electric Mobility Dashboard: https://www.ceew.in/cef/intelligence/electric-mobility/home
- **[CT]** Clean Mobility Shift (Climate Trends), via pv magazine: https://www.pv-magazine-india.com/2023/09/08/six-states-account-for-60-of-ev-sales-in-first-eight-months-of-2023
- **[UEI]** UEI explainer: https://evreporter.com/an-explainer-on-uei-for-electric-vehicle-charging/; alliance announcement: https://www.autocarpro.in/news/charging-network-operators-energy-companies-partner-to-create-upi-like-network-for-ev-charging-120169
- **[OCM]** Open Charge Map licensing note (per-record terms): https://wiki.openstreetmap.org/wiki/Open_Charge_Map
- **Karnataka Clean Mobility Policy 2025-30** (effective 11 Feb 2025; 2,600 additional stations via PPP): https://mercomindia.com/karnatakas-clean-mobility-policy-2025-30-targets-₹500-billion-investment (the project holds the official press release as S55)
- **Delhi EV Policy 2026** (Delhi Transco as charging nodal agency; portal): https://www.dailypioneer.com/news/slug-lite/delhi-notifies-ev-policy-2026-subsidies-within-60-days?year=2026

### Repository evidence cited

`configs/source_register.csv`, `configs/prediction_engine.json`, `src/engine/engine-core.js`, `src/modules/scenario-workspace.js`, `src/assistant/assistant-core.js`, `src/evinfra/assistant/providers.py`, `scripts/serve_local.py`, `scripts/build_site.py`, `src/evinfra/prediction/*`, `outputs/dynamic/parity_report.json`, `outputs/prediction/national_indicators.json`, `outputs/prediction/proposal_export.csv`, `ARCHITECTURE.md`, `README.md`, `PRODUCT_ROADMAP.md`, `LOOKUP_DATA_INTEGRATION_GAPS.md`, `FINANCIAL_BACKEND_AUDIT.md`, `reports/OUTSTANDING_SHORTCOMINGS.md`, `CROSS_ACCOUNT_HANDOFF.md`, `CLAUDE.md`.
