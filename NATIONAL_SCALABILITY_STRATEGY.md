# EV Infra Map India: National Scalability Strategy and Roadmap

**From a Karnataka planning prototype to a national platform for EV infrastructure intelligence, planning, benchmarking and inter-state coordination**

**Date:** 15 December 2026
**Type:** strategy and product vision. Nothing in the prototype, its data or its outputs was changed for this document, and none of it is implemented.
**Foundation:** builds on `EV_INFRA_SCALABILITY_ROADMAP.md` (14 Dec 2026), which covers stakeholder front doors and the maturity map. This document adds the national data pipeline, national benchmarking and inter-state coordination.
**Repository figures** are quoted from generated files and dated by them. I ran no tests for this document.

---

## How to read this document

Every capability carries one maturity label. The labels are the ones `EV_INFRA_SCALABILITY_ROADMAP.md` uses, so both documents can feed one capability map in the prototype.

| Label | Meaning | How a demonstration should show it |
|---|---|---|
| **W: Working** | Implemented end to end on real data, with an automated check | Solid tile, live link |
| **L: Working, limited** | Works, but a documented limit changes how the result may be used | Solid tile with the limit in one line |
| **P: Proposed** | Designed here. A source or method exists, but we have not built or connected it | Outlined tile |
| **F: Future development** | Needs new data, method and code | Dotted tile |
| **I: Needs an institutional partner** | Needs an agreement, data access or a mandate we do not have | Dashed tile with "needs: [body]" |

> **The rule for every slide and every screen:** nothing labelled P, F or I may be shown as working. No partnership, data-sharing agreement or institutional mandate exists today for any part of the national platform.

---

## 1. Executive summary

**The opportunity.** India now has national charger listings (BEE), national registration data (VAHAN), a national subsidy scheme (PM E-DRIVE) and national spacing norms (Ministry of Power, 2024). Charging stations, however, are planned by states, approved by states and connected by state and local electricity utilities. Highways do not stop at state borders. Today nobody plans the road from Pune to Bengaluru as one corridor, or checks whether two neighbouring states' plans leave a gap where they meet.

**The vision.** We propose growing EV Infra Map India from a Karnataka prototype into a **national platform for EV infrastructure intelligence, planning, benchmarking and inter-state coordination.** It rests on:

- **one shared, deterministic planning engine and evidence pipeline**;
- **a separate planning environment for each state**, holding that state's own data, policies, utilities and geography;
- **a national layer** that compares states only where the evidence supports comparison, and says so where it does not;
- **a coordination space** where state nodal officers plan cross-border corridors and joint projects. In it, no state can change another state's approved plan.

**Why this is credible.** It starts from a working foundation, not a slide:

- A deterministic engine. The browser and Python engines agree on 156 of 156 parity checks (`outputs/dynamic/parity_report.json`).
- Hashed and versioned inputs, with outputs tagged by status: observed, derived, modelled or assumption.
- A budgeted siting planner with published validation, including a **failed** pre-registered holdout test (1.46 against a 1.5 target), which we show rather than hide.
- A thin national layer that already exists: BEE listing rows and VAHAN registrations for all 36 states and UTs (`outputs/prediction/national_indicators.json`).

**What makes it different.** In the platforms we reviewed, Indian national systems do one of three things:

- **locate chargers:** BEE EV Yatra, NITI e-AMRIT, the planned PM E-DRIVE National Unified Hub;
- **track registrations:** dashboards built on VAHAN;
- **administer subsidy:** the PM E-DRIVE portal.

We found none that combines four things: evidence-graded supply, demand, the national norms, and a budget, in a reproducible plan that **states can compare and join up across borders.** Germany's National Centre for Charging Infrastructure (Nationale Leitstelle Ladeinfrastruktur) shows that one national planning tool can serve many local planners [NLL]. India's federal structure adds a need that Germany's tool does not address: **coordination between sovereign state plans.**

**What it takes.** There are five stages, and only the first two can be done with our own effort.

1. Strengthen the Karnataka foundation.
2. Build the national intelligence layer from data that is already national.
3. Deploy multi-state workspaces.
4. Introduce inter-state coordination.
5. Achieve national institutional adoption.

Stages 3 to 5 need state partners, data agreements and a national host institution. None of these exists today.

**The demonstration line:**
> "We have built one state, honestly. We have designed the national platform so that every state keeps its own plan, the national view compares only what can be compared, and the places where states meet stop falling through the gap."

---

## 2. The national vision: one platform, many states

### 2.1 The idea in one picture

```mermaid
flowchart TB
  subgraph NAT["NATIONAL LAYER: shared by all"]
    direction LR
    N1["Common evidence pipeline<br/>one way to ingest, grade and version data"]
    N2["One deterministic planning engine<br/>same inputs → same plan, everywhere"]
    N3["Comparable national intelligence<br/>only where evidence allows"]
    N4["Coordination space<br/>corridors · joint projects · agency routing"]
  end
  subgraph STATES["STATE ENVIRONMENTS: owned by each state"]
    direction LR
    S1["State A workspace<br/>own data · policies · DISCOMs · districts"]
    S2["State B workspace<br/>own data · policies · DISCOMs · districts"]
    S3["State C workspace<br/>own data · policies · DISCOMs · districts"]
  end
  N1 --> S1 & S2 & S3
  N2 --> S1 & S2 & S3
  S1 & S2 & S3 -->|"approved plans, read-only"| N3
  S1 <-->|"shared corridor"| N4
  S2 <-->|"shared corridor"| N4
  S3 <-->|"joint project"| N4
```

**What the picture says.** The national layer gives every state the same tools and the same rules of evidence. Each state owns its plan. The national view reads approved plans and never edits them. Where states meet, they coordinate in a shared space.

### 2.2 What is national and what stays with each state

| Shared nationally (one version for all) | Specific to each state (the "state profile") |
|---|---|
| The planning engine: forecasting, supply grading, gap measurement, capacity model, budgeted planner, decision record | District and sub-district units, and how registration offices (RTOs) group into them |
| The evidence pipeline: ingestion, provenance, versioning, quality grading | Electricity utilities (DISCOMs, the state transmission utility), tariffs and connection deadlines |
| National concepts: what counts as a charger entry, a site, a BEV registration, a corridor | State EV policy, subsidies and targets |
| National sources: BEE list, VAHAN via India Data Portal, LGD codes, OSM, WorldPop | State GIS portals (Karnataka's equivalent is K-GIS), urban local body outlines, land layers |
| National rules: PM E-DRIVE cost-sharing categories, MoP 2024 spacing norms | State planning priorities, the equity versus efficiency setting, district floors |
| Comparable indicators and the benchmark method | The state's own approval workflow and who signs off |
| Coordination services: corridor registry, joint projects, agency map | State-only evidence: field verification, utility submissions |

**Principle:** *state is data, not code.* A new state should need a new profile and new data, never a new copy of the engine.

### 2.3 Principles carried over from the Karnataka platform

These are not new promises. Each one is already enforced in the Karnataka prototype, and the national platform must keep enforcing it.

1. **One deterministic engine.** Same inputs, same plan, byte for byte (`--check` builds; parity tests).
2. **Evidence before calculation.** Each parameter carries a basis (clause, observed, cited, assumption) and a source.
3. **Provenance on everything.** Every output embeds the hashes of its inputs and configuration.
4. **Missing stays missing.** An absent VAHAN month is blank, not zero. The engine refuses to write `is_operational`, `uptime` or `utilisation_observed`, because no source supports them.
5. **Listed is not operational.** A charger in a list is evidence of a listing, nothing more.
6. **Reproducibility over polish.** Every published number can be regenerated.
7. **No fabricated comparability.** If two states' numbers do not mean the same thing, they are not put side by side.

---

## 3. Where we start: what exists today

### 3.1 What the Karnataka platform already proves

| Capability | Status | Evidence | What it proves for national scale |
|---|---|---|---|
| Evidence-graded charger supply (BEE + OCM + OSM, matched within 100 m, graded A/B/C) | **L** | `supply.py`; S48 match study: 100 m has the best F1 | Conflicting sources can be reconciled without pretending they agree |
| Registration forecasting with backtests | **L** | 13-origin rolling backtest; intervals under-cover (64.3% empirical, 73.0% conformal, target 80%) | A national method can be validated and its failures published |
| Corridor, urban-grid and access gap measurement against the MoP 2024 norms | **W** | 213 NH/SH corridors; 20 km spacing (S33 clause 11(1)(b)); 1 km urban grid (11(1)(a)) | National norms can be measured in any state that has road data |
| Layered capacity model (nameplate, operational, practical) | **L** | `reports/CAPACITY_MODEL_REPORT.md`; no session data exists | One technical model can serve every state |
| Budgeted siting planner with baselines and sensitivity | **L** | Pre-registered holdout **fails** (1.46 against 1.5) | The core reusable service, with honest validation |
| PM E-DRIVE cost-sharing by category | **L** | S34 Table 2 shares; installation, civil works and land not costed | National scheme rules can be encoded once |
| Scenario comparison, decision file, saved plans | **W** | `compare-mode.js`, `decision-file.js`; saved plans in one browser only | Plans can be compared and explained |
| Browser and Python engines in parity | **W** | 156/156 checks (`parity_report.json`) | One engine can run anywhere with identical results |
| Thin national layer: listing rows and registrations by state | **L** | `national_indicators.json`: 36 states and UTs; S16 39,641 BEE rows; S24 563,642 rows, 2022-01 to 2026-09 | National sources can already be ingested unfiltered and reconciled by state |

### 3.2 What does not scale yet

- **Karnataka is woven into code.** ESCOM, KERC, KPTCL and K-GIS references are spread through the configuration and engine (the existing roadmap counts about 76 in the config and 48 in `engine-core.js`). No state profile exists.
- **The engine cannot see across the border.** The OSM extract (S21) is clipped to Karnataka's outline. The last charger on the other side of the border is invisible to the plan.
- **No server, no roles, no shared records.** Plans live in one browser (`localStorage`), and nobody can sign anything.
- **Data is held for one state only.** Examples: an RTO-to-district crosswalk (Karnataka only), DISCOM transformer data (BESCOM only), and land and boundary layers (K-GIS only).
- **No operating status exists anywhere.** Not for Karnataka, and not nationally.

These five gaps define the roadmap.

---

## 4. The national data pipeline

### 4.1 The problem: India's EV data does not line up

Building one state taught us that fragmentation goes deeper than file formats. The hardest differences are in **meaning**. Every example below comes from data we hold.

| Kind of mismatch | Real example from this project | What a naive pipeline would get wrong |
|---|---|---|
| **Counting unit** | BEE lists 8,246 Karnataka rows. These are charger entries, not stations. MoP reports 6,097 stations and MHI 6,096 for the same state. The OMCs report 2,400 stations installed and 2,039 operational (S49, 1 Mar 2026) | Adding or comparing rows and stations as if they were the same unit |
| **Units of measure** | BEE charger ratings state no unit. The OSM `capacity` tag counts vehicles, not kW | Labelling both as kW |
| **Geography** | Registrations are published by RTO, not district. Karnataka has 31 LGD districts against 30 Census 2011 polygons (Vijayanagar was carved from Ballari after 2011). Two RTO groupings force combined units | Splitting RTO totals across districts, or joining old to new boundaries |
| **Missing versus zero** | A derived VAHAN table (S28) zero-filled blank months | Reading "not published" as "no registrations" |
| **Outliers that are artefacts** | One Haryana registration office (HR207, a dealer-point office) carries 3,429,241 published BEV registrations, 95.3% of the state's total (`national_indicators.json`). The national published total is 12.97 million; excluding flagged offices it is 9.54 million | Ranking Haryana top on BEV adoption, or bottom on chargers per BEV |
| **Licences** | OSM is ODbL; WorldPop is CC BY 4.0; OCM varies per record; the Karnataka constituency boundaries are non-commercial only; most state documents state no terms | Publishing what may not be redistributed |
| **Format** | Charger list as a PDF table; registrations as portal exports; utilities as annual-report PDFs; boundaries as GIS services | Assuming every source has an API |
| **Freshness** | VAHAN updates continuously; the BEE list is an irregular PDF snapshot (we hold 26 Oct 2025); the LGD directory updates monthly on data.gov.in [LGD] | Mixing dates without saying so |

**Design consequence:** the pipeline must **standardise meaning without destroying local detail**, and must **carry its doubts forward** instead of resolving them silently.

### 4.2 The pipeline at a glance

```mermaid
flowchart LR
  D["1 · DISCOVER<br/>national, state, district<br/>& institutional sources<br/>→ source catalogue"]
  A["2 · ACQUIRE<br/>API · GIS service · CSV/Excel<br/>PDF · portal export<br/>· official submission"]
  P["3 · PRESERVE<br/>raw file unchanged<br/>hash · manifest · licence<br/>retrieval date"]
  E["4 · EXTRACT & CHECK<br/>schema · missingness<br/>duplicates · coordinates<br/>transcription checks"]
  M["5 · MAP MEANING<br/>local terms → national concepts<br/>originals kept alongside"]
  R["6 · RECONCILE<br/>match across sources<br/>record conflicts<br/>evidence grade"]
  G["7 · PLACE<br/>LGD codes · Census polygons<br/>RTO units · DISCOM areas<br/>corridors"]
  V["8 · RELEASE<br/>versioned, hashed release<br/>state layer + national layer"]
  D --> A --> P --> E --> M --> R --> G --> V
  V -.->|"9 · WATCH: source changed?<br/>rebuild, compare, keep history"| D
  H["HUMAN LANE<br/>officer submissions · verification queue<br/>conflict review · licence check"]
  H -.-> A
  H -.-> R
  H -.-> V
```

**What the picture says.** Every dataset, from a national API or a scanned state PDF, travels the same nine steps. The raw file is never changed. Meaning is mapped, not overwritten. Conflicts are recorded, not hidden. People stay in the loop wherever a machine cannot be trusted.

### 4.3 The nine steps: Karnataka precedent and national extension

| Step | What happens | Already done for Karnataka | Needed nationally | Automation |
|---|---|---|---|---|
| **1. Discover** | Find candidate sources; record publisher, coverage, licence and update cadence in a **source catalogue** | `configs/source_register.csv`: 88 rows with publisher, URL, licence, status (W) | One catalogue per state plus national sources; a source "watchlist"; statuses such as acquired, partly recovered, not found, planned (P) | Assisted. Discovery is a research task |
| **2. Acquire** | Pull by API, GIS service, download, export or official submission | Fetchers for VAHAN dashboard, official PDFs, K-GIS layers, OCM API (W) | **Adapters** per source type, reused across states; a submission channel for institutions (P) | Automatic where an API or stable URL exists; manual elsewhere |
| **3. Preserve** | Store the raw file unchanged with SHA-256, manifest, retrieval date and licence | `data/raw/`, manifests, `checksums_sha256.txt`; never overwrite (W) | Same, per state, in shared storage with an access policy (P) | Automatic |
| **4. Extract and check** | Parse tables, PDFs and layers; audit schema, missingness, duplicates and coordinates; check transcriptions against the source text | BEE PDF extraction (S16); `data_audit.json`; `pdftotext` checks of transcribed figures (W) | Parser library per format; a standard audit report per dataset (P) | Automatic, with review of failures |
| **5. Map meaning** | Translate local terms to **national concepts** and keep the originals | Ad hoc: BEV = `Electric(BOV)` + `Pure EV`; BEE state-name spellings; charger class from connector standard (L) | A **national concept dictionary** plus a mapping table per state, versioned and reviewed (P) | Assisted. A person approves each new mapping |
| **6. Reconcile** | Match records across sources; keep conflicts visible; assign an evidence grade | BEE + OCM + OSM matched within 100 m; grades A/B/C; conflicting counts documented, never averaged (L) | Same method nationally; conflict register; per-state match radius validated (P) | Automatic, with a human review queue |
| **7. Place** | Attach records to geography: LGD codes, Census polygons, registration-office units, DISCOM areas, corridors | Point-in-polygon on Census 2011; 29 crosswalk units; corridor chainage (W) | A **national geography spine** keyed on LGD codes, with versioned boundaries and state-specific units (P) | Automatic once boundaries are held |
| **8. Release** | Publish a versioned, hashed release; each value tagged observed, derived, modelled or assumption | Engine bundle, run manifest, status vocabulary (W) | State release plus national comparable release; licence-aware filtering by audience (P) | Automatic |
| **9. Watch** | Detect source changes, rebuild, compare against the previous version, keep history | `--check` compares a rebuild byte for byte; previous outputs kept under dated names (L) | Scheduled change detection per source; diffs; deprecation of old versions with full history (F) | Automatic where sources are stable |

### 4.4 Two layers of meaning: national concepts without losing local detail

The pipeline stores every dataset in two linked layers:

- **The state-native layer** keeps every original field, local term and classification exactly as published.
- **The national concept layer** holds a small set of common fields, each linked back to the native record it came from.

No information is discarded. A national user sees the common concept; a state user can always open the original.

| National concept | Defined as | Example local variations to map | Comparable nationally? |
|---|---|---|---|
| **Charger entry** | One row in an official charger listing | BEE rows; state portal rows; CPO-submitted rows | Yes, within one source and one snapshot |
| **Charging site** | A location with one or more charger entries, after reconciliation | BEE coordinates; OCM POIs; OSM nodes | Only with the same matching rule and grade |
| **Operating status** | A dated status from field, telemetry, utility or programme evidence (the E1–E4 levels in `PRODUCT_ROADMAP.md`) | Does not exist in any held source | **Not today**. Needs the Unified Hub or utility data (I) |
| **BEV registration** | New registration with fuel `Electric(BOV)` or `Pure EV`; hybrids kept separate | VAHAN fuel labels; state transport reports | Yes, with anomaly flags (for example HR207) |
| **Planning unit** | The smallest unit where demand can be placed without splitting registration-office totals | Karnataka: 29 crosswalk units; other states: depends on their RTO-to-district mapping | Unit size differs by state, so compare only at state level, or at units of similar size |
| **Charger class** | Vehicle segment and power band from the connector standard | Bharat AC/DC-001, CCS2, CHAdeMO, LEVDC/LECCS, Type 2 | Yes, if the standard is listed |
| **Corridor** | A named NH/SH route with chainage | NHAI numbering; state highway numbering; OSM `ref` tags | National highways yes; state highways per state |
| **Utility territory** | The DISCOM licensed to supply at a location | Karnataka: five ESCOMs (BESCOM boundary held only) | Only where boundaries are held |

**Governance of the dictionary:**
- Mappings are versioned data, not code.
- A new local term is never mapped automatically. It enters a review queue and is approved by a named reviewer.
- Anything without a mapping stays "unmapped" and visible, rather than being forced into the nearest category.

### 4.5 How the pipeline handles imperfect data

| Situation | Pipeline behaviour | Precedent in this project |
|---|---|---|
| **Unavailable** | Recorded in the catalogue as "not found" or "planned, not acquired", with what was tried. The capability that needs it shows "unavailable", never a placeholder number | 14 blocked register entries (A2, A5, A14 … H7) shown as unavailable, never simulated |
| **Incomplete** | Gaps stay blank and are counted. Coverage is reported beside every aggregate | 33 Karnataka RTO-months missing in S24 are kept blank. Where a calculation needs them, they come from a second official export (S29), and that export is named as the source |
| **Inconsistent** | Both values kept and the conflict recorded. The interface shows the range, with sources | MoP 6,097 versus MHI 6,096 stations; BEE 8,246 rows; OMC 2,400 installed |
| **Outdated** | Every value carries its as-of date; staleness thresholds are set per source type; stale values are marked, not hidden | BEE snapshot dated 26 Oct 2025; KPTCL substations as of 31 Mar 2025 |
| **Suspicious** | Flagged with a stated rule; analyses run both with and without | HR207 office flagged; results shown with and without flagged offices |
| **Only in a PDF** | Extracted, then each transcribed figure is checked against the source text | `build_timing_evidence`, `build_planning_grid_evidence` |
| **Restricted licence** | Usable internally; excluded from any release to an audience the licence does not allow | Build guard that keeps S70 constituency outlines out of `dist/` |

### 4.6 The evidence passport: what travels with every value

Every record and every derived figure carries a compact **evidence passport**:

| Field | Example |
|---|---|
| Source and version | BEE PCS list, snapshot 26 Oct 2025, SHA-256 … |
| Status | observed / officially reported / derived / modelled / planned / assumption |
| Evidence grade | A (two independent sources) / B (official list only) / C (crowd or map only) |
| Geography and resolution | State / planning unit / point; boundary version |
| As-of date and freshness | Snapshot date; days since; staleness flag |
| Licence class | Redistributable / attribution required / internal only / unknown |
| Known limitations | "Rows are charger entries, not stations; listed is not operational" |

This already exists in spirit: status tags, provenance hashes and limitation labels in `national_indicators.json`. The proposal is to make it one schema, applied everywhere. The national benchmark reads the passport to decide whether a comparison is allowed (section 5).

### 4.7 Automated ingestion, institutional submissions and human verification

Not every source can be automated, and the pipeline should not pretend otherwise.

| Channel | Used for | Who | Status |
|---|---|---|---|
| **Automated adapters** | National sources with stable access: India Data Portal VAHAN, OSM, WorldPop, LGD | Platform | Methods **W** for Karnataka; national scheduling **P** |
| **Assisted extraction** | PDFs and portal exports: BEE list, tariff orders, annual reports | Platform plus reviewer | **W** for Karnataka documents |
| **Institutional submission** | Data only an institution holds: RTO-to-district mapping, DISCOM boundaries, scheme progress, verified site status | State nodal agency, transport department, DISCOMs | **I**. Needs a submission channel (F) and agreements (I) |
| **Field verification** | Confirming listed sites (E1 evidence) | Nodal agency inspectors | Method designed (`PRODUCT_ROADMAP.md` A5); **I** |
| **Human review queue** | New term mappings, conflicts, outliers, licence questions | Named reviewers per state | **P** |

A submitted file goes through the same nine steps as any downloaded file. It is preserved raw, hashed and checked. Its passport records "submitted by [institution], [date]".

### 4.8 Worked example: one dataset from discovery to national intelligence

This is a real path. Every number comes from files in this repository.

| Step | What happened to the BEE public charging station list |
|---|---|
| **1. Discover** | BEE, the central nodal agency for EV public charging, publishes a location-wise list as a PDF. Registered as S15 with publisher, URL and terms ("reproduction allowed with acknowledgement") |
| **2. Acquire** | PDF downloaded: snapshot "till 26th October 2025" |
| **3. Preserve** | Kept unchanged in `data/raw/`, with SHA-256 and manifest |
| **4. Extract and check** | Table rows extracted for **all India, unfiltered**: 39,641 rows (S16). Audit: 29,117 distinct coordinates; coordinate validity checked; extractor version recorded |
| **5. Map meaning** | State-name spellings normalised (`bee_state_spellings` kept beside the normalised name). Each row classed by connector standard. **Concept assigned: charger entry, not station.** Ratings kept with "unit not stated" |
| **6. Reconcile** | Karnataka subset (8,246 rows, a new file with its filter recorded) matched with OCM and OSM within 100 m. Sites graded A, B or C. The BEE row count was reconciled with the national total: `reconciles_to_s16_rows: true` |
| **7. Place** | Sites assigned to Census 2011 polygons, planning units, corridors and 1 km urban cells |
| **8. Release** | **State intelligence:** evidence-graded supply layer and corridor gaps in the Karnataka engine. **National intelligence:** BEE rows per 1,000 BEV for 36 states and UTs, released with three labels: "rows are charger entries, not stations"; "registrations are new registrations, not fleet"; "ratios are not adequacy measures" |
| **9. Watch** | **Not yet built.** A new BEE snapshot would be ingested beside the old one, and the difference reported as "listings added or removed", never as "chargers built" |

**The lesson for national scale:** the same journey worked for one national file, end to end, without losing the meaning of a row. Scaling up means repeating it for each source and each state. Not every source will make the journey: some will stop at step 1 as "not found", and the platform must show that.

---

## 5. National intelligence and benchmarking

### 5.1 Which intelligence is common and which stays with the state

| Intelligence domain | Common national service | State-specific part | Evidence today |
|---|---|---|---|
| **EV adoption and registrations** | BEV registrations by state, office and month; segment mix; trend; anomaly flags | Mapping offices to planning units; state survey factors (km/day, public share) | **L**: national registrations held (S24, 2022 onward); anomaly rule exists |
| **Charging inventory and evidence quality** | Listed entries by state, class and grade; source agreement; snapshot history | Additional state listings; field verification | **L**: national BEE rows held; grading only for Karnataka |
| **Accessibility and gaps** | Corridor spacing gaps on national highways; urban-grid coverage against MoP norms; population beyond access | Notified urban areas; state highways; local access priorities | **W** for Karnataka; **P** nationally (needs national road and population runs) |
| **Highway and interstate corridors** | National corridor registry; spacing compliance across borders; seam gaps | Each state's segment plan | **F**: engine corridors stop at the Karnataka border |
| **Demand and practical capacity** | One capacity model and method | Local demand factors; service standards chosen by the state | **L** (Karnataka); survey factors are Bengaluru-based |
| **Investment and funding** | PM E-DRIVE cost-sharing by category; national scenario totals | State subsidies, tariffs, upstream cost schedules | **L** (Karnataka) |
| **Deployment progress and reliability** | Planned, proposed, sanctioned, commissioned, operating | State programme records | **I**: needs the Unified Hub, scheme records or utility data |
| **Policy and scheme comparison** | Structured register of state EV policies, targets, incentives and norms adopted | Each state's own documents | **F**: Karnataka documents held (S55, S58, S62, S63) |
| **State benchmarking** | Comparable indicators with evidence passports | — | **P**: method below |

### 5.2 The benchmarking problem

States differ in population, vehicle mix (mostly two-wheelers in one state, three-wheelers in another), geographic resolution, listing practice and data quality. A single league table would mislead in at least four ways:

1. **Different meanings.** One operator lists one row per connector, another one row per site. "Rows per BEV" then measures listing habits, not infrastructure.
2. **Artefacts.** A single dealer-point registration office (HR207) carries 95% of a state's published BEV registrations. Any per-BEV ratio for that state is meaningless until the office is flagged.
3. **Different denominators.** A state with mostly e-rickshaws needs different chargers from a state with private cars. "Chargers per BEV" treats them alike.
4. **Missing evidence.** No state has operating-status data. A ranking of "working chargers" would rank guesses.

### 5.3 The approach: a comparability ladder

```mermaid
flowchart TB
  T1["TIER 1 · DIRECTLY COMPARABLE<br/>same source · same definition · same date<br/>e.g. BEE listing rows by state (one snapshot)<br/>BEV new registrations by state, with anomaly flags"]
  T2["TIER 2 · COMPARABLE AFTER STATED ADJUSTMENT<br/>common denominator, method and evidence grade declared<br/>e.g. corridor km within 20 km spacing on national highways<br/>listed DC entries per 100 BEV cars · population beyond access"]
  T3["TIER 3 · NOT COMPARABLE TODAY<br/>shown per state, never side by side<br/>operating status · uptime · utilisation · grid headroom<br/>district-level demand where office mapping is missing"]
  T1 --> T2 --> T3
  P["Evidence passport of each value<br/>decides its tier automatically"] -.-> T1
  P -.-> T2
  P -.-> T3
```

**What the picture says.** Before any comparison, every indicator is placed on a ladder. Only the top two rungs appear in a national comparison. The bottom rung is shown honestly as "not comparable yet", with the data that would change that.

### 5.4 Indicators by tier

| Indicator | Tier | Why | What would move it up a tier |
|---|---|---|---|
| BEV new registrations by state and month (excluding flagged offices) | **1** | One national source, one definition | — |
| BEE listing rows by state, from one snapshot | **1** | One source, one date. Labelled "entries, not stations" | — |
| Share of national-highway length within the MoP 20 km spacing of a listed site | **2** | Same norm, same network, same matching rule. Grade mix is declared | Operating-status data turns "listed" into "working" |
| Population beyond a stated road distance of a listed site | **2** | Same population source (WorldPop) and distance method | State-validated detour factors |
| Listed DC entries per 100 BEV cars; listed LEV entries per 1,000 e-2W/e-3W | **2** | Segment-matched denominator | Consistent connector listing practice |
| Seam gaps on interstate corridors | **2** | Same norm on both sides of a border | — |
| Public cost of a plan under PM E-DRIVE rules | **2** | Same scheme rules; state tariffs declared | Installation, civil and land costs added |
| Demand per planning unit | **3** across states | Unit sizes differ (Karnataka groups some districts) | Official office-to-district mappings for each state |
| Operating chargers, uptime, utilisation | **3** | No source exists | Unified Hub feed, utility records, field verification (I) |
| Grid headroom near sites | **3** | DISCOM data confidential; held for BESCOM only | DISCOM agreements (I) |
| Effectiveness of state subsidies | **3** | No causal evidence; policies differ in timing and design | A designed evaluation; years of data |

### 5.5 Rules for benchmarking without misleading

1. **No composite score, no single rank.** NITI Aayog's India Electric Mobility Index already scores states [IEMI]. Our contribution is method and auditability, not another index.
2. **Peer groups, not league tables.** States are compared with states that share a vehicle mix, urban share and size, chosen by a stated rule.
3. **Ranges, not points**, where sources conflict.
4. **Evidence grade beside every number.** A state with weaker evidence shows a wider, paler band.
5. **Denominators always stated.** Per what, from which source, at what date.
6. **Anomalies shown both ways**, with and without flagged records.
7. **Every figure can be rerun.** Each benchmark value links to the scenario file and data release that produce it (section 9, F8).
8. **A state sees its own numbers first** and can submit corrections through the pipeline before national release (I: this is a governance agreement, not a feature).

---

## 6. The distinctive opportunity: inter-state coordination

### 6.1 Why coordination matters: the seam problem

Every state plans to its own border. Each measures spacing gaps along its own road length, and each can be fully compliant while the road as a whole is not.

**An illustration (not computed).** Suppose State A's last listed site is 15 km before the border, and State B's first is 15 km after it. Each state's own gap analysis sees a 15 km stretch, inside the MoP 20 km spacing. A driver sees **30 km**: a gap that belongs to neither plan. We call this a **seam gap**.

The Karnataka engine has exactly this blind spot today: its road extract is clipped to the state outline. The fix needs no partnership. The national BEE list (S16) already holds coordinates for listed sites in every state, and OSM covers the national highway network. **A read-only seam analysis can therefore be built from national data alone** (section 9, F1).

Corridors are national: NH-48, for example, runs from Maharashtra through Karnataka into Tamil Nadu. Joint action needs institutions. This is the distinctive space for the platform.

### 6.2 What the coordination space offers

| Capability group | What it does | Status |
|---|---|---|
| **State-to-state planning** | Compare approved plans, budgets, targets and **assumptions** (parameter by parameter); see different approaches; follow proposed, sanctioned and implemented stages where evidence exists | **P** (comparison method exists: `compare-mode.js`, scenario hashes); stages beyond "planned" are **I** |
| **Interstate corridor coordination** | Corridor registry; cross-border gap map; agreed spacing, configuration and timelines per segment; shared corridor projects with several owners; decisions and milestones | **P** for analysis; **F + I** for workflows |
| **Electricity coordination** | Show which utility territories, transmission utilities and public substation layers a planned site or corridor touches; route questions to the right body | **P** for geographic routing; **I** for any utility data |
| **Shared projects and institutional workflows** | Joint projects; coordination requests; issue tracking across borders; responsibility map; shared evidence; reviews, approvals and decision records; milestones and escalation | **F + I** |

### 6.3 Read across, write within: how states keep control

The central governance rule: **a state can see and comment on another state's approved plan, but only that state can change it.**

| Object | Owner | Others may | Others may not |
|---|---|---|---|
| **State plan** (versioned, hashed) | That state's nodal agency | Read the approved version; compare; raise a coordination request | Edit, approve or withdraw |
| **Corridor segment commitment** | The state the segment lies in | See it; propose an alignment | Change its sites, budget or dates |
| **Joint corridor project** | All participating states, jointly | Each owner signs its own part | No member signs for another |
| **Coordination request** | The state that raised it | Respond, accept, decline, propose an alternative | Close it for the raiser |
| **Decision record** | Written once, append-only | Read; cite | Alter or delete |
| **National benchmark** | National host | Read; challenge through the pipeline | Edit a state's source data |

**Three mechanisms make the rule work:**

1. **Version pinning.** A joint project refers to each state's plan by version and hash. If a state revises its plan, the joint project shows "a member plan changed since you agreed" and asks the members to reconfirm. It never updates silently.
2. **Two-key decisions.** A joint milestone counts as agreed only when every owner has signed it on its own record.
3. **Proposals, not edits.** A state that wants a change elsewhere sends a proposal, such as "a site at chainage 412 on your side". It enters the other state's review queue as a candidate that state may adopt into its own plan.

### 6.4 The coordination workflow: one cross-border corridor

```mermaid
sequenceDiagram
  autonumber
  participant P as Platform (national layer)
  participant A as State A nodal officer
  participant B as State B nodal officer
  participant U as Utilities and other agencies
  participant R as Shared decision record
  P->>P: Seam analysis on a national corridor flags a cross-border gap (read-only, from national data)
  P->>A: Gap shown in State A's workspace, with State B's listed sites on the other side
  P->>B: Same gap shown in State B's workspace
  A->>B: Coordination request with proposed spacing, configuration and timeline (evidence attached)
  B->>B: Reviews in own workspace, adds a candidate to own draft plan
  B-->>A: Accepts, or proposes an alternative
  A->>R: Opens joint corridor project, pins both plan versions by hash
  A->>U: Routing note to the relevant DISCOM or agency (geographic context only, not a grid study)
  U-->>A: Response recorded where the agency chooses to respond
  A->>R: Signs own segment commitment
  B->>R: Signs own segment commitment
  R-->>P: Milestones tracked, and joint progress shown in the national view
  Note over A,B: If either state revises its plan, the project flags the change and asks both to reconfirm
```

**What the picture says.** The platform finds the gap. Each state decides on its own side. The agreement is a shared record that both sign and neither can rewrite.

### 6.5 Electricity coordination: geographic intelligence, not grid engineering

India's power system has distinct institutions for each job:

- **Distribution companies (DISCOMs)** connect charging stations.
- **State electricity regulatory commissions** set tariffs and connection deadlines. Karnataka's KERC Standards of Performance 2022 are held as S62.
- **State transmission utilities (STUs)** plan the intra-state network.
- **The Central Transmission Utility (CTUIL)** plans the inter-state transmission system [CTU].
- **Grid Controller of India (Grid-India, formerly POSOCO)** runs the national and regional load despatch centres [GRID].

Most public chargers connect at distribution level. The question "which utility do we talk to?" therefore matters far more often than inter-state transmission. Inter-state transmission matters mainly where large clusters, such as heavy-duty corridor hubs (the MoP 2024 guidelines specify at least two 240 kW chargers every 100 km for long-range and heavy-duty vehicles, S33), sit near utility or state boundaries.

| Question an officer asks | What the platform can show (geographic intelligence) | Who actually decides | Status |
|---|---|---|---|
| "Which utility serves this planned site?" | DISCOM territory, where the boundary is held | The DISCOM | **L** (BESCOM boundary only); **I** nationally |
| "Does this corridor project cross utility or state lines?" | Segments by state and by DISCOM territory | Each DISCOM; state energy departments | **P** |
| "Is there a substation nearby?" | Distance to substations from public layers (OSM; KPTCL annual report) | STU / DISCOM | **L** (Karnataka) |
| "What are the connection deadlines and tariffs?" | State SoP regulations and tariff orders, encoded as data | SERC | **L** (Karnataka) |
| "Can the grid take this load?" | **Nothing.** Proximity is not capacity | DISCOM / STU studies | **I**, and it stays the utility's decision |
| "Who must be told about a cross-border cluster?" | An **agency responsibility map**: the bodies whose territory or network the project touches | Those bodies | **P** (map); **I** (contacts and mandates) |

**The boundary, stated plainly in the interface:** *"Distance to a substation is not spare capacity. This platform routes questions to the right authority. It does not perform or replace a grid study or a utility approval."*

### 6.6 What can be built independently, and what needs agreements

| Can be built with our own effort | Needs a government agreement or data access |
|---|---|
| Seam analysis on national corridors from national data (BEE all-India, OSM) | Officer accounts and roles on a government-approved host |
| Corridor registry and segment chainage across states | Each state's office-to-district mapping and DISCOM boundaries |
| Plan comparison and assumption differences between scenario files | Plan approval status, sanctions and commissioning records |
| Agency responsibility map from public sources (who exists, which territory) | Named contacts, mandates and response commitments of agencies |
| Version pinning, two-key signing and append-only records (software) | A national or inter-state body willing to host joint records |
| Demonstration with Karnataka plus synthetic, clearly labelled neighbour plans | Real neighbour-state plans |

**On the demonstration:** a neighbour's plan shown before a real partner exists must be labelled **"illustrative, not a state's plan"** on every screen.

---

## 7. What we can learn from others

| Example | What it is | What we learn | What we adapt | Where we differ |
|---|---|---|---|---|
| **Germany: Nationale Leitstelle Ladeinfrastruktur and StandortTOOL** | A national centre under the federal transport ministry. StandortTOOL shows where more charging is needed, for use by municipalities and investors; it sits in a toolbox with tools for site offers (FlächenTOOL) [NLL] | One national tool can serve many local planners; national ownership drives adoption | The national-centre, local-user model as the long-term host model | India needs coordination between sovereign state plans, not only a central demand map |
| **EU AFIR (Regulation 2023/1804)** | Binding charging targets along the TEN-T network (light-duty charging pools at least every 60 km on the core network) and an obligation on operators to publish static and dynamic data through National Access Points; data specifications apply from 14 Apr 2026 [AFIR] [AFIR-DATA] | A data mandate produces status data that planning tools can use; common formats (DATEX II) make it cross-border | An intake schema compatible with such a feed, ready before India has one | We cannot mandate data. We can be ready to receive it |
| **EU TEN-T corridors and European Coordinators** | Transport corridors spanning several countries, each with a designated European Coordinator [TENT] | A named coordinating role per corridor makes cross-border delivery somebody's job | A "corridor lead" role in joint projects, held by an agreed state or a national body | Ours would be a planning-support role, not a legal office |
| **US DOE Alternative Fuels Data Center and NREL** | Public station data and API, network data fed daily, and the EVI-Pro planning model offered as a separate service [AFDC] | Separate the data service from the model service; document both | Data release and scenario run as separate platform services | We plan with budgets and scheme rules, not only demand |
| **US NEVI state plans and Alternative Fuel Corridors** | States filed EV infrastructure deployment plans before receiving formula funds; all states' plans were approved in 2022; the designated EV corridor network exceeded 81,000 miles by 2024 [NEVI]. A February 2025 federal memo suspended plan approvals; current status should be checked before citing | A national template for state plans makes them comparable; designated corridors give states a shared frame | A common plan record format that states could submit or share | Also a caution: national programmes change, so the platform must not depend on one scheme |
| **PM E-DRIVE and the National Unified Hub** | Rs 2,000 crore for about 72,300 public chargers. BHEL is the implementing agency. Nodal agencies share operational data with a planned National Unified Hub and app [PMED] [PIB-PMED]. A December 2025 MHI answer describes the Hub as being developed [MHI-RS]; we found no public launch | The Hub is the likeliest future source of status data in India | An OCPI-style status intake, empty until a feed is agreed; proposals in the Annexure C format | We plan *where and why* before a proposal; the Hub monitors *what was built* |
| **BEE EV Yatra** | National portal where operators register public chargers; consumer app [BEE-EVY] | A national listing exists and is maintained by operators | Our national supply layer is built on BEE's published list | We grade evidence and plan; EV Yatra locates |
| **NITI Aayog: IEMI, e-AMRIT, NDAP** | A state index for electric mobility [IEMI]; a public awareness portal and charger locator [EAMRIT]; a national platform to standardise access to government data [NDAP] | A national index already exists; a national data-standardisation effort exists | Use LGD codes as the geography key, as national platforms do [LGD] | No composite index from us; method and auditability instead |
| **PM GatiShakti National Master Plan** | A national GIS planning platform built by BISAG-N, with central ministries and all states and UTs onboarded, and State Master Plan portals linked to it [PMGS] | **The closest Indian precedent for cross-jurisdiction infrastructure planning on one shared map** | Coordination through shared layers and state-owned portals; possibly a future data exchange | GatiShakti is a general infrastructure GIS; ours is a domain planning engine with budgets, norms and evidence grades |
| **Grid-India, CTUIL and the STUs** | Grid operation (national and regional load despatch centres) [GRID]; inter-state transmission planning [CTU]; intra-state planning | Electricity coordination already has institutions and processes | Route questions to them; never duplicate them | We provide geographic context only |

**Our distinctive position.** Each example above does one part well: national demand mapping (Germany), data mandates (EU), data and model services (US), state plan templates and corridors (NEVI), listing and monitoring (BEE, Unified Hub), cross-sector GIS (GatiShakti). **We found none that joins evidence-graded supply, budgeted reproducible planning and coordination between independently owned state plans.** That combination is the gap we aim to fill.

---

## 8. The national platform architecture

```mermaid
flowchart TB
  subgraph IN["1 · SOURCES"]
    direction LR
    NS["National sources<br/>BEE · VAHAN · LGD · OSM<br/>WorldPop · MoP & PM E-DRIVE rules"]
    SS["State sources<br/>transport · energy · GIS portals<br/>policies · tariffs · boundaries"]
    IS["Institutional submissions<br/>nodal agencies · DISCOMs<br/>(by agreement)"]
    FS["Future feeds<br/>Unified Hub status · utility records<br/>(needs partner)"]
  end
  subgraph PIPE["2 · COMMON EVIDENCE PIPELINE"]
    direction LR
    C1["Catalogue & preserve<br/>hash · licence · date"]
    C2["Extract & check"]
    C3["Map meaning<br/>national concepts +<br/>state-native layer"]
    C4["Reconcile & grade"]
    C5["Place on geography spine<br/>LGD · Census · units · DISCOM · corridors"]
    C1 --> C2 --> C3 --> C4 --> C5
  end
  subgraph CORE["3 · ONE DETERMINISTIC ENGINE"]
    direction LR
    E1["Forecast · supply · gaps<br/>capacity · costing · planner"]
    E2["State profiles<br/>(data, not code)"]
    E2 --> E1
  end
  subgraph SVC["4 · SHARED SERVICES"]
    direction LR
    V1["Scenario run<br/>+ receipts"]
    V2["Comparable<br/>indicators"]
    V3["Corridor<br/>registry"]
    V4["Plan & decision<br/>records"]
    V5["Agency<br/>map"]
    V6["Licence-aware<br/>release"]
  end
  subgraph USE["5 · ENVIRONMENTS"]
    direction LR
    W1["State planning<br/>workspaces"]
    W2["National<br/>intelligence view"]
    W3["Coordination space<br/>corridors · joint projects"]
    W4["Research & public<br/>releases"]
  end
  NS --> C1
  SS --> C1
  IS -.-> C1
  FS -.-> C1
  C5 --> CORE
  CORE --> SVC
  V1 --> W1
  V2 --> W2
  V3 --> W3
  V4 --> W1 & W3
  V5 --> W3
  V6 --> W4
  W1 -->|"approved plans, read-only"| W2
  W1 <-->|"requests · proposals · signatures"| W3
```

**How the layers connect:**

1. **Sources.** National and state sources enter through one catalogue. Institutional submissions and future feeds (dashed) enter only after an agreement.
2. **Common pipeline.** Every dataset is preserved, checked, mapped to national concepts **and** kept in its state-native form, reconciled, graded and placed on one geography spine.
3. **One engine.** The engine that runs Karnataka today runs every state. Only the state profile changes: units, utilities, tariffs, policies and local factors. Parity tests stay the gate for every release.
4. **Shared services.** Each service is built once:
   - every run produces a receipt (input hashes, configuration, engine version);
   - comparable indicators read the evidence passport to decide their tier;
   - the corridor registry spans state borders;
   - plan and decision records are versioned and append-only.
5. **Environments.**
   - State officers work in their own workspace.
   - National institutions see aggregate, comparable intelligence and approved plans, read-only.
   - Nodal officers meet in the coordination space, where joint projects link several state plans by version.
   - Researchers and the public receive only what licences allow.

**Tenancy in one sentence:** a state on the platform = **a state profile + that state's data + its people's permissions**, all running one engine version.

**Status:**
- Layers 2 and 3 exist for Karnataka (**W/L**).
- Layer 4 exists partly inside the browser: scenario comparison and decision file (**W**), receipts (**L**).
- Multi-state profiles, the geography spine, the corridor registry, records, the agency map and the national view are **P/F**.
- Every institutional channel is **I**.

---

## 9. Distinctive capabilities

These are not dashboards or maps. Each becomes possible only because national intelligence, geographic analysis, planning and inter-institutional coordination sit on one platform.

### F1. Border Seam Finder: interstate corridor continuity

| | |
|---|---|
| **Purpose** | Find gaps on national corridors that fall between two states' plans, and gaps that would remain after both states deliver their plans |
| **Users** | State nodal officers on both sides; national scheme managers; highway authorities |
| **Data** | National BEE list with coordinates (held, S16); OSM national highway network (public); MoP 2024 spacing norms (held, S33); state plans (from workspaces) |
| **Feasibility** | **P**: the analysis on listed sites needs no agreement, using the existing corridor chainage method extended across borders. The plan-versus-plan view needs two state plans (**I**) |
| **Distinctive because** | Each state's own analysis cannot see the seam. Only a national platform with state plans can |

### F2. Joint Corridor Compact: multi-owner corridor projects

| | |
|---|---|
| **Purpose** | Turn a seam gap into an agreed project. Each state commits its segment (sites, configuration, timeline), and the commitments are signed and tracked together |
| **Users** | Nodal officers; a corridor lead (agreed state or national body); utilities as invited parties |
| **Data** | State plans pinned by version; corridor registry; milestone records |
| **Feasibility** | **F** (software: version pinning, two-key signing, append-only records); **I** (participating states, a host) |
| **Distinctive because** | It coordinates **sovereign plans without merging them**. No state edits another's plan, yet the corridor is planned as one |

### F3. Plan Exchange and Assumption Diff: cross-state planning comparison

| | |
|---|---|
| **Purpose** | Compare two states' plans by the **assumptions behind them**, not only by outcomes. For example: "State A assumes 12-month lead times; State B assumes 6. State A weights equity at 50%; State B plans for efficiency only" |
| **Users** | Nodal officers learning from peers; national policymakers; reviewers |
| **Data** | Scenario files: parameters with their evidence basis, configuration hash, engine version. The Karnataka engine already records basis and source per parameter |
| **Feasibility** | **P**: needs scenario files (Stage 1) and a second state profile (Stage 3) |
| **Distinctive because** | One engine makes the difference between two plans **explainable**: it is the parameters, not the software |

### F4. Evidence-Honest State Benchmark

| | |
|---|---|
| **Purpose** | Compare states on tier-1 and tier-2 indicators only, in peer groups, with evidence grades and ranges shown (section 5) |
| **Users** | MHI, MoP, BEE, NITI Aayog; states; researchers |
| **Data** | National sources (held); evidence passports; state-submitted corrections (**I**) |
| **Feasibility** | **P** for tier 1 from held data (the national layer already computes state rows and registrations with anomaly flags); **F** for tier 2 nationally |
| **Distinctive because** | The comparability rule is part of the data. A misleading comparison is refused by the platform rather than left to a caption |

### F5. National Policy Wind Tunnel: scheme and norm scenarios across states

| | |
|---|---|
| **Purpose** | Ask "what if" at national level and get a reproducible answer per state. For example: change PM E-DRIVE category shares, tighten highway spacing from 20 to 15 km, or raise a budget envelope, then rerun every state engine on its own data |
| **Users** | National ministries and scheme designers; NITI Aayog; states assessing a draft rule |
| **Data** | National rules as configuration (held for Karnataka); state profiles |
| **Feasibility** | **F**: needs several state profiles. Each run is the existing engine with a changed rule |
| **Distinctive because** | A national rule is tested against **each state's actual evidence**, not a national average, and every result has a receipt |

### F6. National Investment Prioritisation: allocation rules, not rankings

| | |
|---|---|
| **Purpose** | Show what a fixed national envelope would fund under different **stated allocation rules** (gap-closing, equity floor, corridor first), and how much measured gap each rule closes per crore. Each result carries the evidence grade behind it |
| **Users** | Scheme managers; finance and planning departments |
| **Data** | Tier-2 gap indicators; state plan costs under scheme rules |
| **Feasibility** | **F**: needs F4 and several state plans. It must **never** present a single "right" allocation |
| **Distinctive because** | Allocation becomes a transparent, rerunnable comparison of rules. The Karnataka engine already shows equity against efficiency trade-offs within one state |

### F7. Agency Routing Map: cross-border agency coordination

| | |
|---|---|
| **Purpose** | For any site, corridor segment or joint project, list the bodies whose territory or network it touches (DISCOMs, transmission utilities, regulators, highway authorities, urban local bodies) and route coordination requests to them |
| **Users** | Nodal officers; project leads |
| **Data** | Utility and administrative boundaries (BESCOM only today); public institutional directories; contacts and mandates (**I**) |
| **Feasibility** | **P** for the geographic map; **I** for routing to real contacts |
| **Distinctive because** | It answers "who else must agree?" before a project stalls. It is explicit that routing is not approval |

### F8. Planning and Benchmark Receipts

| | |
|---|---|
| **Purpose** | Every national figure, state plan and joint commitment carries a receipt: data release, input hashes, configuration, engine version. Anyone authorised can rerun it and get the same bytes |
| **Users** | Auditors; evaluators; researchers; states challenging a benchmark |
| **Data** | Already produced: `run_manifest.json`, `checksums_sha256.txt`, config hash in every output |
| **Feasibility** | **L → P**: receipts exist for Karnataka; scenario files and a headless runner are Stage 1 work |
| **Distinctive because** | Comparisons between governments need a shared, checkable basis. Reproducibility turns a benchmark from an opinion into evidence |

### Also worth showing, but partner-dependent

- **Plan-to-delivery trace.** Planned site → PM E-DRIVE proposal (Annexure C) → sanctioned → commissioned → operating, matched by location. **I**: needs scheme and Unified Hub data.
- **National forecast register.** The Karnataka prediction archive extended nationally, scoring forecasts against actual registrations as they arrive. **P**: registrations are national; only the method must scale.

---

## 10. The phased roadmap

### 10.1 One change to the suggested sequence

Research and the Karnataka experience suggest **pulling the read-only corridor analysis forward.** The seam analysis (F1, on listed sites) needs only national data, so it belongs in Stage 2. It becomes the best evidence for why Stage 4 coordination is worth an institution's time. The workflows (F2, F7 routing) stay in Stage 4, because they need accounts, roles and partners.

```mermaid
flowchart LR
  S1["STAGE 1<br/>Strengthen the<br/>Karnataka foundation<br/><i>own effort</i>"]
  S2["STAGE 2<br/>National intelligence layer<br/>+ read-only seam analysis<br/><i>own effort, national data</i>"]
  S3["STAGE 3<br/>Multi-state<br/>workspaces<br/><i>needs state partners</i>"]
  S4["STAGE 4<br/>Inter-state<br/>coordination<br/><i>needs states + host</i>"]
  S5["STAGE 5<br/>National intelligence &<br/>institutional adoption<br/><i>needs national mandate</i>"]
  S1 -->|"state profile reproduces<br/>Karnataka byte for byte"| S2
  S2 -->|"tier-1 national release<br/>+ seam map published"| S3
  S3 -->|"two states live<br/>on one engine"| S4
  S4 -->|"first joint corridor<br/>project signed"| S5
  classDef own fill:#e8f5e9,stroke:#2e7d32
  classDef partner fill:#fff8e1,stroke:#b7791f,stroke-dasharray:5 5
  class S1,S2 own
  class S3,S4,S5 partner
```

**What the picture says.** Stages 1 and 2 are in our hands. Stages 3 to 5 begin only when a partner commits, and each arrow names the test that must pass before moving on. This is a sequence of dependencies, not a calendar.

### 10.2 Stage by stage

#### Stage 1: Strengthen the Karnataka foundation

| | |
|---|---|
| **Delivers** | A Karnataka platform whose state-specific facts live in a **state profile**, whose plans are portable **scenario files**, and whose sources form a complete, licence-classed catalogue |
| **Already exists** | Deterministic engine with parity (156/156); source register (88 rows); provenance hashes; never-overwrite builders; status vocabulary; decision file |
| **To develop** | State profile extraction (behaviour unchanged, proven byte for byte); scenario file export, import and headless rerun; licence class per source; the evidence passport schema; a written national concept dictionary (first version from what Karnataka already uses); validation status shown beside plans and forecasts |
| **External partnerships** | None |
| **Dependencies** | None beyond our time. Items 1–3 of the existing roadmap's priority list |
| **Outcome** | "Karnataka is now *an instance* of the platform, not the platform." |

#### Stage 2: Build the national intelligence layer

| | |
|---|---|
| **Delivers** | National ingestion of the sources that are already national; the geography spine; tier-1 comparable indicators for all states and UTs; a **read-only seam map** on national highways; the first national release with evidence passports |
| **Already exists** | National BEE rows (39,641, all India) and VAHAN registrations by office and month for all states (S24, S27), with state reconciliation and anomaly flagging (`national.py`); LGD district codes (S06); corridor chainage and spacing method (Karnataka) |
| **To develop** | National adapters and scheduling (VAHAN via India Data Portal, BEE snapshots, LGD, OSM national highways, WorldPop India); geography spine keyed on LGD; comparability ladder and peer-group method; the national corridor registry; seam analysis; change detection between snapshots |
| **External partnerships** | None required. A written confirmation from BEE on bulk reuse with acknowledgement is advisable before a public release |
| **Dependencies** | Stage 1 profile and passport; licence classes |
| **Outcome** | A national picture that **refuses to mislead**, and a seam map that makes the coordination case visible |

#### Stage 3: Enable multi-state deployment

| | |
|---|---|
| **Delivers** | A second state, then a third, running in its own workspace on the same engine. Server-side plans, roles (viewer, planner, approver) and append-only decision records |
| **Already exists** | The engine and every module; the Karnataka profile (after Stage 1); a list of what a state must supply (existing roadmap, Stage 3) |
| **To develop** | Hosted deployment with authentication and roles; per-state bundles; state onboarding kit (source catalogue template, concept-mapping review, profile checklist); state-specific policy and tariff encoding |
| **External partnerships** | **I**: each new state's nodal agency and transport department (office-to-district mapping, policies); its DISCOMs (boundaries at minimum); a government-approved host and its security review |
| **Dependencies** | A partner state; hosting approval; Stage 2 spine |
| **Outcome** | Proof that a new state needs **data and a profile, not new software** |

**Choosing the next state.** Prefer a Karnataka neighbour on a shared national corridor, with a published office-to-district mapping and an active nodal agency. That makes Stage 4 testable. Telangana is kept out of this repository by project rule; it has a separate project.

#### Stage 4: Introduce inter-state coordination

| | |
|---|---|
| **Delivers** | The coordination space: coordination requests, joint corridor projects with version pinning and two-key signing, the agency routing map, shared evidence, milestones and escalation |
| **Already exists** | Plan comparison (`compare-mode.js`); decision file; scenario hashes; the seam map (Stage 2) |
| **To develop** | Corridor project records; request and response workflow; signing; change-flagging when a pinned plan is revised; agency map with territory layers; escalation rules agreed with participants |
| **External partnerships** | **I**: at least two participating states; a neutral host or convenor (a national body, or the states jointly); utilities that agree to receive routed questions |
| **Dependencies** | Two live state workspaces (Stage 3); roles and records |
| **Outcome** | The first **joint corridor project**, signed by two states, each still owning its own plan |

#### Stage 5: National intelligence and institutional adoption

| | |
|---|---|
| **Delivers** | National monitoring of plans against delivery; national policy and funding scenarios (F5, F6); tier-2 benchmarking for most states; integration with national systems where agreed |
| **Already exists** | Methods for scenario comparison, costing under scheme rules and the forecast archive (Karnataka) |
| **To develop** | National views over many states; status intake connected to a real feed; plan-to-delivery matching; national forecast register |
| **External partnerships** | **I**: a national host with a mandate (a ministry, BEE, NITI Aayog or a designated centre, on the German model); PM E-DRIVE / Unified Hub data access; possibly a data exchange with the GatiShakti platform |
| **Dependencies** | Several states on the platform; agreed data access; institutional ownership of records |
| **Outcome** | A national planning and coordination platform **owned by institutions**, with its method open and its results reproducible |

---

## 11. Today versus proposed, at a glance

| Area | Today | Proposed |
|---|---|---|
| Geography | Karnataka only; the engine cannot see across the border | All states and UTs on one geography spine; cross-border corridors |
| Engine | One deterministic engine, browser = Python (**W**) | Same engine, one version, many state profiles |
| State specifics | Spread through code and configuration | One state profile per state, as data |
| Data pipeline | Per-source builders with hashes and manifests (**W**, Karnataka) | One national pipeline with adapters, concept mapping, evidence passports and change watching |
| National intelligence | Thin state table: BEE rows and registrations with an anomaly flag (**L**) | Tiered, peer-grouped benchmarks with evidence passports |
| Planning | Budgeted, reproducible Karnataka plans (**L**: holdout fails) | The same planner in every state; plans as portable, comparable scenario files |
| Corridors | 213 Karnataka corridors, clipped at the border | National corridor registry; seam analysis; joint projects |
| Electricity | Karnataka substation screens; BESCOM boundary and transformers only (**L**) | Agency routing map; utility territories where shared. Never grid approval |
| Records and roles | One browser; no accounts | Hosted roles; versioned plans; append-only joint decision records |
| Delivery status | None; listed ≠ operational | Status intake ready; filled only from a partner feed |
| Partnerships | None | State nodal agencies, utilities, a national host. **All to be sought** |

---

## 12. The platform's distinctive value

1. **It plans, not only maps.** It turns registrations, listed supply, national norms and scheme rules into a budgeted, explained plan that every state can run on its own evidence.
2. **It joins plans where states meet.** The seam between two compliant state plans becomes visible and becomes a shared project, while every state keeps sole control of its own plan.
3. **It compares states honestly.** The rules of comparability are part of the data: no composite rank, no comparing unlike things, evidence shown beside every number.
4. **It can be checked.** Every plan, benchmark and joint commitment can be rerun to the same result. Governments disagreeing about numbers can settle it by rerunning, not by arguing.
5. **It is honest about what it does not know.** Operating status, grid capacity and land availability stay "unknown" until an institution supplies evidence. The platform shows which institution could close each gap.

---

## 13. Risks and boundaries

| Risk | Why it matters | How the strategy handles it |
|---|---|---|
| **Overstating maturity in a demonstration** | Evaluators may read a proposed feature as built | Maturity labels on every tile; illustrative neighbour data labelled on every screen; P/F/I never shown as live |
| **No partner commits** | Stages 3–5 depend entirely on institutions | Stages 1–2 deliver standalone value: a stronger Karnataka platform and an honest national layer |
| **States see benchmarking as a threat** | Rankings provoke resistance | No single rank; peer groups; states review their numbers before release |
| **Data agreements cover use but not reuse** | Status or utility data may be usable only for one purpose | Licence class and audience rules on every layer |
| **Validation is weak** | The planner holdout fails; forecast intervals under-cover | Show both; position plans as candidates for verification; score forecasts as actuals arrive |
| **Grid proximity mistaken for feasibility** | Could lead to unbuildable plans | Interface rule: proximity is not capacity; routing is not approval |
| **National schemes change** | NEVI's 2025 suspension shows how quickly a programme can change | Scheme rules as replaceable configuration; the platform does not depend on one scheme |
| **Privacy** | Vehicle- or owner-level data would bring legal duties (DPDP Rules 2025; MoRTH data-sharing policy) | Aggregates only; no vehicle- or owner-level data, by design |

**What this document does not claim.**
- No state other than Karnataka has been modelled.
- No data-sharing agreement, partnership or mandate exists.
- No listed charger is known to be operating.
- No grid feasibility has been assessed anywhere.
- The national examples (NH-48, the seam illustration) are illustrations, not computed results.

---

## 14. Turning this document into the prototype section

Each diagram was drawn to become one interactive visual. All of them follow the maturity encoding at the top of this document.

| Diagram | Prototype visual | Interaction |
|---|---|---|
| 2.1 One platform, many states | Opening infographic | Hover a layer to see what exists (W/L) and what is proposed (P/F/I) |
| 4.2 The national data pipeline | Animated nine-step flow | Click a step to follow the BEE example (4.8) through it with real numbers |
| 5.3 Comparability ladder | Three-rung ladder | Drop an indicator onto the ladder to see why it sits on that rung |
| 6.4 Coordination workflow | Step-through story | Play the seam-to-signature sequence with clearly illustrative neighbour data |
| 8 National platform architecture | Layered architecture | Tiles carry maturity labels; W/L tiles link to the live Karnataka views |
| 10.1 Roadmap | Five-stage path | Each stage opens its "exists / develop / partner / outcome" card |

---

## 15. Sources

### Primary and official

- **[NLL]** Nationale Leitstelle Ladeinfrastruktur: planning tools: https://nationale-leitstelle.de/en/planen/; TOOLBox: https://nationale-leitstelle.de/en/tools-analysen/toolbox/; StandortTOOL description: https://nationale-leitstelle.de/en/?p=3177; charging infrastructure stock and expansion: https://nationale-leitstelle.de/en/bestand-ausbau/ladeinfrastruktur-fuer-pkw/
- **[AFIR]** Regulation (EU) 2023/1804 on the deployment of alternative fuels infrastructure (consolidated): https://eur-lex.europa.eu/eli/reg/2023/1804/2026-01-08/eng
- **[AFIR-DATA]** Commission Implementing Regulation (EU) 2025/655 (data specifications; DATEX II; applies from 14 Apr 2026): https://eur-lex.europa.eu/eli/reg_impl/2025/655/oj/eng; Delegated Regulation (EU) 2025/645 (common API requirements): https://eur-lex.europa.eu/eli/reg_del/2025/645/oj; NLL, charging infrastructure in the EU context: https://nationale-leitstelle.de/en/charging-infrastructure-in-the-eu-context/
- **[TENT]** EUR-Lex summary of the TEN-T guidelines (Regulation (EU) 2024/1679): https://eur-lex.europa.eu/EN/legal-content/summary/eu-guidelines-for-developing-the-trans-european-transport-network.html; Commission Decision (EU) 2024/2383 designating European Coordinators: https://eur-lex.europa.eu/eli/dec/2024/2383/oj
- **[AFDC]** US DOE Alternative Fuels Data Center, station data: https://afdc.energy.gov/stations/about; NREL station API: https://developer.nrel.gov/docs/transportation/alt-fuel-stations-v1/all; EVI-Pro Lite API dataset: https://www.osti.gov/dataexplorer/biblio/dataset/1855624
- **[NEVI]** FHWA, NEVI Formula Program: https://www.fhwa.dot.gov/bipartisan-infrastructure-law/nevi_formula_program.cfm; Joint Office, all state plans approved: https://driveelectric.gov/news/state-plan-update; NEVI annual report 2023–2024 (EV Alternative Fuel Corridors over 81,000 miles): https://driveelectric.gov/files/nevi-annual-report-2023-2024.pdf. The February 2025 suspension memo is reported on state DOT pages (for example https://udotinput.utah.gov/evplan); verify its current status with FHWA before citing.
- **[PMED]** MHI, *Operational Guidelines for Deployment of EV Public Charging Stations under the PM E-DRIVE Scheme*, 26 Sep 2025 (National Unified Hub; BHEL as PIA; Annexure C): https://pmedrive.heavyindustries.gov.in/docs/policy_document/EV%20PCS%20operational%20guidelines_F.pdf
- **[PIB-PMED]** PIB (MHI), PM E-DRIVE charging guidelines: Rs 2,000 crore; 22,100 / 1,800 / 48,400 chargers: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2200851
- **[MHI-RS]** MHI, Rajya Sabha unstarred question 1527 (Dec 2025), National Unified Hub and app under development: https://www.heavyindustries.gov.in/sites/default/files/2025-12/rsauq_1527.pdf
- **[BEE-EVY]** BEE EV Yatra: https://evyatra.beeindia.gov.in; PIB on CPO registration in the national online database: https://pib.gov.in/PressReleasePage.aspx?PRID=1910392
- **[MOP]** Ministry of Power, *Guidelines for Installation and Operation of EV Charging Infrastructure-2024*, 17 Sep 2024 (held as S33; clauses 11(1)(a)–(c): 1 km urban grid, 20 km highway spacing, 100 km for long-range and heavy-duty): https://beeindia.gov.in/sites/default/files/Guidelines%20and%20Standards%20for%20EVCI%20dated%2017-09-2024_compressed.pdf
- **[IEMI]** NITI Aayog, *India Electric Mobility Index 2025*: https://www.niti.gov.in/sites/default/files/2026-09/India-Electric-Mobility-Index-IEMI-2025.pdf
- **[EAMRIT]** NITI Aayog e-AMRIT: https://e-amrit.niti.gov.in/about-the-portal
- **[NDAP]** NITI Aayog, National Data and Analytics Platform (RFP and description): https://www.niti.gov.in/index.php/whats-new/rfp-development-and-operation-national-data-and-analytics-platform-ndap
- **[LGD]** Local Government Directory datasets on data.gov.in (monthly update): https://www.data.gov.in/resource/local-government-directory-lgd-states
- **[PMGS]** PIB backgrounder, PM GatiShakti National Master Plan: https://pib.gov.in/PressReleasePage.aspx?PRID=2322164; NeGD case study: https://negd.gov.in/wp-content/uploads/2025/11/Ready-to-publish-PM-Gati-Shakti-NMP-Case-Study-Final-Draft-01-10-2025-1.pdf
- **[CTU]** Ministry of Power, Central Transmission Utility: https://powermin.gov.in/en/content/central-transmission-utilityctu; transmission overview: https://powermin.gov.in/en/content/transmission

### Secondary (verify before quoting on a slide)

- **[GRID]** POSOCO renamed Grid Controller of India Ltd, 2022; it operates the NLDC and five RLDCs: https://powerline.net.in/2022/11/15/posoco-is-now-grid-controller-of-india-limited/
- PM GatiShakti State Master Plan portals developed by BISAG-N: https://theprint.in/india/modi-govt-scheme-a-hit-among-states-theyre-using-mapping-data-to-plan-infra-gati-shakti-style/1317260
- AFIR 60 km charging-pool spacing on TEN-T roads, as summarised by the European Environment Agency: https://www.eea.europa.eu/en/analysis/publications/sustainability-of-europes-mobility-systems-2026/energy-infrastructure

### Repository evidence

`EV_INFRA_SCALABILITY_ROADMAP.md`, `ARCHITECTURE.md`, `PRODUCT_ROADMAP.md`, `CLAUDE.md`, `PROJECT_RULES.md`, `configs/source_register.csv`, `configs/prediction_engine.json` (`norms`), `outputs/prediction/national_indicators.json`, `outputs/prediction/proposal_export.csv`, `outputs/dynamic/parity_report.json`, `src/evinfra/prediction/` (`national.py`, `supply.py`, `gaps.py`, `planner.py`), `src/modules/compare-mode.js`, `src/modules/decision-file.js`.
