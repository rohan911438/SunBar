<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Design

> **One sentence:** pay only for accuracy that was not already there.

## Goals and non-goals

| Goal | How it is met |
|---|---|
| Reward new information only | A corrected baseline, a refit of every median, marginal-gain payout |
| Nobody can see a forecast early | drand-timelocked commitments on chain |
| Anyone can check the outcome | Public outturn, public scorecard, repeatable ledger |
| Cheap to join | One hotkey, one 63-byte commitment every half hour, no server |
| Cheap to validate | Arithmetic only, no GPU, no judge model |

| Non-goal | Reason |
|---|---|
| Regional or site-level forecasts | No open, fast ground truth for them yet |
| Intraday trading signals | The score arrives 6 hours after the period |
| A token or mainnet launch | Not planned or funded |

## The idea in one picture

```mermaid
flowchart TB
    subgraph free["Free to anyone: earns nothing"]
      N[NESO forecast] --> Bar
      L[Recent level] --> Bar
      E[Latest error] --> Bar
      Bar((Bar))
    end
    subgraph new["Costs effort: can be paid"]
      W[Better weather sources]
      S[Satellite imagery]
      Mo[Better modelling]
    end
    Bar --> G{Improvement}
    W --> G
    S --> G
    Mo --> G
    G --> Pay[Weight]
```

## Decisions

| # | Decision | Alternative rejected | Reason | Cost accepted |
|---|---|---|---|---|
| 1 | Baseline is a **corrected** forecast | Raw NESO | Corrections alone cut error 15–29% and need no skill | Miners have a harder target |
| 2 | **Median only**, refitted | Score submitted quantiles | Stretch, shift and rescale edits vanish | Miners cannot earn for better ranges |
| 3 | **Commit-reveal** on chain | Validator queries miners | No leak, no peeking, no server to attack | 317 bytes of ciphertext per round |
| 4 | Later miner that can be **rebuilt** from earlier ones is unpaid | Similarity threshold alone | Blends and part-time shifts beat a distance test | An honest near-twin registering later is unpaid |
| 5 | **Marginal gain** payout | Rank by skill | The second copy of a good idea adds nothing | Similar honest miners collapse into one place |
| 6 | **Withhold** the unearned | Always pay out 100% | Paying the best of weak miners buys nothing | Emissions can be burned |
| 7 | Bootstrap **lower bound**, not the mean | Point estimate | Luck should not be paid | New miners wait at least 5 days |

Decision 2 and decision 4 came out of attacking our own design: a copy shifted by 100 MW once earned
**30.1%**. The history is kept in [EVALUATION](EVALUATION.md#what-changed-and-how-it-was-chosen).

## Threat model

| Actor | Wants | Main defence |
|---|---|---|
| Free rider | Pay for the public forecast | The bar is refitted like a miner |
| Copier | Pay for another miner's work | Timelock, hotkey inside the message, derived-miner test |
| Sybil | Many places for one model | Grouping and marginal gain |
| Cherry-picker | Answer only easy periods | 80% daily coverage, missing answer scores as the bar |
| Late submitter | Commit after seeing data | Entries are read at the close block |
| Owner | Pay itself | Owner hotkeys are excluded from pay |

**Trust assumptions.** The subnet owner writes the bar and the code and currently runs the only validator.
PV_Live is a modelled estimate. drand must release on time. These are stated, not solved.

Details and measured results: [SECURITY](SECURITY.md).
