# Forecast interval experiment (2026-12-10): experimental `pooled_level` option

**Outcome:** an experimental interval method, `pooled_level`, was added as a selectable option. It is **not the default**: the engine default stays `online_meta`. It raises statewide test F coverage from 67.5% to 78.6%, but its bands are wider and its interval score is worse. It does not solve the March 2026 step-up.

## Diagnosis
- **The misses on statewide test F are one event.** 26 of the 126 pairs target 2026-03 to 2026-09. Registrations stepped up by +0.24 to +0.43 log, and those months were forecast from origins on or before 2025-09 at h = 6-12. Even if every other pair were covered, coverage could not exceed 100/126 = 79.4%.
- **sqrt(h) widening is a poor fit.** For any one target month, the nested errors are nearly the same at every horizon. For example, 2026-03 is +0.28 to +0.29 at h = 6-12.
- **The pooled q10/q90 undercovers by about 10 pp on 2020-24 targets whatever the window** (12, 24, 36 months or all history): 0.67-0.70. The error distribution drifts, so an in-sample q10/q90 lags it.
- **P50 shows a repeated calendar bias** (Nov/Dec low, Oct/Jan high). This is a point-forecast issue, left out of scope and recorded in OUTSTANDING_SHORTCOMINGS.md.

## Design (splits fixed before any results were viewed)
- **DEV**: all 11 series (statewide + 10 segments), targets ≤ 2024-06, origins ≥ 2021-06 (4,026 pairs). Used for exploration.
- **VAL**: the 10 segments' test F pairs, targets 2024-07 to 2026-09 (1,260 pairs). Used for the shortlist.
- **TEST**: the statewide test F, 126 pairs, run once on the shortlist.
- **TEST is not an untouched holdout.** Its aggregate results were already examined in `outputs/forecast/forecast_method_study.json` (round 2), and the statewide error table was viewed during diagnosis. VAL is not independent of TEST either: same period, and the segments sum to the statewide series.
- **Leakage**: every interval uses only errors whose target month is on or before its origin.
- **Point forecast**: P50 is the unchanged model point (after reconciliation), so point accuracy is identical by construction. This was verified: P50 and model_point are byte-identical in all 11 series.

## Results
Coverage / mean log width / mean log interval score (central 80%). Base = `pooled_sqrt_h` (w24, sqrt(h), q10/q90).

| Method | DEV | VAL | TEST |
|---|---|---|---|
| online_meta (engine default) | n/a | n/a | 0.675 / 0.456 / 0.731 (P90/P10 1.60) |
| pooled_sqrt_h (base) | 0.692 / 3.30 / 6.37 | 0.765 / 2.55 / 3.90 | 0.675 / 0.567 / 1.000 (1.79) |
| **pooled_level** (w24, h^0.25, q06/q94) | 0.770 / 3.76 / 5.96 | 0.842 / 3.22 / 4.10 | **0.786** / 0.744 / 1.056 (2.14) |
| w24, h^0.25, q05/q95 | 0.793 / 4.00 / 5.95 | 0.856 / 3.41 / 4.16 | 0.786 / 0.813 / 1.087 (2.30) |

- TEST coverage by horizon (pooled_level): h1-3 0.98, h4-6 0.97, h7-12 0.44. Block-bootstrap 95% range over origins: 0.675-0.910.
- Before and after the step-up: pooled_level covers 99/100 pairs before 2026-03 and 0/26 after; pooled_sqrt_h covers 85/100 and 0/26.
- **At the live origin (2026-09)** the bands are not uniformly wider. The h = 12 statewide band is P10 20,434 / P90 47,854 under pooled_level, against 21,598 / 50,858 under online_meta. "Wider" holds on average over the backtest.
- **Engine reproduction:** forecast.run with `pooled_level` gives test F 99/126 (1 below, 26 above), the same as the experiment harness. The bundle's interval_study records it as `pooled_level (experimental)`.

### Level choice
- No setting reached ≥ 0.78 on both DEV and VAL. The volatile 2020-24 period needs wider bands than 2024-26.
- The 6% level had the lowest combined DEV+VAL interval score among levels 2-10% and exponents 0 / 0.25 / 0.5.
- The 5% level was the DEV-only choice.

### Abandoned (do not repeat)
- **Adaptive conformal (ACI) on the pooled quantiles**: worse on both coverage and width (γ 0.01: 0.696; γ 0.03: 0.670). Overlapping horizons give about 12 correlated feedback signals per target month. A γ = 0 run reproduces the base exactly, so the implementation was checked.
- **Choosing the level online, from its past coverage**: it lags, reaching 0.75-0.77 on DEV.
- **Window length**: no effect on calibration.
- **Exponent 0.5 or 1**: p = 0.25 balances the horizons best.

## Implementation (default unchanged)
- **`src/evinfra/prediction/forecast.py`**:
  - `hpow()` (exactly `math.sqrt` for p = 0.5);
  - `pooled_quantiles(..., p, levels)` (the defaults are unchanged);
  - `level_calibration()`;
  - a `pooled_level` branch in `interval_calibration`;
  - `range_honesty` and `apply_bands` use the calibration's `horizon_exponent`, which exists only for pooled_level.
- **`configs/prediction_engine.json`**: `pooled_level` is added to `forecast.interval.method.options`, plus a `forecast.interval.pooled_level` block. The block holds tail_level 0.06, horizon_exponent 0.25 and window_months 24, with basis `experimental` and status `experimental_option_not_default`.
- **`src/evinfra/prediction/dynamic_bundle.py`**:
  - path columns 13-18 (`exp_*`) are appended, so the existing indices are unchanged;
  - adds `units[].next_12_months_exp` and the interval_study entry.
- **`src/engine/engine-core.js`**:
  - a third `demand.interval` option, "Pooled 6/94% level, h^0.25 (experimental, wider bands)", reading columns 13-18;
  - its help text states the test F numbers, the wider bands, the fact that test F was examined before, and the fact that the step-up is still missed.

## Verification
- With the new code, `forecast.run` output is byte-identical to the previous `forecast.py` for online_meta, pooled_sqrt_h and empirical_by_horizon.
- **Bundle diff**: only the appended columns and notes, `next_12_months_exp`, the interval_study entry, and the config with its hash. Every existing path value is identical.
- **`node tests/js/parity.mjs --write`**: 104/104 pass (100 existing + 4 new). The new checks cover the pooled_level P10/P90 bundle columns, the unchanged P50 path and the unchanged P50 horizon fleet.
- **`python -m unittest tests.unit.test_dynamic_engine tests.unit.test_model_repair tests.unit.test_model_repair_round2`**: 31 tests OK. New assertions:
  - the experimental test F is 99/126 and pooled_level is never the default;
  - the exp_* bands are ordered.
- **`outputs/prediction/`**: rebuilt, and each file differs from before only by the embedded config hash. `pipeline --check` passes with 18 outputs byte-identical.
- **Stamped studies**: rebuilt because the config and engine hashes changed. See the hand-off for the per-study result. The rebuild checks that only `engine_stamp` changed.

## Limitations
- 78.6% is inside the register's 75-85% band but below 80%, and the bootstrap range is wide (0.675-0.910): only 16 origins overlap.
- The March 2026 step-up is **not** solved: 0/26 pairs after the break under every method.
- Short horizons overcover on statewide TEST (0.98), so the proper interval score gets worse than online_meta's.
- The level and exponent were chosen with VAL, which overlaps TEST's period. TEST had been examined before. Nothing in this study is a clean out-of-sample confirmation; the first is forecasts issued now and checked after 2026-09.
- Beyond 12 months the band is held at its 12-month value, as for the other methods.
