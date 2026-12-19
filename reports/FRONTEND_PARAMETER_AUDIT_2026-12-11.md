# Planning workspace: parameter audit and plain-language reference

**Date:** 11 December 2026. **Scope:** every setting an officer can change in the five-phase planning workspace, plus the map and display controls, the separate financial calculator and the settings that exist only in the back end. **Nature:** an audit. No model behaviour, parameter or screen was changed.

**Snapshot warning.** Another working session was adding Phase 1 data (K-GIS premises, a public-land screen, GHSL urban areas) while this audit ran. The facts below describe the code as it stood at 14:08 IST on 11 December 2026 (`engine-core.js` SHA-256 `e6ac9b0c…`, bundle `24e04e44…`, config `cf789ccc…`). The three settings that session added (`land.screen`, the GHSL urban option and the K-GIS premises option) were already present and are covered. That session later confirmed its additions were final. The engine, bundle and config were re-hashed after that confirmation and were identical to the audited snapshot, so this document describes the final Phase 1 state.

**Note on "620" vs "622" sites.** Phase 1 reports quote the planner's baseline as 620 sites, objective 1.175. That figure is the planner without the back-up-site step. This document quotes the full workspace default: 622 sites, the same 620-site plan adjusted by the back-up step, which adds 34 back-up sites while the new-site count falls to 588. Setting the redundancy share to 0 reproduces 620 / 1.175 / 3,482 exactly (#68).

---

## 1. How to read this document

### What the tool does, in five steps

The workspace walks an officer through five phases. Each phase can only affect its own results and those of later phases.

1. **Evidence and supply.** Which existing public chargers count, and how much they can deliver.
2. **Demand and adoption.** How many electric vehicles there will be, of which kinds, and how much public charging they will need.
3. **Capacity, norms and need.** Where government norms are not met (highway gaps, town gaps, distant villages), which areas run short of charging, and when.
4. **Costs, funding and grid.** What a new site costs, who pays, and where the electricity grid rules a site out.
5. **Sites, budget and delivery.** Which specific premises the budget buys, and by when each area must decide.

### Words used throughout

| Word | Meaning in this tool |
|---|---|
| **District unit** | One of 29 planning areas. Each is built from the transport offices (RTOs) that register vehicles there. It is close to a district, but not identical. |
| **Listed charger site** | A charging location found in a public list (BEE, Open Charge Map or OpenStreetMap). Being listed does not prove it works. 6,377 public sites are counted at the default. |
| **Candidate premise** | A place where a new charger could go: a fuel station, public car park, bus station or government office mapped in OpenStreetMap. 4,369 are on offer at the default, plus 744 K-GIS transport premises that are off by default. |
| **Planned site** | A candidate the tool selects for funding. |
| **Under-served settlement** | A village, town or city neighbourhood with no car-capable charger within the access distance (default 10 km by road). |
| **Corridor gap** | A stretch of national or state highway without a fast car charger within half the required spacing (default: 10 km either way, for 20 km spacing). |
| **Urban gap cell** | A 1 km × 1 km square in a town that has no charger inside it. The national norm asks for a charger in every such square. |
| **Requirement** | The number of new car-capable sites the state needs. It is the larger of two figures: what the norms demand (highway + town squares) or what forecast energy use demands. |
| **Region state** | A label per district unit, such as "Critical shortage", "Imminent risk", "Growth zone" or "Low priority". It summarises demand pressure, capacity and growth. |
| **Shortage date / decision date** | The month a unit's demand is expected to exceed its charging capacity, and that month minus the time it takes to build a charger. |
| **Category A / B / C** | Central PM E-DRIVE subsidy categories. A (government premises with free public access) gets 100% of grid and equipment cost. B (PSU sites, such as oil-company fuel stations) gets 80% of grid cost and 70% of equipment. C (other sites) gets 80% of grid cost only. |
| **₹ lakh** | ₹100,000. The default budget is ₹5,000 lakh (₹50 crore). |
| **P10 / P50 / P90** | A low, middle and high forecast. P10 means "only 10% chance it will be lower". |

### The default (baseline) result

All "what changes" statements below are measured against this default run of the browser engine:

- **Statewide requirement (Dec 2027):** 1,942 new car-capable sites. Of these, 1,224 are for highway corridors and 718 for town squares, and the norms are the binding constraint. Forecast energy use alone would need 412 extra car chargers.
- **Plan for ₹5,000 lakh:** 622 sites, made up of 588 new sites and 34 back-up sites. In addition, 56 listed sites are to be checked in the field.
- **Coverage of the plan:**
  - 42% of the highway gap length is closed;
  - 345 town gap squares are covered;
  - 3,501 under-served settlements (7.7 million people) gain access.
- **Car region states:**

  | State | Units |
  |---|---|
  | Growth zone | 13 |
  | Imminent risk | 10 |
  | Critical shortage | 2 |
  | Low priority | 2 |
  | Existing shortage | 1 |
  | Busy, served | 1 |

  Light-EV (two- and three-wheeler) states: 27 units are "Unknown: the listed chargers could not carry the demand even if they ran 24 hours".
- **Access:** 52% of settlements, holding 26.8 million people, are more than 10 km by road from a car-capable charger.

**"Sites kept"** below is the share of the default site list that survives a change (1.00 = identical list, 0.50 = about two-thirds of sites in common). Technically it is the Jaccard overlap of the two site sets.

### Status labels

| Status | Meaning |
|---|---|
| **Fully connected** | The control drives a real calculation in the browser. The Python engine has the same setting (a key in `configs/prediction_engine.json`) and the same logic, and browser = Python is tested at least at the default. |
| **Partially connected** | The control works in the browser, but Python supports only the default or only a low/high sensitivity run. Some options exist in the browser alone. |
| **Frontend only** | The control works in the browser, but Python has no such setting. The default reproduces Python because Python implicitly assumes "none" or "off". |
| **Backend only** | A setting in the Python config with no control on screen (section 7). |
| **Not implemented** | An item on the parameter register that is shown as "unavailable" because no data exist (section 8). |

### Kind of effect

| Tag | Meaning |
|---|---|
| **Optimisation** | Changes what the site-selection step tries to maximise, or the money it has. This moves which sites are picked. |
| **Screening** | Removes candidate premises before selection. |
| **Need assessment** | Changes requirement numbers, region states, shortage and decision dates. It does **not** move the site list, except slightly through the field-verification budget (see the end of section 2). |
| **Demand assumption** | Changes how many vehicles and how much energy are expected. This is also need assessment. |
| **Financial** | Changes the cost per site or who pays. This moves the site list because the budget buys a different number of sites. |
| **Context only** | Changes labels or map colours, not results. |

---

## 2. Summary at a glance

70 planning controls were found in the workspace and traced. **49 are fully connected, 10 partially connected and 11 frontend only. None is decorative:** every control changes at least one output somewhere in its range. Several do nothing in part of their range or under some other setting; these are flagged.

| # | Control (on screen) | Phase | Kind of effect | Status | Works only when / note |
|---|---|---|---|---|---|
| 1 | Charger listings counted as supply | 1 | Need + optimisation | Partially connected | |
| 2 | Count restricted-access sites as public | 1 | Need + optimisation | Frontend only | only 7 sites affected |
| 3 | Supply evidence set | 1 | Need assessment | Fully connected | |
| 4 | Charger power assumption by class | 1 | Need assessment | Fully connected | label mismatch (M2) |
| 5 | Agency-reported working share | 1 | Need assessment | Frontend only | agency input |
| 6 | Infrastructure additions, removals, upgrades (map) | 1 | Need + optimisation | Frontend only | |
| 7 | EV adoption multiplier | 2 | Demand assumption | Partially connected | site list never moves |
| 8 | Settlement weighting | 2 | Optimisation | Fully connected | |
| 9 | Forecast quantile | 2 | Demand assumption | Fully connected | |
| 10 | Forecast interval method | 2 | Demand assumption | Fully connected | no effect at P50 for one option |
| 11 | Planning horizon | 2 | Demand assumption | Fully connected | default is "beyond validated" (M6) |
| 12 | Assess district-unit states at | 2 | Need assessment | Frontend only | |
| 13 | Segments in public charging demand | 2 | Demand assumption | Partially connected | |
| 14 | Demand factor set | 2 | Demand assumption | Fully connected | |
| 15 | Daily km per vehicle | 2 | Demand assumption | Fully connected | |
| 16 | Energy per km | 2 | Demand assumption | Fully connected | |
| 17 | Public charging share | 2 | Demand assumption | Fully connected | |
| 18 | Change in owners without home charging | 2 | Demand assumption | Partially connected | |
| 19 | Fleet basis | 2 | Demand assumption | Fully connected | |
| 20 | Annual EV retirement rate | 2 | Demand assumption | Frontend only | |
| 21 | Agency-reported fleet additions | 2 | Demand assumption | Frontend only | agency input |
| 22 | Energy requirement: spatial pooling | 3 | Need assessment | Fully connected | |
| 23 | Inventory check | 3 | Need assessment | Fully connected | light EVs only at default |
| 24 | Capacity evidence scenario | 3 | Need assessment | Fully connected | unit states ignore it |
| 25 | Capacity model | 3 | Need assessment | Fully connected | |
| 26 | Planning service standard | 3 | Need assessment | Fully connected | layered model only |
| 27 | Power vehicles draw | 3 | Need assessment | Fully connected | layered model only |
| 28 | Viability utilisation | 3 | Need assessment | Fully connected | layered model only; labels only |
| 29 | Charger utilisation u | 3 | Need assessment | Fully connected | **previous model only: no effect at default** |
| 30 | Operating hours per day | 3 | Need assessment | Fully connected | no effect above ~17 h |
| 31 | Availability a | 3 | Need assessment | Partially connected | "Base" = default |
| 32 | Connector compatibility matrix | 3 | Need assessment | Partially connected | "Base" = default |
| 33 | New car-charger technology | 3 | Financial | Partially connected | help text mismatch (M5) |
| 34 | Highway charging spacing | 3 | Optimisation + need | Fully connected | |
| 35 | Count corridor sites on both sides | 3 | Need assessment | Partially connected | requirement only |
| 36 | Urban-proxy amenity threshold | 3 | Optimisation + need | Fully connected | **OSM urban definition only** |
| 37 | Urban area definition | 3 | Optimisation + need | Fully connected | |
| 38 | Urban anchor radius | 3 | Optimisation + need | Fully connected | **OSM urban definition only** |
| 39 | Access threshold | 3 | Optimisation + need | Fully connected | |
| 40 | Road detour factor | 3 | Optimisation + need | Fully connected | |
| 41 | Pressure quantile | 3 | Need assessment | Fully connected | |
| 42 | Capacity-short ratio | 3 | Need assessment | Fully connected | no change above ~1.8 |
| 43 | Rising-trend ratio | 3 | Need assessment | Fully connected | |
| 44 | Trend: local growth signal | 3 | Need assessment | Fully connected | |
| 45 | Minimum registrations | 3 | Need assessment | Fully connected | 0–300 identical |
| 46 | GST on EVSE | 4 | Financial | Fully connected | counter-intuitive (Q3) |
| 47 | Upstream (grid connection) cost per site | 4 | Financial | Partially connected | **help text wrong (M1)** |
| 48 | Other public funding per site | 4 | Financial | Fully connected | **saturates above ~₹8 lakh; counter-intuitive (Q3)** |
| 49 | Category for untagged fuel stations | 4 | Financial | Frontend only | |
| 50 | Substation layer for grid screening | 4 | Context (+ screening with #51) | Fully connected | labels only on its own |
| 51 | Maximum distance to a substation | 4 | Screening | Fully connected | |
| 52 | BESCOM transformer screen | 4 | Screening | Fully connected | BESCOM area only |
| 53 | Public land screen | 4 | Screening | Fully connected | added by the other session |
| 54 | ESCOM-reported grid-constrained units | 4 | Screening | Frontend only | agency input |
| 55 | Public budget | 5 | Optimisation | Fully connected | |
| 56 | Settlement objective | 5 | Optimisation | Fully connected | efficiency mode only |
| 57 | Equity priority | 5 | Optimisation | Fully connected | efficiency + access-gain only; 100% = #56 "previous" |
| 58 | Objective (efficiency / equity) | 5 | Optimisation | Fully connected | |
| 59 | Weight: corridor gaps | 5 | Optimisation | Fully connected | |
| 60 | Weight: urban grid gaps | 5 | Optimisation | Fully connected | |
| 61 | Weight: under-served settlements | 5 | Optimisation | Fully connected | |
| 62 | Minimum new sites per district unit | 5 | Optimisation (constraint) | Frontend only | |
| 63 | Category A share cap | 5 | Optimisation (constraint) | Fully connected | no change above ~0.2 |
| 64 | Candidate premise types | 5 | Screening | Partially connected | |
| 65 | Locked and excluded candidates (map) | 5 | Screening / optimisation | Frontend only | |
| 66 | Field-verification budget share | 5 | Optimisation (budget split) | Fully connected | **saturates almost at once** |
| 67 | Verification cost per site | 5 | Financial | Fully connected | unsourced value |
| 68 | Redundancy budget share | 5 | Optimisation (budget split) | Fully connected | saturates above ~0.05 |
| 69 | Lead time: sanction to operational charger | 5 | Need assessment (dates) | Fully connected | |
| 70 | ESCOM-reported grid connection delay | 5 | Need assessment (dates) | Frontend only | adds to #69 |

**Important general finding: demand and capacity settings barely move the site list.** Phases 2 and 3 change the requirement, region states, shortage dates and extra-charger counts, but the site-selection step chooses premises by geography: highway gaps, town squares and under-served settlements. Scaling demand up or down scales every area together, so the ranking does not change. The adoption, forecast-quantile, horizon and capacity-scenario controls keep 100% of the default sites.

Demand and capacity settings move sites only indirectly. When they change region states, more or fewer listed sites qualify for field verification, which takes money from new sites; the sites-kept figure then dips to about 0.99. An officer who expects "more EVs → different locations" should know this is not how the tool works today.

---

## 3. Mismatches between what the screen says and what the code does

These need fixing or relabelling before the final version.

| ID | Control | What the screen says | What the code does | Evidence |
|---|---|---|---|---|
| **M1** | Upstream (grid connection) cost per site | "Blank = 2022 BEE benchmark placeholder by connected-kW band." | Blank uses the **ESCOMs Schedule of Rates 2025-26 deposit estimate**: ₹8.27 lakh for a 100 kVA transformer plus 0.5 km of 11 kV line. The 2022 placeholder is used only if the config basis is switched. | `engine-core.js` costs node; the register tab entry F2 states it correctly. |
| **M2** | Charger power assumption by class | Low option: "LEV 3.3, AC 3.3, **DC 25 kW**". | The config value is **DC 30 kW** (`energy.charger_kw.dc_car.low`). | `configs/prediction_engine.json` |
| **M3** | Register tab (A8, H8) | "Conformal recalibration raises test F coverage 64.3% → 73.0%"; H8 "Conformal interval method". | The interval control offers pooled / empirical / pooled_level. There is no conformal option, and its own help text quotes pooled 68.3%. | `register-coverage.js` vs the control |
| **M4** | Register tab (E2, A2) | E2 "Land and amenity suitability: blocked". A2 "EV share: blocked, S36 covers 43 of 68 offices". | E2 now has a working control (`land.screen`, tagged E2). Per CLAUDE.md, EV share per RTO is complete for 67 of 67 offices. | `register-coverage.js`; the other session may be updating E2 |
| **M5** | New car-charger technology | "Sets C_new in the requirement, the EVSE benchmark cost and the transformer size." | The requirement does **not** change: 412 extra car chargers statewide and 26 across units at 60, 120 and 240 kW alike. The model caps delivered power at what cars can draw (25 kW DC), so a faster gun adds no capacity. Only cost and transformer size change. | sweep + probe4 |
| **M6** | Planning horizon | The default "2027-12" is itself labelled "(beyond validated 12 months)", because the last observed month is 2026-09. | The default planning answer is outside the forecast's validated range. That is not wrong, but an officer is not warned at the headline figure. | option labels |
| **M7** | EV adoption multiplier | "Propagates to … planner weights." | It does reach the back-up-site weights, but scaling every area by the same factor leaves the site list unchanged (100% kept at 0.5 and at 1.6). | sweep |
| **M8** | Equity priority / Settlement objective / Objective | Three separate controls. | Equity priority at 100% gives exactly the same result as the "previous" settlement objective (624 sites, 4,034 settlements). Equity priority is silently ignored in equity mode and with the previous objective, and the settlement objective is ignored in equity mode. Nothing on screen greys them out. | sweep extras |
| **M9** | Amenity threshold, anchor radius | Always editable. | Ignored unless the urban definition is the OSM proxy: under the K-GIS or GHSL definitions they change nothing. | sweep extras |
| **M10** | Service standard, vehicle power, viability vs utilisation | Always editable. | The first three act only in the layered capacity model (default); utilisation acts only in the previous model. Under either model, some of these controls do nothing. Only utilisation's label says so. | sweep extras |

---

## 4. Questionable parameters (for the keep / drop decision)

Nothing has been removed. Each item gives the reason it is questionable and the case for keeping it.

### 4.1 Redundant or overlapping

- **Objective, Settlement objective and Equity priority (#56–58).** Three controls express one idea: how much to favour reaching under-served places over serving the most demand.
  - **Against keeping all three:** equity priority 100% duplicates the previous objective, and two of the three are inactive in some combinations (M8).
  - **For keeping:** the officer-facing idea is real. A single "Efficiency ↔ Equity" slider (today's equity priority, efficiency mode) covers the useful range. The equity-mode option behaves differently, though: it weights settlements by people regardless of forecast EVs, giving 626 sites and 4,000 settlements.
- **Lead time and ESCOM grid delay (#69, #70).** The delay is simply added to the lead time: lead 24 + delay 24 gives exactly lead 48.
  - **Keep both only if** the "agency input" distinction matters to officers. One "total months from sanction to working charger" control does the same job.
- **Capacity scenario, Availability and Compatibility (#24, #31, #32).** Availability and compatibility default to "linked to capacity scenario", and their "Base" option is identical to that default.
  - **For an officer:** the scenario control alone is enough. The two overrides are analyst tools.
- **Agency-reported working share (#5) and Availability (#31).** When filled in, the working share replaces availability. This is legitimate (real data beats an assumption), but there are two places to set one quantity.
- **Evidence sets and their low/base/high selectors (#3 with #4; #14 with #15–17).** A two-level choice ("which set" then "which level within the set") is hard to explain. An officer needs at most a single "Low / Central / High demand" switch.
- **Capacity model and its sub-settings (#25–29).** Under any choice of model, between one and three of the five controls do nothing (M10).

### 4.2 Controls whose range is mostly dead

| Control | Useful range found | Rest of range |
|---|---|---|
| Other public funding per site (#48) | ₹0 to about ₹8 lakh: at ₹5 lakh, 404 sites; at ₹10 lakh, 335 sites | ₹10–50 lakh give the identical 335 sites, because public cost cannot exceed the ₹14.9 lakh site cost |
| Field-verification share (#66) | 0 to about 0.1%: all 56 eligible sites cost ₹5.6 lakh, 0.11% of the budget | 0.5%–20% give identical results (tested at 0.5%, the default 2%, 10% and 20%) unless many more units become "verify first" |
| Redundancy share (#68) | 0 to about 0.05: 0 → 620 sites and no back-ups; 0.05 → 622 sites and some back-ups | 0.1–0.5 identical: all 34 back-up candidates cost ₹264.5 lakh (5.3% of the budget), and no more exist (the help says so) |
| Category A cap (#63) | 0 to ~0.2: at 0.10, 649 sites; at 0, 675 sites | 0.2–1.0 identical: the plan naturally spends 19.5% on Category A |
| Operating hours (#30) | 8–17 h: 8 h → 858 extra car chargers, 12 h → 582, 14 h → 490 | 18–24 h identical: busy-hour queuing limits capacity, not opening hours |
| Capacity-short ratio (#42) | 0.5–1.8 | 1.8–3 identical |
| Minimum registrations (#45) | above 300: 1,000 → small change; 2,500 → 8 units "Unknown" | 0–300 identical: every unit registers more than 300 EVs a year |

### 4.3 Counter-intuitive behaviour (likely to confuse an officer)

- **More "other public funding" means fewer sites** (#48). The tool counts other public money as extra public cost per site against the same budget, so ₹5 lakh per site cuts the plan from 622 to 404 sites. An officer would expect extra funding to *add* sites. Either the label must say "per-site top-up paid from the same budget", or the logic should treat it as separate money.
- **Higher GST means more sites** (#46). The subsidy is paid on the price before GST. At 18% GST the before-GST price is lower, so the public share falls (Category A ₹14.6 → 13.9 lakh) and the operator pays more. The plan rises from 622 to 628 sites. This is correct for PM E-DRIVE rules, but surprising.
- **Faster chargers mean far fewer sites and no fewer chargers needed** (#33, M5). 120 kW guns give 444 sites and 240 kW give 127 sites, because each site costs more (₹20.5 lakh and ₹58.7 lakh in total). The energy requirement does not fall.
- **Demand settings do not move sites** (see section 2).
- **Technical register tags** (A7, B1 …) and the asterisk (`*` = "no separate map picture") appear on every control. They are useful for audit but meaningless to an officer.

### 4.4 Weakly supported values (assumptions, not data)

These controls exist because the number is unknown; the range is a sensitivity, not evidence:

- operating hours (#30): no Karnataka source;
- service standard (#26): no Indian standard;
- viability utilisation (#28): a cited 8–10% with no stated basis;
- utilisation (#29): cited 2–10%;
- retirement rate (#20): no scrappage data;
- owners without home charging (#18): a scenario;
- verification cost per site (#67): "unsourced 0.05–0.25";
- family weights (#59–61): provisional, not approved;
- region-state thresholds (#41–45): provisional design choices;
- amenity threshold and anchor radius (#36, #38): a proxy for a notified urban list.

Keeping a few of these as "what if" sliders is reasonable. Presenting all of them to an officer invites false precision.

### 4.5 Suggested officer-facing core (for discussion only)

Controls that change results in ways an officer can act on, and that rest on policy or evidence:

1. budget (#55);
2. Efficiency ↔ Equity (#57, or #58);
3. highway spacing (#34);
4. access distance (#39);
5. urban area definition (#37);
6. planning horizon (#11);
7. forecast quantile (#9);
8. premise types (#64);
9. lock / exclude sites (#65);
10. grid and land screens (#51–53);
11. grid-constrained units (#54);
12. minimum sites per unit (#62);
13. lead time (#69);
14. upstream cost when an ESCOM estimate exists (#47).

Everything else could sit behind an "analyst settings" fold. This is a suggestion; the decision is the owner's.

---

## 5. Parameter details

Each entry gives:

- **Where** it is (phase panel and control type);
- **In plain words**, what it means in real life;
- **Why care**, the reason it matters to an officer;
- **Values**, the default and what is allowed;
- **Low / middle / high**, with the measured effect;
- **Back end**, the config key, Python file and test coverage;
- **Limits**.

"Measured" figures come from the browser engine (method in section 9).

### Phase 1 · Evidence and supply

#### 1. Charger listings counted as supply (`supply.grades`)

- **Where:** Phase 1 · drop-down.
- **In plain words:** each listed charging site is graded by how well it is confirmed.
  - Grade A: found in two or more lists (121 sites).
  - Grade B: only in the government BEE list (5,940).
  - Grade C: only in a crowd-sourced map (323).

  This control chooses which grades count as existing chargers.
- **Why care:** if many listed chargers do not really exist, the state needs more new ones. This is the single biggest "how much do we trust the lists?" switch.
- **Values:** A+B+C (default) · A+B · A only.
- **Measured:**

  | Setting | Requirement | Under-served settlements reached | Car units in "Critical shortage" | Sites kept |
  |---|---|---|---|---|
  | A+B+C (default) | 1,942 | 3,501 | 2 | 1.00 |
  | A+B | 2,019 | 3,941 | 7 | 0.85 |
  | A only | 2,939 | 8,372 | — | 0.31 |

  Under **A only**, just 121 sites count: 54 million people would be "far from a charger", and 15 units become "Unknown: the listed inventory cannot carry demand". The site list changes heavily because many places now look unserved.
- **Back end:** Python uses all grades. A grade-A-only run exists only for the highway-gap layer (`gap_layers.json`), and its gap length is checked against the browser. The rest of the grade-filtered results are browser-only, hence **Partially connected**.
- **Limits:** "listed" is not "working"; no source has operating status.

#### 2. Count restricted-access sites as public (`supply.restricted`)

- **Where:** Phase 1 · on/off switch.
- **In plain words:** 7 listed sites are tagged in OpenStreetMap as private or for customers only. Normally they are not counted; switching this on counts them as public.
- **Why care:** this is a small sensitivity check. It has almost no effect today.
- **Values:** off (default) · on.
- **Measured:** on → 6,384 sites counted instead of 6,377; requirement 1,940 instead of 1,942; 621 sites planned; 99% of sites kept.
- **Back end:** Python always excludes restricted sites and has no switch. **Frontend only.**
- **Limits:** turning it on is not evidence that the sites are open to the public.

#### 3. Supply evidence set (`supply.paramSet`)

- **Where:** Phase 1 · drop-down.
- **In plain words:** chooses where charger power and the "is it working" share come from.
  - **Evidence:** each charger's own listed rating where it is plausible, and Karnataka's reported share of working stations (54% / 81% / 85%).
  - **Previous assumptions:** a fixed power per charger type and 55% / 75% / 95% working.
- **Why care:** it decides how much charging the existing network is believed to deliver.
- **Values:** evidence (default) · previous assumptions.
- **Measured:** previous assumptions → car energy need 554 extra chargers instead of 412; listed car capacity 218,000 kWh/day instead of 236,000. The site list is unchanged apart from the field-verification effect (621 sites).
- **Back end:** `energy.supply_parameter_set`, read in `common.py` and `requirements.py`. The previous-baseline combination is parity-checked. **Fully connected.**

#### 4. Charger power assumption by class (`supply.kwLevel`)

- **Where:** Phase 1 · drop-down · marked `*`.
- **In plain words:** the assumed power of a charger whose listed rating is missing or implausible. Low, base or high per class: light-EV, AC car and DC car chargers.
- **Why care:** the effect is small today. Under the evidence set most chargers use their own rating, and vehicles limit how fast they can actually charge.
- **Values:** low · base (default) · high.

  | Level | LEV | AC car | DC car |
  |---|---|---|---|
  | Low | 3.3 kW | 3.3 kW | **30 kW** (the screen says 25, M2) |
  | Base | 3.3 kW | 7.4 kW | 60 kW |
  | High | 12 kW | 22 kW | 120 kW |

- **Measured:**
  - **Low:** 419 extra car chargers instead of 412.
  - **High:** no change in any count; only three units' "capacity band" labels move.
  - **High under the previous evidence set:** no further change either, because delivered power is capped by what the vehicle can draw.
- **Back end:** `energy.charger_kw`, tested in the Python sensitivity table. **Fully connected.**

#### 5. Agency-reported working share of listed chargers (`supply.workingShare`)

- **Where:** Phase 1 · number box · "agency input" badge · marked `*`.
- **In plain words:** if an ESCOM or charge-point operator reports what share of listed chargers actually work, enter it here. It replaces the assumed working share.
- **Why care:** this is the right way to bring real operating data into the plan.
- **Values:** blank (default: no report) · 0–1.
- **Measured:**

  | Reported share | Extra car chargers needed | Notes |
  |---|---|---|
  | 0.3 | 3,719 | the requirement is driven by energy, not norms; 14 units short already, 12 critical |
  | 0.6 | 1,050 | |
  | 0.9 | 247 | |

- **Back end:** no Python setting. **Frontend only.**
- **Limits:** it replaces availability in every scenario, overriding #31.

#### 6. Infrastructure additions, removals and upgrades (`supply.edits`)

- **Where:** Phase 1 list, filled by clicking map points with "Listed chargers" or "All candidates" visible.
- **In plain words:** tell the tool what has changed on the ground:
  - a listed charger has closed (remove);
  - it has gained a fast car gun (upgrade);
  - a candidate premise now has a charger (commission).
- **Why care:** it keeps the plan current between data refreshes, and lets an officer test "what if this site closes?".
- **Values:** empty (default) · any list of edits.
- **Measured:**
  - **Remove one car-capable site:** counted sites −1, little else.
  - **Upgrade one site:** extra car chargers 412 → 411.
  - **Commission one planned candidate:** it becomes existing supply and drops out of the plan, leaving 621 sites.
- **Back end:** none. **Frontend only.**
- **Limits:** an upgrade adds exactly one DC car gun. A commissioned site has one DC car gun and one light-EV gun.

### Phase 2 · Demand and adoption

#### 7. EV adoption multiplier on forecast registrations (`demand.adoption`)

- **Where:** Phase 2 · slider.
- **In plain words:** scales the forecast of new EV registrations after the last observed month. 1.2 means "20% faster uptake than forecast".
- **Why care:** this is a simple "what if adoption is faster or slower?" test for the requirement and timing.
- **Values:** 0.5–1.6, step 0.05; default 1.0.
- **Measured:**

  | Multiplier | EVs at Dec 2027 | Extra car chargers | Car units critical / imminent / existing shortage |
  |---|---|---|---|
  | 0.5 | 1.14 million | 94 | 3 (15 units "Low priority") |
  | 1.0 (default) | 1.35 million | 412 | 13 |
  | 1.6 | 1.61 million | 863 | 14 |

  At every value, **100% of sites are kept** (M7).
- **Back end:** Python applies 0.8 and 1.2 only in a requirement sensitivity table (`scenario_variables.ev_adoption_growth`, `requirements.py`). It does not carry them into region states or dates. **Partially connected.**

#### 8. Settlement weighting (`demand.weighting`)

- **Where:** Phase 2 · drop-down.
- **In plain words:** inside each district unit, where do the people (and so the charging demand) live? Options:
  - **Population (default):** WorldPop 2025 satellite-modelled population, rescaled to Census 2011 district totals.
  - **Population as published:** WorldPop 2025 without the rescaling.
  - **Place type:** a city counts 10, a town 5, a village 1.
- **Why care:** it decides which villages and towns count as most important to reach, and therefore which premises are picked.
- **Values:** population (default) · population as published · place type.
- **Measured:**
  - **Population as published:** 98% of sites kept; 3,493 settlements and 7.99 million people reached.
  - **Place type:** 85% kept; 3,549 settlements and 7.62 million people reached.

  Statewide totals do not change.
- **Back end:** `access.settlement_weighting`, in `gaps.py` and `planner.py`; parity-checked, including against the pre-population baseline. **Fully connected.**
- **Limits:** WorldPop is a modelled estimate; Census 2011 is old.

#### 9. Forecast quantile used for planning (`demand.quantile`)

- **Where:** Phase 2 · drop-down.
- **In plain words:** plan on the low (P10), central (P50) or high (P90) EV forecast.
- **Why care:** this is the standard "cautious vs ambitious" choice for the requirement and shortage timing.
- **Values:** P10 · P50 (default) · P90.
- **Measured:**

  | Quantile | EVs at Dec 2027 | Extra car chargers | Car units critical / imminent / existing shortage |
  |---|---|---|---|
  | P10 | 1.23 million | 174 | 7 |
  | P50 (default) | 1.35 million | 412 | 13 |
  | P90 | 1.74 million | 602 | 14 |

  100% of sites kept at every quantile.
- **Back end:** Python computes P10/P50/P90 requirement scenarios (`requirements.py`), and the browser matches them in parity. **Fully connected.**

#### 10. Forecast interval method (`demand.interval`)

- **Where:** Phase 2 · drop-down · marked `*`.
- **In plain words:** how wide the low and high forecasts are. The forecast is right about 7 times in 10 rather than the target 8.
- **Why care:** it matters only if you plan on P10 or P90, or read the uncertainty band.
- **Values:** pooled (default) · empirical (previous) · pooled_level (experimental, wider).
- **Measured:**
  - **At P50:**
    - empirical → 1.43 million EVs instead of 1.35 million, because its segment forecasts do not add up to the statewide forecast;
    - pooled_level → **no change**.
  - **At P90:**

    | Method | EVs at Dec 2027 |
    |---|---|
    | pooled | 1.74 million |
    | pooled_level | 1.65 million |
    | empirical | 1.58 million |

- **Back end:** `forecast.interval`, in `forecast.py`. The pooled_level paths are checked against Python. **Fully connected.**
- **Limits:** no method meets the 80% coverage target. Analyst setting.

#### 11. Planning horizon (`demand.horizon`)

- **Where:** Phase 2 · drop-down.
- **In plain words:** the date the statewide requirement is planned for.
- **Why care:** further out means more EVs and a larger requirement. Beyond about 2029 the energy need, not the norms, sets the requirement.
- **Values:** 2026-12 · 2027-06 · 2027-12 (default) · 2028-12 · 2029-12 · 2030-12.
- **Measured:**

  | Horizon | Extra car chargers | Requirement |
  |---|---|---|
  | 2026-12 | 44 | 1,942 (norms) |
  | 2027-06 | 100 | 1,942 (norms) |
  | 2027-12 (default) | 412 | 1,942 (norms) |
  | 2028-12 | 1,376 | 1,942 (norms) |
  | 2029-12 | 3,000 | 3,000 (energy) |
  | 2030-12 | 5,648 | 5,648 (energy) |

  100% of sites kept.
- **Back end:** Python computes every horizon, and the browser matches them in parity. **Fully connected.**
- **Limits:** anything later than 12 months after the last data month (2026-09) is unvalidated, **including the default** (M6).

#### 12. Assess district-unit states at (`demand.assessAt`)

- **Where:** Phase 2 · drop-down.
- **In plain words:** judge each unit's state on today's fleet (default) or the fleet expected at the planning horizon.
- **Why care:** the horizon option shows where shortages will be, not where they are now.
- **Values:** now (default) · planning horizon.
- **Measured:** horizon → car units in "Critical shortage" rise from 2 to 5. The units needing field verification jump to 611 sites, so new sites fall to 615 (99% kept).

  At "now", units' "extra car chargers" sum to 26, while the statewide Dec-2027 figure is 412. The two figures use different dates; this is easy to misread.
- **Back end:** Python always uses today's fleet for unit states (`requirements.py`, `fleet_now`). **Frontend only** (the default matches Python).

#### 13. Segments in public charging demand (`demand.segments`)

- **Where:** Phase 2 · tick boxes · marked `*`.
- **In plain words:** which vehicle types count towards public charging: private and hired two-wheelers, e-autos, private cars and taxis. Buses and goods vehicles charge at depots and are never included.
- **Why care:** for example, it lets an officer exclude two-wheelers, which mostly charge at home.
- **Values:** all five (default) · any subset.
- **Measured:** dropping both two-wheeler types sets light-EV energy need to 0. The light-EV unit states change from "Unknown" to a normal mix. Car results and sites are unchanged.
- **Back end:** Python uses the fixed set in `segments.*.public_planning` and has no per-run choice. **Partially connected.**

#### 14. Demand factor set (`demand.paramSet`)

- **Where:** Phase 2 · drop-down · marked `*`.
- **In plain words:** chooses where daily distance, energy per km and public-charging share come from:
  - **Evidence:** the 2023 Bengaluru EV-owner survey and certified vehicle efficiency;
  - **Previous assumptions.**
- **Why care:** it changes how much public energy each EV needs.
- **Values:** evidence (default) · previous assumptions.
- **Measured:** previous → car demand 313,000 kWh/day instead of 252,000, but the capacity estimate rises more, so extra car chargers fall to 298. Light-EV need falls from 109,259 to 49,283. 22 of 29 units have no car shortage date in the window. Site list 99% kept.
- **Back end:** `energy.parameter_set`, parity-checked. **Fully connected.**

#### 15–17. Daily km per vehicle, Energy per km, Public charging share (`demand.km`, `demand.kwh`, `demand.public`)

- **Where:** Phase 2 · three drop-downs · marked `*`.
- **In plain words:**
  - **daily km:** how far each vehicle travels per day;
  - **energy per km:** electricity used per km;
  - **public share:** the share of owners who mainly charge at public chargers.

  Each has a low, base and high level from survey ranges.
- **Why care:** demand equals vehicles × km × energy per km × public share, so each moves the energy requirement directly.
- **Values:** low · base (default) · high, for each.
- **Measured** (extra car chargers; base 412):

  | Control | Low | High | Other effects |
  |---|---|---|---|
  | km | 71 | 947 | |
  | kWh/km | car unchanged (low = base); light-EV need falls | 1,745 | high is the old real-world assumption; 6 units short now |
  | Public share | 101 | 875 | |

  Sites are 99–100% kept.
- **Back end:** `energy.km_per_day`, `kwh_per_km` and `public_share`, tested in the Python sensitivity table. **Fully connected.**
- **Limits:** survey of Bengaluru only. The public share is the stated main location, not metered energy.

#### 18. Change in owners without home charging (`demand.homeBlocked`)

- **Where:** Phase 2 · slider · marked `*`.
- **In plain words:** a "what if more people cannot charge at home?" test. +0.2 moves a fifth of the way from today's public share to the share seen among owners with no home charger (80%).
- **Why care:** this tests apartment-heavy growth.
- **Values:** −0.1 to +0.3, step 0.05; default 0.
- **Measured:** −0.1 → 258 extra car chargers; +0.1 → 568; +0.3 → 893.
- **Back end:** Python computes only the low and high scenario values (`scenario_variables.home_charging_blocked`). **Partially connected.**
- **Limits:** a scenario, not data.

#### 19. Fleet basis (`demand.fleetBasis`)

- **Where:** Phase 2 · drop-down.
- **In plain words:** count every EV registered since 2003 (default), or only those since January 2022 (the earlier, simpler proxy).
- **Why care:** older EVs still on the road need charging too.
- **Values:** registered stock (default) · since 2022.
- **Measured:** since 2022 → 1.29 million EVs instead of 1.35 million; 341 extra car chargers. Sites unchanged.
- **Back end:** `energy.fleet_basis`, parity-checked. **Fully connected.**
- **Limits:** no retirement is applied (see #20).

#### 20. Annual EV retirement rate (`demand.retirement`)

- **Where:** Phase 2 · slider · marked `*`.
- **In plain words:** the share of EVs scrapped each year.
- **Why care:** scrapped vehicles need no charging.
- **Values:** 0–0.10, step 0.01; default 0.
- **Measured:**

  | Rate | EVs at Dec 2027 | Extra car chargers |
  |---|---|---|
  | 5% | 1.19 million | 236 |
  | 10% | 1.06 million | 109 |

- **Back end:** none; Python assumes no retirement. **Frontend only.**
- **Limits:** no scrappage data by fuel type is published.

#### 21. Agency-reported fleet additions (`demand.fleetAdditions`)

- **Where:** Phase 2 · form (unit, vehicle type, number, month) · "agency input" badge.
- **In plain words:** add a known fleet purchase, such as 500 e-autos for a city scheme from a given month.
- **Why care:** it captures known future demand the trend forecast cannot see.
- **Values:** empty (default) · any list.
- **Measured:** +5,000 e-autos in one unit raised light-EV energy need slightly (109,259 → 109,459). No unit state or site changed.
- **Back end:** none. **Frontend only.**
- **Limits:** depot-charged fleets (e.g. state e-buses) should not be entered.

### Phase 3 · Capacity, norms and need

#### 22. Energy requirement: spatial pooling (`cap.aggregation`)

- **Where:** Phase 3 · drop-down · marked `*`.
- **In plain words:** can spare chargers in one district cover a shortfall in another?
  - **No:** add up each unit's shortfall (default).
  - **Yes:** net out the whole state (previous).
- **Values:** unit sum (default) · statewide net.
- **Measured:** statewide net → 138 extra car chargers instead of 412. Nothing else changes, because the norms still set the requirement.
- **Back end:** `energy.requirement_aggregation`; both options parity-checked. **Fully connected.**

#### 23. Inventory check (`states.inventoryCheck`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** if forecast demand is more than every listed charger could supply running 24 hours, the list must be incomplete. Such units are labelled "listed inventory cannot carry demand" rather than "shortage".
- **Values:** on (default) · off.
- **Measured:** off → the 27 light-EV units labelled "Unknown" become 13 "Emerging shortage", 12 "Critical", 2 "Existing shortage" and 2 "Possible mismatch". Car states and sites are unchanged.
- **Back end:** `region_states.thresholds.inventory_check`. **Fully connected.**
- **Limits:** it currently only affects light EVs, where listings are very incomplete.

#### 24. Capacity evidence scenario (`cap.scenario`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** how much of the listed network to believe:
  - **low:** only well-confirmed sites, at low working share;
  - **central:** each site weighted by confidence;
  - **high:** every listing, at high working share.
- **Values:** low · central (default) · high.
- **Measured:**

  | Scenario | Extra car chargers | Units' extra chargers (sum) | Car capacity (kWh/day) |
  |---|---|---|---|
  | low | 1,708 | 478 | 119,000 |
  | central (default) | 412 | 26 | 236,000 |
  | high | 103 | 6 | 341,000 |

  Region states do **not** change, because they always use central. The requirement stays 1,942 because the norms bind.
- **Back end:** `energy.capacity_scenarios`, parity-checked. **Fully connected.**

#### 25. Capacity model (`cap.model`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** how to estimate what a charger can deliver per day.
  - **Layered (default):** based on how much can be delivered before queues get too long at the busy hour.
  - **Previous:** average observed use (about 5%) treated as the maximum.
- **Why care:** the previous model assumes chargers can never be busier than today, which makes every area look short.
- **Values:** layered (default) · previous.
- **Measured:** previous → requirement 5,119 (energy-driven); 26 units "already short"; car states collapse to 12 Critical, 10 Emerging, 3 Growth, 2 Existing shortage and 2 Possible mismatch. Sites 99% kept.
- **Back end:** `energy.capacity_model`; both options parity-checked. **Fully connected.**

#### 26. Planning service standard (`cap.service`)

- **Where:** Phase 3 · drop-down · marked `*`.
- **In plain words:** how long a queue is acceptable at the busiest hour:
  - **strict:** at most 20% of arriving drivers wait;
  - **base:** 30%;
  - **tolerant:** 50%.

  A stricter standard means each charger "counts" for less.
- **Values:** strict · base (default) · tolerant.
- **Measured:** strict → 898 extra car chargers and 5 units short now; tolerant → 72 and 1 unit short now.
- **Back end:** `energy.capacity_model.levels.service`. **Fully connected.** It works only under the layered model (M10).
- **Limits:** no Indian standard exists; this is an assumption.

#### 27. Power vehicles draw (`cap.power`)

- **Where:** Phase 3 · drop-down · marked `*`.
- **In plain words:** a charger can only deliver what the vehicle accepts. Options:
  - **Low:** all two-wheelers charge slowly (0.78 kW).
  - **Base:** surveyed values (cars 3.3 kW AC / 25 kW DC).
  - **High:** vehicles never limit the charger.
- **Values:** low · base (default) · high.
- **Measured:**
  - **Low:** light-EV need rises from 109,259 to 146,171 chargers' worth; cars unchanged.
  - **High:** extra car chargers fall to 16 and car capacity doubles (513,000 kWh/day); no unit is short now.
- **Back end:** `energy.capacity_model.levels.power`. **Fully connected.** Layered model only.
- **Limits:** this cap is why faster chargers add no capacity (M5).

#### 28. Viability utilisation (`cap.viability`)

- **Where:** Phase 3 · slider · marked `*`.
- **In plain words:** the share of a charger's 24-hour capacity that must be used for it to pay its way. Below it, the unit is labelled "below viability".
- **Values:** 0.04–0.15, step 0.01; default 0.09.
- **Measured:** only labels change.
  - At 0.04: 14 units "below viability" (default 23), 12 "within practical capacity".
  - At 0.15: 26 "below viability".
  - No counts or sites change.
- **Back end:** `energy.capacity_model.viability_utilisation_24h`. **Fully connected.** Layered model only.
- **Limits:** cited 8–10%, basis not stated.

#### 29. Charger utilisation u (previous model only) (`cap.utilisation`)

- **Where:** Phase 3 · slider · marked `*`.
- **In plain words:** used only by the previous capacity model: the share of hours a charger is in use.
- **Values:** 0.02–0.20, step 0.01; default 0.05.
- **Measured:** **no effect under the default model.** Under the previous model:

  | u | Requirement | Notes |
  |---|---|---|
  | 0.02 | 13,611 | all 29 units short now |
  | 0.10 | 2,295 | |
  | 0.20 | 1,942 | 909 extra car chargers |

- **Back end:** `energy.utilisation`. **Fully connected,** but inactive by default.
- **Officer view:** hide unless the previous model is chosen.

#### 30. Operating hours per day (`cap.hours`)

- **Where:** Phase 3 · slider · marked `*`.
- **In plain words:** hours a public charger is open.
- **Values:** 8–24, step 1; default 18.
- **Measured:**

  | Hours | Extra car chargers | Other effects |
  |---|---|---|
  | 8 | 858 | 614 sites, via field verification |
  | 12 | 582 | |
  | 14 | 490 | |
  | 16 | 421 | |
  | 18 (default) | 412 | |
  | 24 | 412 | identical to 18 |

- **Back end:** `energy.hours_per_day`. **Fully connected.**
- **Limits:** no Karnataka source. It is dead above about 17 hours because busy-hour queuing, not opening hours, limits capacity.

#### 31. Availability a (`cap.availability`)

- **Where:** Phase 3 · drop-down · marked `*`.
- **In plain words:** the share of listed chargers that are working. Values are taken from Karnataka reports: 54% (BESCOM app check, Jan 2025), 81% (pooled), 85% (oil-company report, Mar 2026).
- **Values:** linked to scenario (default) · low · base · high.
- **Measured:** low → 1,352 extra car chargers, 6 units short now, 615 sites; high → 340. **Base gives exactly the default** (central uses base).
- **Back end:** Python ties availability to the capacity scenario (`energy.capacity_scenarios.*.availability`) and has no separate override. **Partially connected.**
- **Limits:** point-in-time status, not uptime.

#### 32. Connector compatibility matrix (`cap.compat`)

- **Where:** Phase 3 · drop-down · marked `*`.
- **In plain words:** which vehicles can use which plug types. "High" assumes more cross-compatibility.
- **Values:** linked to scenario (default) · base · high.
- **Measured:** high → 316 extra car chargers. **Base = default.**
- **Back end:** Python sets compatibility per capacity scenario and runs "high" once as a sensitivity. **Partially connected.**

#### 33. New car-charger technology (`tech.carKw`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** the fast car charger installed at each new site: 60, 120 or 240 kW. Two 12 kW light-EV guns are always added (the BESCOM standard layout).
- **Why care:** faster chargers cost much more per site, so the same budget buys far fewer sites.
- **Values:** 60 kW (default) · 120 kW · 240 kW.
- **Measured:**

  | Charger | Total cost per site | Sites planned | Settlements reached | Sites kept | Transformer |
  |---|---|---|---|---|---|
  | 60 kW (default) | ₹14.9 lakh | 622 | 3,501 | 1.00 | 100 kVA |
  | 120 kW | ₹20.5 lakh | 444 | 2,743 | 0.71 | 250 kVA |
  | 240 kW | ₹58.7 lakh | 127 | 897 | 0.20 | 500 kVA |

  The charger requirement does not change (M5).
- **Back end:** Python uses a fixed 60 kW site layout (`planner.site_configuration`). The 120 and 240 kW benchmark costs come from the config but are used only in the browser. **Partially connected.**

#### 34. Highway charging spacing (`norm.spacing`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** the national norm says a fast charger every so many km along highways. Shorter spacing means more highway gaps.
- **Why care:** it sets about two-thirds of the requirement, and changes where sites go along highways.
- **Values:** 15 km · 20 km (default, Ministry of Power 2024) · 25 km (2022 norm).
- **Measured:**

  | Spacing | Requirement | Highway gap length | Sites kept |
  |---|---|---|---|
  | 15 km | 2,355 | 19,400 km | 0.84 |
  | 20 km (default) | 1,942 | 17,910 km | 1.00 |
  | 25 km | 1,687 | 16,656 km | 0.87 |

- **Back end:** `norms.highway_spacing_km`; parity-checked at 15, 20 and 25. **Fully connected.**

#### 35. Count corridor sites on both sides (`norm.bothSides`)

- **Where:** Phase 3 · on/off · marked `*`.
- **In plain words:** read the norm literally as "one charger on each side of the road" (doubling highway sites), or one site serving both directions (default).
- **Values:** off (default) · on.
- **Measured:** on → requirement 3,166 (highway part 2,448 instead of 1,224). The site list is unchanged, because the planner cannot see road sides.
- **Back end:** Python reports the both-sides count, but its requirement uses one side. **Partially connected.**

#### 36. Urban-proxy amenity threshold (`norm.urbanK`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** with no official list of urban areas, a 1 km square counts as "town" if it has a city or town point, or at least this many amenities (shops, schools …) near a town.
- **Values:** 3 · 5 (default) · 10 amenities.
- **Measured:**

  | Threshold | Town gap squares | Requirement | Sites kept |
  |---|---|---|---|
  | 3 | 1,047 | 2,271 | 0.94 |
  | 5 (default) | 718 | 1,942 | 1.00 |
  | 10 | 444 | 1,668 | 0.75 |

- **Back end:** `norms.urban_proxy_amenity_min`; parity-checked at 3, 5 and 10. **Fully connected.** **Ignored unless the urban definition is "OSM proxy"** (M9).

#### 37. Urban area definition (`norm.urbanBasis`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** which map decides what counts as a town:
  - **OSM proxy (default):** amenity counting.
  - **K-GIS town boundaries:** the official limits of 319 municipal bodies. These include a lot of farmland.
  - **GHSL:** satellite-detected built-up areas.
- **Why care:** this is the biggest single driver of the town part of the requirement.
- **Values:** OSM proxy (default) · K-GIS ULB · GHSL.
- **Measured:**

  | Definition | Urban squares | Town gap squares | Requirement | Sites planned | Sites kept |
  |---|---|---|---|---|---|
  | OSM proxy (default) | 1,493 | 718 | 1,942 | 622 | 1.00 |
  | K-GIS ULB | about 8,700 | 7,464 | 8,688 | 643 | 0.62 |
  | GHSL | — | 4,389 | 5,613 | 639 | 0.68 |

- **Back end:** `norms.urban_basis`; all three parity-checked. **Fully connected.**
- **Limits:** none of the three is a gazette notification.

#### 38. Urban anchor radius (`norm.anchorR`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** an amenity-rich square counts as town only if it lies within this distance of a named town or city. This stops busy rural spots being treated as urban.
- **Values:** 2 · 3 (default) · 5 km.
- **Measured:** 2 km → 684 town gap squares and requirement 1,908; 5 km → 768 and 1,992. 95% of sites kept.
- **Back end:** `norms.urban_anchor_radius_km`. **Fully connected** (parity only at the default). **Ignored unless OSM proxy** (M9).

#### 39. Access threshold (`access.threshold`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** how far by road is "too far" from a car-capable charger. Villages and towns beyond it are "under-served", and the planner tries to bring them within it.
- **Values:** 5 · 10 (default) · 20 km.
- **Measured:**

  | Threshold | Settlements beyond | People beyond | Under-served reached by plan | Sites kept |
  |---|---|---|---|---|
  | 5 km | 77% | 40.2 million | 1,523 | 0.89 |
  | 10 km (default) | 52% | 26.8 million | 3,501 | 1.00 |
  | 20 km | 18% | 9.4 million | 2,725 | 0.91 |

- **Back end:** `planner.coverage.settlement_radius_km`; parity-checked at 5, 10 and 20. **Fully connected.**

#### 40. Road detour factor (`access.detour`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** roads are not straight. Road distance is estimated as straight-line distance × this factor, measured on Karnataka roads: median 1.32, typical range 1.20–1.51.
- **Values:** 1.2 · 1.32 (default) · 1.51 (the menu offers the config's sensitivity values).
- **Measured:** 1.2 → 47.7% of settlements beyond 10 km (24.4 million people); 1.51 → 58.5% (29.9 million). Sites 96–97% kept.
- **Back end:** `access.detour_factor`. **Fully connected.**

#### 41. Pressure quantile (`states.pressureQ`)

- **Where:** Phase 3 · slider.
- **In plain words:** a unit is "high pressure" if its demand-to-capacity ratio is in the top part of all units. This sets the cut-off: 0.5 = top half.
- **Values:** 0.25–0.90, step 0.05; default 0.5.
- **Measured:** 0.25 → 16 units "Imminent risk" (default 10); 0.9 → no "Imminent risk" and 23 "Growth zone". Sites unchanged.
- **Back end:** `region_states.thresholds.pressure_quantile`. **Fully connected.**
- **Limits:** a design choice, not a standard.

#### 42. Capacity-short ratio D/C (`states.capRatio`)

- **Where:** Phase 3 · slider.
- **In plain words:** a unit is "short" when demand is more than this many times its capacity. 1.0 = demand exceeds capacity.
- **Values:** 0.5–3.0, step 0.1; default 1.0.
- **Measured:** 0.5 → 6 "Critical shortage" (default 2); 1.8 or 3 → none critical and 12 "Imminent risk".
- **Back end:** `region_states.thresholds.capacity_insufficient_ratio`. **Fully connected.** No change above about 1.8.

#### 43. Rising-trend ratio (`states.risingRatio`)

- **Where:** Phase 3 · slider.
- **In plain words:** a unit is "rising" if next year's forecast registrations exceed last year's by this ratio.
- **Values:** 0.8–1.5, step 0.05; default 1.0.
- **Measured:** 0.8 → 3 "Critical shortage"; 1.15 → 7 "Low priority" and 7 "Busy, served"; 1.5 → 13 "Low priority" and only 2 "Growth zone".
- **Back end:** `region_states.thresholds.rising_ratio`. **Fully connected.**

#### 44. Trend: local growth signal (`states.trendMethod`)

- **Where:** Phase 3 · drop-down.
- **In plain words:** should each unit's growth reflect its own recent momentum, damped for noise (default)? Or should every unit grow at the statewide rate?
- **Values:** local (default) · statewide.
- **Measured:** statewide → 15 "Growth zone", 11 "Imminent risk", 3 "Critical shortage".
- **Back end:** `region_states.trend_method`. **Fully connected.**
- **Limits:** local momentum predicts only about 6 months ahead.

#### 45. Minimum registrations (last 12 months) (`states.minReg`)

- **Where:** Phase 3 · number box.
- **In plain words:** units with fewer new EVs than this in the past year are labelled "Unknown (evidence too weak)" instead of being classified.
- **Values:** 0–5,000, step 50; default 300.
- **Measured:** 0–300 identical; 2,500 → 8 units "Unknown"; 5,000 → 18 "Unknown". The extra verification shrinks the plan slightly (617 sites).
- **Back end:** `region_states.thresholds.min_registrations_last_12m`. **Fully connected.**

### Phase 4 · Costs, funding and grid

#### 46. GST on EVSE (`cost.gst`)

- **Where:** Phase 4 · drop-down · marked `*`.
- **In plain words:** GST rate on charging equipment. The subsidy is paid on the price before GST.
- **Values:** 5% (default, current) · 18%.
- **Measured:** 18% →
  - Category A public cost ₹14.6 → 13.9 lakh per site;
  - Category B ₹11.0 → 10.5 lakh;
  - Category C unchanged;
  - 628 sites (counter-intuitive, see section 4.3).
- **Back end:** `costing.gst_rate_on_evse`, in `costing.py`. **Fully connected.**

#### 47. Upstream (grid connection) cost per site (`cost.upstream`)

- **Where:** Phase 4 · number box · "agency input" badge · marked `*`.
- **In plain words:** what it costs to connect a site to the grid (transformer, cable). Leave it blank to use the estimate; enter an ESCOM demand-note figure to replace it.
- **Why care:** grid connection is more than half of each site's cost, so it strongly changes how many sites the budget buys.
- **Values:** blank (default: ESCOM Schedule of Rates 2025-26 estimate, ₹8.27 lakh; **the screen wrongly says the 2022 placeholder**, M1) · ₹0–100 lakh.
- **Measured:**

  | Entered cost | Sites planned | Settlements reached | Notes |
  |---|---|---|---|
  | ₹0 | 2,509 | 4,488 | spends only ₹3,066 lakh: every useful candidate is bought |
  | blank (default) | 622 | 3,501 | |
  | ₹10 lakh | 535 | 3,140 | |
  | ₹50 lakh | 121 | 910 | |
  | ₹100 lakh | 61 | 533 | |

- **Back end:** the default basis is `costing.upstream_basis` in Python. The typed override is browser-only, and one figure applies to every site. **Partially connected.**

#### 48. Other public funding per site (`cost.otherFunding`)

- **Where:** Phase 4 · number box · marked `*`.
- **In plain words:** money from another public scheme added to each site. It is counted as extra public cost against the same budget, reducing what the operator pays.
- **Values:** ₹0–50 lakh, step 0.5; default 0.
- **Measured:**

  | Funding per site | Sites planned | Settlements reached |
  |---|---|---|
  | ₹0 (default) | 622 | 3,501 |
  | ₹5 lakh | 404 | 2,573 |
  | ₹10 lakh | 335 | 2,107 |
  | ₹25 lakh | 335 | 2,107 |
  | ₹50 lakh | 335 | 2,107 |

  It saturates because public cost is capped at the total site cost (₹14.9 lakh).
- **Back end:** `costing.other_public_funding_inr_lakh`, in `costing.py` and `decision.py`. **Fully connected.** Confusing (section 4.3).

#### 49. Category for untagged fuel stations (`cost.fuelCategory`)

- **Where:** Phase 4 · drop-down.
- **In plain words:** many fuel stations in the map have no owner tag. By default they are treated as private (Category C, less subsidy). An officer can instead assume they are oil-company outlets (Category B, more subsidy).
- **Values:** C (default) · B.
- **Measured:** B → these stations cost the public ₹11.0 lakh instead of ₹6.6 lakh, so fewer are bought (190 fuel stations instead of 275). 559 sites; 76% kept.
- **Back end:** none. Python always applies its own rule. **Frontend only.**

#### 50. Substation layer for grid screening (`grid.basis`)

- **Where:** Phase 4 · drop-down.
- **In plain words:** which map of electricity substations is used to judge how close each site is to the grid:
  - **OpenStreetMap (default):** includes small substations but rarely states voltage.
  - **KPTCL official 66 kV and above.**
  - **KPTCL including proposed.**

  The distance sets a "grid risk" label: low within 2 km, medium within 10 km, high beyond.
- **Values:** OSM (default) · KPTCL existing · KPTCL + proposed.
- **Measured:** on its own, **only the risk labels change**:

  | Layer | Low risk | Medium risk | High risk |
  |---|---|---|---|
  | OSM (default) | 340 | 233 | 49 |
  | KPTCL existing | 296 | 268 | 58 |
  | KPTCL + proposed | 317 | 276 | 29 |

  Combined with #51, it decides which sites are excluded.
- **Back end:** `decision.grid_basis`; parity-checked. **Fully connected.**
- **Limits:** distance only. No capacity or loading data are public.

#### 51. Maximum distance to a substation (`grid.maxSubKm`)

- **Where:** Phase 4 · drop-down.
- **In plain words:** exclude candidate premises farther than this from a substation on the selected layer.
- **Values:** no limit (default) · 10 · 5 · 2 km.
- **Measured** (OSM layer):

  | Limit | Candidates excluded | Sites planned | Settlements reached | Sites kept | Notes |
  |---|---|---|---|---|---|
  | 10 km | 192 | 615 | 3,271 | 0.86 | |
  | 5 km | 417 | 613 | 2,942 | 0.74 | |
  | 2 km | 1,493 | 611 | 2,339 | 0.38 | all sites "low risk" |
  | 2 km (KPTCL layer) | 2,381 | 598 | — | 0.32 | |

- **Back end:** `decision.grid_basis` plus the browser filter; the 5 km filter is parity-checked per layer. **Fully connected.**

#### 52. BESCOM transformer screen (`grid.dtScreen`)

- **Where:** Phase 4 · drop-down.
- **In plain words:** in the BESCOM area, keep only candidates within 250 m (or 500 m) of a local distribution transformer rated at least 100. The unit is not stated; it is probably kVA, the size BESCOM's standard site needs. Nearby transformers usually mean a cheaper, faster connection.
  - Candidates outside BESCOM are not screened.
  - Neither are candidates in the 192 BESCOM sections the transformer data does not cover (mostly central Bengaluru).
- **Values:** off (default) · 250 m · 500 m.
- **Measured:** 250 m → 507 candidates excluded, 616 sites, 83% kept; 500 m → 393 excluded, 85% kept.
- **Back end:** `decision.dt_screen`; parity-checked. **Fully connected.**
- **Limits:** nameplate only; spare capacity is unknown.

#### 53. Public land screen (`land.screen`)

- **Where:** Phase 4 · drop-down. Added by the other session.
- **In plain words:** keep only candidates that are public premises (government offices, bus stations, municipal parking, K-GIS transport sites) or that stand on a survey parcel mostly recorded as government land (default threshold 50%).
- **Why care:** public land is usually easier and cheaper to secure.
- **Values:** off (default) · public.
- **Measured:** public → 2,477 candidates excluded, 605 sites, only 27% of default sites kept, 2,328 settlements reached. Bus stations double (342) and fuel stations drop (97).
- **Back end:** `decision.land_screen`; parity-checked. **Fully connected.**
- **Limits:** government ownership is not legal availability or departmental consent.

#### 54. ESCOM-reported grid-constrained units (`grid.constrained`)

- **Where:** Phase 4 · tick list of units · "agency input" badge.
- **In plain words:** if an ESCOM says the grid in a unit cannot take new load until it is upgraded, tick it. No new sites are planned there.
- **Values:** none (default) · any units.
- **Measured:** one unit ticked → 47 candidates excluded, 616 sites, 95% kept.
- **Back end:** none. **Frontend only.**

### Phase 5 · Sites, budget and delivery

#### 55. Public budget (`plan.budget`)

- **Where:** Phase 5 · slider.
- **In plain words:** the public money available for new sites, field checks and back-up sites.
- **Values:** ₹0–15,000 lakh, step 250; default 5,000 (illustrative, not a sanctioned amount).
- **Measured:**

  | Budget | Sites planned | Settlements reached | Highway gap closed | Sites kept |
  |---|---|---|---|---|
  | ₹0 | 0 | 0 | — | — |
  | ₹5,000 lakh (default) | 622 | 3,501 | 42% | 1.00 |
  | ₹7,500 lakh | 924 | 4,239 | — | 0.67 |
  | ₹15,000 lakh | 1,791 | 4,711 | — | 0.35 |

- **Back end:** `planner.budgets_inr_lakh`; parity-checked. **Fully connected.**

#### 56. Settlement objective (efficiency) (`plan.objective`)

- **Where:** Phase 5 · drop-down.
- **In plain words:** how the planner scores reaching under-served places:
  - **access gained (default):** each place counts by how many km closer it gets to a charger, times its demand;
  - **previous:** each place counts only if it is brought fully inside the access distance.
- **Values:** access gained (default) · settlements crossing the threshold.
- **Measured:** previous → 4,034 settlements and 8.63 million people reached, 624 sites, 68% kept.
- **Back end:** `planner.coverage.settlement_objective`. **Fully connected.** Ignored in equity mode; overlaps with #57 (M8).

#### 57. Equity priority (`plan.equity`)

- **Where:** Phase 5 · slider.
- **In plain words:** 0% = serve the most demand per rupee; 100% = reach as many under-served places as possible.
- **Values:** 0–100%, step 5; default 0.
- **Measured:**

  | Priority | Settlements reached | People reached | Sites kept |
  |---|---|---|---|
  | 0% (default) | 3,501 | 7.74 million | 1.00 |
  | 50% | 3,881 | 8.36 million | 0.87 |
  | 100% | 4,034 | 8.63 million | 0.68 |

  The 100% result is **identical to** the previous settlement objective (#56).
- **Back end:** `planner.coverage.equity_priority`; parity-checked at 0/25/50/75/100%. **Fully connected.** Works only in efficiency mode with the access-gain objective (M8).

#### 58. Objective (`plan.mode`)

- **Where:** Phase 5 · drop-down.
- **In plain words:**
  - **Efficiency:** weight places by forecast EV registrations.
  - **Equity:** weight places by people, whatever their EV numbers.
- **Values:** efficiency (default) · equity.
- **Measured:** equity → 626 sites, 4,000 settlements and 8.71 million people reached, 69% kept.
- **Back end:** `planner.modes`; both parity-checked. **Fully connected.**

#### 59–61. Weights: corridor gaps, urban grid gaps, under-served settlements (`plan.wCorridor`, `plan.wUrban`, `plan.wSettlement`)

- **Where:** Phase 5 · three sliders.
- **In plain words:** how much the planner values each kind of gap: highways, towns, villages. 0 = ignore it; 3 = triple its importance.
- **Values:** 0–3, step 0.25; default 1 each.
- **Measured** (default: highway gap closed 42%, town squares covered 345, settlements reached 3,501):

  | Weight changed | Value | Highway gap closed | Town squares covered | Settlements reached | Sites kept |
  |---|---|---|---|---|---|
  | Corridor | 0 | 27% | — | 3,058 | 0.58 |
  | Corridor | 3 | 43.5% | — | 3,565 | 0.87 |
  | Urban | 0 | — | 110 | 4,205 | 0.42 |
  | Urban | 3 | — | 369 | 3,346 | 0.90 |
  | Settlement | 0 | — | — | 3,293 | 0.72 |
  | Settlement | 3 | — | — | 3,674 | 0.80 |

  With urban weight 0, the money moves to villages.
- **Back end:** `planner.family_weights`. **Fully connected** (parity only at the default).
- **Limits:** provisional and unapproved. The "objective" figure is not comparable across weight settings.

#### 62. Minimum new sites per district unit (`plan.floor`)

- **Where:** Phase 5 · number box.
- **In plain words:** guarantee every unit at least this many new sites before the rest of the budget is spent on best value.
- **Values:** 0–10; default 0.
- **Measured:** 1 → almost no change (99.7% of sites kept); 3 → 625 sites, 96% kept; 10 → 641 sites, 3,120 settlements, 70% kept.
- **Back end:** none. **Frontend only.**

#### 63. Category A share cap of subsidy (`plan.catACap`)

- **Where:** Phase 5 · slider · marked `*`.
- **In plain words:** PM E-DRIVE guidance prefers that fully subsidised Category A sites (government premises) take no more than about 20% of subsidy.
- **Values:** 0–1, step 0.05; default 0.2.
- **Measured:**

  | Cap | Sites planned | Category A sites | Notes |
  |---|---|---|---|
  | 0 | 675 | 5 | |
  | 0.1 | 649 | — | |
  | 0.2 (default) | 622 | 67 | the plan already spends 19.5% on Category A |
  | 0.5 or 1 | 622 | 67 | identical to default |

- **Back end:** `planner.category_a_share_cap`. **Fully connected.**

#### 64. Candidate premise types (`plan.kinds`)

- **Where:** Phase 5 · tick boxes.
- **In plain words:** which kinds of place may host a new charger:
  - fuel stations;
  - public parking;
  - bus stations;
  - government premises;
  - (new) K-GIS public transport premises: state bus terminals and depots, railway and metro stations, truck terminals.
- **Values:** the four OpenStreetMap kinds (default) · any subset · plus K-GIS.
- **Measured:**

  | Selection | Sites planned | Settlements reached | Sites kept | Notes |
  |---|---|---|---|---|
  | Fuel only | 640 | 3,024 | 0.27 | |
  | No fuel | 641 | 2,449 | 0.34 | |
  | Plus K-GIS premises | 611 | 4,106 | — | highway gap closed 47%; 38 bus terminals, 24 railway stations |

- **Back end:** Python supports "OSM" or "OSM + K-GIS" (`planner.candidate_sources`, parity-checked) but not dropping individual kinds. **Partially connected.**

#### 65. Locked and excluded candidates (`plan.locks`)

- **Where:** Phase 5 list, filled by clicking sites on the map.
- **In plain words:**
  - **lock:** "fund this site whatever the score";
  - **exclude:** "never fund this site", for example where land is known to be unavailable.
- **Values:** empty (default).
- **Measured:** excluding one planned site → it is replaced. Locking an unselected candidate → it is funded and the plan drops one other site (621).
- **Back end:** none. **Frontend only.**

#### 66. Field-verification budget share (`plan.verifyShare`)

- **Where:** Phase 5 · slider · marked `*`.
- **In plain words:** part of the budget set aside to check, on the ground, whether listed car chargers really work, starting in units marked "verify first" or "unknown".
- **Values:** 0–0.20, step 0.01; default 0.02.
- **Measured:**
  - **0:** no checks, and 3,497 settlements reached.
  - **default 0.02:** checks all 56 eligible sites for ₹5.6 lakh.
  - **0.1 and 0.2:** identical to default.
- **Back end:** `decision.verification_budget_share`; parity-checked. **Fully connected.** Saturates almost at once.

#### 67. Verification cost per site (`plan.verifyCost`)

- **Where:** Phase 5 · number box · marked `*`.
- **Values:** ₹0.01–1 lakh; default 0.1.
- **Measured:** ₹0.5 lakh → 619 sites; ₹1 lakh → 616 sites.
- **Back end:** `decision.field_verification_cost_inr_lakh_per_site`. **Fully connected.**
- **Limits:** unsourced.

#### 68. Redundancy budget share (`plan.redundancyShare`)

- **Where:** Phase 5 · slider.
- **In plain words:** part of the budget for back-up sites next to "single points of failure": places where one charger is a town's only option.
- **Values:** 0–0.5, step 0.05; default 0.2.
- **Measured:** 0 → no back-ups, 620 sites, 3,482 settlements; 0.05 → some back-ups; 0.1–0.5 → identical to default (all 34 back-up candidates bought, ₹264.5 lakh).
- **Back end:** `decision.redundancy_budget_share`; parity-checked. **Fully connected.**

#### 69. Lead time: sanction to operational charger (`delivery.lead`)

- **Where:** Phase 5 · slider.
- **In plain words:** months from sanction to a working charger. Decision date = shortage date − lead time.
- **Values:** 3–48 months; default 24 (programme evidence: planned 12; 29% of FAME-II stations were still not working after 35 months).
- **Measured:** 3 → every decision date moves 21 months later; 48 → 24 months earlier. Sites and counts are unchanged.
- **Back end:** `region_states.lead_time_months`. **Fully connected.**

#### 70. ESCOM-reported grid connection delay (`delivery.gridDelay`)

- **Where:** Phase 5 · number box · "agency input" badge.
- **In plain words:** extra months an ESCOM says a connection will take. It is added to the lead time.
- **Values:** 0–24; default 0.
- **Measured:** identical to raising #69 by the same amount.
- **Back end:** none. **Frontend only.**

---

## 6. Controls that are not planning parameters

None of these changes any result. All work.

| Control | Where | What it does |
|---|---|---|
| Map layers (15 tick boxes) | Map panel | Show or hide layers. On first load only "Planned sites" and "Difference vs comparison" are on; each phase then recommends its own layers (for example, chargers in Phase 1 and KPTCL substations in Phase 4). K-GIS/GHSL layers are off by default. |
| Map colour (20 choices) | Map panel | Colours the 29 units by a chosen result, such as region state, capacity gap, shortage date or planned spend. Two (district GSDP share, MSME units per 1,000 people) are context only. |
| Focus on district unit | Map panel | Zooms to a unit and opens its detail card. |
| Compare with | Header | Picks a saved scenario or the baseline; the map can show the difference. |
| Save scenario / Reset to baseline / Export JSON / Export GeoJSON | Header | Save and share runs. The GeoJSON export includes grid and location context per planned site. |
| Back / Save snapshot & next | Phase panel | Moves between phases and keeps a version per phase. |
| Run one-at-a-time sensitivity | "Forecast & validation" tab | Moves each parameter in turn and lists the biggest swings. |

---

## 7. Backend-only settings (in `configs/prediction_engine.json`, no control on screen)

These shape results but can only be changed by editing the config. Candidates to expose are marked ◆.

| Setting | Value | What it does |
|---|---|---|
| ◆ `decision.grid_risk_bands_km` | low ≤ 2 km, medium ≤ 10 km | Thresholds for the grid-risk labels (#50) |
| ◆ `decision.dt_screen.rating_min` | 100 | Minimum transformer rating for #52 |
| ◆ `decision.land_screen.govt_land_pct_min` | 50% | Share of government land for #53 |
| `decision.redundancy_search_km`, `redundancy_min_separation_km` | 10 km, 1 km | Where back-up sites may go |
| `planner.candidate_rules.exclude_within_m_of_existing_site` | 100 m | Candidates this close to an existing charger are dropped |
| `planner.candidate_sources.exclude_within_m_of_osm_candidate` | 100 m | K-GIS premises this close to an OSM candidate are treated as the same place |
| `planner.category_rules` | government amenities → A; untagged fuel → C | Subsidy category rules (#49 overrides fuel only) |
| `planner.site_configuration` | BESCOM Configuration 1 (60 + 2 × 12 kW, 100 kVA) | Equipment at each new site (#33 swaps the car gun only) |
| `planner.random_seed`, `random_baseline_draws` | 20261204, 100 | Random-baseline comparison in the validation tab |
| `costing.upstream_basis` | ESCOM SR 2025-26 (0.5 km line assumed) | How the default grid-connection cost is estimated |
| `costing.subsidy_shares` | A 100/100, B 80/70, C 80/0 (%) | PM E-DRIVE subsidy rules |
| `norms.heavy_duty_spacing_km`, `intercity_fast_km` | 100 km, 50 km | Heavy-vehicle and intercity norms, reported only (50 km is unverified) |
| `norms.urban_cell_km`, `road_sample_km`, `corridor_buffer_km`, `oneway_centreline_factor` | 1, 1, 1 km, 0.5 | Geometry of the gap calculations |
| `region_states.thresholds.min_listed_chargers`, `stability_margin` | 1, none | Further state rules |
| `region_states.lead_time_months.basis_selected` | programme evidence | Default lead time 24 vs the previous 12 |
| `energy.charger_kw_basis` | rated | Use each charger's listed rating where plausible |
| `supply.match_radius_m` | 100 m | Distance for matching the same charger across lists (validated) |
| `demand_evidence.spike_rule` | relative to state | How registration spikes are flagged (flags only) |
| `forecast.*` | model grid, origins | Forecast model selection (MASE-based) |

---

## 8. Not implemented (shown as "unavailable" in the register tab)

These register items have no control because no data exist. The tool lists them and never simulates them.

| ID | Item | Why it is blocked |
|---|---|---|
| A2 | EV share of all registrations | Register says the all-fuel exports are incomplete. *Note M4: CLAUDE.md says 67 of 67 offices are now complete; the entry looks stale.* |
| A5 | Owner type (company vs private) | Not offered by the VAHAN dashboard |
| A14 | Delivered energy per site | Needs operator session data |
| A15 | Failed charging attempts, queues | Needs operator logs |
| B8 | Shared power cabinets | No source |
| B14 | Queues, failed sessions, dwell time | Needs operator logs |
| C10 | Reliability gap | No operating-status data |
| E2 | Land and amenity suitability | *Now partly covered by the public land screen (#53); the entry is stale (M4)* |
| F8 | Lifecycle running costs | Needs operator cost data |
| G2–G4 | Sanction, tender, grid milestones; commissioning; delivery tracking | Needs agency records |
| H5 | Monthly forecast archive | Not yet kept |
| H7 | Forecast drift detection | Needs H5 |

---

## 9. Separate financial calculator (not connected to the planning engine)

The "Illustrative financial model" section of the site is a stand-alone calculator. Nothing in it reads from, or feeds, the planning workspace. All its inputs are labelled as unsourced placeholders, except the KERC electricity tariff.

| Input | Default | Allowed | Meaning in plain words |
|---|---|---|---|
| Charging configuration | Mixed: 2 × 7.4 kW AC + 1 × 60 kW DC | AC 2-port, DC 1-port, Mixed | Which example site to cost |
| Hardware / Civil and installation / Connection placeholder | ₹28.5 / 7 / 17.5 lakh (mixed) | any ≥ 0 | Upfront costs |
| Operating days per year | 330 | any ≥ 0 | Days the site earns |
| Annual land lease / software | ₹3 lakh / ₹0.6 lakh | any ≥ 0 | Yearly running costs |
| Electricity fixed charge | ₹70 per kW per month (KERC LT-6(c)) | any ≥ 0 | Monthly grid charge per kW connected |
| Maintenance rate | 5% of hardware per year | any ≥ 0 | Upkeep |
| Per scenario: utilisation | 8% / 16% / 24% | % | Share of the day chargers are in use |
| Per scenario: capital cost multiplier | 1.25 / 1.0 / 0.9 | × | Cost overrun or saving |
| Per scenario: electricity purchase tariff | ₹4.50/kWh (KERC EV tariff) | ₹/kWh | What the operator pays |
| Per scenario: charging tariff | ₹15 / 17 / 19 per kWh | ₹/kWh | What drivers pay (unsourced) |

**Status:** fully working on its own. It is **not connected** to the planning engine.

**Mismatch to note:** its base utilisation (16%) is eight times the only measured Karnataka figure the planning engine holds (BESCOM 2023-24: 2.0% of listed capacity over 24 hours). The two parts of the site therefore tell different viability stories.

---

## 10. How this was verified

1. **Code trace.**
   - The parameter list is `buildParams()` in `src/engine/engine-core.js`: 70 entries. The workspace (`src/modules/scenario-workspace.js`, `control()`) renders every entry by type and phase. No control exists that is not in this list, apart from the display controls in section 6.
   - Each parameter's reads were traced to the calculation that uses it. All 70 are read inside at least one calculation (the dependency-graph nodes).
   - Python counterparts were found by searching `src/evinfra/prediction/*.py` for each config key.
2. **Measured sweep.**
   - A throw-away script ran the browser engine at every option, or at the minimum, middle, default and maximum, of every parameter. It added structured inputs (map edits, locks, fleet additions, constrained units) and mode-dependent combinations, and recorded:
     - requirement, energy need, gaps and access;
     - unit states and capacity bands;
     - shortage and decision dates;
     - the planned site list and its composition.
   - No run errored.
   - Only one parameter changed nothing at any value in the default context: utilisation (#29), which belongs to the previous model.
3. **Parity.** `node tests/js/parity.mjs` (read-only; no `--write`): **156/156 checks passed** on this snapshot, with a cold run of 480 ms. It includes "every parameter feeds at least one node" and "no node depends on a later-phase parameter".
4. **Not done:**
   - The browser UI was not clicked through for this audit; the existing workspace QA (39 configurations) covers rendering.
   - No Python pipeline was re-run.
   - Values were not re-checked after the other session's later edits.
   - The measured effects are for the default context only. Combinations other than those listed were not explored.
