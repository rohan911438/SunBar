<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Incentive mechanism

> [!IMPORTANT]
> **Pay only for accuracy that was not already there.** Code: [`sunbar/scoring.py`](../sunbar/scoring.py). Formulas: [MATHEMATICS](MATHEMATICS.md).

```mermaid
flowchart TD
    S["Opened forecasts and outturns · 30 days"] --> R["Refit each median; the bar too"]
    R --> K["Skill against the bar · lower bound"]
    K --> E{"Eligible?"}
    E -- no --> Z["weight 0"]
    E -- yes --> DV{"Derived from earlier miners?"}
    DV -- yes --> Z
    DV -- no --> GR["Group near-identical · pick representative"]
    GR --> MG{"Marginal gain > 0.006?"}
    MG -- no --> Z
    MG -- yes --> W["weight = gain / max(sum, floor)"]
    W --> B["remainder → owner key → burned or recycled"]
```

## 1. The bar
NESO's forecast, scaled by the last 14 days' actual-to-forecast ratio, plus a fitted share of the latest error.
Its range comes from the last 60 days of errors, scaled by the forecast level.

## 2. Only the median is taken from a miner
The validator corrects the submitted median and builds the range itself, using earlier days only.
**The bar is corrected the same way.** So adding MW to a copied forecast, rescaling it or stretching its range
is corrected away, and echoing the bar gains nothing. A miner's own q10 and q90 are recorded but not scored.
The feed applies the same correction, so users get what was scored.

## 3. Skill
Pinball loss over q10, q50, q90, compared with the bar, recent days weighted more. The number used is a
**lower bound** from resampling whole days, so a lucky week is not enough.

## 4. Payout

| Stage | Rule |
|---|---|
| Eligible | Lower-bound skill above 0.5%, 5+ scored days, 80%+ coverage each day |
| Derived | A later miner rebuildable from earlier miners, the bar, time of day and horizon is not paid |
| Grouped | Near-identical miners share one place |
| Accepted | Only if adding it to the accepted average improves the loss (lower bound above 0.006) |
| Weight | Proportional to that gain, over at least the floor 0.0128 |
| Withheld | Whatever is left goes to the owner key. Owner hotkeys are never grouped, combined or paid |

## Emissions
Chain defaults are 18% owner, 41% miners, 41% validators and stakers. Miner emission sent to the owner key is
burned or recycled.

```mermaid
pie showData title Default emission split
    "Miners" : 41
    "Validators and stakers" : 41
    "Owner" : 18
```

**Open issue:** in the 2025 simulation **19% of the miner share was withheld** ([EVALUATION](EVALUATION.md)),
and the chain's limit on burning needs a testnet check.
