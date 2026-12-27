# Security and anti-cheat

## Attacks

| Attack | Defence | State |
|---|---|---|
| Echo the bar | No skill, so not eligible | Tested: 0% paid |
| Exact copy of a forecast | Same group, one place | Tested: 0% paid |
| 20 slightly noisy copies | Grouping | Real-data run: 0% paid (6.7% without grouping) |
| **Widen another forecast's range** | None effective | **Open: paid 11.3% in the real-data run** |
| Copy a sealed ciphertext | Hotkey sealed inside the message | Decode test only |
| Late or overwritten commit | Validator reads at the close block | Specified, not built |
| Malformed or absurd values | Fixed integer format, whole message rejected | Tested |
| Skip hard periods | 80% daily coverage | Partly open |
| Resell a public forecast | None | Paid only if it adds accuracy |
| Owner favours itself | Owner keys excluded from pay | Tested; owner still controls code and bar |

## Known limits
- **Sybil resistance is partial.** Variants that differ by more than the grouping distance are treated as separate miners.
- Honest miners with near-identical models collapse into one paid place.
- Truth is a modelled estimate that gets revised.
- Timelock sealing has not been tested on testnet.

## Secrets
No keys, recovery phrases or passwords belong in this repository.
