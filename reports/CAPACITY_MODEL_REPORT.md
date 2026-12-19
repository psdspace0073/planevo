# Capacity model: diagnosis, alternatives tested and the selected formulation

Date: 2026-12-09. Scope: how listed public chargers become "capacity" in the prediction engine (Python `src/evinfra/prediction/requirements.py`, browser `src/engine/engine-core.js`, config `energy.capacity_model`). Every figure below comes from `outputs/capacity/capacity_model_study.json` (`python -m evinfra.prediction.capacity_model_study`) or `outputs/prediction/requirements.json`. Unless stated otherwise, figures are statewide, for the central listing scenario, at the September 2026 fleet, with evidence demand.

**Verdict.** The previous formula measured today's average throughput and called it capacity. It has been replaced by a layered model. That model keeps five quantities apart and sizes the network on practical capacity.

The new model is **mathematically consistent and physically bounded, but not validated**. Its main inputs are survey-derived (S38) or assumed. No queue, session or per-charger energy data exist to test it.

## 1. Diagnosis of the previous model

**Formula.** C = P × H × u × a × w, summed over listed chargers and allocated to compatible segments. This was Design doc eq. 1, with an evidence weight added.

| Variable | Meaning in the code | Unit | Source | Problem |
|---|---|---|---|---|
| P | rated kW per BEE row (S48), else class kW | kW | BEE, S33/S34 | Linear in P. A 240 kW gun counted four times a 60 kW gun's energy, yet cars draw 25–50 kW (S38). |
| H | operating hours per day, 12 / 18 / 24 | h | assumption | Multiplies u, which is itself a share of time. The BESCOM 2.0% corroboration is a 24-hour figure but was applied to 18 h. |
| u | utilisation, 0.02 / 0.05 / 0.10 | share | cited 1–5% observed; BESCOM 2.0% | An **observed average** used as a **capacity limit**. |
| a | availability, 0.54 / 0.81 / 0.85 | share | reported operating shares (S48) | Fine alone, but repeated (next row). |
| w | combined confidence = existence × public × freshness × working × location (median 0.44) | — | heuristic | **Working** (0.7) repeats a. **Freshness** overlaps a: closed listings are already in the non-operational share. **Location** changes where a charger is, not how much energy it delivers. |

**Flaws found:**

1. **Observed average treated as the maximum.** With u = 5%, C is roughly what chargers deliver today. "Demand > C" therefore means "estimated demand exceeds today's throughput": an inconsistency between two estimates, not a shortage. The requirement n = (D − C)/C_new also sized new chargers to run at 5% of 18 h × 0.81, about 3% of 24-hour nameplate. That is below the 8–10% the same Design doc report cites as needed for viability, so the old model planned networks it said could not pay.
2. **Downtime counted twice, or three times.** For LEV: u 0.05 × H/24 0.75 × a 0.81 × w 0.44 = **1.35% of 24-hour nameplate**. Demand equal to 65% of LEV nameplate therefore read as 48.6× "capacity". (The earlier "264%" figure is the same ratio expressed against usable hours.)
3. **Contradicted by observation.** In BESCOM's units, the previous central car "capacity" is **15,218 kWh/day**. That is **0.61×** the 24,767 kWh/day BESCOM metered at LT EV-tariff connections in FY24 (S47). Listed chargers already deliver more energy than the formula says they can.
4. **No pooling, no vehicle limit.** A six-gun hub was worth six isolated guns. A faster gun always added energy.
5. **Labels.** Under the previous model every unit's LEV gap was "confirmed", and 27 of 29 car gaps were "confirmed" or "verify first". Those labels described a throughput comparison as if it were a physical deficit.

## 2. What "capacity" should mean: five measures

For each charger class at a site:

- c = guns of that class at the site;
- P = summed rated kW;
- w = listing weight (existence × public; 1 for every listing in the HIGH scenario);
- a = availability, applied once;
- H = operating hours;
- p = delivered power = min(gun kW, vehicle kW), mixed over the segments the gun serves by occupied time (harmonic mean weighted by demand);
- ρ\*(c) = the largest per-gun occupancy whose busy-hour waiting probability stays within the service standard (Erlang C, M/M/c);
- k = busy-hour peak factor.

| # | Measure | Formula (kWh/day) | Measures | Does not measure |
|---|---|---|---|---|
| 1 | Nameplate N | w · P · 24 | installed equipment | downtime, hours, vehicles, queues |
| 2 | Operational O | w · a · H · c · p | energy if every available gun were occupied every open hour at the power vehicles draw | queueing: a physical ceiling, not a plan |
| 3 | Estimated current throughput T | N · u_obs (u_obs = 2.0%, BESCOM FY24 LT) | today's delivery, scaled from one ESCOM | anything per unit: it is not observed below ESCOM level |
| 4 | Practical (planning) Q | w · a · 24 · c · p · min(H/24, ρ\*(c)/k) | energy deliverable while the busy-hour wait meets the standard | uptime over time, per-site peaks, socket sharing |
| 5 | Demand-implied utilisation | D/N and D/O | how hard listed equipment must work to serve the estimate | whether demand is located at listed chargers |

Ordering: Q ≤ O ≤ N always holds (tested). Capacity, shortages, shortage dates and the energy requirement use Q. Each unit and family gets a band:

- D > O: **exceeds operational capacity**. Listed chargers cannot serve the demand even at full occupancy, so either the demand estimate or the inventory is wrong, or a large unlisted supply exists.
- Q < D ≤ O: **above practical capacity**. This is a service shortfall (queues), not a physical deficit.
- D ≤ Q and D/N ≥ 9%: **within practical capacity**.
- Otherwise: **below viability utilisation**.

The requirement becomes a window:

- **n_min** = (D − Q)/q_new: the guns needed at the service standard;
- **n_viable** = (D/u_viable − N)/(24 · P_new): beyond this, network utilisation falls below viability.

Where D > O, n_min is labelled "not a build count".

## 3. Inputs of the layered model and their evidence

| Input | Value | Basis |
|---|---|---|
| Vehicle power (cap `power`) | e-2W 0.78 kW slow / 3.3 kW fast; e-3W 3.3; car 3.3 AC / 25 DC; cab 7.2 AC / 50 DC | S38 Table 6 (CSTEP 2023, "based on market review"): a published assumption |
| e-2W public power (base) | 1.0327 kW | Derived. S38 Figs. 56 and 60 and Table 14 give 1.16 fast sessions a month against 15.2 sessions in all, so 7.6% of sessions are fast. Dividing by the public share 0.42 gives 18.2% of public sessions fast, assuming every fast session is public. |
| Peak factor k | car 1.2428, LEV 1.6441 | Derived. S38 Table 4 time-of-charging bands, mixed by statewide segment demand: busiest band's hourly rate ÷ the all-day mean |
| Service standard (cap `service`) | busy-hour P(wait) 0.2 / 0.3 / 0.5 | **Assumption.** No Indian standard or queue data. |
| ρ\*(c) at P(wait) 0.3 | 0.30 (c = 1), 0.47 (2), 0.61 (4), 0.72 (8) | Erlang C (exact for M/M/c) |
| Listing weight | existence × public; LOW keeps w ≥ 0.8 | heuristic scores (unchanged) |
| Availability, hours | 0.54 / 0.81 / 0.85; 12 / 18 / 24 | S48 reported shares; hours assumed |
| Observed utilisation | 0.0199 (0.01–0.05) | BESCOM FY24 metered (S47); a diagnostic only |
| Viability utilisation | 0.08 / 0.09 / 0.10 of 24-hour nameplate | cited, Design doc [7]; basis not stated |

The derived constants are written to the config and tested equal to the study's derivation (`test_config_constants_equal_the_study_derivation`).

## 4. Formulations tested

### 4.1 Statewide results

Statewide, central listings. Extra guns are new 60 kW DC (car) or 12 kW LEV guns at the Dec 2027 P50 fleet.

| Formulation | Car capacity (kWh/day) | Car D/C | LEV capacity (kWh/day) | LEV D/C | Extra car guns, 2027 | Extra LEV guns, 2027 |
|---|---|---|---|---|---|---|
| Previous (P·H·u·a·confidence) | 23,888 | 6.15 | 6,234 | 48.62 | 5,183 | 53,967 |
| Nameplate | 1,460,776 | 0.10 | 379,499 | 0.80 | 0 | 351 |
| Operational | 423,387 | 0.35 | 74,322 | 4.08 | 0 | 26,043 |
| Estimated throughput | 29,069 | 5.05 | 7,552 | 40.13 | 7,766 | 82,520 |
| Single planning u = 0.10 | 89,148 | 1.65 | 23,160 | 13.09 | 1,849 | 26,021 |
| Single planning u = 0.20 | 178,295 | 0.82 | 46,320 | 6.54 | 418 | 12,352 |
| Single planning u = 0.30 | 267,443 | 0.55 | 69,480 | 4.36 | 0 | 7,795 |
| Layered, no pooling (c = 1) | 136,269 | 1.08 | 18,082 | 16.76 | 968 | 121,910 |
| Layered, no vehicle limit | 493,876 | 0.30 | 76,111 | 3.98 | 0 | 34,388 |
| **Layered (selected)** | **229,381** | **0.64** | **24,480** | **12.38** | **202** | **120,219** |

### 4.2 Like-for-like test: BESCOM, FY24, cars

Car family only, in the seven BESCOM units, with the fleet at October 2023 (`bescom_fy24_car_test`). Metered LT EV-tariff energy is 24,767 kWh/day (all vehicles; a lower bound on what listed chargers deliver).

- Engine car demand is 27,277 kWh/day: **1.10×** metered. This is consistent; the demand side is not refuted.
- The previous capacity is **0.61×** metered: below observed delivery, so it cannot be a capacity.
- Layered practical capacity is **6.9×** metered: consistent.
- A search for the strictest service standard compatible with observation passes at every P(wait) ≥ 0.01. The meter data therefore **cannot bound the service standard**. Nothing was fitted to it.

LEV has no metered counterpart (most LEV points sit on host connections), so no like-for-like test exists.

### 4.3 Sensitivity

The full grid has 81 runs: service × vehicle power × listing scenario × hours, each at three levels. Swing is the change in the median requirement across one input's levels.

| Family | Extra guns, 2027 (min / median / max) | Bands across runs | Largest swing |
|---|---|---|---|
| Car | 0 / 0 / 2,985 | 45 within practical; 24 above practical; 12 exceed operational | listing scenario (823), then service (243), vehicle power (202), hours (40) |
| LEV | 16,313 / 108,811 / 372,230 | exceeds operational in all 81 | vehicle power (126,303), then service (111,938), listing scenario (57,282) |

Reading:

- **Robust:** the LEV conclusion (demand exceeds what listed LEV points can physically deliver) holds in every run. The car energy term at Dec 2027 is below the base coverage norm (1,938 sites) in 75 of 81 runs (below the low norm, 1,411, in 69).
- **Assumption-sensitive:** the size of the car energy term, and anything about LEV beyond "infeasible".
- **Hours** matter only through the H/24 cap at large multi-gun sites.

### 4.4 Edge cases

All recorded in the study and tested:

- zero demand gives 0 guns and "below viability";
- no listed sites gives "no compatible capacity listed";
- P(wait) → 0 gives occupancy 0, new-gun capacity 0 and an extra-gun count of None. This case raised a division by zero on the AC-equivalent count; that is fixed.
- P(wait) → 1 caps occupancy at H/24;
- availability 0 leaves only nameplate;
- missing ratings fall back to class kW;
- Erlang C reproduces M/M/1 (P(wait) = ρ) and the textbook M/M/2 value.

## 5. Selection

**Selected: layered model with practical capacity (Q) for planning, and the bands and window above.**

| Alternative | Why rejected as the planning measure |
|---|---|
| Previous | Observed average used as the limit; downtime discounted twice; capacity below metered delivery (0.61×); requirement ∝ 1/u. |
| Nameplate | A physical upper bound only. It ignores downtime, vehicle draw and queues, so cars would never need energy-driven guns. |
| Operational | A hard ceiling at 100% occupancy, which means unbounded queues. Kept as the infeasibility test. |
| Estimated throughput | Describes today's use, not what the equipment can do. Using it as capacity repeats the original flaw. Kept as a diagnostic. |
| Single planning u | Replaces one arbitrary percentage with another. The requirement moves from 0 to 1,849 car guns between u = 0.30 and 0.10, with no structure behind the choice. |
| Layered, no pooling | Ignores that multi-gun hubs serve more vehicles per gun at the same wait. Car capacity is 41% lower than with pooling, against queueing theory. |
| Layered, no vehicle limit | Credits guns with power cars cannot draw (car capacity 2.2× higher). It made the 240 kW option look four times as productive as 60 kW. |

The layered model was chosen because it:

- respects physical bounds (Q ≤ O ≤ N);
- applies each discount once;
- uses the only Karnataka-relevant evidence on how vehicles charge (S38);
- passes the one like-for-like observation;
- separates a service shortfall from an impossible demand.

It also makes the interface say the right thing: for LEV, "check the demand estimate and the inventory", not "build 120,000 guns".

**What would change this decision:**

- **CPO session or queue data** (OCPI sessions, CDRs): they would replace the assumed service standard and peak factor with measured occupancy and wait.
- **Per-connector power and cabinet sharing:** would fix the one-server-per-row simplification.
- **Metered energy per charger or by district:** could calibrate u_obs and test Q below the ESCOM level.
- **LEV session or swap-station data:** would show whether stated "public" e-2W charging happens at listed points at all.

If session data showed busy-hour occupancy far above the Erlang-C values with acceptable waits (for example, drivers queueing by appointment), a simple calibrated practical-utilisation model could replace the queue model.

## 6. Implementation

- **Python:** `requirements.py` holds `erlang_c`, `max_occupancy`, `delivered_kw`, `practical_occupancy`, `site_weight` (layered weight), `allocate_capacity` (by_measure), `new_charger_practical` and `capacity_band`.
  - Outputs: `requirements.json` gains `measures`, `requirement_reading`, unit `capacity_band`, `capacity_measures_central_kwh_day`, `implied_utilisation_of_nameplate`, `capacity_band_counts` and `capacity_model`.
  - `planner.py`: new-site capacity range. `decision.py`: capacity flag measure and intervention text.
- **Browser:** the same functions in `engine-core.js`.
  - New controls: `cap.model`, `cap.service`, `cap.power`, `cap.viability`; `cap.utilisation` is now the previous model only.
  - Map metrics: capacity band (car, LEV) and demand/practical capacity.
  - Unit detail: band, N/O/Q, D/N.
  - Validation tab: the five measures, both models, the study table and the BESCOM test.
  - Bundle column `listing_weight`.
- **Comparison:** `energy.capacity_model.value = observed_utilisation` reproduces the previous engine. Parity checks the git c7648ad portfolios and ladder under it, and `test_previous_model_reproduces_the_supply_evidence_run` confirms 5,183 / 20,153.
- **Tests:**
  - parity: 98 / 98, including N, O, Q, band and n_viable per family and horizon, and unit bands;
  - `tests/unit/test_capacity_model.py`: 11 tests;
  - workspace QA: 33 / 33 configurations, 16 / 16 phase tests, including the new C31 (previous model) and C32 (optimistic practical capacity).

## 7. Effect on results

**Dec 2027 base:**

| Measure | Previous model | Layered model |
|---|---|---|
| Car requirement | 5,183 (energy binds) | **1,938** (coverage norm binds; energy term 202) |
| Central range | 1,411–24,971 | **1,411–3,551** |
| Dec 2030 requirement | 20,153 | **5,775** (energy binds) |

**Unit classifications (September 2026 fleet):**

| | Previous model | Layered model |
|---|---|---|
| Car capacity gap | 13 "confirmed", 14 "verify first", 2 at risk | 2 short in all scenarios, 2 verify first, 5 at risk, 20 sufficient |
| Car capacity band | — | 23 below viability utilisation, 4 above practical capacity, 2 within practical capacity |
| Car region states | Emerging shortage 13, Critical shortage 14, Growth zone 2 | Growth zone 15, Imminent risk 10, Critical shortage 4 |
| LEV | short in all 29 units | short in all 29; every unit's band is "exceeds operational capacity" |

**Statewide practical capacity, central (September 2026, kWh/day):**

| Family | Practical Q | Operational O | Nameplate N |
|---|---|---|---|
| Car | 229,381 | 423,387 | 1,460,776 |
| LEV | 24,480 | 74,322 | 379,499 |

Demand is car 146,925 and LEV 303,080 kWh/day.

## 8. Limitations

Recorded in `reports/OUTSTANDING_SHORTCOMINGS.md` under "Capacity |":

- the service standard is assumed;
- the peak factor comes from banded, mostly home-charging survey data, so it understates the true peak;
- vehicle power comes from a market review;
- multi-socket AC cabinets are treated as one gun;
- capacity depends on the demand mix;
- the viability basis is unstated;
- the BESCOM check covers one ESCOM, one year and LT only;
- the headline requirement depends on the formulation.

The demand, supply and population comparison outputs were computed under the previous formula and have not been rerun.

**Status:** implemented and internally consistent; **not validated** against session, queue or per-charger energy data, which do not exist in this project.
