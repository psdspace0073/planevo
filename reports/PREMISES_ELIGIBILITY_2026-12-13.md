# Public-access eligibility of candidate premises

**Date:** 2026-12-13. Owner instruction (Portion 3 closure). Code: `src/evinfra/prediction/eligibility.py`; settings: `planner.eligibility` in `configs/prediction_engine.json`.

## Rule

| Answer | Premises | Automatic selection |
|---|---|---|
| **Eligible** | Fuel stations, bus, railway and metro stations; government offices; courts; post offices; parking with public access recorded, or named as public, visitor, hospital or transport parking | Yes |
| **Unconfirmed** | Parking with no access recorded; fire stations; transport depots and vacant land; courier shops; private halls, dairies and societies tagged as public buildings | No, unless the officer turns it on |
| **Excluded** | Prisons; defence land; police and security compounds; restricted campuses; staff, student or private access | No |

**Evidence used, strongest first:** officer record, mapped prison or military land (S71: 20 prisons, 120 defence areas, from the held OSM extract), access tag, premises type, words in the name. A name can only make a premises less eligible.

**Overrides** need both an access record and a permission record, with who and when. A lock cannot get around the rule.

## Effect on the candidates

Of 5,113 premises (including the optional K-GIS ones): 3,606 eligible, 1,129 unconfirmed, 378 excluded.

## Effect on the standard plan (₹5,000 lakh)

| | Before | After |
|---|---|---|
| Sites | 622 | 610 |
| Back-up sites among them | 34 | 31 |
| Public money, ₹ lakh | 4,997.8 | 4,995.8 |
| Operator share, ₹ lakh | 4,253.9 | 4,077.5 |
| Category A / B / C | 67 / 79 / 476 | 64 / 102 / 444 |
| People newly within reach | 77.45 lakh | 75.72 lakh (−2.2%) |
| Highway gap closed, km | 7,565 | 7,276 (−3.8%) |
| Town squares covered | 345 | 309 (−10.4%) |
| Planner's own holdout test (bar 1.50) | 1.47, not met | 1.46, not met |

- 504 sites stayed, 118 left and 106 joined.
- **Why they left:** 83 parking areas without recorded access, 19 police premises, 5 private businesses, 5 fire stations, 3 private, 1 campus, 2 displaced by better sites.
- **Districts:** no shortage rating or planning date changed. The largest falls are Shivamogga (18 to 12 sites) and Belagavi (32 to 28). Full table: `reports/premises_eligibility_2026-12-13/comparison.json`.
- Setting `policy` to `off` reproduces the old plan exactly (checked for both plan types).

## Limits

- OSM access tags are sparse. "Eligible" means public access is usual or recorded, not that the plot is available.
- Word lists are a judgement. A wrongly classed premises can be corrected with an override or a rule change.
- The rule covers new sites. Listed chargers offered for upgrade are already public by their listing.
