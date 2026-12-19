# Forecast accuracy recheck (12-month WAPE) and validation beyond 12 months (C1)

**Date:** 2026-12-13. **Overhaul Portion 3 prerequisites.** No engine code or output was changed.

## What was run

- **Script:** `reports/forecast_validation_2026-12-13/validate_horizons.py`, run with `PYTHONPATH=src python reports/forecast_validation_2026-12-13/validate_horizons.py`. It uses the **current** `configs/prediction_engine.json` and the engine's own functions (`forecast.rolling_backtest`, `select`, `predict`, `m0_seasonal_naive`, `extended_series`).
- **Output:** `reports/forecast_validation_2026-12-13/horizon_validation.json`.
- **Model per series:** the production selection rule applied to today's data. The chosen model is then refitted at every past origin.
- **Data:** last observed month 2026-09.
- **Variant D (deployed):** fit from 2022-01, as in production. Origins 2023-12 to 2026-08; horizons 1–33. "TEST" = origins from 2024-07, the split of the 2026-12-10 study.
- **Variant L (long-history):** the same models fitted from 2019-01 (S46 + S35), so that h = 36, 48 and 60 can be scored. **This is not the production fitting window.** It is the only way to score those horizons, and it crosses the 2020–22 regime.
- **Acceptance rule (unchanged):** the model must beat repeat-last-year (M0, seasonal naive) at the horizon. **No absolute WAPE threshold exists in the project**, and none was invented.
- **Not included:**
  - WLS reconciliation (study effect: statewide WAPE 0.142 → 0.145);
  - the bulk-event adjustment of depot segments;
  - the target is actual registrations.
- **Selection caveat:** model selection uses data up to 2026-09, so targets inside the selection window are not fully out of sample. This is the same caveat as the 2026-12-10 study.

**Selected models** (identical to the study):

| Series | Model |
|---|---|
| Statewide | ENS(M2+M5) |
| Two-wheeler | ENS(M5+M2) |
| Hire two-wheeler | ENS(M5+M0) |
| e-auto | ENS(M5+M3) |
| e-rickshaw | ENS(M2+M0) |
| Three-wheeler goods | M4 |
| Private car | ENS(M3+M5) |
| Cab | M4 |
| Bus | ENS(M4+M0) |
| Goods | ENS(M5+M2) |
| Other | M0 |

## 1. 12-month WAPE recheck

| Measure (WAPE) | Deployed | Repeat last year | Beats it? |
|---|---|---|---|
| Statewide, h12, TEST (15 origins) | **19.5%** | 29.2% | yes |
| Statewide, h12, all origins (22) | 20.2% | 27.8% | yes |
| Statewide, production selection backtest (13 origins × h1–12, inside the selection window) | 14.2% | 23.8% | yes |
| Segments pooled, h12, TEST | 25.6% | 32.6% | yes |
| Segments pooled, h12, all origins | 28.5% | 31.7% | yes |
| Long-history variant, statewide h12 (58 origins) | 31.5% | 33.8% | yes (marginal) |

**Finding: the 12-month statewide forecast has not regressed.** The current pipeline reproduces the 2026-12-10 study to the decimal (h1 15.6%, h6 17.7%, h12 19.5%, h18 21.6%, h24 23.2%) and passes the acceptance rule at every horizon to 24.

**The "about 30" figure is not the deployed statewide 12-month error.** It matches:
- the repeat-last-year baseline (29.2%);
- the pooled segment error (25.6–28.5%);
- the long-history fitting variant (31.5%).

**The 14.2% → 19.5% difference is in-window versus out-of-window evaluation**, not a code change. The 14.2% is scored on the origins used to choose the model; the 19.5% includes the 2026 acceleration. No fix is applied, because no defect was found in the statewide 12-month forecast.

**Still true and disclosed (not new):**
- Statewide bias is **−12% at h12** (under-forecast).
- **Segments that do not beat repeat-last-year at h12:**
  - hire two-wheeler: 67.0% vs 67.0% on TEST; 69.4% vs 67.4% on all origins;
  - e-rickshaw: 51.4% vs 48.7%;
  - "other" (model = M0).

  These are small, intermittent segments, mostly depot or light-EV. Changing their models now would be selected on data already examined (TEST was used once on 2026-12-10). The honest test is the prediction archive, whose first 12-month scores arrive in 2027-10.

## 2. Validation beyond 12 months (C1)

**Statewide (variant D):**

| h | WAPE (TEST) | Origins | M0 | WAPE (all origins) | Origins | M0 | Status |
|---|---|---|---|---|---|---|---|
| 12 | 19.5% | 15 | 29.2% | 20.2% | 22 | 27.8% | validated |
| 18 | 21.6% | 9 | 43.5% | 21.5% | 16 | 39.0% | **validated** (9 out-of-window origins, beats M0 by about 2×) |
| 24 | 23.2% | 3 | 49.2% | 18.5% | 10 | 41.9% | indicative: 3 TEST origins only |
| 30 | — | 0 | — | 15.2% | 4 | 61.0% | insufficient (4 origins, all overlapping the selection data) |
| 33 | — | 0 | — | 14.5% | 1 | 58.1% | insufficient |
| 36–60 | not scorable with the production window (needs ≥ 24 months of history before the origin) | | | | | | **unvalidated** |

**Variant L** (fit from 2019-01; only evidence for h36+):

| h | Statewide | M0 | Segments pooled | M0 |
|---|---|---|---|---|
| 24 | 59.9% | 47.6% | 82.6% | 50.8% |
| 36 | 117% | 61.4% | 164% | 63.3% |
| 48 | 188% | 77.6% | 254% | 78.3% |

Fitted across the 2020–22 regime, the model family is worse than repeat-last-year from h24. **No defensible evidence exists for horizons beyond 24 months.**

**By segment (variant D, all origins):**

| Segment | Result |
|---|---|
| Two-wheeler | beats M0 at every horizon to 33 |
| e-auto | beats M0 at every horizon to 33 |
| Goods | beats M0 to 24, then fails at h30 (107.5% vs 76.6%, 4 origins) |
| **Private car** | **deteriorates sharply after 18 months:** 37.8% at h18, 58.6% at h24 (M0 64.2%), **218% at h30** (M0 62.4%), 309% at h33 (M0 69.7%) |

**Where accuracy deteriorates, and why:** the private-car model is ENS(M3+M5), and M3 is the log-linear trend, which compounds growth.

- Production projection, private-car annual BEV registrations:

  | Year | Registrations |
  |---|---|
  | 2025 (observed) | 19,568 |
  | 2026 | 31,160 |
  | 2027 | 45,096 |
  | 2028 | 68,111 |
  | 2029 | 105,045 |
  | 2030 | **165,616** (8.5× 2025) |

- 2030 by component: M3 alone 279,613; M5 51,620; M2 66,965.
- e-auto (ENS(M5+M3)) reaches 59,390 in 2030 (8.2× 2025), M3 alone 99,451. Its backtest stays within M0 to h33, but the same compounding applies.
- The 2026-12-10 study had already concluded, on VAL, that "exponential extrapolation explodes at long horizons" (h12 statewide WAPE 62–211%).

**Effect on the product:**
- Car demand at the 2028–2030 horizon options rests on this private-car path. The engine labels horizons beyond 12 months "scenario", but the scenario's size is set by the M3 compounding.
- This affects capacity shortfalls, planning dates and Impact T2/T3 at long horizons.
- The default horizon (2027-12, h15) is inside the validated 18-month range.

**Defensible horizon (recommended):**

| Horizon | Status |
|---|---|
| Statewide, 1–18 months | validated: WAPE 16–22%, beats repeat-last-year about 1.5–2× |
| 19–24 months | indicative |
| Beyond 24 months | scenario only: no backtest evidence; the long-history variant fails |
| Private cars beyond 18 months | **not defensible** with the current model |

The engine currently claims validation to 12 months. Extending the claim to 18 is supported by 9 out-of-window origins. This report does not change the claim.

## 3. What needs a decision (not done)

**Fixing the long-horizon private-car (and e-auto) compounding** means changing `forecast.py`. Two examples: no exponential component beyond the validated horizon, or a market-share-bounded scenario layer as the study recommended.

Constraints:
- It changes engine outputs and requires rebuilding (replacing) `outputs/dynamic/engine_bundle.json`, followed by parity and QA.
- **Any such change cannot be cleanly validated now:** all targets up to 2026-09 have been examined. Its evidence would be the VAL-era rationale plus the prediction archive from 2027-10.
- It must be labelled a methodology correction, not a validated improvement.

## Limitations

- Model selection sees data to 2026-09, so it is not fully out of sample.
- Few origins beyond h18.
- No reconciliation or bulk-event adjustment in this backtest.
- Segment series are small for bus, cab, three-wheeler goods and "other" (WAPE of 50–800%, as in the study).
