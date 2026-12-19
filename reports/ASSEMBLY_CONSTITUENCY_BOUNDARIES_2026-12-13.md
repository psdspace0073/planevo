# Assembly Constituency boundaries (S70)

**Date:** 2026-12-13. Owner-authorised acquisition (Portion 3).

## Source

| Item | Value |
|---|---|
| Publisher | Karnataka State Remote Sensing Applications Centre (KSRSAC), K-GIS portal, Government of Karnataka |
| File | https://kgis.ksrsac.in/kgisdocuments/PDF_KML_SHP/ACBoundary/AC_Boundary_SHP.zip (linked from https://kgis.ksrsac.in/kgis/downloads.aspx) |
| Retrieved | 2026-12-13T03:56:48Z |
| SHA-256 | `6308edef2d321119226aca3f7ed1fcf194a3b137f1dfe6abe75a2b8a13590de4` |
| Vintage | layer created 2018-04-02, exported 2020-09-18, packaged 2021-12-22 |
| Delimitation | not stated in the file. 224 constituencies in 28 parliamentary constituencies, numbered as in the 2008 delimitation |
| Licence | **free, but non-commercial only**: "Under no circumstances data will be used for any commercial purposes by anyone." Not for legal use; no accuracy warranty; redistribution not addressed |

The terms page is kept in `data/raw/` with its own hash.

**Why this source:** it is the only official download found. The alternative, DataMeet's community layer (CC BY 2.5 India), has a more open licence, but its own page reports wrong or missing constituency names.

## Validation

| Check | Result |
|---|---|
| Completeness | 224 of 224, codes 001–224 once each; no blank attribute; no duplicate name |
| Identifiers | every source attribute kept, including the Kannada names |
| Geometry | all 673,395 vertices kept; reprojected from UTM 43N (EPSG:32643) to WGS 84; worst round-trip error 0.15 mm |
| Area | recomputed areas equal the source's own area field |
| Topology | 0 self-crossings, 0 open rings, no measurable overlap, no uncovered hole. Total 191,852 km² |
| Alignment with Census 2011 districts | the 30 K-GIS district codes match the 30 districts one to one; 223 of 224 constituencies lie mainly in their stated district; median share 99.4% |
| Alignment with the street base map | checked by eye at state and district zoom |

**Unresolved:** two constituencies differ from the Census district lines by more than 10% of their area: **201 Moodabidri** (61% falls in Udupi) and **181 Nelamangala** (24% falls in Ramanagara). The held layers cannot show which line is right.

## Integration

- **Data:** `data/processed/S70_ka_assembly_constituencies.geojson`, `S70_ac_census_district_overlap.csv` and `S70_summary.json`, built by `python -m evinfra.analysis.build_assembly_constituencies` (`--check` compares).
- **Map:** a separate layer, "Assembly Constituencies (K-GIS)", off by default. It draws outlines only, with labels when zoomed in and the name on hover. Clicking still selects the district unit.
- **Engine:** no calculation reads the layer.

## What it does not contain

- **Observed:** the boundaries and names only.
- **Estimated or proxy values by constituency:** none were created.
- **Not available:** EV registrations by constituency. VAHAN counts are by registering office (RTO). They were not redistributed.
- **No constituency-to-RTO crosswalk:** no RTO jurisdiction boundary is held.
- **No assignment to the 31 current districts:** the layer predates Vijayanagara.
- Constituency as a planning scope (filter, rank, compare, reports) was not built. It belongs to the later Portion 3 work.
