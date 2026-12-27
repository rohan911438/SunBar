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
2025, 30-day window, all miners run by us. Share of the miner reward:

| Miner | With grouping | Without |
|---|---|---|
| Weather model | 20.0% | 9.1% |
| Model without weather | 3.3% | 5.8% |
| Widened copy of the weather model | 11.3% | 14.1% |
| Exact copy | 0% | 0% |
| 20 noisy copies | 0% | 6.7% |
| Echo of the bar | 0% | 0% |
| Withheld | 65.3% | 64.2% |

## Next
1. Add more weather sources and satellite data; retest the 3% mark.
2. Close or price in the widening attack.
3. Calibrate the payout floor.
