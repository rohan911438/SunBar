#set document(title: "Sunbar: Incentivising Solar Forecasts that Add Information", author: "Rohan Kumar")
#set page(paper: "a4", margin: (x: 28mm, top: 26mm, bottom: 26mm), numbering: "1")
#set text(font: "New Computer Modern", size: 10.5pt, lang: "en", region: "GB")
#set par(justify: true, leading: 0.58em, spacing: 0.62em, first-line-indent: 1.4em)
#set heading(numbering: "1.1")
#show heading: it => block(above: 1.5em, below: 0.85em, sticky: true)[
  #set text(size: if it.level == 1 { 12.5pt } else { 11pt }, weight: "bold")
  #if it.numbering != none [#counter(heading).display()#h(0.9em)]#it.body
]
#set math.equation(numbering: "(1)")
#show math.equation.where(block: true): set block(above: 1em, below: 1em)
#set figure(gap: 0.9em)
#show figure: set block(above: 1.4em, below: 1.4em)
#show figure.caption: it => block(width: 92%)[
  #set text(size: 9pt)
  #set par(first-line-indent: 0em)
  #strong[#it.supplement #context it.counter.display(it.numbering).] #it.body
]
#show figure.where(kind: table): set figure.caption(position: top)
#set table(stroke: none, inset: (x: 5pt, y: 3.6pt))
#show table: set text(size: 9pt)
#show table: set par(justify: false, first-line-indent: 0em)
#show link: set text(fill: rgb("#14365c"))

#let rule(w: 0.8pt) = table.hline(stroke: w)
#let booktabs(cols, head, ..rows) = table(
  columns: cols, align: left + top,
  rule(), table.header(..head.map(strong)), rule(w: 0.4pt), ..rows, rule(),
)

#let thm = counter("thm")
#let proposition(name, body, proof) = {
  thm.step()
  block(above: 1.1em, below: 1.1em, breakable: false)[
    #set par(first-line-indent: 0em)
    *Proposition #context thm.display()* (#name). #emph(body)

    _Proof._ #proof #h(1fr) $square$
  ]
}

// ---------- diagram helpers ----------
#let node(x, y, w, h, body, dash: none) = place(dx: x, dy: y, rect(
  width: w, height: h, inset: 3pt, stroke: (thickness: 0.6pt, dash: dash),
  align(center + horizon, { set par(justify: false, first-line-indent: 0em, leading: 0.4em); text(8pt, body) }),
))
#let seg(x1, y1, x2, y2, dash: none) = place(line(start: (x1, y1), end: (x2, y2), stroke: (thickness: 0.6pt, dash: dash)))
#let head(x, y, d) = {
  let pts = if d == "r" { ((x, y), (x - 5pt, y - 2.4pt), (x - 5pt, y + 2.4pt)) }
    else if d == "l" { ((x, y), (x + 5pt, y - 2.4pt), (x + 5pt, y + 2.4pt)) }
    else if d == "d" { ((x, y), (x - 2.4pt, y - 5pt), (x + 2.4pt, y - 5pt)) }
    else { ((x, y), (x - 2.4pt, y + 5pt), (x + 2.4pt, y + 5pt)) }
  place(polygon(fill: black, ..pts))
}
#let note(x, y, body, w: 90pt, a: center) = place(dx: x, dy: y, box(width: w, align(a, {
  set par(justify: false, first-line-indent: 0em, leading: 0.35em); text(7.5pt, style: "italic", body)
})))
#let canvas(h, body) = box(width: 436pt, height: h, { set align(left + top); body })

// ---------- title ----------
#align(center)[
  #v(4mm)
  #text(17pt, weight: "bold")[Sunbar: Incentivising Solar Forecasts that \ Add Information]
  #v(3mm)
  #text(11.5pt)[Rohan Kumar]
  #v(0.5mm)
  #text(9.5pt)[December 2026]
  #v(4mm)
]

#block(inset: (x: 9mm))[
  #set par(first-line-indent: 0em)
  #set text(size: 9.5pt)
  #align(center, strong[Abstract])
  A forecast market should pay for information, not for participation. We describe Sunbar, a design for a Bittensor subnet in which independent miners issue probabilistic forecasts of Great Britain's national solar generation one to six hours ahead. Forecasts are sealed with timelock encryption, scored by pinball loss against published outturn, and measured against a baseline that already contains the system operator's free forecast and two inexpensive corrections to it. A miner is rewarded only for the reduction in loss it contributes beyond that baseline and beyond the forecasts already accepted; near-identical submissions share a single place, and unearned reward is withheld. We specify the protocol, state what the mechanism provably prevents and what it does not, and test its central premise on two years of real data. Over 2025, the operator's forecast had a mean absolute error of 702 MW one hour ahead; the corrected baseline reduces this to 502 MW. A small reference model using five weather models, with settings chosen on 2024 data alone, improved on that baseline by a further 6.9% to 8.0% in pinball loss, above the 3% we had set as the bar for proceeding; 2025 had been examined with two earlier models, so this is not a clean out-of-sample result. The protocol now runs on a public test network (Bittensor testnet, subnet 806); code, live page and scorecard are at #link("https://github.com/rohan911438/SunBar") and #link("https://sunbar-sable.vercel.app").
]

= Introduction

Solar generation changes with cloud, and whoever must schedule or balance it bears the cost of the error. In Great Britain, imbalance is settled at a single price for each half hour @elexon. Under pay-as-produced power purchase agreements the buyer, not the owner of the panels, carries the risk that delivery departs from forecast @lcp. In India, renewable generators connected to the inter-state grid pay regulated charges when output misses their schedule @cerc2024 @cercx.

The difficulty in buying a forecast is that its value is visible only afterwards, and only against an alternative. A vendor can publish a favourable average and omit the bad days. The system operator, NESO, already publishes a national solar forecast at no charge @neso, so a second forecast matters only if it measurably adds to that one. This suggests a simple discipline: fix the free alternative as the _bar_, require every forecast to be committed before the outcome exists, and pay only for what clears the bar.

A Bittensor subnet is a natural setting for such a contest. Outturn arrives every half hour, scoring is arithmetic rather than judgement, and contributors are free to differ in their weather sources and models. The risk is equally clear. Open participation invites copying, identity splitting and payment for trivial adjustments. The contribution of this paper is a protocol and reward rule built around those three failures, together with an explicit account of what remains open.

Our thesis is that *public solar forecasts leave measurable, correctable error, and that an open contest can buy the part which simple corrections cannot reach*. The first half is supported by the measurements of @sec-evidence: two one-line corrections remove between 15% and 29% of the average error. The second half is supported by one small model that adds more, on data that is not perfectly unseen. Sunbar exists to find out how much further independent contributors can go, and to pay them only if they do.

= Goals and threat model

The design has four goals. (i) _Added value:_ repeating the baseline, or another participant, earns nothing. (ii) _Causality:_ no forecast, and no baseline, may use information unavailable when the round closed. (iii) _Reproducibility:_ every score can be recomputed from saved inputs and sealed messages. (iv) _Restraint:_ reward that no one has earned is not distributed.

We assume that miners are anonymous and may control any number of identities, read all public chain data, resell third-party forecasts, and submit malformed or late messages. We assume that the subnet owner is honest in publishing code and inputs; the protocol makes departures detectable in part, but does not remove this trust. Sunbar does not aim to make truthful reporting a dominant strategy. The loss function is proper, but the eligibility tests, grouping and ordering mean the payout as a whole is not.

= System model

Three roles interact (@fig-system). _Miners_ build forecasts by any means and commit one sealed message per round. A _validator_ snapshots public data, reads the sealed messages at the close, scores them and sets weights; the chain's Yuma consensus converts validator weights into miner emission @emissions. A _service_ publishes the combined forecast and a public scorecard. Miners need no public server, and the validator never executes code supplied by a miner.

#figure(
  canvas(150pt, {
    node(0pt, 8pt, 112pt, 34pt)[*Public data* \ NESO forecast \ PV_Live outturn]
    node(162pt, 8pt, 112pt, 34pt)[*Miners* \ any model, any weather \ source]
    node(162pt, 68pt, 112pt, 34pt)[*Chain* \ timelocked commitments \ and weights]
    node(162pt, 120pt, 112pt, 28pt)[*Validator* \ snapshot, score, weigh]
    node(324pt, 120pt, 112pt, 28pt)[*Service* \ forecast and scorecard]
    node(324pt, 68pt, 112pt, 34pt, dash: "dashed")[*Second validator* \ independent \ reproduction]
    seg(218pt, 42pt, 218pt, 68pt); head(218pt, 68pt, "d")
    note(222pt, 49pt, a: left)[sealed forecasts]
    seg(218pt, 102pt, 218pt, 120pt); head(218pt, 120pt, "d"); head(218pt, 102pt, "u")
    note(222pt, 105pt, w: 140pt, a: left)[sealed entries read, weights written]
    seg(56pt, 42pt, 56pt, 134pt); seg(56pt, 134pt, 162pt, 134pt); head(162pt, 134pt, "r")
    note(62pt, 122pt, a: left)[inputs and truth]
    seg(112pt, 25pt, 162pt, 25pt); head(162pt, 25pt, "r")
    seg(274pt, 134pt, 324pt, 134pt); head(324pt, 134pt, "r")
    seg(274pt, 85pt, 324pt, 85pt, dash: "dashed"); head(324pt, 85pt, "r")
  }),
  caption: [System model. Only sealed forecasts and weights pass through the chain. The dashed component is planned, not required.],
) <fig-system>

The first deployment is a single-owner testnet. A second validator, run by another person, is intended as independent reproduction. Because the owner's stake would dominate it, we do not describe it as consensus protection.

== Components

@fig-comp opens the two programs that do the work. The miner is free to replace everything inside its box except the final step, the sealed record. The validator is a fixed pipeline whose every input is written to an append-only ledger, so that a third party can rerun a day's scoring and compare the weights.

#figure(
  canvas(214pt, {
    note(0pt, 0pt, w: 112pt)[*Miner* (replaceable)]
    let ms = ([Weather and \ public data], [Features], [Quantile model], [Encode 63 bytes, \ timelock and commit])
    for (i, t) in ms.enumerate() {
      let y = 14pt + i * 50pt
      node(0pt, y, 112pt, 32pt)[#t]
      if i < 3 { seg(56pt, y + 32pt, 56pt, y + 50pt); head(56pt, y + 50pt, "d") }
    }
    note(150pt, 0pt, w: 286pt)[*Validator* (fixed and reproducible)]
    node(150pt, 14pt, 132pt, 32pt)[*Collector* \ snapshots and fetch times]
    node(150pt, 64pt, 132pt, 32pt)[*Bar builder* \ corrections and range]
    node(150pt, 114pt, 132pt, 32pt)[*Scorer* \ pinball loss and skill]
    node(150pt, 164pt, 132pt, 32pt)[*Allocator* \ grouping and marginal gain]
    node(304pt, 64pt, 132pt, 32pt)[*Reader* \ read at close, decrypt]
    node(304pt, 114pt, 132pt, 32pt)[*Ledger* \ append-only, hashed]
    node(304pt, 164pt, 132pt, 32pt)[*Weight setter* \ once per tempo]
    for y in (46pt, 96pt, 146pt) { seg(216pt, y, 216pt, y + 18pt); head(216pt, y + 18pt, "d") }
    seg(282pt, 130pt, 304pt, 130pt); head(304pt, 130pt, "r")
    seg(282pt, 180pt, 304pt, 180pt); head(304pt, 180pt, "r")
    seg(304pt, 80pt, 293pt, 80pt); seg(293pt, 80pt, 293pt, 122pt); seg(293pt, 122pt, 282pt, 122pt); head(282pt, 122pt, "l")
    seg(112pt, 180pt, 130pt, 180pt, dash: "dashed"); seg(130pt, 180pt, 130pt, 56pt, dash: "dashed")
    seg(130pt, 56pt, 370pt, 56pt, dash: "dashed"); seg(370pt, 56pt, 370pt, 64pt, dash: "dashed"); head(370pt, 64pt, "d")
    note(146pt, 200pt, w: 290pt, a: left)[dashed line: the only path from miner to validator, through the chain]
  }),
  caption: [Components of the miner and the validator.],
) <fig-comp>

= Protocol

== Rounds

There are 48 rounds a day, one for each half-hour boundary $H$ in UTC. Rounds run through the night, since forecasts for the morning must be made before dawn. A round closes at $H - 15$ minutes. Let $C$ be the last block stamped at or before the close, and $R$ the first round of the drand public randomness beacon at least five minutes after it. Targets are the half-hour periods beginning at $H + h$ for $h in {1, 2, 4, 6}$ hours. @fig-time shows the sequence.

#figure(
  canvas(66pt, {
    seg(4pt, 28pt, 430pt, 28pt); head(434pt, 28pt, "r")
    for (x, top, bottom) in (
      (20pt, [previous reveal], [miners may \ commit]),
      (110pt, [$H - 15$ min], [close: block $C$ \ entries read]),
      (185pt, [$gt.eq H - 10$ min], [reveal: round $R$ \ decryption]),
      (290pt, [target + 6 h], [provisional \ score]),
      (395pt, [day $D + 4$], [final truth, \ rescoring]),
    ) {
      seg(x, 23pt, x, 33pt)
      note(x - 45pt, 8pt, w: 90pt)[#top]
      note(x - 45pt, 38pt, w: 90pt)[#bottom]
    }
  }),
  caption: [Timeline of one round (not to scale) and the two later evaluations of truth.],
) <fig-time>

== Sealed commitments

Each answer is a fixed record of 63 bytes (@tab-msg), encrypted so that it cannot be opened before round $R$ and written through the chain's commitment call @timelock. The record names its author, subnet and round. A ciphertext copied from one miner therefore fails validation under any other key.

#figure(
  booktabs((auto, 1fr), ([Bytes], [Field]),
    [1], [Version],
    [2], [Subnet identifier],
    [32], [Public key of the miner's hotkey],
    [4], [Round identifier, $H slash 1800$ in Unix time],
    [24], [Twelve 16-bit integers: quantiles $q_(0.1), q_(0.5), q_(0.9)$ in MW for each of the four horizons],
  ),
  caption: [Plaintext of a submission.],
) <tab-msg>

The validator reads every registered key's commitment within a few blocks of $C$ and accepts an entry only if it was written at or before $C$ and targets round $R$. It stores the ciphertext and decrypts it itself. Reading at the close matters for three reasons: a later commitment overwrites an earlier one, only ten revealed entries are retained for each key, and the revealed record states when an answer opened rather than when it was sent @pallet.

A message is rejected whole if its length, version, subnet, key or round is wrong, or if any value exceeds installed capacity at the close. A horizon is skipped by a reserved value. Integer encoding excludes infinities and undefined numbers, and crossed quantiles are sorted, which never increases the loss. If the validator misses a close, the round is void for everyone rather than scored as zero.

= Baseline and ground truth

== The bar

Paying for improvement on the raw public forecast would reward corrections that anyone can make in a spreadsheet. The bar therefore includes them. Let $N_i$ be NESO's forecast for item $i$, an item being one target period at one horizon. Let $r$ be the ratio of actual to forecast generation at that horizon over the previous 14 days, and $delta$ the most recent observed error of $r N$. Then

$ p_i = r N_i + alpha_h delta , quad quad B_i (tau) = p_i + N_i dot Q_tau (e) , $ <eq-bar>

where $alpha_h$ is fitted on past data only, $e$ is the set of past errors of $p$ relative to $N$ at the same horizon and time of day over 60 days, and $Q_tau$ is their $tau$-quantile. Scaling the spread by $N_i$ prevents a miner from earning merely by widening its interval when generation is high. Only files fetched before the close are used; publication lags issue time, so the fetch time governs.

== Truth

Outturn is the PV_Live estimate from Sheffield Solar, and it is revised after first publication: on 27 December 2026 we observed values being rewritten for about two and a half hours, and again up to about three days later @pvlive. Sunbar scores provisionally six hours after a period ends and recomputes after midday on day $D + 4$. Published skill uses final values. Every response is stored with its fetch time, and each weight setting records a hash of the truth file. An item is void if outturn is missing after 24 hours, if $N_i$ is below 200 MW, or if the actual is negative or above capacity. No void depends on what any miner submitted.

= Incentive mechanism

== Loss and skill

A quantile forecast $q$ of outcome $y$ is scored by the pinball loss, which is minimised in expectation by the true quantile @gneiting. The loss of forecaster $m$ on item $i$ averages three levels, $T = {0.1, 0.5, 0.9}$:

$ rho_tau (y, q) = max(tau (y - q), (tau - 1)(y - q)) , quad L_i (m) = 1 / 3 sum_(tau in T) rho_tau (y_i, q_(m,i) (tau)) . $

Only the median of a submission is used. Let $b_i = B_i (0.9) - B_i (0.1)$ and $mu_(m,i) = q_(m,i) (0.5)$. The validator forms each quantile as $hat(q)_(m,i) (tau) = a_m + c_m mu_(m,i) + b_i Q_tau (epsilon_m)$, where $a_m$ and $c_m$ are fitted by least squares of past outturns on past medians, errors weighted by $1 slash b$, and $epsilon_m$ holds the remaining errors divided by $b$. Only earlier days enter. The same step is applied to the bar. Adding a constant to a copied median, rescaling it or stretching its interval therefore changes nothing, up to clipping at zero, and resubmitting the bar gains nothing. The consumer feed applies the same correction, so what is served is what was scored.

Recent days count for more, with weight $w_d = 2^(-(D - d) slash 4)$ for day $d$ when $D$ is the latest scored day. The skill of $m$ over the bar $B$ is

$ S_m = (sum_d w_d sum_(i in d) [L_i (B) - L_i (m)]) / (sum_d w_d sum_(i in d) L_i (B)) . $ <eq-skill>

Errors within a day move together, so uncertainty is estimated by resampling whole days. Let $underline(S)_m$ be the 20th percentile of $S_m$ over 1,000 resamples, seeded by a block hash fixed in advance. A missing answer is scored as the bar.

== Grouping and marginal contribution

A miner is _eligible_ if $underline(S)_m > 0.005$ over at least five scored days with at least 80% coverage on each. Eligible miners are visited from oldest registration to newest. Each joins the first group whose founding member it resembles, meaning a mean absolute difference in quantiles below 0.08 of the bar's mean interval width, and otherwise founds a group. A group is represented by its oldest member whose skill bound is within 0.01 of the group's best.

Before grouping, a later miner is compared with the founders of the existing groups. Its median is regressed on their medians, the bar's median and width, the half-hour of day and the horizon; if the mean remainder is below 0.02 of the bar's mean width it adds nothing that was not already there and is not paid.

Representatives are then considered in order of their skill on days before $D$. Let $A$ be the accepted set, $F(emptyset) = B$, and $F(A)$ the average of the members' forecasts, quantile by quantile. The marginal gain $M_m$ is @eq-skill with $L_i (F(A)) - L_i (F(A union {m}))$ in the numerator. Representative $m$ is accepted only if the resampled lower bound of $M_m$ exceeds 0.006.

#block(above: 1.2em, below: 1.2em, width: 100%, stroke: (top: 0.8pt, bottom: 0.8pt), inset: (y: 7pt))[
  #set par(first-line-indent: 0em, justify: false)
  #set text(size: 9.5pt)
  *Algorithm 1* #h(0.5em) Reward assignment at the end of scoring day $D$
  #v(2pt)
  #line(length: 100%, stroke: 0.4pt)
  1: #h(0.6em) $E <-$ eligible miners, oldest registration first \
  2: #h(0.6em) group $E$ by forecast similarity; $P <-$ one representative per group \
  3: #h(0.6em) $A <- emptyset$ \
  4: #h(0.6em) *for* $m in P$, ordered by skill on days before $D$ *do* \
  5: #h(2.2em) *if* $underline(M)_m > 0.006$ *then* $A <- A union {m}$; #h(0.5em) $s_m <- underline(M)_m$ \
  6: #h(0.6em) *end for* \
  7: #h(0.6em) $W_m <- s_m slash max(sum_(k in A) s_k, 0.0128)$ for $m in A$ \
  8: #h(0.6em) owner weight $<- 1 - sum_(m in A) W_m$ #h(1em) (withheld from miners)
]

The floor of 0.0128 prevents a single negligible gain from absorbing the whole miner share. For instance, a single accepted score of 0.008 yields a weight of 0.63, and the remaining 0.37 is withheld. The floor was set on July to December 2024 as the 25th percentile of the accepted scores' sum over evaluations that accepted someone. The owner's own hotkeys are excluded from grouping, from $A$ and from payment. All constants are provisional.

#figure(
  canvas(46pt, {
    let xs = (0pt, 90pt, 180pt, 270pt, 360pt)
    let labels = ([Loss and \ skill], [Eligibility \ test], [Grouping of \ near-copies], [Marginal \ contribution], [Weights and \ withheld share])
    for (i, x) in xs.enumerate() {
      node(x, 6pt, 76pt, 34pt)[#labels.at(i)]
      if i < 4 { seg(x + 76pt, 23pt, x + 90pt, 23pt); head(x + 90pt, 23pt, "r") }
    }
  }),
  caption: [From scores to weights.],
) <fig-pipe>

= Security analysis

Two properties follow directly from the construction.

#proposition([echoing the bar],
  [A miner that submits the bar's median is never paid.],
  [The validator applies the same fit and the same errors to the same median, so $L_i (m) = L_i (B)$ for every item, so $S_m = 0$ in every resample. Hence $underline(S)_m = 0 < 0.005$ and the miner is not eligible.])

#proposition([exact duplicates],
  [Among eligible miners that submit identical forecasts, at most one is paid.],
  [Let $x'$ duplicate $x$ and be registered later. Every founder that $x$ failed to match, $x'$ fails to match as well, so $x'$ reaches the group of $x$ and matches it. Each group supplies only one representative.])

The second statement covers exact copies only. An adversary adds noise, and then the outcome depends on the similarity threshold. @tab-sim reports a toy simulation of this case on *synthetic data*: seven days, 30 trials, two honest miners, and one operator running noisy copies of the stronger one. Errors in the toy are independent, which weather errors are not, so the figures indicate direction and are not results of Sunbar.

#figure(
  booktabs((1fr, auto, auto, auto, auto, auto),
    ([Case], [No grouping: copier], [Copier], [Original], [Second], [Withheld]),
    [No copies], [0], [0], [73], [17], [10],
    [5 copies, noise 0.1], [57], [3], [69], [17], [10],
    [20 copies, noise 0.1], [75], [3], [69], [17], [10],
    [20 copies, noise 0.2], [42], [7], [66], [17], [10],
    [20 copies, noise 0.3], [12], [3], [69], [17], [10],
  ),
  caption: [Toy simulation, synthetic data: shares of the miner reward in per cent. The last four columns apply grouping. Noise is in units of the original model's error.],
) <tab-sim>

@tab-attack summarises the remaining attacks. A replay of the reward rule on real 2025 data, with every miner run by us, paid nothing to an echo, an exact copy, a widened copy, a rescaled copy, 20 noisy copies, or copies shifted at all hours, at some hours or at one horizon. *A copy blended 70:30 with the bar was still paid 3.1%.* Edits that depend on other information, such as the weather, are not recognised. The list of tricks grew while the rule was being changed, and 2025 was examined repeatedly, so these are not out-of-sample figures. The network attacks have been exercised against the validator code on a simulated chain only.

#figure(
  booktabs((1.1fr, 1.3fr, 1.1fr), ([Attack], [Defence], [Residual weakness]),
    [Copying another ciphertext], [Author and round sealed inside], [None identified],
    [Committing after the close], [Entries read at $C$ with expected reveal round], [Depends on the validator seeing block $C$],
    [Widening the interval], [Only the median is scored], [None identified],
    [Shifting or rescaling a copied median], [Median refitted by the validator], [None identified for constant changes],
    [Blending a copy with the bar], [Rebuilt from earlier miners and bar], [*Open:* paid 3.1% in replay],
    [Shifting at some hours only], [Rebuilt from earlier miners and time of day], [Edits that depend on other inputs],
    [Skipping hard periods], [80% daily coverage], [Selective abstention remains possible],
    [Copying earlier revealed forecasts], [Only added accuracy is paid], [A follower that adds value is paid],
    [Choosing a random seed], [Seed bound to a named block], [None identified],
    [Owner favouring itself], [Owner keys excluded from payment], [Owner still controls code and bar],
  ),
  caption: [Further attacks.],
) <tab-attack>

The rule has costs that we do not hide. Two honest miners with nearly identical models fall into one group and only the older is paid. An operator who registers first holds that place, and one operator with genuinely different models is paid for each that adds accuracy. Sybil resistance is therefore partial.

= Economics

Sunbar issues no token of its own. Each Bittensor subnet has a chain-native token, alpha, capped at 21 million. Newly issued TAO is injected into subnet pools according to each subnet's share of average alpha prices, subject to a gate on weak subnets, and alpha emission is distributed once every tempo of 360 blocks, about 72 minutes @emissions. By default 18% goes to the subnet owner, 41% to miners and 41% to validators and their stakers. These are not fixed: within stated bounds an owner may change them @etao.

Miner emission directed to an owner's hotkey is not paid out but burned or recycled @subnets. Line 8 of Algorithm 1 uses this to withhold unearned reward. How a large withheld share interacts with the chain's limit on burning and recycling is not established in the sources we reviewed and must be tested. A subnet that routinely withholds most of its miner share is also a weak one, so the floor must be calibrated on real data before any mainnet step. No mainnet launch is planned or funded, testnet tokens have no monetary value, and this paper makes no statement about token prices or returns.

= Application and market

The product is a feed and a public record. For each horizon the feed returns the three quantiles, NESO's figure, the bar, the number of contributing miners and the hashes of the input files used. The served value is the average of the accepted miners' forecasts after the validator's own correction, so it is the forecast that was scored. When no miner qualifies, the feed returns the bar and says so. The scorecard reports daily error, interval coverage and, when nothing is paid, the reason.

*Great Britain is the test bench.* It offers a free incumbent, public outturn and open licences. It is not an easy sale: Open Climate Fix already sells national solar forecasts, publishes an open-source site model and has completed a forecasting project with NESO @ocf @quartz @nowcast, and small site forecasts are sold at low published prices @forecastsolar. A plausible gap is a small supplier, power buyer or aggregator carrying solar imbalance risk, but we have no evidence yet that such a firm wants this.

*India is the intended business.* There the generator itself is charged. For solar plants on the inter-state grid, the band of error settled at the contract rate narrowed from $plus.minus 10%$ to $plus.minus 5%$ on 1 April 2026, and from 2027 to 2031 the error formula moves in steps from installed capacity towards scheduled output @cerc2024 @cercx. An analysis by Prayas of one southern pooling station found individual solar plants losing about 4% relative to the contract rate at first, rising to about 10% after the transition @prayas; this describes that station, not a saving Sunbar could offer. The rules are under legal challenge @pvmag, state rules differ, forecasters are already established @reconnect @manikaran, and Sunbar holds no Indian plant data. Serving this market requires plant-level truth, a local baseline and a partner willing to share data.

The commercial model is a subscription to the feed, alerts and audited error history. It is a hypothesis. The first steps are to publish the scorecard, to ask about ten small organisations what a forecast miss costs them, and to offer at most two free pilots, judged by a criterion agreed in advance: at least 5% lower mean absolute error than corrected NESO at the chosen horizon, and weekly use.

= Empirical evidence <sec-evidence>

== Data

#figure(
  booktabs((1.3fr, 1.5fr, 1.2fr), ([Source], [Content], [Use]),
    [NESO embedded forecast archive @neso], [Half-hourly solar forecasts with issue times, 2024 and 2025], [Bar and model input],
    [PV_Live, Sheffield Solar @pvterms], [Estimated national outturn, half-hourly], [Truth],
    [Open-Meteo, one-day-ahead runs @openmeteo], [Radiation, cloud and temperature at eight sites], [Model input only],
  ),
  caption: [Data used in the replay. Supported by National Energy SO Open Data; PV_Live data from Sheffield Solar (CC BY 4.0); weather data by Open-Meteo.com.],
) <tab-data>

Items are daylight periods, defined by a NESO forecast of at least 200 MW. Each forecast uses only the NESO file issued at least 30 minutes before the round closed. Models were retrained each month on earlier data only. The test year 2025 holds 362 days and about 7,800 items per horizon. PV_Live reported capacity rising from 18.0 to 21.0 GWp between 2024 and 2025, so a forecaster must cope with a moving target.

== The public forecast leaves room

#figure(
  booktabs((1fr, auto, auto, auto, auto, auto),
    ([Horizon], [NESO], [Corrected bar], [Model], [Bar vs NESO], [Model vs NESO]),
    [1 hour], [702], [502], [471], [−28.5%], [−32.9%],
    [2 hours], [701], [550], [511], [−21.6%], [−27.2%],
    [4 hours], [686], [572], [532], [−16.6%], [−22.5%],
    [6 hours], [677], [574], [535], [−15.3%], [−21.0%],
  ),
  caption: [Mean absolute error of the central forecast in MW, 2025.],
) <tab-mae>

#figure(
  canvas(120pt, {
    let rows = (([1 h], 702, 502, 471), ([2 h], 701, 550, 511), ([4 h], 686, 572, 532), ([6 h], 677, 574, 535))
    for (i, r) in rows.enumerate() {
      let x = 40pt + i * 100pt
      for (j, v) in (r.at(1), r.at(2), r.at(3)).enumerate() {
        let h = v / 702 * 84pt
        place(dx: x + j * 20pt, dy: 94pt - h, rect(width: 17pt, height: h, stroke: 0.5pt, fill: (white, luma(175), black).at(j)))
      }
      note(x - 10pt, 98pt, w: 76pt)[#r.at(0) ahead]
    }
    seg(30pt, 94pt, 432pt, 94pt)
    note(96pt, 110pt, w: 250pt)[white: NESO · grey: corrected bar · black: reference model]
  }),
  caption: [The same errors. Most of the gain comes from the bar's corrections; the model adds a smaller further step.],
) <fig-mae>

Over daylight items in 2025 the NESO figure averaged about 8% below PV_Live. Part of the gap in @tab-mae is this consistent difference in level, which any user could remove. That is why it belongs inside the bar and earns no reward.

== Skill beyond the bar

#figure(
  booktabs((1fr, auto, auto, auto, auto),
    ([Horizon], [Skill over bar], [Lower bound], [Winter skill], [80% range covers]),
    [1 hour], [7.44%], [6.68%], [5.91%], [75.6%],
    [2 hours], [7.99%], [7.24%], [5.38%], [76.0%],
    [4 hours], [7.66%], [6.82%], [4.28%], [75.2%],
    [6 hours], [6.87%], [6.08%], [3.55%], [75.4%],
  ),
  caption: [Reference model against the full bar, 2025: pinball skill, its 20th-percentile bound over resampled days, the same skill for November to February, and coverage of the $q_(0.1)$ to $q_(0.9)$ interval.],
) <tab-skill>

The reference model is deliberately small: a gradient-boosted correction to the bar's median, applied at half strength, with a range taken from its own errors. Its inputs include day-old radiation forecasts from five weather models. Settings, and the decision to use these inputs, were fixed on July to December 2024.

*What did not work.* Our first model, which predicted all three quantiles directly, was 2.8% to 4.5% _worse_ than the bar. A second, with a single blended weather input, reached 1.4% to 2.7% and missed our 3% condition. The model reported here is the third to be tried on 2025, so the figures should be read as optimistic. The gain is also larger than on the 2024 selection window (mean 3.0%), for reasons we have not tested. The replay uses revised outturn, which is cleaner than what is available live, and the payout simulation uses the same model.

= Why the design can work

+ *The baseline is visibly beatable.* Simple corrections cut the operator's error by 15% to 29% on a full year of data.
+ *There is signal beyond the corrections.* A small model on free weather data improved on the bar at all four horizons, including in winter. Miners may bring satellite imagery, further weather models and finer spatial data. Whether they will add much is untested.
+ *Cheating has to beat arithmetic.* The outcome does not exist when the forecast is sealed, so it cannot be looked up, and Propositions 1 and 2 remove the two cheapest strategies.
+ *Feedback is fast.* A day offers about 13 daylight periods per horizon in December and 30 in June, far more settled outcomes than markets that wait weeks.
+ *Participation is cheap.* The reference model trains on an ordinary processor, so an independent miner needs no accelerator.
+ *Failure is safe and visible.* If nobody adds accuracy, the feed serves the bar, the reward is withheld and the scorecard says why.

= Evaluation <sec-eval>

We set a condition for proceeding before running the replay: on a later period than the training data, *mean pinball loss should improve on the full bar by at least 3% at some horizon, with a positive day-resampled lower bound and no deterioration in winter*. The third model of @sec-evidence meets all three parts, with 6.9% to 8.0% on 2025. Because 2025 had already been examined, the test that remains is live scoring on the test network.

Any further replay must not see what a live miner could not. Weather inputs are forecasts as issued one day ahead @openmeteo, never observations; NESO issue times are delayed by 30 minutes to reflect publication; and the latest actual is lagged by one further period, because archived data are cleaner than live data. Before outside miners join, the constants are published and reference attackers (echo, spreadsheet correction, interval widening, noisy copies, late and malformed messages) are run with their results reported.

Live operation will give limited statistical evidence. Recent winter days offered 10 to 14 half-hours above 200 MW @pvlive, so two weeks yields fewer than 200 strongly correlated targets from a single season. Live rounds show that the system works; the replay carries the statistical weight.

= Limitations

Several weaknesses cannot be removed by the mechanism. The owner writes the code, the bar and the constants, and runs the principal validator. Truth is a modelled estimate from a research service that may change or cease @pvterms. Miners may resell another forecast; this is undetectable and is paid to the extent that it adds accuracy. If a single public model captures all available skill, the subnet adds nothing, and the replay is intended to discover this. Free weather access is limited to non-commercial use @omterms, so a commercial service needs a licensed source @ecmwf. A single home computer is a point of failure. Legal and tax obligations for any sale of forecasts or tokens have not been established.

= Conclusion

Sunbar treats a forecast as a claim made before the fact and settled against it. Its central choice is to pay only for information beyond a deliberately strong free baseline and beyond what has already been contributed. This removes payment for echoing and for exact duplication, limits it for noisy duplication, and leaves open the problems of a single operator with distinct models and of trust in the owner. Replays show skill beyond the bar, above the level we asked for, though not on wholly unseen data. The next step is to see whether it survives live scoring, and whether others can add to it.

#{
  set par(first-line-indent: 0em, justify: false)
  set text(size: 8.8pt)
  bibliography("refs.yml", title: "References", style: "ieee")
}
