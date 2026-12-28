# Incentive mechanism

**Principle: pay only for accuracy that was not already there.** Code: [`sunbar/scoring.py`](../sunbar/scoring.py).

## 1. The bar
NESO's forecast, scaled by the last 14 days' actual/forecast ratio, plus a fitted share of the latest error. Its range comes from the last 60 days of errors, scaled by the forecast level.

## 2. Only the median is taken from a miner
The validator corrects the submitted median itself and builds the range itself, using earlier days only:

`q(t) = a + c x median + width x error_quantile(t)`

`a` and `c` are a least-squares fit of past outturns on that miner's past medians. `width` is the width of the
bar's range. **The bar is corrected the same way.** So adding MW to a copied forecast, rescaling it or
stretching its range is corrected away, and echoing the bar gains nothing. A miner's own q10 and q90 are
recorded but not scored. The feed applies the same correction, so customers get what was scored.

A blend with the bar or a shift at some hours is caught by the next step ([SECURITY.md](SECURITY.md)).

## 3. Loss and skill
- Pinball loss averaged over q10, q50, q90.
- Skill `S = 1 - weighted loss / weighted bar loss`, day weights with a 4-day half-life.
- `S_lo` = 20th percentile over 1,000 resamples of whole days.
- A missing answer scores as the bar.

## 4. Payout
1. **Eligible:** `S_lo > 0.005`, 5+ scored days, 80%+ coverage each day.
2. **Drop derived miners:** a later miner whose median can be rebuilt from earlier miners, the bar, the time of day and the horizon (mean remainder under 0.02 x bar width).
   **Group** near-identical miners (mean quantile gap < 0.08 x bar width), oldest first. One representative per group.
3. **Accept** a representative only if adding it to the average of accepted forecasts improves the loss (lower bound > 0.006).
4. `weight = score / max(sum of scores, floor)`. The rest goes to the owner key and is **withheld**.

Owner hotkeys are never grouped, combined or paid. The floor is 0.0128, set on July to December 2024. All constants are provisional.

## Emissions
Chain defaults are 18% owner, 41% miners, 41% validators and stakers. Miner emission sent to the owner key is burned or recycled.

**Open issue:** in the 2025 simulation **19% of the miner share was withheld** ([EVALUATION.md](EVALUATION.md)),
and the chain's limit on burning needs a testnet check.
