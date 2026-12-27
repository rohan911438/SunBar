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
| Scoring and payout | Skill, grouping, marginal gain, weights | `sunbar/scoring.py` | Built, tested |
| Bar builder | Corrected NESO baseline | `scripts/replay.py` | Built for history; live version not built |
| Reference miner | Small quantile model | `scripts/replay_v2.py` | Built for history; live version not built |
| Chain adapter | Timelock, commit, read, set weights | none | **Not built** |
| Collector and ledger | Snapshots, hashes, replay of a day | none | Not built |
| Feed and scorecard | `GET /solar` | none | Not built |

## Why a subnet

- Truth arrives every half hour and scoring is arithmetic.
- Miners can differ in weather sources and models.
- The answer does not exist when it is submitted, so it cannot be looked up.

It is not worth running if one public model captures all the skill. [EVALUATION.md](EVALUATION.md) tracks that risk.
