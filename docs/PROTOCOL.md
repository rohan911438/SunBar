# Protocol

## Task
National GB solar output in MW, **1, 2, 4 and 6 hours ahead**, as quantiles q10, q50, q90.

## Round
48 rounds a day, one per half-hour boundary `H` (UTC), including at night.

| Step | When |
|---|---|
| Miners commit | After the previous reveal, up to the close block |
| Close | `H - 15 min` |
| Reveal (drand) | At least 5 minutes after close |
| Target periods | Start at `H + 1, 2, 4, 6 h` |
| Provisional score | 6 hours after each target period |
| Final score | Day `D+4`, after 12:00 |

## Message (63 bytes, big-endian)

| Bytes | Field |
|---|---|
| 1 | version = 1 |
| 2 | netuid |
| 32 | miner hotkey public key |
| 4 | round id = `H / 1800` |
| 24 | 12 x uint16: (q10, q50, q90) for each horizon; `65535` x3 skips a horizon |

The whole message is rejected for a wrong length, version, netuid, hotkey or round, or a value above installed capacity. Crossed quantiles are sorted.

## Validator rules (specified, not yet built)
- Read commitments at the close block and decrypt them itself.
- Accept only entries written at or before that block, targeting the round's reveal.
- A missed close voids the round for everyone.
- Use only NESO files fetched before the close.
- Void an item if outturn is missing after 24 h, NESO is below 200 MW, or the actual is impossible.
