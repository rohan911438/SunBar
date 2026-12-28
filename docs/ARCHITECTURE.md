# Architecture

```
NESO forecast, PV_Live outturn            weather (miner's choice)
          |                                        |
          v                                        v
     VALIDATOR                                  MINERS
          ^        sealed 63-byte forecasts        |
          +------------- BITTENSOR CHAIN <---------+
          |              (weights go back)
          v
   forecast feed and public scorecard
```

## Components

| Component | Job | Code | Status |
|---|---|---|---|
| Message format | Encode and validate a forecast | `sunbar/protocol.py` | Built, tested |
| Scoring and payout | Calibrate, skill, grouping, marginal gain, weights | `sunbar/scoring.py` | Built, tested |
| Bar | Corrected NESO, one code path for history and live | `sunbar/bar.py` | Built, tested |
| Reference miner | Small quantile model | `sunbar/model.py`, `neurons/miner.py` | Built, run on a local chain |
| Chain adapter | Timelock, commit, read at a block, set weights | `sunbar/chain.py` | Built, run on a local chain |
| Validator and ledger | Take, open, settle, score, replay | `sunbar/validator.py`, `sunbar/ledger.py` | Built, tested |
| Collector | Append-only hashed snapshots | `sunbar/collector.py` | Built, running |
| Feed and website | `GET /solar`, `GET /scorecard`, pages | `sunbar/feed.py`, `web/` | Built; hosted on Vercel and Render |
| Attack miners | Test our own subnet | `sunbar/attacks.py` | Built |

"Local chain" means a subtensor node in Docker with runtime spec 603. Since 28 December the miner and
validator run on **testnet subnet 806**, hosted as one process (`deploy/node.py`).

## Why a subnet

- Truth arrives every half hour and scoring is arithmetic.
- Miners can differ in weather sources and models.
- The answer does not exist when it is submitted, so it cannot be looked up.

It is not worth running if one public model captures all the skill. [EVALUATION.md](EVALUATION.md) tracks that risk.
