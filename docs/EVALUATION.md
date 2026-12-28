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
30-day window, all miners run by us. Share of the miner reward, average over evaluations. Raw:
[`simulate_results.json`](../results/simulate_results.json).

| Miner (2025) | Earlier design | Now | Now, without grouping |
|---|---|---|---|
| Weather model | 54.1% | 58.9% | 0.9% |
| Model without weather | 0% | 0% | 0% |
| Echo of the bar | 0% | 0% | 0% |
| Exact copy | 0% | 0% | 0% |
| Widened copy | 0% | 0% | 0% |
| Copy shifted up 100 MW | **30.1%** | 0% | 3.6% |
| Copy shifted down 100 MW | not tested | 0% | 3.6% |
| Copy scaled by 1.05 | not tested | 0% | 4.5% |
| 20 noisy copies | 0% | 0% | 30.6% |
| **Copy blended 70:30 with the bar** | not tested | **12.1%** | 4.0% |
| **Copy shifted 150 MW at midday only** | not tested | **11.6%** | 34.8% |
| Withheld | 15.8% | 17.4% | 18.1% |

**The last two tricks are still paid** and are the open holes.

### What changed, and how it was chosen
The earlier design ([run kept](../results/simulate_results_width_calibration.json)) added error quantiles,
scaled by the bar's width, to the miner's median. A constant in MW survived that. Now the median is first
refitted to past outturns, and a group member must add more (lower bound 0.006, was 0.003). The floor is
**0.0124**, recalibrated on July to December 2024.

Variants were compared on July to December 2024 only, with the rule fixed beforehand: lowest total share to
copies, then highest share to honest miners ([comparison](../results/calibration_variants_2024.txt),
[script](../scripts/compare_calibrations.py)). Correcting from the bar as well would cancel blends, but on
those months it paid noisy copies 10 to 18%.

### Earlier failures
1. Median-only scoring stopped widening, but left the bar uncorrected. An echo then earned **9.6%**
   ([run kept](../results/simulate_median_only_without_bar_calibration.json)).
2. The floor rule fixed in advance (25th percentile of accepted score) gave **0**, because most 2024
   evaluations accept nobody. It was changed to use only evaluations that accept someone.
3. **2025 has been looked at many times** (three models and several payout versions), and the list of
   tricks grew as we went. These figures are not a clean out-of-sample test.

## Next
1. Test satellite data.
2. Close the blended-copy and midday-shift holes.
3. Measure on live rounds once the subnet is on testnet.
