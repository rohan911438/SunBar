# Security and anti-cheat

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
| **Blend a copy with the bar** | None beyond grouping | **Open: paid 12.1%** |
| **Shift a copy at midday only** | Grouping, partly | **Open: paid 11.6%** |
| Repost another miner's ciphertext | Hotkey sealed inside the message | Rejected: sealed by a different key |
| Commit after the close | Entries read at the close block | Never read |
| Overwrite with another round's message | Round sealed inside | Rejected: wrong round |
| Value above capacity | Whole message rejected | Rejected |
| Skip hard periods | 80% daily coverage | Partly open |
| Resell a public forecast | None | Paid only if it adds accuracy |
| Owner favours itself | Owner keys excluded from pay | Tested; owner still controls code and bar |

## Known limits
- **A copier who changes the shape of a forecast can be paid.** The correction removes a constant shift and a
  rescaling. It does not remove a blend with the bar or a shift at some hours only. Both need the attacker to
  run the same public model as an honest miner, since no forecast is visible before the close.
- **Sybil resistance is partial.** Variants further apart than the grouping distance count as separate miners.
- Honest miners with near-identical models collapse into one paid place.
- Truth is a modelled estimate that gets revised; Sunbar scores it once, 6 hours after the period.
- Sealing and opening worked on testnet (subnet 806). The attacks have been run only against a simulated chain.
- Dependency and code audit: [AUDIT.md](AUDIT.md).

## Secrets
No keys, recovery phrases or passwords belong in this repository.
