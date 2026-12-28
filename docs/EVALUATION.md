# Evaluation

Reproduce with `scripts/`; raw numbers are in [`results/`](../results). Train 2024, test 2025.

## Forecast error (mean absolute error, MW)

| Horizon | NESO | Corrected bar | Reference model |
|---|---|---|---|
| 1 h | 702 | 502 | 496 |
| 2 h | 701 | 550 | 543 |
| 4 h | 686 | 572 | 567 |
| 6 h | 677 | 574 | 568 |

## Skill beyond the bar (pinball)

| Horizon | Skill | Lower bound | Winter |
|---|---|---|---|
| 1 h | 2.66% | 1.95% | 3.76% |
| 2 h | 2.42% | 1.72% | 2.88% |
| 4 h | 1.76% | 1.06% | 1.81% |
| 6 h | 1.40% | 0.63% | 1.18% |

**Pass mark set in advance: 3% at some horizon. Not met.**

History: the first model was 2.8% to 4.5% *worse* than the bar. The reference model was designed after that; its settings were chosen on 2024 only. Revised outturn flatters the replay.

## Payout on real data
30-day window, all miners run by us. Share of the miner reward, average over evaluations.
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
1. Add more weather sources and satellite data; retest the 3% mark.
2. Close the shifted-copy hole.
3. Measure on live rounds once the subnet is on testnet.
