<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Architecture

## Components

```mermaid
flowchart TB
    subgraph data["Data layer"]
      SR["sources.py · fetch"] --> CO["collector.py · hashed, append-only snapshots"]
      CO --> IN["inputs.py · one view of history + live"]
    end
    subgraph core["Core"]
      BA["bar.py"]
      PR["protocol.py"]
      SC["scoring.py"]
    end
    subgraph neuron["Neurons"]
      MI["miner loop + model.py"]
      VA["validator.py + ledger.py"]
    end
    CH["chain.py · timelock, commit, weights"]
    FE["feed.py · /solar /scorecard"]
    IN --> BA
    BA --> MI
    BA --> VA
    PR --> MI
    PR --> VA
    SC --> VA
    MI --> CH
    VA <--> CH
    VA --> FE
```

| Component | Job | Code |
|---|---|---|
| Message format | Encode and validate a forecast | [`sunbar/protocol.py`](../sunbar/protocol.py) |
| Bar | Corrected NESO, one code path for history and live | [`sunbar/bar.py`](../sunbar/bar.py) |
| Scoring and payout | Refit, skill, grouping, marginal gain, weights | [`sunbar/scoring.py`](../sunbar/scoring.py) |
| Reference miner | Small LightGBM quantile model | [`sunbar/model.py`](../sunbar/model.py), [`neurons/miner.py`](../neurons/miner.py) |
| Chain adapter | Timelock, commit, read at a block, set weights | [`sunbar/chain.py`](../sunbar/chain.py) |
| Validator and ledger | Take, open, settle, score | [`sunbar/validator.py`](../sunbar/validator.py), [`sunbar/ledger.py`](../sunbar/ledger.py) |
| Collector | Append-only hashed snapshots | [`sunbar/collector.py`](../sunbar/collector.py) |
| Feed and website | Public API and pages | [`sunbar/feed.py`](../sunbar/feed.py), [`web/`](../web) |
| Attack miners | Test our own subnet | [`sunbar/attacks.py`](../sunbar/attacks.py) |

## Deployment

```mermaid
flowchart LR
    U["👤 Visitor"] --> V["Vercel<br/>static site + rewrites"]
    V -- "/solar · /scorecard" --> R
    subgraph R["Render free web service · deploy/node.py"]
      API["HTTP API thread"]
      LOOP["miner loop + validator loop"]
      KA["keep-awake thread"]
    end
    LOOP <--> PG[("Render Postgres<br/>snapshots · ledger · history")]
    API --> PG
    LOOP <--> CH[["Testnet subnet 806"]]
    LOOP <-- HTTPS --> EXT["NESO · PV_Live · Open-Meteo"]
```

The host's disk is wiped on restart, so the ledger and 100 days of input history are kept in Postgres.
Only **hotkeys** are on the server; no coldkey or recovery phrase.

## Life of a round

```mermaid
stateDiagram-v2
    [*] --> Open: previous reveal
    Open --> Taken: close block read
    Open --> Night: no daylight item
    Open --> Void: close missed by 45 min, or no bar
    Taken --> Opened: drand releases
    Opened --> Settled: outturn, 6 h or more later
    Opened --> Void: no outturn after 24 h, or impossible
    Settled --> Scored
    Scored --> [*]
```

## Ledger

```mermaid
erDiagram
    ROUNDS ||--o{ ITEMS : has
    ROUNDS ||--o{ SEALED : receives
    SEALED ||--o{ FORECASTS : "opens into"
    RUNS }o--o{ ITEMS : scores
    ROUNDS { int boundary PK
             int close_block
             string status }
    ITEMS { int boundary PK
            int lead PK
            real b10_b50_b90
            real y }
    SEALED { int boundary PK
             string hotkey PK
             blob payload
             int block }
    FORECASTS { string hotkey PK
                int lead PK
                real q10_q50_q90 }
    RUNS { int run_at PK
           json weights
           real withheld }
```

## Failure handling

| Failure | What happens |
|---|---|
| Weather service or model fails | Miner logs `fallback` and sends the bar, keeping coverage |
| Chain unreachable | Validator retries on the next tick; last weights stay on chain |
| Close block missed by 45 minutes | Round is voided for everyone and counted on the scorecard |
| One bad ciphertext | Recorded with a reason; the others are still opened |
| Outturn missing or impossible | Item voided |
| Process restart | Every row has a natural key, so nothing is counted twice |
| Site cannot reach fresh data | Pages say "not live" with the last publish time |

## Why a subnet

- Truth arrives every half hour and scoring is arithmetic.
- Miners can differ in weather sources and models.
- The answer does not exist when it is submitted, so it cannot be looked up.

It is not worth running if one public model captures all the skill. [EVALUATION](EVALUATION.md) tracks that risk.
