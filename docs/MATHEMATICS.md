<sub>[📚 Docs home](README.md) · [Design](DESIGN.md) · [Maths](MATHEMATICS.md) · [Incentives](INCENTIVE_MECHANISM.md) · [Architecture](ARCHITECTURE.md) · [Security](SECURITY.md) · [Evaluation](EVALUATION.md) · [Mining](MINING.md) · [🎬 Demo](https://youtu.be/OwT3zTIXj_E)</sub>

# Mathematics

Everything here matches [`sunbar/bar.py`](../sunbar/bar.py), [`sunbar/scoring.py`](../sunbar/scoring.py) and
[`sunbar/model.py`](../sunbar/model.py).

## Notation

| Symbol | Meaning |
|---|---|
| $`y`$ | Measured output (MW) |
| $`N`$ | NESO forecast (MW) |
| $`h \in \{1,2,4,6\}`$ | Hours ahead |
| $`\tau \in \{0.1, 0.5, 0.9\}`$ | Quantile level |
| $`b_\tau`$ | Bar quantile |
| $`m`$ | A miner's submitted median |
| $`W = \max(b_{0.9}-b_{0.1},\,1)`$ | Width of the bar's range |

## 1. The bar

Recent level: the ratio of actual to forecast over the previous 14 days (at least 7), counting daylight
periods ($`N \ge 200`$ MW):

```math
r_{14} = \frac{\sum y}{\sum N}
```

Latest error, known at least an hour before the round:

```math
\delta = y_{\text{last}} - r_{14}\,N_{\text{last}}
```

Point forecast, with $`\alpha_h \in [0, 1.2]`$ fitted per horizon:

```math
p = r_{14}\,N + \alpha_h\,\delta
```

Range from the last 60 days (at least 20) of scaled errors $`e = (y-p)/N`$ at the same horizon and half-hour:

```math
b_\tau = p + N \cdot Q_\tau(e)
```

## 2. The refit

For each scoring day, using **earlier days only** (at least 50 items, otherwise the miner is scored as the bar):

```math
(a, c) = \arg\min_{a,c} \sum_i \left(\frac{y_i - a - c\,m_i}{W_i}\right)^{2},
\qquad
\varepsilon_\tau = Q_\tau\!\left(\frac{y - a - c\,m}{W}\right)
```

```math
q_\tau = \operatorname{sort}\Big(\max\big(0,\; a + c\,m + W\,\varepsilon_\tau\big)\Big)
```

The bar passes through exactly the same function, so echoing it gains nothing.

**Why affine edits die.** For any $`m' = \alpha m + \beta`$ with $`\alpha \ne 0`$, the columns $`\{1, m'\}`$
span the same space as $`\{1, m\}`$. The least-squares fit is a projection onto that space, so the fitted
values, and therefore the scored quantiles, are identical.

## 3. Loss and skill

```math
L(y, q) = \frac{1}{3}\sum_{\tau} \max\big(\tau\,(y - q_\tau),\; (\tau - 1)(y - q_\tau)\big)
```

Days are weighted with a 4-day half-life, $`w_d = 2^{-(D-d)/4}`$, where $`D`$ is the newest day:

```math
S = \frac{\sum_d w_d \sum_{i\in d} (L^{\text{bar}}_i - L^{\text{miner}}_i)}{\sum_d w_d \sum_{i\in d} L^{\text{bar}}_i}
```

$`S_{lo}`$ is the 20th percentile of $`S`$ over 1,000 resamples of whole days. A missing answer scores as the bar.

**Eligible** when $`S_{lo} > 0.005`$, with 5 or more answered days and 80% or more coverage on every day since
the first answer.

## 4. Derived miners and groups

Taking miners oldest first, regress a later miner's raw median on the earlier founders and public facts:

```math
m = \beta_0 + \beta_1 b_{0.5} + \beta_2 W + \sum_{f} \gamma_f\, m_f + \sum_{s=1}^{48} \theta_s [\text{slot}=s] + \sum_{h\in\{2,4,6\}} \lambda_h [\text{lead}=h] + r
```

fitted with weights $`1/W`$. If $`\overline{|r|} < 0.02\,\overline{W}`$, the miner is **derived** and never paid.

Otherwise, it joins the group of a founder $`g`$ when the mean gap between their scored quantiles is small:

```math
\overline{|q^{(m)} - q^{(g)}|} < 0.08\,\overline{W}
```

Each group is represented by its oldest member within 0.01 of the group's best $`S_{lo}`$.

## 5. Marginal gain and weights

Representatives are tried in order of skill on earlier days. With accepted set $`A`$ and combined forecast
$`\bar q_A`$ (the mean, or the bar when $`A`$ is empty), miner $`m`$ is accepted when

```math
s_m = \text{LB}_{20}\left[\frac{\sum_d w_d \sum_{i\in d} \big(L(y_i, \bar q_{A,i}) - L(y_i, \bar q_{A\cup\{m\},i})\big)}{\sum_d w_d \sum_{i\in d} L^{\text{bar}}_i}\right] > 0.006
```

```math
\text{weight}_m = \frac{s_m}{\max\big(\sum_{j\in A} s_j,\; 0.0128\big)}, \qquad \text{withheld} = 1 - \sum_{m} \text{weight}_m
```

### Worked example

| Case | Accepted gains $`s`$ | Denominator | Weights | Withheld |
|---|---|---|---|---|
| Two useful miners | 0.030, 0.010 | 0.040 | 75%, 25% | 0% |
| One weak miner | 0.008 | 0.0128 (floor) | 62.5% | 37.5% |
| Nobody adds anything | none | 0.0128 | none | 100% |

## 6. The reference miner

LightGBM predicts the bar's scaled error $`(y - b_{0.5})/N`$ from weather and recent-error features $`x`$
(absolute-error objective, 800 rounds), and only half of the correction is applied:

```math
m = b_{0.5} + 0.5 \cdot N \cdot f(x)
```

## Constants

| Constant | Value | Constant | Value |
|---|---|---|---|
| Scoring window | 30 days | Grouping distance | 0.08 |
| Half-life | 4 days | Derived threshold | 0.02 |
| Resamples | 1,000 | Representative tolerance | 0.01 |
| Lower percentile | 20 | Marginal floor | 0.006 |
| Eligibility floor | 0.005 | Payout floor | 0.0128 |
| Minimum days | 5 | Daily coverage | 80% |

All constants are provisional. Those that were compared were chosen on July to December 2024, not on the
2025 test year.
