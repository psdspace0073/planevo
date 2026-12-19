# **EV Infra / Planevo · Karnataka Prediction Engine · Parameter Register** 

Built from the code, configs/prediction_engine.json, engine outputs, reports/COMPLETE_DATA_INVENTORY.md, the capability audit and the Miro board · 5 Dec 2026 · 82 parameters: Implemented 36 · Partial 24 · Missing 22 · No code, data or outputs were changed. 

**Status** : Implemented / Partial / Missing (as found in code) **Role** : Control · Read-only · Internal · Diagnostic · Deferred; **Ph** = officer phase 1–5 **Now / fetch** : data available now / fetchable (COND. = agency, operator or manual **Officer** : YES / NO / MAYBE relevance to the state nodal officer (see §6) process) **Method** : RULE-BASED / HYBRID / ML **Priority** : Now · Fetch (data first) · Field (evidence required) · Defer · Reject 

## **1. Parameter register** 

|**ID**<br>**Parameter**|**Status**|**Officer**|**Role /**<br>**phase**|**Method**|**Now /**<br>**fetch**|**Priority**|**Current formula or value**|**Proposed formula and validation**|**Source, limits, synthetic**|
|---|---|---|---|---|---|---|---|---|---|
|**A. EV demand and flee**|**t**|||||||||
|**A1**<br>**BEV registrations**<br>**(RTO × class ×**<br>**month)**|**Implemented**|**YES**|Read-only<br>Ph 2|RULE-<br>BASED|YES / —|**Now**|Observed S35 (from VAHAN S29). BEV =<br>Electric(BOV) + Pure EV. Missing months<br>stay blank|Monthly refresh adapter with SHA-256<br>versioning. Test: row/hash diff and missing<br>≠ 0|S35/S29 VAHAN dashboard (MoRTH). Manual<br>export. 2026 partial; S35 truncated to the last<br>complete month<br>Synthetic: No|
|**A2**<br>**EV share of all**<br>**registrations**|**Implemented (observed, RTO level)**|**YES**|Read-only<br>Ph 2|RULE-<br>BASED|YES / —|**Now**|Per RTO, last 12 months: BEV (S35) / all-fuel (S26, with 18 missing office-months from the S29 office exports of 2026-10-26); 67/67 offices complete; coverage block in demand_evidence. Statewide share from the S29 state export, never by summing offices. Outlier fence Q3 + 3·IQR (no office flagged at 1.5, 2 or 3)|Logistic share-curve challenger still not built|S26 + S29 (VAHAN). The earlier "43/68" figure is outdated; 39/42 overlapping office-months identical (3 revised)<br>Synthetic: No|
|**A3**<br>**Active fleet and**<br>**survival /**<br>**scrappage**|**Partial**|**MAYBE**|Control<br>Ph 2|RULE-<br>BASED|PARTIAL /<br>COND.|**Fetch**|Default fleet = registered BEV stock: VAHAN<br>registrations 2003 onward (S29 history → S46;<br>63,479 before 2022), no retirement<br>(energy.fleet_basis; browser demand.fleetBasis;<br>previous proxy since_2022 selectable)|Retirement stays a scenario (demand.retirement,<br>cohorts incl. pre-2022). Replace with active<br>stock / deregistrations by fuel when the<br>Transport Department releases them|S29 VAHAN dashboard (observed registrations).<br>Deregistrations by fuel not published;<br>data request drafted (reports/data_requests)<br>Synthetic: No|
|**A4**<br>**Segment / vehicle-**<br>**class mix**|**Implemented**|**YES**|Control<br>Ph 2|RULE-<br>BASED|YES / —|**Now**|10 segments from S35 VAHAN classes;<br>public_planning flag; depot segments<br>excluded. Map checked against VAHAN<br>vehicle categories (T / NT): all within 0.25%<br>(S46)|Keep. Owner type (company vs private car)<br>needs the Transport Department|S35/S29 VAHAN classes; S29 category<br>exports 2026-12-07 (S46 summary)<br>Synthetic: No|
|**A5**<br>**Owner type,**<br>**transport**<br>**category, maker**<br>**mix**|**Partial (owner type unavailable)**|**MAYBE**|Internal<br>Ph 2|RULE-<br>BASED|PARTIAL /<br>COND.|**Fetch**|Maker mix per class and transport category (T / NT) statewide (S29 2026-12-07, S46). Per RTO: transport-class share of BEV registrations (demand_evidence.transport_classes). Owner type: the VAHAN dashboard offers no owner axis (axes: category, class, norms, fuel, maker, state; checked 2026-12-09)|Owner type only by aggregate request to MoRTH/NIC or the Transport Department|S29, S35. Ownership never inferred from class<br>Synthetic: No|
|**A6**<br>**Registration**<br>**forecast (growth /**<br>**adoption)**|**Implemented**|**YES**|Read-only<br>Ph 2|HYBRID|YES / —|**Now**|ENS(M2 damped HW on log + M5 linear),<br>selected by MASE over 13 origins × 12 h.<br>MASE 0.635, WAPE 14.2% (seasonal naive<br>23.8%)|Origins advance with new data; register<br>challengers (M3 + policy dummies, EV<br>share). Promote only on MASE gain +<br>Diebold-Mariano|S35 2022-01 → latest month. Origins fixed in<br>config (2024-09..2025-09)<br>Synthetic: Pipeline tests|
|**A7**<br>**Adoption**<br>**multiplier**<br>**(scenario)**|**Partial**|**YES**|Control<br>Ph 2|RULE-<br>BASED|YES / —|**Now**|0.8 / 1.0 / 1.2 on post-observation forecast;<br>applied only in scenario_variable_runs<br>(requirements.py:243-248)|Propagate to region states, shortage dates<br>and planner demand weights. Test: +20%<br>moves every downstream row|Assumption (Design doc Test D ±20%)<br>Synthetic: No|
|**A8**<br>**Forecast**<br>**prediction**<br>**intervals**|**Implemented**|**YES**|Diagnostic<br>Ph 2|HYBRID|YES / —|**Now**|Empirical log-error quantiles; × √(h/12)<br>beyond 12. Test F 64.3% coverage vs 80%<br>target: FAIL (h10–12: 1/18)|Per-horizon split-conformal recalibration.<br>Accept if rolling-origin coverage is 75–85%|Only 13 origins: small calibration set<br>Synthetic: No|
|**A9**<br>**Daily km per**<br>**segment (d)**|**Implemented (survey)**|**YES**|Control<br>Ph 2|RULE-<br>BASED|YES / COND.|**Now**|Surveyed: 2W 15.7/24.8/33.8; 2W-hire<br>49.6/64.5/79.4; car 30.9/44.4/57.9; cab<br>79.7/95.0/110.3; e-auto 70.1/85.1/100.0<br>(bin lower edges / midpoints / upper edges)|Bengaluru-only survey (2023); replace with<br>statewide telematics or a Karnataka travel<br>survey. Previous values selectable<br>(demand.paramSet)|S38 CSTEP (2024) Bengaluru EV-owner<br>survey, Appendix 1 Figs 52-53, 72-74<br>Synthetic: No: range|
|**A10**<br>**Energy per km (e,**<br>**kWh/km)**|**Implemented (certified)**|**YES**|Control<br>Ph 2|RULE-<br>BASED|YES / COND.|**Now**|Certified, maker-weighted (KA VAHAN<br>2022-01..2026-09): 2W .027/.033/.045;<br>hire .027/.030/.045; car .105/.105/.18; cab<br>.102/.102/.18; e-auto .060/.069/.10. High<br>bound = previous assumption|Real-world consumption not acquired: needs<br>fleet telematics or CPO session data|S39 MHI PM E-DRIVE model list<br>(kWh/100 km); S40 ICCT GAR 2025 (WLTP<br>Wh/km); S29 maker mix<br>Synthetic: No|
|**A11**<br>**Public charging**<br>**share (p)**|**Implemented (survey)**|**YES**|Control<br>Ph 2|RULE-<br>BASED|YES / COND.|**Now**|Surveyed main charging location: 2W<br>.35/.42/.49; hire .25/.40/.57; car<br>.33/.41/.51; cab .03/.09/.23; e-auto<br>.03/.08/.22 (Wilson 95%)|Stated location, not metered energy;<br>replace with CPO / ESCOM session data.<br>Previous values selectable (demand.paramSet)|S38 CSTEP (2024) Figs 54-55, 75-77;<br>commercial n approximated (100+ / 3)<br>Synthetic: No: range|



|**ID**<br>**Parameter**|**Status**|**Officer**|**Role /**<br>**phase**|**Method**|**Now /**<br>**fetch**|**Priority**|**Current formula or value**|**Proposed formula and validation**|**Source, limits, synthetic**|
|---|---|---|---|---|---|---|---|---|---|
|**A12**<br>**Home charging**<br>**blocked (Δ)**|**Partial**|**MAYBE**|Control<br>Ph 2|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|Δ −0.1 / 0 / +0.2 (scenario); p_without_home<br>0.80 (0.75-0.90) from the survey (was 0.9)|Δ stays a scenario: housing-society and<br>ESCOM residential EV connection data needed|S38 (p_without_home: public share of<br>personal owners not charging at home)<br>Synthetic: No: Δ range|
|**A13**<br>**Public energy**<br>**demand (D)**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|D = N·d·e·p kWh/day per unit × segment<br>(Design doc eq. 2)|Monte Carlo over input ranges (fixed seed)<br>instead of corner cases; report<br>P10/P50/P90|Derived; inputs mostly assumptions<br>Synthetic: Tests only|
|**A14**<br>**Realised demand**<br>**(delivered kWh)**|**Missing**|**YES**|Deferred<br>Ph 3|RULE-<br>BASED|NO /<br>COND.|**Field**|Blocked (demand_levels.realised)|kWh per site-month from CPO / OCPI|Needs operator MoU<br>Synthetic: No|
|**A15**<br>**Attempted**<br>**demand (failed**<br>**starts, queues)**|**Missing**|**MAYBE**|Deferred<br>Ph 3|RULE-<br>BASED|NO /<br>COND.|**Field**|Blocked|CPO logs|Needs operator MoU<br>Synthetic: No|
|**A16**<br>**Latent demand**|**Partial**|**MAYBE**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|= modelled D, labelled estimate|No change|—<br>Synthetic: No|
|**A17**<br>**Demand drivers**<br>**(procurement,**<br>**development,**<br>**tourism,**<br>**employment)**|**Partial (flags only)**|**MAYBE**|Deferred<br>Ph 2|RULE-<br>BASED|NO /<br>COND.|**Defer**|Spike candidates (own ratio > 3 or ratio ≥ 3 × statewide ratio, ≥ 50 BEV) classified: market-wide surge (high confidence in the month before a gazetted break), transport-class batch, unexplained local spike. Default spike_rule relative_to_state: 7 possible-bulk RTO-months (previous absolute rule: 19, of which 12 in statewide surges, 10 before a policy deadline). Totals never changed|Dealer, fleet and government procurement records per RTO-month would let the rule be scored|S66 study; no labelled cases held<br>Synthetic: No|
|**A18**<br>**Policy breaks**|**Implemented (dated, officially reported)**|**NO**|Internal<br>Ph 2|RULE-<br>BASED|YES / —|**Now**|2023-06 e-2W incentive cut (S.O. 2235(E)); 2024-04 FAME-II end + EMPS start (S.O. 2526(E), 1334(E)); 2024-10 EMPS end + PM E-DRIVE (S.O. 3009(E), 4259(E)). Tests: 2024-04 a level shift; 2023-06 a pre-deadline spike only; 2024-10 no statewide break. Used to label spikes; not in the selected model|Intervention dummy in an M3 challenger (only 2024-04 justifies one)|S63 eGazette originals; S65_policy_breaks.csv<br>Synthetic: No|
|**A19**<br>**RTO → district**<br>**spatial allocation**|**Implemented**|**MAYBE**|Internal<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|Crosswalk: 67 RTOs (61 verified_official + 6<br>combined) → 29 units; demand by<br>registering office|Keep the estimate label on the map;<br>settlement-based priors for sub-district<br>spread|Registering office ≠ place of use<br>Synthetic: No|
|**B. Charging infrastruct**|**ure and supply**|||||||||
|**B1**<br>**Charger inventory**<br>**and source**<br>**reconciliation**|**Implemented**|**YES**|Read-only<br>Ph 1|RULE-<br>BASED|YES / YES|**Now**|BEE S18/S19 + OCM export + OSM; grades<br>A/B/C|Refresh adapters with a version diff. A<br>listing is not operational|BEE ratings unitless. The raw OCM file is<br>absent; the engine reads<br>outputs/gap_analysis/charging_inventory.json<br>Synthetic: No|
|**B2**<br>**Charger identity**<br>**matching**|**Implemented (validated)**|**YES**|Internal<br>Ph 1|RULE-<br>BASED|YES / —|**Now**|Mutual nearest neighbour within 100 m, kept after validation: on 1,359 labelled BEE-OCM/OSM pairs, 100 m has the highest F1 (P 0.729, R 0.765, F1 0.746; 25 m 0.522, 50 m 0.681, 150 m 0.732)|Precision is capped near 0.73 at every radius by co-located operators (different CPOs at one mall or highway restaurant); needs operator-aware matching validated against field-checked pairs|S48 (labels from operator evidence + 47 desk-read pairs; not field-verified)<br>Synthetic: No|
|**B3**<br>**Evidence-**<br>**confidence scores**<br>**(existence, public,**<br>**freshness,**<br>**working, location)**|**Implemented**|**MAYBE**|Diagnostic<br>Ph 1|RULE-<br>BASED|YES / —|**Now**|Additive heuristic scores<br>(supply.confidence); not probabilities|Calibrate (logistic) on the 180 Test C hand<br>labels; then report Brier score|Test C sample drawn but not labelled<br>Synthetic: No|
|**B4**<br>**Public / private /**<br>**captive access**|**Partial**|**YES**|Read-only<br>Ph 1|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|OSM access tag and source flags|Field verification; operator declarations|—<br>Synthetic: No|
|**B5**<br>**Commissioned /**<br>**energised /**<br>**working status**|**Partial (state level)**|**YES**|Read-only<br>Ph 1|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|Per site: strongest evidence class (listed (unverified) 6,345; crowd-reported not operational 5, temporarily unavailable 2; restricted 7). State ledger: PM E-DRIVE 1,571 allocated, 0 installed; FAME-II 788 installed; OMC 2,400 installed, 2,039 operational, 0 decommissioned|Site-level commissioning, energisation and status need BESCOM / BHEL dashboard / OCPI records (BHEL dashboard is login-only)|S48; S49 (MHI parliamentary answers); S52 (BESCOM EoI)<br>Synthetic: No|
|**B6**<br>**Connector**<br>**compatibility c(i,s)**|**Implemented**|**NO**|Internal<br>Ph 1|RULE-<br>BASED|YES / —|**Now**|Base / high matrices from S33 Annex I and<br>S34 Table 1|No change|BEE connector field quality<br>Synthetic: No|
|**B7**<br>**Charger power**<br>**(kW)**|**Implemented (validated for cars)**|**YES**|Control<br>Ph 1|RULE-<br>BASED|YES / PARTIAL|**Now**|Per BEE row: rating used as kW when inside its connector standard's range (S33/S34), else class kW (supply.paramSet; energy.charger_kw_basis). BEE vs OCM kW agree within 10%: DC car 73/80, AC car 12/19; no independent kW check for LEV. Layered capacity delivers min(gun kW, vehicle kW), vehicle kW from S38 Table 6 (e-2W 0.78/3.3, car 3.3/25, cab 7.2/50; cap.power)|Connector-level output and shared-cabinet limits need CPO / OCPI EVSE records|S48 rating validation; S33, S34<br>Synthetic: No|
|**B8**<br>**Shared power**<br>**cabinets**|**Missing**|**NO**|Internal<br>Ph 1|RULE-<br>BASED|NO /<br>COND.|**Field**|None|Cap site kW at the cabinet rating|No source<br>Synthetic: No|



|**ID**<br>**Parameter**|**Status**|**Officer**|**Role /**<br>**phase**|**Method**|**Now /**<br>**fetch**|**Priority**|**Current formula or value**|**Proposed formula and validation**|**Source, limits, synthetic**|
|---|---|---|---|---|---|---|---|---|---|
|**B9**<br>**Compatible**<br>**deliverable**<br>**capacity (C)**|**Implemented (layered model, not validated)**|**YES**|Control<br>Ph 3 (cap.model)|RULE-<br>BASED|YES / PARTIAL|**Now**|Layered (default, 2026-12-09): nameplate N = w·P·24; operational O = w·a·H·c·p; practical Q = w·a·24·c·p·min(H/24, ρ*(c)/k) (Erlang C, busy-hour peak k); estimated throughput N·u_obs; bands vs O and Q. w = existence × public; a once. Previous P·H·u·a·c selectable. BESCOM FY24 car test: previous C = 0.61× metered energy (contradicts observation); practical Q = 6.9×|Queue / session data to test the service standard and peak; per-connector power|outputs/capacity/capacity_model_study.json; reports/CAPACITY_MODEL_REPORT.md<br>Synthetic: Tests only|
|**B10**<br>**Utilisation (u)**|**Partial (observed = diagnostic; practical = derived from assumptions)**|**MAYBE**|Control<br>Ph 3 (cap.service, cap.viability)|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|Observed 2.0% of BEE-rated kW over 24 h (BESCOM FY24 LT, 9.04 MU; 9.7% with HT incl. depots) is a diagnostic only (throughput T). Practical occupancy = Erlang-C ρ* at a busy-hour wait standard 0.2 / 0.3 / 0.5 (assumption) ÷ S38 peak factor (car 1.24, LEV 1.64). Viability 8–10% (cited). Previous model: 0.02 / 0.05 / 0.10 (cap.utilisation)|Station / connector session data (OCPI sessions, CDRs) from CPOs or BESCOM|S47 KERC Tariff Order 2025 (BESCOM FY24); S48<br>Synthetic: No: range|
|**B11**<br>**Availability /**<br>**uptime (a)**|**Partial (Karnataka reported range)**|**MAYBE**|Diagnostic<br>Ph 3|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|0.5355 / 0.8137 / 0.8496: BESCOM app 166/310 (14 Jan 2025); pooled; OMC 2,039/2,400 (1 Mar 2026). Was 0.55 / 0.75 / 0.95|Point-in-time station status, not uptime; needs OCPI EVSE status or OCPP logs over an observation period|S48; S49; S50<br>Synthetic: No|
|**B12**<br>**Operating hours**<br>**(H)**|**Partial**|**NO**|Internal<br>Ph 3|RULE-<br>BASED|NO / NO|**Defer**|12 / 18 / 24 (assumption). Investigated: BEE and OCM carry no hours; 1 of 67 OSM stations has opening_hours (24/7). Layered model: sets operational capacity and caps practical occupancy at H/24 (binds only at large multi-gun sites)|CPO opening hours (OCPI locations) and uptime logs|S48<br>Synthetic: No: range|
|**B13**<br>**Heavy-duty**<br>**capacity**|**Partial**|**MAYBE**|Read-only<br>Ph 4|RULE-<br>BASED|YES / —|**Now**|Screen: BEE rating ≥ 240 (unitless)|No change|—<br>Synthetic: No|
|**B14**<br>**Queues, failed**<br>**sessions, dwell**<br>**time**|**Missing**|**MAYBE**|Deferred<br>Ph 3|RULE-<br>BASED|NO /<br>COND.|**Field**|None|CPO logs|—<br>Synthetic: No|
|**C. Geography and acce**|**ssibility**|||||||||
|**C1**<br>**Road-network**<br>**distance and travel**<br>**time**|**Partial**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|Gaps: straight line × 1.3 detour; network.py<br>speeds 80/60/45/35/25 km/h. The planner<br>does not use the graph|Network distances in planner coverage.<br>Validate the detour against graph distances|S23 OSM major roads; no traffic data<br>Synthetic: No|
|**C2**<br>**Access thresholds**|**Implemented**|**YES**|Control<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|5 / 10 / 20 km; 15 / 30 / 60 min|Officer dropdown|—<br>Synthetic: No|
|**C3**<br>**Settlement /**<br>**population**<br>**weighting**|**Partial**|**MAYBE**|Internal<br>Ph 3|RULE-<br>BASED|PARTIAL /<br>YES|**Fetch**|S37 WorldPop 2025 allocated to settlements (default: census-scaled; raw and place-type weights selectable as `demand.weighting`);<br>place weights city 10 … hamlet 0.5 kept as baseline|WorldPop 100 m file (pending download); Census 2011 village join not needed|Census is fetchable; 2011 vintage<br>Synthetic: No|
|**C4**<br>**Highway spacing**<br>**20 km, both sides**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|S33 cl. 11(1)(b). Values outside the<br>sensitivity list raise KeyError (gaps.py:280-<br>299, from code reading)|Fix the lookup; norm stays locked; 25 km<br>(2022) is a read-only comparison|—<br>Synthetic: No|
|**C5**<br>**Urban 1 km grid**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|Urban proxy: ≥ 5 amenities per cell + 3 km<br>anchor radius|Notified urban-area boundaries|Boundaries CONDITIONAL<br>Synthetic: No|
|**C6**<br>**Heavy-duty 100**<br>**km, both sides**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|S33 cl. 11(1)(c)|No change|—<br>Synthetic: No|
|**C7**<br>**Karnataka intercity**<br>**~50 km**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|50 km (cited_unverified: KA Clean Mobility<br>Policy 2025-30)|Verify against the gazette text|—<br>Synthetic: No|
|**C8**<br>**Resilience /**<br>**redundancy**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|Single-site towns within 10 km; redundancy<br>budget share 0.2|No change|—<br>Synthetic: No|
|**C9**<br>**Policy compliance**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|Corridor compliance severity: high < 0.3,<br>medium < 0.6|No change|—<br>Synthetic: No|
|**C10**<br>**Reliability gap**|**Missing**|**YES**|Deferred<br>Ph 3|RULE-<br>BASED|NO /<br>COND.|**Field**|None (no status data)|Needs B5 / B11|—<br>Synthetic: No|
|**D. Adequacy and predi**|**ction**|||||||||
|**D1**<br>**Demand / capacity**<br>**gap**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|D / C per unit × family; 29 units|Show as a range, not a point|Pairs registering-office demand with located<br>capacity (labelled estimate)<br>Synthetic: No|
|**D2**<br>**Region states (8)**|**Implemented (sensitivity tested)**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|pressure quantile 0.5; capacity ratio 1.0; rising ratio 1.0; min 300 registrations; min 1 charger (provisional design choices) + borderline flag (within 10% of the pressure cut or 0.05 of the rising ratio; state unchanged)|S66: quantile 0.25/0.75 flips 7 units per family; rising 1.2 flips all 29 (forecast growth 10-20%); minimums do not bind at 300 / 1 charger; trend on last-6×2 flips 9; jackknife at most 1 flip|Not an official standard<br>Synthetic: No|



|**ID**<br>**Parameter**|**Status**|**Officer**|**Role /**<br>**phase**|**Method**|**Now /**<br>**fetch**|**Priority**|**Current formula or value**|**Proposed formula and validation**|**Source, limits, synthetic**|
|---|---|---|---|---|---|---|---|---|---|
|**D3**<br>**Shortage date**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|First month D > C|Mark unvalidated beyond h = 12|—<br>Synthetic: No|
|**D4**<br>**Decision date**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|Shortage − lead time (12 / 24 / 36 months, programme evidence; previous 6 / 12 / 18 selectable)|At 24 months 10 unit-family decision dates have passed (2 at 12)|S65 / S66<br>Synthetic: No|
|**D5**<br>**Future charger**<br>**requirement (n)**|**Implemented**|**YES**|Read-only<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|n = max(norm count,⌈R / C_new⌉); new kW<br>hard-coded 60 / 12 (requirements.py:56,<br>172). 2027-12 range 1,411–92,192|Read C_new from config<br>(planner.site_configuration); add a<br>regression test that the baseline stays<br>unchanged|Beyond h = 12 = scenario_unvalidated<br>Synthetic: No|
|**D6**<br>**Low / central /**<br>**high scenarios**|**Implemented**|**YES**|Control<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|Corner scenarios precomputed|Overlay-driven, with a baseline diff|—<br>Synthetic: No|
|**D7**<br>**Forecast**<br>**uncertainty display**|**Partial**|**YES**|Diagnostic<br>Ph 3|RULE-<br>BASED|YES / —|**Now**|scenario_unvalidated tag beyond h = 12|Show A8 coverage next to every interval|—<br>Synthetic: No|
|**E. Site selection and op**|**timisation**|||||||||
|**E1**<br>**Candidate sites**|**Implemented**|**YES**|Read-only<br>Ph 4|RULE-<br>BASED|YES / —|**Now**|S23 fuel, parking and 7 amenity types;<br>excluded within 100 m of an existing site|Map interaction: lock / exclude a candidate|OSM completeness<br>Synthetic: No|
|**E2**<br>**Land and amenity**<br>**suitability**|**Partial**|**MAYBE**|Internal<br>Ph 4|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|Amenity type only|Land records / ULB confirmation|—<br>Synthetic: No|
|**E3**<br>**Grid / substation**<br>**proximity**|**Partial**|**YES**|Read-only<br>Ph 4|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|Bands 2 / 10 km to the nearest OSM<br>substation; capacity unknown|ESCOM feeder / DT capacity|ESCOM data CONDITIONAL<br>Synthetic: No|
|**E4**<br>**Network-based**<br>**coverage**|**Partial**|**NO**|Internal<br>Ph 4|RULE-<br>BASED|YES / —|**Now**|Radius-based: settlement 10 km, corridor<br>half-spacing|Use C1 graph distances|—<br>Synthetic: No|
|**E5**<br>**Budget**|**Implemented**|**YES**|Control<br>Ph 4|RULE-<br>BASED|YES / —|**Now**|₹5,000 lakh base; 8-point curve. Base result<br>383 sites at ₹4,997 lakh|Number input; immediate replan|Illustrative, not a requested budget<br>Synthetic: No|
|**E6**<br>**Efficiency / equity**<br>**weights**|**Partial**|**YES**|Control<br>Ph 4|RULE-<br>BASED|YES / —|**Now**|Family weights 1 / 1 / 1 in the sensitivity<br>grid; median Jaccard 0.804|Presets + optional per-district floor (equity<br>constraint)|—<br>Synthetic: No|
|**E7**<br>**PM E-DRIVE**<br>**Category A share**<br>**cap**|**Implemented**|**MAYBE**|Internal<br>Ph 4|RULE-<br>BASED|YES / —|**Now**|0.2 (S34 FAQ Q1(a))|No change|—<br>Synthetic: No|
|**E8**<br>**Planner optimality**<br>**and robustness**|**Implemented**|**NO**|Diagnostic<br>Ph 4|RULE-<br>BASED|YES / —|**Now**|Lazy greedy, ½(1−1/e) bound; 5 baselines;<br>spatial holdout ratio 1.2587 (CI 1.19–1.33)<br>vs 1.5: FAIL|Re-test after E4; keep the pre-registered<br>test|—<br>Synthetic: Stress tests|
|**F. Financial and policy**||||||||||
|**F1**<br>**Charger**<br>**equipment (EVSE)**<br>**cost**|**Implemented**|**MAYBE**|Internal<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|BEE benchmark Oct 2025 (₹ lakh incl. GST):<br>12 kW 1.6; 60 kW 3.4; 120 kW 5.0; 240 kW<br>8.0; 360 kW 12.5|Use actual quotes where held; subsidy on<br>min(benchmark, actual)|—<br>Synthetic: No|
|**F2**<br>**Grid connection**<br>**(upstream) cost**|**Implemented**|**MAYBE**|Internal<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|Placeholder ₹6.04 / 14.8 / 19.0 / 24.0 lakh<br>by band (Aug 2022)|ESCOM estimates per site|Old benchmark<br>Synthetic: No|
|**F3**<br>**GST on EVSE**|**Implemented**|**NO**|Internal<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|5% (high 18%)|No change|—<br>Synthetic: No|
|**F4**<br>**PM E-DRIVE**<br>**category**<br>**(A/B/C/D)**|**Implemented**|**YES**|Read-only<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|Rules from brands, operators and<br>amenities (S34 Table 2)|Officer can override with a reason|—<br>Synthetic: No|
|**F5**<br>**Subsidy share**|**Implemented**|**YES**|Read-only<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|A 100/100%; B 80% upstream / 70% EVSE;<br>C, D 80% / 0%|No change|—<br>Synthetic: No|



|**ID**|**Parameter**|**Status**|**Officer**|**Role /**<br>**phase**|**Method**|**Now /**<br>**fetch**|**Priority**|**Current formula or value**|**Proposed formula and validation**|**Source, limits, synthetic**|
|---|---|---|---|---|---|---|---|---|---|---|
|**F6**|**Government vs**<br>**operator**<br>**contribution**|**Implemented**|**YES**|Read-only<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|Derived from F1–F5|No change|—<br>Synthetic: No|
|**F7**|**Other public**<br>**funding**|**Implemented**|**YES**|Control<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|₹0 lakh (planner input)|Number input|—<br>Synthetic: No|
|**F8**|**Lifecycle O&M**<br>**costs**|**Partial (tariff only)**|**MAYBE**|Deferred<br>Ph 5|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|Financial calculator: electricity Rs 4.50/kWh and fixed Rs 70/kW/month (KERC LT-6(c)/HT EV schedule FY2025-28; previous Rs 8-10/kWh, no fixed charge). Maintenance, software, lease, insurance, replacement, discount rate still illustrative|Tendered AMC/warranty and lease rates (eproc, GeM, CPO reports)|S47 KERC Tariff Order 2025<br>Synthetic: Demo only|
|**F9**|**Policy deadlines**<br>**(connection timelines)**|**Implemented (legal text checked)**|**YES**|Read-only<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|Karnataka in force: KERC SoP 2022, 7/15/30 clear working days (metro/other municipal/rural, existing network); extension LT 45, 11 kV 60, 33 kV 90, EHT 180; substation per DPR. Central maximum (G.S.R. 125(E), 2024): 3/7/15 days, 90 extension; hilly 30 not applicable to Karnataka. Drafts (KERC ESR 2026, MoP 2026) recorded separately|Conflict: KERC 2022 exceeds the 2024 central maximum; no KERC amendment found|S62; S65_connection_deadlines.csv<br>Synthetic: No|
|**F1**|**0**<br>**Field verification**<br>**cost and share**|**Implemented**|**MAYBE**|Internal<br>Ph 5|RULE-<br>BASED|YES / —|**Now**|₹0.1 lakh/site (0.05–0.25); 2% of budget|No change|Unsourced<br>Synthetic: No|
|**G.**|**Delivery and implem**|**entation**|||||||||
|**G**|**1**<br>**Lead times (sanction to operational)**|**Partial (programme evidence)**|**YES**|Control<br>Ph 5|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|12 / 24 / 36 months (low = MHI plan for FAME-II OMC tranche; high: 28.8% of FAME-II sanctioned stations not operational 35 months after the Mar 2023 sanction; base a provisional choice). Grid stage bounded by statutory maxima. Previous 6 / 12 / 18 selectable|Stage medians from project-level records (none found)|S64, S49, S34, S62<br>Synthetic: No|
|**G**|**2**<br>**Sanction, tender**<br>**and grid**<br>**milestones**|**Partial (programme level)**|**YES**|Read-only<br>Ph 5|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|14-stage tracker (proposed … operational, delayed/cancelled) for 3 programmes: FAME-II OMC 2/14 stages documented, PM E-DRIVE Karnataka 4/14, Budget 2026-27 para 325 1/14; missing stages shown, never inferred (decision_support delivery_tracker.programme_milestones)|Project-level rows from eproc, ESCOM and CPO records|S65_programme_milestones.csv<br>Synthetic: No|
|**G**|**3**<br>**Commissioning**<br>**and operational**<br>**status**|**Missing**|**YES**|Deferred<br>Ph 5|RULE-<br>BASED|NO /<br>COND.|**Field**|None|From G2 + B5|—<br>Synthetic: No|
|**G**|**4**<br>**Delivery tracking**|**Partial (programme level)**|**YES**|Deferred<br>Ph 5|RULE-<br>BASED|PARTIAL /<br>COND.|**Field**|Programme milestones as G2; no project identifier links portals|Ingest real tracker rows only|S65<br>Synthetic: No|
|**G**|**5**<br>**Delays and revised**<br>**shortage /**<br>**decision dates**|**Missing**|**YES**|Deferred<br>Ph 5|RULE-<br>BASED|NO /<br>COND.|**Field**|None|Decision date = shortage − remaining lead<br>time|—<br>Synthetic: No|
|**H**|**. Dynamic scenario an**|**d learning inf**|**rastruct**|**ure**|||||||
|**H**|**1**<br>**Scenario controls**<br>**and overlays**|**Missing**|**YES**|Control<br>Ph all|RULE-<br>BASED|YES / —|**Now**|Only by editing the config + full rerun (no -<br>-config flag)|Overlay JSON merged over the base config;<br>hashed; validated bounds|—<br>Synthetic: No|
|**H**|**2**<br>**Baseline**<br>**comparison (diff)**|**Missing**|**YES**|Read-only<br>Ph all|RULE-<br>BASED|YES / —|**Now**|None|Per-output diff of numbers and map<br>features|—<br>Synthetic: No|
|**H**|**3**<br>**Dependency-**<br>**aware**<br>**recalculation and**<br>**caching**|**Missing**|**NO**|Internal<br>Ph all|RULE-<br>BASED|YES / —|**Now**|Full rerun 191 s (gaps 60 s, planner 60 s,<br>backtest 49 s)|Stage cache keyed by input + parameter<br>hashes|—<br>Synthetic: No|
|**H**|**4**<br>**Saved scenarios**<br>**and version**<br>**history**|**Missing**|**YES**|Control<br>Ph all|RULE-<br>BASED|YES / —|**Now**|--force overwrites outputs|Scenario store under<br>outputs/scenarios/<hash>/|—<br>Synthetic: No|
|**H**|**5**<br>**Prediction archive**|**Implemented**|**NO**|Diagnostic<br>Ph all|RULE-<br>BASED|YES / —|**Now**|outputs/archive/prediction_archive.json: every committed demand_forecast/requirements snapshot (git) + working tree, with config and input hashes, horizon, statewide and unit predictions, region-state counts, lead time|Archive after each published run|prediction_archive.py<br>Synthetic: No|
|**H**|**6**<br>**Prediction vs**<br>**actual errors**|**Partial (not yet measurable)**|**YES**|Diagnostic<br>Ph 2|RULE-<br>BASED|YES / —|**Now**|Archive computes MAPE of earlier P50 against later observed months; all snapshots observe to 2026-09, so no error yet|First measurable when a 2026-10+ month is ingested|—<br>Synthetic: No|



|**ID**|**Parameter**|**Status**|**Officer**|**Role /**<br>**phase**|**Method**|**Now /**<br>**fetch**|**Priority**|**Current formula or value**|**Proposed formula and validation**|**Source, limits, synthetic**|
|---|---|---|---|---|---|---|---|---|---|---|
|**H7**|**Drift detection**|**Partial**|**NO**|Diagnostic<br>Ph 2|RULE-<br>BASED|YES / —|**Now**|Input-hash drift, config/model change, revised observed months, unit-share drift; utilisation and reliability drift unavailable (no time series)|Rolling error vs backtest band once H6 measures|prediction_archive.py<br>Synthetic: No|
|**H8**|**Recalibration**|**Missing**|**NO**|Diagnostic<br>Ph 2|HYBRID|YES / —|**Defer**|None|Conformal interval update (A8)|—<br>Synthetic: No|
|**H9**|**Champion /**<br>**challenger**<br>**governance**|**Missing**|**NO**|Diagnostic<br>Ph 2|HYBRID|YES / —|**Defer**|None|Promote only on MASE gain + DM test;<br>keep the champion as fallback|—<br>Synthetic: No|



## **2. Implemented vs deferred (by** **<u>priority)</u>** 

- **Priority Count Parameters** Now 52 A1 BEV registrations (RTO × class × month); A4 Segment / vehicle-class mix; A6 Registration forecast (growth / adoption); A7 Adoption multiplier (scenario); A8 Forecast prediction intervals; A13 Public energy demand (D); A16 Latent demand; A18 Policy breaks (e.g. PM E-DRIVE Oct 2024); A19 RTO → district spatial allocation; B1 Charger inventory and source reconciliation; B2 Charger identity matching; B3 Evidence-confidence scores (existence, public, freshness, working, location); B6 Connector compatibility c(i,s); B7 Charger power (kW); B9 Compatible deliverable capacity (C); B13 Heavy-duty capacity; C1 Road-network distance and travel time; C2 Access thresholds; C4 Highway spacing 20 km, both sides; C5 Urban 1 km grid; C6 Heavy-duty 100 km, both sides; C7 Karnataka intercity ~50 km; C8 Resilience / redundancy; C9 Policy compliance; D1 Demand / capacity gap; D2 Region states (8); D3 Shortage date; D4 Decision date; D5 Future charger requirement (n); D6 Low / central / high scenarios; D7 Forecast uncertainty display; E1 Candidate sites; E4 Network-based coverage; E5 Budget; E6 Efficiency / equity weights; E7 PM E-DRIVE Category A share cap; E8 Planner optimality and robustness; F1 Charger equipment (EVSE) cost; F2 Grid connection (upstream) cost; F3 GST on EVSE; F4 PM E-DRIVE category (A/B/C/D); F5 Subsidy share; F6 Government vs operator contribution; F7 Other public funding; F9 Policy deadlines (FY2030 grid; connection 3/7/15/30/90 days); F10 Field verification cost and share; H1 Scenario controls and overlays; H2 Baseline comparison (diff); H3 Dependency-aware recalculation and caching; H4 Saved scenarios and version history; H5 Prediction archive; H6 Prediction vs actual errors 

- Fetch 5 A2 EV share of all registrations; A3 Active fleet and survival / scrappage; A5 Owner type, transport category, maker mix; A10 Energy per km (e, kWh/km); C3 Settlement / population weighting Field 19 A9 Daily km per segment (d); A11 Public charging share (p); A12 Home charging blocked (Δ); A14 Realised demand (delivered kWh); A15 Attempted demand (failed starts, queues); B4 Public / private / captive access; B5 Commissioned / energised / working status; B8 Shared power cabinets; B10 Utilisation (u); B11 Availability / uptime (a); B14 Queues, failed sessions, dwell time; C10 Reliability gap; E2 Land and amenity suitability; E3 Grid / substation proximity; G1 Lead times (land, approval, tender, grid); G2 Sanction, tender and grid milestones; G3 Commissioning and operational status; G4 Delivery tracking; G5 Delays and revised shortage / decision dates 

- Defer 6 A17 Demand drivers (procurement, development, tourism, employment); B12 Operating hours (H); F8 Lifecycle O&M costs; H7 Drift detection; H8 Recalibration; H9 Champion / challenger governance 

## **3. Formula and modelling decisions** 

|**Area**|**Verdict**|**Why**|**What would change it**|
|---|---|---|---|
|Registration forecast|HYBRID (statistical)|Ensemble of classical models with backtested selection beats seasonal naive (WAPE 14.2%<br>vs 23.8%)|A challenger beating MASE 0.635 on the same origins with a significant<br>DM test|
|EV share by segment|HYBRID (candidate)|S36 all-fuel exports give a real target for 43/68 offices; logistic share × all-fuel trend|Complete office coverage; out-of-sample gain over ENS|
|Energy demand D and capacity C|RULE-BASED|Design doc eq. 1–2; inputs are assumptions with no labels to learn from|Survey, telematics or CPO kWh data|
|Requirements, shortage, decision<br>dates|RULE-BASED|Policy norms (S33) and arithmetic; must stay auditable|None: these remain rules|
|Region states and gap severity|RULE-BASED|Design doc Table 4 thresholds; no labelled outcomes|Observed shortage outcomes over several cycles|
|Charger confidence|HYBRID (later)|Heuristic today; calibration needs the 180 Test C hand labels|Labels collected → logistic calibration, Brier score|
|Utilisation / uptime|RULE-BASED range (ML<br>deferred)|No telemetry held; ML would train on nothing|OCPI / CPO feed with ≥ 12 months of sessions|
|Site selection|RULE-BASED optimisation|Budgeted max-coverage with a provable bound; holdout test fails, so no ML ranking|Validated network coverage and real siting outcomes|
|Costs and subsidy|RULE-BASED|S34 tables and BEE benchmarks|New notified benchmarks|
|Lead times|RULE-BASED → statistical|One assumed number today|Median and spread from real delivery tracker rows|



ML is not justified anywhere today except as a future challenger (EV share, confidence calibration, utilisation) once real labels exist. No production model is trained on synthetic data. 

## **4. Data availability and acquisition** 

|**Source (owner)**|**Fields needed**|**Grain**|**Label**|**Access / refresh**|**Observed or proxy**|
|---|---|---|---|---|---|
|VAHAN S35/S29 (MoRTH)|BEV registrations by RTO, class, month|RTO × month|AVAILABLE|Manual dashboard export, monthly|Observed|
|VAHAN all-fuel S36 (MoRTH)|All-fuel registrations|43 of 68 offices|AVAILABLE (partial)|Fetch the remaining offices manually|Observed|
|Parivahan active fleet (MoRTH)|Vehicles on road by class|RTO|CONDITIONAL|CAPTCHA, manual|Observed|
|VAHAN owner / transport / maker|Owner type, category, maker|RTO × month|CONDITIONAL|Manual dashboard pulls|Observed|
|BEE PCS list S16/S18/S19 (BEE)|Site, coordinates, connectors, rating|Charger row|AVAILABLE (snapshot)|Re-download; ratings unitless|Listed, not operational|
|Open Charge Map S13|Site, connectors, status|Site|FETCHABLE|API; raw file absent locally|Crowd-sourced|



|**Source (owner)**|**Fields needed**|**Grain**|**Label**|**Access / refresh**|**Observed or proxy**|
|---|---|---|---|---|---|
|OSM S23 (Geofabrik)|Roads, places, amenities, substations|Feature|AVAILABLE|Re-download; ODbL|Mapped, uneven completeness|
|RTO → district crosswalk|RTO to unit|67 RTOs → 29 units|AVAILABLE|configs/ka_rto_district_crosswalk.csv|Official / combined|
|Census 2011 village population|Population by settlement|Village|FETCHABLE|Census download|Observed (2011)|
|Notified urban areas|Boundaries|ULB|CONDITIONAL|State / ULB request|Official|
|ESCOM feeder / DT capacity|Spare kVA, energisation|Feeder / site|CONDITIONAL|Agency request (5 ESCOMs)|Observed|
|CPO sessions / OCPI status|kWh, sessions, uptime, failures|Site × day|CONDITIONAL|Operator MoU|Observed|
|CEA ESCOM data|Charging energy by ESCOM|ESCOM × month|UNAVAILABLE|Not obtained|—|
|PM E-DRIVE sanctions / tenders|Sanctioned sites, milestones|Site|CONDITIONAL|MHI / state nodal agency|Official|
|Travel and charging survey|km/day, public share|Household / vehicle|UNAVAILABLE|Would have to be commissioned|Observed|



## **5. Synthetic-data decisions** 

|**Use**|**Allowed?**|**Specification**|
|---|---|---|
|Unit and propagation tests|YES|Fixture tables in tests/; every row tagged synthetic=true; seed 20261204; tiny volumes (≤ 50 rows); checks units, bounds, missing ≠ 0|
|Planner / cache stress tests|YES|Generated candidates (≤ 20,000) inside the Karnataka bbox; uniform + clustered; seed fixed; used only for runtime and determinism|
|Delivery tracker schema demo (G2, G4)|YES (demo only)|site_id, milestone {sanction, tender, land, grid, commissioned}, planned_date, actual_date, source, synthetic=true; ~50 rows; never shown as progress|
|Forecast accuracy, interval coverage|NO|Real backtest only|
|Utilisation, uptime, delivered energy, queues|NO|Scenario ranges until a CPO feed exists|
|Confidence calibration labels|NO|180 hand-labelled Test C records|
|Survey parameters (d, p, home charging)|NO|Ranges + sensitivity; commission a survey|



## **6. Five-phase officer control mapping** 

**Workflow note.** No five-phase officer workflow exists on the Miro board or in the repo. The board has the Design doc _eight_ -phase flow (Phase 1 Collect & validate data → Phase 2 Reconcile chargers → Phase 3 Segment demand → Phase 4 Find gaps → Phase 5 Project future needs → Phases 6–8). The five officer phases below group those eight without changing them. Confirm or replace this grouping. 

|**Officer**|**phase**||**Ro**|**und 1 phases**|**Purpose**||||
|---|---|---|---|---|---|---|---|---|
|1 · Evid|ence||1–|2|Check data coverage and the cha|rger registry|||
|2 · Dem|and||3 (|+ forecast)|Segment demand and adoption|scenario|||
|3 · Gap|s and future need||4–|5|Gaps, region states, requirement|s, shortage and decision dates|||
|4 · Site|s||6||Candidate sites and budgeted po|rtfolio|||
|5 · Cos|t, funding and delivery||7–|8|Cost split, subsidy, lead times, de|livery tracking|||
|**Phase**|**Control**|**Type**|**Default**|**Range / unit**|**Recalculates**|**Map impact**|**Speed today → target**|**Invalidates**|
|1|Charger confidence filter<br>(min grade)|Dropdown|Central<br>scenario|A / A+B / all|C, D/C ratio, states,<br>requirements|Charger points, unit<br>choropleth|Rerun 191 s → cached<br>(supply onward)|supply, requirements, planner,<br>decision|
|2|Adoption scenario (A7)|Dropdown or<br>slider|1.0|0.8–1.2 ×|D, n, states, shortage,<br>decision dates|Unit choropleth: state and<br>shortage year|Scenario rows only → full<br>propagation|requirements, decision (planner if<br>demand-weighted)|
|2|Planning horizon|Dropdown|2027-12|2027-12 / 2030-12|Requirement rows|Choropleth; 2030 marked<br>unvalidated|Precomputed|requirements view only|
|3|Demand assumptions<br>preset (A9–A12)|Dropdown|Central|Low / central / high|D, gaps, n|Choropleth|Precomputed corners →<br>Monte Carlo|requirements, decision|
|3|Capacity assumptions<br>preset (B9–B12)|Dropdown|Central|Low / central / high|C, gaps, n|Choropleth|Precomputed corners|requirements, decision|
|3|Access threshold (C2)|Dropdown|10 km|5 / 10 / 20 km; 15 / 30 / 60 min|Access gap|Access-gap layer|Precomputed|gaps view only|
|3|Lead time (G1)|Number|12|6–18 months|Decision dates|Unit labels|Rerun → instant (arithmetic)|decision|
|3|2022 norm comparison (C4)|Toggle (read-<br>only)|Off|20 km vs 25 km|Corridor compliance|Corridor layer|Precomputed sensitivity|none (view)|
|4|Budget (E5)|Number|₹5,000 lakh|Curve values or free number|Portfolio, cost, subsidy|Selected sites|Rerun → cached planner<br>(~60 s)|planner, costing, decision|
|4|Efficiency / equity preset<br>(E6)|Dropdown|Balanced|Balanced / corridor / urban /<br>settlement; district floor|Portfolio|Selected sites|Sensitivity grid → cached<br>planner|planner, costing, decision|
|4|Lock / exclude candidate<br>(E1)|Map click|None|Per site|Portfolio|Site marker|Not possible → overlay +<br>planner rerun|planner, costing, decision|
|5|Other public funding (F7)|Number|₹0 lakh|≥ 0|Government vs operator<br>split|None (no defensible spatial<br>effect)|Rerun → instant|costing|
|5|Redundancy and<br>verification shares|Number|0.20 / 0.02|0–0.3|Budget split|Redundancy sites|Rerun → cached planner|planner, decision|



All phases can be revisited; editing an earlier phase invalidates the stages listed and the diff vs baseline is recomputed. Everything else in the register stays internal, read-only or diagnostic. "Instant" means on-demand recalculation of cached stages, not live telemetry. 

## **7. Parameter → calculation → map dependencies** 

|**Parameter group**|**Engine stage (module)**|**Outputs**|**Map layers**|
|---|---|---|---|
|A1, A4, A6–A8, A18|2 forecast (forecast.py)|demand_forecast.json|Statewide chart (no map)|
|B1–B7, B13|1 supply (supply.py)|supply registry, grades|Charger points|



|**Parameter group**|**Engine stage (module)**|**Outputs**|**Map layers**|
|---|---|---|---|
|C1–C9|3 gaps (gaps.py)|gap_layers.json|Access, corridor, urban grid, heavy-duty, resilience|
|A3, A9–A13, A19, B9–B12, D1–D7|4 requirements (requirements.py)|requirements.json|Unit choropleth: state, gap, shortage|
|F1–F7|5 costing (costing.py)|pmedrive_costing.json|None|
|E1–E7, C8|6 planner (planner.py)|portfolio.json|Selected sites, coverage|
|A6, E8|7 backtest (backtest.py)|planner_backtest.json|None (diagnostic)|
|D4, F9, F10, G1–G5|9 decision (decision.py)|decision outputs|Proposal markers|
|H1–H9|pipeline.py, common.py (new layer)|scenario store, diffs, archive|Diff overlay|



## **8. Unresolved conflicts** 

|**Conflict**||**Sources**|||**Status**|
|---|---|---|---|---|---|
|Forecast|input S26 vs S35|Miro Planevo panel and spec say|S26; code uses S35||Unresolved: update Miro / spec|
|Statewid|e-only vs district adequacy|Miro E3 / spec say statewide only|; code computes 29 units||Unresolved: owner decision|
|Recovery|status|CLAUDE.md says S29–S36 and cr|osswalk unrecovered; engine uses them||CLAUDE.md is stale|
|"Reruns a|ffected steps, reports what moved"|Miro and config text; code rerun|s everything and keeps no diff||Not implemented (H2, H3)|
|Five-pha|se workflow|Prompt refers to it; board has eig|ht phases||Grouping proposed above|
|**. Blo**<br>**#**|**ckers and next implementationpriorit**<br>**Next step (in order)**|**y**|**Parameters**|**Done when**||
|1|Read new-charger kW from config; fix the spacing KeyError||D5, C4|Baseline outputs byte-identical; ne|w tests pass|
|2|Propagate the adoption multiplier to states, dates, planner||A7, D2–D4|+20% moves every downstream ro|w in a test|
|3|Scenario overlay + baseline diff + saved scenarios||H1, H2, H4|Overlay run reproducible by hash; d|iff lists moved numbers and map features|
|4|Stage caching keyed by hashes||H3|Budget change reruns planner onw|ard only|
|5|Conformal interval recalibration||A8|Rolling-origin coverage 75–85%||
|6|Fetch S36 remaining offices, Census population||A2, C3|Adapters with provenance; EV-shar|e challenger tested|
|Blocked|Operator / agency data: status, utilisation, sessions, ESCOM c|apacity, delivery milestones|A14, A15, B5, B10, B11, E3, G1–G5|Agreements signed; real feeds inge|sted|



## **9. Blockers and next implementation priority** 

Measured accuracy exists only for the statewide registration forecast (WAPE 14.2%) and the planner holdout (fails). Interval coverage fails (64.3% vs 80%). Everything else is unvalidated or scenario-only. 


## Addendum: model repair, 10 December 2026

Changed or added engine parameters (previous values stay selectable). Evidence: `reports/MODEL_REPAIR_REPORT_2026-12-10.md`.

| ID | Parameter | New value (config) | Previous | Basis |
|---|---|---|---|---|
| A8 / H8 | Forecast interval method | `forecast.interval.method = pooled_sqrt_h`, window 24 months, calibration history from 2019-01 (S46) | `empirical_by_horizon` | validated choice: selection period 2019–2024; test F 64.3% → 67.5% (target 80% not met) |
| A8 | Forecast P50 | `forecast.interval.p50 = model_point` | point × exp(per-horizon median error) | nested tests: adjustment less accurate in 10 of 11 series |
| A8 | Segment reconciliation | `forecast.reconciliation = wls_structural` | `none` | segment/statewide P50 gap 3.9% / 14.4% → 0% |
| D2 | Region-state trend | `region_states.trend_method = local_significant` (z = 1.96) | `statewide_inherited` | trend ratios 1.17 everywhere → 0.81–1.70 |
| E6 | Planner efficiency objective | `planner.coverage.settlement_objective = access_gain` | `binary_radius` | holdout ratio 1.30 → 1.47 (target 1.50 not met) |
| C (supply) | Duplicate matching | `supply.match_rule = attribute_aware` (same-operator radius 100 m) | `distance_only` | desk-label F1 0.753 → 0.940 |
| Browser | `demand.interval`, `states.trendMethod`, `plan.objective` | engine defaults as above | previous options kept | parity 90/90 |

## Addendum: model repair round 2, 10 December 2026

| ID | Parameter | New value (config) | Previous | Basis |
|---|---|---|---|---|
| A8 / H8 | Forecast interval method | `forecast.interval.method = online_meta` (`forecast.interval.meta`) | `pooled_sqrt_h` | final-set interval score 1.000 → 0.731, coverage 67.5% both |
| A8 | Bulk registration events | `forecast.bulk_events = compound_poisson` (ADI > 1.32, min 30, ratio 10) | none | "other" 2030 P90 217,840 → 7,640 |
| D2 | Region-state trend | `region_states.trend_method = local_eb` | `local_significant` | test B 0.2445 → 0.2441 (monthly), 0.1323 → 0.1290 (12 months) |
| D2 / B9 | Inventory check | `region_states.thresholds.inventory_check = 1` | 0 | physical bound: demand above 24 h nameplate |
| D6 | Energy requirement aggregation | `energy.requirement_aggregation = unit_sum` | `statewide_net` | Dec 2027: 412 vs 138 |
| Browser | `cap.aggregation`, `states.inventoryCheck` | engine defaults as above | previous options kept | parity 94/94 |

## Addendum: Portion 7 parameters, 13 December 2026

| # | Parameter (browser / Python) | Default | Change | Evidence |
|---|---|---|---|---|
| 49 | `cost.fuelCategory` / `planner.untagged_fuel_category` | C | Python added; assumed B is labelled in basis, details and exports | assumption (OSM tags); parity 6/6 variants |
| 50 | `grid.basis` | osm | options numbered 1-3 | unchanged |
| 54 | `grid.constrained` | none | label confirmed "ESCOM-reported grid-constrained units" | agency input |
| 55 | `plan.budget`, new `plan.budgetEntered` | ₹5,000 lakh (reference), not entered | reference plan labelled; site target or goal not capped by the budget, reports money needed | illustrative, not sanctioned |
| 57-58 | `plan.equity`, `plan.mode` | 0%, efficiency | Simple view planning priority: Efficiency / Balanced (50%) / Equity; slider inactive under Equity | planner_input |
| 62 | `plan.floor` / `planner.unit_floor` | 0 | Python added; per-unit requested vs achieved with reasons | planner constraint; parity 6/6 variants |

## Addendum: Portion 8 parameters, 13 December 2026

| # | Parameter (browser / Python) | Default | Change | Evidence |
|---|---|---|---|---|
| 64 | `plan.kinds` / `planner.premise_types` | the four Design doc types | one taxonomy in the config for both engines; K-GIS split into bus terminals, rail/metro, depots; six commercial host types from S72 (malls, large retail, office/IT parks, large hotels, markets, highway services and dhabas); selection changes the Python and browser candidate pool; legacy `kgis_public` migrated | S72 (OSM S21, ODbL); Category C per S52 section 1; size thresholds, ownership and hosting are assumptions or presumptions; parity 15 variants |
| 65 | `plan.locks` / `planner.locks` | none | Modify Candidate Sites map mode (lock / exclude with a reason, pending list, Save / Cancel); Python preselects locks before the floor and the greedy, drops exclusions, reports locks that are ineligible, of an unselected type or unaffordable | planner_input; parity 4 lock variants |
| 66-70 | as is | | unchanged | |
