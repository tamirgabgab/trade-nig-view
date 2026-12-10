# Why: the terms and what would change the decision

The Trade plan's **Odds** and **Size & check** tabs each carry a "why" card (DT12, ADR 0132). It takes apart the
number the tab already computed (the probability, the size, the verdict of the check) into the pieces it was made
of, and says how far each input would have to move for the decision to flip. It computes nothing new about the
market: every number on it comes from the same computation as the tab, and the tab's numbers do not change.

**Not a cause and not a recommendation.** "Had the close been 97.42, p would have been under the break-even" is a
statement about the model, with everything else held where it is. Markets do not hold the rest fixed, and the model
was fitted to the past; nothing here says what to do.

## The odds: the terms

[Odds](learn:odds) stacks its sources in one logistic model on standardised columns, with one flag per source that
was unknown on some training rows:

$$
L = \beta_0 + \sum_{s}\sum_{j} \beta_{sj}\,x_{sj} + \sum_s \gamma_s\,u_s,
\qquad x_{sj} = \frac{r_{sj} - \mu_{sj}}{\sigma_{sj}}
$$

where $r_{sj}$ is a source's raw column now (the forecast's and the meta-label's probabilities as logits), $\mu$ and
$\sigma$ the training rows' mean and deviation, and $u_s = 1$ when the source is unknown now ($x_{sj} = 0$ then). The
card shows each $r$, $x$, $\beta$ and $\beta x$, the intercept, each flag's $\gamma u$ and their sum $L$, computed
with a compensated sum. A source with weight 0 or left out has no row; the Sources table says why. Each row is
rounded on screen, the sum is of the full numbers, so the rows can miss it by a digit.

Then $\hat p = \sigma(L) = 1/(1+e^{-L})$, before the calibration, and the calibration map $g$ as its own step:

* **Platt:** $p = \sigma(a\,\operatorname{logit}(s) + b)$ with $s = \hat p$ clipped to $[10^{-4}, 1 - 10^{-4}]$;
* **Isotonic:** a non-decreasing step function through its knots $(s_k, g_k)$, linear between them and flat
  beyond the ends; the card shows the segment $\hat p$ falls on ("flat … on this step" when both its knots map
  to the same value, "flat … beyond its knots" past the ends).

The decision is $p \ge \theta$, with $\theta = 1/(1+R)$ the break-even hit rate before costs ($R$ the drawing's
reward to risk).

## One input, exactly

With the rest held, the log-odds is linear in each standardised column, so the flip is found in the log-odds,
without a search. First the map is inverted: the log-odds $L^*$ where $g(\sigma(L^*)) = \theta$.

* **Platt** inverts exactly: $L^* = (\operatorname{logit}\theta - b)/a$ (reached at and above it when $a > 0$,
  at and below it when $a < 0$). When $\theta$ is outside what the clipped map can give, no log-odds reaches it, or
  every one does, and the card says so.
* **Isotonic:** with $g_{k-1} < \theta \le g_k$, $s^* = s_{k-1} + (\theta - g_{k-1})(s_k - s_{k-1})/(g_k - g_{k-1})$
  and $L^* = \operatorname{logit} s^*$. When $\theta$ lies on a **flat step** ($g_k = \theta$ for $s$ from $s_k$ to
  $s_m$), every score on it gives exactly $p = \theta$: the card shows that **range** of log-odds, not one point.

Then each input: for a column with weight $\beta$, the raw value where $L = L^*$ is

$$
r^* = \mu + \sigma\,\frac{L^* - (L - \beta x)}{\beta},
$$

shown as the input is shown (a probability for a logit column) and only inside the input's range (a rank between 0
and 1, a probability strictly inside $(0, 1)$). The session's clock has two columns of one input, $f$ and
$(f - \tfrac12)^2$; with the rest held its log-odds is a quadratic in $f$,

$$
L(f) = c_2 f^2 + c_1 f + c_0,\quad c_2 = \frac{\beta_2}{\sigma_2},\ c_1 = \frac{\beta_1}{\sigma_1} - c_2,\
c_0 = L_{\text{rest}} + \frac{c_2}{4} - \frac{\beta_1\mu_1}{\sigma_1} - \frac{\beta_2\mu_2}{\sigma_2},
$$

solved with the numerically stable form of the quadratic formula. The setup's "fired here" is a flag, not a level:
the card shows $p$ with it toggled. A source unknown now is shown as such: its flag term stands in for it.

## The last bar: the close and the range

The close and the bar's range are not single columns: the forecast, the regime and the setup's flag all read them.
So the card **recomputes the last bar's inputs** on a hypothetical last bar and searches.

* **The close** $c$: the open is kept, the high and the low stretch to hold the new close.
* **The range**: the wicks times $k$ (the open and the close kept): $H' = \max(O, C) + k\,(H - \max(O, C))$,
  $L' = \min(O, C) - k\,(\min(O, C) - L)$.

Held fixed: the model, its calibration map, the exits in units of the volatility, and every bar before the last.
Recomputed on the moved bar: the forecast's probability (when $h \le 60$), the variance-ratio $z$, the volatility
rank, the setup's flag (a strategy reruns on the moved bar; its context bars are not moved) and its hit rate. The
recompute reads a tail of the bars long enough that its values at the actual bar equal the full computation's (a
test checks both this and a moved bar against a full recompute).

The search, for each separately: from the actual value outwards on each side, a grid of $n$ points, then the first
interval whose ends disagree is bisected to the tolerance:

| | Searched | Tolerance |
|---|---|---|
| Close | $c_0 e^{\pm m\,\sigma_0\sqrt h}$ ($m$ = 4, $\sigma_0$ the bar's Yang-Zhang) | one tick |
| Range | $k$ from 0 to $k_{\max}$ (4) | 0.01 |

The decision as a function of the close is not monotone and has jumps (the forecast's probability is a share of
paths, the rank and the flag are steps): the card gives the **nearest** flip on each side, between the last value
with the decision of now and the first with the other. With no flip on the grid it says **none in the range** and
shows no number; a flip narrower than a grid step can be missed, which is why the grid is a setting. With no input
the model keeps that reads the price, nothing moves $p$ and nothing is searched.

## The size

[DT4](learn:trade-sizing) sizes by the smallest of its limits. A risk limit gives units = money / risk a unit
($|$price $-$ stop$|$): the max loss, Kelly, the evidence ladder and the correlated room; a value limit gives
units = money / price: the position cap, the largest order and the cash less its buffer. Then whole units (down).
The card shows each limit's money as its parts, the division, the units before and after the floor, and which one
binds.

**The stop where the binding kind changes.** Only the risk changes with the stop, so with $M$ the smallest risk
limit's money and $U$ the smallest value limit's units, the two kinds give the same units at the risk
$M / U$: the stop is $\text{price} - s\,M/U$ ($s = +1$ long, $-1$ short). It is exact before whole units. It is
computed as this screen would size after the stop moves: with no History Run, so no Kelly and a thin ladder.

**The stop for the minimum reward to risk:** $\text{price} - s\,W / R_{\min}$, with the reward a unit
$W = s\,(\text{target} - \text{price})$;
farther from the entry, the check blocks. So a stop where the binding kind changes that lies farther than this one
is not shown: reward:risk refuses first, and the size there is 0 (DT16, ADR 0139). On an exact tie of the two kinds
the earlier limit in the table binds, as the size does.

## The check

Every rule of [DT5](learn:trade-sizing)'s check, the ones that passed too, with its value, its threshold and the
room left (negative: past it). A rule's state is the check's own verdict, so the card never disagrees with it; a
rule with nothing to check is "off". The correlated rule blocks only when correlated entries add to the loss: with
none, its value is this trade's own loss, which the max-loss rule covers.

## What it does not say

* Not a cause: moving one input with the rest held is a what-if of the model, not of the market.
* Not a recommendation, and not a forecast of where the close will be.
* The search covers a stated range at a stated tolerance; outside it, or between grid points, it says nothing.
* A model that does not beat the constant still has a card; the Odds tab's warning stands beside it.

Where it is on the screen: the guide's [Odds](learn:guide-indicators-and-analysis#odds) and
[Size and check](learn:guide-indicators-and-analysis#size-and-check); the whole path of a day trade:
[Day trading](learn:day-trading).
