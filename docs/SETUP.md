<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Setup

Linux or WSL (Windows is not supported natively by Bittensor). Python 3.12 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m unittest discover -s tests -t . -v    # no data needed

bash scripts/download_data.sh                   # about 1.2 GB
python scripts/replay.py                        # builds the bar; first model
python scripts/replay_v2.py                     # reference model
python scripts/simulate.py                      # payout on real data
python scripts/train_miner.py                   # rebuild models/
python scripts/attack_table.py                  # attacks against the validator code
```

The replays take several minutes each.

## What each script feeds

```mermaid
flowchart LR
    D["download_data.sh"] --> R1["replay.py<br/>bar"] --> R2["replay_v2.py<br/>reference model"] --> S["simulate.py<br/>payout"]
    R2 --> T["train_miner.py<br/>models/"]
    T --> A["attack_table.py"]
```

## Website and feed
```bash
python -m sunbar.feed --ledger data/ledger-test-<netuid>.db      # http://127.0.0.1:8000
```

## Miner and validator
[MINING.md](MINING.md) and [OPERATIONS.md](OPERATIONS.md). The local-chain walkthrough is in MINING.md;
to run a validator there, use `neurons/validator.py --network local --netuid 2 --wallet validator
--wallet-path ~/.sunbar-local/wallets`.
