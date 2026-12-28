# Evaluation

Reproduce with `scripts/`; raw numbers are in [`results/`](../results). Train 2024, test 2025.

## Forecast error (mean absolute error, MW)

| Horizon | NESO | Corrected bar | Reference model |
|---|---|---|---|
| 1 h | 702 | 502 | **471** |
| 2 h | 701 | 550 | **511** |
| 4 h | 686 | 572 | **532** |
| 6 h | 677 | 574 | **535** |

## Skill beyond the bar (pinball)

| Horizon | Skill | Lower bound | Winter |
|---|---|---|---|
| 1 h | 7.44% | 6.68% | 5.91% |
| 2 h | 7.99% | 7.24% | 5.38% |
| 4 h | 7.66% | 6.82% | 4.28% |
| 6 h | 6.87% | 6.08% | 3.55% |

**Pass mark set in advance: 3% at some horizon, lower bound above 0, winter no worse. Met.**
Raw: [`replay_v3_results.json`](../results/replay_v3_results.json).

The reference model reads day-old radiation forecasts from five weather models (ECMWF, ICON, GFS, UKMO,
Meteo-France, via Open-Meteo). Its settings, and the decision to use them, were fixed on July to December
2024, where mean skill was 3.0% against 1.4% with one blended input.

### Read this before quoting the numbers
- **2025 had been looked at before** (two earlier models), so this is not a clean out-of-sample test.
- The gain is much larger on 2025 than on the 2024 selection window. The likely reason is a longer training
  history and missing UKMO data early in 2024, but that has not been tested.
- Revised outturn flatters any replay. Live rounds are the real test.

### What failed before
The first model was 2.8% to 4.5% *worse* than the bar. The second, with one blended weather input, reached
1.4% to 2.7% and missed the mark.

## Payout on real data
30-day window, all miners run by us, using the earlier one-blend model (not rerun with the new one). Share of the miner reward, average over evaluations.
Raw: [`simulate_results.json`](../results/simulate_results.json).

| Miner | 2025 before the fix | 2025 now | Now, without grouping |
|---|---|---|---|
| Weather model | 17.7% | 35.1% | 11.6% |
| Model without weather | 3.5% | 8.8% | 11.3% |
| Widened copy | 9.7% | 0% | 0% |
| Copy shifted by 100 MW | 7.6% | **16.7%** | 21.1% |
| Exact copy | 0% | 0% | 0% |
| 20 noisy copies | 0% | 0.6% | 17.4% |
| Echo of the bar | 0% | 0% | 0% |
| Withheld | 61.5% | 38.8% | 38.6% |

"Before the fix" scores each miner's own range with a floor of 0.05. "Now" scores medians only, calibrates
the bar the same way, and uses a floor of 0.013.

### How we got here, including what failed
1. Median-only scoring stopped widening, but left the bar uncalibrated. An echo then earned **9.6%** and a
   shifted copy 11.3% on 2025, because the validator's own correction was being paid to them
   ([run kept](../results/simulate_median_only_without_bar_calibration.json)).
2. The bar is now calibrated exactly like a miner. Echo went back to 0%.
3. The floor rule fixed in advance (25th percentile of accepted score) gave **0**, because most 2024
   evaluations accept nobody. It was changed to use only evaluations that accept someone.
4. **2025 has now been looked at several times** (two models and three payout versions), so these figures
   are not a clean out-of-sample test.

## Next
1. Test satellite data, and rerun the payout simulation with the five-model miner.
2. Close the shifted-copy hole.
3. Measure on live rounds once the subnet is on testnet.
