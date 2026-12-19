# Impact tab redesign: six analytical tiles

**Status.** Revision 2 (2026-12-12): correction and validation pass on the six-tile architecture, which you approved in direction. The architecture is unchanged: six tiles, no additions. No code was changed. Section 10 lists every correction against revision 1.

**Grounding.**
- Every number comes from running the browser engine (`src/engine/engine-core.js`, hash `e6ac9b0c…`, config `cf789ccc…`, bundle `24e04e44…`) under Node at the default settings, unless marked as a variation.
- Section 8 lists each figure with its engine source and check result.

**Status labels used throughout.** Every element in this document carries one of these. A proposed output is never described as existing.

| Label | Meaning |
|---|---|
| **[Shown]** | Computed by the engine and displayed in today's Impact panel |
| **[Engine, not shown]** | Computed by the engine today but not displayed: display-only work |
| **[New: E#]** | Needs a new engine calculation (section 6). Does not exist yet. |
| **[Validate]** | Exists or is proposed, but its correctness or meaning still needs validation before display |

**Evidence labels**, shown on the tiles themselves:

| Label | Meaning |
|---|---|
| **Observed** | Recorded counts |
| **Derived** | Rules applied to observed data |
| **Modelled** | Model output with assumed parameters |
| **Forecast** | Beyond the last observed month, 2026-09 |
| **Assumed** | A parameter with no Karnataka source |
| **Not available** | No data exist |

---

## 0. Architecture

The six tiles and their layout are unchanged from revision 1.

```
┌──────────────────────────────────────────────────────────────────────┐
│ T1  Scenario status and verdict (slim strip)                          │
├──────────────────────────────────────────────────────────────────────┤
│ T2  EV fleet by vehicle family, 2022 → 2030           ┐ same x-scale   │
│ T3  Car charging position (data from 2026-09)          ┘                │
├──────────────────────────────────┬───────────────────────────────────┤
│ T4  Deployment and coverage       │ T6  Money: cost, funding, budget   │
│                                   │     response                       │
├──────────────────────────────────┴───────────────────────────────────┤
│ T5  District priorities: shortage windows, planning dates, allocation │
└──────────────────────────────────────────────────────────────────────┘
   Analyst mode adds layers inside each tile; it adds no tiles.
```

**Placement.** The existing Impact area (`aside.sw-right`, `scenario-workspace.js:154`), stacked vertically. An "Expand Impact" control opens the same tiles full-width.

**Shared rules for every tile:**
- **No KPI cards.** Headline numbers are annotations on a tile or sentences in T1.
- **Comparison ghost.** The "Compare with" scenario is drawn in grey inside every tile.
- **One unit per axis**, never a dual axis.
- **Evidence encoding.** Solid = observed, hatched = forecast, outline = modelled. Every tooltip ends with "Basis: … · Source: …".
- **Interaction.** Hover, tap to pin, keyboard (Tab into a chart, arrow keys between elements, Enter selects, Esc closes). Tooltips are mirrored to an `aria-live` region, and every tile has a "Table" toggle.
- **Staleness.** Tiles dim and set `aria-busy` while recalculating, and show T1's failure state on error.

**Vocabulary rules:**
- "Listed" is never written as "operational".
- Model-selected sites are "selected candidate sites (not approved)".
- Capacity from selected sites is "if commissioned as assumed", never "operational".

---

## 1. T1. Scenario status and verdict

**Central question.** Are these figures current, what are they compared with, and what is the bottom line?

**Composition:**

| Element | Content (default) | Status |
|---|---|---|
| State chip | Current / Updating (figures are for the previous setting) / Failed (figures are for [previous setting], with Retry) | **[New: E7]** run stamp. **[UI]** `recalc()` has no error handling today: an engine exception leaves the spinner running over stale figures (`scenario-workspace.js:181-200`). |
| Basis line | "Compared with: Baseline · Registrations to 2026-09 · config cf789cc · Horizon 2027-12: beyond the 12-month validated forecast" | **[Shown]** in part: the vintage is in the top bar (`:125`); horizon status is in the requirement note |
| Verdict | Two generated sentences (below) | Values: **[Engine, not shown]** + **[New: E1, E2]** for the capacity clause |
| Change vs comparison | Top three moved outputs in desirability colour, plus "sites kept n%". Hidden when the comparison equals the current scenario. | **[Engine, not shown]**: `diffOutputs()` is computed on every change; the Jaccard "sites kept" is never displayed |
| Since previous setting | "Last change: Budget ₹5,000 → ₹10,000 lakh · recalculated: plan, coverage, money · not affected: need, demand, timing" | **[Shown]** today as "Last change" (IM-22/23). Kept: revision 1 dropped this by mistake. |
| Constraints and warnings | Only when present. Example: "Public land only: 1,892 of 5,113 candidates eligible." Planner warnings, e.g. "could not be preselected: budget exhausted". | **[Engine, not shown]**: `planner.eligibleCount`, `.ineligible`, `.warnings` |
| Expander: "What these figures rest on" | Listed ≠ operational · capacity model unvalidated (no session or queue data) · grid proximity ≠ headroom · light-EV supply incomplete · forecast beyond 12 months unvalidated · planner backtest: pre-registered test not met (1.47 vs ≥ 1.50) · region-state thresholds and lead time provisional · not available: operator viability, pipeline, CO₂ | Static text + `planner_backtest.json` |

**Default verdict.** Revised so that selected sites are never called operational or approved:

> "*Modelled, unvalidated:* under default assumptions, statewide car demand exceeds the practical capacity of listed chargers from 2027-11. The planner selects 622 candidate sites (not approved; ₹4,997.8 lakh public). If sanctioned in 2026-12 and delivered within the assumed 24-month lead time, they would add capacity from 2028-12, when modelled demand is already 24% above listed plus planned capacity. The selected sites would bring 42% of highway gap km within DC spacing and 7.74 M more people within 10 km."

**Wording rules for the generator:**
- "commissioned" is always preceded by "if" and followed by the lead-time assumption;
- "operational" is never used for selected sites;
- the capacity clause always starts with "Modelled, unvalidated".

**Interactions.** Each verdict phrase links to its tile element. Change items link to the tile that shows them.

**Parameter response.**
- The chip responds to every change.
- The verdict and change line follow the dependency matrix (`IMPACT_TAB_MASTER_PLAN.md` §8.2).
- The constraint line responds to #50–54 (land and grid screens), #62 (district floor) and #64–65 (premise types, locks).

**Replaces.** The top-bar status text (`:197`), IM-19 (moves to the Validation tab, pre-registered verdict first), IM-22/23 and the per-tile chips IM-F2.

---

## 2. T2. EV fleet by vehicle family

**Central question.** How many EVs exist now and in each future year, and how many are cars, the vehicles that drive public fast-charging need?

**Composition:**

| Element | Encoding | Default values | Status |
|---|---|---|---|
| Stacked area: Cars (car_private + car_cab) | Solid to 2026-09, hatched after | 81,921 (2026-09) → 137,563 (2027-12) | Endpoints **[Engine, not shown]** (`fleet.nowFleet`, `.horizonFleet` by segment). Monthly series **[New: E4]**. |
| Stacked area: 2W and e-auto (engine family `lev`) | Same | 824,604 → 1,189,619 | Same |
| Stacked area: depot-charged (e-rickshaw, goods 3W, bus, goods, other) | Same, muted | 20,591 → 27,239 | Same. Not counted in car or light-EV public demand: the engine's family mapping is car / lev / depot. |
| Total and P10–P90 band | Line and band | 927,116 → 1,354,421 | Total **[Shown]** (IM-01). Band **[New: E4]**, from bundle cumulative columns 4–6 (`engine-core.js:497`). |
| Rules | "Last observed 2026-09", "Validated to 2027-09", "Horizon" | — | **[Shown]** in part (IM-21 draws the horizon and "12 m validated") |
| Policy-break ticks | 2023-06, 2024-04, 2024-10 | From config `demand_evidence.policy_breaks` (S63); only 2024-04 is a statewide level shift (S66) | **[Engine, not shown]** |
| Ghost | Comparison total, dashed | — | **[New]** UI only |

**At a glance.** "1.35 M EVs by 2027-12 (forecast), but cars are about 1 in 10 (137,563)."

**Hover a month.** A crosshair also appears in T3.
- **Fleet by family and total.**
- **Monthly new registrations for that month.** This keeps IM-21's growth signal (section 7).
- **The car conversion to public charging demand.** Fleet × km/day × kWh/km × public share = kWh/day. Each factor is shown with its basis (S38 Bengaluru survey or assumption).
- **Basis line.** "Observed registered stock since 2003; no deregistration data (retirement 0% by default) + forecast at the chosen quantile."

**Parameter response:**
- **Areas and band:** adoption, quantile, interval, fleet basis, retirement and fleet additions (#7, #9, #10, #19–21).
- **Horizon (#11):** moves the horizon rule only.
- **Demand factors (#13–18):** change the hover conversion only.
- **Supply, capacity and plan parameters:** no effect; the tile is tagged "Not affected".

**Limits.** The forecast interval covered 64.3% of test months (empirical method; conformal 73.0%) against an 80% target. The band caption says so.

**Replaces.** IM-01 and IM-21. IM-21 drew monthly registrations at P50 regardless of the chosen quantile and had no legend.

---

## 3. T3. Car charging position: demand vs practical capacity

**Central question.** Under the model's assumptions, will listed public chargers keep up with car charging demand, with and without the selected sites, and when does the position break?

**Persistent tile badge,** always visible and not only in a tooltip:

> **Modelled · unvalidated: no charging-session, queue or per-charger energy data exist for Karnataka. Statewide pooled.**

### 3.1 Validation of the practical-capacity calculation

**What Q is in the code.** For each listed public site and each charger class present with *n* guns (`allocate`, `engine-core.js:579-608`; `practicalOcc`, `:60`):

```
Q_site,class = w × a × 24 h × n × p_del × min(H/24, ρ*(n, P_wait) / k_family)
```

| Term | Meaning | Default and basis |
|---|---|---|
| w | Listing weight: existence × public access | Heuristic evidence-confidence scores (assumption) |
| a | Availability | 0.8137 = pooled point-in-time share of stations reported working: BESCOM EV Mithra app 166/310 (S50) + OMC 2,039/2,400 (S49). This is not uptime. |
| p_del | Mean delivered kW: min(gun kW, vehicle kW), mixed by segment demand | S38 Table 6 (survey) |
| ρ*(n, P_wait) | Highest occupancy at which an arriving vehicle waits with probability ≤ P_wait, Erlang C (M/M/n), solved by bisection (`maxOccupancy`, `:38-45`) | P_wait from `cap.service`, base level (assumption) |
| k | Busy-hour peak factor | S38 Table 4 (survey) |
| H | Operating hours | 18 (no source) |

Q is allocated to vehicle segments by connector compatibility and demand share. The car figure is the car-family sum: 235,716 kWh/day at 2027-12.

**Implementation check.**
- The browser equals Python: the parity report shows 156/156 passed, including "practical car 2027-12" and "practical car 2030-12".
- The engine's ordering holds: N 1,508,757 > O 432,471 > Q 235,716 kWh/day.
- The statewide `capacity` equals `measures.practical`.
- **The implementation is consistent. The model is not empirically validated.**

**What "demand ≤ Q" does and does not mean:**

| Statement | Valid? | Why |
|---|---|---|
| D_site ≤ Q_site means that site meets the busy-hour wait standard | Yes, **within the model** | That is the definition of Q, given M/M/n arrivals and service, the survey peak factor and the assumed P_wait |
| Statewide D > ΣQ means the standard is breached somewhere | Yes, within the model | No distribution of demand across sites can keep every site within its Q |
| Statewide D ≤ ΣQ means capacity is adequate | **No** | It holds only if demand is spread across sites in proportion to their Q. Demand is placed by registering office, not by site, so local queues are possible. |
| District-unit D ≤ Q means that unit is adequate | Partly | Same caveat within the unit; finer than statewide |

**What the tile therefore says:**
- **Demand above Q** is labelled "modelled shortfall".
- **Demand below Q** is labelled "headroom if demand were evenly spread". It is never labelled "adequate".
- **The unit-sum view** (units short and extra chargers by district unit) is one hover away. Its count is printed in the annotation whenever it is non-zero.

**Sensitivity: the verdict is assumption-dependent.** Single-parameter variations at 2027-12 (measured), with car demand fixed at 252,217 kWh/day:

| Assumption | Option | Q (kWh/day) | D/Q |
|---|---|---|---|
| Default | — | 235,716 | 1.07 |
| Capacity evidence scenario | low / high | 119,440 / 341,153 | 2.11 / 0.74 |
| Service standard | low / high | 196,114 / 306,522 | 1.29 / 0.82 |
| Vehicle power | high | 513,287 | 0.49 |
| Availability | low / high | 155,126 / 246,116 | 1.63 / 1.02 |
| Operating hours | 8 h | 173,402 | 1.45 |
| Supply evidence set | previous assumptions | 218,091 | 1.16 |

The 2027-12 ratio ranges from 0.49 to 2.11 across single settings. **The crossing month (2027-11) holds only under default assumptions.** The tile shows this range as a bracket on the horizon bar. It is computed on demand (**[New: E10b]**); until then it is static text in the caption, labelled "measured 2026-12-12 at defaults".

### 3.2 Composition

The x-axis uses T2's scale, but **T3's data begin at 2026-09**. Listed sites have no commissioning dates, so no capacity history can be drawn. The left part is blank, labelled "No listed-capacity history".

| Element | Encoding | Default values (kWh/day) | Status |
|---|---|---|---|
| **Bars: listed practical capacity, no new build** | One outline bar per point: 2026-09 and each horizon option (2026-12, 2027-06, 2027-12, 2028-12, 2029-12, 2030-12) | 237,750 (2026-09) · 237,329 · — · 235,716 · 234,377 · 233,427 · 232,782 | 2026-09 and the selected horizon **[Engine, not shown]** (`statewide.now/horizon.car.capacity`). The multi-year series **[New: E1]**. |
| *(Gated)* class split of the bars | DC car / AC car / untyped / legacy DC | **Not shown until E1's class and grade split is implemented and parity-tested.** Until then, hover lists listed gun counts only: DC car 1,320 · AC car 1,683 · legacy DC 125 · unknown 13 (unknown has no kW and is excluded from capacity). | **[New: E1] [Validate]** |
| **Line 1: car public charging demand** | Solid point at 2026-09, hatched line after; P10–P90 band | 146,925 · 164,631 · — · 252,217 (217,232–279,588) · 383,140 · 584,390 · 901,217 (654,487–1,094,711) | 2026-09 and horizon **[Shown]** (IM-02 at horizon). Series and band **[New: E1]**. |
| **Line 2: capacity with selected sites, if commissioned as assumed** | Accent step line equal to the bars until the assumed commissioning month, then bars + 622 × cNew | Step at 2028-12 (sanction assumed 2026-12 + lead 24 + grid delay 0). After: 308,711 (2028-12) · 307,409 · 306,525 (2030-12). cNew 119.5 → 118.6 per gun. | **[New: E2]**. Statewide cNew is an approximation until E2 computes it per unit. The sanction month is a UI assumption (current month). |
| Gap shading | Red = modelled shortfall; green = headroom if demand were evenly spread | — | UI |
| Markers | "Demand passes listed capacity (defaults): 2027-11" · "Selected sites assumed commissioned: 2028-12" · "At P50, demand stays above capacity with selected sites" | — | **[New: E1, E2]**; crossing on the monthly demand path |
| Unit-sum annotation | "6 district units short at 2027-12; 412 extra fast chargers by unit sum (138 pooled)" | — | **[Shown]** in the requirement note (IM-20). Per-year values **[New: E1]**. |
| Ghost | Comparison's Line 1 and Line 2, dashed grey | — | UI |

**Uncertainty qualification on the "never recovers" marker.** At P10, 2028-12 demand is 305,328 against 309,060 with selected sites. So at the low forecast the selected sites would briefly provide headroom at commissioning. Demand overtakes again by 2029-12 (440,938 against 307,772). The marker text therefore reads "At P50 …", and the band shows the P10 case.

**At a glance.** "Under default assumptions (unvalidated), car demand overtakes listed practical capacity in late 2027. If the selected sites are sanctioned now and take the assumed 24 months, their chargers arrive when modelled demand is already 24% above listed plus planned capacity, and the gap widens. The selection targets coverage, not congestion."

**Hover:**

| Element | Content |
|---|---|
| Bar | Practical kWh/day; operating share 0.8137 and its sources; "listed, not verified operational"; the Q formula (analyst mode); class gun counts |
| Line 1 point | Demand at the chosen quantile and the P10–P90 range; private/cab composition; the four demand factors; status "modelled" (≤ 2027-09) or "scenario unvalidated" |
| Line 2 point | Listed + 622 × cNew; "if sanctioned 2026-12, lead 24 + grid delay 0 months (assumptions: lead 24 is a provisional choice; 12 = MHI plan; 36 = FAME-II experience)" |
| Gap at 2028-12 | Shortfall 74,429 kWh/day with selected sites (148,763 without); 80.6% of demand within capacity with sites (61.2% without); pooled equivalent ≈ 623 extra 60 kW guns (gap ÷ cNew 119.5); unit-sum count (E1) |

**Click a year.** Pins it and lists the short units (E1/E9), each linking to T5. The horizon control is not duplicated.

**Analyst mode adds:**
- the operational O outline;
- nameplate N in the tooltip;
- the BESCOM FY24 2.0% metered-utilisation diagnostic;
- the sensitivity table above;
- a pooled ↔ unit-sum toggle;
- a light-EV view under the watermark "Evidence gap: listed light-EV supply incomplete, ratings unitless".

**Parameter response:**

| Change | What moves |
|---|---|
| Demand (#7, #9, #10, #13–21) | Line 1 and band. Bars drift slightly (power mix). Line 2's step height drifts (cNew). |
| Supply and capacity (#1, #3–5, #22–32) | Bars and Line 2 |
| Planner family (#8, #12, #14, #16, #18, #20, #25, #30–31, #33–34, #36–40, #45–68) | Line 2 step height, through the site count |
| Lead time and grid delay (#69–70) | Line 2 step position (new link) |
| Horizon (#11) | Highlights that year's bar only |
| Aggregation (#22) | Default figure in the gap hover |

**Replaces.** IM-02, IM-04, IM-05, the energy half of IM-07, and the parts of IM-20 covering the requirement and energy methods. IM-03 moves to the analyst view only.

---

## 4. T4. Deployment and coverage

**Central question.** How much infrastructure does the selection deploy, and, separately, how much geographic coverage does that deployment actually achieve?

**Why the two are drawn apart.**
- **Sites deployed and coverage gained are different quantities with no fixed ratio.** At defaults, the 622 selected sites are 32% of the 1,942 norm-implied additions. They close 42% of highway gap km, 48% of the town-square gap and 29% of the population gap: three different shares.
- **Sites are chosen for weighted gain per rupee.** That is why the shares differ.
- **Many gaps have no eligible candidate premise at all.** That is the ceiling in (b).
- **The tile must not invite "32% of sites → 32% of coverage" reasoning.** Component (a) and component (b) have separate scales, and a caption between them says so.

### (a) Deployment bullet

Scale: car-capable public sites. Counts only; no coverage is implied.

```
Listed today            ████████████ 1,501 (725 with DC)                    [Engine, not shown]
+ Selected candidates   ██████ +622 (588 new ▮ 34 back-up ▯), not approved   [Shown, unsplit, as IM-14]
+ Norm-implied gap sites░░░░░░░░░░░░░░░ +1,942 (highway 1,224 │ town 718)    [Shown as IM-06]
                                     ▲ Announced: +1,250 (Budget 2026-27, S58)  [static reference]
```

Caption: "Counts of sites, not coverage. Norm-implied sites assume one ideally placed site per gap, including gaps with no candidate premise. Coverage achieved is shown below."

### (b) Coverage rows

Scale: % of each row's own base.

| Row | Base | Covered today | + Selected sites | Ceiling with eligible candidates | Remaining after selection |
|---|---|---|---|---|---|
| Highways (NH/SH) within DC spacing | 25,957 km (gap 17,910 km) | 31.0% | → 60.1% (+7,565 gap km) | 61.8% (7,996 of 17,910 gap km reachable) | 10,345 km |
| Town 1 km squares with a charger | 1,493 (gap 718) | 51.9% | → 75.0% (+345) | 77.2% (377 of 718 reachable) | 373 squares |
| People within 10 km road-equivalent | 70.87 M (beyond 26.81 M) | 62.2% | → 73.1% (+7.74 M) | Settlements: 4,787 of 13,885 under-served reachable; people ceiling needs E3 | 19.07 M people |

**Encoding.** Each row is a 100% bar:
- solid = covered today;
- accent = added by the selected sites;
- a dashed rule = the eligible-candidate ceiling;
- hatched = remaining;
- a grey tick = the comparison's "after" value.

**Status of the row values:**
- "Today" values: **[Shown]** (IM-08, IM-09, IM-11), except the people share 62.2%, which is **[Engine, not shown]** (`access.popShare`).
- "After" values: **[New: E3]**. They are derived here by subtraction; section 4.1 checks that this is valid.
- Ceilings: **[New: E3]**. Computed here from the `coverage` node over eligible candidates.

**Key inference the tile makes visible, new in this revision.**
- **The selection already reaches 95% of the highway km, 92% of the town squares and 73% of the under-served settlements that any eligible candidate could reach.**
- **More budget cannot close most of the remaining gap.** Actual reruns confirm it: at ₹10,000 lakh the planner closes 7,975 km and 377 squares, essentially the ceiling.
- **The binding constraint is candidate availability** (premise types, screens), not money.
- With all premise types eligible, the reachable ceiling rises only to 9,554 km and 398 squares.

**At a glance.** "The selection deploys 622 sites. That raises highway coverage from 31% to 60% and town-square coverage from 52% to 75%, close to the most the current candidate premises allow. 19 M people remain beyond 10 km."

### 4.1 Validity of the "after" values (code check)

| Row | Gap definition | Plan coverage definition | Consistent? |
|---|---|---|---|
| Highway | Corridor sample with no DC site within spacing/2 on the same corridor (`corridorGap`, `:431-454`) | Candidate covers gap samples within spacing/2 on its corridors (`coverage`, `:796`). Selected sites carry a 60 kW CCS2 (DC). | Yes: after = (25,957 − 17,910 + 7,565) / 25,957 |
| Town | Urban cell with no public site in the cell (`urbanGap`, `:457-470`) | Candidate covers its own cell if that cell is a gap (`:797`) | Yes |
| People | Settlement whose nearest car-capable site × 1.32 > 10 km (`access`, `:478-492`) | Candidate within 10 / 1.32 km straight line of an under-served settlement (`:798`). In efficiency mode, 12 under-served settlements outside any district unit are excluded. | Yes as a subset. "Beyond after" = 26.81 M − 7.74 M is an upper bound: those 12 settlements are not counted as reached even if a site is near. |

Back-up sites are included in all "added" values. This is stated in hover.

**Hover:**

| Element | Content |
|---|---|
| Listed segment | 1,501 car-capable listed public sites (725 with DC). Grades across all 6,384 listed rows: A 121 / B 5,940 / C 323 (A = seen in ≥ 2 sources, B = BEE only, C = OCM/OSM only). "Listed, not verified operational." |
| Selected segment | 588 new + 34 back-ups beside existing critical sites; BESCOM Configuration 1 (60 kW CCS2 + 2 × 12 kW LEV); "model-selected candidates, not approved sites"; back-up pool fixed at the baseline supply |
| Norm segment | Highway 1,224 sites (one side, 20 km spacing; spacing labelled "secondary report, unverified"); town squares 718 |
| Announcement marker | 1,250 stations, Rs 777 crore, Budget Speech 2026-27 para 325 (S58), announced, not sanctioned at site level. PM E-DRIVE: 1,571 allocated, 0 installed (S49, statewide). |
| Row segments | Absolute values, method (straight line × 1.32 detour; WorldPop placement), ceiling explanation |
| People row | Settlements 47.6% → 60.8% (3,501 of 13,885 under-served reached; 54 towns) |

**Click a row.** It toggles the existing map layer (corridor gaps, urban gaps, under-served settlements). No map is added to Impact.

**Parameter response:**
- **(a) Listed:** #1, #2, #6.
- **(a) Norm:** #1, #2, #34–38.
- **(a) Selected and all "added" and "ceiling" values:** the planner family and screens. The ceiling responds to the screens (#50–54), premise types (#64), locks (#65), and #2, #34, #36–40.
- **(b) "Today":** #1, #2, #34, #36–40, and #8 for the people row only.
- **No effect:** adoption, quantile, horizon and capacity-only settings. The tile is tagged "Not affected: the planner places sites for coverage, not demand".

**Replaces.** IM-06, IM-08 to IM-11, IM-14, IM-16 to IM-18, and the norm half of IM-07.

---

## 5. T5. District priorities: shortage windows, planning dates, allocation

**Central question.** Under the model's assumptions, which district units need a sanction decision first, and does the selection put sites there?

**Header assumption line,** persistent:

> "Planning dates are **model-derived** (modelled shortage month − lead time − grid delay). **They are not statutory or official deadlines.** Lead time 24 months (provisional choice; 12 = MHI plan, 36 = FAME-II experience) · grid delay 0 months (no ESCOM-reported delay entered) · forecast P50 · central capacity scenario · dates after 2027-09 rest on the unvalidated forecast."

The lead-time figure and the grid-delay figure are links that focus the Phase 5 controls. They do not duplicate them.

**Composition.** Timeline dot-plot table: ten rows visible, "All 29" expands.

| Element | Encoding | Source | Status |
|---|---|---|---|
| Shortage window | Bar from the low- to the high-capacity-scenario month, dot at central. "Already short at 2026-09" pins to the left edge; "not before 2030-12" becomes an arrow at the right edge. | `shortage.rows[].shortage.car.byScenario` | **[Engine, not shown]** in Impact (shown in the District units tab) |
| Planning date ◆ | Central shortage − (lead + grid delay); "now" when already short. Labelled "planning date (model)". | `.decision` | **[Engine, not shown]** |
| Forecast status | Hollow ◆ when the central shortage month is beyond 2027-09 ("scenario unvalidated") | `.status` | **[Engine, not shown]** |
| Today rule | Current calendar month (UI) | — | UI |
| Row colour | Car region state (provisional thresholds) | `units.rows[].state.car` | **[Shown]** only as counts (IM-12) |
| Allocation | Selected sites bar + ₹ lakh; grey outline and hollow ◆ = comparison | `planner.perUnit` | **[Engine, not shown]** |
| Flags | ⚠ "modelled short, no selected site"; ⏱ "planning date passed" | — | ⚠ at 2026-09 **[Engine, not shown]**; ⚠ at the horizon **[New: E9]** |
| Summary line | "15 of 29 units have a planning date of now or on or before 2026-12 · 13 in urgent states · 3 short at 2026-09" | — | 13 and 3 **[Shown]**; 15 **[New: E6]** |

**At a glance.** "Three units are modelled as short already. Twelve more have planning dates on or before this month at the 24-month lead time, meaning their modelled shortage falls within the lead time. All three short units receive selected sites: Dakshina Kannada 28, Shivamogga 18, Udupi 21."

**Hover a row:**
- state and reason, and borderline flags;
- unit demand against listed capacity and its capacity-gap class;
- shortage months (low / central / high);
- the planning-date arithmetic, written out (e.g. "2029-12 − 24 = 2027-12");
- selected sites and ₹ lakh; people beyond and newly reached (**[New: E8]**);
- economic context (S69);
- "district unit = RTO group; demand by registering office";
- a note distinguishing the statutory connection deadlines that *do* exist (KERC SoP 2022: 7/15/30 clear working days) from this planning date.

**Click a row.** Uses the existing selection (zooms the map, opens the Selection panel). Sorting by planning date, ₹ or people beyond. Keyboard: arrow keys and Enter.

**Parameter response:**

| Change | What moves |
|---|---|
| #69, #70 | Planning dates and ⏱ flags only. Measured: lead 24 → 12 moves dates in 23 units; no headline output and no site changes. |
| #41–45 | Colours |
| Supply, demand, capacity | Windows, colours, flags |
| Planner family | Allocation and ⚠ flags |
| Horizon (#11) | Nothing, unless #12 = horizon |

**Limits.**
- Region-state thresholds are provisional.
- Shortage months depend on the forecast and the unvalidated capacity model.
- The lead time is a provisional choice.

**Replaces.** IM-12, IM-13 and IM-25 (unit changes, now shown as ghost markers against the comparison).

---

## 6. T6. Money: cost, funding and budget response

**Central question.** What does the selection cost the state, who else contributes, and how do outcomes respond to the budget?

### 6.1 Two different curves, kept apart

| Curve | What it is | What it is not | Status |
|---|---|---|---|
| **Selection-order curve** (solid line) | Cumulative outcome against cumulative public spend, in the order the planner picked sites within **this** budget. The first 34 positions are back-up sites (the reserved redundancy budget, ₹264.5 lakh), then sites in falling gain-per-rupee order. | Not what a smaller budget would buy. Not evidence of diminishing returns by itself: a greedy order is front-loaded by construction. | **[New: E5]** |
| **Rerun points** (markers) | Separate engine runs with the budget set to other values | — | **[New: E10a]**, about 45 ms per planner run (measured) |

Measured reruns at defaults, which are the evidence for budget response:

| Budget (₹ lakh) | Sites | Settlements reached | People newly within 10 km | Highway gap km closed | Town squares |
|---|---|---|---|---|---|
| 1,000 | 144 | 971 | 2,467,339 | 2,668 | 111 |
| 2,500 | 337 | 2,152 | 5,189,978 | 5,464 | 217 |
| **5,000 (default)** | **622** | **3,501** | **7,744,759** | **7,565** | **345** |
| 7,500 | 924 | 4,239 | 8,955,838 | 7,903 | 377 |
| 10,000 | 1,226 | 4,549 | 9,527,610 | 7,975 | 377 |

**Language (corrected).** Revision 1 said "the curve is flattening, so an extra ₹10 crore buys noticeably less". That wording is withdrawn. The replacement is:

> "In separate reruns, successive ₹25 crore steps add 2.55 M, 1.21 M and 0.57 M people newly within reach. Highway and town coverage stop rising above ₹75 crore because eligible candidates run out (T4 ceiling)."

**Check between the curves.** At ₹2,500 lakh the selection order holds 337 sites, the same count as the ₹2,500 lakh rerun. Whether their coverage matches is a validation gate for E5: the selection-order value must be compared with the rerun's 2,152 settlements before display.

### 6.2 Composition

| Element | Encoding | Default | Status |
|---|---|---|---|
| Upper panel | Selection-order curve (people; selector: settlements / highway km / town squares) + rerun markers + budget rule at ₹5,000 lakh | As above | **[New: E5, E10a]** |
| Lower panel (same ₹ axis) | Stacked funding bar: public new sites (by subsidy category A/B/C) ₹4,727.7 lakh + back-ups ₹264.5 lakh = ₹4,992.2 lakh on sites; operator contribution ₹4,253.9 lakh; total infrastructure cost ₹9,246.0 lakh. Field verification ₹5.6 lakh drawn as a separate public sliver outside the infrastructure total (total public outlay ₹4,997.8 lakh). | — | **[Engine, not shown]** except the public total (**[Shown]**, IM-15) |
| Category A cap marker | 19.5% of subsidy used, cap 20% | `planner.measures.catAShare`, `plan.catACap` | **[Engine, not shown]** |
| Annotation | "₹64.5 public per person newly within reach · ₹1.43 lakh per settlement reached · operators contribute ₹0.85 per public ₹ on sites" | Divisions of existing fields | **[Engine, not shown]** |
| Ghost | Comparison curve and bar outline | — | UI |

**Units and rounding.** Values are in ₹ lakh in the tile and hover. Crore appears only in prose, as lakh ÷ 100 to two decimals. The rounded crore components (47.28 + 2.65 + 0.06) add to 49.99, not 49.98; the lakh figures add exactly.

**At a glance.** "₹4,997.8 lakh public (including ₹5.6 lakh field checks) funds 622 selected sites. With ₹4,253.9 lakh from operators, that is ₹9,246.0 lakh of infrastructure. In reruns, each extra ₹25 crore adds fewer people, and highway and town coverage plateau above ₹75 crore."

**Hover:**
- **Curve point:** "Selection order: first ₹X lakh, N sites, M people. Not a rerun."
- **Rerun marker:** its exact rerun values.
- **Funding segment:**
  - category site count (A 67 / B 79 / C 476);
  - per-site ₹14.865 lakh = EVSE ₹6.6 lakh (BEE Oct 2025 benchmark, incl. GST) + upstream ₹8.265 lakh (ESCOM SR 2025-26 deposit estimate, 0.5 km line assumed);
  - subsidy shares A 100%; B 80% upstream + 70% EVSE (excl. GST); C 80% upstream;
  - public per site A ₹14.5507 / B ₹11.012 / C ₹6.612 lakh.

**Parameter response:**
- **Responds to:** #46–49 (cost), #55 (budget), the planner family, the screens, and supply, norm and access settings that change the selection.
- **No effect:** demand, capacity-only settings, horizon and #69–70.
- **Rerun markers** recompute in idle time after the main render.

**Limits.**
- Benchmark costs, not quotes. The line length is assumed. The ₹5,000 lakh budget is an assumption: no sanction was found.
- Operator viability is not assessed.
- The standalone financial calculator is excluded.

**Replaces.** IM-15, and the costing outputs that were computed but never shown.

---

## 7. Audit: every existing Impact element against the six tiles

**Status key:**
- **Represented:** same or better information in a tile.
- **Relocated:** leaves Impact but stays in the workspace.
- **Reduced:** less detail in Impact; the full detail is elsewhere.
- **Lost:** no home. A decision is required.

| Existing element (ID, baseline) | New home | Status | Gap or decision |
|---|---|---|---|
| IM-01 Fleet at horizon 1,354,421 | T2 total and areas | Represented | Tooltip basis corrected |
| IM-02 Car demand 252,217 kWh/d | T3 Line 1 | Represented | — |
| IM-03 Light-EV demand 440,321 kWh/d | T3 analyst view, watermarked | Reduced (deliberate) | Not visible in officer mode |
| IM-04 Car practical capacity 235,716 | T3 bars | Represented | — |
| IM-05 Extra car chargers 412 (pooled 138) | T3 unit-sum annotation and gap hover | Represented | — |
| IM-06 Norm sites 1,942 | T4 (a) | Represented | Split highway / town |
| IM-07 Requirement max(norm, energy) | T4 (a) + T3 | Represented, split | The single max() figure is intentionally gone |
| IM-08 Corridor compliance 31.0% | T4 highway "today" | Represented | — |
| IM-09 Urban cells without a site 718 | T4 town row | Represented | — |
| IM-10 Settlements beyond 52.4% | T4 people-row hover | Reduced | Settlement share only on hover; the people share leads |
| IM-11 People beyond 26.81 M | T4 people row | Represented | — |
| IM-12 Urgent units 13 | T5 colours and summary | Represented | — |
| IM-13 Short now 3 | T5 rows, flags, summary | Represented | Names now visible |
| IM-14 Sites 622 | T4 (a), T1 | Represented | Split new / back-up |
| IM-15 Public cost ₹4,997.8 lakh | T6, T1 | Represented | — |
| IM-16 Corridor gap closed 42.2% | T4 highway "added" | Represented | Shown as km and % of total km |
| IM-17 Settlements reached 3,501 | T4 hover, T6 selector | Represented | — |
| IM-18 People reached 7.74 M | T4, T6, T1 | Represented | — |
| IM-19 Holdout note | Validation tab; T1 limits | Relocated | Pre-registered verdict first; config-stamp check (study stamp `6147bd0a…` ≠ current) |
| IM-20 (a) Binding rule | — | Removed | No longer meaningful once split |
| IM-20 (b) Unit-sum vs pooled | T3 | Represented | — |
| IM-20 (c) Horizon status | T1 basis line, T2/T3 hatching | Represented | — |
| IM-20 (d) Heavy-duty NH stations 107 (fixed in bundle) | — | **Lost** | **Decision needed:** keep out of Impact (it is static and not an impact) or add to the T4 analyst hover. Recommended: T4 analyst hover, labelled "static". |
| IM-20 (e) Field verification "56 of 56 eligible" | T6 sliver hover | Represented | Add the site count to the hover |
| IM-20 (f) Back-ups "34 of pool; pool fixed at baseline supply" | T4 selected-segment hover | Represented | The fixed-pool caveat must be in the hover |
| IM-20 (g) Planner warnings | T1 constraints and warnings line | Represented | Revision 1 omitted it; restored |
| IM-21 Forecast chart: monthly registrations | T2 hover (monthly value) | **Reduced** | The monthly growth pattern is no longer drawn as a line. **Decision needed:** accept hover-only, or add an analyst-mode toggle "monthly registrations" inside T2. Recommended: the toggle. |
| IM-21 P10–P90 band, horizon and validated markers | T2 | Represented | — |
| IM-22 Change headline | T1 "since previous setting" | Represented | Revision 1 lost this; restored |
| IM-23 Stage line | T1 (plain language) + analyst trace | Represented | — |
| IM-24 Moved list | T1 change lines; Change history tab | Reduced | Empty-list bug disappears with the element |
| IM-25 Units line | T5 ghost markers (vs comparison); Change history (vs previous) | Represented / Relocated | — |
| IM-26 Portfolio line (+a / −d) | T1 "sites kept"; Change history | Reduced | Added and dropped counts on T1 hover |
| IM-27 Selection card | Unchanged, outside Impact | Relocated | T5 rows open it |
| IM-F1 Δ lines | Ghosts + T1 change line | Represented | — |
| IM-F2 Status chips | Evidence encoding + tooltip basis | Represented | — |
| IM-F3 Tooltips (9 empty) | Tile hovers | Represented | — |
| IM-F4 "needs population data" fallback | — | Removed | Unreachable |

**Net result:**
- **One element is lost:** the static heavy-duty count. A placement decision is needed.
- **One is under-represented:** the monthly registration trend. An analyst toggle is recommended.
- **Two items revision 1 dropped are restored:** "since previous setting" and planner warnings.

---

## 8. Number and dependency verification register

**How the checks were made.** All values come from Node engine runs of 2026-12-12 at default settings unless stated. The check column records the result.
- **✓**: matches the engine.
- **✗**: inconsistency found in revision 1 or the master plan. Flagged here, and corrected in this revision only where stated.
- **≈**: approximation, with a named dependency.

### 8.1 Values

| Claim | Engine value | Source | Check |
|---|---|---|---|
| Fleet now / horizon (2027-12) | 927,116 / 1,354,421 | `fleet.nowFleet`, `.horizonFleet` | ✓ |
| Cars 81,921 → 137,563; lev 824,604 → 1,189,619; depot 20,591 → 27,239 | Segment sums with `segInfo.family` | same | ✓ (sums equal totals) |
| Cars "about 1 in 10" at horizon | 10.2% | — | ✓ |
| Car D / Q, 2026-09 | 146,925 / 237,750 (0.62) | `statewide.now.car` | ✓ |
| Car D / Q, 2027-12 | 252,217 / 235,716 (1.07) | `statewide.horizon.car` | ✓ |
| D / Q by December 2026–2030 | See T3 table | Engine runs at each horizon | ✓ |
| P10–P90 demand 2027-12; 2030-12 | 217,232–279,588; 654,487–1,094,711 | Runs at `demand.quantile` p10/p90 | ✓ |
| Demand passes listed Q | 2027-11 | Runs at every forecast month 2026-10 to 2030-12 | ✓ (defaults only; section 3.1) |
| With-plan Q, 2028-12 | 308,711 (cNew 119.51) | 234,377 + 622 × 119.51 | **✗ revision 1 said 309,207** (fixed cNew 120.3 used, although the text said per-year cNew). Corrected. |
| With-plan Q, 2030-12 | 306,525 | 232,782 + 622 × 118.56 | **✗ revision 1 said 307,612.** Corrected. |
| D / with-plan Q, 2028-12 / 2030-12 | 1.241 / 2.940 | — | **✗ revision 1 said 2.93 for 2030-12.** 1.24 ✓. Corrected. |
| Gap at 2028-12 | 74,429 kWh/day; 80.6% within capacity; ≈ 623 guns | — | **✗ revision 1: 73,933 / 81% / 619.** Corrected. |
| "With plan, demand never falls back below capacity" | True at P50; false at P10 for 2028-12 (305,328 < 309,060) | — | **✗ overstated.** Qualified. |
| Assumed commissioning 2028-12 | Lead default **24** + grid delay 0 | `PARAMS delivery.lead` default; `shortage.lead` = 24 | ✓ (master plan said 12: ✗, flagged in §10) |
| Unit-sum 412 in 6 units; pooled 138 | `statewide.unitSum`, `.horizon.car.additional` | — | ✓ |
| Listed public sites 6,377; car-capable 1,501; DC 725 | `supply.pub`, `.car`, `.dc` | — | ✓ |
| Grades A 121 / B 5,940 / C 323 | `supply.grades` (all 6,384 listed rows, including restricted) | — | ✓ (base clarified) |
| Listed guns: DC car 1,320; AC car 1,683; legacy DC 125; unknown 13 | `supply.chargers` (public) | — | ✓; "unknown" has no kW (`CLASS_KW`) |
| Availability 0.8137 | Pooled S50 + S49 | config `energy.availability` | **✗ revision 1 attributed all three shares to "S49 programme figures".** Low is S50 (app), high is S49 (OMC), base is pooled. Corrected. |
| Norm sites 1,942 = 1,224 + 718 | `statewide.norm`, `.corridorSites`, `.urbanSites` | — | ✓ |
| Highway 31.0% → 60.1%; gap closed 7,565 of 17,910 km; total 25,957 | `corridorGap`, `planner.measures.corridorKmClosed` | — | ✓ (definitions consistent, §4.1) |
| Town squares 51.9% → 75.0%; 345 of 718; base 1,493 | `urbanGap`, `planner.measures.urbanCells` | — | ✓ |
| People within 10 km 62.2% → 73.1%; 26.81 M beyond → 19.07 M; base 70.87 M | `access.popBeyond`, `.popShare`, `planner.measures.peopleReached` | — | ✓ (upper-bound note, §4.1) |
| Settlements 47.6% → 60.8%; 3,501 of 13,885; 54 towns | `access.n`, `planner.measures` | — | ✓ |
| Eligible-candidate ceilings: 7,996 km; 377 squares; 4,787 settlements | Union of `coverage` sets over `planner.ineligible === null` | — | ✓ new; all candidates: 9,554 km / 398 / 6,853 |
| Revision 1 T4 "doubles highway coverage" | 31.0% → 60.1% is ×1.94 | — | Numerically close; wording **withdrawn** (implies site–coverage proportionality) |
| Announcement 1,250, Rs 777 crore, para 325 | S58 (CLAUDE.md) | — | ✓ |
| PM E-DRIVE 1,571 allocated, 0 installed | S49 (CLAUDE.md) | — | ✓. The date "1 Mar 2026" belongs to the OMC figure; **✗ the master plan attached it to PM E-DRIVE.** Date removed. |
| Urgent units 13 (Critical 2 + Existing 1 + Imminent 10); short now 3 | `units.rows`, `shortage.rows` | — | ✓ |
| Planning date on or before 2026-12: 15 of 29 (3 "now" + 12) | `.decision` | — | ✓; 3 units have no date (not short before 2030-12) |
| Lead 24 → 12 moves dates in 23 units; no output or site change | `diffOutputs` | — | ✓ |
| Short-now units' sites: DK 28, Shivamogga 18, Udupi 21 | `planner.perUnit` | — | ✓ |
| Public ₹4,997.8 lakh = 4,727.7 + 264.5 + 5.6 | `planner.totalPublic`, `.newSites`, `.redundancy`, `.verification` | — | ✓ (crore rounding note, §6.2) |
| Operator ₹4,253.9 lakh; total infrastructure ₹9,246.0 lakh | `.measures.operatorShare`, `.totalProjectCost` | — | ✓. **✗ Revision 1 stacked public ₹49.98 cr + operator ₹42.54 cr as "₹92.46 crore"**: that sum is ₹92.52 crore, because the project cost excludes field verification. Corrected by drawing verification outside the infrastructure total. |
| Category A 19.5% of subsidy, cap 20%; A 67 / B 79 / C 476 | `.catAShare`, `plan.catACap` = 0.2, `.categories` | — | ✓ |
| ₹64.5 per person; ₹1.43 lakh per settlement | 4,997.8 lakh ÷ 7,744,759; ÷ 3,501 | — | ✓ |
| Operators ₹0.85 per public ₹ | 4,253.9 ÷ 4,992.2 (sites) = 0.852; ÷ 4,997.8 = 0.851 | — | ✓ (base stated as site spend) |
| Per-site ₹14.865 = 6.6 + 8.265; A/B/C public 14.5507 / 11.012 / 6.612 | `costs.per` | — | ✓; EVSE subsidy applies to the excl-GST value (₹6.286 lakh) |
| Selection order begins with 34 back-ups | `planner.sites[].role`, ranks 1–34 | — | ✓ new |
| 337 sites in the first ₹2,500 lakh of selection order = rerun count | — | — | ✓ count only; coverage match unverified (E5 gate) |
| Budget reruns | Table §6.1 | — | ✓ |
| A8 interval coverage 64.3% / 73.0%, target 80% | CLAUDE.md, bundle | — | ✓ |
| Parity 156/156, including practical car 2027-12 and 2030-12 | `outputs/dynamic/parity_report.json` | — | ✓ |
| Engine run time | Cold full run ≈ 0.47–0.53 s; partial reruns after horizon or budget changes 78–89 ms; statewide stage ≈ 20 ms per horizon; planner ≈ 32–42 ms | Node, `r.ms`, trace | ✓ (revision 1's "80–90 ms per run" applied to partial reruns only; clarified) |
| Horizon options | 2026-12, 2027-06, 2027-12, 2028-12, 2029-12, 2030-12 | `PARAMS demand.horizon` | **✗ revision 1 said "each December"**: 2027-06 is also an option. Corrected. |
| T3 sharing T2's axis from 2022 | Capacity has no history; demand history is not computed | — | **✗ revision 1 implied T3 lines from 2022.** Corrected: T3 data begin at 2026-09. |

### 8.2 Dependencies

The parameter-to-tile dependencies follow `IMPACT_TAB_MASTER_PLAN.md` §8.2. That matrix was derived from the engine's declared node graph and a measured sweep. This revision re-checked:
- horizon: no effect on sites (622 at every option), units or dates;
- lead 24 → 12: dates only;
- adoption ×2: no site change;
- budget, land and grid screens: plan only.

**New dependencies introduced by this design:**
- **T3 Line 2** gains #69–70 (step position) and the planner family (step height). Needs E2.
- **T4 ceilings** depend on the screens (#50–54), #64–65 and the gap and access settings. Needs E3.

---

## 9. Implementation status ledger

### 9.1 Already implemented

| Capability | Where |
|---|---|
| Live engine recalculation on every parameter change, with a cached dependency graph | `engine-core.js:386-400`; `recalc()` |
| "Compare with" selector; saved scenarios storing parameters, KPIs and vintage | `scenario-workspace.js:113-122`, `:592` |
| `kpis()` and `diffOutputs()` (KPIs, unit changes, sites added, dropped and kept) | `engine-core.js:974-1013` |
| The 18 displayed values, the requirement note, the forecast chart, Last change, Selection | Current Impact panel |
| Data vintage display | `:95`, `:125` |
| Browser–Python parity at baseline (156 checks) | `tests/js/parity.mjs` |

### 9.2 In the engine, not displayed (display-only work)

| Field | Used by |
|---|---|
| `fleet.nowFleet` / `.horizonFleet` by segment; `segInfo.family` | T2 |
| `statewide.now.car` (D, Q); `.horizon.car.measures` (N, O, band); `.unitSum`; `.horizon.car.additional`; `.cNew` | T3 |
| `supply.car` / `.dc` / `.grades` / `.chargers` | T3, T4 |
| `corridorGap.totKm` / `.gapKm`; `urbanGap.urban`; `access.popShare`; `planner.measures.corridorKmClosed` / `.urbanCells` / `.townsReached` | T4 |
| `planner.newSites` / `.redundancy` / `.verification` / `.warnings` / `.eligibleCount` / `.ineligible` / `.perUnit` | T1, T4, T5, T6 |
| `shortage.rows[].shortage.car` (byScenario, decision, status); `units.rows[].state`; `unitEcon` | T5 |
| `costs.per`; `planner.measures.operatorShare` / `.totalProjectCost` / `.categories` / `.catAShare` | T6 |
| `diffOutputs().sites.jaccard` | T1 |
| Config `demand_evidence.policy_breaks` | T2 |

### 9.3 Requires new engine calculations (none of these exist)

| ID | Output | Tile | Method | Added time (estimate) |
|---|---|---|---|---|
| E1 | Trajectory at 2026-09 and each horizon option: car demand P10/P50/P90, listed practical capacity, cNew, unit-sum chargers and units short. **Plus a class × grade capacity split (gated).** | T3, T5 | Loop the existing `segDemand` / `allocate` / unit-sum code over the year points. `allocate` sums per site and class, so the split is one extra accumulation. | ~100–150 ms |
| E2 | Selected-site practical capacity (statewide and per unit) and commissioning offset | T3, T1 | Σ `newGun()` per selected site with its unit's demand mix; offset = lead + grid delay | < 5 ms |
| E3 | After-plan coverage and **eligible-candidate ceilings** (km, squares, settlements, people) | T4 | After = before − covered (definitions checked, §4.1); ceiling = union of eligible candidates' `coverage` sets | < 15 ms |
| E4 | Monthly cumulative fleet P10/P50/P90 by family, plus monthly registrations | T2 | Evaluate `stateAt(t)` for the three cumulative columns | negligible |
| E5 | Selection-order prefix series (cost, sites, people, settlements, km, squares) | T6 | Replay `take()` over `chosen` in order | < 10 ms |
| E6 | Planning dates due by the current month | T5, T1 | Count | negligible |
| E7 | Run stamp | T1 | Hash of parameters + config | negligible |
| E8 | Per-unit people beyond and newly reached | T5 | Union of `cover[i].settlement` by unit | < 10 ms |
| E9 | Per-unit car shortfall at the horizon | T5, T3 | Keep the per-unit values the unit-sum loop already computes and discards | negligible |
| E10a | Budget rerun markers (e.g. 50%, 150%, 200% of budget) | T6 | 3 planner reruns in idle time | ~45 ms each |
| E10b | Capacity sensitivity bracket at the horizon | T3 | Statewide-stage reruns over the single-parameter options in §3.1 | ~20 ms each, on demand |

**UI prerequisite, not an engine calculation:** a try/catch around `engine.run` in `recalc()`, the failed state, and clearing the busy state.

### 9.4 Still needs validation before display

| Item | What is unvalidated | Required check |
|---|---|---|
| Practical capacity Q (the whole T3 adequacy reading) | No empirical validation: no session, queue or per-charger energy data | Cannot be validated with current data. Keep the persistent badge, the sensitivity range and the "not adequate, only evenly-spread headroom" wording. |
| E1 class × grade split | Not implemented | Parity against a Python twin; class sums must equal the existing totals to 1e-6. Only then show the split. |
| E2 with-plan capacity | Statewide cNew approximation | Per-unit E2 with a Python twin; compare with the approximation |
| Commissioning step | One-step delivery, sanction month = current month | Assumption, stated in the hover. Phasing needs data the engine lacks (section 11). |
| E3 after-plan and ceilings | Derived here by subtraction and set union | Python twin + parity; 12 settlements outside any unit noted |
| E5 selection-order curve | Not a rerun | At 50% of the budget, compare the prefix with the rerun (2,152 settlements, 5.19 M people at ₹2,500 lakh). Display only with the "not a rerun" label. |
| Forecast beyond 2027-09 | Interval coverage below target | Hatching and status labels; first actuals check after archived 2026-10+ months |
| Region-state thresholds; lead time | Provisional choices | Labelled; T5 header |
| Holdout benchmark | "1.35 provisional" (hard-coded) vs pre-registered ≥ 1.50 = FAIL; study config stamp stale | Validation tab shows the pre-registered verdict first; the study must be re-run under the current config before quoting |

---

## 10. Corrections in this revision

**Against revision 1 of this file:**
1. **T1 wording.** Selected sites are no longer described as "operational". The verdict now reads "selected candidate sites (not approved) … if sanctioned … and delivered within the assumed 24-month lead time, would add capacity from 2028-12". The capacity clause starts with "Modelled, unvalidated".
2. **T3 validation.**
   - Section 3.1 added: the Q formula with code references, the parity status, and what demand ≤ Q does and does not mean. Statewide D ≤ Q is "headroom if evenly spread", never "adequate".
   - A sensitivity table shows D/Q at 2027-12 ranging from 0.49 to 2.11.
   - A persistent "Modelled · unvalidated" badge is added.
   - The class split is gated until E1 is parity-tested.
   - T3 data now begin at 2026-09.
3. **T3 numbers.**
   - With-plan capacity now uses per-year cNew: 308,711 / 306,525. The 2028-12 gap is now 74,429 kWh/day / 80.6% / ≈ 623 guns. The 2030-12 ratio is now 2.94.
   - The P50-only claim is qualified: at P10 the selected sites give brief headroom at 2028-12.
   - Horizon options include 2027-06.
4. **T4.**
   - Deployment (a) and coverage (b) are separated, with a no-proportionality caption.
   - "Doubles highway coverage" is withdrawn.
   - Eligible-candidate ceilings are added (7,996 km, 377 squares, 4,787 settlements). They show the remaining gap is mainly a candidate-availability limit, confirmed by budget reruns.
   - The definitional consistency of the after-plan values is checked (§4.1), and the people-beyond figure is noted as an upper bound.
5. **T5.** Planning dates are labelled model-derived, not statutory or official. A persistent header exposes the lead time, grid delay, quantile, capacity scenario and forecast status. Hollow markers show unvalidated dates. The statutory connection deadlines are distinguished.
6. **T6.**
   - The diminishing-returns sentence is withdrawn.
   - The selection-order curve is separated from actual rerun results, with the rerun table and E10a markers.
   - The selection order is noted to begin with 34 back-ups.
   - The ₹92.46 / ₹92.52 crore stacking error is fixed by showing field verification outside the infrastructure total.
   - Money is shown in lakh to avoid rounding mismatches.
   - The availability source attribution is corrected (S50 + S49, not S49 alone).
7. **Restored.** "Since previous setting" (IM-22) and planner warnings (IM-20 g), both dropped in revision 1.
8. **Status labels.** Every element is now marked [Shown], [Engine, not shown], [New: E#] or [Validate]. E10a and E10b are added and declared as new.

**Still outstanding in other files (flagged, not edited):**
- **`IMPACT_TAB_MASTER_PLAN.md`:**
  - R5 "≈ 0.81 with plan at 2027-12" ignores the lead time;
  - R7 says "lead 12" (the default is 24);
  - the walkthrough example "lead 12 → 24" should be "24 → 12";
  - "PM E-DRIVE … 1 Mar 2026": that date belongs to the OMC figure.
- **`IMPACT_SECTION_AUDIT.md`:**
  - R13 is partly wrong (saved scenarios do store KPIs and vintage);
  - §6.1 "₹0.65 per person" should be ₹64.5.

---

## 11. Unsupported data requirements

| Wanted | Why not supported | Instead |
|---|---|---|
| Future supply without the plan (deployment forecast) | No site-level pipeline or commissioning or attrition records; PM E-DRIVE and the Budget figures are statewide or announced only | No-new-build bars (T3); announcement marker (T4) |
| Phased delivery of the selected sites | No annual budget profile or phasing in the engine | One assumed commissioning step (T3), labelled |
| Verified operational supply | No site-level status or uptime (C10) | "Listed"; statewide point-in-time operating share in Q |
| Empirical capacity or utilisation | No session, queue or energy data (A14, A15, B14); BESCOM FY24 2.0% is a diagnostic | Persistent badge; sensitivity range |
| Capacity history | Listings have no commissioning dates | T3 begins at 2026-09 |
| Light-EV supply and requirement | Listings incomplete; ratings unitless | Analyst view, watermarked |
| Grid headroom | Distance screens only | T1 limits |
| Operator viability | No utilisation data; the calculator uses placeholders | Excluded |
| CO₂ or fuel saved | No factors in the repository | T1 limits |
| Forecast accuracy against actuals | Needs archived months after 2026-09 | Backtest coverage in the T2 caption |

---

## 12. Build order and gates

1. **UI error handling + E7 + T1.** Gate: a forced engine error shows the failed state, figures labelled "for [previous setting]", and the spinner clears.
2. **T4 with E3.** Gate:
   - after-plan values 60.1% / 75.0% / 73.1%;
   - ceilings 7,996 km / 377 / 4,787;
   - Python parity passes.
3. **T6 with E5, E10a.** Gate:
   - lakh totals 4,997.8 / 4,992.2 / 4,253.9 / 9,246.0;
   - prefix at ₹2,500 lakh compared with the rerun (2,152 settlements); the gap is reported, not hidden.
4. **T5 with E6, E9, then E8.** Gate:
   - 15 units with a planning date on or before 2026-12 at lead 24;
   - lead 12 moves dates only.
5. **T2 with E4; T3 with E1 (totals only) and E2.** Gate:
   - per-year D and Q equal single-horizon runs;
   - crossing 2027-11;
   - commissioning 2028-12;
   - parity passes.
6. **E1 class × grade split.** Shown only after its parity gate.
7. **E10b sensitivity bracket.** Then the dependency-matrix test across all six tiles, and an update to `scripts/qa_scenario_workspace.mjs`.

---

*Method and limits.*
- The engine values, crossing months, reruns, ceilings and sensitivity figures come from Node runs on 2026-12-12 at the stated hashes.
- With-plan capacity uses statewide cNew per year until E2 exists.
- The people ceiling is not computed here.
- The E5 coverage match with reruns is unverified.
- No browser testing was done.

---

## 13. Implementation status: initial build (2026-12-12)

This section was added after the build. The architecture above is unchanged. Details are in `IMPACT_TAB_BUILD_REPORT.md`.

| Item | Status |
|---|---|
| T1–T6 | Implemented as specified, with hover, keyboard, tap, table toggles, analyst mode, comparison ghosts and stale / failed states |
| E1 | Implemented, **except** the class × grade split, which remains gated (not computed or shown) |
| E2, E3 (incl. people ceiling), E4, E5, E6, E7, E8, E9, E10a, E10b | Implemented |
| E5 validation gate (section 9.4) | **Closed.** The selection-order prefix at the ₹2,500 lakh rerun's site count equals the rerun's coverage exactly (2,152 settlements, 217 squares). |
| Python twins and parity for E1–E5, E8, E9 | **Not done.** Outputs are verified against independent runs of the parity-tested browser engine (`tests/js/impact_check.mjs`, 35 checks) instead. |

**Deviations:**
- T2 policy-break ticks are omitted: not in the engine bundle, and not hard-coded.
- The T2/T3 shared crosshair is drawn in T2 only.
- E10a computes 0.5×, 1.5× and 2× automatically; the analyst button adds 3×.
- Commissioning assumes sanction in the current calendar month.

**Verified values at defaults (unchanged from section 8):**

| Measure | Value |
|---|---|
| Crossing month | 2027-11 |
| Assumed commissioning | 2028-12 (lead 24) |
| Demand above capacity at commissioning | 24% |
| Highway coverage | 60.1% |
| Town-square coverage | 75.0% |
| People within reach | 73.1% |
| Ceilings | 7,996 km / 377 squares / 4,787 settlements |
| Planning dates due | 15 units |
| Capacity sensitivity bracket | 0.49–2.11 |
