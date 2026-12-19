# Data validity audit: EV Infra Map India (Karnataka pilot)

Date: 30 Oct 2026 · Branch `feature/ka-ev-registrations` at `213cf95` · Auditor: Claude Code (automated checks plus reading of files)

**Scope.** This is a read-only audit of the repository's data layer, plus one approved new VAHAN pull (Phase A).
- No existing file was changed.
- New files are only in the allowed folders: `src/evinfra/validation/`, `tests/validation/`, `docs/audits/`, `data/raw/vahan/` and `data/interim/validation/`.
- Nothing was committed or pushed.

**Evidence labels.** Every number below is one of:
- **V** (Verified: read from a file or source; the path or URL is given);
- **D** (Derived: calculated; method given);
- **A** (Assumption);
- **U** (Unknown).

The recomputed values are in `data/interim/validation/*.json|csv`. The functions that produce them are in `src/evinfra/validation/`.

---

## 1. Ten highest-impact problems

Ranked by their effect on recommended sites or reported numbers, not by how easy they are to fix.

| # | Rank | Problem | Evidence | Effect on outputs |
| --- | --- | --- | --- | --- |
| 1 | **P0** | **The site ranking ignores demand.** Candidates are sorted only by distance to the nearest listed car-compatible charger. | `build_karnataka_planning_slice.py:317` `out.sort(key=lambda r: (-float(r["nearest_e4w_charger_km"]), r["osm_id"]))` (V) | Every recommended site. Rank 1 is Hunsur, whose office (KA45) registered **10** battery-EV cars in 2025, against **781** at Mysuru West (KA9) (V, `outputs/reports/planning_slice/rto_served_bev.csv`). The method picks the most isolated places, not the most used. |
| 2 | **P0** | **No charger has an operating status.** 0 of 8,246 BEE rows (V, S18 `operational_status` empty); OSM has no status. Every listed charger is treated as present. | `data_check_results.json` → `operating_status_filled: 0` (V) | Candidates near listed but dead chargers are wrongly rejected, so gaps are understated. Any "chargers per district" figure counts listings, not working chargers. |
| 3 | **P1** | **The official Karnataka charger figures use different definitions and dates,** and two cited figures were wrong or unverified (see §6). | MHI primary source RS 3910 (27 Mar 2026): **2,400** OMC stations installed, **2,039** operational (V). 6,805: no primary source found (U) | A single "Karnataka has N chargers" number is wrong without its definition. The 6,805 figure (cited in the checklist and changelog) cannot be used as verified, and its reported date (31 Mar 2026) conflicts with a 29 Jul 2026 date in other reports. |
| 4 | **P1** | **Unknown compatibility blocks candidates in the slice's only scenario.** This is stricter than R4-15, where unknown counts as compatible only in the high scenario. | `build_karnataka_planning_slice.py:270` `blocking = [c for c in chargers if c["e4w"] != "confirmed_not"]` (V) | In Mysuru, 22 of 147 candidates are rejected by the 1 km rule (V). **2 of them** (both in Mysuru city) have no *confirmed* car charger within 1 km and are blocked only by "unknown" chargers (D, recomputed from S18/S11 with the slice's own functions). Under R4-15's low and central scenarios they would be eligible, and city sites are exactly what the current ranking lacks. |
| 5 | **P1** | **The slice has no low, central or high scenarios,** so R4-15 cannot be applied at all. Capacity (kWh/day) is not computed. | `proposal.csv` column `capacity_kwh_day_low_central_high` = "not computed" (V) | No capacity adequacy and no unmet-demand figure. Site cards show listed counts only. |
| 6 | **P1** | **Demand is one year of new registrations (a flow) by registering office,** not the active fleet. | `configs/planning_slice_parameters.json` `reference_year: 2025` (V); S30 §3.3 lets applications go to any office (V, earlier register) | The unit screen (Mysuru 35.4 against Dakshina Kannada 28.3 and Bengaluru Urban 28.1) ranks offices by 2025 sales, not by vehicles in use. A cumulative 2022–Sep 2026 table is now in `data/interim/validation/s35_cumulative_bev_rto_class_2022_2026.csv` (D), labelled as an upper bound, not stock. |
| 7 | **P1** | **Unbranded fuel stations default to subsidy category C.** | 45 of 60 category-C candidates have no brand or operator tag; 3 of the 7 selected sites are unbranded category C (V/D, `data_check_results.json`). 1,046 of 2,273 OSM fuel stations statewide are unbranded (V) | Public cost per site is ₹4.832 lakh (C) against ₹9.907 lakh (B). If an unbranded PSU outlet is category B, public cost is understated by ₹5.075 lakh per site (D). KA-SLICE-01 ("Bharath Petrol bunk") is likely affected (A). |
| 8 | **P1** | **The evidence package cannot be reproduced from tracked files.** Claim E15 depends on the untracked file `data/manual inspection reports/.../karnataka_bee_station_records_extracted_stage3.csv`. | Isolated rebuild: 54 of 56 derived files are byte-identical. `claim_register.csv` and `audit.json` differ, and the builder exits 1 (V, `rebuild_check.json`) | A teammate cannot regenerate the committed claim register. |
| 9 | **P2** | **The BEE list holds many co-located and near-duplicate rows,** concentrated in Bengaluru Urban. | 2,632 rows share 456 coordinate points (largest groups 178, 161, 155). 2,498 distinct points are within 50 m of another point of the same operator. 77.2% of located rows and 72.5% of sites are in Bengaluru Urban (V/D) | Row and site counts overstate distinct physical locations. District charger counts and charger-per-registration ratios inherit this. |
| 10 | **P2** | **Cars and cabs are merged in the slice.** MOTOR CAR + MOTOR CAB + MAXI CAB form one "e-4W" group, although S35 keeps them separate. **This is a code defect, not a data gap.** | `configs/planning_slice_parameters.json` line 10 (V); S35 classes separate (V) | 1,606 of 21,174 (7.6%) 2025 "e-4W" registrations are cabs (D). Bengaluru Urban moves from 3rd to 4th in the unit screen; the selected unit and all 7 sites are unchanged (D, in-memory rerun). |

**Other findings** (lower impact):
- §4: register and licence gaps.
- §3: the existing VAHAN fetcher no longer works with the dashboard.
- §7: battery-swap records sit in the OSM charger set.
- §7: CHAdeMO label case variant.
- §7: 14 invalid coordinates.
- §2: stale ADR-001 title.

---

## 2. Repository map and geography consistency

**Repository map.** 651 files (excluding `.git`, `.venv` and caches), listed with size and modification time in `data/interim/validation/repo_inventory.csv` (V). By area:

| Area | Files | Notes |
| --- | --- | --- |
| Root | 9 | `README.md`, `PROJECT_RULES.md`, `CLAUDE.md`, `GEMINI.md`, `pyproject.toml`, three `_*.txt` inventories (untracked) |
| `configs/` | 4 | Source register, RTO crosswalk, slice parameters, slice sensitivity |
| `docs/` | 18 | ADR-001; reference (Rev3 report, CHANGELOG_Rev4, checklist, MIH PDF); research; submission |
| `src/` | 39 | `evinfra/` (analysis, ingestion, scoring, validation), `queries/`, egg-info |
| `tests/` | 12 + 3 new | `tests/unit/`, new `tests/validation/` |
| `data/raw/` | 482 before this audit + Phase A | 42 S25 PDFs, 355 S29 exports, other register files |
| `data/processed/` | 33 | S09–S35 derived tables |
| `data/interim/` | 3 + validation | S16 national BEE rows |
| `outputs/reports/` | 14 | Evidence package, planning slice |

**Geography.** I searched every text file outside `data/` for Telangana, TGREDCO, TGSPDCL/TGNPDCL, "TS-", "TG-", Hyderabad, and for Karnataka, BESCOM and Mysuru (`geography_mentions.csv`, V).
- **No code, config, test or output treats Telangana as the pilot.**
- Telangana mentions remain in:
  - `docs/reference/EV_Infra_Green_Mobility_AI_Challenge_Deep-Scan_Report_Rev3.md` (53 lines; historical base report, unchanged by design);
  - `docs/decisions/ADR-001-geography.md` (11);
  - `docs/reference/CHANGELOG_Rev4 (6).md` (5, all labelled history);
- **Stale text (P2):** the ADR-001 title (line 1) and its decision bullet (line 19) still say "Telangana is a future expansion geography". Its own amendment (lines 52–65) withdraws that.

---

## 3. VAHAN data

### 3a. What we have

| File (register) | Level | Period | Classes / fuel | Flow or stock | Notes |
| --- | --- | --- | --- | --- | --- |
| S01 `S01_..._2022-2026.csv.csv` | State | Calendar years 2022–2026 | ELECTRIC(BOV), PURE EV, Total | Flow | BOV + PURE EV = Total in every row (V), so no double count. The label shifts from BOV to PURE EV in 2024 (2023: 1 PURE EV; 2025: 155,459) (V). Any single-label series breaks in 2024 |
| S24 (India Data Portal) | RTO × fuel × month | Jan 2022 – Sep 2026, 57 months | 25 fuel labels incl. Electric(BOV), Pure EV, Plug-in Hybrid EV, Strong Hybrid EV | Flow | 36,198 Karnataka rows (V). RTO codes `KA` + 1–2 digits, not zero-padded (V) |
| S27 (India Data Portal) | RTO × class × month, **all fuels** | Jan 2022 – Sep 2026 | 66 classes; MOTOR CAR, MOTOR CAB, MAXI CAB and LUXURY CAB separate (V) | Flow | 58,773 Karnataka rows. **Already the Phase A denominator** for 67 offices (see 3b) |
| S29 (old VAHAN dashboard) | Office × class × month | 2022–2026 | Battery-EV (BOV + PURE EV filter); 8 all-fuel gap files; state fuel and class files | Flow | 355 exports; all hashes match their batch manifests (V) |
| S35 (derived from S29) | RTO × class × month | Jan 2022 – Sep 2026 | Battery-EV, 24 classes; cars and cabs **separate** | Flow | 14,445 rows, 66 offices with any battery-EV registration. No bad codes, negatives or duplicate keys (V). Zero cells are omitted by design |
| S26, S28, S32 (derived) | RTO / state × month | 2022–2026 | From S24, S25 | Flow | Covered by the existing pipeline tests |

**Confirmed facts:**
- **S35's source is the old dashboard.** It is built by `build_ka_ev_class_rto_month.py` from S29 job `bev_class_month`.
- **The dashboard applies the battery-EV filter as one union** (fuel codes 4 + 23), so BOV and PURE EV cannot be separated in S35.
- **The dashboard revises recent months.** The new KA45 2025 export differs from the 26 Oct one in 2 of 381 cells, by 1 (V).
- **Hybrids are excluded** from S35 and the slice (V: fuel filter); they are present only in S24.
- **The car/cab merge is a code defect, not a data gap** (problem 10).

**Other checks:**
- **Spikes:** 135 RTO-class-months have a count at least 30 and above 3× the median of the 3 months on each side (rule chosen for this audit). Examples: KA3 M-CYCLE/SCOOTER Mar 2024: 2,042 against median 593; KA3 MOTOR CAB Mar 2024: 252 against 35 (V, `vahan_check_results.json`). Many fall in March, the end of the financial year (A: purchase timing, not errors).
- **RTO totals against the state:** S35 monthly sums against S28 (from S24) agree in 35 of 57 months. The differences are at most 124, net +783 over the period. These are two sources at different retrieval dates, documented as revisions in S32 (V/D).

### 3b. New data obtained (Phase A)

**Access check (30 Oct 2026, V):**
- No robots.txt on vahan.parivahan.gov.in (307 to the homepage), parivahan.gov.in (404) or analytics.parivahan.gov.in (404).
- The website policies contain no clause on automated access.
- The data-sharing policy states that aggregated data is shared "through public dashboards".
- The copyright policy requires permission before reproducing content. So raw files stay in git-ignored `data/raw/vahan/`.

**Fetcher breakage (P2, V).** The JSF component IDs changed between 26 and 30 Oct:
- state select `j_idt37` → `j_idt36`;
- value type `j_idt27` → `j_idt28`;
- refresh `j_idt68` → `j_idt66`.

`src/evinfra/ingestion/fetch_vahan_dashboard.py` hard-codes the old IDs and now fails with "no Karnataka offices listed". The new wrapper `src/evinfra/validation/fetch_vahan_allfuel_phase_a.py` reads the IDs from the page instead. It also:
- spaces requests ≥ 2 s apart;
- stops on any error page, CAPTCHA or unexpected HTML, with no retries;
- resumes from its manifest.

**Validation of the wrapper.** KA45 2025 was fetched first and compared with the 26 Oct export: 379 of 381 cells are identical (V).

**Phase A result: PARTIAL, 214 of 340 exports (V).**
- **Coverage:** 43 offices complete for 2022–2026 (KA1–KA4, KA10–KA47, and KA48 for 2022–2025).
- **Retrieved:** 2026-10-30T02:14:38Z to 02:49:51Z.
- **Why it stopped:** Claude Code stopped the background run because the machine was critically low on memory. The pull itself raised no error and hit no block or CAPTCHA (`data/interim/validation/vahan_phase_a_run.log` ends on KA48_2025). It was **not restarted**, per the stop notice.
- **Remaining:** 126 exports (KA48 2026, KA49–KA71, KA5–KA9, KA99). Rerunning `python src/evinfra/validation/fetch_vahan_allfuel_phase_a.py` resumes from the manifest.

**Files.** `data/raw/vahan/vahan_dashboard_ka_allfuel_class_month_2022-2026/`:
- 214 `.xlsx` files;
- `manifest.json` (SHA-256 `6c16612b…74dc`): per file the URL, office, year, retrieval time, SHA-256 and bytes;
- `provenance.csv` (SHA-256 `b7aeb9a8…6e65`, 214 rows): adds the filter string and sheet row count.

All 214 file hashes match the manifest (V).

**Checks on the 214 files** (`vahan_check_results.json`, V):
- 62,625 office × class × month rows up to Sep 2026.
- No bad RTO codes, negatives or duplicate keys. Every file has 12 months, except KA48 2026, which is not fetched.
- **Battery-EV ≤ all-fuel in every S35 cell** for the fetched office-years. This also confirms that the filtered and unfiltered pulls are consistent.
- **Against S27 (India Data Portal), same office-years:**
  - 36,346 of 38,849 cells are identical (93.6%).
  - Of the 2,503 differing cells, 2,360 are within ±5 (revisions).
  - 227 cells are present only in Phase A: the known S24/S27 gaps for **KA45** (Jan–Jul 2026; for example M-CYCLE/SCOOTER 571–686 a month) and **KA16 April 2026**, which S27 lacks entirely (already recorded in `S28_summary.json`). The Phase A total for KA16 April 2026 is **3,560**, equal to S24 (V).
  - Net difference +16,210 on 5.78 million registrations (D).
- **Conclusion:** Phase A reproduces S27 for the offices fetched and fills its gap months. S27 already holds the all-fuel denominator for 67 offices, so finishing Phase A mainly adds KA46, KA57 and KA99 coverage plus an independent cross-check.

**India Data Portal** (CKAN API, 30 Oct, V):
- Package `vehicle-registrations` (ODC-BY) has resources by Norm, Maker, Fuel Type, Vehicle Category and Vehicle Class, last modified 23 Oct 2026. S24 and S27 were taken from it on 25 Oct, so they are current.
- No resource combines class and fuel, so **no IDP file can give RTO × class × fuel**. Nothing new was downloaded.
- Package `vahan-vehicle-registrations` has licence "notspecified" and no download URL (as register S14).

**Parivahan Analytics:** CAPTCHA present (V). Manual steps are in `docs/audits/VAHAN_manual_download_steps.md`, including the active-fleet snapshot and the page's District filter, whose meaning is Unknown.

**Dataful:** not used; not needed.

**Phase B** (not pulled; your decision):
- Hybrids 2022–2026: 340 exports (~1,300 requests, ~50–70 min at 2 s).
- 2020–2021 all-fuel and battery-EV: 272 exports (~1,050 requests).

### 3c. Cumulative registrations (D)

`data/interim/validation/s35_cumulative_bev_rto_class_2022_2026.csv` gives the S35 sum per RTO × class, Jan 2022 – Sep 2026. Each row is labelled "cumulative registrations since 2022, an upper bound on active fleet, not stock". It is not a fleet: it excludes pre-2022 vehicles and ignores vehicles scrapped, moved or deregistered.

---

## 4. Source register completeness

Every file under `data/raw/` was hashed (SHA-256); results are in `data/interim/validation/raw_vs_register.csv` (V).

| Check | Result |
| --- | --- |
| Raw files (before Phase A) | 482 |
| SHA-256 mismatch against register or batch/sidecar manifest | **0** |
| Files whose hash is only in a batch manifest, not the register row | S25 (42 PDFs), S29 (355 exports): the register points to the manifests |
| Files with no register ID prefix | `district_boundaries/datameet maps master Districts-Census_2011.zip` (it is S20; hash present in the S20 row) and `.gitkeep` |
| Double extensions | `S01_..._2022-2026.csv.csv`, `S03_..._2025.pdf.pdf`, `S04_..._area.xlsx.xlsx` (reported, not renamed) |
| Register `local_filename` does not match the actual name | S01, S03, S04: the register lists single extensions, the files have double extensions |
| File present but not named in the register | `S15_bee_website_copyright_policy_2026-10-26.html` (hash only in its sidecar manifest) |
| Empty row or feature count | S04, S21, S25, S28, S30–S34 |
| Not acquired (no file, by design) | S13 (Open Charge Map, API key), S14 (IDP package without download) |
| Licence not recorded or verified | S04 "NOT RECORDED"; S07 "NOT STATED" (CKAN licence blank); S20 "NOT VERIFIED"; S03, S17, S34 "reuse terms not checked/stated" |

---

## 5. Validity results by dataset

32 new tests pass, none skipped. The Phase A tests run on the 214 exports present. Tests named `test_detects_*` pin known defects: they pass while the defect exists.

| Dataset | Test (in `tests/validation/`) | Result | Counts (V unless marked) |
| --- | --- | --- | --- |
| S16 / S18 / S19 BEE | `test_bee_counts_are_rows_not_stations` | PASS | National 39,641 rows / 29,117 coordinates. Karnataka 8,246 rows / 6,069 coordinates / 6,150 station keys / 6,056 sites |
| S18 | `test_karnataka_invalid_coordinates_are_flagged_not_used` | PASS | 14 invalid (8 outside polygons incl. (30.12, 96.12); 6 lat = lon; 2 with longitude ≈ 7.5); 0 at (0,0); all excluded from district assignment |
| S18 | `test_no_bee_row_claims_an_operating_status` | PASS | 0 of 8,246 have a status |
| S18 | `test_detects_connector_label_case_variants` | PASS (defect) | "CHAdeMo" ×11 and "CHAdeMO" ×1; "LEV AC Charge point" and "LEV AC Charge Point" |
| Slice | `test_detects_slice_misclassifying_upper_case_chademo` | PASS (defect) | 1 CHAdeMO row becomes "unknown" |
| S11 OSM | `test_detects_battery_swap_records_in_charger_set` | PASS (defect) | 11 swap records (8 Honda e:swap, car "confirmed not"); 3 with car "unknown", which therefore block slice candidates (all in Bengaluru Urban, so no effect on Mysuru) |
| S18 | `test_bengaluru_urban_dominates_listed_rows` | PASS | 6,352 of 8,232 located rows (77.2%) |
| S06 / S20 | `test_lgd_vs_census_districts` | PASS | 31 LGD vs 30 Census 2011 polygons; Vijayanagar has no Census code (in 2011 Ballari); 0 open rings in 60 rings |
| Crosswalk | `test_crosswalk_maps_every_rto_without_splits` | PASS | 67 RTOs, 0 unmapped, 29 units; combined units Kolar + Chikkaballapura (4 RTOs) and Ballari + Vijayanagar (2); no RTO split |
| S20 | `test_point_in_polygon_gives_one_district` | PASS | First 500 valid points: each in exactly one polygon (`assign_points` raises on overlap) |
| S04 / S09 | `test_census_totals_reconcile` | PASS | District sum 61,095,297 = S04 state total; rural + urban = total for all 30 districts |
| S09 | `test_s09_matches_dictionary_and_has_no_zero_filled_gaps` | PASS | 51 columns match the dictionary. No "%" column above 100; sex ratio is per 1,000, as documented. 7 NFHS columns are entirely blank (missing rounds). Zeros only in the OSM charger counts (true zeros) |
| S08 | `test_mission_antyodaya_is_not_used_as_road_network` | PASS | `ma2020` not referenced in the slice. Register S08: rural villages only |
| S05 / S23 | `test_s05_is_points_and_s23_has_lines` | PASS | **S05 is 31,883 points (centres), unusable for travel time or corridors.** S23 has 82,920 LineStrings; 615 ways tagged NH-275 |
| S23 / slice | `test_detects_unbranded_candidates_defaulting_to_category_c` | PASS (defect) | See problem 7 |
| Policy | `test_category_c_gets_no_equipment_subsidy_and_benchmark_split` | PASS | Category C EVSE share 0; B 80% / 70%; **category A not modelled**; ₹13.29 lakh = 6.04 upstream (grid works) + 7.25 EVSE |
| Selection | `test_detects_distance_objective_and_non_binding_budget` | PASS (defect) | Distance objective; budget binds only in V6 and V7 |
| VAHAN | `test_vahan_checks_unit.py` (6 tests), `test_vahan_data.py` | PASS / SKIP | See §3 |

**Further charger checks** (V/D, rules stated):
- **District-centroid snaps:** 9 rows lie within 200 m of the Bengaluru Urban polygon centroid (rule: within 200 m of the area-weighted centroid of a Census 2011 polygon). These are flagged, not proven wrong.
- **Coordinate precision:** every valid row has exactly 6 decimals.
- **District check:** stated district and polygon district disagree for 247 rows; 19 agree only before the 2021 split.
- **Cross-source:** 13 OSM records lie within 50 m of a BEE row; 5 of them also match on operator (Ola, Tata Power, Ather, Jio-BP/Reliance BP). One Honda e:swap point lies 31 m from a UJOY BEE row (A: different services).
- **Access tags (OSM):** 52 unknown, 9 public, 6 restricted. Only 1 OSM element has `opening_hours`.
- **Connector standards (S18 labels as published):**
  - LEV AC 5,398
  - Bharat AC-001 1,104
  - CCS-II 371
  - Type-II AC 349
  - CCS 325
  - LEV DC (IS-17017-2-6) 254
  - LEV DC (IS-17017-2-7) 166
  - Bharat AC 110
  - **Bharat DC-001 (GB/T-based) 104**
  - Combo CCS-II + CHAdeMO 29
  - LEV DC 24
  - **CHAdeMO 12**

  GB/T and CHAdeMO are flagged as obsolete for current cars (A). Which IS-17017 part corresponds to LECCS was not verified (U).

---

## 6. Charger total reconciliation, Karnataka

| Figure | Date | Publisher / source | Definition | Evidence grade |
| --- | --- | --- | --- | --- |
| 8,246 rows · 6,069 coordinates · 6,056 sites | Data till 26 Oct 2025 | BEE location-wise list (S15 → S18 / S19) | Charger entries (one row per charger entry), installed and listed; not stations; no status | V (repo) |
| 6,097 | Not stated in file | MoP annexure, PIB (S03, repo copy, primary) | Public charging stations installed | V (repo) |
| 6,096 (751 fast, 5,345 slow) | Answered 16 Dec 2025 | MHI, Lok Sabha (S17) | EVCS installed during the last five years | V (repo) |
| **2,400 installed · 2,039 operational** | As on 01.03.2026 (answered 27.03.2026) | MHI, Rajya Sabha unstarred Q 3910, annexure; https://www.heavyindustries.gov.in/sites/default/files/2026-03/rsauq3910.pdf (SHA-256 `8fb4b297…f962`, read 30 Oct 2026; not added to `data/raw/`) | EV PCS installed and operationalised **by Oil Marketing Companies only**, FY20-21 to FY25-26 | V (primary, not in repo) |
| 6,805 | Reported as 31 Mar 2026 **and** as 29 Jul 2026 (conflict) | Reported in news as an MHI Rajya Sabha reply of 7 Aug 2026 (e.g. electricalmirror.net, entrepreneurindia.com); no primary document found in 3 searches | Reported "EV charging stations installed", basis BHEL information; public-only not stated | **U (reported, unverified)** |
| 5,871 (4,503 in Bengaluru Urban) | Mid-Aug 2025 | Deccan Herald, quoting BESCOM's Managing Director: https://www.deccanherald.com/amp/story/india%2Fkarnataka%2Fbengaluru%2Fbescom-sets-up-ev-battery-swapping-station-20-more-on-way-3683309 | "EV charging stations" (definition not stated) | Reported in news, quoting BESCOM; not an official document (seen through search results; article page not opened) |
| 67 | OSM extract 25 Oct 2026 | OpenStreetMap (S10 / S11) | Mapped elements, any access | V (repo) |

**Reading.** The figures measure different things:
- charger entries (BEE);
- stations installed over five years (MoP, MHI);
- OMC-only stations (RS 3910);
- an undefined total (BESCOM, 6,805).

None of the differences shows an error. Each is a definition or date difference until proven otherwise. The 4,503 Bengaluru Urban stations (BESCOM, news) and the 77% BEE row share in Bengaluru Urban point the same way (D).

---

## 7. Policy, cost and selection findings

- **Subsidy rules are applied in one place:** `build_karnataka_planning_slice.py:325` (`subsidy = share["upstream_share"] * up + share["evse_share"] * eq`) with shares from the config.
  - Category C equipment is **not** subsidised (EVSE share 0.0), which matches S34 §6 Table 2.
  - Category A (government premises, free public access: 100% upstream + 100% EVSE) is not modelled, so government sites are never candidates.
- **₹13.29 lakh = ₹6.04 lakh upstream (grid-side works, up to 50 kW) + ₹7.25 lakh EVSE (CCS-II 50 kW).** Both are BEE benchmarks from Aug 2022 (S34 §7). The ₹7.25 lakh equipment benchmark is used as stated. The total is **not** an equipment cost: it includes grid works.
- **Objective:** distance to the nearest car-compatible-or-unknown listed charger (problem 1).
- **Budget:** binds only when lowered to ₹25 lakh or when the one-per-town limit is removed (`docs/submission/planning_slice/sensitivity.csv`).
- **Unknown connectors:** two separate P1 findings, as requested.
  - **(a)** The slice has no low, central or high scenarios, so R4-15 cannot be applied (problem 5).
  - **(b)** Unknown compatibility blocks candidates in its only scenario, which is stricter than R4-15 (problem 4).
- **Demand:** one year (2025) of new registrations; not the active fleet (problem 6).

---

## 8. Proposed changes (not applied)

1. **Selection objective (P0):** add a demand term inside the unit (for example the registrations of the nearest office's town, or population). Report a demand-weighted variant alongside the coverage variant.
2. **Operating status (P0):** label every charger "listed, status unknown" in all outputs. Plan a sample status check or operator data.
3. **Scenarios (P1, finding a):** add low, central and high charger weights per R4-15 to the slice, together with frozen d, H and confidence parameters (checklist Part I).
4. **Unknown compatibility (P1, finding b):** in the low and central scenarios, do not let "unknown" chargers block candidates. Let them block only in the high scenario, as R4-15 says.
5. **Car/cab split:** set `served_vehicle_type.vahan_classes` to `["MOTOR CAR"]`, and report cabs (MOTOR CAB, MAXI CAB, LUXURY CAB) as a separate fleet group.
6. **Category inference:** keep "unknown" as a third category for unbranded stations and show both the B and C cost. Add category A sites (government premises, from OSM amenities) as candidates.
7. **Compatibility matching:** case-fold `charger_type` before matching. Exclude `battery_swapping=yes` records from plug-in charger sets.
8. **Reproducibility:** either commit or register the Stage 3 CSV that claim E15 uses, or make E15 static text that does not need the file.
9. **Fetcher:** update `fetch_vahan_dashboard.py` to discover component IDs from the page, as the wrapper does.
10. **Register:**
    - Fix `local_filename` for S01, S03 and S04 (double extensions), or rename the files with a documented provenance note.
    - Add row counts where empty.
    - Record licences for S04, S07 and S20.
    - Add the proposed rows below.
11. **Docs:**
    - Retitle ADR-001 and update its decision bullet.
    - Replace "6,805 (MHI, 31 Mar 2026)" in the checklist and changelog with "6,805 (reported, unverified; date conflict)" and add RS 3910 (2,400 / 2,039, OMC only).
    - Keep 5,871 as "reported in news, quoting BESCOM".
12. **Roads:** use S23 lines, not S05 points, for any corridor or travel-time work.

**Proposed register rows (not written):**

| Proposed ID | Dataset | URL / location | Retrieved | Licence | SHA-256 | Rows | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S36 | VAHAN dashboard, Karnataka all-fuel registrations by office × vehicle class × month, 2022–2026 (Phase A) | https://vahan.parivahan.gov.in/vahan4dashboard/vahan/view/reportview.xhtml; files in `data/raw/vahan/vahan_dashboard_ka_allfuel_class_month_2022-2026/` | 2026-10-30T02:14:38Z – 02:49:51Z | Parivahan copyright policy: reproduction needs permission from the Web Information Manager | per file in `manifest.json` (manifest `6c16612b4aa1e52924b6ce8f3886844672242531d200c984ea255d1458e874dc`) | 214 files; 62,625 rows to Sep 2026 | partial (214/340) |
| S37 | MHI, Rajya Sabha unstarred Q 3910, 27.03.2026, annexure: state-wise EV PCS installed and operational by OMCs as on 01.03.2026 | https://www.heavyindustries.gov.in/sites/default/files/2026-03/rsauq3910.pdf | 2026-10-30 | Government of India publication; reuse terms not checked | `8fb4b297de27d7b30ab47ac17da8a62de51a854cf2c5c42ff9e18c170dafd962` | 1 PDF (Karnataka row: 2,400 installed, 2,039 operational) | verified (read), **not yet copied to `data/raw/`** |
| S38 | Deccan Herald, mid-Aug 2025, quoting BESCOM MD: 5,871 EV charging stations in Karnataka (4,503 Bengaluru Urban) | https://www.deccanherald.com/amp/story/india%2Fkarnataka%2Fbengaluru%2Fbescom-sets-up-ev-battery-swapping-station-20-more-on-way-3683309 | 2026-10-30 (via search results) | News article | — | — | reported in news, not official |

---

## 9. Commands run and outputs

Every command ran from the repository root with `.venv\Scripts\python.exe -P`. Full outputs are in `data/interim/validation/`.

| Command | Result |
| --- | --- |
| `git status --short` (start) | Only the 4 known untracked items: `_project_files_clean.txt`, `_repo_file_inventory.txt`, `_repo_file_inventory_all.txt`, `data/manual inspection reports/` |
| `pytest -v` (before any new file) | `162 passed in 11.42s` (`pytest_baseline.txt`) |
| `ruff check src tests` (before) | `All checks passed!` (`ruff_baseline.txt`) |
| `curl` robots.txt on vahan, parivahan and analytics hosts | 307 / 404 / 404: no robots.txt |
| `curl` parivahan.gov.in website, content and hyperlink policies, data-sharing policy PDF | Copyright needs permission to reproduce; no automated-access clause; aggregated data shared via public dashboards |
| `python src/evinfra/validation/fetch_vahan_allfuel_phase_a.py --limit 1` (first try, before the wrapper had its own loop) | `STOPPED: DashboardError: no Karnataka offices listed` (component IDs changed); no file fetched |
| Same, after the fix, `--limit 1` then `--limit 4` | KA45 2022–2026 fetched; KA45 2025 equals the 26 Oct export in 379 of 381 cells |
| Same, full run (background) | 214 of 340 exports, then stopped by Claude Code for low system memory (not restarted) |
| `python src/evinfra/validation/fetch_vahan_allfuel_phase_a.py --provenance` | `provenance.csv`, 214 rows |
| `python src/evinfra/validation/repo_scan.py` | 651 files inventoried; register comparison, 0 hash mismatches |
| `python src/evinfra/validation/rebuild_check.py` | 12 builders run in an isolated copy; 54 of 56 outputs byte-identical; evidence package exits 1 without the untracked Stage 3 file |
| `python src/evinfra/validation/vahan_checks.py` | `vahan_check_results.json`, `s35_cumulative_bev_rto_class_2022_2026.csv` |
| `python src/evinfra/validation/data_checks.py` | `data_check_results.json` |
| CKAN `package_show` on ckandev.indiadataportal.com (2 packages) | See §3b; indiadataportal.com returned HTML, not the API |
| `curl` analytics.parivahan.gov.in public report (1 load) | HTTP 200; CAPTCHA fields present |
| `curl` MHI rsauq3910.pdf and rsauq3911.pdf | HTTP 200; read with pdfplumber in a scratch folder |
| Web searches: 3 for 6,805, 1 for BESCOM 5,871 | See §6 |
| `pytest -v` (final) | `194 passed in 31.90s` (`pytest_final.txt`) |
| `ruff check src tests` (final) | `All checks passed!` (`ruff_final.txt`) |
| `git status --short` (end) | See the end of this report |


**Final `git status --short` (30 Oct 2026):** no tracked file is modified. New untracked items (all in allowed folders): `docs/audits/`, `src/evinfra/validation/` (5 files: `data_checks.py`, `fetch_vahan_allfuel_phase_a.py`, `rebuild_check.py`, `repo_scan.py`, `vahan_checks.py`) and `tests/validation/` (3 files). Git-ignored new data: `data/raw/vahan/` (214 exports, manifest, provenance) and `data/interim/validation/`. The 4 earlier untracked items are unchanged.
