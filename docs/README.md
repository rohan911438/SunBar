<p align="center"><img src="assets/banner.svg" alt="Sunbar" width="100%"></p>

# Sunbar documentation

[🎬 Pitch / demo](https://youtu.be/OwT3zTIXj_E) · [🌐 Website](https://sunbar-sable.vercel.app) · [📄 Whitepaper](https://sunbar-sable.vercel.app/Sunbar-whitepaper.pdf) · [⬅ Repository](../README.md)

## Choose your path

```mermaid
flowchart TD
    Q{"Who are you?"}
    Q -->|Judge| J["TRACK → PITCH → EVALUATION"]
    Q -->|Curious about the idea| I["DESIGN → INCENTIVE_MECHANISM → MATHEMATICS"]
    Q -->|Miner| M["MINING → PROTOCOL → SECURITY"]
    Q -->|Developer or operator| D["ARCHITECTURE → SETUP → OPERATIONS"]
```

## 🧠 Understand

| Document | What is inside |
|---|---|
| [DESIGN](DESIGN.md) | Goals, non-goals, design decisions and the threat model |
| [MATHEMATICS](MATHEMATICS.md) | Every formula and constant, with a worked payout example |
| [INCENTIVE_MECHANISM](INCENTIVE_MECHANISM.md) | How reward is decided, step by step |
| [ARCHITECTURE](ARCHITECTURE.md) | Components, deployment, data model, failure handling |
| [PROTOCOL](PROTOCOL.md) | Round timing, the 63-byte message, validator rules |

## 🔬 Verify

| Document | What is inside |
|---|---|
| [EVALUATION](EVALUATION.md) | Replay results, payout on real data, failed attempts |
| [SECURITY](SECURITY.md) | Attacks, defences and open holes |
| [AUDIT](AUDIT.md) | Secrets, dependencies, code and web checks |
| [CHAIN_NOTES](CHAIN_NOTES.md) | SDK calls and who signs what |

## 🛠 Run

| Document | What is inside |
|---|---|
| [MINING](MINING.md) | Join subnet 806 |
| [SETUP](SETUP.md) | Reproduce the replays and simulations |
| [OPERATIONS](OPERATIONS.md) | Run a validator, host the node |

## 💼 Product

| Document | What is inside |
|---|---|
| [PITCH](PITCH.md) · [DEMO](DEMO.md) | The short version and the video |
| [BUSINESS](BUSINESS.md) | Market and go-to-market |
| [ROADMAP](ROADMAP.md) | What is done and what is next |
| [TRACK](TRACK.md) | Hackathon checklist and judging map |
| [DISCLOSURE](DISCLOSURE.md) · [INVITE](INVITE.md) | Disclosure; invitation to miners |

## Glossary

| Term | Meaning |
|---|---|
| **Bar** | NESO's forecast after the free corrections; reaching it earns nothing |
| **q10 / q50 / q90** | Low, middle and high estimates: the outturn should fall below them 10%, 50% and 90% of the time |
| **Pinball loss** | The standard score for a quantile forecast; lower is better |
| **Skill** | How much lower a miner's loss is than the bar's, as a share |
| **Round** | One half-hour boundary `H`; commits close at `H − 15 min` |
| **Item** | One target half-hour at one horizon |
| **Timelock** | Encryption that opens when a public randomness beacon (drand) reaches a given round |
| **Withheld** | Miner reward nobody earned, sent to the owner key to be burned or recycled |
