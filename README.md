<p align="center">
  <img src="docs/assets/banner.svg" alt="Sunbar: a Bittensor subnet that pays only for new solar forecast information" width="100%">
</p>

<p align="center">
  <a href="https://youtu.be/OwT3zTIXj_E"><img alt="Demo video" src="https://img.shields.io/badge/Demo-Watch_the_pitch-ff4d4d?style=for-the-badge&logo=youtube&logoColor=white"></a>
  <a href="https://www.canva.com/d/CLnYhMS_WzmADNB"><img alt="Pitch deck" src="https://img.shields.io/badge/Pitch_deck-View-a78bfa?style=for-the-badge"></a>
  <a href="https://sunbar-sable.vercel.app"><img alt="Live website" src="https://img.shields.io/badge/Website-Live-ffb43a?style=for-the-badge"></a>
  <a href="https://sunbar-sable.vercel.app/Sunbar-whitepaper.pdf"><img alt="Whitepaper" src="https://img.shields.io/badge/Whitepaper-PDF-7ad7ff?style=for-the-badge"></a>
  <a href="docs/README.md"><img alt="Documentation" src="https://img.shields.io/badge/Docs-Read-8fe3a2?style=for-the-badge"></a>
</p>

<p align="center">
  <b>Track 1: Build a Subnet · Bittensor Global Hackathon 2026</b><br>
  <img alt="Network" src="https://img.shields.io/badge/netuid-806_testnet-1f2a48">
  <img alt="Python" src="https://img.shields.io/badge/python-3.12%2B-1f2a48">
  <img alt="Tests" src="https://img.shields.io/badge/tests-73-1f2a48">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-1f2a48">
</p>

## 🎬 Pitch and demo

<p align="center">
  <a href="https://youtu.be/OwT3zTIXj_E">
    <img src="https://img.youtube.com/vi/OwT3zTIXj_E/maxresdefault.jpg" alt="Watch the Sunbar pitch and demo video" width="80%">
  </a><br>
  <a href="https://youtu.be/OwT3zTIXj_E"><b>▶ Watch the 3-minute pitch and demo</b></a>
</p>

| Start here | |
|---|---|
| 🎬 **Pitch / demo video** | <https://youtu.be/OwT3zTIXj_E> |
| 📊 **Pitch deck** (9 slides, view only) | <https://www.canva.com/d/CLnYhMS_WzmADNB> |
| 🌐 **Live website** | <https://sunbar-sable.vercel.app> |
| 📊 **Live scorecard** | <https://sunbar-sable.vercel.app/scorecard.html> |
| 📄 **Whitepaper** | <https://sunbar-sable.vercel.app/Sunbar-whitepaper.pdf> |
| ⛏️ **Join as a miner** | [docs/MINING.md](docs/MINING.md) |
| ⚖️ **Judging map** | [docs/TRACK.md](docs/TRACK.md) |

## 🔎 Verify the subnet on chain

A Bittensor subnet has **no contract address**. It is identified by its **netuid** and its owner's wallet.

| What | Value on Bittensor **testnet** |
|---|---|
| Netuid | **806** |
| Registered at block | `8757436` |
| Owner wallet (coldkey) | `5HHMP2uGAJGT1F2s9gc3KWFNDR8nCAZTj5AK3KnUAdJovS8p` |
| Owner hotkey, the validator (UID 0) | `5DAJf62rtX5LrTzFG5tef5bGmZ3JLC2gA3LFfuU4DtCn7Qiq` |
| Reference miner hotkey (UID 1) | `5ExhDtXKQEshYmDkFwusAo2HmQHMmZDHYbLHM8xKZdtaKELn` |
| Reference miner wallet (coldkey) | `5FYkcSirZ1ehmXfsAkfKvboULZc3LuyXKR8mcW8mbsi3x7yH` |

Check it yourself. No wallet is needed:

```bash
pip install bittensor
btcli subnets show 806 --network test        # owner, owner hotkey, registration block
btcli subnets metagraph 806 --network test   # the registered hotkeys and their wallets
```

These are public addresses. Both neurons are run by us.

## Contents

[Problem](#-the-problem) · [Solution](#-the-solution) · [A round](#-anatomy-of-a-round) ·
[Incentives](#-incentive-mechanism) · [The maths](#-the-maths) · [Anti-cheat](#-security-and-anti-cheat) ·
[Results](#-results) · [Architecture](#-architecture) · [Design](#-design-decisions) ·
[Whitepaper](#-whitepaper) · [Market](#-market-and-go-to-market) · [Run it](#-run-it) ·
[Status](#-status-and-limitations) · [Roadmap](#-roadmap)

---

## 🌥 The problem

Solar output changes with every cloud, and whoever schedules or balances it pays for the forecast error.

A network that pays for forecasts has a sharper version of the same problem. Great Britain's system operator,
NESO, already publishes a free solar forecast. A miner can copy it, apply a spreadsheet correction, or copy
another miner, and look skilful. **Paying for accuracy alone pays for work nobody did.**

## ✨ The solution

Sunbar pays for **information that was not already there**.

```mermaid
flowchart LR
    A["🆓 NESO forecast<br/>free to anyone"] --> B["🔧 Free corrections<br/>recent level + latest error"]
    B --> C{{"📏 THE BAR<br/>earns nothing"}}
    C --> D["⛏️ Miner's sealed median"]
    D --> E{"Better than the bar<br/>AND the other miners?"}
    E -- yes --> F["💰 Paid for the margin"]
    E -- no --> G["🚫 Nothing. Unearned<br/>reward is withheld"]
    style C fill:#ffb43a,color:#0a0d18,stroke:#ff7a3a
    style F fill:#1f6b45,color:#fff
    style G fill:#6b2b2b,color:#fff
```

| Principle | What it means |
|---|---|
| **A hard baseline** | NESO's forecast, corrected for its recent level and latest error, is free to copy, so it earns nothing |
| **Sealed first** | Forecasts are drand-timelocked. Nobody, the validator included, can read them before the round closes |
| **Pay the margin** | A miner earns only for lowering the error of the bar and of the miners already accepted |
| **Withhold the rest** | If nobody adds accuracy, the feed serves the bar and the reward goes unpaid |

**The task:** Great Britain's national solar generation in MW, **1, 2, 4 and 6 hours ahead**, as three
quantiles (q10, q50, q90). A round closes every half hour.

## ⏱ Anatomy of a round

```mermaid
sequenceDiagram
    autonumber
    participant D as 🌐 Public data
    participant M as ⛏️ Miner
    participant C as ⛓️ Bittensor chain
    participant V as ⚖️ Validator
    participant U as 👥 Users
    D->>M: weather and NESO forecast
    M->>C: 63-byte forecast, timelocked
    Note over C: Close at H − 15 min
    V->>C: read sealed entries at the close block
    D->>V: inputs that build the bar
    Note over C,V: H − 10 min, drand releases the key
    V->>V: open, check round, subnet, sender
    D->>V: measured output (PV_Live)
    Note over V: score 6 hours after each target period
    V->>C: set weights
    V->>U: forecast feed and public scorecard
```

The round, subnet and sender's hotkey sit **inside** the encryption, so a copied ciphertext is rejected.

**The 63-byte message**

| Bytes | 0 | 1–2 | 3–34 | 35–38 | 39–62 |
|---|---|---|---|---|---|
| Field | version | netuid | miner hotkey | round id | 12 × `uint16`: q10, q50, q90 for 4 horizons |

## 🎯 Incentive mechanism

```mermaid
flowchart TD
    S["Sealed forecasts, last 30 days"] --> R["1 · Refit the median<br/>validator builds its own quantiles"]
    R --> K["2 · Skill against the bar<br/>pinball loss, recency weighted, bootstrap lower bound"]
    K --> E{"3 · Eligible?<br/>≥5 days · ≥80% coverage · bound > 0.5%"}
    E -- no --> Z["weight 0"]
    E -- yes --> DV{"4 · Rebuildable from<br/>earlier miners + public facts?"}
    DV -- yes --> Z
    DV -- no --> GR["5 · Group near-identical miners<br/>one representative each"]
    GR --> MG{"6 · Does it improve the<br/>combined forecast?"}
    MG -- no --> Z
    MG -- yes --> W["7 · Weight ∝ marginal gain"]
    W --> H["Unclaimed share withheld"]
```

| Step | What it stops |
|---|---|
| Median only, refitted | Stretched ranges, constant shifts, rescaling, echoing the bar |
| Recency-weighted bootstrap bound | Lucky short runs |
| Coverage rule | Answering only the easy periods |
| Derived-miner test | Blends and part-time shifts of a copy |
| Grouping | Sybil copies with added noise |
| Marginal gain | Redundant miners |
| Withholding, owner excluded | Paying for nothing, owner self-dealing |

Code: [`sunbar/scoring.py`](sunbar/scoring.py) · Full description: [docs/INCENTIVE_MECHANISM.md](docs/INCENTIVE_MECHANISM.md)

## 🧮 The maths

**The bar.** NESO's value $`N`$, scaled by the last 14 days' actual-to-forecast ratio $`r_{14}`$, plus a
fitted share $`\alpha_h`$ of the latest error $`\delta`$, with a range from past errors:

```math
p = r_{14}\,N + \alpha_h\,\delta, \qquad b_\tau = p + N \cdot Q_\tau(\text{past errors}), \quad \tau \in \{0.1,\,0.5,\,0.9\}
```

**Only the median $`m`$ counts.** The validator fits $`a, c`$ on earlier days and rebuilds every quantile:

```math
q_\tau = a + c\,m + W \cdot \varepsilon_\tau, \qquad W = b_{0.9} - b_{0.1}
```

So a copy edited as $`m' = \alpha m + \beta`$ is corrected back to the **same** forecast, because
$`\{1, m'\}`$ and $`\{1, m\}`$ span the same space.

**Loss and skill.** Pinball loss, then a recency-weighted ratio against the bar:

```math
L(y,q) = \frac{1}{3}\sum_{\tau} \max\big(\tau (y-q_\tau),\; (\tau-1)(y-q_\tau)\big)
\qquad
S = 1 - \frac{\sum_d w_d \sum_{i \in d} L_{\text{miner},i}}{\sum_d w_d \sum_{i \in d} L_{\text{bar},i}}, \quad w_d = 2^{-(D-d)/4}
```

**Payout.** $`s_m`$ is the bootstrap lower bound of the miner's marginal gain, $`F = 0.0128`$ the floor:

```math
\text{weight}_m = \frac{s_m}{\max\left(\sum_j s_j,\; F\right)}, \qquad \text{withheld} = 1 - \sum_m \text{weight}_m
```

Every formula, constant and a worked example: **[docs/MATHEMATICS.md](docs/MATHEMATICS.md)**.

## 🛡 Security and anti-cheat

Share of the miner reward each trick took in a replay on real **2025** data. Every miner was run by us.

| Trick | Share |
|---|---|
| Echo the bar | ✅ 0% |
| Exact copy | ✅ 0% |
| 20 slightly noisy copies | ✅ 0% |
| Widened range | ✅ 0% |
| Copy shifted up or down, or rescaled | ✅ 0% |
| Copy shifted at some hours or one horizon only | ✅ 0% |
| Copy blended 70:30 with the bar | ⚠️ **3.1% (still open)** |

Replays of a ciphertext, late commits, wrong-round messages and impossible values are rejected. Threat
model and known holes: [docs/SECURITY.md](docs/SECURITY.md).

## 📈 Results

Replay: trained on the past only, 2025 as the test year. Average error of the middle forecast one hour ahead:

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#f59e0b"}}}}%%
xychart-beta
    title "Mean absolute error, 1 hour ahead (MW, lower is better)"
    x-axis ["NESO (free)", "Corrected bar", "Reference model"]
    y-axis "MW" 0 --> 750
    bar [702, 502, 471]
```

| Horizon | NESO | Corrected bar | Reference model | Skill beyond bar |
|---|---|---|---|---|
| 1 h | 702 | 502 | **471** | 7.4% |
| 2 h | 701 | 550 | **511** | 8.0% |
| 4 h | 686 | 572 | **532** | 7.7% |
| 6 h | 677 | 574 | **535** | 6.9% |

**First live scores (testnet, 28 December 2026):** over 8 half-hours the served forecast averaged **50 MW**
error against NESO's **75 MW**, with 100% of outturns inside the range. The served value was the corrected
bar (no miner has qualified yet), and one winter afternoon is far too little to conclude anything.
[Live scorecard →](https://sunbar-sable.vercel.app/scorecard.html)

> [!NOTE]
> 2025 was examined several times while the model and rules were being built, so the replay is not a clean
> out-of-sample test. Failed attempts are kept in [docs/EVALUATION.md](docs/EVALUATION.md) and [`results/`](results).

## 🏗 Architecture

### System context

```mermaid
flowchart LR
    subgraph Sources["📡 Public data"]
      N[NESO forecast]
      P[PV_Live outturn]
      W[Open-Meteo weather]
    end
    subgraph Network["⛓️ Bittensor testnet"]
      CH[[Subnet 806]]
    end
    subgraph Host["☁️ Hosted node · Render"]
      MI[Reference miner]
      VA[Validator]
      API[Public API]
      DB[(Postgres)]
    end
    WEB["🖥️ Website · Vercel"]
    OM[Outside miners]
    W --> MI
    N --> MI
    N --> VA
    P --> VA
    MI -- sealed forecast --> CH
    OM -- sealed forecast --> CH
    CH -- sealed entries --> VA
    VA -- weights --> CH
    VA <--> DB
    DB --> API --> WEB
```

### Inside the validator

```mermaid
flowchart LR
    T["take_round<br/>read at close block,<br/>freeze the bar"] --> O["open_entries<br/>decrypt and validate"]
    O --> ST["settle<br/>attach outturn<br/>6 h later"]
    ST --> SC["score<br/>allocate()"]
    SC --> SW["set_weights"]
    T --> L[(SQLite ledger)]
    O --> L
    ST --> L
    SC --> L
    L --> F["feed<br/>/solar · /scorecard"]
```

Every step is **repeatable**: each ledger row has a natural key, so a restart never counts anything twice.

| Component | Job | Code |
|---|---|---|
| Protocol | Encode and validate the 63-byte forecast | [`sunbar/protocol.py`](sunbar/protocol.py) |
| Bar | The corrected public forecast, one code path for replay and live | [`sunbar/bar.py`](sunbar/bar.py) |
| Scoring | Refit, skill, derived and grouped miners, weights | [`sunbar/scoring.py`](sunbar/scoring.py) |
| Chain adapter | Timelock, commit, read at a block, set weights | [`sunbar/chain.py`](sunbar/chain.py) |
| Validator and ledger | Take, open, settle, score | [`sunbar/validator.py`](sunbar/validator.py), [`sunbar/ledger.py`](sunbar/ledger.py) |
| Miner | LightGBM reference model; falls back to the bar, never silent | [`sunbar/model.py`](sunbar/model.py), [`neurons/miner.py`](neurons/miner.py) |
| Feed and website | `GET /solar`, `GET /scorecard`, pages | [`sunbar/feed.py`](sunbar/feed.py), [`web/`](web) |
| Hosted node | Miner, validator and API in one process | [`deploy/`](deploy) |

Deployment, data model and failure handling: **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

```bash
curl https://sunbar-sable.vercel.app/solar       # latest opened round
curl https://sunbar-sable.vercel.app/scorecard   # daily error, bad days included
```

## 🧭 Design decisions

| Decision | Instead of | Why |
|---|---|---|
| Pay against a corrected bar | Pay against raw NESO | Simple corrections cut NESO's error 15% to 29%; they are free, so they earn nothing |
| Score only the median | Score all three quantiles | A copier could stretch or shift ranges to look different |
| Timelocked commitments | Query miners directly | The validator cannot leak or peek, and there is no server to attack |
| Hotkey-signed commitments | Coldkey-paid channel commitments | The miner's coldkey can stay offline |
| Withhold unearned reward | Always distribute 100% | Paying the best of bad miners buys nothing |
| One code path for replay and live | A separate backtest | What was tested is what runs |

Goals, non-goals and threat model: **[docs/DESIGN.md](docs/DESIGN.md)**.

## 📄 Whitepaper

The [**Sunbar whitepaper (PDF)**](https://sunbar-sable.vercel.app/Sunbar-whitepaper.pdf) sets out the problem,
the mechanism as an algorithm, the evidence, the threat analysis and the market case. Source:
[`whitepaper/sunbar.typ`](whitepaper/sunbar.typ).

## 💼 Market and go-to-market

**A hypothesis, with no customers yet.** Great Britain is the proving ground: a free incumbent, public
outturn and open licences. India is the target market, where solar plants pay **deviation charges** when
output misses schedule, and the inter-state free band narrowed from ±10% to ±5% in April 2026.

```mermaid
flowchart LR
    A["1 · Prove<br/>public live scorecard"] --> B["2 · Listen<br/>what does a miss cost?"]
    B --> C["3 · Pilot<br/>two free 30-day pilots<br/>target ≥5% lower error"]
    C --> D["4 · Sell<br/>subscriptions with an<br/>Indian data partner"]
```

Details and risks: [docs/BUSINESS.md](docs/BUSINESS.md). **Why Bittensor:** truth arrives every half hour,
scoring is arithmetic with no judge, miners can differ in data and models, and the answer cannot be looked
up because it does not exist when the forecast is sealed.

## 🚀 Run it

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

## 🚦 Status and limitations

As of 28 December 2026.

| Item | State |
|---|---|
| Protocol, scoring, validator, miner, feed, website | ✅ Built, 73 tests |
| Sealed commit and reveal on testnet subnet 806 | ✅ Working |
| Hosted miner and validator | ✅ Running on a free tier |
| Public live scorecard | ✅ First day scored |
| Weights to miners | ⏳ Needs 5 scored days |
| Outside miners, second validator | ⏳ Not yet |
| Customers, mainnet | ⏳ None; no mainnet launch is planned or funded |

**Limitations:** the owner writes the code and the bar and runs the only validator; truth is a modelled
estimate that is later revised; a blended copy can still earn a little; the free hosting tier is a single
point of failure; the free weather data is for non-commercial use.

## 🗺 Roadmap

```mermaid
timeline
    title From testnet to users
    Dec 2026 : Mechanism, replay, testnet 806 : Hosted node, website, demo
    Jan 2027 : Public live scores : Outside miners : Hackathon submission
    Next : Independent validator : Satellite inputs
    Later : Free pilots : India data partner : Mainnet decision
```

## 📚 Documentation

| | |
|---|---|
| [**Docs home**](docs/README.md) | Reading paths for judges, miners and developers |
| [Design](docs/DESIGN.md) · [Mathematics](docs/MATHEMATICS.md) · [Architecture](docs/ARCHITECTURE.md) | How it works and why |
| [Protocol](docs/PROTOCOL.md) · [Incentives](docs/INCENTIVE_MECHANISM.md) · [Security](docs/SECURITY.md) | The rules |
| [Evaluation](docs/EVALUATION.md) · [Audit](docs/AUDIT.md) · [Chain notes](docs/CHAIN_NOTES.md) | The evidence |
| [Mining](docs/MINING.md) · [Setup](docs/SETUP.md) · [Operations](docs/OPERATIONS.md) | Run it |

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

## Credits

Supported by National Energy SO Open Data. PV_Live data from Sheffield Solar (CC BY 4.0). Weather data by
[Open-Meteo.com](https://open-meteo.com) (CC BY 4.0).

## License

[MIT](LICENSE) © 2026 BROTHERHOOD. Third-party code and data keep their own licenses and terms.
