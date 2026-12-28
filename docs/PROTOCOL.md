<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Protocol

## Task
National GB solar output in MW, **1, 2, 4 and 6 hours ahead**, as quantiles q10, q50, q90.

## Round timing
48 rounds a day, one per half-hour boundary `H` (UTC), including at night.

```mermaid
flowchart LR
    A["Commit window<br/>up to close"] --> B["CLOSE<br/>H − 15 min"] --> C["REVEAL (drand)<br/>H − 10 min"] --> D["Boundary H"] --> E["Targets start<br/>H + 1, 2, 4, 6 h"] --> F["Scored<br/>6 h after each period"]
```

## Message: 63 bytes, big-endian

| Offset | Bytes | Field |
|---|---|---|
| 0 | 1 | version = 1 |
| 1 | 2 | netuid |
| 3 | 32 | miner hotkey public key |
| 35 | 4 | round id = `H / 1800` |
| 39 | 24 | 12 × `uint16`: (q10, q50, q90) per horizon; `65535` ×3 skips a horizon |

The whole message is rejected for a wrong length, version, netuid, hotkey or round, or a value above installed
capacity. Crossed quantiles are sorted.

## Validator rules
Built in [`sunbar/validator.py`](../sunbar/validator.py).

- Read commitments at the close block and decrypt them itself.
- Accept only entries written at or before that block and aimed at the round's reveal.
- A close missed by more than 45 minutes voids the round for everyone.
- Use only NESO files issued at or before `H − 45 min` and outturn for periods ending by `H − 60 min`.
- Void an item if outturn is missing after 24 h or is impossible. NESO below 200 MW is night: no item.
- An outturn is written once, 6 hours or more after the period. Later revisions are not applied.

## Sealing on chain (measured)
Spike run on a **local** chain, runtime spec 603. Raw results:
[`chain_spike_local.json`](../results/chain_spike_local.json), [`chain_limits_local.json`](../results/chain_limits_local.json).
The limits have not been re-measured on testnet; the commit, read and reveal round trip works on subnet 806.

| Question | Result |
|---|---|
| Sealed, read back at a chosen block, opened after the drand round | Decrypted bytes equal the sent bytes |
| Open before the reveal round | Not possible |
| Another hotkey posts the same ciphertext | Rejected: sealed by a different key |
| Overwrite before the reveal | Latest write replaces it; the earlier block still shows the first |
| Size | 63 bytes of message, 317 bytes of ciphertext |
| Commits per epoch (360 blocks) | 9, limited by 3100 bytes of space; Sunbar needs about 2.4 |
| Signer | The miner **hotkey**, with a balance of 0 |
| Reveal | The chain also reveals the entry by itself, so the validator reads at the close block |
