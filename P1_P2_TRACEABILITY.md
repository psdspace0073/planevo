# P1/P2 traceability: officer questions to product

**Updated:** 2026-12-13 (Portion 4 closed). One row per P1 or P2 question in `OFFICER_QUESTIONS_AND_PRODUCT_GAPS.md`, section 3. Checked against the code, not against earlier reports. `tests/unit/test_traceability.py` checks that every question appears once and that the parameters and tests named here exist.

## How to read it

Each question traces back to one of the five objectives of Challenge 1 in the problem statement:

| Code | Problem statement objective |
|---|---|
| **PS1** | Integrate and map existing public charging infrastructure |
| **PS2** | Relate VAHAN EV population to charging availability |
| **PS3** | Identify underserved areas and gaps |
| **PS4** | Estimate future charging requirements |
| **PS5** | Support evidence-based planning |

**Status**
- **Implemented:** the officer can get the answer in the interface, and a test covers the calculation.
- **Partially implemented:** part of the answer is there. The gap column says what is missing.
- **Specified, not implemented:** described in a project document; no code.
- **Blocked:** needs data or a permission the project does not have.
- **Unsupported:** excluded by an owner decision, or not supportable with the evidence held.

**Tests:** `parity` = `tests/js/parity.mjs` · `impact` = `tests/js/impact_check.mjs` · `d7d10` = `tests/js/d7_d10_check.mjs` · `econ` = `tests/js/operator_economics_check.mjs` · `qa-options` = `scripts/qa_planning_options.mjs` · `qa-workspace` = `scripts/qa_scenario_workspace.mjs` · `qa-p2` = `scripts/qa_portion2.mjs` · `decision` = `tests/js/decision_support_check.mjs` · `assistant` = `tests/js/assistant_parity.mjs` · `qa-p4` = `scripts/qa_portion4.mjs` · `area` = `tests/js/area_scope_check.mjs` · `qa-p4c` = `scripts/qa_portion4_completion.mjs` · `oq` = `tests/js/officer_questions_check.mjs` · `qa-oq` = `scripts/qa_officer_questions.mjs`

## Coverage

| Status | P1 | P2 | Total |
|---|---|---|---|
| Implemented | 20 | 6 | 26 |
| Partially implemented | 14 | 7 | 21 |
| Specified, not implemented | 1 | 1 | 2 |
| Blocked | 5 | 2 | 7 |
| Unsupported | 2 | 2 | 4 |
| **All** | **42** | **18** | **60** |

## Matrix

| ID | P | PS | Question | Parameter | Data | Engine output | Where the officer sees it | Test | Status | What is missing |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 | P1 | PS1 | Chargers in an area, by type | `supply.include` | S15, S13, S23 | `supply.chargers` | Overview (state totals); map layer; DC sites per highway | parity | Partially implemented | Count by type for a chosen district |
| A2 | P1 | PS1 | Which official number to quote | — | S03, S17, S18, S49 | `charger_counts.json` | Evidence & Data: "Which charger count to quote" | qa-p4 | Implemented | Figures are as published; none shows working status for all stations |
| A3 | P1 | PS2 | EVs registered in an area, by segment, and growth | `demand.segments` | S35, S46 | `fleet` | Impact T2; District units (last 12 months); RTO table | parity | Partially implemented | Segment split for one district unit; an RTO is not a district |
| A4 | P2 | PS2 | EVs per charger, against peers | — | S35, S15 | `units.ratio` | District units (demand ÷ capacity, compare up to 4) | parity | Partially implemented | A plain EVs-per-charger ratio |
| A5 | P1 | PS1 | How many chargers are verified or working | `supply.paramSet` | S48, S49, S50 | `supply.include` | Site detail (grade, lifecycle) | parity | Blocked | Operating status per site. Method in `PRODUCT_ROADMAP.md` |
| A6 | P1 | PS3 | People and settlements beyond 10 km | `access.threshold` | S23, S37 | `access` | Overview; Impact T4; map | parity, impact | Implemented | Straight line × detour, not routed |
| B1 | P1 | PS3 | Ten districts to act on first, and why | `states.pressureQ` | S35, S15 | `shortage.rows` | "Act first" panel under the verdict (top units, reason per unit); Act first map view; decision notice; Impact T5; District units (rank, reason); assistant | parity, qa-p2, oq, qa-oq | Implemented | Thresholds are provisional |
| B2 | P1 | PS3 | Highway stretches without a fast charger, by road and km | `norm.spacing`, `plan.corridor` | S23, S15 | `corridorGap`, `corridorPlan.segs` | Highways tab; stretches by km, town and direction for a chosen highway | parity, d7d10, qa-options | Implemented | Km are measured along OSM geometry, not official chainage |
| B3 | P2 | PS3 | Town squares with no charger | `norm.urbanBasis` | S23, S68 | `urbanGap` | Map view "Town squares with no charger" (layer + ESCOM and town table); District budget; assistant | parity, qa-oq | Implemented | No notified urban area list |
| B4 | P1 | PS4 | Which districts run short first, and when to sanction | `delivery.lead` | S35, S65 | `shortage` | "Act first" panel (act-by and shortage dates); Act first map view (planning date); Impact T5; assistant | parity, impact, oq, qa-oq | Implemented | Dates after 12 months rest on an unvalidated forecast |
| B5 | P2 | PS3 | Where the market will build anyway | — | — | — | — | — | Blocked | Operator pipelines; dated listing snapshots |
| B6 | P2 | PS3 | Industrial estates and hubs without charging | — | S68, S69 | — | Map view "Estates and transport hubs" (KIADB, public premises, listed chargers); assistant | qa-workspace, qa-oq | Partially implemented | A "hub without charger" list |
| C1 | P1 | PS4 | New car sites needed by a year | `demand.horizon` | S33, S35 | `statewide` | Overview; Impact T3; District units (extra chargers) | parity | Partially implemented | Spacing-based site count per district |
| C2 | P1 | PS4 | Requirement under low, central and high adoption | `demand.quantile`, `demand.adoption` | S35 | `statewide` | Impact T2 and T3; Phase 2 | parity | Implemented | Ranges cover 64–68% of outcomes against an 80% target |
| C3 | P2 | PS4 | Share of the need from norms and from energy | `norm.spacing` | S33 | `statewide.norm`, `statewide.energyCar` | Overview; Advanced validation | parity | Implemented | — |
| C4 | P1 | PS4 | Cost of the full requirement, central and state shares | — | — | — | — | — | Unsupported | Excluded by the owner (`PRODUCT_ROADMAP.md`) |
| C5 | P1 | PS4 | Does the announced 1,250 meet the need | `plan.siteTarget` | S58 | `planner` | Marker in Impact T4 | d7d10 | Unsupported | Dedicated view excluded by the owner; the site target (D2) can plan 1,250 sites |
| C6 | P2 | PS4 | 2W/3W requirement | `cap.scenario` | S35, S15 | `statewide.horizon.lev` | Advanced validation (marked not a build count) | parity | Unsupported | Light-EV listings cannot carry the demand; no reliable build number |
| D1 | P1 | PS5 | With ₹X for an area, which sites and what gain | `plan.budget`, `plan.area`, `plan.town`, `plan.corridor` | S23, S34, S68 | `planner`, `impact` | Simple view (state, districts, ESCOM area, one town, one highway); Portfolio; Impact T4; Highways | parity, d7d10, area, qa-p4, qa-p4c | Implemented | — (an ESCOM area follows district-unit lines; CESC sections are not held; demand stays at the district unit) |
| D2 | P1 | PS5 | Which N sites, if only N | `plan.siteTarget` | S23 | `planner` | Phase 5; Portfolio | d7d10, qa-options | Implemented | — |
| D3 | P1 | PS5 | At least K per district, and what that costs | `plan.floor` | S23 | `planner` | Simple view; Decision file (what each rule costs) | decision, qa-p4 | Implemented | — |
| D4 | P1 | PS5 | Split ₹X across districts, and why | `plan.unitCaps` | S23 | `planner.perUnit` | District budget tab | qa-p2 | Partially implemented | Other allocation rules; a reason per district |
| D5 | P1 | PS5 | Only public land or premises | `land.screen` | S69 | `planner.ineligible` | Phase 4; Portfolio | parity | Implemented | Ownership is not availability |
| D6 | P1 | PS5 | Why this site and not that one | `plan.locks` | S23, S68 | `planner.sites` | Site detail; "why selected" | qa-workspace | Partially implemented | Two sites side by side |
| D7 | P2 | PS5 | Upgrade an existing site or build new | `plan.interventions`, `plan.upgradeFrom`, `cost.upgradeGrid`, `plan.wCapacity` | S15, S52, S60 | `planner.measures.upgrades` | Upgrade or build tab; map; Impact T1 and T6 | d7d10, qa-options | Partially implemented | The comparison works. Whether a given site can be upgraded is blocked: no status, spare load, space or consent data |
| D8 | P1 | PS5 | Sites chosen whatever the assumptions | — | — | `robustSites` | Decision file (which sites hold up) | decision, qa-p4 | Implemented | Tests assumptions only, not land or grid |
| D9 | P2 | PS5 | Bus terminals and depots for public charging | `plan.kinds` | S69 | `planner` | Phase 5 option; map layer | parity | Partially implemented | Conflict with e-bus charging load |
| D10 | P2 | PS5 | Plan one corridor, N sites both ways | `plan.corridor`, `plan.siteTarget` | S23, S15 | `scope`, `corridorPlan` | Highways tab; Phase 5; map; Impact T1 | d7d10, qa-options | Implemented | Spacing only: no corridor traffic or EV demand is held |
| D11 | P2 | PS5 | Sites in a constituency or taluk | — | S70 | — | Constituency outline layer (local copy only) | qa-workspace | Blocked | KSRSAC permission; no constituency EV data; no taluk boundary |
| E1 | P1 | PS5 | What each extra ₹10 crore buys | `plan.budget` | S34 | `impact.prefix` | Impact T6 | impact, qa-p2 | Implemented | — |
| E2 | P1 | PS5 | Sites in and out if the budget moves | `plan.budget` | S34 | `planner` | Saved-plan comparison; sites in/out; Compare mode (views side by side, sites in both, district gains and losses) | qa-workspace, qa-p4c | Partially implemented | Automatic ±20% lists |
| E3 | P1 | PS5 | Least money to reach a coverage goal | `plan.goal` | S34, S37 | `planner.goal` | Simple view; Phase 5 | d7d10, qa-p4 | Implemented | 80% of settlements within 10 km is out of reach with the premises held |
| E4 | P1 | PS5 | Central, state and operator shares | `cost.otherFunding` | S34 | `costs`, `planner.measures` | Impact T6; site detail | parity | Partially implemented | Public money is not split into central and state |
| E5 | P2 | PS5 | Is the 20% Category A cap met | `plan.catACap` | S34 | `planner.measures.catAShare` | Impact T6 | parity | Implemented | — |
| E6 | P2 | PS5 | Cost per person reached | `plan.budget` | S37, S34 | `planner.measures` | Impact T6; District budget | impact | Implemented | People are an estimate |
| F1 | P1 | PS5 | Best value against fair spread, by district | `plan.mode`, `plan.equity` | S37 | `planner.perUnit` | Map (change in sites); saved-plan comparison | parity | Partially implemented | Gains and losses table by district |
| F2 | P1 | PS5 | Why district A gets more than B | — | S35, S23 | `planner.perUnit` | District budget; compare units | qa-p2 | Partially implemented | A stated reason |
| F3 | P1 | PS5 | Which districts get nothing, and why | — | S23 | `planner.perUnit` | District units flag; Impact T5 | qa-p2 | Partially implemented | The reason |
| F4 | P2 | PS5 | Urban and rural split of spend | — | S69 | — | — | — | Specified, not implemented | Split by GHSL class, which each candidate already carries |
| G1 | P1 | PS5 | Sites near a substation or transformer | `grid.basis`, `grid.dtScreen` | S68 | `planner.sites` | Portfolio; site detail | parity | Implemented | Distance is not headroom |
| G2 | P1 | PS5 | Sites to refer to each ESCOM | `plan.area` | S68 | `workPackets` | Decision file (work packets); CSV; Simple view ESCOM area | decision, area, qa-p4, qa-p4c | Partially implemented | CESC sections are not held, so its sites form one unnamed group and CESC cannot be planned as an area |
| G3 | P1 | PS5 | Sites needing each land agency's consent | — | S23, S69 | `workPackets` | Decision file (work packets); CSV | decision, qa-p4 | Partially implemented | Owners are inferred from the premises type, not verified |
| G4 | P1 | PS5 | Sites with the fewest known constraints | `grid.maxSubKm`, `plan.unconfirmed` | S68, S69, S71 | `planner.sites` | Portfolio filters; readiness summary; public access on each site | qa-workspace, d7d10 | Partially implemented | One readiness view |
| G5 | P1 | PS5 | Grid headroom at a site | — | — | — | — | — | Blocked | ESCOM loading data |
| G6 | P1 | PS5 | Is the land legally available | — | — | — | — | — | Blocked | Title and encumbrance records |
| G7 | P2 | PS5 | Expected connection time | `delivery.lead`, `delivery.gridDelay` | S62, S65 | `shortage` | Phase 5; Impact T5 | parity | Partially implemented | Legal limits only; no observed times |
| G8 | P1 | PS5 | Already sanctioned elsewhere | — | — | — | — | — | Blocked | A list of sanctioned sites |
| H1 | P1 | PS5 | Which sites in which year | — | S65 | `shortage` | — | — | Specified, not implemented | Year split by planning date and yearly budget |
| H2 | P1 | PS5 | Can it be done before the scheme closes | `delivery.lead` | S65, S34 | `shortage` | Impact T1 (month capacity arrives) | impact | Partially implemented | No comparison with a verified scheme deadline |
| H3 | P1 | PS5 | Which districts must decide now | `delivery.lead` | S35, S65 | `shortage` | "Act first" panel; decision notice (same ranking and rule); Impact T5; District units flag; assistant | parity, oq, qa-oq | Implemented | Model dates, not statutory ones |
| H4 | P1 | PS5 | Progress against sanction | — | — | — | — | — | Blocked | Project milestone records |
| I1 | P1 | PS5 | Capital cost per site, and the grid share | `cost.upstream` | S34, S60 | `costs` | Impact T6; site detail; CSV | parity, d7d10 | Implemented | Estimate; 0.5 km line assumed |
| I2 | P2 | PS5 | Use, revenue and payback of a site | — | — | — | Phase 4 calculator (illustrative) | econ | Unsupported | No session or revenue data |
| I3 | P2 | PS5 | Sites likely to need operating support | — | S35 | `units.measures` | Phase 4 calculator, district average | econ | Partially implemented | Expected use per site |
| J1 | P1 | PS5 | Judge a submitted list against the best list | — | S23 | `reviewList` | Decision file (review someone else's list) | decision, qa-p4 | Implemented | Grid capacity and land are not assessed |
| J2 | P2 | PS5 | Would a requested site rank, and what does it displace | `plan.locks` | S23 | `planner`, `evaluateSites` | Review a list of one; lock a site, then sites in/out | decision, qa-workspace | Partially implemented | Displacement only for held candidate premises |
| J3 | P1 | PS1 | Do proposed sites duplicate existing ones | — | S48 | `evaluateSites` | Decision file (review: listed charger within 100 m) | decision, qa-p4 | Implemented | Listed, not verified working |
| K1 | P1 | PS5 | Which numbers are observed, estimated, assumed | — | all | `explain` | Labels on tiles; file note ("How sure"); assistant | assistant, qa-p4 | Implemented | — |
| K2 | P1 | PS5 | Which assumption would change the decision | `demand.quantile`, `supply.include`, `norm.urbanBasis` | all | `whatChanges` | Decision file; file note; Upgrade or build | decision, qa-p4 | Implemented | One assumption at a time |
| K3 | P2 | PS5 | Which data request would help most | — | all | `dataValue` | Decision file (data worth asking for) | decision, qa-p4 | Implemented | Three requests have no calculable effect and say so |

## Specification: D7, upgrade or build

**Question.** Should the same money upgrade chargers that are already listed, or build new sites?

| Item | Definition |
|---|---|
| **Upgrade** | One more car DC gun at a listed public site |
| **Method** | Every listed site joins the planner as a candidate. Upgrades and new sites compete on gain per public rupee under the same budget, weights, caps and highway scope |
| **What an upgrade can gain** | Highway km (if the site had no DC), reach (if it had no car charger), car capacity. Never an empty town square |
| **Which sites** | By default only sites that already list a car charger. Light-EV-only points are an explicit choice |
| **Cost** | Gun ₹3.4 lakh (BEE benchmark, S34) + a share of a new connection's grid work (S60). Default share 100%, because no site's spare load is known |
| **Subsidy** | Category C shares. BESCOM's PM E-DRIVE EoI (S52, clause 5.5) admits upgrade proposals; MHI decides each one |
| **Output** | Three plans for the same budget (new only, mixed, upgrade only): sites, ₹ lakh, people, highway km, town squares, kWh/day. Best choice by priority, by budget and by grid share. Differences under 1% are reported as no real difference |
| **Improving a site without new guns** | Field checks are counted and costed. Repairs are not: no status or repair cost is held. Opening restricted sites is shown as reach only |
| **Resolution** | Site for supply, district unit for demand |
| **Acceptance** | Feeding the plan back as map edits must shrink the gaps by exactly the claimed amounts (`d7d10`) |

## Specification: D10, corridor planning

**Question.** Plan N sites along one highway, for example Bengaluru–Mysuru, covering both directions.

| Item | Definition |
|---|---|
| **Section** | One NH/SH, whole or between two towns on it. Traced through the 1 km road samples. Breaks in OSM tagging are bridged, reported and not counted as road. Parallel alignments are included |
| **Eligible sites** | Candidates within 1 km of the section |
| **Need** | Road more than half the spacing from a listed DC site (S33, clause 11(1)(b)), counted per direction |
| **Direction served** | The side of the road a site is mapped on (traffic keeps left). Within 10 m of the line, or near a crossing: unclear, counted for both and reported |
| **How many sites** | Defaults to the number that closes every gap the eligible sites can close. The officer can change it; the budget still applies |
| **District and ESCOM borders** | Each road sample belongs to one district unit, so rows add up without loss or double counting. ESCOM is shown per site; the CESC area has no data |
| **Access-controlled roads** | Sites whose nearest road line is a motorway are flagged, not removed |
| **Not shown** | Corridor traffic or EV demand: none is held |
| **Acceptance** | Brute-force recount of gaps per direction; adding the plan's sites as supply leaves exactly the reported open gap; reversing the section mirrors the result (`d7d10`) |

**Python.** Both run in the browser engine only, like the district floor and caps. With both off, the engine equals the Python engine (`parity`, 156 checks).
