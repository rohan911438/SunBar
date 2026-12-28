# Sunbar ☀️

**A Bittensor subnet that pays only for solar forecasts that add information.**

Track 1 (Build a Subnet) · Bittensor Global Hackathon 2026 · **Testnet subnet `806`**

| | |
|---|---|
| **Live website** | <https://sunbar-sable.vercel.app> |
| **Live scorecard** | <https://sunbar-sable.vercel.app/scorecard.html> |
| **Whitepaper (PDF)** | <https://sunbar-sable.vercel.app/Sunbar-whitepaper.pdf> |
| **Join as a miner** | [docs/MINING.md](docs/MINING.md) |
| **Judging map** | [docs/TRACK.md](docs/TRACK.md) |

---

## Contents
[Problem](#the-problem) · [Solution](#the-solution) · [How a round works](#how-a-round-works) ·
[Incentive mechanism](#incentive-mechanism) · [Anti-cheat](#security-and-anti-cheat) · [Results](#results) ·
[Architecture](#architecture) · [Why Bittensor](#why-bittensor) · [Market](#market-and-go-to-market) ·
[Run it](#run-it) · [Status and limitations](#status-and-limitations) · [Roadmap](#roadmap)

## The problem

Solar output changes with cloud, and whoever has to schedule or balance it pays for the forecast error.
Buying a better forecast is hard to do with confidence: its value only shows afterwards, and only against an
alternative.

A network that pays for forecasts has a sharper version of the same problem. Great Britain's system operator,
NESO, already publishes a free solar forecast. A miner can copy it, apply a spreadsheet correction, or copy
another miner, and look skilful. **Paying for accuracy alone pays for work nobody did.**

## The solution

Sunbar pays for **information that was not already there**.

1. **A hard baseline, the "bar".** NESO's forecast, corrected for its recent level and latest error, with a
   range built from its past errors. These corrections are free to anyone, so they earn nothing.
2. **Sealed forecasts.** Miners commit before the answer exists, encrypted with a drand timelock. Nobody,
   including the validator, can read a forecast before the round closes.
3. **Pay for the margin.** A miner earns only for reducing the error of the bar and of the miners already
   accepted. Copies and derived forecasts share or lose their place.
4. **Withhold what was not earned.** If nobody adds accuracy, the feed serves the bar, the reward goes
   unpaid and the public scorecard says so.

**The task:** Great Britain's national solar generation in MW, **1, 2, 4 and 6 hours ahead**, as three
quantiles (low q10, middle q50, high q90). A round closes every half hour.

## How a round works

```mermaid
sequenceDiagram
    participant D as Public data
    participant M as Miner
    participant C as Bittensor chain
    participant V as Validator
    participant U as Users
    D->>M: weather and NESO forecast
    M->>C: 63-byte forecast, sealed with a timelock
    Note over C: close, 15 minutes before the half hour
    V->>C: read sealed entries at the close block
    D->>V: inputs that build the bar
    Note over C,V: drand releases the key, entries open
    D->>V: actual output (PV_Live)
    V->>V: score 6 hours after the period
    V->>C: set weights
    V->>U: forecast feed and scorecard
```

The message carries the round, subnet and the sender's hotkey inside the encryption, so a copied ciphertext
is rejected. Format and validator rules: [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Incentive mechanism

Code: [`sunbar/scoring.py`](sunbar/scoring.py). Full description:
[docs/INCENTIVE_MECHANISM.md](docs/INCENTIVE_MECHANISM.md).

| Step | Rule | What it stops |
|---|---|---|
| 1. Median only | Only a miner's q50 is used. The validator refits it on past outturns and builds the range itself; the bar gets the same treatment | Stretched ranges, constant shifts, rescaling, echoing the bar |
| 2. Skill | Pinball loss against the bar, recent days weighted more, 20th-percentile bound over resampled days | Lucky short runs |
| 3. Eligibility | 5 or more scored days, 80% or more of each day's periods, lower bound above 0.5% | Cherry-picking easy periods |
| 4. Derived miners | A later miner that can be rebuilt from earlier miners, the bar, time of day and horizon is not paid | Blends and part-time shifts of a copy |
| 5. Grouping | Near-identical forecasts share one place | Sybil copies with added noise |
| 6. Marginal gain | A miner is accepted only if it improves the combined forecast | Redundant miners |
| 7. Payout | Weight follows the gain; the rest is **withheld**. The owner's own keys are never paid | Paying for nothing, owner self-dealing |

## Security and anti-cheat

Share of the miner reward each trick took in a replay on real **2025** data. Every miner was run by us.

| Trick | Share |
|---|---|
| Echo the bar | 0% |
| Exact copy | 0% |
| 20 slightly noisy copies | 0% |
| Widened range | 0% |
| Copy shifted up or down, or rescaled | 0% |
| Copy shifted at some hours or one horizon only | 0% |
| **Copy blended 70:30 with the bar** | **3.1% (still open)** |

Replays of a ciphertext, late commits, wrong-round messages and impossible values are rejected by the
validator. Known holes are listed openly in [docs/SECURITY.md](docs/SECURITY.md): an edit that depends on
other information, such as cloud cover, is not recognised.

## Results

Replay on historical data: trained on the past only, 2025 as the test year.

**Average error of the middle forecast (MW, lower is better)**

| Horizon | NESO | Corrected bar | Reference model |
|---|---|---|---|
| 1 h | 702 | 502 | **471** |
| 2 h | 701 | 550 | **511** |
| 4 h | 686 | 572 | **532** |
| 6 h | 677 | 574 | **535** |

- Simple corrections alone cut the public forecast's error by **15% to 29%**. That is why they are inside
  the bar.
- The reference model (LightGBM on free data from five weather models) adds **6.9% to 8.0%** skill beyond the
  bar, above the 3% pass mark we set in advance. Winter is weaker (3.6% to 5.9%).
- In the payout replay the weather model took **78.2%** of the miner reward, a model without weather data 0%,
  and 18.7% was withheld.

> **Read before quoting.** 2025 was examined several times while the model and rules were being built, so
> these are not clean out-of-sample figures. Live rounds are the real test. Failed attempts are kept in
> [docs/EVALUATION.md](docs/EVALUATION.md) and [`results/`](results).

## Architecture

```mermaid
flowchart LR
    subgraph Data
      N[NESO forecast]
      P[PV_Live outturn]
      W[Open-Meteo weather]
    end
    subgraph Hosted["Hosted node (Render)"]
      MI[Reference miner]
      VA[Validator]
      API[Public API]
      DB[(Postgres:<br/>ledger and history)]
    end
    CH[[Bittensor testnet<br/>subnet 806]]
    WEB[Website on Vercel]
    W --> MI
    N --> MI
    MI -- sealed forecast --> CH
    CH -- sealed entries --> VA
    VA -- weights --> CH
    N --> VA
    P --> VA
    VA <--> DB
    VA --> API --> WEB
    OM[Outside miners] -- sealed forecast --> CH
```

| Component | Job | Code |
|---|---|---|
| Protocol | Encode and validate the 63-byte forecast | [`sunbar/protocol.py`](sunbar/protocol.py) |
| Bar | The corrected public forecast, one code path for replay and live | [`sunbar/bar.py`](sunbar/bar.py) |
| Scoring | Refit, skill, derived and grouped miners, weights | [`sunbar/scoring.py`](sunbar/scoring.py) |
| Chain adapter | Timelock, commit, read at a block, set weights | [`sunbar/chain.py`](sunbar/chain.py) |
| Validator and ledger | Take, open, settle, score; every step repeatable | [`sunbar/validator.py`](sunbar/validator.py), [`sunbar/ledger.py`](sunbar/ledger.py) |
| Miner | Reference model; falls back to the bar, never silent | [`sunbar/model.py`](sunbar/model.py), [`neurons/miner.py`](neurons/miner.py) |
| Feed and website | `GET /solar`, `GET /scorecard`, pages | [`sunbar/feed.py`](sunbar/feed.py), [`web/`](web) |
| Hosted node | Miner, validator and API in one process, state in Postgres | [`deploy/`](deploy) |

**Stack:** Python, Bittensor SDK, drand timelock, LightGBM, NumPy, pandas, SQLite and Postgres, plain
HTML/CSS/JavaScript with three.js. Runs on free tiers. More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### The public API
```bash
curl https://sunbar-sable.vercel.app/solar       # latest opened round
curl https://sunbar-sable.vercel.app/scorecard   # daily error, bad days included
```
The hosted service sleeps and restarts on a free tier, so a first request can take up to a minute.

## Why Bittensor

- **Truth arrives every half hour** and scoring is arithmetic, with no judge.
- **Miners can genuinely differ:** weather sources, satellite imagery, spatial detail, modelling.
- **The answer cannot be looked up**, because it does not exist when the forecast is sealed.
- **Emissions buy competition** on a problem where a single in-house model stops improving.

It is **not** worth running if one public model captures all the available skill. The replay and the live
scorecard exist to find that out.

## Market and go-to-market

**A hypothesis, with no customers yet.** Great Britain is the test bench: a free incumbent, public outturn and
open licences. India is the intended business, because solar plants pay **deviation charges** when output
misses schedule. The steps are to publish the scorecard, ask small buyers what a miss costs them, and offer at
most two free pilots judged by a target agreed in advance. Details and risks:
[docs/BUSINESS.md](docs/BUSINESS.md).

## Run it

Linux or WSL2, Python 3.12 or newer.

```bash
git clone https://github.com/rohan911438/SunBar && cd SunBar
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -t .        # 73 tests, no data or chain needed
```

| I want to | Guide |
|---|---|
| Run a miner on subnet 806 | [docs/MINING.md](docs/MINING.md) |
| Reproduce the replays and simulations | [docs/SETUP.md](docs/SETUP.md) |
| Run a validator, or host the node | [docs/OPERATIONS.md](docs/OPERATIONS.md) |
| Try it on a local chain in Docker | [docs/MINING.md](docs/MINING.md#try-it-on-a-local-chain) |

**Miners are welcome**, especially with their own model or data. Running the reference model unchanged tests
the setup but earns nothing, by design. Testnet only: no token and no payment.

## Status and limitations

As of 28 December 2026.

| Item | State |
|---|---|
| Protocol, scoring, validator, miner, feed, website | Built, 73 tests |
| Sealed commit and reveal | Working on testnet subnet 806 |
| Hosted miner and validator | Running on a free tier |
| Live scores and weights on testnet | **Not yet**; payment needs 5 scored days |
| Outside miners | **None yet** |
| Independent second validator | **None yet** |
| Customers, mainnet | **None; no mainnet launch is planned or funded** |

**Limitations**
- The owner writes the code and the bar and runs the only validator.
- Truth is a modelled estimate that is revised after publication.
- A blended copy can still earn a little.
- The free hosting tier is a single point of failure.
- The free weather data is for non-commercial use; a paid service would need a licence.

## Roadmap

| When | Goal |
|---|---|
| To 10 January 2027 | Live rounds, outside miners, demo video |
| 11 January 2027 | First submission |
| To 18 January 2027 | A week or more of public live scores; final submission |
| After | Independent validator, satellite inputs, free pilots, India data partner |

## Repository layout
```
sunbar/       protocol, scoring, bar, chain, miner, validator, feed
neurons/      miner, validator and attacker programs
deploy/       hosted node and public API
web/          website and scorecard
scripts/      data download, replay, simulation, local chain
models/       trained reference model
tests/        unit and attack tests
results/      raw output of every run, failures included
docs/         documentation
whitepaper/   paper and its source
```

## More documents
[PROTOCOL](docs/PROTOCOL.md) · [ARCHITECTURE](docs/ARCHITECTURE.md) ·
[INCENTIVE_MECHANISM](docs/INCENTIVE_MECHANISM.md) · [SECURITY](docs/SECURITY.md) ·
[EVALUATION](docs/EVALUATION.md) · [AUDIT](docs/AUDIT.md) · [CHAIN_NOTES](docs/CHAIN_NOTES.md) ·
[BUSINESS](docs/BUSINESS.md) · [PITCH](docs/PITCH.md) · [ROADMAP](docs/ROADMAP.md) ·
[DEMO](docs/DEMO.md) · [DISCLOSURE](docs/DISCLOSURE.md)

## Disclosure and credits

Written during the hackathon with AI assistance (Claude Code). See [docs/DISCLOSURE.md](docs/DISCLOSURE.md).

Supported by National Energy SO Open Data. PV_Live data from Sheffield Solar (CC BY 4.0). Weather data by
[Open-Meteo.com](https://open-meteo.com) (CC BY 4.0).

## License

[MIT](LICENSE) © 2026 BROTHERHOOD. Third-party code and data keep their own licenses and terms.
