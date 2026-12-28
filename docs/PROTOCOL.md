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

## Validator rules
Built in `sunbar/validator.py`.
- Read commitments at the close block and decrypt them itself.
- Accept only entries written at or before that block, targeting the round's reveal round.
- A close missed by more than 45 minutes voids the round for everyone.
- Use only NESO files issued at or before `H - 45 min` and outturn for periods ending by `H - 60 min`.
- Void an item if outturn is missing after 24 h or is impossible. NESO below 200 MW is night: no item.
- An outturn is written once, 6 hours or more after the period. Later revisions are not applied.
## Sealing on chain (measured)
Spike run on a **local** chain, runtime spec 603 (the same as testnet on 28 Dec). Raw results:
[`chain_spike_local.json`](../results/chain_spike_local.json), [`chain_limits_local.json`](../results/chain_limits_local.json).
The limits have not been re-measured on testnet; the commit, read and reveal round trip works on subnet 806.

| Question | Result |
|---|---|
| Sealed, read back at a chosen block, opened after the drand round | Decrypted bytes equal the sent bytes |
| Open before the reveal round | Not possible |
| Another hotkey posts the same ciphertext | `decode` rejects it: sealed by a different key |
| Overwrite before the reveal | Latest write replaces it; the earlier block still shows the first |
| Size | 63 bytes of message, 317 bytes of ciphertext |
| Commits per epoch (360 blocks) | 9, limited by 3100 bytes of space; Sunbar needs about 2.4 |
| Signer | The miner **hotkey**, with a balance of 0 |
| Reveal | The chain also reveals the entry by itself, so the validator reads at the close block |
