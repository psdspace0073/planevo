# Day 3 pre-implementation audit: infrastructure coverage and evidence gaps

**Scope:** Current Karnataka project files inspected before implementation. This audit defines the geographic limits of the Day 3 outputs; it does not establish a complete charger inventory or confirmed infrastructure shortage.

## Geographic resolution and legitimate joins

| Inputs | Actual resolution | Defensible use |
|---|---|---|
| S13 OCM interim site and connector tables | 386 Karnataka point records; source attributes and coordinates | Keep OCM records separate; attach a Census 2011 district only by the existing map builder's point-in-polygon operation. One retained OCM point falls inside the state outline but outside all 2011 district polygons. |
| S11 OSM charger inventory | 67 mapped elements with coordinates and OSM tags | Keep OSM records separate; reuse its existing point-in-polygon district check against the same Census 2011 polygons. No OSM operational-status field is recorded. |
| Census 2011 district polygons and S09 name cross-reference | 30 2011 district polygons; mapped to current LGD names with boundary notes | Count records by 2011 polygon, preserving the 2011 label and boundary caveat. Vijayanagar cannot be separated from 2011 Ballari. A point match describes the record coordinate, not service coverage. |
| S24 and S26 | Monthly registrations by Karnataka RTO; S26 contains 67 RTO codes from Jan 2022 through Sep 2026 | Display registration trends independently at RTO resolution. Registrations are flow, not active fleet stock. |
| S27 | All-fuel registrations by RTO and vehicle class; no fuel dimension | It cannot supply EV-by-class demand or a district demand surface. |
| S28 | Derived annual RTO and monthly statewide aggregates | Excluded from observed demand because the recreation sums blank input cells as zero. |
| S18/S19 BEE tables | Karnataka BEE charger entries and coordinate-grouped candidate sites | Not merged into OCM/OSM counts: row/group units are not confirmed unique operational sites, and the BEE reuse licence is unstated. |

## Comparisons not supported

- No authoritative RTO jurisdiction boundary or resolved RTO-to-district crosswalk is present. S26 RTO registrations cannot be spatially joined to charger counts by district. No demand-to-charger ratio is calculated.
- No unique-site reconciliation, verified operating status, common usable capacity measure, utilisation data, or complete inventory exists. No adequacy or shortage score is calculated.
- S27 cannot be joined with S24 to create battery-EV-by-vehicle-class observations because the tables are separate marginal datasets and S27 has no fuel field.
- A district with no S13/S11 record in these snapshots may still have infrastructure omitted from those sources. It is labelled an evidence gap for verification, not a confirmed shortage or a claim of no operational chargers.

## Indicators selected

1. Separate source-record totals for OCM and OSM, with source records explicitly not treated as unique physical stations.
2. OCM and OSM record counts by Census 2011 district, retaining unassigned records separately and flagging the 2011 boundary vintage.
3. Source-specific district concentration shares using only district-assigned records as each denominator.
4. Missing/nonblank counts for selected OCM and OSM attributes, preserving blank values as JSON `null` and keeping string zero distinct from missing.
5. Districts with no assigned record in either selected snapshot, labelled as dataset evidence gaps requiring verification.

## Interface disclosures

OCM status is crowd-sourced and not independently verified. OSM has no operational status in S11; its `capacity` tag counts vehicle places, not kW. OCM/OSM possible overlaps are proximity flags and remain separate. District counts use Census 2011 geometry, which predates current district changes. The displayed source counts and concentration are limited to the available snapshots and cannot be used to claim need, sufficiency, or operational availability.

The project has not verified the retrieval details or licence for the DataMeet Census 2011 district geometry. Review those terms before redistributing derived spatial products. OCM provider/licence fields are retained per record; OSM use must retain ODbL attribution and share-alike obligations.
