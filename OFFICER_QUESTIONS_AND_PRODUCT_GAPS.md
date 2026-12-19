# Officer questions and product gaps

**What this is.** An independent analysis of what a Karnataka State Nodal Officer for EV charging should be able to ask the platform, how well it answers today, and how to make routine answers effortless.

**Date and scope.**
- Written 2026-12-11. Analysis only: no code, parameters or frontend were changed.
- Sources read:
  - `questions.md`;
  - the official problem statement (`MIH_PS_1_compressed.pdf`, Challenge 1);
  - `reports/FRONTEND_PARAMETER_AUDIT_2026-12-11.md` (70 controls);
  - `PARAMETER_REGISTER.md`;
  - `reports/OUTSTANDING_SHORTCOMINGS.md`;
  - `reports/PHASE1_REMAINING_INTEGRATION_2026-12-11.md`;
  - `reports/voltplan_prd.md`;
  - the deep-scan research report (`docs/reference/…Deep-Scan_Report_Rev3.md`);
  - `outputs/prediction/*` (including the 60-column `proposal_export.csv`);
  - the engine code where a capability had to be confirmed.

**How the numbers are used.** Every number quoted is from those files at the default ("baseline") run. Where a capability depends on data the project does not hold, this report says so.

**A caution on the institution.** The problem statement names MHI, ICAT and "state governments", not a State Nodal Officer. The officer's duties below come from the PM E-DRIVE and MoP framing in the research report (proposal preparation, site justification, demand mapping). They are a working model to validate with the actual nodal agency, not a documented mandate. Nothing here assumes powers the officer may not have, such as directing an ESCOM or allotting land.

---

## 1. Executive summary

**1. The engine is ahead of the product.** The engine already computes most of what an officer needs:
- the requirement;
- the gaps;
- region states and decision dates;
- a budget-feasible ranked portfolio with a marginal gain per site;
- the subsidy split;
- grid and land context;
- stability frequencies.

But it exposes this as a 70-control, five-phase calculation. An officer asks in **outcomes** ("₹10 crore for Mysuru", "100 stations", "every district gets some"). The engine accepts **mechanisms** (family weights, capacity models, service standards). The main gap is translation, not computation.

**2. Five inputs answer about 90% of routine questions.** Those inputs are:
- **Area:** state, district, ESCOM, town or corridor.
- **Money or target:** a ₹ amount, a number of sites, or a coverage goal.
- **Priority:** best value, fair spread, or highway first.
- **By when:** the sanction year, defaulting to the PM E-DRIVE window.
- **Site rules:** any eligible premise, public land first, or public land only.

Everything else can be a named, documented preset, or computed automatically. The 99% target in the brief is reachable only if "routine" means the ten core scenarios in section 4. Some questions need data the project does not hold, such as grid headroom, land title, operating status, project milestones and constituency boundaries. No workflow simplification will answer those, and the product must say so plainly.

**3. Three cheap engine-level facts unlock most of the simplification.**
- **One run answers every budget.** The planner is lazy greedy on gain per rupee, so its ranked list is (almost) nested. A single run yields the whole "what does each extra crore buy" curve. That curve answers:
  - "₹X buys what?";
  - "top N sites";
  - "what drops at −20%";
  - "minimum money to reach Y".
- **Scoping by area is mostly a filter.** Candidates already carry `census_code`, `escom`, `escom_section`, `ulb` and `kiadb_estate`. Running the planner on a district or an ESCOM is mostly a candidate filter plus a gap filter. The exceptions are demand, which is only at the 29 RTO-based units, and corridors that cross area boundaries.
- **Robustness is already computed.** `stability_selection_frequency` exists per site. It can become the officer's "safe to sanction" signal with no new modelling.

**4. Capability today.** Of the 62 prioritised questions in section 3:
- about 20 are answerable now, but only by an analyst who knows the controls;
- about 25 are partly answerable;
- about 17 are not answerable, because data or functions are missing.

The biggest missing *functions* (not data) are:
- planning within a chosen area or ESCOM;
- target mode ("100 sites", "80% of settlements");
- a district-wise allocation table;
- automatic plan comparison;
- a proposal pack;
- a record of officer decisions;
- evaluating a list submitted by someone else.

**5. The most valuable capability beyond a dashboard is defensibility at the moment of decision.** Each answer should carry four things:
- a one-line verdict;
- the closest alternative and why it lost;
- whether the answer survives the uncertain assumptions;
- the specific field checks and referrals still needed, grouped by the agency that must act.

That converts the platform from "a model the officer must explain" into "a file note the officer can sign".

**6. Recommendation.** Build the guided workflow on top of the existing engine before adding any further parameters or datasets. Keep the five-phase workspace intact as the "analyst view" for audit and expert review.

---

## 2. Who asks, when, and in what form

Questions arrive through a small number of administrative channels. The channel decides the form the answer must take, so it is the right way to design the product.

| Channel | Typical trigger | What the officer must produce | Time available | Implication for the product |
|---|---|---|---|---|
| **Scheme proposal** (PM E-DRIVE or a state scheme) | Call for proposals; allocation letter | Site list with categories, costs and justification | Weeks | One-click proposal pack; site-level evidence; subsidy compliance |
| **Budget cycle** | Finance department; budget speech commitments (S58: 1,250 stations, ₹777 crore, announced only) | A district-wise ₹ requirement and a phasing | Weeks | Allocation table; multi-year phasing; low/central/high |
| **Senior review** (Secretary, Minister, Chief Secretary) | Review meeting | 1–2 pages: status, gaps, plan, risks | Days | Auto-generated brief; headline numbers with confidence |
| **Legislative and RTI questions** | Assembly or Parliament question; RTI | A short factual answer about a district or constituency | Days, under a hard deadline | Fast factual look-up; a "which number to quote" reconciliation |
| **Interdepartmental coordination** | ESCOM, KSRTC, ULB, KIADB, PWD | A list of sites needing each agency's action | Ongoing | Referral lists grouped by agency |
| **External proposals** | A charge-point operator (CPO), an oil-marketing company (OMC), an ESCOM or a public representative proposes sites | Accept, reject or modify, with reasons | Days | Score a submitted list against the optimum |
| **Monitoring** | Quarterly review | Progress against plan | Recurring | Needs milestone data that is **not held** |

**Note:** the legislative channel and the external-proposal channel are not in `questions.md`. Both are frequent in government practice and both need fast, defensible answers.

---

## 3. The officer question universe (prioritised)

**Priority key**
- **P1:** asked repeatedly; drives money or a file decision.
- **P2:** common in reviews.
- **P3:** occasional or analytical.

**Status key** (today, through the existing interface)
- ✅ answerable;
- ◐ partly answerable, or only by an expert;
- ✗ not answerable.

Questions are grouped by the **decision being made**, not by data layer. Each group lists its branching variants: the same question with a different area, money, target or constraint. Gaps are described in section 4.

### Q-A. "What is the situation?" (status and evidence)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| A1 | How many public charging points or locations does [area] have, by type (car-fast, car-AC, 2W/3W)? | P1 | ◐ | Supply is held: 6,377 listed sites. It is unit-level and point-level; there is no area-filtered summary card. |
| A2 | **Which number do I quote?** MoP 6,097 stations, MHI 6,096, BEE 8,246 KA rows, OMC 2,400 installed / 2,039 operational, our 6,377 sites. | **P1** | ✗ | This is not in `questions.md`. Every number is in the repo, but nothing reconciles them on one screen. It is a top legislative and RTI risk. |
| A3 | How many EVs are registered in [area], by segment, and how fast is that growing? | P1 | ◐ | Available per RTO and unit. "District" is a unit approximation, and an RTO is not a district. |
| A4 | Ratio of EVs to public chargers in [area], compared with the state and peer districts. | P2 | ◐ | Both sides exist, at unit level. It is not shown as a ranked comparison. |
| A5 | How reliable is the charger count? How many are verified or working? | P1 | ◐ | Source grades and lifecycle exist. Operating status for individual sites does not exist. |
| A6 | What fraction of people and settlements are more than 10 km from a car charger? | P1 | ✅ | 52%, 26.8 million people. The 10 km distance is a configurable threshold. |

### Q-B. "Where is it worst?" (diagnosis and priority)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| B1 | Which 10 districts need intervention first, and why? | **P1** | ◐ | Region states and decision dates exist per unit. There is no single ranked list giving a reason per row. |
| B2 | Which highway stretches have no fast charger within the spacing norm? Named by NH/SH number and km. | P1 | ◐ | 605 gap segments, each carrying `corridor` (e.g. NH373), `gap_km`, midpoint district and sites needed. There is no sortable corridor list on screen. |
| B3 | Which towns have 1 km urban squares with no charger? | P2 | ✅ | Urban gap cells; the urban definition is selectable. |
| B4 | Which districts will run short first (shortage month) and when must we sanction (decision month)? | **P1** | ◐ | Computed per unit. It is shown on the map but not as a dated action list. |
| B5 | Where is the gap market-led (the private sector will build anyway) and where does it need public money? | P2 | ✗ | No data on CPO pipelines. Listing growth by area over time would help, but no snapshots over time exist. |
| B6 | Which industrial estates and transport hubs lack nearby charging? | P2 | ◐ | KIADB estates and K-GIS hubs exist as context. There is no "hub without charger" query. |
| B7 | Where does a single charger serve a whole town (single point of failure)? | P3 | ◐ | Computed for the redundancy pool; not surfaced as an answer. |

### Q-C. "How much is needed?" (requirement)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| C1 | How many new car-capable sites does Karnataka (or district X) need by [year]? | **P1** | ◐ | Statewide 1,942 by Dec 2027 (norm-bound). By district: unit-level. Note that 2027-12 is beyond the validated 12-month horizon (audit M6). |
| C2 | What does the requirement look like under low, central and high adoption? | P1 | ◐ | P10/P50/P90 exist. Intervals under-cover (64–68% against an 80% target), so "high" is not a safe upper bound. |
| C3 | How much of the requirement comes from norms (highway and town) and how much from energy demand? | P2 | ✅ | 1,224 corridor + 718 urban against 412 energy-driven. Very useful for defending the number; it should be the headline explanation. |
| C4 | How much money does the full requirement cost, with the central and state shares? | **P1** | ◐ | Unit cost × count is computable. There is no "cost of the requirement" output that shows the subsidy split. |
| C5 | Does the announced target (for example the 1,250 stations in the budget speech) meet the need? Where should those 1,250 go? | **P1** | ✗ | Not in `questions.md`. It needs target mode (a fixed number of sites) and a comparison of announcement and requirement. |
| C6 | 2W/3W requirement | P2 | ◐ | The light-EV state is "Unknown" in 27 units: listed light-EV capacity cannot carry the demand even at 24 hours a day. The product must not present a light-EV build number as reliable. |
| C7 | Requirement in 2030 and beyond | P3 | ◐ | Computable; outside the validated forecast range and must be labelled as a scenario. |

### Q-D. "Where exactly should we build?" (siting)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| D1 | With ₹X for [area], which sites, at what cost, and what coverage do we gain? | **P1** | ◐ | ₹X statewide: ✅. For a district, ESCOM or town: ✗ (no area scope). Locking and excluding sites works around this, but is not practical. |
| D2 | Which N sites, if we can do only N? | **P1** | ✗ | No target mode. It is derivable from `rank`, but the per-site budget split (verification, redundancy) muddles it. |
| D3 | Every district must get at least K sites: what is the best plan, and what does the floor cost? | **P1** | ◐ | `plan.floor` exists (frontend only). The cost of the floor compared with no floor is not reported. |
| D4 | Allocate ₹X across districts: how much does each get, and why? | **P1** | ✗ | The plan implies an allocation (planned spend per unit as a map colour). There is no allocation table, no comparison with alternative allocation rules (equal, per EV, per capita, per gap), and no "why". |
| D5 | Show only sites on public land or public premises. | P1 | ✅ | `land.screen` and K-GIS premises (S69). Ownership is not availability. |
| D6 | Why this site and not that one? | **P1** | ◐ | Site cards hold the evidence (60 export columns). A head-to-head "A versus B" comparison does not exist. |
| D7 | Upgrade an existing site or build a new one? | P2 | ✗ | Upgrade is not a decision option. The planner only adds new sites. |
| D8 | Which sites are robust, that is, chosen whatever the assumptions? | **P1** | ◐ | `stability_selection_frequency` and `stability_class` exist in the export. They are not used as a filter or badge in the workflow. |
| D9 | Which bus terminals and depots should host public chargers? | P2 | ◐ | 989 K-GIS premises; K-GIS candidates are off by default. Bus depots are also e-bus charging sites; conflicts with e-bus grid load are not checked. |
| D10 | Plan along one corridor (for example Bengaluru–Mysuru), N sites both ways. | P2 | ✗ | No corridor scope. Gap segments carry the corridor name, so a filter is feasible. |
| D11 | Sites in my constituency or taluk | P2 | ✗ | No assembly-constituency or taluk boundaries are verified as held. Needs data acquisition. |

### Q-E. "What does the money buy?" (budget)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| E1 | What does each additional ₹10 crore buy (sites, settlements, highway km)? | **P1** | ◐ | Needs repeated runs. It could be one curve from the ranked list. |
| E2 | Budget cut by 20%: which sites drop? Budget +₹20 crore: which come in? | **P1** | ◐ | Only by comparing two saved scenarios by hand. |
| E3 | Minimum money to bring 80% of settlements within 10 km, or to close all corridor gaps | **P1** | ✗ | No target-to-budget inversion. |
| E4 | Central share against state share against operator share | **P1** | ◐ | The A/B/C split is modelled per site. There is no portfolio-level "state must find ₹Y" summary. |
| E5 | Is the Category A 20% cap respected? | P2 | ✅ | It is enforced (19.5% at default). |
| E6 | Cost per settlement or per person reached, compared across plans | P2 | ◐ | Computable from KPIs; not shown. |

### Q-F. "Is it fair, and can I defend it?" (equity and justification)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| F1 | Efficiency-first against fair-spread: what is gained and lost, by district? | **P1** | ◐ | Both modes exist. Only a two-scenario map diff compares them; there is no district gain and loss table. |
| F2 | Why does District A get more than District B? | **P1** | ✗ | No allocation explanation. |
| F3 | Which districts get nothing, and why? | P1 | ◐ | Visible on the map; the reason is not stated. |
| F4 | Urban versus rural split of spend | P2 | ◐ | Urban cells and settlements exist; no split is reported. |
| F5 | Aspirational, backward or hill districts: are they treated fairly? | P3 | ✗ | No such classification is held. Do not invent one. |

### Q-G. "Can it actually be built?" (feasibility and coordination)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| G1 | Which planned sites are near a KPTCL substation, BESCOM transformer or 11 kV cable? | P1 | ✅ | Distances are held (BESCOM only for distribution assets). Proximity is not capacity. |
| G2 | For each ESCOM, the list of sites to send for a feasibility study | **P1** | ◐ | `escom` and `escom_section` are on every site. There is no grouped referral export. CESC has no sections. |
| G3 | For each land-owning agency (KSRTC, railways, metro, ULB, KIADB, government department), the list of sites needing consent | **P1** | ◐ | Premise kind and parcel data exist. There is no grouped export, and ownership is not consent. |
| G4 | Which sites have the fewest identified constraints (so do them first)? | P1 | ◐ | Can be composed from the screens; no composite "readiness" view exists. |
| G5 | Grid headroom or augmentation needed at site X | P1 | ✗ | No headroom data. ESCOM input is needed. |
| G6 | Is the land legally available? | P1 | ✗ | No title or encumbrance data. Must not be claimed. |
| G7 | Expected connection time | P2 | ◐ | KERC SoP legal maxima (7/15/30 days) and the programme lead time exist. These are not observed times. |
| G8 | Is this site already sanctioned under FAME-II, PM E-DRIVE or an OMC programme (double funding)? | **P1** | ✗ | Not in `questions.md`. There is no sanctioned-site list. This is an audit-critical check. |

### Q-H. "When and in what order?" (phasing)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| H1 | Phase 1 against Phase 2 sites; split across financial years | **P1** | ◐ | Decision dates per unit plus the site rank could yield phases. There is no phasing output. |
| H2 | Can we sanction and commission before the scheme deadline? | **P1** | ◐ | Lead time 24 months (12/24/36). The research report cites PM E-DRIVE claims closing 31 Dec 2027; it should be checked against the current guideline. Not compared automatically. |
| H3 | Which units must decide this quarter? | P1 | ◐ | Decision month per unit exists. There is no "due now" list. |
| H4 | Progress: sanctioned, tendered, commissioned, delayed | P1 | ✗ | No project records (G2–G4 blocked). |

### Q-I. "Is it worth it financially?" (viability)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| I1 | Capex per site and in total; grid cost share | P1 | ✅ | ESCOM SR 2025-26 estimate; the 0.5 km line extension is assumed. |
| I2 | Utilisation, revenue and payback of site X | P2 | ✗ | No utilisation data. The calculator is illustrative and not linked to the planner. |
| I3 | Which sites are likely to need operating support (low expected use)? | P2 | ◐ | Implied utilisation D/N exists at unit and class level, not at site level. |

### Q-J. "Respond to someone else's proposal" (new channel)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| J1 | A CPO, OMC or ESCOM submits 50 sites. How good is this list compared with the best list for the same money? | **P1** | ✗ | Not in `questions.md`. The engine can score any set (gain function), but there is no way to load a list. |
| J2 | A public representative asks for a charger at a place. Does it rank, and what would it displace? | P2 | ◐ | Locking a site works and the plan drops one other. Not presented as an answer. |
| J3 | Do these proposed sites duplicate existing chargers? | P1 | ◐ | 100 m matching exists for candidates; it is not available for an external list. |

### Q-K. "Is the evidence good enough?" (confidence)

| ID | Question | Priority | Status | Note |
|---|---|---|---|---|
| K1 | Which numbers are observed, which estimated, which assumed? | P1 | ◐ | Status labels exist throughout. Not summarised per answer. |
| K2 | Which assumption, if wrong, would change this decision? | **P1** | ◐ | The one-at-a-time sensitivity exists in an analyst tab. It is not attached to an answer. |
| K3 | Which data request to which agency would most improve the plan? | P2 | ◐ | Request drafts exist in `reports/data_requests/`. They are not linked to the sensitivity. |
| K4 | Did the planner work in the past (backtest)? | P3 | ✅ | Honest answer: the pre-registered recall test **fails** (1.47 against 1.50). This must be visible, not buried. |

---

## 4. Branching: how the questions combine

Almost all P1 questions are one sentence pattern:

> **"In [AREA], with [MONEY or TARGET], prioritising [PRIORITY], by [WHEN], under [SITE RULES], what should we do, and how sure are we?"**

| Slot | Routine values | Branches the officer actually uses |
|---|---|---|
| AREA | Karnataka · district · ESCOM · town (ULB) · corridor · several of these | "Mysuru only"; "three north Karnataka districts"; "BESCOM area"; "NH-275"; "all ULBs over 1 lakh population" (needs a ULB population source; not verified as held) |
| MONEY / TARGET | ₹ amount · number of sites · coverage goal | "₹10 crore"; "100 sites"; "80% of settlements within 10 km"; "close all NH gaps"; "the announced 1,250" |
| PRIORITY | best value · fair spread · highway first | Plus "minimum K per district"; "at least one per taluk" (no taluk data) |
| WHEN | this sanction cycle · by 2027 · by 2030 | Low/central/high growth |
| SITE RULES | any eligible · public land first · public only | Exclude named sites; must include named sites; exclude a grid-constrained area |

**Ten core scenarios** (the backbone of the product). These overlap with `questions.md` §3 but are restated here as slot fillings so that one workflow serves them all:

| # | Scenario | AREA | MONEY / TARGET | PRIORITY | RULES | Extra output |
|---|---|---|---|---|---|---|
| S1 | Budget to sites | district | ₹ | best value | any | Cost curve |
| S2 | Fixed number | state | N sites | best value | any | What site N+1 would add |
| S3 | Statewide allocation | state | ₹ | fair spread + floor | any | District allocation table |
| S4 | Target to budget | state or district | coverage goal | best value | any | Minimum ₹, then the site list |
| S5 | Announcement check | state | N = announced | best value | any | Requirement against announcement |
| S6 | Public-land plan | district | ₹ | best value | public only | Shows the cost of the restriction |
| S7 | Highway plan | corridor | N or ₹ | highway first | any | Corridor km closed |
| S8 | Proposal review | as submitted | the submitted list | — | — | Optimum for the same money, side by side |
| S9 | Budget change | inherited | ±% | inherited | inherited | Sites in and out |
| S10 | Phasing | inherited | ₹ per year | inherited | inherited | Year-wise lists against the deadline |

---

## 5. Current capability against the core scenarios

| Scenario | Engine can compute it? | Interface exposes it? | Missing piece | Effort class* |
|---|---|---|---|---|
| S1 District budget | Partly: the planner is statewide | No | Area scope (filter candidates and gaps; demand stays at unit level) | Medium |
| S2 Fixed N | Yes (`rank`) | No | Target mode: stop at N; report the per-site budget used | Small |
| S3 Allocation | Implied by the plan | Map colour only | Allocation table, alternative allocation rules, explanation per district | Medium |
| S4 Target to budget | Yes, by search over the budget curve | No | Budget curve plus inversion | Small–medium |
| S5 Announcement | Yes (S2 + C1) | No | Comparison card | Small |
| S6 Public land | Yes (`land.screen`) | Yes, buried in Phase 4 | Preset; report the "cost of restriction" against an unrestricted plan | Small |
| S7 Corridor | Partly | No | Corridor scope (segments already carry the corridor name) | Small–medium |
| S8 Proposal review | Gain function exists | No | List upload (CSV of lat/lon); match; score against the optimum | Medium |
| S9 Budget change | Yes (two runs) | Manual saved-scenario comparison | Automatic ±20% companion runs, in/out list | Small |
| S10 Phasing | Partly (dates per unit, site rank) | No | Year buckets by decision date and rank under yearly budgets | Medium |

\* Effort class is a relative judgement from reading the engine, not an estimate in days.

**Answers the engine cannot give at all** (data missing; section 8):
- grid headroom (G5);
- legal land availability (G6);
- operating status and uptime (A5, partly);
- utilisation and revenue (I2);
- the sanctioned and installed project register (G8, H4);
- constituency and taluk geography (D11);
- CPO pipelines (B5).

---

## 6. Recommended simplified workflow

### 6.1 One entry point: "Ask a planning question"

Replace "five phases × 70 controls" as the *first* screen with one guided form. The five-phase workspace stays as the analyst view, and every guided answer opens there with one click ("show me how this was computed").

```
┌───────────────────────────────────────────────────────────────┐
│ 1  Where?      [Karnataka ▾]  + add district / ESCOM / town /   │
│                corridor                                         │
│ 2  What limit? (•) Budget ₹[50] crore  ( ) Number of sites [ ]  │
│                ( ) Coverage goal [80% of settlements ≤ 10 km ▾] │
│ 3  Priority?   (•) Best value  ( ) Fair spread  ( ) Highway     │
│                first  [ ] at least [1] site per district        │
│ 4  By when?    [This sanction cycle (to Dec 2027) ▾]            │
│ 5  Site rules? (•) Any eligible ( ) Public land first           │
│                ( ) Public only                                  │
│                                         [ Get recommendation ]  │
└───────────────────────────────────────────────────────────────┘
```

The answer page always has the same six blocks, so the officer learns them once:

1. **The answer in one sentence.** For example: *"₹50 crore funds 622 sites across 27 district units; 3,501 under-served settlements (7.7 million people) gain a car charger within 10 km; 42% of highway gap length is closed."*
2. **Map and site list.** Sites are ranked and carry a robustness badge (from `stability_class`) and a readiness badge (grid/land screens).
3. **District table.** Spend, sites, settlements reached and the remaining gap per district, plus a one-line reason for each.
4. **Automatic comparison.** The same question answered:
   - under the other priority;
   - at −20% and +20% budget;
   - with public land only, if not already chosen.

   Each comparison is a single row of differences. The officer never has to set these up.
5. **How sure.** Observed/estimated/assumed shares of the answer; the 2–3 assumptions that would change it (from the existing one-at-a-time sensitivity); the backtest status.
6. **Next actions.** Field checks, referrals grouped by ESCOM and by land-owning agency, and decision deadlines. These export as annexures.

### 6.2 How the ten scenarios map onto the one form

| Scenario | What the officer enters | What the system does automatically |
|---|---|---|
| S1 | Area = Mysuru; ₹10 crore | Scopes candidates and gaps to Mysuru; runs; attaches the budget curve |
| S2 | Number = 100 | Runs once; takes the first 100 in rank order; reports the ₹ needed |
| S3 | Area = Karnataka; ₹; tick "at least 1 per district" | Runs with the floor; also runs without it; shows the cost of the floor and the district table |
| S4 | Coverage goal | Searches the budget curve for the smallest ₹ meeting the goal; flags if the goal is unreachable with eligible candidates |
| S5 | Number = 1,250 | As S2, plus the requirement card (1,942 at the default) and the share of the requirement met |
| S6 | Rules = public only | Runs restricted and unrestricted; reports what the restriction costs in coverage |
| S7 | Area = corridor | Scopes to segments; priority defaults to highway first |
| S8 | "Review a list" (CSV upload) | Matches to candidates or existing chargers (100 m); scores; runs the optimum for the same ₹; shows the overlap and the difference |
| S9 | Any answer → "what if the budget changes" | Reads the budget curve: sites in and out |
| S10 | Any answer → "phase this" | Splits by unit decision date and rank under annual ₹ caps |

### 6.3 Presets instead of parameters

Bundle the technical controls into **named, documented planning profiles**. The officer chooses at most one, and the answer page names it.

| Profile | When to use | What it fixes (examples) |
|---|---|---|
| **Standard (PM E-DRIVE)**, the default | Routine | The current baseline: evidence parameter sets, P50, layered capacity, MoP spacing 20 km, 10 km access, OSM candidates, KERC timelines, lead time 24 months |
| **Conservative evidence** | When challenged ("are you over-claiming?") | P10 demand, verified-grade supply only, K-GIS urban basis |
| **Prudent capacity** | When asked "will it be enough?" | P90 demand, availability low, higher service standard |
| **Public-land first** | Government premises preferred | K-GIS premises on, land screen on, Category A cap kept |
| **Grid-cautious** | Projects with a tight timeline | Grid screen ≤ 2 km of a substation, BESCOM transformer screen where applicable |

Profiles are compositions of existing parameters, so they add no new modelling. Every profile must show the parameter values it sets, for audit.

---

## 7. What the officer provides and what the system handles

The 70 controls in the parameter audit fall into five groups.

| Disposition | Controls (audit #) | Rationale |
|---|---|---|
| **Officer input (always visible)** | Budget #55; area (new); target (new); priority = one control replacing #56/#57/#58; minimum per district #62; site rules = #53 + #64 (K-GIS on/off); horizon #11, shown as "by when"; lock/exclude #65, with a **reason** field | These express policy or a decision, not a model choice. The audit's M8 shows #56–58 are one idea. |
| **Profile-controlled (hidden, named)** | Forecast quantile #9; supply grades #1; supply set #3; kW level #4; demand set #14 and #15–17; fleet basis #19; capacity scenario #24; capacity model #25; grid basis #50; grid distance #51; DT screen #52; urban basis #37 | They matter, but only as a coherent bundle. Exposing them one by one invites inconsistent mixes. |
| **Agency inputs (separate "Information from agencies" panel)** | Working share #5; fleet additions #21; grid-constrained units #54; grid delay #70; upstream cost #47 when an ESCOM estimate exists; infrastructure edits #6 | These are not opinions but data the officer may *receive*. They need a source, a date and an attachment field so the answer can cite them. |
| **Automatic (no control)** | Verification share #66 and cost #67 (saturates at once: all 56 checks cost ₹5.6 lakh); redundancy share #68 (saturates at about 0.05); Category A cap #63 (a scheme rule: enforce and report); GST #46 (a statutory value); lead time #69 merged with #70 into one "months to working charger", taken from the profile; pressure, capacity-short and rising thresholds #41–45; spatial pooling #22; inventory check #23; region-state assessment month #12 | Either dead range (audit §4.2), a scheme or statutory rule, or a provisional design threshold an officer cannot meaningfully set. |
| **Analyst view only** | Daily km, energy per km, public share, home charging #15–18; retirement #20; service standard #26; vehicle power #27; viability #28; utilisation #29; hours #30; availability #31; compatibility #32; car-charger technology #33; corridor both-sides #35; amenity threshold #36; anchor radius #38; detour #40; interval method #10; segments #13; adoption multiplier #7; family weights #59–61; other funding #48 (until its counter-intuitive behaviour, audit Q3, is fixed); fuel category #49; restricted access #2 | Sensitivity tools. All remain available for audit, but none should appear in a routine answer. |

**Two controls need fixing before they can be shown to an officer**, whatever the disposition:
- **#48 Other public funding.** More money gives fewer sites (audit §4.3).
- **#33 Car-charger technology.** Faster chargers mean fewer sites and no reduction in need (audit M5).

Either can produce an answer that looks wrong in a review meeting.

**Defaults that need a decision by the owner, not by the officer:**
- **Planning horizon.** The default of Dec 2027 is beyond the validated range (M6). Either default to the validated horizon, or keep Dec 2027 (the scheme deadline) with a visible warning on the headline figure.
- **K-GIS premises.** Off by default. They raise the objective (1.229 against 1.175) and reach 679 more settlements, but they are unconfirmed for reuse terms. Recommendation: keep them off in "Standard" and on in "Public-land first".
- **Family weights (1/1/1).** Provisional and unapproved. The product should say "weights pending approval" on every answer until an approving authority is recorded.

---

## 8. Missing capabilities and data dependencies

### 8.1 Missing functions (data already held)

| # | Capability | Answers | Depends on | Priority |
|---|---|---|---|---|
| F1 | Area scope (district by `census_code`, ESCOM, ULB, corridor, multi-select) | D1, D10, S1, S7 | Candidate attributes already held; gap filtering; label that demand stays at unit level | **Essential** |
| F2 | Target mode (N sites; coverage goal) and the budget curve | D2, E1, E3, C5, S2, S4, S5, S9 | Planner rank order; recompute KPIs on prefixes | **Essential** |
| F3 | District allocation table with reasons and alternative allocation rules (equal / per EV / per capita / per gap / optimised) | D4, F1, F2, F3 | Plan output; unit-level demand; district from `census_code` | **Essential** |
| F4 | Automatic companion comparisons (other priority, ±20%, public only) | F1, E2, S6, S9, K2 | Running the engine several times in the browser (already fast) | **Essential** |
| F5 | Answer card (one sentence, confidence, assumptions that matter) | All | Existing KPIs, status labels, sensitivity | **Essential** |
| F6 | Referral and consent lists grouped by ESCOM and section, and by land-owning agency | G2, G3 | `escom`, `escom_section`, premise kind, parcel department | **Essential** |
| F7 | Proposal pack export (site annexure, cost and subsidy split, evidence, conditions, checks before building, decision record) | Scheme proposal channel | `proposal_export.csv` columns, site cards | **Essential** |
| F8 | Decision record: every lock or exclude, with a reason, the officer and a date, kept with the scenario | F2, D6, audit | Scenario save | High-value |
| F9 | Score an external list (CSV upload) | J1–J3, S8 | Gain function; 100 m matching | High-value |
| F10 | Phasing by year under annual budgets and the scheme deadline | H1–H3, S10 | Decision dates, rank, lead time | High-value |
| F11 | Count reconciliation panel (MoP / MHI / BEE / OMC / ours), saying what each counts | A2 | Figures already in the repo | High-value |
| F12 | Site A against site B comparison | D6 | Site records | High-value |
| F13 | Upgrade-versus-new option | D7 | Existing site capacity at class level; upgrade costs (not held: needs a cost source) | Advanced |
| F14 | "Due now" list (units whose decision month is in the current or next quarter) | H3, B4 | Decision dates | High-value (small) |

### 8.2 Missing data (functions cannot fix these)

| # | Data | Answers unlocked | Likely holder | Status in repo |
|---|---|---|---|---|
| D-1 | Feeder, transformer and substation spare capacity | G5, grid screen quality | ESCOMs, KPTCL | Not acquired; request draft needed |
| D-2 | List of sanctioned and installed sites (FAME-II, PM E-DRIVE, OMC, state) with coordinates | G8 (double funding), H4, the supply baseline | MHI, the SNA itself, OMCs | Not acquired; only programme-level totals (S49) |
| D-3 | Project milestones (sanction, tender, energisation, commissioning) | H4, the monitoring channel | SNA, ESCOMs | Blocked (G2–G4) |
| D-4 | Operating status and uptime per charger | A5, reliability | CPOs, the national roaming platform if any | Blocked (C10) |
| D-5 | Session and energy data | I2, utilisation, validating the demand model | CPOs, ESCOM EV-tariff meter data (BESCOM FY24 aggregate only) | Blocked (A14, A15, B14) |
| D-6 | Assembly constituency and taluk boundaries | D11, the legislative channel | Election Commission / KGIS | Not held (none in `data/raw`, `data/processed` or the Phase 1 acquisition) |
| D-7 | Land availability and consent | G6 | Departments, ULBs, KSRTC, KIADB | Blocked (E2): ownership only |
| D-8 | RTO-to-district crosswalk (official) | All district-level demand | Transport Department | Not recovered; units are an approximation |
| D-9 | Notified ULB list with populations | Town-level questions | Urban Development Department | K-GIS ULB polygons held (S68); populations not verified |
| D-10 | Approved planning weights or norms from a competent authority | Defensibility of every plan | The state government | Weights provisional |

**The single most valuable data request is D-2**, the sanctioned-site register. It turns the platform from "plan from scratch" into "plan around what is already committed". It is the only defence against double funding, and the SNA plausibly holds at least part of it already.

---

## 9. Exceptional, high-value product opportunities

These go beyond a dashboard. Each improves a real decision or saves administrative time, and each is buildable mostly from what exists.

1. **The signable answer.** Every answer exports as a one-page file note: the question as asked, the answer, the alternatives considered and why they lost, the assumptions, the evidence status and the pending checks. In government practice the artefact that matters is the note on file, not the screen. *Essential.*

2. **"What would change my mind" on every answer.** Attach the 2–3 parameters whose plausible range would change the recommendation, and say what would change: for example, *"if the forecast is at its P90, 3 more units become Critical; the site list changes by 8%"*. The one-at-a-time sensitivity already exists. *High-value.*

3. **Sanction-safe sites.** Split every portfolio into:
   - sites chosen under every profile (sanction now);
   - sites chosen under most profiles (sanction after the field check);
   - sites chosen only under some profiles (hold).

   `stability_selection_frequency` already exists. This one idea answers "which 100 should I approve first?" defensibly. *Essential.*

4. **Reviewing other people's lists (S8).** Officers spend more time responding to proposals than making plans from scratch. Showing "your 50 sites reach 640 settlements; the best 50 for the same ₹ reach 1,100; 18 of yours are in both" is an unusually strong, neutral position for an SNA. *High-value.*

5. **Agency work packets.** One click produces, per ESCOM section and per land-owning agency, the list of sites, coordinates, what is asked (a feasibility report, a land NOC), and the deadline implied by the decision date. This turns a planning output into correspondence and saves days per cycle. *Essential.*

6. **Count reconciliation.** One authoritative panel that explains why 6,097, 6,096, 8,246, 2,400 and 6,377 are all "correct" for different units and dates, with a sentence the officer can quote. It removes a recurring source of embarrassment in legislative answers. *High-value, small.*

7. **The cost of a constraint.** Whenever the officer adds a rule (a floor per district, public land only, an excluded site, a grid screen), report what it costs: *"The 1-per-district floor costs 14 settlements and ₹0.6 crore of efficiency."* This makes policy trade-offs explicit and defensible without saying which is right. *High-value.*

8. **Plan around commitments.** Once D-2 exists, treat sanctioned sites as locked supply and plan only the remainder. Even before D-2 exists, the officer can lock known commitments by hand, if lock and exclude get a reason field. *High-value; full value depends on data.*

9. **Value of information.** Rank the pending data requests (`reports/data_requests/`) by how much each would change the plan. For example, *"ESCOM headroom data would affect 40% of selected sites; the RTO crosswalk would change district totals by up to X%"*. This justifies to seniors why the requests matter. *Advanced.*

10. **Learning from deployment.** When milestone data arrive (D-3), compare planned and actual and measure the forecast error. `outputs/archive/prediction_archive.json` already stores predictions for later scoring (first measurable after 2026-09). *Advanced; data-dependent.*

---

## 10. Prioritised recommendations for the final product

### Essential (without these the officer cannot use the product unaided)

1. **Guided question form and the six-block answer page** (section 6.1). Keep the workspace as the analyst view behind "how was this computed".
2. **Area scope** (F1), labelled clearly: *"Sites and gaps are for [area]; demand is estimated for district units built from RTOs, which do not match district boundaries exactly."*
3. **Target mode and the budget curve** (F2). This is the cheapest high-impact change, because the planner rank order already exists.
4. **District allocation table** with a reason per district and the alternative allocation rules (F3).
5. **Automatic companion comparisons** (F4) and the **cost of each constraint** (opportunity 7).
6. **Sanction-safe classification** (opportunity 3) as the default sort and badge.
7. **Agency work packets and the proposal pack** (F6, F7).
8. **Profiles replacing individual technical controls** (section 6.3), and the control dispositions (section 7). Fix #48 and #33 first, or hide them.
9. **Honest headline caveats:** the horizon beyond the validated range, the failed backtest, under-covering intervals, provisional weights. Each gets one line on the answer page, not a separate tab.

### High-value

10. A decision record with a reason per lock or exclude (F8).
11. External list review (F9).
12. Phasing by year against the scheme deadline (F10) and the "due now" list (F14).
13. The count reconciliation panel (F11).
14. Site A against site B (F12).
15. "What would change my mind" (opportunity 2).
16. Data request **D-2** (sanctioned and installed sites), then **D-1** (ESCOM headroom).

### Advanced

17. Upgrade versus new (F13; needs an upgrade cost source).
18. Value-of-information ranking of data requests.
19. Constituency and taluk geography (D-6), once boundaries are acquired.
20. Monitoring against plan (D-3), and forecast scoring against actuals.
21. Site-level viability, **only** once session or energy data exist (D-5). Until then, keep the financial calculator visibly separate and illustrative.

**Suggested order:** items 3 → 2 → 4 → 1 → 5 → 6 → 9 → 7 → 8. Target mode and area scope are the engine foundations the guided form needs. The form itself is mostly presentation once they exist.

---

## 11. Questions the platform must not claim to answer

Each of these should produce an explicit, polite refusal with the reason and the data that would be needed, never a number.

| Question | Why not | What to say instead |
|---|---|---|
| "Does the grid have capacity at this site?" | No headroom data; distance is not capacity | "Nearest substation, transformer and cable are X, Y, Z. Capacity needs the [ESCOM] feasibility report. Here is the referral list." |
| "Is this land available?" | The parcel layer gives ownership share, not title, encumbrance or consent | "The parcel records a government share of n%. Availability needs [department] consent." |
| "How many chargers are working?" | No operating-status data; listed is not operational | "X are listed. The OMC figure for operational is 2,039 of 2,400 (MHI, 1 Mar 2026), a programme figure, not site-level." |
| "What will this site earn, and when does it pay back?" | No utilisation or session data | "Capex and subsidy are estimated. Revenue cannot be estimated defensibly yet." |
| "Exact number of EVs in district X" | Demand is at RTO level; no official crosswalk | "District unit X (built from RTOs …) registered N. District boundaries differ." |
| "Demand in this locality or ward" | Demand is placed by population inside units; not observed locally | "Locality figures are a population-weighted share of the unit estimate." |
| "EVs in 2035" (or any year far beyond the data) | The forecast is validated to about 12 months; intervals under-cover | Give it as a labelled scenario, never as a forecast. |
| "Has project X been sanctioned or commissioned?" | No project records | "Programme-level totals only." |
| "Is this allocation fair?" | Fairness is a policy judgement | Show the distribution under each rule and the cost of each; the choice is the officer's. |
| "Will private operators build here anyway?" | No CPO pipeline data | "Not known. Listing growth is not tracked over time." |
| "The 2W/3W charger requirement" as a build number | Light-EV state is "Unknown" in 27 units; ratings unitless; demand is far above listed capacity | Report it as an evidence gap, not a target. |
| "Guaranteed best plan" | Weights are provisional; the backtest fails its pre-registered threshold | "Best under the stated priorities and assumptions; here is how robust it is." |

---

## Appendix: questions in this report not found in `questions.md`

- A2: reconciling official counts.
- C5: announcement against requirement ("where should the 1,250 go?").
- D8: robustness as an approval criterion.
- E4: state share as a portfolio total.
- E6: cost per person reached.
- G8: double-funding check against sanctioned sites.
- H2: deadline feasibility against the scheme window.
- J1–J3: reviewing submitted lists.
- K3: which data request matters most.
- K4: the backtest result as an officer-visible fact.
- B5: market-led against publicly needed gaps.
- D9: bus-depot conflict with e-bus charging.
- The legislative/RTI channel and the agency-packet channel as product drivers.
- The "cost of a constraint" as a standard output of every rule the officer adds.
