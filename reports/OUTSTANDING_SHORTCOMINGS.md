# Outstanding shortcomings

Running list of unresolved issues found during the project. Last updated 2026-12-14 (Financial plan: site costing, operating-cost utilisation, Python vs browser portfolio).

### Demand | Public charging share is stated, not metered
**Issue:** Public share comes from survey respondents' stated main charging location, used as an energy share.
**Supporting anomaly:** At the evidence demand (Sep 2026), car demand is 10.1% of listed car nameplate over 24 h and LEV demand 79.9% of LEV nameplate; LEV demand is 4.1× the LEV operational capacity (every available gun occupied every open hour at the power e-2Ws draw). BESCOM's metered utilisation of all listed chargers is 2.0% (FY24, LT).
**Status:** Unresolved

### Demand | Survey covers Bengaluru only
**Issue:** Daily km, public share and p_without_home come from one Bengaluru survey (2023) and are applied statewide.
**Supporting anomaly:** S38 covers Bengaluru only, with personal owners 300+, commercial 100+ and potential owners 600+. No Karnataka source outside Bengaluru was found.
**Status:** Unresolved

### Demand | Commercial survey sample sizes not published per segment
**Issue:** The public-share intervals for hire 2W, cabs and e-autos use an approximated n.
**Supporting anomaly:** S38 Table 2 reports only "100+" commercial respondents. The intervals use n = 33 per segment (100 ÷ 3), giving cab public share 0.031–0.235 around 0.09.
**Status:** Unresolved

### Demand | Survey table contradicts survey figure
**Issue:** S38 gives two different home-charging shares for commercial e-3Ws.
**Supporting anomaly:** Table 3 (p. 22) gives e-3W home 0%, public 8%, workplace 82% (sum 90%). Figure 76 (p. 57) gives home 10%, public 8%, company charging 26%, company swapping 56%.
**Status:** Unresolved

### Demand | Home-charging scenario remains an assumption
**Issue:** The change in owners without home charging (Δ) has no Karnataka source.
**Supporting anomaly:** Δ range is −0.1 / 0 / +0.2 (unsourced). Housing and ESCOM residential EV connection data are not held. The Kazam/AEEE report (80–90% home energy) was found only in press coverage; no PDF was acquired.
**Status:** Unresolved

### Demand | Region states sensitive to unvalidated demand factors
**Issue:** Car region states change for most units when the demand factor set changes.
**Supporting anomaly:** 19 of 29 car region states change between the previous and evidence sets. Growth zone 15 → 2; Emerging shortage 0 → 13; Critical shortage 9 → 14. 21 car capacity-gap labels change.
**Status:** Unresolved

### Demand | No delivered-energy data to backtest demand
**Issue:** The kWh demand estimate cannot be validated against observed energy.
**Supporting anomaly:** Design doc test E needs CEA or ESCOM energy data, which are not held for BESCOM, MESCOM, HESCOM, GESCOM or CESC. No CPO session data are held either.
**Status:** Unresolved

### Energy per km | Only certified test-cycle values acquired
**Issue:** kWh/km is certified, not real-world; the high bound keeps the old assumption.
**Supporting anomaly:** The certified private-car value is 0.1045 kWh/km against CSTEP's modelled 0.151. The high bound is 0.18 (an assumption). In the tornado, the private-car kWh/km high bound moves the 2027 requirement from 5,614 to 9,920.
**Status:** Unresolved

### Energy per km | Two-wheeler hire makers poorly covered
**Issue:** Most hire-2W makers are absent from the PM E-DRIVE certified list.
**Supporting anomaly:** Certified values match 49.5% of hire registrations; Bounce (32% of 2025) and e-Sprinto (17%) have no match. Other segments match 88–99%.
**Status:** Partially resolved

### Energy per km | Car model-level consumption unavailable
**Issue:** Cars use manufacturer-average WLTP values, so the low and base values are equal.
**Supporting anomaly:** The FAME II model portal refused connections on ports 80 and 443 (2026-12-07). Car low = base: 0.1045 for private cars, 0.1024 for cabs.
**Status:** Unresolved

### Fleet | No active fleet or deregistration data
**Issue:** The fleet is registered stock without retirement; active stock is unknown.
**Supporting anomaly:** The VAHAN dashboard offers no deregistrations by fuel. A 5%/yr retirement scenario moves the Dec 2027 fleet from 1,430,107 to 1,269,203. Pre-2019 cohorts number 14,371.
**Status:** Unresolved

### Fleet | Pre-2012 stock not attributed to units
**Issue:** Registrations from 2003–2011 enter the statewide fleet but not any unit.
**Supporting anomaly:** 7,780 of the 63,479 pre-2022 BEVs are statewide only; offices were fetched for 2012–2021 only.
**Status:** Unresolved

### Segments | Owner type unavailable
**Issue:** Company-owned cars cannot be separated from private cars.
**Supporting anomaly:** The VAHAN dashboard report axes are Vehicle Category, Vehicle Class, Norms, Fuel, Maker and State only (re-checked 2026-12-09). The MOTOR CAR class (65,683 BEVs, 2022–2026) is treated entirely as private. Transport/non-transport category and maker mix are now available; government or institutional ownership is not.
**Status:** Unresolved

### Data acquisition | VAHAN cross-tab views ignore the fuel filter
**Issue:** Class, RTO, maker and category cross-tabs cannot be restricted to EVs.
**Supporting anomaly:** With the fuel filter applied, the dashboard returned "No records found". The exports `rto_class_year` (19 files) and `category_class_year` (13 files) hold headers only.
**Status:** Partially resolved

### Data acquisition | S24 VAHAN export has missing office-months
**Issue:** The national IDP VAHAN export omits some Karnataka office-months.
**Supporting anomaly:** S24 omits 33 Karnataka RTO-months, which are filled from S29 dashboard exports for KA45, KA46 and KA57. The EV-share denominators now also use these exports (18 office-months in the last 12), so 67/67 offices have a complete 12-month share. Where S26 and S29 overlap, 39 of 42 office-months are identical and 3 differ (dashboard revisions); S26 is kept.
**Status:** Partially resolved

### Data acquisition | Unrecovered project inputs
**Issue:** Several inputs referenced by the project were never recovered.
**Supporting anomaly:** Unrecovered items:
- the original `ka_rto_district_crosswalk.csv` (a rebuilt `configs/ka_rto_district_crosswalk.csv` is verified against S30, see Geography entry);
- the Rajya Sabha Q.3910 annexure;
- the original S26/S28 builder scripts;
- the ESCOM CEA data;
- `data/metadata/` (manifest and checksum registers);
- the S13 OCM raw file (`S13_ocm_karnataka_poi_polygon_2026-11-29.json`).
**Status:** Unresolved

### Geography | RTO is not district
**Issue:** Demand units are registering-office groupings, not districts.
**Supporting anomaly:** 67 offices are grouped into 29 units by the Transport Department's statistical district grouping (S30 Tables 27-29; exact sums, S31). The 2026 office directory (S54) lists the same 67 codes, with addresses but no taluk jurisdiction. Two units stay combined (Ballari + Vijayanagara; Kolar + Chikkaballapura); no jurisdiction notification was found. Vahan applications may be filed at any office (S30 §3.3).
**Status:** Partially resolved

### Population | WorldPop district totals diverge from Census 2011
**Issue:** The raw WorldPop district totals are implausible against Census 2011.
**Supporting anomaly:** Udupi is 2.74× its 2011 count; Bengaluru Urban 0.90× (8.67 M vs 9.62 M). The district rank correlation is 0.75. The census-scaled default fixes shares only at 2011 vintage.
**Status:** Partially resolved

### Population | 100 m product not UN-adjusted
**Issue:** The engine uses a different WorldPop product variant than the earlier 1 km input.
**Supporting anomaly:** The 100 m file is not UN-adjusted; the 1 km file is. Totals inside Karnataka are 70,865,736 vs 70,811,250 (+0.08%).
**Status:** Unresolved

### Population | Settlements with no allocated population
**Issue:** Some in-state settlements receive no WorldPop people.
**Supporting anomaly:** At 100 m, 4 settlements have zero population (1 hamlet, 1 neighbourhood, 2 quarters), against 681 at 1 km. 4 groups of settlements share a coordinate.
**Status:** Partially resolved

### Supply | Operating hours have no source
**Issue:** Usable charger hours per day (12 / 18 / 24) remain an assumption.
**Supporting anomaly:** No hours in the BEE list or the OCM export. 1 of 67 OSM stations has opening_hours (24/7). No OCPI, OCPP or CPO hours data are public for Karnataka.
**Status:** Unresolved

### Supply | Utilisation not measured per charger
**Issue:** Utilisation (0.02 / 0.05 / 0.10) is corroborated only as an aggregate range, not measured by charger type or location.
**Supporting anomaly:** BESCOM FY24 metered EV-tariff energy is 9.04 MU (LT) and 34.95 MU (HT, incl. depots), equal to 2.0% and 9.7% of 51,794 BEE-listed rated kW over 24 h. The BEE list postdates FY24, and chargers on host connections are not metered as EV tariff. Since 2026-12-09 observed utilisation is a diagnostic only (estimated throughput); under the previous formula it alone moved the Dec 2027 car requirement from 2,320 to 13,773.
**Status:** Partially resolved

### Supply | Availability is station status, not uptime
**Issue:** Availability uses point-in-time operating shares reported by operators or apps, not time-weighted connector uptime.
**Supporting anomaly:** Karnataka sources disagree: 166/310 = 0.54 (BESCOM app, 14 Jan 2025) vs 2,039/2,400 = 0.85 (OMC self-report, 1 Mar 2026). Reporters found app-"functional" stations closed. IEEFA's Delhi sample (2024): about 84% of chargers not functional.
**Status:** Partially resolved

### Supply | Working status counted twice
**Issue:** The central capacity scenario discounts operation through both availability (a) and the confidence "working" score.
**Supporting anomaly:** Central capacity = kW × H × u × a × confidence. The working score's unknown prior is 0.7 and availability is 0.81, both derived from the same BESCOM 0.54 and OMC 0.85 figures. Layered model (2026-12-09): capacity weight = existence × public only (test_listing_weight_excludes_working_status); the previous formula stays selectable for comparison.
**Status:** Resolved

### Supply | Confidence scores cannot be calibrated
**Issue:** The existence, public-access, freshness, working and location scores are unsupported numbers.
**Supporting anomaly:** No field-verified sample exists. Only evidence rates are available: BEE sites corroborated by OCM or OSM, district agreement and duplicate rows (S48 confidence_evidence).
**Status:** Unresolved

### Supply | No site-level lifecycle evidence
**Issue:** No listed site has an installation, commissioning, energisation or uptime record.
**Supporting anomaly:** 6,345 of 6,359 sites are "listed (unverified)"; 5 are crowd-reported not operational and 2 temporarily unavailable. The BHEL dashboard (6,805 Karnataka stations) is login-only. OCM lists 379 of 386 as "Operational", with 339 sharing 2025 status dates (a bulk default). Routes found 2026-12-09 but not acquired: BESCOM's PM E-DRIVE EoI (S52) requires CPOs to submit 6 months of CMS availability reports, energy, transactions and fault alerts; Unified Bharat E-Charge (announced 12 May 2026) is to carry availability status but has no public feed.
**Status:** Unresolved

### Supply | PM E-DRIVE charging has not moved past allocation
**Issue:** The scheme's Karnataka chargers exist only as an allocation and an EoI.
**Supporting anomaly:** 1,571 chargers are allocated to Karnataka with 0 installed (22 Jul 2026). No PM E-DRIVE charging-station expenditure had been incurred as of 16 Mar 2026. BESCOM's EoI for Categories C and D is dated 21 Aug 2026.
**Status:** Unresolved

### Supply | Duplicate matching merges co-located operators
**Issue:** Matching now vetoes links between records naming different known operators (supply.match_rule = attribute_aware); validated only on desk labels.
**Supporting anomaly:** On 125 independent stratified desk labels (S48_match_labels_assistant_2026-12-10.csv, assistant labeller, not owner-reviewed): precision 0.657 → 0.960, recall 0.883 → 0.922, F1 0.753 → 0.940 (95% CI 0.86–1.00); on the 47 owner desk labels precision 0.563 → 0.947, recall 0.818 → 0.818. OCM links to BEE 127 → 107. 59 of 125 sampled pairs are unclear (aggregator listings); no field verification.
**Status:** Partially resolved

### Supply | Light-EV ratings have no independent kW check
**Issue:** BEE LEV ratings are used as kW only because they fall within the connector standard's range.
**Supporting anomaly:** No OCM record gives LEV power. 110 "LEV DC (IS-17017-2-6)" rows rated 18 and 24 "LEV DC" rows rated 15 exceed the 12 kW standard and fall back to 3.3 kW. 158 BEE rows overall use the class fallback.
**Status:** Partially resolved

### Supply | Connector output and shared cabinets unknown
**Issue:** Connector-level output and simultaneous-output limits of shared cabinets are not in any source held.
**Supporting anomaly:** BEE gives one charger_rating and one connector_rating per row. Bharat AC-001 rows rated 10 (492) vs 3.3 (609) mix cabinet and connector ratings. Register B8 is blocked. The MoP EVCI guidelines (S33), PM E-DRIVE guidelines and FAQ (S34) and BESCOM's EoI (S52) contain no shared-cabinet or dynamic power-sharing provision; no model list per Karnataka site exists to build one from manufacturer specifications, so none was built. Queues, failed sessions and dwell times (B14) remain unobserved.
**Status:** Unresolved

### Supply | Light-EV demand far above listed light-EV capacity
**Issue:** Public LEV demand exceeds what listed LEV chargers could deliver in most units; explained only within evidence bounds.
**Supporting anomaly:** Units with D > 24 h nameplate: 27 of 29 at the survey public share, 2 at the BESCOM-metered lower bound (public shares × 0.276). Engine now marks the 27 units 'listed inventory cannot carry demand' instead of shortages (region_states.thresholds.inventory_check). Implied unlisted supply ≥ 73,876 kWh/day. No session or meter data to tell which bound holds.
**Status:** Partially resolved

### Supply | Listed capacity cannot be checked against metered energy below the ESCOM level
**Issue:** Metered EV-tariff energy exists only as ESCOM-wide totals.
**Supporting anomaly:** BESCOM FY24: 645 LT and 51 HT EV-tariff installations. MESCOM: 61 (FY24) and 251 (FY25) installations, with no FY25 sales by category in the APR orders' text. No station-level or district-level energy exists for CESC, HESCOM or GESCOM.
**Status:** Unresolved

### Supply | No operating status and unitless ratings
**Issue:** BEE ratings carry no stated unit, and the list has no operating status.
**Supporting anomaly:** BEE ratings agree with OCM kW within 10% for 73 of 80 DC-car and 12 of 19 AC-car linked site classes. Ratings are used as kW where inside their standard's range, but the BEE list itself still states no unit. Operating status: see the lifecycle entry.
**Status:** Partially resolved

### Supply | Capacity formula uses observed utilisation as a capacity limit
**Issue:** Listed capacity C = P × H × u × a × confidence uses u (an observed-average utilisation, 1–5%) as if it were a maximum, so any demand above today's average throughput reads as "shortage". Availability and the working score discount the same downtime again.
**Supporting anomaly:** Central LEV capacity is 1.34% of 24-hour LEV nameplate (u 0.05 × H/24 0.75 × a 0.81 × mean confidence 0.44). The same demand is 59.6% of nameplate but 264% of "capacity". In BESCOM's area (FY24, cars) this "capacity" is 0.61× the energy already metered at EV-tariff connections. Replaced by the layered model on 2026-12-09 (practical capacity from a service standard, vehicle power and availability applied once); Python–browser parity 98/98; previous formula selectable.
**Status:** Resolved

### Supply | 2W/3W utilisation comparison mixes measurement boundaries
**Issue:** The 18% (engine) and 2% (BESCOM metered) utilisation figures differ in vehicle scope, period, geography, numerator boundary and denominator, so they are not comparable.
**Supporting anomaly:**
- **18%:** statewide LEV demand at Sep 2026 (303,080 kWh/day) ÷ (5,831 rows × 12 kW × 24 h).
- **2%:** BESCOM FY24 LT EV-tariff energy, all vehicles, ÷ all 51,794 listed kW in Oct 2025. Of those, 16,996 kW are LEV points, mostly on host connections. BESCOM had 696 EV-tariff connections against 5,097 listed sites (4,123 LEV-only).
- **Like-for-like (cars, BESCOM, FY24):** engine evidence demand is 3.4% of car-listed kW; metered LT is 3.1%. No metered counterpart exists for LEV.
**Status:** Unresolved

### Supply | Light-EV inventory dominated by one aggregator with area-level addresses
**Issue:** Most listed LEV capacity comes from one lister whose rows carry village or area names rather than premises.
**Supporting anomaly:** UJOY: 3,965 BEE rows (3,913 "LEV AC" 3.3 kW), one per site, with addresses such as "Aduru Bangalore East … District". That is 3,913 of 5,831 statewide LEV rows (12,913 of 21,185 LEV kW). Ather has 253 rows statewide.
**Status:** Unresolved

### Demand | Commercial survey sample sizes were mis-stated in S46
**Issue:** S46 approximated the commercial respondent count per segment as 33, but the report publishes it.
**Supporting anomaly:** S38 p. 53 gives 50 e-2W, 39 e-3W and 47 e-car commercial respondents. The Wilson intervals for hire 2W, e-auto and cab public share used n = 33.
**Status:** Unresolved

### Demand | Survey "public" location versus public charging energy
**Issue:** The 0.42 public share for personal e-2W is a stated main charging location. The same survey shows fast charging is rare, so how much of that "public" charging happens at listed chargers is unknown.
**Supporting anomaly:**
- Personal e-2W charge 3.5 times a week on average (Fig. 56). 57% are fast-charge compatible, and 53% of those fast-charge once a month (Fig. 60), so fast charging is about 8% of sessions.
- Time of day: 39% overnight, matching 44% home.
- Even at a public share of 0.08–0.15, LEV demand would be 18–27% of 24-hour listed LEV nameplate.
**Status:** Unresolved

### Capacity | Planning service standard is an assumption
**Issue:** Practical capacity rests on a busy-hour wait standard (P(wait) 0.2 / 0.3 / 0.5) with no Indian standard or queue data behind it.
**Supporting anomaly:** Dec 2027 extra guns across the standard: car 783 / 202 / 0; LEV 182,425 / 120,219 / 70,487. No session, queue or arrival data exist for any Karnataka charger.
**Status:** Unresolved

### Capacity | Busy-hour peak factor taken from banded, all-location survey data
**Issue:** The peak factor comes from 6–10-hour time-of-charging bands that mostly describe home charging.
**Supporting anomaly:** S38 Table 4 gives three bands (8 AM–4 PM, 4–10 PM, 10 PM–8 AM); mixed by demand, k = 1.24 (car) and 1.64 (LEV). The true busiest hour is higher than any band average, so practical capacity is overstated by an unknown amount.
**Status:** Unresolved

### Capacity | Vehicle charging power from a market review, not measurement
**Issue:** The power vehicles draw (which caps delivered energy) is CSTEP's 2023 "market review" input, and the e-2W public value is derived.
**Supporting anomaly:** S38 Table 6: e-2W 0.78 kW slow / 3.3 kW fast, car 3.3 / 25 kW, cab 7.2 / 50 kW. e-2W public base 1.03 kW assumes every fast session (7.6% of sessions) is public. Dec 2027 LEV extra guns: 160,691 (all slow) / 120,219 / 34,388 (all fast).
**Status:** Unresolved

### Capacity | Multi-socket AC cabinets counted as one gun
**Issue:** A BEE row is one server in the queue model, so a cabinet with several sockets serves one vehicle at a time.
**Supporting anomaly:** 315 car AC rows are rated 10 (Bharat AC-001: three 3.3 kW sockets). Delivered power is capped at 3.3 kW per row, understating those cabinets by up to 3×. Register B8 (shared cabinets) is blocked.
**Status:** Unresolved

### Capacity | Practical capacity depends on who uses the guns
**Issue:** Delivered power mixes segments by demand, so a change in demand mix changes capacity.
**Supporting anomaly:** Switching to the previous demand set raises Dec 2027 car practical capacity from 227,427 to 346,645 kWh/day (more cab energy at 50 kW), and the car energy term falls from 202 to 0 although car demand rises 24%.
**Status:** Unresolved

### Capacity | Viability utilisation has no stated basis
**Issue:** The 8–10% viability utilisation is cited in Design doc without a basis; it is read as a share of 24-hour nameplate.
**Supporting anomaly:** 23 of 29 units' car demand is below 9% of listed car nameplate ("below viability utilisation"); BESCOM's metered 2.0% is far below it. The source [7] was not re-read.
**Status:** Unresolved

### Capacity | BESCOM consistency check is one ESCOM, one year, LT only
**Issue:** The only empirical test of capacity is a lower bound from BESCOM's FY24 metered EV-tariff energy, which cannot calibrate the practical measure.
**Supporting anomaly:** Car, BESCOM units, FY24: metered LT 24,767 kWh/day; engine demand 27,277 (1.10×); previous capacity 15,218 (0.61×); layered practical 171,229 (6.9×). Any wait standard of 0.01 or above passes, so the test cannot bound the service standard.
**Status:** Unresolved

### Capacity | Headline car requirement depends on the capacity formulation
**Issue:** The energy-based car requirement is sensitive to unmeasured parameters; it is now reported as a range.
**Supporting anomaly:** Dec 2027: unit-sum 412 (statewide net 138; norm 1,942 binds). Factorial of 6,561 runs: P10–P50–P90 7 / 429 / 2,892, 3.7% need none (net: 44.7%); evidence factors only 12 / 430 / 2,575. Total-effect shares: vehicle power 0.30, kWh/km 0.26, service standard 0.24.
**Status:** Partially resolved

### Documentation | Evidence comparison outputs predate the capacity model
**Issue:** Study outputs could predate the engine without any signal.
**Supporting anomaly:** Every study now records C.engine_stamp() (config + engine-source hash); tests/unit/test_study_freshness.py fails on any stale study. All 11 studies rebuilt 2026-12-10; population comparison crash (None unit key, candidate node/1384981733 outside every Census 2011 polygon) fixed and reported as 'unassigned'.
**Status:** Resolved

### Forecast | Prediction intervals under-cover
**Issue:** Forecast intervals still miss the 80% target; the misses are a level shift in March 2026 that no earlier error anticipated.
**Supporting anomaly:** Test F on the same 126 pairs: 64.3% (original) → 67.5% (round 1, pooled √h) → 67.5% with interval score 1.000 → 0.731, P90/P10 1.79 → 1.60 and misses 13 below / 28 above (round 2, online_meta). Horizons 11–12: 1/11 inside. Candidate list for online_meta formed after seeing component results. Experimental option pooled_level (6/94% pooled level, h^0.25; not the default) gives 78.6% (99/126; 1 below, 26 above), P90/P10 2.14 and interval score 1.056 (worse than online_meta). Before 2026-03 it covers 99/100 pairs, after it 0/26 (online_meta: 0/26). No static rule reaches ≥78% on both 2020–24 and 2024–26 targets. Test F had already been examined (reports/FORECAST_INTERVAL_EXPERIMENT_2026-12-10.md).
**Status:** Partially resolved

### Forecast | Repeated seasonal bias in P50
**Issue:** The statewide model point repeats the same calendar-month errors each year, so part of the interval miss is point-forecast bias.
**Supporting anomaly:** Nested log errors (actual/point) on test F targets: Nov −0.18 (2024) / −0.16 (2025), Dec −0.42 / −0.20, Oct +0.14 / +0.08, Jan +0.07 / +0.09; ENS(M2+M5). After 2026-03 every target is +0.24 to +0.43.
**Status:** Unresolved

### Planner | Pre-registered holdout backtest fails
**Issue:** The planner misses the pre-registered 1.50 recall ratio; every tested variant that raises it reduces under-served settlements reached.
**Supporting anomaly:** Pre-registered seeds 1–5: 1.4695 (CI 1.41–1.53), FAIL. Independent confirmatory seeds 201–220: 1.435 (CI 1.39–1.48). Development: car-weighted demand 1.526 but 3,361 settlements reached (< 3,482 guard); car + 10% equity share 1.517 (tie with 1.507, not adopted).
**Status:** Unresolved

### Testing | Environment-dependent test errors
**Issue:** Part of the unit suite cannot run in this environment.
**Supporting anomaly:** `unittest discover` gives 16 errors: 12 because `pytest` is not installed, 2 because `data/metadata/checksums_sha256.txt` is absent, and 2 because the S13 raw file is absent.
**Status:** Unresolved

### Documentation | Delivery documents quoted outdated engine numbers
**Issue:** Marked numbers in the delivery documents had drifted from the engine outputs.
**Supporting anomaly:** `test_doc_numbers` failed, for example on 383 vs 384 sites and a 2027 requirement of 6,494 vs 5,614. The markers were regenerated and the test passes.
**Status:** Resolved

### Data acquisition | WorldPop 100 m download could not complete
**Issue:** The 100 m raster could not be downloaded in-session.
**Supporting anomaly:** The server sent no range support at 10–25 KB/s, and the download was stopped at 160,120,832 of 778,106,191 bytes. The owner supplied the full file (SHA-256 f5717c62…), which was integrated and tested.
**Status:** Resolved

### Site | BEE map basemap fails off-registered domains
**Issue:** Stadia tiles are refused from `file://` and from unregistered domains.
**Supporting anomaly:** Stadia returned 512×512 error tiles. A built-in offline OSM basemap is used instead; site QA passes 60/60 with 0 Stadia rejections.
**Status:** Resolved

### Access | Detour factor calibrated on a sample, applied as one factor
**Issue:** The engine still estimates road distance as straight line × one factor; routing is not run per scenario.
**Supporting anomaly:** Routed/straight ratio on S21 (S56, 581 settlements, nearest site 2-20 km): median 1.32, P25 1.20, P75 1.51; 1.45 under 2 km, 1.27 at 10-20 km. ×1.3 matched routing at 10 km for 94.1% of 893 settlements. Turn restrictions are not modelled; 2 of 895 settlements have no routable way within 1 km.
**Status:** Partially resolved

### Access | No observed travel speeds
**Issue:** Travel times use unsourced free-flow speeds.
**Supporting anomaly:** OSM maxspeed covers 73.5% of motorway length, 19.8% of trunk and ≤6.1% of other classes (S56). TomTom, HERE, Mappls and Google Routes need a key and licence; no open traffic-police speed dataset was found.
**Status:** Unresolved

### Access | Notified urban areas not acquired
**Issue:** The 1 km urban grid uses an amenity/place proxy, not legally notified ULB boundaries.
**Supporting anomaly:** municipaladmn.karnataka.gov.in did not respond (2026-12-09); the LGD urban local body download needs a CAPTCHA. Census statutory-town / census-town lists were not acquired.
**Status:** Unresolved

### Corridors | Single one-way sections were halved
**Issue:** Every one-way NH/SH piece carried half its length, including single one-way sections.
**Supporting anomaly:** 97.2% of one-way corridor length (6,935.9 km) is a paired dual carriageway; 201.2 km are single (S56). Halving now applies to paired pieces only: engine corridor length 25,635 → 25,957 km. Paired test and parity pass.
**Status:** Resolved

### Norms | Intercity 50 km norm not found in any official document
**Issue:** The 50 km Karnataka intercity norm is cited only by secondary media.
**Supporting anomaly:** Absent from S33 (20 km both sides; 100 km heavy-duty) and from the policy press release S55. The Clean Mobility Policy 2025-30 text and government order were not found; a vendor blog gives 60-70 km. Basis relabelled `secondary_report_unverified`.
**Status:** Unresolved

### Population | No post-2011 census count; GHSL not compared
**Issue:** District shares still rest on Census 2011.
**Supporting anomaly:** Census 2021 was not held; Census 2027 enumeration is scheduled for February 2027 (reference date 1 March 2027). The GHSL population grid was not downloaded or compared with WorldPop.
**Status:** Unresolved

### Siting | One site configuration for every new site
**Issue:** Every planned site uses the same layout.
**Supporting anomaly:** Baseline changed from an unlisted 72 kW layout to BESCOM Configuration 1 (84 kW, 100 kVA, S52). The 11 other official configurations (60-840 kW, up to 1 MVA) are costed but not assigned by site type (highway vs city).
**Status:** Partially resolved

### Siting | Candidate premises and ownership unverified
**Issue:** Premise class, STU operation and PM E-DRIVE category come from OSM tags and names.
**Supporting anomaly:** BMTC lists 50 depots (S61) with locality only, no coordinates; no KSRTC, NWKRTC or KKRTC register, KIADB land bank or land record was found. 107 bus-station candidates are category B by tag or name.
**Status:** Unresolved

### Planning | Family weights not approved
**Issue:** Corridor, urban and settlement weights are equal by assumption.
**Supporting anomaly:** No official source gives numerical weights; S33 and S34 set norms and eligibility only. Relabelled `provisional_unapproved`.
**Status:** Unresolved

### Grid | No feeder, DT or substation headroom data
**Issue:** Grid risk is distance to an OSM substation.
**Supporting anomaly:** KPTCL had 1,437 substations at 66 kV+ on 31-03-2025 (S59: 9 / 137 / 543 / 748). OSM tags voltage for 25% of the 66 kV count and 68.3% of 110 kV. No ESCOM publishes feeder or DT loading; a formal request is needed.
**Status:** Unresolved

### Costing | Upstream estimate rests on an assumed line extension
**Issue:** Upstream cost is now an SR 2025-26 deposit-contribution estimate, but the 11 kV extension length is assumed.
**Supporting anomaly:** Baseline site: ₹8.27 lakh (100 kVA DTC + 0.5 km overhead line, ×1.583) vs the ₹14.8 lakh 2022 placeholder. 0 km gives ₹4.87 lakh; 2 km underground ₹48.7 lakh. Statutory charges and tender premium are excluded; 500 kVA and 1 MVA compact substations are material only.
**Status:** Partially resolved

### Costing | Field verification cost unsourced
**Issue:** ₹0.1 lakh per site has no source.
**Supporting anomaly:** No tender, work order or quotation for verification or feasibility surveys was found (2026-12-09).
**Status:** Unresolved

### Costing | Site cost does not vary with location
**Issue:** Every new site of a plan gets the same equipment and grid-connection cost; distance to the grid and site conditions are not costed, so district allocations are site counts × one benchmark.
**Supporting anomaly:** Default plan (2026-12-14): all 610 new sites cost ₹14.865 lakh while their distance to the nearest OSM substation ranges 0.05–24.93 km; the 0.5 km 11 kV line is assumed for every site. Stated in the Financial plan (cost breakdown, district allocation) since 2026-12-14.
**Status:** Unresolved

### Operating costs | Default utilisation is an unsourced preset
**Issue:** The Financial plan's operating costs default to the "base" preset utilisation, which has no source.
**Supporting anomaly:** Preset 16% of 24-hour capacity vs BESCOM measured 1.99% (FY24, one ESCOM): default plan OPEX ₹5,749.6 lakh a year vs ₹3,191.1 lakh at the measured figure (610 new sites). Both are now shown side by side in the Financial plan.
**Status:** Unresolved

### Budget | No sanctioned public charging budget
**Issue:** The planner budget (₹50 crore) is illustrative.
**Supporting anomaly:** Budget Speech 2026-27 para 325 announces 1,250 stations at ₹777 crore under PM E-DRIVE (S58), with no allocation head, sanction or release traced. PM E-DRIVE Karnataka: 1,571 chargers allocated, 0 installed (S49).
**Status:** Unresolved

### Planning | Lower upstream cost changes the portfolio sharply
**Issue:** At the same illustrative budget the planner proposes many more sites.
**Supporting anomaly:** Category C public cost per site ₹11.84 → ₹6.61 lakh; efficiency portfolio 384 → 621 sites; corridor gap closed 34.1% → 42.2%. The size of the change rests on the assumed 0.5 km extension.
**Status:** Unresolved

### Testing | Pre-population reproduction no longer checkable
**Issue:** The parity check that place-type settings reproduce git c7648ad cannot pass.
**Supporting anomaly:** Site configuration and one-way pairing have no browser control; the reproduction gives Jaccard 0.58 / 0.57 and is reported as information. Browser = Python parity: 90/90.
**Status:** Unresolved

### Redundancy | Spacing is a design choice
**Issue:** Redundancy search radius, separation and budget share have no source.
**Supporting anomaly:** Kept configurable; the resilience radius depends on the detour factor (now 1.32). No source sets redundancy spacing.
**Status:** Unresolved

### Timing | Lead time rests on programme aggregates, not project records
**Issue:** The decision lead time (12 / 24 / 36 months) is bounded by national programme totals; no Karnataka project milestone dates exist.
**Supporting anomaly:** MHI planned the 7,432 FAME-II OMC stations sanctioned on 28 Mar 2023 for completion by March 2024 (S64); on 1 Mar 2026, 6,645 of 9,332 FAME-II sanctioned stations (71.2%) were operational (S49). The base of 24 months is a provisional choice between these bounds. No tender award, work order, site handover, energisation or commissioning date was found for any Karnataka public charging project; stage durations other than the statutory grid maxima are unavailable.
**Status:** Partially resolved

### Timing | KERC connection timelines exceed the central maximum
**Issue:** The Karnataka regulation in force allows longer connection times than the 2024 central rules permit the Commission to specify.
**Supporting anomaly:** KERC SoP Regulations 2022 (reg. 3(4)): 7 / 15 / 30 clear working days (metro / other municipal / rural). G.S.R. 125(E) (22 Feb 2024) caps these at 3 / 7 / 15 days. The KERC regulations index (read 2026-12-09) lists no amendment; the KERC draft ESR 2026 proposes 3 / 7 / 15 working days. A press report of a KERC reduction to 3 days (April 2024) was not traced to an order.
**Status:** Unresolved

### Timing | Statutory connection deadlines are not observed connection times
**Issue:** The connection deadlines are legal maxima; actual ESCOM release times for EV connections are unknown.
**Supporting anomaly:** No ESCOM SoP compliance report or connection-release register for EV (LT-6(c)/HT) connections was found. New-substation cases have no fixed period (per DPR; 24 months in the draft ESR 2026). Area classes (metro, other municipal, rural) are not mapped to engine units because no notified urban-area list is held.
**Status:** Unresolved

### Demand | Bulk and fleet flags cannot be scored
**Issue:** No labelled dealer, fleet, government or institutional registration batch exists to test the spike rules.
**Supporting anomaly:** The previous absolute rule flagged 19 RTO-months; 12 fall in statewide surge months and 10 in the month before a gazetted incentive change (May 2023: 7). The relative-to-state rule keeps 7 as possible bulk (6 unexplained local spikes, 1 transport-class batch). The 3× ratios are provisional design choices. VAHAN aggregates carry no owner or dealer identity.
**Status:** Unresolved

### Demand | Policy breaks are dated but not modelled
**Issue:** The forecast models take no break terms; only one dated break is a statewide structural break.
**Supporting anomaly:** All three dates now come from the original gazettes (S63). Tests (S66): 2024-04 (FAME-II end) shows a level shift in the lowest 4% of months; 2023-06 shows a May 2023 pre-deadline spike (96th percentile) but no lasting shift; 2024-10 shows no statewide break (shifts in hire e-2W and e-rickshaw only).
**Status:** Partially resolved

### Region states | Trend dimension does not discriminate
**Issue:** Every eligible unit is "rising", so the trend half of the eight-state table carries no information.
**Supporting anomaly:** Next-12-month P50 / last 12 months lies between 1.1 and 1.2 for all 29 units; a rising threshold of 1.2 flips all 29 states per family, 0.9–1.1 flips none. Using the last 6 months × 2 as the denominator flips 9 states per family.
**Status:** Unresolved

### Region states | Pressure is relative to the comparison population
**Issue:** High/low pressure depends on the quantile and on which units are compared, not on an absolute standard.
**Supporting anomaly:** Quantile 0.25 or 0.75 instead of 0.5 changes 7 states per family; leaving one unit out flips at most 1 other unit (14 of 29 leave-outs flip one). 2 car and 5 light-EV units are borderline (within 10% of the cut). Minimum thresholds (300 registrations, 1 charger) do not bind: no unit lies within 20% of 300 and none is excluded for lack of a charger.
**Status:** Partially resolved

### Delivery | Milestone tracking is programme-level only
**Issue:** The 14-stage tracker cannot follow individual projects.
**Supporting anomaly:** FAME-II OMC: 2 of 14 stages documented; PM E-DRIVE Karnataka: 4 of 14; Budget 2026-27 para 325: 1 of 14 (announced only). No common project identifier links eproc, ESCOM or CPO records; Karnataka's FAME-II sanctioned count is not stated.
**Status:** Partially resolved

### Forecast | Prediction error against actuals not yet measurable
**Issue:** The archive cannot score forecasts until a later month is observed.
**Supporting anomaly:** All three archived snapshots (7098f16, c7648ad, working tree) observe 2022-01 to 2026-09. Utilisation and reliability drift are unavailable (no time series of sessions or status).
**Status:** Partially resolved

### Operations | Session, energy and attempt data not acquired
**Issue:** Realised energy, charging attempts, failed sessions and queues (A14, A15, B14) remain unavailable.
**Supporting anomaly:** No CPO, OMC or ESCOM publishes anonymised session data for Karnataka. The only feasible route found is BESCOM's PM E-DRIVE EoI (S52), which requires CPOs to file CMS energy, transaction and availability records with BESCOM; a data request to BESCOM is needed. No session data were manufactured.
**Status:** Unresolved

### Costing | Lifecycle costs mostly unsourced
**Issue:** Only the electricity tariff in the financial calculator is sourced.
**Supporting anomaly:** Electricity is now Rs 4.50/kWh plus Rs 70/kW/month fixed (KERC LT-6(c)/HT, FY2025-28; previously Rs 8–10/kWh with no fixed charge). Maintenance (5% of hardware), software (Rs 60,000/yr), lease (Rs 3 lakh/yr), replacement, insurance, payment fees, discount rate and useful life remain illustrative; no tender BOQ, AMC or warranty contract was acquired. HT demand charges (Rs 200/kVA/month) are not modelled.
**Status:** Partially resolved

### Land | Parcel ownership and legal availability not established
**Issue:** Candidate premises have no parcel-level ownership or legal-availability evidence (E2).
**Supporting anomaly:** S69 (2026-12-11) joins the K-GIS Govt Land Extent layer (752,102 survey parcels, share of government extent only; 64,674 without geometry) to every candidate: 1,479 of 4,369 candidates (33.9%) lie in a recorded government parcel, 762 (17.4%) with a government share of at least 50%. The optional land screen (decision.land_screen) keeps 1,892 candidates and lowers the pure-planner objective from 1.175 to 0.829. No lease, allotment, encumbrance, free-access or departmental-consent record exists; Bhoomi is a per-parcel lookup only.
**Status:** Partially resolved

### Forecast | "Other" segment upper band implausible
**Issue:** The 'other' segment's 2030 band was driven by one bulk registration batch.
**Supporting anomaly:** 371 ADAPTED VEHICLE registrations at KA11 in Mar–May 2026 modelled as a bulk event (compound Poisson, Jeffreys rate). 2030 P10/P50/P90 1,723 / 2,457 / 217,840 → 807 / 1,471 / 7,640. Recurrence rate rests on one event.
**Status:** Partially resolved

### Forecast | Segment and statewide forecasts disagreed
**Issue:** Segment P50s did not sum to the statewide P50.
**Supporting anomaly:** Difference +3.9% (Dec 2027) and +14.4% (Dec 2030) → 0.0% and 0.0% after WLS reconciliation (forecast.reconciliation = wls_structural); statewide WAPE 0.142 → 0.145, segment WAPE 0.193 → 0.190 on the production backtest.
**Status:** Resolved

### Region states | Trend axis carried no unit information
**Issue:** Unit trends now carry local information, but the local signal persists only a few months.
**Supporting anomaly:** Empirical-Bayes factors 0.90–1.61 (28 distinct); rising at thresholds 0.9 / 1.0 / 1.1 / 1.2 / 1.3: 28 / 25 / 18 / 12 / 5. Momentum rank Spearman 0.63 over 6 months, 0.08 over 12. Next-12 test B WAPE: no local term 0.1256, local_eb 0.1290.
**Status:** Partially resolved

### Supply | Matching labels need owner review
**Issue:** The 125 new desk labels were made by the assistant that designed the matching rule.
**Supporting anomaly:** Labels formed blind to rule outputs but not to the rule; 26 same / 40 different / 59 unclear. Not field-verified.
**Status:** Unresolved

### Forecast | Engine summary summed monthly quantiles
**Issue:** The engine summary's next-12-month P10/P90 was a sum of monthly quantiles.
**Supporting anomaly:** 253,771 / 334,348 / 475,821 → 281,240 / 334,193 / 472,855 from the cumulative band (pipeline.py).
**Status:** Resolved

### Grid | BESCOM transformer layer misses most of Bengaluru's core
**Issue:** The K-GIS BESCOM distribution-transformer layer has no transformers in much of Bengaluru, so the DT screen cannot assess sites there.
**Supporting anomaly:** 192 of 539 BESCOM sections contain no DT (142 in Bangalore district); about 13% of DTs are in Bangalore district. Of 2,227 BESCOM-area candidates, 859 have any DT within 2 km. Sites in uncovered sections are labelled "no DT data", never failed. DT CAPACITY has no stated unit, and no loading is published.
**Status:** Unresolved

### Grid | No ESCOM section for CESC sites
**Issue:** The K-GIS ESCOM boundaries cover 4 of 5 ESCOMs, so CESC sites get no ESCOM or section attribution.
**Supporting anomaly:** 131 of 620 efficiency sites have no section: 127 in CESC districts (Mysore 64, Hassan 31, Mandya 12, Kodagu 10, Chamarajanagar 10) and 4 on section-boundary slivers (Gulbarga 2, Uttara Kannada 2). The division and subdivision layers also lack GESCOM.
**Status:** Unresolved

### Grid | Substation layers give distance only
**Issue:** The KPTCL layers hold 66 kV and above only, with no MVA, loading or headroom, and the OSM proxy is mostly unvoltaged. Neither basis measures connection capacity.
**Supporting anomaly:** Moving from the OSM to the KPTCL basis changes the grid-risk band of 165 of 620 sites. Median distance 1.79 km (OSM) vs 2.10 km (KPTCL existing). KPTCL holds 590 of S59's 748 66 kV stations. The 419 proposed stations have no dates.
**Status:** Unresolved

### Urban norm | K-GIS ULB limits include large rural tracts
**Issue:** Under the K-GIS ULB urban basis, the S33 1 km grid applies to whole ULB jurisdictions, including farmland. The basis stays selectable and the OSM proxy stays the default.
**Supporting anomaly:**

| Measure | OSM proxy | K-GIS ULB |
|---|---|---|
| Urban cells | 1,493 | 8,696 (layer area 8,662 km²) |
| Gap cells | 718 | 7,464 |
| Norm car sites | 1,942 | 8,688 |
| Urban gap share covered | 0.606 | 0.087 |

1,328 proxy cells lie inside ULBs and 165 outside. No gazette list of notified urban areas is held.
**Status:** Unresolved

### Demand context | GHSL built-up and district economy have no validated link to charging demand
**Issue:** Non-residential built-up area (GHSL 2010/2020) and district GSDP/MSME (Economic Survey 2025-26) are shown as context only; no source ties them to charging demand.
**Supporting anomaly:** The median candidate has 1,115 m² of non-residential built-up within 500 m (P90 58,973 m²); the median baseline site has 0. Bengaluru Urban is 40.4% of state GSDP. No metered or session data exist to test either as a demand proxy (registers A14/A15/B14).
**Status:** Unresolved

### Siting | K-GIS public premises unverified
**Issue:** The 744 K-GIS transport premises available as optional candidates have no ownership, access or consent evidence.
**Supporting anomaly:** 989 premises (311 bus terminals, 183 depots, 42 KSRTC vacant-land parcels, 315 railway and 129 metro stations, 9 truck terminals); 315 railway stations mostly unnamed; metro entries carry a phase label only (Phase-2B stations are under construction). Adding them raises the pure-planner objective from 1.175 to 1.229 with 80 K-GIS premises selected.
**Status:** Unresolved

### Urban norm | GHSL urban class threshold is a design choice
**Issue:** The ghsl_smod urban basis counts SMOD classes 22, 23 and 30 as urban; class 21 (suburban) is excluded by assumption.
**Supporting anomaly:** 5,608 urban cells at class >= 22 vs 24,128 at class >= 21, 1,493 under the OSM proxy and 8,696 under K-GIS ULBs; 149 proxy cells fall outside the SMOD urban set.
**Status:** Unresolved

### Acquisition | Several Phase 1 layers only partially downloaded or unavailable online
**Issue:** Large K-GIS layers stopped part-way and several official documents returned 404.
**Supporting anomaly:** Settlement footprints 718,000 of 1,249,850; master-plan land use 81,000 of 481,356; BMRDA land use 42,982 of 97,856 (counts complete as summaries). CEA transmission adequacy plan, BEE ESCOM energy audits, Railway Board freight station lists and NPCI plaza master: 404 or 403. NHAI TIS unreachable.
**Status:** Unresolved

### Forecast | Private-car and e-auto path beyond 12 months is not independently validated
**Issue:** The compounding growth after month 12 was replaced by a constant yearly increment; no unexamined data exist to test it, and the correction is less accurate for e-autos on past data.
**Supporting anomaly:** Private car 2030: 164,743 → 83,186; e-auto: 59,286 → 30,280. Already-examined months, 24 months ahead: car WAPE 58.6% → 24.2%, e-auto 22.6% → 27.5% (bias −24%). First 12-month archive scores 2027-10; months 13+ later.
**Status:** Partially resolved

### Geography | Two constituencies disagree with the Census 2011 district lines
**Issue:** The K-GIS Assembly Constituency layer (S70) and the Census 2011 polygons place two constituencies differently; the held layers cannot show which is right.
**Supporting anomaly:** 201 Moodabidri: 60.7% of its area in Udupi (stated district Dakshina Kannada); 181 Nelamangala: 23.7% in Ramanagara (stated Bengaluru Rural). Median share in the stated district 99.4%.
**Status:** Unresolved

### Geography | K-GIS constituency licence is non-commercial and silent on redistribution
**Issue:** The site bundle contains simplified S70 outlines; the K-GIS terms forbid commercial use and do not address redistribution.
**Supporting anomaly:** K-GIS copyright text: "Under no circumstances data will be used for any commercial purposes by anyone."; no redistribution clause in the retained terms page.
**Status:** Unresolved

### Siting | No listed site can be shown to be upgradeable
**Issue:** The upgrade-or-build comparison rests on an assumed grid cost and on sites whose status, spare load, space and owner consent are unknown.
**Supporting anomaly:** Upgrades chosen in the best mix: 59 at 100% of a new connection's grid work, 114 at 50%, 145 at 20%. The real share is known for 0 of 6,377 listed sites.
**Status:** Unresolved

### Corridor planning | Highway entry is not verified beside access-controlled roads
**Issue:** A site beside a motorway may not be reachable from it; only the nearest road line's type is known.
**Supporting anomaly:** Bengaluru–Mysuru (NH275): 6 of the 8 planned sites sit beside an access-controlled road.
**Status:** Unresolved

### Siting | Some government premises are unsuitable hosts
**Issue:** Candidate rules accept any listed government amenity, including ones the public cannot enter freely.
**Supporting anomaly:** "Ramanagara Prison" is selected as site 8 of the Bengaluru–Mysuru plan (Category A).
**Status:** Resolved (public-access rule, 2026-12-13; `tests/unit/test_eligibility.py`)

### Siting | Public access is unrecorded for most parking areas
**Issue:** Parking without an access tag is left out of automatic selection, so usable public parking may be missed.
**Supporting anomaly:** 748 of 1,193 parking premises carry no access information; 83 of the 118 sites that left the standard plan were among them. Allowing all unconfirmed premises adds 1.63 lakh people and 157 km of highway gap closed.
**Status:** Unresolved

### Coverage | High coverage goals cannot be met with the premises held
**Issue:** Eligible premises run out before common policy goals are reached, whatever the budget.
**Supporting anomaly:** Ceiling within 10 km: 63.6% of settlements and 74.7% of people; goals of 80% and 90% are out of reach.
**Status:** Unresolved

### Assistant | Language model accuracy is barely tested
**Issue:** Gemini has been tried on a handful of requests only, and Groq not at all; accuracy on officers' own wording is unknown.
**Supporting anomaly:** 10 distinct live requests to Gemini (2026-12-13); the first version missed the highway priority and a corridor until its instructions were extended.
**Status:** Unresolved

### Planning scope | ESCOM areas follow district-unit lines, and CESC is missing
**Issue:** An ESCOM area is a group of whole district units, not the ESCOM's own section outline; CESC cannot be planned as an area.
**Supporting anomaly:** Share of each area's sectioned premises inside the ESCOM: all four ≥ 98% (e.g. Uttara Kannada: 103 HESCOM, 2 MESCOM, 10 without a section). Chamarajanagara, Hassan, Kodagu, Mandya and Mysuru have 0 premises with a section (CESC not in S68).
**Status:** Partially resolved

### Planning scope | Town plans keep demand at the district unit
**Issue:** A town plan limits sites and coverage need to the town outline, but car-capacity shortfall and registrations stay at the surrounding district unit.
**Supporting anomaly:** No registrations by town are held. Hubballi-Dharwad town at ₹50 crore: 38 sites, 0 more people within 10 km (its settlements are already within reach); Mysuru town: 34 sites for ₹305 lakh, after which no need is left inside the outline.
**Status:** Unresolved

### Compare mode | Columns show headline figures, not the six Impact tiles
**Issue:** Each Compare Mode view shows its headline measures and the cross-view tables; the compact six-tile Impact view in the specification was not built.
**Supporting anomaly:** `renderImpact` needs the workspace's map, hover, sensitivity and companion-run context; one engine per view costs about 35 MB and 0.6 s, limiting views to 3.
**Status:** Partially resolved

### Assistant | Shared record has no user identity
**Issue:** The shared record says what was asked and confirmed, but not by whom; it exists only on the machine running the local server.
**Supporting anomaly:** `scripts/serve_local.py` has no login; entries carry time, request, provider, settings, confirmation and run only. From `dist/` or `file://` there is no server, so the record stays in the browser (last 60 exchanges).
**Status:** Unresolved

### Parameters | Python runs only the default plan for several browser settings
**Issue:** Portion 5 asks for backend integration of the adoption adjustment (7), assess-at (12) and vehicle categories (13); the Python pipeline still uses defaults for them.
**Supporting anomaly:** Python applies adoption 0.8/1.2 only in the requirement sensitivity table; `requirements.py` uses today's fleet; Python uses the fixed `segments.*.public_planning`. Parity is checked only at the default (156/156).
**Status:** Unresolved

### Forecast | Empirical interval method also moves the central forecast
**Issue:** The empirical method does not reconcile segments, so choosing it changes the P50 plan, not only the bands.
**Supporting anomaly:** At P50, pooled_level gives the same fleet, requirement, shortage dates and sites as pooled; empirical changes them (`tests/js/portion5_check.mjs`). The selector therefore stays visible at P50 while empirical is chosen.
**Status:** Unresolved

### Parameters | Infrastructure edit mode and assess-at audit not done
**Issue:** Portion 5 parameters 6 (map-based edit mode) and 12 (assess-at audit and Python integration) are not implemented.
**Supporting anomaly:** `supply.edits` remains a phase-1 list fed by map clicks; upgrade still adds exactly one DC car gun and commissioning one DC car + one LEV gun.
**Status:** Unresolved

### Demand | Retirement rate has no Karnataka evidence
**Issue:** The annual retirement rate is an assumption applied equally to every vehicle category; it lowers projected stock but cannot move site selection, whose weights use next-12-month registrations.
**Supporting anomaly:** No deregistration data by fuel or category are held. At 10%, the Dec 2027 fleet falls from 13.53 to 10.58 lakh and car demand from 2.49 to 2.01 lakh kWh/day; the requirement stays at 1,942 (norm-bound) and 610 sites stay selected.
**Status:** Unresolved

### Capacity | Queue waiting limit is a modelling assumption with a forced lower bound
**Issue:** The busy-hour wait limit drives practical capacity but has no Indian standard; 0% is excluded because it would give zero capacity.
**Supporting anomaly:** No queue or session data are held. The slider runs 1-100% (default 30%); at 1% practical capacity is close to zero and extra chargers rise steeply.
**Status:** Unresolved

### Parity | Python planner not run at 120 and 240 kW
**Issue:** New car-charger technology is compared between engines for costs and stage 4 only; site selection at 120/240 kW is browser-only so far.
**Supporting anomaly:** `variant_parity` compares per-category site costs and every unit's capacity and states at 120 and 240 kW; the browser plan falls from 610 to 440 and 127 sites, with no Python planner run to compare.
**Status:** Partially resolved

### Sites | Commercial host premises have no owner, footfall or parking data
**Issue:** S72 commercial candidates are ranked on coverage only; ownership is presumed from the premise type and no hosting interest is known.
**Supporting anomaly:** 855 OSM premises; 0 with a known owner, 0 with footfall, 0 with a parking capacity in vehicles usable as a site size. K-GIS commercial land use, ULB property data, mall/hotel directories and licensed POI or mobility data were not acquired.
**Status:** Unresolved

### Sites | Hotels and office parks never enter a default plan
**Issue:** Hotel and office-park parking is "access not confirmed", so these types add nothing unless unconfirmed premises are allowed or an officer records access and permission.
**Supporting anomaly:** Pool for hotels only = 0 and office parks only = 0 under `confirmed_only` (183 premises held as unconfirmed); with `plan.unconfirmed` both plan sites.
**Status:** Unresolved

### Sites | Commercial size thresholds are assumptions
**Issue:** "Large" hotels, supermarkets, retail areas and office parks are kept by mapped footprint or tags, with no source for the thresholds.
**Supporting anomaly:** 2,254 premises left out for lack of size evidence (hotel 1,246, supermarket 892, named retail 70, named park 21, motel 24, resort 1); footprint thresholds 2,000 and 5,000 m2.
**Status:** Unresolved

### Sites | Python planner outputs do not show premise type or hosting
**Issue:** Browser exports carry premise type, presumed ownership and hosting status; `outputs/prediction/*` files do not, and were not rebuilt after Portion 8.
**Supporting anomaly:** `outputs/prediction/portfolio.json` predates the Portion 8 code; only `outputs/dynamic/engine_bundle.json` was rebuilt (17:48). On 2026-12-14 `outputs/prediction/engine_summary.json` reports 612 sites and ₹4,999.882 lakh public for the efficiency portfolio, while the browser engine's default plan has 610 sites and ₹4,995.80 lakh (incl. ₹5.6 lakh field verification); the README quotes the 612 figure. Cause not established.
**Status:** Unresolved
