# Setup

Linux or WSL (Windows is not supported natively by Bittensor). Python 3.11 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m unittest discover -s tests -t . -v    # no data needed

bash scripts/download_data.sh                   # about 1.2 GB
python scripts/replay.py                        # builds the bar; first model
python scripts/replay_v2.py                     # reference model
python scripts/simulate.py                      # payout on real data
```

The replays take several minutes each. There is no miner or validator to run on a network yet.
