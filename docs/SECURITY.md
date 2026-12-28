# Security and anti-cheat

## Attacks
Share of the miner reward on real 2025 data ([EVALUATION.md](EVALUATION.md)); pipeline results from
[`attacks_sim.json`](../results/attacks_sim.json), where every attack runs through the validator code.

| Attack | Defence | Result |
|---|---|---|
| Echo the bar | The bar is calibrated like a miner | 0% |
| Exact copy of a model | Same group, one place | 0% |
| 20 slightly noisy copies | Grouping | 0.6% (17.4% without grouping) |
| Widen the range | Only the median is scored | 0% (9.7% before the fix) |
| **Copy a model and shift it by 100 MW** | Partial: calibration removes some of the shift | **Open: paid 16.7%** (7.6% before the fix) |
| Repost another miner's ciphertext | Hotkey sealed inside the message | Rejected: sealed by a different key |
| Commit after the close | Entries read at the close block | Never read |
| Overwrite with another round's message | Round sealed inside | Rejected: wrong round |
| Value above capacity | Whole message rejected | Rejected |
| Skip hard periods | 80% daily coverage | Partly open |
| Resell a public forecast | None | Paid only if it adds accuracy |
| Owner favours itself | Owner keys excluded from pay | Tested; owner still controls code and bar |

## Known limits
- **The shifted copy is the main hole.** Nobody can see another miner's forecast before the close, so this
  needs the attacker to run the same public model and add a constant. The errors are calibrated in units of
  the bar's width, so a constant in MW is only partly removed.
- **Sybil resistance is partial.** Variants further apart than the grouping distance count as separate miners.
- Honest miners with near-identical models collapse into one paid place.
- Truth is a modelled estimate that gets revised; Sunbar scores it once, 6 hours after the period.
- Sealing and opening worked on testnet (subnet 806). The attacks have been run only against a simulated chain.
- Dependency and code audit: [AUDIT.md](AUDIT.md).

## Secrets
No keys, recovery phrases or passwords belong in this repository.
