# Long-horizon forecast correction: private car and e-auto

**Date:** 2026-12-13. **Status: provisional. Independent validation is pending.** Owner-approved method correction (Portion 3, item C1).

## Summary

- The private-car forecast reached 8.5 times the 2025 level by 2030 because one model component compounds its growth without limit.
- From month 13 that component now repeats its last fitted yearly increment instead of compounding it.
- Private cars in 2030: **164,743 → 83,186** registrations (4.3 times 2025). e-autos: **59,286 → 30,280** (4.2 times).
- Months 1–12, model selection, backtests, intervals and the 622 planned sites are unchanged.
- On past data the change helps private cars and slightly hurts e-autos. Neither result is independent validation.

## 1. Cause

Both segments use an average of two models: ENS(M3 + M5). M3 fits a straight line to the **logarithm** of registrations, so its forecast grows by a constant percentage for ever.

| Segment | M3 growth per year | Observed 2022 → 2025 | 2030 from M3 | 2030 from M5 (straight line) | 2030 from M2 (damped; not used here) |
|---|---|---|---|---|---|
| Private car | +69.8% | 3,428 → 19,568 | 279,613 | 51,620 | 66,965 |
| e-auto | +70.1% | 1,432 → 7,284 | 99,451 | 19,329 | 19,677 |

- The 70% rate is an average over 2022–2026 that includes the first jump from a very small base (cars: +172% in 2023, +20% in 2024, +75% in 2025).
- Models are selected on horizons of 1–12 months only, so the selection never sees what compounding does later.
- The statewide series (M2 + M5) has no M3. Reconciliation then forced the oversized car path to fit the state total by cutting the other segments, mainly two-wheelers.

## 2. Method

`forecast.long_horizon_trend` in `configs/prediction_engine.json`:

| Option | Months 1–12 | Month 13 onward |
|---|---|---|
| `linear_after_validated` (default) | M3 unchanged | same calendar month one year earlier + the yearly increment fitted for the last exponential year |
| `compounding` (previous) | M3 unchanged | M3 unchanged; reproduces the previous forecast exactly (checked) |

With M3's monthly growth rate *b* and first-year forecast *f(m)*, the increment for each calendar month is f(m) × (1 − e^(−12b)).

**Choices and assumptions**
- **The switch point is 12 months** because that is the engine's validated horizon (`forecast.horizons`). It was not tuned.
- **No new parameter was fitted.**
- **Constant yearly additions after 2027 are an assumption.** No data held can confirm them. Faster adoption is possible.
- A falling trend is left alone: exponential decline does not explode.
- The rule sits in M3, so both segments get the same treatment. No other selected model contains M3.

**Alternative considered:** a damped trend (φ = 0.98, the weakest damping in the engine's grid). It left the private-car 30-month error at 160%, so it does not fix the defect. Both options were compared on already-examined months, so the choice is informed by that data. The December study's market-share layer is a larger new feature and was not built.

## 3. Evidence, and what it does not show

Error (WAPE) when the models are refitted at past dates. **Every one of these months was already examined in earlier studies. This describes behaviour; it is not validation.**

| Months ahead | Past dates | Car: before | Car: after | Car: repeat last year | e-auto: before | e-auto: after | e-auto: repeat last year |
|---|---|---|---|---|---|---|---|
| 12 | 22 | 26.0% | 26.0% | 39.0% | 19.4% | 19.4% | 35.2% |
| 18 | 16 | 37.8% | **23.0%** | 60.7% | 18.1% | 22.1% | 58.4% |
| 24 | 10 | 58.6% | **24.2%** | 64.2% | 22.6% | 27.5% | 54.7% |
| 30 | 4 | 218.4% | **36.1%** | 62.4% | 32.6% | 48.0% | 78.5% |
| 33 | 1 | 308.8% | **57.0%** | 69.7% | 47.5% | 55.9% | 80.1% |

- **Private car:** clearly better, and now ahead of repeat-last-year at every horizon.
- **e-auto: worse from 18 months on**, and it under-forecasts (−24% at 24 months). It still beats repeat-last-year. The correction is applied for consistency and because the old path is implausible (below), not because it was more accurate.

**Plausibility check** (not used to choose the method). Share of the 2025 all-fuel market (S29) that the 2030 forecast would take if that market stayed the same size:

| Segment | All-fuel registrations 2025 | EV share 2025 | 2030 before | 2030 after |
|---|---|---|---|---|
| Private car | 297,741 | 6.6% | 55% | 28% |
| e-auto | 59,289 | 12.3% | **100%** | 51% |

## 4. Before and after (P50 registrations per year)

| Series | 2027 | 2028 | 2029 | 2030 |
|---|---|---|---|---|
| Private car | 45,017 → 43,495 | 67,910 → 56,734 | 104,603 → 69,963 | 164,743 → 83,186 |
| e-auto | 16,265 → 15,776 | 24,501 → 20,611 | 37,685 → 25,446 | 59,286 → 30,280 |
| Two-wheeler (reconciliation only) | 261,802 → 262,573 | 286,930 → 292,706 | 302,019 → 319,994 | 302,311 → 344,704 |
| Statewide | 347,898 → 346,662 | 405,392 → 396,140 | 472,717 → 443,929 | 557,568 → 489,673 |

The two-wheeler model itself did not change. Its reconciled path rises because the car path no longer displaces it.

## 5. Downstream effects

| Result | Change |
|---|---|
| Extra car chargers needed, base case, 2027-12 | 412 → 392 (unit sum); 138 → 113 (statewide net) |
| Extra car chargers needed, base case, 2030-12 | **5,648 → 3,572** |
| Same, central-high case, 2030-12 | 19,135 → 13,114 |
| Extra 12 kW light-EV charger equivalents, base case, 2030-12 | 211,265 → 215,766 |
| Norm requirement for 2027-12 (1,942 sites) | unchanged |
| Car shortage month (central capacity) | later in 17 of 29 units, by 1 to 7 months; in 3 of them it moves past 2030-12 |
| Light-EV shortage month, region states | unchanged in all 29 units |
| Planned sites, proposal export, gap segments, decision support figures | unchanged (byte-identical files, or no numeric change) |

**Files regenerated**
- `outputs/dynamic/engine_bundle.json`, `parity_report.json`.
- `outputs/prediction/`: `demand_forecast.json`, `requirements.json` and `engine_summary.json` changed in content. The other replaced files changed only in their provenance hash.
- The 14 studies that record the engine's hash (`outputs/archive`, `capacity`, `demand`, `forecast`, `phase1`, `planner`, `population`, `region`, `supply`, `timing`).

The browser's "previous" and "experimental" interval options use the corrected point forecast too, because they differ in the interval method only.

## 6. Labels

- `demand_forecast.json` → `long_horizon_trend`: method, `status: provisional`, validation pending, segments.
- `engine_summary.json`, `requirements.json` and the bundle carry the same label.
- The Overview alerts and Impact tile T1 state it in words.

## 7. Validation still needed

- All data to 2026-09 is used up. Only later months can test the method.
- The prediction archive can score 12-month forecasts from 2027-10. Months 13 and later, the part this correction changes, can be scored only after that.

## 8. Reproduce

```
PYTHONPATH=src python reports/long_horizon_correction_2026-12-13/compare.py      # comparison.json
PYTHONPATH=src python -m unittest tests.unit.test_long_horizon_trend -v
```
Previous outputs and their hashes are in `reports/long_horizon_correction_2026-12-13/before/` (the studies in `before/studies/`).
`reports/forecast_validation_2026-12-13/validate_horizons.py` now runs with the corrected method; its saved result describes the previous one.
