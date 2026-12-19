# Demand parameters: from assumptions to acquired evidence (S46)

Date: 2026-12-08. Scope: the six demand parameter groups of the prediction engine:
- `energy.fleet_proxy`
- `energy.km_per_day.*`
- `energy.kwh_per_km.*`
- `energy.public_share.*`
- `p_without_home`
- `segments`

The change covers acquisition, the derived dataset, the Python engine, the browser engine, the interface, the register, tests and browser QA.

## 1. Outcome by parameter

| Parameter | Was | Now (low / base / high) | Basis now | Replaced with real data? |
|---|---|---|---|---|
| Fleet (`energy.fleet_basis`) | cumulative BEV registrations since 2022-01 (assumption) | registered BEV stock: VAHAN registrations 2003 onward. 63,479 before 2022, all attributable to vehicle classes; 55,699 attributable to offices (2012-2021). No retirement | observed (registered, not active) | **Partly.** Registrations before 2022 are now observed. Active stock and retirement are not published by fuel; retirement stays a scenario. |
| Segments (VAHAN class → segment) | Design doc Table 3 mapping | unchanged mapping, now validated against VAHAN vehicle categories (transport / non-transport): all five checks within 0.25% | observed check | **Yes (validated).** Owner type (company vs private car) is still unavailable. |
| Daily km, two-wheeler | 20 / 30 / 40 (unsourced) | 15.7 / 24.8 / 33.8 | surveyed | **Yes**, Bengaluru 2023 survey |
| Daily km, two-wheeler hire | 60 / 90 / 120 (unsourced) | 49.6 / 64.5 / 79.4 | surveyed | **Yes**, Bengaluru commercial e-2W |
| Daily km, private car | 25 / 35 / 50 (unsourced) | 30.9 / 44.4 / 57.9 | surveyed | **Yes**, Bengaluru |
| Daily km, cab | 150 / 200 / 250 ("ICCT", cited) | 79.7 / 95.0 / 110.3 | surveyed | **Yes.** The old 200 km/day is an ICCT planning **assumption** (S42), not a measurement. |
| Daily km, e-auto | 100 / 130 / 160 ("CEEW", cited) | 70.1 / 85.1 / 100.0 | surveyed | **Yes.** CEEW's own Kochi survey says ≈100 km/day (S43). |
| kWh/km, two-wheeler | .025 / .035 / .045 (unsourced) | .0267 / .0330 / .045 | certified | **Yes (certified).** The high bound keeps the old assumption (real-world use is not sourced). |
| kWh/km, two-wheeler hire | .025 / .035 / .045 | .0270 / .0304 / .045 | certified | **Partly:** certified values cover 50% of hire registrations (Bounce, e-Sprinto not in PM E-DRIVE) |
| kWh/km, private car | .12 / .15 / .18 | .1045 / .1045 / .18 | certified (WLTP, OEM average) | **Yes (certified)**, 99% of registrations matched; high bound = old assumption |
| kWh/km, cab | .12 / .15 / .18 | .1024 / .1024 / .18 | certified | **Yes (certified)**, 99% matched |
| kWh/km, e-auto | .06 / .08 / .10 | .060 / .0693 / .10 | certified | **Yes (certified)**, 93% matched |
| Public share, two-wheeler | .02 / .05 / .10 (unsourced) | .354 / .42 / .489 | surveyed (stated main location) | **Yes (stated)**, n = 200 |
| Public share, two-wheeler hire | .2 / .4 / .6 | .252 / .40 / .569 | surveyed | **Yes (stated)**, n ≈ 33 (approximated) |
| Public share, private car | .05 / .10 / .20 | .327 / .414 / .507 | surveyed | **Yes (stated)**, n = 111 |
| Public share, cab | .5 / .7 / .9 | .031 / .09 / .235 | surveyed | **Yes (stated)**, n ≈ 33 (approximated); company hubs are not public |
| Public share, e-auto | .3 / .5 / .7 | .026 / .08 / .222 | surveyed | **Yes (stated)**, n ≈ 33 (approximated); company swapping and charging are not public |
| `p_without_home` | 0.9 (unsourced) | 0.75 / 0.7975 / 0.90 | surveyed | **Yes.** Public share among personal owners whose main charging location is not home. The shift Δ in owners without home charging stays a scenario. |

The previous values remain selectable, so any result can be compared with the old engine:
- Python: `energy.parameter_set = assumption` and `energy.fleet_basis = since_2022`.
- Browser: `demand.paramSet` and `demand.fleetBasis`.

The combination `place_type` + `assumption` + `since_2022` reproduces the engine as committed before this work:
- the requirement and demand figures match `f3e0fad`;
- the planner and the intervention ladder match `c7648ad`.

## 2. Sources acquired (all in `data/raw/`, with a `.manifest.json` holding URL, SHA-256, retrieval time, terms and nature)

| ID | Source | What it gives | Nature | Geography |
|---|---|---|---|---|
| S29 (new batches, 2026-12-07) | VAHAN dashboard (MoRTH / NIC), fetched with `src/evinfra/ingestion/fetch_vahan_dashboard.py`. Four batches: statewide BEV class × month 2003-2021 (19 files); per-office BEV class × month 2012-2021 (680 files in four `_partN` folders); BEV maker × month per class 2022-2026 (35); BEV vehicle category × month 2022-2026 (5) | pre-2022 registered stock; maker mix; transport category | observed registrations | Karnataka, 68 offices |
| S38 | CSTEP (2024), *Bengaluru 2030: EV charging demand and infrastructure*, CSTEP-RR-2024-07 | daily km (DVKT) distributions; main charging location by segment | surveyed. Questionnaire surveys, random sampling, 2023: personal owners 300+, commercial 100+ | Bengaluru |
| S39 | MHI PM E-DRIVE approved models page | certified kWh/100 km, range and battery for 1,559 e-2W, e-3W and e-truck model-variants | certified | India |
| S40 | ICCT Global Automaker Rating 2025 data | manufacturer sales-weighted certified WLTP Wh/km | certified | global, by manufacturer |
| S41 | WRI India e-auto guidebook | cross-check: 100-120 km/day (cited); Mahindra Treo 0.057 kWh/km | cited / modelled | India; Hyderabad annexure |
| S42 | ICCT Working Paper 2019-21 (ride-hailing) | provenance of the old 200 km/day: "assumed" | assumption | India |
| S43 | CEEW, Kochi e-3W study | cross-check: autos ≈100 km/day; 70% with home charging | surveyed | Kochi |
| S44 | CSTEP (2024), four-city EV owner study | out-of-state cross-check | surveyed | Surat, Kolkata, Pune, Coimbatore |
| S45 | CSTEP (2023), *Bengaluru 2030: impact of EVs on vehicular emissions* | cross-check: modelled daily distance and charge per class | modelled | Bengaluru |

**Not acquirable online (blockers):**
- **FAME II e-4W model pages** (`fame2.heavyindustries.gov.in`): the server refused connections on ports 80 and 443 (2026-12-07).
- **Kazam / AEEE residential charging report:** only press coverage was found, no PDF. It was not used.
- **VAHAN deregistrations by fuel:** not offered by the dashboard.
- **VAHAN owner type:** not offered by the dashboard.
- **VAHAN cross-tab views** (X = vehicle class) ignore the fuel filter ("No records found"). Their three batches (`*_class_year_*`) hold headers only. They are marked "not used" in their manifests and kept unchanged.

Specific data-request drafts for these gaps are in `reports/data_requests/DEMAND_DATA_REQUESTS.md`. They go to the Transport Department, the ESCOMs, CPOs, fleet operators, DULT and RERA/BBMP.

## 3. Derived dataset S46 (`python -m evinfra.analysis.build_demand_evidence`)

| File | Content |
|---|---|
| `S46_demand_parameters.csv` | 16 rows: parameter, segment, low / base / high, unit, basis, source (figure and page), method, the previous values and basis, notes. `configs/prediction_engine.json` must equal it (tested). |
| `S46_ka_bev_pre2022_state_class_month.csv` | statewide BEV registrations by class and month, 2003-01 to 2021-12 (63,479) |
| `S46_ka_bev_pre2022_rto_class_year.csv` | office × class × year, 2012-2021 (55,699). The offices sum exactly to the statewide total in every year. |
| `S46_ka_bev_maker_mix.csv` | BEV registrations by class and maker, 2022-01 to 2026-09 |
| `S46_pmedrive_models.csv` | the parsed S39 list, one row per model-variant |
| `S46_vahan_class_segment_map.csv` | VAHAN class → segment, family and planning flag, with 2022-2026 totals; no class unmapped |
| `S46_summary.json` | input hashes, reconciliation, category checks, maker matching, survey metadata, what stays an assumption |

**Methods:**
- **Daily km:** the survey reports binned distributions. The low, base and high values are the mean at the bin lower edges, midpoints and upper edges. The open "more than 75 km" bin is bounded at 150 km.
  - The chart values were transcribed from the PDF text layer.
  - They are checked against the report's own sentences, for example "87% of e-3Ws travelled between 50 and 120 km" (tested).
- **Public share:** the share of respondents whose main charging location is a public station, with a Wilson 95% interval.
  - The n is printed for personal segments (200 and 111).
  - For commercial segments, n is approximated as the reported 100+ split three ways.
- **kWh/km:** the maker-weighted median certified value, with the maker-weighted minimum as the low bound.
  - Cars use the manufacturer's average WLTP value.
  - The high bound is the larger of the certified maximum and the old assumption, because real-world consumption was not acquired.

## 4. Engine integration

| Layer | Change |
|---|---|
| Config | Changes in `configs/prediction_engine.json`:<br>• new `energy.fleet_basis` (default `registered_stock`) and `energy.parameter_set` (default `evidence`);<br>• `energy.previous_assumptions` (the exact pre-S46 values, tested against git `f3e0fad`);<br>• evidence values with basis, source, method and the S46 pointer;<br>• `p_without_home` with a low/high range;<br>• `segments.validation`;<br>• four new S46 inputs. |
| `common.py` | `apply_parameter_set` (used by `load_config`): swaps in the previous assumptions for comparison runs |
| `ingest.py` | loads the S46 pre-2022 tables; they are required under `registered_stock` (no silent fallback) |
| `requirements.py` | `pre2022_stock` and `with_stock` add the observed pre-2022 stock to every fleet figure. This covers statewide observed fleet, horizons, scenario runs, tornado and units (office-attributed). Outputs gain `fleet_basis` and updated labels. |
| `dynamic_bundle.py` | for each segment: `registered_before_2022` and `pre2022_monthly`; for each unit: `pre2022_by_segment`; plus the `demand_evidence` block (parameter table, checks, survey metadata) |
| `engine-core.js` | new Phase 2 controls `demand.paramSet` (A9-A12) and `demand.fleetBasis` (A3). In the fleet node, retirement cohorts now include pre-2022 months, and the factors node picks the parameter set. Browser = Python (parity 75/75). |
| Interface | Validation tab: an S46 section with the evidence vs previous table, the current scenario under all four factor-set × fleet-basis combinations, and the category check. One-at-a-time sensitivity includes both switches, kWh/km low/high and home-charging blocked. |
| Register | `PARAMETER_REGISTER.md` rows A3, A4, A5, A9, A10, A11, A12; `register-coverage.js` notes; `configs/source_register.csv` rows S38-S46 and the S29 batch note |
| Docs | `CLAUDE.md` section; `MODEL_AND_METHODOLOGY.md`, `FINAL_IMPLEMENTATION_AND_VERIFICATION_REPORT.md`, `ARCHITECTURE.md`, `README.md`, `PREDICTION_ENGINE_GAP_CLOSURE_REPORT.md`: marked numbers regenerated, and statements that called the demand factors unsourced corrected |

Registrations, the forecast and the planner are untouched by design. `demand_forecast.json` is identical across all four runs. The planner portfolios are identical (Jaccard 1.0), because the planner weights units by registrations, not by energy.

## 5. Old vs new (`outputs/demand/demand_evidence_comparison.json`)

Statewide public charging demand, base scenario (kWh/day) and additional chargers:

| Run | Sep 2026 car / LEV | Dec 2027 car / LEV | Dec 2030 car / LEV | Car requirement 2027 / 2030 |
|---|---|---|---|---|
| previous (assumption, since 2022) | 225,668 / 203,250 | 287,258 / 387,901 | 485,937 / 1,319,103 | 6,494 / 11,400 |
| fleet only (assumption, registered stock) | 250,359 / 219,869 | 311,949 / 404,520 | 510,629 / 1,335,722 | 7,104 / 12,010 |
| factors only (evidence, since 2022) | 134,278 / 281,942 | 238,964 / 459,351 | 896,733 / 1,120,828 | 5,302 / 21,543 |
| **evidence (new default)** | **146,925 / 303,080** | **251,611 / 480,489** | **909,380 / 1,141,967** | **5,614 / 21,855** |

The norm requirement (1,938 sites) is unchanged. The energy term binds in every run.

**Step-by-step attribution** (observed fleet, Sep 2026, kWh/day car / LEV):

| Step | Car | LEV |
|---|---|---|
| previous | 225,668 | 203,250 |
| + pre-2022 registered stock | 250,359 | 219,869 |
| + surveyed daily km | 148,838 | 153,689 |
| + certified kWh/km | 102,276 | 135,739 |
| + surveyed public share | 146,925 | 303,080 |

**By segment** (Sep 2026, kWh/day, previous → evidence):

| Segment | Previous | Evidence |
|---|---|---|
| cab | 191,184 | 8,866 |
| private car | 34,484 | 138,059 |
| two-wheeler | 37,472 | 261,051 |
| two-wheeler hire | 41,452 | 30,100 |
| e-auto | 124,327 | 11,930 |

**Explanation:**
- Under the old assumptions, public car demand came almost entirely from cabs (200 km × 0.7 public).
- The survey says Bengaluru commercial e-cars drive about 95 km and charge mostly at company hubs (68% company charging, 15% company swapping, 9% public). It also says private-car owners name a public station as their main charger 41% of the time.
- So public car demand moves from cabs to private cars. Private cars are the fastest-growing segment in the forecast, which is why the 2030 car requirement roughly doubles (11,400 → 21,855) even though 2027 falls (6,494 → 5,614).
- LEV demand rises now (personal e-2W public 0.42 vs 0.05) but grows more slowly to 2030, because e-autos (public 0.08 vs 0.5) carried the old growth.

**Units (29 registering-office units):**
- **Car:** the rank of unit demand barely changes (Spearman 0.99). 19 car region states change: Growth zone 15 → 2, Emerging shortage 0 → 13, Critical shortage 9 → 14, Imminent risk 5 → 0. 21 car capacity-gap labels change ("confirmed" 4 → 8, "verify first" 5 → 19).
- **LEV:** unit demand reorders more (Spearman 0.68), with 12 region-state changes. The capacity gap stays "confirmed" in all 29 units.

**Sensitivity:** in the car tornado at December 2027 under the evidence set, the leading demand factors are:
- private-car kWh/km: 5,614 → 9,920 at its high bound, which is the retained old assumption;
- private-car daily km: 3,807 – 7,421;
- private-car public share: 4,359 – 6,951.

Utilisation (2,508 – 14,933) still dominates. It is a charger-side factor, addressed in `reports/SUPPLY_EVIDENCE_REPORT.md`, where it is corroborated as a range and not measured per charger.

## 6. Validation

| Test | Result |
|---|---|
| Active fleet vs cumulative registrations | No active-stock or deregistration data exist publicly by fuel. The registered stock adds 63,479 vehicles (+7.3% at Sep 2026), 52% of them from 2021, and pre-2019 cohorts (14,371) are 1.6% of the registered stock. The retirement scenario (5%/yr) moves the Dec 2027 fleet from 1,430,107 to 1,269,203. Cannot be validated further (blocker). |
| Segment allocation | VAHAN vehicle categories vs mapped classes, BEV 2022-01..2026-09:<br>• TWO WHEELER(T): 32,912 vs 32,918;<br>• TWO WHEELER(NT): 713,943 vs 713,729;<br>• LMV: 65,839 vs 65,683;<br>• LPV: 9,098 vs 9,104;<br>• THREE WHEELER(T): 37,052 vs 37,034.<br>All within 0.25% (differences are late entries between the 2026-10-26 and 2026-12-07 pulls). |
| Daily km against other sources | **e-auto:** S38 85 vs WRI 100-120 (cited), CEEW Kochi survey ≈100, CSTEP modelled 120.<br>**Cars and taxis:** CSTEP modelled 45 vs S38 44 (private).<br>**Two-wheelers:** CSTEP modelled 40 vs S38 25. The four-city survey (S44) also has most personal e-2W under 50 km.<br>**Cab:** S38 95 vs the ICCT assumption of 200. |
| Energy per km against real-world evidence | Only certified values were acquired. CSTEP's modelled per-vehicle charge implies 0.030 (2W), 0.060 (3W) and 0.151 (cars/taxis) kWh/km. WRI's Treo figure is 0.057. The certified car value (0.104) is below CSTEP's 0.151, consistent with test cycles understating real use. The high bound therefore keeps the old 0.18. |
| Public share against charging data | No metered public energy was acquired (no ESCOM or CPO data). **Consistency check:** serving the evidence demand from the listed public chargers would need about 30% utilisation for car chargers and over 260% for LEV chargers, against the cited 1-5%. The old assumptions needed 46% and 177%. Either most public LEV charging happens at points the BEE list does not hold (OEM networks, swapping), or "main charging location" overstates the public energy share for personal users, who mostly top up in public. Probably both. **This is the weakest replacement.** |
| Home charging | Share of personal owners not mainly charging at home: e-2W 56%, e-car 46% (S38). Kochi autos: 30% without home charging (S43). Public share among owners without home charging: 0.75 (2W) – 0.90 (car), replacing 0.9. |
| RTO-level distribution | Units use office-attributed pre-2022 stock (55,699 of 63,479). The remaining 7,780 vehicles (2003-2011, when no office split was fetched) stay statewide only. |
| Backtest | The registration forecast backtest is unchanged. There is no demand (kWh) history to backtest against: test E (CEA energy data) is still not held. |

## 7. Tests and browser QA

| Command | Result |
|---|---|
| `python -m evinfra.analysis.build_demand_evidence --check` | 7 S46 files unchanged |
| `python -m evinfra.prediction.pipeline --check` | 18 outputs byte-identical |
| `python -m evinfra.prediction.dynamic_bundle --check` | byte-identical |
| `node tests/js/parity.mjs` | **75/75**. The pre-population baseline check now also sets the previous demand factors and fleet. |
| `python -m unittest tests.unit.test_demand_evidence` (new) | **11 OK**:<br>• estimators;<br>• transcriptions vs the report's sentences;<br>• config = S46;<br>• previous values = git `f3e0fad`;<br>• previous columns;<br>• category checks;<br>• pre-2022 reconciliation;<br>• maker coverage;<br>• the browser baseline reproducing `f3e0fad` requirements. |
| engine, population, site and integration suites | see §7a |
| `node scripts/qa_scenario_workspace.mjs` (real Chrome) | **30/30 configurations, 223/223 checks, 15/15 phase tests**, 56 controls exercised, 0 console errors, responsive OK. New configurations:<br>• C27 (previous factor set);<br>• C28 (since-2022 fleet);<br>• C29 (retirement with pre-2022 cohorts).<br>New phase test: the S46 section renders with 16 parameter rows and 4 combination rows (`T_validation_demand_evidence.png`). |

Two existing tests had the old cab factors (200 × 0.15 × 0.7) hard-coded. They now read the config. QA C21 expected "fewer total sites" when the redundancy share falls. That is not an invariant (freed budget buys new sites), so the expectation was removed and the redundancy and verification checks kept.

### 7a. Final suite run

Run after the last change:

| Command | Result |
|---|---|
| `python -m evinfra.analysis.build_demand_evidence --check` / `build_worldpop_population --check` | 7 and 3 files unchanged |
| `python -m evinfra.prediction.pipeline --check` | 18 outputs byte-identical |
| `python -m evinfra.prediction.dynamic_bundle --check` | byte-identical |
| `node tests/js/parity.mjs` | 75/75 |
| `python -m unittest tests.unit.test_demand_evidence tests.unit.test_population tests.unit.test_dynamic_engine tests.unit.test_site_build tests.unit.test_prediction_engine tests.unit.test_prediction_gap_closure tests.unit.test_prediction_integration tests.unit.test_doc_numbers` | **121 tests OK** |
| `python -m unittest discover -s tests/maps -p test_karnataka_bee_map.py` | 19 OK |
| `python scripts/build_site.py --check`; `node scripts/qa_site.mjs` | dist/ up to date; **60/60** (file://, http, unregistered domain) |
| `node scripts/qa_scenario_workspace.mjs` | 30/30 configurations, 223/223 checks, 15/15 phase tests, 0 console errors |
| `sha256sum -c` on `outputs/{dynamic,population,demand}/checksums_sha256.txt` | pass (54 + 1 + 1 files) |

`python -m unittest discover -s tests/unit` still reports the 16 environment errors seen before this work:
- 12 from `pytest` not being installed;
- 2 from `data/metadata/` being absent;
- 2 from the S13 raw file being absent.

## 8. What is still an assumption (kept labelled, never presented as data)

1. **Active fleet / retirement.** Deregistrations by fuel are not published. The registered stock is used without retirement, and `demand.retirement` stays a scenario.
2. **Real-world kWh/km.** Values are certified test-cycle figures. The high bound keeps the old assumption.
3. **Geography.** The survey covers Bengaluru only. The values are applied statewide.
4. **Public share is stated, not metered.** The utilisation cross-check (§6) suggests it overstates public energy for personal two-wheelers and cars, or that listed capacity is far from complete. Survey values are used as the base because they are the only Karnataka evidence. The previous set stays one click away for comparison.
5. **Commercial survey n.** The per-segment n is not published, and the intervals use 100 ÷ 3.
6. **Owner type.** Company cars cannot be separated from private cars.
7. **Two-wheeler hire kWh/km.** Certified values cover 50% of hire registrations; the other makers are not in PM E-DRIVE.
8. **Charger-side factors.** Handled in `reports/SUPPLY_EVIDENCE_REPORT.md` (S48): availability uses a reported range, utilisation is corroborated in aggregate, and hours remain an assumption. Utilisation is still the largest single driver of the requirement.
