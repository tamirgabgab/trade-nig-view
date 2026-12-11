# Odds: one calibrated probability and conformal ranges

The Trade plan's **Odds** tab puts one number on a drawing: the probability that its target comes before its stop
within its holding time. It stacks what other tabs already compute, walks the result forward through the history
so that every number it is judged on was made without its answer, and says whether it beats the plain base rate.
Beside it, conformal ranges for the move over the holding time, with the coverage they really had.

**A probability is information, not a recommendation.** It is a frequency the past supports under stated
assumptions; it says nothing about the size to take, and nothing here places an order.

## The label

Every eligible past bar $f$ is played to the drawing's exits exactly as the
[Setup history](learn:setup-history)'s random bar: the target and the stop are the drawing's distances in units of
the volatility at $f$, the entry the next bar's open, the horizon the drawing's $h$ bars (intraday also the
session's close). Then

$$
y_f = \begin{cases} 1 & \text{the target came first} \\ 0 & \text{the stop came first, or both in one bar} \end{cases}
$$

and a bar that hit neither by the horizon, or is still open, has no label (the tab counts them). The label of $f$ is
**known** at its exit bar $e_f$.

## The sources

| Source | Columns | Left out when |
|---|---|---|
| Forecast P(up) (F1) | the forecast's probability of an up move over $h$, as a logit | $h > 60$ bars |
| Meta-label (AG6) | a saved model's walked chance to earn on this symbol and side, as a logit | no model chosen, not walked yet, no trade here |
| Regime (G1) | the variance-ratio $z$ and the volatility's rank | — |
| Setup history (DT1) | the setup fired at $f$ (0 or 1), and its rate so far $(w+1)/(n+2)$ | no setup in the History form |
| Session clock (DT2) | the share of the session gone, $u$, and $(u - \tfrac12)^2$ | daily bars |

The setup's rate counts only the firings that had exited by $f$ ($w$ targets of $n$): it never reads a later one.

## Stacking

Each column is standardised by its training rows' mean and deviation; an unknown value is 0, with a flag column of
its source. The model is a logistic regression

$$
P(y = 1 \mid x) = \sigma\Big(\beta_0 + \sum_{k \in S} \big(\beta_k^\top x_k + \gamma_k\, \mathbb 1[\text{unknown}_k]\big)\Big),
\qquad \sigma(z) = \frac{1}{1 + e^{-z}}
$$

fitted by maximum likelihood with a ridge of $\lambda = 1$ on the slopes and flags (none on the intercept):

$$
\hat\beta = \arg\max_\beta \sum_i \big[y_i \eta_i - \ln(1 + e^{\eta_i})\big] - \frac{\lambda}{2} \sum_{j \ge 1} \beta_j^2 .
$$

| Symbol | Meaning |
|---|---|
| $S$ | the sources kept |
| $x_k$ | source $k$'s standardised columns |
| $\eta_i$ | the linear predictor of row $i$ |

**Weight zero.** On the training rows alone, the rows are cut into four blocks in time; blocks 2 to 4 are each scored
by the model fitted on the rows whose label was known before the block starts (purged and embargoed, as below), and
the pooled Brier score is $B(S)$. While removing some source scores no worse, $B(S \setminus k) \le B(S)$, the one
whose removal scores lowest is removed. A removed source's weight is **exactly 0**, and the tab says it adds
nothing; with none left the model is the base rate.

## The walk: purging and the embargo

The model is refitted at the first bar $F$ of every week (intraday) or month (daily), on the rows that may train it:

$$
\text{trainable at } F \iff e_f + h < F
$$

**Purging** drops a row whose label was not known yet ($e_f \ge F$: its outcome overlaps the window). The
**embargo** of $h$ more bars drops a row whose label became known just before $F$, whose inputs overlap the
window's first rows. A refit uses the most recent 5,000 such rows, and needs at least the setting's least events of
the rarer outcome; under it, the tab says how many are missing and shows no probability. The window's bars get that
refit's out-of-sample probability.

## Calibration: isotonic and Platt

The stacked probabilities of a window are mapped by a calibrator fitted on the **earlier** windows' out-of-sample
probabilities whose labels may train $F$ (nested: no bar is calibrated by a map that saw it).

**Isotonic regression** finds the non-decreasing step function closest to the outcomes,

$$
\hat g = \arg\min_{g\ \text{non-decreasing}} \sum_j w_j\, (\bar y_j - g_j)^2 ,
$$

by pooling adjacent violators (ties pooled first, then every decreasing pair merged into its weighted mean). A new
score is interpolated linearly between the knots, flat beyond the ends.

**Thin ends.** Three top scores that all hit form an end block of 1.0: a "certain" 100 % from three points. So each
end block is pooled with its neighbour (their weighted mean) until it holds Settings › Probabilities › **Least points
in an isotonic end block** (20) calibration points (DT16, ADR 0140). Pooling the two outermost blocks keeps the map
non-decreasing and its mean; only the ends move.

**Platt scaling** fits two numbers, $\hat p = \sigma\big(a \operatorname{logit}(s) + b\big)$, by maximum likelihood.
It needs far fewer points than isotonic and cannot overfit their noise, so **Auto** uses Platt under the setting's
threshold (500 calibration points) and isotonic from there. A score already calibrated gives $a \approx 1$,
$b \approx 0$: calibrating it again barely changes it.

## Brier and the constant

$$
B = \frac1n \sum_{i=1}^{n} (p_i - y_i)^2, \qquad \text{skill} = 1 - \frac{B}{B_{\text{constant}}}
$$

The **constant** is each refit's training base rate, scored on the same bars. The tab shows the combined model, each
source alone (fitted, walked and calibrated the same way) beside the constant **on that source's own bars** and its
skill there (DT17: a source known on fewer bars is compared on those bars only), and the reliability diagram (the
calibrated probability against the share that hit, per 10 % bin). A model that does not beat the constant is shown
as such: its probability is then the base rate's, not an edge.

**Beating it, or luck** (DT17, ADR 0144). A small skill on a few hundred bars can be luck. The tab tests it: with the
loss differences $d_t = (p_t - y_t)^2 - (c_t - y_t)^2$ in time order, their mean $\bar d = B - B_{\text{constant}}$
and its standard error $\hat\sigma$ by Newey-West with lag $h - 1$ (a label spans $h$ bars, so neighbouring labels
overlap and are not independent), the Diebold-Mariano test. The skill's one-sided lower bound at confidence $c$ is

$$
\text{skill}_{\text{low}} = -\frac{\bar d + z_c\,\hat\sigma}{B_{\text{constant}}}
$$

and the badge reads **Beats the constant** only when it is above 0; **Cannot tell yet** when the model scored better
on these bars but the bound is not above 0; **Does not beat the constant** when it scored no better. The confidence is
Settings › Day trading › Probabilities › *Beats the constant with confidence* (95 %, one-sided, $z = 1.645$).
Example: 39 bars with a skill of 0.022 read "beats" before DT17; their lower bound is below 0, so now "Cannot tell
yet".

**A computed example.** Targets hit 40 % of the time: the constant says 0.40 for every bar and scores
$B = 0.4 \times 0.6^2 + 0.6 \times 0.4^2 = 0.24$. A model scoring 0.228 on the same bars has a skill of
$1 - 0.228/0.24 = 5\%$: a small, real improvement. One scoring 0.25 is worse than knowing only the base rate, however
confident its numbers look.

## Conformal ranges

The move over $h$ bars is $y_t = \ln(C_{t+h} / C_t)$, known at bar $t + h$, with a centre $m_t$: the forecast's
expected return (F1, when $h \le 60$) or zero (a random walk).

**Split conformal.** With the scores $r_i = |y_i - m_i|$ of $n$ calibration rows and the coverage $1 - \alpha$, the
radius is the $k$-th smallest score:

$$
k = \lceil (n + 1)(1 - \alpha) \rceil, \qquad \text{range}_t = [\,m_t - \hat q,\ m_t + \hat q\,]
$$

and there is no range when $k > n$ or $n$ is under the setting's least residuals: the tab says how many are
missing, and never invents one. With $n = 100$ residuals the 90 % range uses the 91st smallest score and the 80 %
range the 81st; with $n = 8$, $k = \lceil 9 \times 0.9 \rceil = 9 > 8$ and no 90 % range exists at all.

**Normalised by volatility** (the adaptive version). The scores are divided by the bar's volatility over the horizon,
$\sigma_t = \hat\sigma^{YZ}_t \sqrt h$, and the range is $m_t \pm \hat q\, \sigma_t$: wide in a wild market, narrow
in a calm one, with the same coverage.

The calibration rows follow the same purge and embargo as the probability, at every window, and the tab shows the
coverage **measured** on the bars that came after beside the stated one.

### The promise and what it does not mean

If the calibration scores and the new one are **exchangeable** (any order of them is as likely as any other), then

$$
P\big(y_t \in \text{range}_t\big) \ge 1 - \alpha .
$$

- It is an **average** over many ranges, not a promise about this one: one range in ten at 90 % misses.
- It holds only as far as markets are exchangeable, and they are only roughly so (volatility clusters, regimes
  change); hence the measured coverage beside the stated one, and the normalised version.
- It is a range for the move, not a forecast of its direction, and not a stop or a target.

## What it does not tell you

- Whether to trade: a probability above the break-even is not an edge after costs, and the Brier score says how
  good the probabilities were, not how much they would have earned.
- The future of a market unlike its past: every number is out of sample on this symbol's own history.
- The symbols are today's (survivorship, as in [Setup history](learn:setup-history)).

Where it is on the screen: the guide's [Odds](learn:guide-indicators-and-analysis#odds); why the number is what it
is: [Why](learn:odds-why); the whole path of a day trade: [Day trading](learn:day-trading).
