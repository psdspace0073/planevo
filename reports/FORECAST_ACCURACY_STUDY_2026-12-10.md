# Forecast accuracy study (10 December 2026)

**Decision: keep the current forecasting method.** The best candidate improved accuracy clearly on the validation period but was worse statewide, and much worse for private cars and goods, on the untouched test period. Under the agreed rule (implement only meaningful, consistent improvements) it was not implemented. No engine code, configuration or output was changed.

Scripts and raw results: `reports/forecast_accuracy_study_2026-12-10/`. They ran on a snapshot of the engine taken at 21:06, because another session was editing `forecast.py` at the time.

## Design
- **Data:** S35 Karnataka BEV registrations 2022-01 to 2026-09, extended back to 2019-01 with the S46/S29 statewide history (same VAHAN definition). Statewide and the ten vehicle segments.
- **Backtest:** rolling origin, refitted at every origin, horizons 1, 3, 6, 12, 18, 24, 36, 48 and 60 months.
- **Splits by origin, fixed before any result:**
  - DEV: 2020-12 to 2022-12
  - VAL: 2023-01 to 2024-06
  - TEST: 2024-07 onward
- TEST was evaluated once, for the selected candidate.
- **Metrics:** WAPE, MAE and bias (Σ(forecast − actual) / Σ actual). The baseline is repeat-last-year (M0).
- Point accuracy only. Interval calibration is a separate dimension and is not assessed here.

## Root causes of forecast error
1. **Regime changes every one to two years.** Monthly registrations went from about 300 (2019) to about 4,900 (2021-12), about 16,000 (2025) and about 29,000 (mid-2026). There were policy breaks in 2023-06, 2024-04 and 2024-10, plus the March 2026 step-up. A model fitted on one regime extrapolates the wrong slope into the next.
2. **Model rankings flip between periods.** Log-trend models over-shoot in calm periods (+67% bias for private cars on VAL) and keep up in accelerations (best for private cars on TEST). Linear trends do the reverse. Selecting a model on one period therefore does not carry over to the next. This is the central reason the candidate failed.
3. **Exponential extrapolation explodes at long horizons.** The log-linear trend and compounding year-on-year growth reach statewide WAPE of 62–211% at h12 on VAL and grow without limit beyond. Neither belongs in long-range projection.
4. **Systematic under-forecasting in the latest period.** Every model is biased low on TEST (−6% to −29%) because of the 2026 acceleration.
5. **Small and intermittent segments are hard to forecast.** Bus, e-rickshaw, cab, three-wheeler goods and "other" have WAPE of 50–190% under every method. They are lumpy or declining, and most are depot segments.
6. **History is short for long horizons.** On post-2022 data the deployed method can be validated only to about 24 months. 36–60 month errors exist only for origins in 2020–2022, a different growth era.

## Approaches tested
| Approach | Outcome | Why |
|---|---|---|
| Linear trend (M5), all history from 2019 | Strong on VAL, stable | under-forecasts accelerations |
| Seasonal linear trend, 24/36-month windows | Worse on VAL (h12 33%) | short windows capture boom slopes and over-shoot |
| Damped trends (φ 0.98–0.99) | No VAL gain | — |
| Robust (Theil–Sen) slope | Worse | — |
| Log-trend with damping | Fails (VAL h12 182%) | exponential extrapolation |
| Exponentially weighted linear trends (half-life 12/24/36) | Between M5 and windowed fits | — |
| Training from 2017 / 2021 / 2022 | 2019 best on DEV/VAL | 2017 dilutes the slope; 2021–22 too short |
| **M5 + seasonal linear (equal average), per series where VAL favoured it** | **Best on VAL; failed TEST** | see below |
| Current models refitted on 2019+ history | Worse than deployed 2022+ fit on VAL/TEST | — |

ML (gradient boosting on lags) was not pursued: 57 post-2022 months per series and regime shifts every year or two leave too little stable signal to learn from without overfitting.

## Validation → test
Statewide WAPE:

| | VAL h12 | TEST h1 | TEST h6 | TEST h12 | TEST h18 | TEST h24 |
|---|---|---|---|---|---|---|
| Deployed method (fit from 2022) | 22.4% | **15.6%** | **17.7%** | **19.5%** | **21.6%** | **23.2%** |
| Candidate (M5 + seasonal linear) | **14.8%** | 17.4% | 19.2% | 22.1% | 25.4% | 28.0% |
| Repeat last year | 26.1% | 26.8% | 28.2% | 29.2% | 43.5% | 49.2% |

TEST by segment, WAPE over h1–24:

| Segment | Deployed | Candidate | Repeat last year |
|---|---|---|---|
| Private two-wheeler | 18.7% | **17.8%** | 28.6% |
| Hire two-wheeler | 66.0% | **64.5%** | 70.3% |
| Private car | **17.3%** | 36.1% | 43.3% |
| Goods | **20.6%** | 41.9% | 50.7% |
| e-auto, e-rickshaw, 3W goods, cab, bus, other | unchanged (kept the current model by the VAL rule) | | |

Segments pooled, TEST h12: deployed 25.6%, candidate 28.3%, repeat last year 32.6%.

## Accuracy by horizon: what is validated
Statewide WAPE of the deployed method on TEST (origins 2024-07 onward), with repeat-last-year for comparison:

| Horizon | WAPE | Bias | Repeat last year | Evidence |
|---|---|---|---|---|
| 1 | 15.6% | −6% | 26.8% | validated (26 origins) |
| 3 | 17.0% | −7% | 27.3% | validated |
| 6 | 17.7% | −10% | 28.2% | validated |
| 12 | 19.5% | −12% | 29.2% | validated (15 origins) |
| 18 | 21.6% | −20% | 43.5% | validated (9 origins) |
| 24 | 23.2% | −23% | 49.2% | weak (3 origins) |
| 36 | n/a | | | VAL only, models refitted on 2019+ data: 44% (current models), 27% (linear); 9 origins |
| 48, 60 | n/a | | | only 2020–22 origins (different regime): 58–188%; **not credible validation** |

- The deployed method already reaches **19.5% at 12 months statewide**. The ~30% figure matches repeat-last-year (29.2%) and the segment level (pooled 25.6–37.7%).
- It beats repeat-last-year at every validated horizon, statewide and pooled.

**Five-year projections are scenarios, not validated forecasts.** A saturation check of the current 2030 statewide projection against all-fuel registrations (S26):
- The EV share of new registrations rose from 6.3% (2022) to 14.4% (2026).
- The 2030 P50 implies a 12% share if the total market keeps growing about 19% a year, or 26% if it stays flat. P90 implies 21–43%.
- None of these exceeds plausible saturation; the dominant five-year uncertainty is total-market growth and the EV-share path.

## Recommendation
1. **Keep the current method as default.** Nothing tested beats it consistently.
2. **Present confidence by horizon:**
   - 1–12 months: validated, statewide WAPE about 16–20%.
   - 13–24 months: indicative, 22–23%.
   - Beyond 24 months: scenarios only.
3. **Add, as a future engine change, a five-year scenario layer** (total all-fuel market × EV-share path: low/central/high) beside the time-series projection. This would make the saturation logic explicit. It cannot be backtested with current data, so it must be labelled as scenarios. It was not implemented: it touches `forecast.py`, which another session was editing, and it is a new feature rather than a validated improvement.
4. **Candidate to test on new data: a seasonal P50 bias correction.** The interval work in session a38285 found month-of-year errors that repeat across years (Nov/Dec −0.16 to −0.42 log, Oct/Jan +0.08 to +0.14). A month-of-year correction learnt only from past errors is plausible, but it was not evaluated here: TEST has been used, so it needs fresh months or the archive.
5. **Measure real accuracy going forward** with the prediction archive (register H5/H7): forecasts stored at each data release and scored against later actuals. The first 12-month scores are available from 2027-10. This is the only clean way to choose between models whose rankings flip.

## Limitations and disclosures
- One TEST look was used. Any new candidate now needs new months of data (or the archive) for an untouched evaluation.
- The candidate per segment was chosen on only 7 common VAL origins.
- Segment results for small series are dominated by noise and one-off batches.
- Point accuracy only. Interval calibration was not re-evaluated, and the other session is working on it.
- Unit-level (planning-unit) accuracy was not re-tested. Units follow the statewide forecast through trailing shares, so their accuracy is unchanged.
