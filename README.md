# Sunbar

**A Bittensor subnet design that pays only for solar forecasts that add information.**
Track 1 (Build a Subnet), Bittensor Global Hackathon 2026.

Miners forecast Great Britain's solar output 1 to 6 hours ahead, with a range, and seal it before the outcome exists. They are paid only for what they add beyond a corrected version of the free public forecast and beyond other miners.

**Live website:** <https://sunbar-sable.vercel.app> (the scorecard updates while the validator PC is on).

## Status

| Part | State |
|---|---|
| Message format, scoring, payout | **Built**, 54 tests |
| Historical replay on 2024-2025 data | **Run** |
| Miner, validator, collector, feed, website | **Built**, running on a local chain (runtime spec 603) |
| Sealed commit and reveal | **Proven** on a local chain |
| Testnet | **Subnet 806**: a sealed forecast was committed, read and opened on 28 December |

## Results so far
- Simple corrections cut the public forecast's error by **15% to 29%** (702 to 502 MW at 1 hour, 2025).
- A small model using five weather models adds **6.9% to 8.0%** beyond that, above our 3% pass mark (2025 had
  been looked at before; see [EVALUATION.md](docs/EVALUATION.md)).
- In a payout run on real data, echoes, exact copies and widened ranges earned **nothing**.
- A copy blended with the public forecast, or shifted at midday only, is **still paid about 12%**. See [SECURITY.md](docs/SECURITY.md).

## Quick start (Linux or WSL)
```bash
pip install -r requirements.txt
python -m unittest discover -s tests -t . -v
```
Full steps: [docs/SETUP.md](docs/SETUP.md).

## Website
```bash
python -m sunbar.feed --ledger data/ledger-test-<netuid>.db     # http://127.0.0.1:8000
```

## Documents
| | |
|---|---|
| [Whitepaper](whitepaper/Sunbar-whitepaper.pdf) | The full design |
| [TRACK](docs/TRACK.md) | Submission checklist and judging map |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Components and what is built |
| [PROTOCOL](docs/PROTOCOL.md) | Rounds and message format |
| [INCENTIVE_MECHANISM](docs/INCENTIVE_MECHANISM.md) | Scoring and payout |
| [SECURITY](docs/SECURITY.md) | Attacks, defences, open holes |
| [EVALUATION](docs/EVALUATION.md) | Measured results |
| [MINING](docs/MINING.md) | Run a miner |
| [OPERATIONS](docs/OPERATIONS.md) | Unattended run |
| [CHAIN_NOTES](docs/CHAIN_NOTES.md) | SDK calls and who signs |
| [BUSINESS](docs/BUSINESS.md) | Market and go-to-market |
| [ROADMAP](docs/ROADMAP.md) | Dates |
| [DISCLOSURE](docs/DISCLOSURE.md) | Pre-existing work, data, tools |

## Layout
```
sunbar/     protocol, scoring, bar, chain, miner, validator, feed
neurons/    miner, validator and attacker programs
web/        website and scorecard
ops/        keep-alive scripts
models/     the trained reference model
scripts/    data download, replay, simulation, local chain
tests/      unit tests
results/    raw output of the runs
docs/       documentation
whitepaper/ paper and its source
```

Supported by National Energy SO Open Data. PV_Live data from Sheffield Solar (CC BY 4.0). Weather data by Open-Meteo.com.
