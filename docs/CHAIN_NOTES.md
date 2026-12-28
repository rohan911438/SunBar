<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Chain calls (read from the installed SDK, not from memory)

Checked **28 Dec 2026** with `bittensor` **11.3.17**, testnet runtime **spec 603**.

```mermaid
flowchart LR
    CK["Coldkey<br/>(password, offline)"] --> R["register subnet and neurons"]
    HK["Hotkey<br/>(on the server)"] --> S["seal forecasts"]
    HK --> W["set weights"]
```

## Testnet state at preflight
| Item | Value |
|---|---|
| `sunbar` coldkey balance | 20 TAO |
| Subnet registration cost | 1 TAO (floating, read again before sending) |

## Who signs what
| Action | SDK call | Signer | Needs the coldkey password |
|---|---|---|---|
| Register subnet | `bt.RegisterSubnet(hotkey_ss58=None)` | coldkey | **yes** |
| Start emissions | `bt.StartCall(netuid)` | coldkey (owner) | **yes** |
| Register a neuron | `bt.BurnedRegister(netuid, hotkey_ss58, max_burn_tao)` | coldkey | **yes** |
| Set hyperparameter | `bt.SetHyperparameter(netuid, name, value)` | coldkey (owner) | **yes** |
| Seal a forecast | `bt.calls.Commitments.set_commitment(netuid, info)` | hotkey | no |
| Set weights | `bt.SetWeights(netuid, uids, weights)` | hotkey | no |

The channel commitment (`bt.SetChannelCommitment`) is paid by the coldkey, so a
miner would need its coldkey online every round. Sunbar uses the older
hotkey-signed `set_commitment` instead.

## Sealing
```python
sealed = bt.timelock.encrypt(payload, reveal_round=r)
info = {"fields": [{"TimelockEncrypted": {"encrypted": sealed.encrypted,
                                          "reveal_round": sealed.reveal_round}}]}
call = bt.calls.Commitments.set_commitment(netuid, info)
client.submit_call(call, wallet)
```
- The chain reveals timelocked entries by itself into `Commitments.RevealedCommitments`.
- Pending entries are in `Commitments.CommitmentOf[netuid, hotkey]`, with the block they were written at.
- `bt.timelock.decrypt` can also open the ciphertext off chain once the drand round is out.
