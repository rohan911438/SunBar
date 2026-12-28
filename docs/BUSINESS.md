<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Business

**Status: a market hypothesis. No customers, users or partners yet.**

## Product
A solar forecast with a range, and a public record of its errors, including bad days.

## How value flows

```mermaid
flowchart LR
    M["Miners<br/>compete on information"] --> V["Validator<br/>pays the margin"]
    V --> F["Forecast feed<br/>+ public scorecard"]
    F --> U["Plant owners and<br/>power buyers"]
    U -- "subscriptions (planned)" --> O["Subnet operator"]
```

## Markets

| Market | Role | Facts | Catch |
|---|---|---|---|
| Great Britain | Test bench | Free public forecast and outturn | Strong vendors already sell forecasts, including Open Climate Fix |
| India | Intended business | Solar plants pay deviation charges. Inter-state free band narrowed from 10% to 5% in April 2026 ([CERC order](https://cercind.gov.in/2026/Orders/9-SM-2025.pdf)) | Established forecasters; needs plant data we do not have; rules under legal challenge |

## Go-to-market
1. Publish the live scorecard.
2. Ask about ten small organisations what a forecast miss costs them.
3. Offer at most two free 30-day pilots. Success: at least 5% lower mean absolute error than corrected NESO, and weekly use.
4. Charge only after that, with licensed weather data.
5. In India, find a coordinating agency or plant owner willing to share data.

Untested price idea (GB): GBP 99 a month for regional ranges and alerts, GBP 299 for a portfolio feed.

## Risks
- No buyer has asked for this.
- Open-Meteo's free tier is non-commercial only.
- Running a mainnet subnet needs a large TAO lock. No launch is planned or funded.
