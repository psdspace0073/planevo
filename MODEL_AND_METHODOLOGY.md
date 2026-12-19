# Model and methodology: Karnataka prediction and decision engine

Numbers in this document come from `outputs/prediction/engine_summary.json` and the stage outputs named beside them. Values followed by a hidden `<!--n:…-->` marker are checked against those files by `tests/unit/test_doc_numbers.py`. A drifted number fails the test suite.

## 1. What the engine predicts and decides

The engine answers the question in the original design document (§2): *what should the state fix or build next, where, for whom, at what public cost, and why?* It does so for Karnataka in five steps:

1. **Predict** battery-EV (BEV) registrations statewide, by vehicle segment and for 29 official district units, 12 months ahead (validated) and to 2030 (scenario).
2. **Diagnose** where public charging falls short of the Ministry of Power 2024 placement norms and of access thresholds.
3. **Require**: estimate how many chargers are needed, as max(norm, energy), with every assumption visible.
4. **Decide**: select a budgeted portfolio of candidate premises with PM E-DRIVE cost splits, compared with simpler rules.
5. **Prove**: test the planner against listed chargers it was not shown, under a rule fixed before the run.

It does **not** predict charger utilisation, uptime or operating status. No source records them. It does not locate demand below the registering office, and it does not present any site as approved, available or operational.

## 2. Source hierarchy applied

| Source | Role | How it shaped the build |
|---|---|---|
| `deep-research-report-2.md` (primary) | Technical direction | Update stale figures, deduplicate within 50–100 m, respect connector compatibility, use official benchmark costs and subsidy categories, validate out of sample (no circularity), add tests and sanity checks, run the data / algorithm / demo-ready gates |
| Phase 1 plan | Strategic fallback | Not found in the repository. The nearest document, an earlier project note (not included in this repository) ("Phase 1: national BEE layer"), was used for the national layer's scope |
| Competitive analysis (`COMPETITIVE_ADVANTAGE_BLUEPRINT.md`) | Differentiators | BEE-led supply, MoP-norm gaps, settlement access, budgeted greedy with guarantee, cluster-blocked backtest, PM E-DRIVE costing, doc-drift gate. The competitor folder `saanp/` is not on this machine, so its code could not be re-read |
| `PREDICTION_ENGINE_SPEC (2).md` (repository spec) | Implementation detail | Stage layout, model list, MASE selection, empirical intervals, Jaccard sensitivity, holdout pass rule |

**Deviations, with evidence:**
- **S35 instead of S26 as the forecast input.** S35 is complete (57 months, 0 missing cells). S26 has 33 unpublished RTO-months, and S35 carries the vehicle class that Design doc segments need. S26 is kept as a cross-check: S35 − S26 = 783<!--n:data_audit_flags.s26_minus_s35_total:int--> registrations in total.
- **District-unit demand is estimated.** CLAUDE.md says the RTO-to-district crosswalk is "not recovered". In this repository it was later rebuilt from the Transport Department's official grouping (S30 Tables 27–29), with every unit sum verified (S31, `docs/research/GAP_CLOSURE_REPORT.md`). The engine uses the 29 official units, never splits combined units, and labels unit values "registering office, estimate".
- **Cost benchmarks.** The research report and Design doc cite INR 6.04 lakh upstream and INR 7.25 lakh EVSE (BEE, August 2022). The PM E-DRIVE FAQ held in `data/raw` (S34, Q6) shows that BEE revised the EVSE benchmarks in October 2025: CCS-II 60 kW is INR 3.40 lakh including GST, and upstream subsidy follows the DISCOM demand note. The engine uses the October 2025 values and reports the 2022 figures beside them for audit.
- **National counts in the research report.** The report quotes 29,151 stations (end-2025) and 67,657 chargers (August 2026). These were not verified against a held document, so the engine does not use them. The national layer uses the held BEE list (S16, 39,641 rows) and VAHAN (S24) only.

## 3. Forecasting (stage 2)

**Data.**
- The statewide series is monthly BEV registrations from S35: ELECTRIC(BOV) + PURE EV, January 2022 to September 2026, 57 months.
- Annual totals are 95,770 / 152,715 / 179,238 / 203,698 / 232,343 (2026 is January–September).
- Registrations are flows, not fleet.

**Models.**

| ID | Model | Notes |
|---|---|---|
| M0 | Seasonal naive ("repeat last year") | Design doc test A baseline |
| M1 | Seasonal naive × trailing-12-month YoY growth | |
| M2 | Damped Holt-Winters, additive seasonality, on log y | α, β, φ, γ chosen on training SSE only (320-point grid) |
| M3 | OLS on log y: trend + 11 month dummies. **Beyond month 12** the fitted yearly increment repeats instead of compounding (`forecast.long_horizon_trend`; provisional, see `reports/LONG_HORIZON_FORECAST_CORRECTION_2026-12-13.md`) | normal equations |
| M4 | Logistic S-curve on deseasonalised cumulative registrations × seasonal factors | challenger: market potential is not identifiable from 57 months |
| M5 | Straight-line trend on levels | Design doc test A baseline |

**Validation design.**
- There are 13 rolling origins (September 2024 to September 2025) with horizons 1–12, and every model is refitted at every origin on data up to that origin.
- Leakage is tested directly: poisoning every value after an origin leaves that origin's forecasts unchanged.
- Metric: MASE, where the scale is the in-sample seasonal-naive MAE of the training window. WAPE is secondary.
- Selection: the lowest mean MASE. The mean of the top two models is used only if it beats both.

**Result.**
- **Statewide:** the selected model is the mean of M2 and M5, with MASE **0.635**<!--n:forecast.mean_mase:f3-->. Seasonal naive scores **1.065**<!--n:forecast.seasonal_naive_mase:f3-->.
- **Test A** (fit to Dec 2024, predict 2025): **passed**. The selected model's 2025 monthly WAPE is 0.102, against 0.195 for repeat-last-year and 0.144 for the straight line.
- **Test B** (unit shares, h = 12): the trailing-share method (WAPE 0.245) beats unit seasonal naive (0.321).
- **Segments:** each is selected separately (`demand_forecast.json` → `segments`). Two segments, 2W-for-hire and 3W goods, have MASE > 1 even after selection, and are reported as weakly predictable.

**Uncertainty.**
- P10/P50/P90 = point × exp(empirical quantiles of the backtest log errors at the same horizon), a split-conformal form.
- **Test F (range honesty) failed.** In a nested evaluation that uses only errors known before each origin, **67.5%**<!--n:forecast.test_f_coverage:pct1--> of outcomes fell inside P10–P90 (target 80%).
- **Cause:** a regime shift. January–September 2026 is +56% on January–September 2025, starting in March 2026.
- The P50 bias adjustment therefore assumes the 2026 acceleration persists. `model_point` is published beside P50 for that reason.
- Beyond 12 months, bands widen by √(h/12) and are labelled `scenario_unvalidated`.

**Next 12 months (Oct 2026 – Sep 2027):** P50 **334,193**<!--n:forecast.next_12_months.p50:int--> registrations (P10 281,240<!--n:forecast.next_12_months.p10:int-->, P90 472,855<!--n:forecast.next_12_months.p90:int-->).

## 4. Supply layer (stage 1)

**Construction.**
- BEE coordinate-grouped sites (S19, 6,056) are the backbone.
- Open Charge Map (386 records) and OSM (67) are linked by **mutual** nearest neighbour within 100 m. The research report's dedupe radius is 50–100 m, and the layer reports 25/50/100/150 m sensitivity.
- Every source record appears exactly once in the lineage, and a test checks this.

**Grades.**
- A: at least two sources.
- B: BEE only.
- C: OCM or OSM only.

Grades measure evidence, not reliability.

**Classes.** Classes come from the connector standard (S33 Annexure I, S34 Table 1):
- `dc_car`: CCS-II.
- `ac_car`: Type 2 and Bharat AC-001.
- `lev`: IS-17017-2-6/2-7 and LEV AC.
- `legacy_dc`: Bharat DC-001 and CHAdeMO. These are excluded from car capacity per Design doc §3.1.

BEE rating values state no unit. Since S48, a row's rating is used as kW only when it lies inside its connector standard's kW range (S33 Annexure I, S34 Table 1); otherwise the class kW applies. BEE ratings agree with OCM kW within 10% at 73 of 80 DC-car linked sites. The previous class-kW basis stays selectable (`energy.supply_parameter_set`).

**Charger count rule.** One BEE row = one charger, so connectors that share a cabinet count once (Design doc §3.3).

**Result.**
- 6,384<!--n:supply.sites:int--> sites: 145 grade A, 5,919 B, 295 C.
- 1,501<!--n:supply.car_capable_public_sites:int--> public car-capable sites, of which 725<!--n:supply.dc_car_public_sites:int--> are DC-car.

## 5. Gap intelligence (stage 3)

Five gap types from Design doc §3.3 are computed separately. There is no composite index, because a composite would need arbitrary weights.

| Gap | Rule | Base result |
|---|---|---|
| G1 corridor | S33 cl. 11(1)(b): a site every 20 km. NH/SH ways (S23) are cut into ~1 km samples, and one-way carriageways are weighted 0.5 to approximate the centreline. A sample is a gap when no site within 1 km of the same corridor lies within S/2. Straight-line distance makes gap km a lower bound. | DC-car compliance **31.0%**<!--n:gaps.dc_compliant_share:pct1--> of 25,957<!--n:gaps.corridor_km:int--> centreline km. 1,224<!--n:gaps.dc_sites_needed_one_side:int--> sites per side close it |
| G1-HD | S33 cl. 11(1)(c), 12(7): heavy-duty fast charging every 100 km, ≥ 2 chargers of ≥ 240 kW | Only 2 listed sites pass the screen. NH compliance 1.1%<!--n:gaps.heavy_duty_nh_compliant_share:pct1--> |
| G2 urban grid | S33 cl. 11(1)(a): a station inside every 1 km cell of notified urban areas. No notified list is held, so an urban proxy is a cell with a city/town node, or ≥ 5 amenities within 3 km of an OSM urban place node | 718<!--n:gaps.urban_gap_cells:int--> of 1,493<!--n:gaps.urban_proxy_cells:int--> urban-proxy cells have no public site |
| G3 access | Distance from 26,512 settlements to the nearest site × 1.3 detour | **52.4%**<!--n:gaps.car_access_beyond_10km_share:pct1--> of settlements are more than 10 km from a car-capable site |
| G4 resilience | Towns/cities with exactly one reachable car-capable site | 79<!--n:gaps.towns_cities_single_site:int--> |
| G5 reliability | Not measurable: no BEE row records operating status, and OCM status is crowd-sourced | Evidence gap only |

**Evidence persistence.**
- A gap that remains when **every listing counts** is "confirmed".
- A gap that appears only under grade-A supply is "verify first": 6,729<!--n:gaps.verify_first_gap_km:int--> km of DC corridor.

**Rank stability.**
- For each family, district rankings are compared across the parameter grid by Spearman ρ.
- Ranks are published only if the median ρ ≥ 0.8. All three families pass (0.94–1.00).

## 6. Requirements (stage 4)

**Norm requirement.**
- Corridor sites (one per S km per side) plus uncovered urban cells.
- Low/base/high values follow the S and k grids.
- Heavy-duty NH stations are reported separately: 103.

**Energy requirement (Design doc eq. 1–3).**
- Demand: D = Σ_s N_s · d_s · e_s · p_s (kWh/day).
- Capacity (`energy.capacity_model`, layered by default; `reports/CAPACITY_MODEL_REPORT.md`). Five measures are kept apart, per charger class at a site with c guns, rated P, listing weight w:
  - nameplate N = w · P · 24;
  - operational O = w · a · H · c · p, where p = min(gun kW, vehicle kW) mixed over the segments served (vehicle kW from S38 Table 6);
  - practical Q = w · a · 24 · c · p · min(H/24, ρ*(c)/k): ρ*(c) is the per-gun occupancy at which the busy-hour wait probability stays within the service standard (Erlang C, M/M/c), and k the busy-hour peak factor from S38's time-of-charging bands;
  - estimated throughput T = N · u_obs (u_obs = 2.0%, BESCOM FY24 metered; a diagnostic, never a capacity);
  - demand-implied utilisation D/N and occupancy D/O.
  - Availability a is applied once. The listing weight w is existence × public only: working status is availability, and freshness and location do not change how much energy a charger delivers.
  - Capacity scenarios: LOW = listings with w ≥ 0.8 and low availability; CENTRAL = listing-weighted, base availability; HIGH = every public listing, high availability, high compatibility.
  - Each unit and family gets a band: demand above operational capacity (not servable by listed chargers at all), above practical capacity (a service shortfall), within practical capacity, or below the viability utilisation (8–10% cited, Design doc [7]).
  - The previous formula C = P · H · u · a · combined confidence stays selectable (`observed_utilisation`). It used the observed average u as a limit and discounted downtime twice; in BESCOM's area its capacity is 0.61× the energy already metered (S47).
- Additional chargers: n_min = max(0, D − Q_allocated) / q_new, with q_new the practical energy of one new gun (DC 60 kW, AC 7.4 kW equivalent, LEV 12 kW). n_viable = (D / u_viable − N) / (24 · P_new) is the count beyond which network utilisation falls below viability. Where demand exceeds operational capacity, n_min is reported as "not a build count".
- N is the registered BEV stock: VAHAN registrations from 2003 onward (63,479 before 2022, S46), without retirement because deregistrations by fuel are not published. The previous proxy (cumulative since January 2022) stays selectable (`energy.fleet_basis`).
- Every factor is in `configs/prediction_engine.json` with its basis. The demand factors come from S46 (`reports/DEMAND_EVIDENCE_REPORT.md`):
  - d and p: surveyed, from the CSTEP 2023 Bengaluru EV-owner survey.
  - e: certified, from the PM E-DRIVE and ICCT figures weighted by the Karnataka maker mix.
  - The previous assumptions stay selectable (`energy.parameter_set`).
  - Charger-side factors (S48, capacity study):
    - availability is Karnataka's reported operating-share range (0.54 / 0.81 / 0.85);
    - vehicle charging power and the busy-hour peak factor are survey-derived (S38 Tables 4 and 6);
    - the service standard (busy-hour wait probability 0.2 / 0.3 / 0.5) and hours remain assumptions;
    - observed utilisation (BESCOM FY24, 2.0% of listed rated kW over 24 h) is used only as a diagnostic.

**Requirement** = max(norm, energy) for cars.
- The base case uses CENTRAL capacity. The **central range** is fleet P10 × tolerant service standard and gun-rated vehicle power × HIGH capacity, and fleet P90 × strict standard and low vehicle power × LOW capacity, with other factors at base. This is the decision range. The all-extreme corners are reported only as stress bounds.
- For December 2027, the base case needs 1,942<!--n:requirements.car_family.base.requirement_2027_12:int--> additional car sites. The central range is 1,413<!--n:requirements.car_family.central_low.requirement_2027_12:int-->–3,495<!--n:requirements.car_family.central_high.requirement_2027_12:int-->. The coverage norm binds in the base case (the energy term is 202 DC guns at practical capacity); the energy term binds in the central-high case and by December 2030.
- The tornado (energy term, base 202) shows the listing-evidence scenario moves it from 0 to 1,594; private-car energy per km from 202 to 1,679 (its high bound is the retained previous assumption); private-car daily km from 0 to 821; the service standard from 0 to 783. Under the previous capacity formula the same base case needed 5,183 and utilisation alone moved it from 2,320 to 13,773.
- Light EVs: listed LEV demand exceeds the operational capacity of the listed LEV points (in September 2026 they would need to be occupied about 4.1 times over, every available gun every open hour, at the power e-2Ws draw), so the LEV gun count is not a build count; it flags the demand estimate (public share = stated main location) and the LEV inventory for checking (`reports/OUTSTANDING_SHORTCOMINGS.md`).

**Region states (Design doc Table 4)** for the 29 units:
- Pressure: demand / CENTRAL practical capacity above the configured quantile (median) of the comparison population. Thresholds, the comparison population and each unit's evidence are stored in `requirements.json`.
- Trend: whether the next 12 months exceed the last 12.
- Capacity: demand above or below practical capacity (a service shortfall, not a physical deficit; see the capacity band).
- "Unknown (evidence too weak)" applies when a unit has under 300 registrations a year or no listed compatible capacity.

**Shortage date T and decision date T − L (eq. 4).** These are computed on the P50 path with listed capacity held constant and L = 12 months. They are derived estimates by registering office.

## 7. PM E-DRIVE costing (stage 5)

**Site configuration.** 1 × CCS-II 60 kW + 1 × LEV 12 kW. Both connector types are eligible under S34 Table 1.

**Benchmarks.**
- EVSE: BEE October 2025 values (S34 FAQ Q6a, incl. GST), 3.40 + 1.60 = INR 5.00 lakh.
- Upstream: INR 14.80 lakh. This is the 2022 benchmark for ≤ 100 kW (S34 Table 3), used as a placeholder for the DISCOM demand note.
- GST is not subsidised (FAQ Q6c). GST on EV chargers is 5% (GST Council, [gstcouncil.gov.in/node/5246](https://gstcouncil.gov.in/node/5246), checked 4 December 2026), with the pre-2019 18% as a sensitivity. The first build assumed 18%; see `reports/ralph_loop_log.md` #11.

**Shares (S34 Table 2).**
- A: 100% upstream + 100% EVSE.
- B: 80% + 70%.
- C: 80% upstream.

Subsidy = share × min(benchmark, actual). No actual quotes are held, so the benchmark is used.

| Category | Total (INR lakh) | Public | Operator |
|---|---|---|---|
| A | 19.80 | 14.55<!--n:costing.A.public_cost:f2--> | 0.24 |
| B | 19.80 | 11.01<!--n:costing.B.public_cost:f2--> | 4.63 |
| C | 19.80 | 6.61<!--n:costing.C.public_cost:f2--> | 7.96 |

**Category A cap.** A should not exceed 20% of the requested subsidy (FAQ Q1a). The cap is enforced inside the optimiser.

## 8. Site selection and optimisation (stage 6)

**Candidates** are real OSM premises inside Karnataka:
- fuel stations;
- public parking;
- bus stations;
- government premises (townhall, public building, court, police, fire station, post office).

Premises within 100 m of an existing listed site are dropped, leaving 4,372 candidates. Each candidate is categorised from its tags, for example a PSU OMC brand gives B. Untagged premises default to C and are flagged.

**Objective.** There are three demand-unit families, each normalised to a total of 1:
- corridor gap samples, weighted by km / S;
- urban gap cells, weighted by min(amenities, 20)/20;
- under-served settlements.

The modes differ only in settlement weights:
- **Efficiency:** each unit's next-12-month registrations (P50), spread over its settlements by place type. This is an estimate.
- **Equity:** place-type weights.

**Algorithm.** Lazy greedy on gain per rupee of public cost, then the better of that set and the best single affordable site.
- The guarantee is ≥ ½(1 − 1/e) ≈ 0.316 of the optimum for budgeted maximum coverage (Khuller, Moss and Naor 1999).
- A unit test checks this bound against brute force on 25 random instances.
- The Category A cap is a side constraint outside the guarantee.
- Ties break on candidate ID, so runs are deterministic.

**Result at an illustrative INR 5,000 lakh budget (efficiency mode).**
- 612<!--n:portfolio_efficiency.sites:int--> sites, public cost INR 4,993.5 lakh.
- 40.8%<!--n:portfolio_efficiency.corridor_gap_share_closed:pct1--> of corridor gap closed.
- 227 urban gap cells covered.
- 3,493<!--n:portfolio_efficiency.underserved_settlements_reached:int--> under-served settlements reached.

**Baselines on the same budget** (Design doc §5; objective values):

| Baseline | Objective |
|---|---|
| Engine | 1.086<!--n:portfolio_efficiency.objective:f3--> |
| Best simple rule: farthest from a listed car charger (generalises the Design doc Mysuru rule) | 0.438<!--n:portfolio_efficiency.best_baseline_objective:f3--> |
| Random, mean of 100 draws | 0.417<!--n:portfolio_efficiency.random_mean_objective:f3--> |
| Allocation in proportion to registrations | 0.352 |
| Nearest substation | 0.122 |
| Amenity density | 0.025 |

The engine also beats the random P95 at all 8 budgets on the curve.

**These comparisons use the engine's own objective.** The independent check is the backtest (§9).

**Sensitivity.** Fifteen variants were run: detour factor, settlement radius, family weights, public cost ±30%, budget ±20%, the activity and road spatial priors, and the two settlement weightings not in use (S37 population as published, and place type). The median Jaccard similarity with the base portfolio is 0.87<!--n:sensitivity_median_jaccard:f2-->, and 206 sites are selected in every variant. Sites are classed stable (≥ 80% of variants), moderately stable (≥ 50%) or sensitive. Each site card lists the variants under which that site drops out.

**Data stress (Design doc test D).** Three stresses were applied; Design doc fixed no numeric pass rule, so the overlap is reported:

| Stress | Jaccard with base | Base sites kept |
|---|---|---|
| Drop 20% of listed sites | 0.84<!--n:stress_test_d.0.jaccard_with_base:f2--> | 563<!--n:stress_test_d.0.base_sites_kept:int--> of 384 |
| Duplicate 10% of listed sites | 1.00<!--n:stress_test_d.1.jaccard_with_base:f2--> | 611<!--n:stress_test_d.1.base_sites_kept:int--> |
| Shift registrations by a factor in [0.8, 1.2] per unit | 0.97<!--n:stress_test_d.2.jaccard_with_base:f2--> | 601<!--n:stress_test_d.2.base_sites_kept:int--> |

Recommendations mostly hold. Dropping listed chargers changes the most, as expected, because gaps reopen.

## 9. Validation against reality (stage 7)

**Design.** The design and the PASS/FAIL rule were written to `configs/prediction_backtest_preregistration.json` before the first run. Its SHA-256 was recorded in `outputs/prediction/backtest_preregistration_receipt.json`; a git commit of it was blocked by the session's permission policy.

**Procedure.**
- For each of 5 seeds, hide every public site in 20% of the 5 km blocks that hold a car-capable site.
- Rebuild all demand units and exclusions from the visible sites only, so no hidden site leaks through a 25 m neighbour.
- Let the planner choose K candidates, where K is the number of hidden car-capable sites.
- Measure recall within 1 km (urban) or 5 km (elsewhere).

**Result: FAIL**<!--n:backtest.verdict:str-->.
- **Primary condition (not met):** pooled across seeds, the planner found 727<!--n:backtest.planner_hits:int--> of 1,352<!--n:backtest.evaluated_sites:int--> hidden sites, against a random mean of 488.6. The ratio is **1.46**<!--n:backtest.ratio_planner_to_random:f2--> (95% bootstrap CI 1.40<!--n:backtest.bootstrap_95ci.0:f2-->–1.52<!--n:backtest.bootstrap_95ci.1:f2-->). The planner is better than random, but below the required 1.5. These figures are for the default population weighting (S37 WorldPop 100 m); the rule was pre-registered with place-type weights, which give 1.26, so the population figure is a post-hoc check.
- **Secondary condition (met):** the planner beat the amenity-density baseline in 5 of 5 seeds.

This tests resemblance to where operators listed chargers, not optimality or need.

## 10. Assumptions and limitations

**Demand.**
- There is no located demand. Registrations are counted at the registering office: Vahan allows registration at any office in Karnataka (S30 §3.3).
- There is no active-fleet figure, so the fleet is the registered stock (2003 onward) without retirement.

**Supply.**
- Listed is not operational. No BEE row has a status, and OCM status is crowd-sourced.
- The BEE list is dated 26 October 2025.

**Spacing and urban norms.**
- The MoP placement norms are advisory ("may be adopted").
- Straight-line distance makes corridor gaps a lower bound.
- Opposite-side placement is not observable.
- The urban areas are proxies, not state-notified urban areas.

**Energy and cost.**
- The demand factors rest on a Bengaluru-only survey (stated main charging location, not metered energy) and on certified (not real-world) energy per km. Charger hours remain an assumption. Availability is point-in-time station status, not uptime. Utilisation is corroborated only in aggregate, and alone changes the requirement about sixfold.
- Costs are benchmarks, not quotes. Upstream is a placeholder for the DISCOM demand note. Categories are modelled, and the nodal agency decides them.

**Validation.**
- Test F and the backtest both fail their pre-set bars, and both are published.
- There is no field verification, no CEA energy cross-check (CEA data are not held) and no population raster.

## 11. Design doc gap-closure additions (4 December 2026)

These were added to close gaps between the engine and the Design doc methodology. The full requirement-by-requirement account is in `PREDICTION_ENGINE_GAP_CLOSURE_REPORT.md`.

### 11.1 Segments and demand evidence
- **Segments (Design doc Table 3).** Two-wheeler; two-wheeler for hire; e-auto; e-rickshaw; three-wheeler goods; private car; app cab and taxi; bus; goods; other.
  - E-rickshaw, buses and goods vehicles are depot-charged and outside public planning, as Design doc states.
  - Company/fleet versus individual ownership, transport versus non-transport, and maker mix are **blocked**: S35 carries vehicle class only.
- **EV share.**
  - By RTO, from S35 battery-EV divided by S26 all-fuel. Months without S26 rows stay missing.
  - By segment, statewide, from the S29 class × month all-fuel exports (2025 and Jan–Sep 2026).
- **Rolling 12-month growth.** Annotated with the one dated policy break held: PM E-DRIVE notified 29 Sep 2024 (S34). The largest rise in growth is detected in March 2026.
- **Anomaly flags.** Bulk-registration spikes and head-office share outliers are flagged as prompts, not findings.
- **Demand levels.** Realised and attempted demand are blocked (no operator data). Latent demand is the modelled energy demand, labelled as an estimate.

### 11.2 Charger evidence confidence (Design doc §3.1)
- **Five scores per site:** existence, public accessibility, freshness, working status and location accuracy. Their product is the combined confidence.
  - Freshness decays by age with a 3-year half-life.
  - Working status uses a prior of 0.7, reduced by crowd fault reports.
  - All weights are labelled assumptions.
- **Status ladder:** listed 6,359; commissioned and energised unknown (null, not zero); verified working 0.
- **Counting units:** stations, sites, chargers and connectors are counted separately.

### 11.3 Compatible capacity scenarios (Design doc §3.3)
- **LOW:** chargers with confidence ≥ 0.5 and low availability.
- **CENTRAL:** every eligible charger weighted by its confidence, at base availability.
- **HIGH:** every eligible charger at high availability, with the high compatibility variant.
- **Allocation without double counting:** each charger's energy is split across its compatible segments in proportion to demand, and allocated plus unallocated energy equals the total (tested).
- **Eligibility:** captive or restricted sites are excluded. Legacy GB/T and CHAdeMO connectors count for cars only in HIGH.

### 11.4 Capacity gaps, region states and shortage dates
- **Capacity gap per unit and family:**
  - "confirmed" if short even with HIGH capacity;
  - "verify first" if short only in CENTRAL and LOW;
  - "at risk" if short only in LOW.
- **Region states:** the eight Design doc states plus an independent "Unknown (evidence too weak)" state.
- **Shortage dates:** given per capacity scenario. Decision dates use lead times of 6, 12 and 18 months.

### 11.5 Scenario variables and demand drivers
- **Scenario variables** each carry a unit, low/base/high values, source and basis: adoption ±20%, km/day, kWh/km, public share, home-charging access, utilisation, availability, connector compatibility, charger openings and closures, and grid lead time.
- **Driver register:** all 16 Design doc drivers, grouped by whether they create, move, convert or limit demand.
  - Seven act through exactly one engine parameter each; a test checks that no parameter is driven twice.
  - The rest are listed as not modelled, with the missing data named.
  - A development project would count only from the under-construction stage.

### 11.6 Geographic compliance, travel time and resilience
- **Compliance report:**
  - 1 km urban grid;
  - 20 km highway spacing, one side and both sides;
  - 100 km heavy-duty spacing with ≥ 2 chargers of ≥ 240 kW, both sides;
  - the ~50 km Karnataka intercity target (cited, unverified);
  - a 2022-norm comparison at 25 km and a 3 km grid (cited, unverified).
- **Travel time:** multi-source Dijkstra on a junction graph of S23 major roads, with free-flow speeds as assumptions. It is reported separately from distance compliance and is never combined with it.
- **Population-weighted accessibility:** blocked, because there is no population raster and only 360 settlements carry a population tag.
- **Resilience:** for every settlement with exactly one reachable car-capable site, that site is critical. The engine lists critical sites and the towns that depend on them. This is modelled, not operational reliability.

### 11.7 Interventions and portfolios (Design doc §3.5, Table 6)
- **Five-gap register:** access, capacity, reliability, resilience and policy flags for each of the 29 units and each charger family, with severity and intervention. There is never a single score.
- **Non-build ladder:**
  - upgrade obsolete connectors;
  - repair (crowd fault reports);
  - extend access (captive sites);
  - correct captive records;
  - add power at AC-only sites in units with capacity gaps;
  - shared residential charging (scenario only);
  - energise (blocked: no energisation data).
- **Intervention portfolios.** In each mode (efficiency, equity), the budget is spent in this order:
  1. field verification in "verify first" units, capped at 2% of the budget;
  2. redundancy sites beside critical sites, capped at 20%;
  3. the remaining budget goes to the existing greedy planner, with the redundancy sites preselected so nothing is counted twice.
- **Proposal export:** `proposal_export.csv` carries the Design doc site-card fields, including demand and capacity ranges, access hours, grid-risk band, evidence dates, conditions and tier.

### 11.8 Validation matrix
Design doc tests A–G, the spatial holdout and the three comparisons are listed with explicit outcomes:
- **A and B:** PASS.
- **D and G:** REPORTED (Design doc set no numeric pass rule).
- **F and the holdout:** FAIL.
- **C:** BLOCKED. A 180-record stratified sample is exported and awaits hand labels.
- **E:** BLOCKED (CEA data are not held).
- **NITI–WRI and PM E-DRIVE-approval comparisons:** BLOCKED.

## 12. Model repair (10 December 2026)

Methods changed in this repair; previous methods stay selectable. Evidence, validation design and limits: `reports/MODEL_REPAIR_REPORT_2026-12-10.md`.

- **Forecast intervals (stage 2).** `forecast.interval.method = pooled_sqrt_h`: P10/P90 = P50 × exp(q × √min(h, 12)), q the 10th/90th percentile of nested log errors scaled by √h, pooled over horizons, from targets in the last 24 months (calibration history extended to 2019-01 with S46). P50 = the model point (a median-bias adjustment made P50 less accurate in 10 of 11 series). Cumulative bands use errors of cumulative totals, not sums of monthly quantiles. Beyond 12 months bands are held at their 12-month width (scenario). Previous: `empirical_by_horizon`.
- **Segment/statewide coherence.** `forecast.reconciliation = wls_structural`: monthly P50 paths reconciled (WLS, variance ∝ squared trailing-12 mean level); segment P50s sum to the statewide P50. Previous: `none`.
- **Region-state trend (stage 4).** `region_states.trend_method = local_significant`: trend ratio × the unit's share momentum where a Welch t-test on monthly shares gives |t| ≥ 1.96. Previous: `statewide_inherited` (identical ratio in every unit).
- **Planner efficiency objective (stage 6).** `planner.coverage.settlement_objective = access_gain`: demand-weighted road km of access gained by each settlement, capped at the 10 km access standard (p-median style). Objective values are not comparable with the previous `binary_radius` objective. Equity mode unchanged.
- **Duplicate matching (stage 1).** `supply.match_rule = attribute_aware`: operator-agreeing pairs linked first; distance-only links (100 m) vetoed when the records name different known operators. Previous: `distance_only`.
- **Not changed:** LEV demand and capacity values (contradiction documented in `outputs/capacity/lev_consistency_study.json`; LEV requirements are diagnostics, not build targets) and the car requirement formula (sensitivity in `outputs/capacity/car_requirement_study.json`).

## 13. Model repair, round 2 (10 December 2026)

Evidence and validation: `reports/MODEL_REPAIR_REPORT_ROUND2_2026-12-10.md`. Previous methods stay selectable.

- **Forecast intervals.** `forecast.interval.method = online_meta`: at each origin, the candidate band (24-month pooled window, volatility-normalised errors with 12/24-month volatility windows, exponentially weighted errors) with the lowest mean log interval score on evaluations already resolved; the 24-month window until 24 exist.
- **Bulk registration events.** `forecast.bulk_events = compound_poisson`, only for intermittent series (Syntetos–Boylan ADI > 1.32): single-office batches (≥ 30 registrations and ≥ 10× the office's trailing median) are removed from the series before fitting and modelled as a Poisson process (Jeffreys rate posterior, negative-binomial counts × mean event size).
- **Regional trend.** `region_states.trend_method = local_eb`: share momentum shrunk toward "in line with the state" by empirical Bayes; class from the 90% posterior interval.
- **Car energy requirement.** `energy.requirement_aggregation = unit_sum`: the sum of each unit's shortfall after its own listed capacity; the statewide net (spare capacity anywhere offsets shortfall elsewhere) is reported beside it.
- **Inventory check.** `region_states.thresholds.inventory_check = 1`: a unit whose demand exceeds the 24-hour nameplate of every listed charger is marked "listed inventory cannot carry demand" instead of a shortage state.
- **Unchanged:** planner method (round-2 variants did not beat it under the pre-registered equity guard and tie rule) and all demand and capacity values.
