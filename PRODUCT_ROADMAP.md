# EV Infra Karnataka: future expansion scope and product roadmap

This roadmap lists capabilities that are planned but not yet built.

---

## Not for Current Implementation

These items are documented so that the next phase can start from an agreed method. They are **not** to be implemented now.

### A5: Charger count reliability and operational verification

**Reference.** Q-A5 in `OFFICER_QUESTIONS_AND_PRODUCT_GAPS.md` (the prompt cites page 4 of the PDF version, which is not in the repository): "How reliable is the charger count? How many are verified or working?" Priority P1; status partly answerable. Data request D-4 (operating status and uptime per charger) is blocked (register C10).

#### What exists today

| Information | Source | What it does and does not say |
|---|---|---|
| **Source grade per listed site** | Engine supply layer | A = seen in two or more independent sources (BEE + OCM/OSM, or OCM + OSM); B = BEE only; C = OCM or OSM only. **Evidence-confidence grade, not a probability and not operating status.** OCM may copy the BEE list, so A means a corroborated position, not proven independence. |
| **Lifecycle per site** | S48 site lifecycle | Strongest available evidence, e.g. listed, listed with rating, seen in two sources. No site is "operational": no installation, commissioning or uptime record exists for any listed site. |
| **Statewide operating shares** | S49 OMC answer: 2,039 of 2,400 Karnataka OMC stations operational, 1 Mar 2026; S50 BESCOM EV Mithra app: 166 of 310 available, 14 Jan 2025 | Point-in-time station shares reported by an operator and an app. Applied statewide as availability in the capacity model. **Not site-level and not time-weighted uptime.** |
| **Crowd status** | OCM `status` field | Crowd-sourced; not verified |
| **Counting units** | — | BEE rows are charger entries, not stations; MoP 6,097 / MHI 6,096 are statewide station counts; OSM capacity tags count vehicles, not kW |

**Not available:** individual-site operating status (verified working, not working or unknown), uptime history, and session or energy logs.

#### Proposed methodology (next phase)

1. **Verification criteria and evidence standards.** A site's status is set only from one of:
   - **E1, field inspection:** dated, geotagged photo of the charger plus a test session or operator confirmation at the visit;
   - **E2, operator telemetry:** an OCPP/OCPI status feed with timestamps, at least 30 days;
   - **E3, utility record:** an energised EV-tariff connection with metered consumption in the last billing cycle (ESCOM);
   - **E4, official programme record:** commissioning certificate (PM E-DRIVE, FAME, state schemes).

   One source of E1–E4 gives status "verified"; two independent sources give "verified (corroborated)". A listing alone stays "listed, unverified".
2. **Status classification.**
   - **Verified working:** status seen in the last 30 days.
   - **Reported down:** confirmed failure, with date.
   - **Decommissioned or never built.**
   - **Unknown:** listed, no evidence.

   These map onto the design system's evidence states (shape first, colour second: p.04, p.17). Unknown is never counted as zero or as working.
3. **Data sources and coordination.**
   - CPOs and OMCs: status feeds, site registers.
   - ESCOMs (BESCOM, MESCOM, HESCOM, GESCOM, CESC): EV-tariff connection lists with energisation dates and monthly kWh.
   - Transport Department and the State Nodal Agency: programme commissioning records.
   - BEE: the national list with a status field, if added.
   - The national roaming platform, if any.

   The data-request drafts in `reports/data_requests/` are extended with a status schema.
4. **Field verification.**
   - **Sample:** a stratified random sample by district unit × source grade × charger class, about 10% of listed sites in round 1. Prioritise sites the plan depends on: single points of failure, back-up targets, and corridor sites within DC spacing.
   - **Process:** a mobile form (site ID, GPS, photo, connector check, test-session result, operator present y/n). Visits are recorded with the inspector ID.
   - **Accuracy check:** a second-visit audit of 5% of the sample.
5. **Update frequency and audit trail.**
   - Telemetry: daily snapshot. Utility records: monthly. Field: each round, at least annually.
   - Each status change keeps the source, timestamp, evidence reference and the person or system, in an append-only status history (register C10).
6. **How verified results improve the charger count.**
   - Report counts as verified working / reported down / unknown with confidence intervals. The verified share in the sample is extrapolated by stratum, so the statewide figure is stated as a range, not a point.
   - The engine's availability parameter would move from statewide point-in-time shares to stratum-specific verified shares.
   - Site-level status would replace the listing weight for verified sites. The reliability gap type (today "unknown: verify first" for every unit) becomes measurable.

#### Dependencies

- Agreements with CPOs, OMCs and ESCOMs for data sharing.
- A field-verification budget. The engine's field-verification share (`plan.verifyShare`) already reserves money for checks in "verify first" units.
- A status-history store with an audit trail.

---

## Excluded from product scope (owner decision, Overhaul Portion 3, 2026-12-13)

These are excluded from implementation. They are not to be rebuilt as standalone features anywhere in the product. The underlying data and calculations stay where they already exist.

| ID | Question (officer document, Q-C, P1) | Decision | What remains |
|---|---|---|---|
| C4 | "How much money does the full requirement cost, with the central and state shares?" | **No dedicated central/state subsidy-share breakdown of the full requirement.** | The planner's PM E-DRIVE category split for the selected portfolio (A/B/C public shares, operator share) and the costing inputs stay as they are. |
| C5 | "Does the announced target (for example the 1,250 stations in the budget speech) meet the need? Where should those 1,250 go?" | **No separate announced-target adequacy view or feature.** It is handled by the general target-setting mode and plan comparison already in scope (`PORTION2_PRODUCT_SCOPE_SPECIFICATIONS.md`, section 1, items 2 and 4). | The 1,250 announcement marker in Impact T4 (shown as "announced only") stays. |
