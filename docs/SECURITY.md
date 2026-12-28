<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Security and anti-cheat

## Layers of defence

```mermaid
flowchart LR
    A["Attacker"] --> L1["Timelock<br/>cannot read others"]
    L1 --> L2["Hotkey + round inside<br/>cannot replay"]
    L2 --> L3["Close block<br/>cannot be late"]
    L3 --> L4["Median refit<br/>cannot shift or stretch"]
    L4 --> L5["Derived + grouping<br/>cannot clone"]
    L5 --> L6["Marginal gain<br/>must add something"]
```

## Attacks
Share of the miner reward on real 2025 data ([EVALUATION.md](EVALUATION.md)); pipeline results from
[`attacks_sim.json`](../results/attacks_sim.json), where every attack runs through the validator code.

| Attack | Defence | Result |
|---|---|---|
| Echo the bar | The bar is calibrated like a miner | 0% |
| Exact copy of a model | Same group, one place | 0% |
| Copy shifted by a constant, or rescaled | Median is refitted to past outturns | 0% (3.6 to 4.5% without grouping) |
| 20 slightly noisy copies | Grouping | 0% (30.6% without grouping) |
| Widen the range | Only the median is scored | 0% |
| Shift a copy at some hours or one horizon | Rebuilt from earlier miners and public facts, so not paid | 0% |
| **Blend a copy with the bar** | Same rule, partly | **Open: paid 3.1%** (was 12.1%) |
| Repost another miner's ciphertext | Hotkey sealed inside the message | Rejected: sealed by a different key |
| Commit after the close | Entries read at the close block | Never read |
| Overwrite with another round's message | Round sealed inside | Rejected: wrong round |
| Value above capacity | Whole message rejected | Rejected |
| Skip hard periods | 80% daily coverage | Partly open |
| Resell a public forecast | None | Paid only if it adds accuracy |
| Owner favours itself | Owner keys excluded from pay | Tested; owner still controls code and bar |

## Known limits
- **A copier with a cleverer edit can be paid.** The rule recognises linear edits using the bar, the time of
  day and the horizon. An edit that depends on something else, such as cloud cover, is not recognised. Blended
  copies still earn a little, from evaluation windows where the original did not qualify.
- **The original must register first.** The rule treats the later miner as the copy. An honest miner that
  registers after a near-identical one is not paid.
- **Sybil resistance is partial.** Variants further apart than the grouping distance count as separate miners.
- Honest miners with near-identical models collapse into one paid place.
- Truth is a modelled estimate that gets revised; Sunbar scores it once, 6 hours after the period.
- Sealing and opening worked on testnet (subnet 806). The attacks have been run only against a simulated chain.
- Dependency and code audit: [AUDIT.md](AUDIT.md).

## Secrets
No keys, recovery phrases or passwords belong in this repository.
