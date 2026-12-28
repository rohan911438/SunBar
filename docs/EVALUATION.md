<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Evaluation

Reproduce with `scripts/`; raw numbers are in [`results/`](../results). Train 2024, test 2025.

## Forecast error (mean absolute error, MW)

| Horizon | NESO | Corrected bar | Reference model |
|---|---|---|---|
| 1 h | 702 | 502 | **471** |
| 2 h | 701 | 550 | **511** |
| 4 h | 686 | 572 | **532** |
| 6 h | 677 | 574 | **535** |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#f59e0b"}}}}%%
xychart-beta
    title "Skill beyond the bar by horizon, 2025 (%)"
    x-axis ["1 h", "2 h", "4 h", "6 h"]
    y-axis "percent" 0 --> 10
    bar [7.44, 7.99, 7.66, 6.87]
```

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

| Miner (2025) | First design | Median refit | Now | Now, without grouping |
|---|---|---|---|---|
| Weather model | 54.1% | 58.9% | 78.2% | 43.4% |
| Model without weather | 0% | 0% | 0% | 0% |
| Echo, exact copy, widened copy | 0% | 0% | 0% | 0% |
| Copy shifted up 100 MW | **30.1%** | 0% | 0% | 0% |
| Copy shifted down 100 MW, or scaled by 1.05 | not tested | 0% | 0% | 0% |
| 20 noisy copies | 0% | 0% | 0% | 34.8% |
| **Copy blended 70:30 with the bar** | not tested | **12.1%** | **3.1%** | 3.1% |
| Copy shifted 150 MW at midday only | not tested | **11.6%** | 0% | 0% |
| Copy shifted in the evening, or at one horizon | not tested | not tested | 0% | 0% |
| Withheld | 15.8% | 17.4% | 18.7% | 18.7% |

"Now" adds one rule: a later miner whose median can be rebuilt from earlier miners, the bar, the half-hour of
day and the horizon (mean remainder under 0.02 of the bar's width) is not paid. The threshold was compared on
July to December 2024 only ([comparison](../results/explained_distance_2024.txt),
[script](../scripts/compare_explained.py)); 0.01, 0.02 and 0.04 tied, at 2.9% to copies against 8.6% without
the rule. The floor is **0.0128**.

### What changed, and how it was chosen
The earlier design ([run kept](../results/simulate_results_width_calibration.json)) added error quantiles,
scaled by the bar's width, to the miner's median. A constant in MW survived that. Now the median is first
refitted to past outturns, and a group member must add more (lower bound 0.006, was 0.003). The floor is
recalibrated on July to December 2024.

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

## First live day
28 December 2026, testnet subnet 806, from the public scorecard: 8 half-hours, served mean absolute error
**50 MW** against NESO's **75 MW**, range coverage 100%. The served value was the corrected bar (no miner
qualified), and the sample is far too small to conclude anything.

## Next
1. Test satellite data.
2. Test edits that depend on the weather, which the rule does not recognise.
3. Measure on live rounds from testnet subnet 806.
