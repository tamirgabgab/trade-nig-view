# Meta-labeling

A saved model decides the side and the rules of its trades. Meta-labeling adds a second model that decides only
whether to take each one. In Agents this is the **Meta-label filter** card under the recommendations, and it is shown
only: no recommendation, account or agent changes with it.

## What it answers

*"My model makes this trade. Is it one of the trades worth taking, or one to pass on?"*

The first model (the primary one) says "buy here". It does not say how often that kind of signal earns after costs. The
second model learns that from the first one's own record. It never picks a direction and never moves a stop: it
outputs the chance that the trade earns, $p$, and ChartLab takes the trade only when that chance pays for the model's
average loss. The idea is López de Prado's (see *Where it comes from*).

Everything is judged against the same trades **without** the filter, and against random filters that take as many
trades. A filter that does not beat luck is reported as "No edge found".

## Formula

### The label, the features and the weights

A trade earns, $y_i = 1$, when the engine closed it at a net return above zero, both fills' costs included:

$$
y_i = \mathbf{1}\{ r_i > 0 \}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $y_i$ | the label of trade $i$: it earned or it did not | 1 or 0 |
| $r_i$ | the trade's net return after commission and slippage | fraction, about −0.05 to +0.10 |

The **features** are read at the close before the entry's bar, so nothing later is used. Their names on the card:

| Feature (card label) | What it is |
|---|---|
| Regime (variance ratio z) | the variance ratio's $z$ statistic, from which [market regime](learn:market-regime) cuts its labels |
| Volatility percentile | the [historical volatility](learn:historical-volatility) percentile |
| Forecast P(up), % | the [forecast](learn:forecast-probability)'s P(up) at the profile's horizon |
| Headlines a bar | the bar's [headline](learn:news) count |
| Order-flow imbalance, % | the [order-flow](learn:order-flow) imbalance |
| Spread, bps | the median quoted spread of the last day sampled before the decision's day |

Trades overlap in time, so they are not independent. Each is weighted by its **average uniqueness**:

$$
u_i = \frac{1}{\lvert T_i \rvert} \int_{T_i} \frac{d\tau}{c(\tau)}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $T_i$ | the time span of trade $i$, entry to exit | seconds |
| $c(\tau)$ | how many of the record's trades are held at instant $\tau$ | 1 or more |
| $u_i$ | the weight of trade $i$: 1 for a trade held alone, less when others are open beside it | 0 to 1 |

A feature unknown for a trade (the order flow before it was collected, say) is set to 0 with a 0/1 "unknown" column
beside it, so the whole history still trains.

### The two models

Both are one **penalised logistic regression**. With a design matrix $X$ (an unpenalised intercept first), the
weights $w_i = u_i$, and a penalty $S_\lambda$ built from blocks that do not overlap:

$$
\ell_p(b) = \sum_i w_i\bigl(y_i \eta_i - \ln(1 + e^{\eta_i})\bigr) - \tfrac12\, b^\top S_\lambda\, b,
\qquad \eta = X b, \qquad P(\text{earn}) = \sigma(\eta) = \frac{1}{1 + e^{-\eta}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $b$ | the coefficients (intercept, slopes or spline weights, flag weights) | log-odds |
| $\eta_i$ | the log-odds of trade $i$ | log-odds |
| $w_i$ | the trade's uniqueness weight | 0 to 1 |
| $S_\lambda$ | the penalty: $\sum_j \lambda_j S_j$, one block $S_j$ for each feature | symmetric, not negative |
| $\sigma$ | the logistic function | 0 to 1 |

It is maximised by IRLS (Newton's method with step halving). The maximiser $\hat b$ is the posterior mode under the
Gaussian prior $N(0, S_\lambda^-)$, and the inverse of the Hessian $H$ at the mode is the covariance of the Laplace
approximation to the posterior.

Both models see each feature as its **rank** in the training window, $\rho(x) = (\#\{t < x\} + \tfrac12\#\{t = x\})/n$,
the share of the training values below it. A model on ranks does not change under any increasing map of a feature
(the log of a volume, say).

1. **Linear (Bayesian logistic regression).** One slope on each standardised rank, one $\lambda$ for all the slopes
   ($S_j = I$: an L2 prior). The intercept is not penalised.
2. **GAM (logistic generalised additive model with P-splines).** Each feature is a curve $f_j(\rho)$, a sum of ten
   cubic B-splines on equal knots over $[0, 1]$ (ranks, so the knots follow the data's quantiles), centred so
   that the curve sums to zero over the training values (a sum-to-zero constraint, by QR). Its roughness is penalised by
   second differences of the spline weights:

$$
\eta = b_0 + \sum_j f_j(\rho_j), \qquad
S_j = Z_j^\top D_2^\top D_2\, Z_j, \qquad
\tfrac12\,\lambda_j\, \beta_j^\top S_j\, \beta_j
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $f_j$ | the smooth curve of feature $j$, its term in the log-odds | log-odds |
| $\rho_j$ | the feature's rank in the training window | 0 to 1 |
| $D_2$ | the second-difference operator on the ten spline weights | |
| $Z_j$ | the sum-to-zero basis (ten weights become nine free ones) | |
| $\lambda_j$ | the smoothness of feature $j$: large leaves a straight line, small a wiggly curve | $10^{-6}$ to $10^{8}$ |

A large $\lambda_j$ turns a curve into a straight line, so the linear model is the GAM's limit.

**The penalties are learnt, not tuned.** Each $\lambda_j$ is chosen by the Laplace-approximated restricted marginal
likelihood on the training window only, using the Fellner–Schall update, iterated from $\lambda = 1$ to its fixed
point:

$$
\lambda_j \leftarrow \frac{r_j - \lambda_j \operatorname{tr}\!\bigl(H^{-1} S_j\bigr)}{\hat b^\top S_j \hat b},
\qquad
\mathrm{edf} = \operatorname{tr}\!\bigl(H^{-1} X^\top W X\bigr)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_j$ | the rank of the penalty block $S_j$ | 8 for a curve (nine free weights, the straight line unpenalised); the number of flags for the flags' block | count |
| $H$ | the Hessian of $-\ell_p$ at the mode | matrix |
| $W$ | the diagonal of $w_i \mu_i (1 - \mu_i)$ at the mode | matrix |
| $\mathrm{edf}$ | effective degrees of freedom: how many free parameters the fit really uses | 1 for a straight line, up to 9 for a free curve, for each feature |

Because the penalties are read from the training rows, no out-of-sample trial is spent.

**The output is moderated** (MacKay). A trade whose features sit where the model learnt little gets a probability
pulled towards one half:

$$
P(\text{earn}) = \sigma\!\left(\frac{m}{\sqrt{1 + \pi v / 8}}\right), \qquad m = x^\top \hat b, \quad v = x^\top H^{-1} x
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m$ | the log-odds at the posterior mode | log-odds |
| $v$ | the posterior variance of those log-odds | 0 up; large where the data is thin |

### The fixed rule that picks a model

At each refit the rule reads the training rows only, never a test window's result.

$$
\mathrm{EPV} = \frac{\min(\text{wins},\ \text{losses})}{\mathrm{edf}_{\text{GAM}}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| EPV | events per parameter | 0 to hundreds; 10 is the usual floor |
| wins, losses | the training trades that earned and that did not | counts |
| $\mathrm{edf}_{\text{GAM}}$ | the GAM's effective degrees of freedom on those rows (even when the linear model is chosen) | about 1 to 9 for each feature, summed |

In order:

1. Fewer than **50** events of the smaller class (won or lost): **no filter**; every trade passes. The card says
   "Not enough yet (12 of 50 events)".
2. A feature known on fewer than **30 %** of the training trades, or constant on them, is left out of this refit. If no
   feature is left, no filter.
3. EPV below **10**: the linear model. EPV of **10 or more**: the GAM.
4. **Hysteresis**, so the choice does not flip at the line. After a linear refit, the GAM needs EPV 12 or more. After
   a GAM refit, the linear model returns only below 8.

| The previous refit | EPV | Model now |
|---|---|---|
| none (the first) | below 10 / 10 and up | linear / GAM |
| linear | below 12 / 12 and up | linear / GAM |
| GAM | 8 and up / below 8 | GAM / linear |

The rule's text is hashed (the *rule* shown under the curve), so a change to it is visible.

### The decision

A trade is **taken** when its expected net return is positive:

$$
p\,W - (1 - p)\,L > 0 \quad\Longleftrightarrow\quad p > \frac{L}{W + L}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p$ | the model's P(earn) for the trade | 0 to 1 |
| $W$ | the weighted average net return of the training trades that earned | fraction, about 0.01 to 0.05 |
| $L$ | the weighted average loss (a positive number) of the training trades that did not | fraction, about 0.01 to 0.04 |

This is not "$p > 0.5$". If wins are larger than losses, a trade with a $p$ below one half can still pay. The costs are
already inside each $r_i$, so they are not subtracted again.

### Refits, purge and embargo

The model is refitted at the start of each of the leaderboard run's out-of-sample windows, and of the holdout, on an
expanding set of trades. A trade enters refit $k$'s training only when its **label was known $H$ bars before the
window starts**:

$$
t_{e_i + H} < T_k
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $e_i$ | the bar where trade $i$ exits | bar index |
| $H$ | the profile's long horizon (its reversal window): Day 12 bars, Swing 70 bars, Position 20 sessions, Long-term 12 weeks | bars |
| $T_k$ | the start of window $k$ | time |
| $t_{e_i + H}$ | the time $H$ bars after the exit | time |

Why: a trade's label is its outcome, so it exists only after the exit. A trade still open at $T_k$ has no label
(**purging**: it must not train). A trade that closed just before $T_k$ has a label, but it is built from the same
prices and the same regime as the window's first trades; training on it leaks the test window's neighbourhood into the
model (**embargo**: leave a gap of $H$ bars). A trade still open at the record's end is never in a training set.

```text
time ->     |-------- training window --------|  gap H  | window k (tested) |
trade A     [entry ---- exit]                                                 trains (exit + H before T_k)
trade B                   [entry ---- exit]                                   trains
trade C                                   [entry ---- exit]                   embargoed (exit + H is after T_k)
trade D                                            [entry -------------- exit]  open at T_k: purged
                                                          ^ T_k
```

One more refit on every trade known at the record's end gives the model behind the recommendations'
**Meta-label filter** line.

### With and without, and the null

A trade passed on is made flat over its bars: each bar's return from the entry to the exit is set to 0. Both curves
then give daily returns, and the card shows the Sharpe, the [Deflated Sharpe](glossary:deflated-sharpe), the
[hit rate](glossary:hit-rate), the average win and loss, and the trades taken and passed on.

The verdict compares the trades taken (over the windows where a model was fitted) with **1,000 random filters** that
take as many trades in each window (seed 0). With $\bar r$ the filter's mean net return and $\bar r^{*}_k$ the
random filters':

$$
p_{\text{null}} = \frac{1 + \#\{k : \bar r^{*}_k \ge \bar r\}}{1 + 1000}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar r$ | the mean net return of the trades the filter took | fraction, about 0 to 0.03 |
| $\bar r^{*}_k$ | the same mean for random filter $k$, which draws as many trades from each window without replacement | fraction |
| $p_{\text{null}}$ | the share of random filters at least as good, counting the filter itself | 0.001 to 1 |

An **edge** is $p_{\text{null}} < 0.05$; otherwise "No edge found". The smallest possible value is $1/1001 \approx
0.001$. The test needs 20 trades taken by a fitted filter; below that, "Not enough yet".

## Worked example

A synthetic record, made to show the arithmetic (not market data): 150 trades, three features, a planted relation
between the first feature and whether the trade earns. The first refit sees all 150.

1. **Events.** 83 earned and 67 did not. The smaller class has 67 events, above 50, so a filter is possible.
2. **Features.** All three are known on every trade, so none is left out.
3. **The GAM.** Fitted on the 150 rows, with the $\lambda_j$ from the Fellner–Schall fixed point, it has
   $\mathrm{edf} = 4.99$.
4. **EPV** $= 67 / 4.99 = 13.4$. With no previous refit the line is 10, so the rule picks the **GAM**. After a linear
   refit the line would be 12, and 13.4 clears it too.
5. **W and L** from the training trades: $W = 2.22\,\%$, $L = 1.79\,\%$. The break-even probability is
   $L/(W+L) = 1.785/4.009 = 0.445$.
6. **Three candidate trades**, with the first feature at 1.2, at −1.2 and at 0 (the others at 0):

| First feature | P(earn) | $pW - (1-p)L$ | Verdict |
|---|---|---|---|
| 1.2 | 0.907 | +1.85 % | take |
| −1.2 | 0.210 | −0.94 % | pass on |
| 0 | 0.586 | +0.57 % | take |

   The middle one has a $p$ near 0.2: far below 0.445, so the filter passes. The linear model on the same rows gives
   0.866, 0.198 and 0.563, and the same three verdicts.

7. **The null on one window**, again synthetic: 100 trades, 41 taken. The filter's mean net return was 2.54 %. Of the
   1,000 random filters that take 41 of the 100, none matched it, and their mean was 0.28 %. So
   $p_{\text{null}} = (1 + 0)/1001 = 0.001$. (This example's filter picked its trades knowing the outcome, so it
   is far better than a real one; it only shows the floor.) If instead 23 random filters had matched it,
   $p_{\text{null}} = 24/1001 = 0.024$: still an edge. At 50 matches, $51/1001 = 0.051$: no edge found.

## How to read it

Open **Meta-label filter** under the recommendations in Agents ([the guide chapter](learn:guide-agents#the-meta-label-filter)
lists every control).

- **The verdict line** first: "An edge" (fewer than 5 % of random filters did as well) or "No edge found", or "Not
  enough yet" below 20 trades taken by a fitted filter.
- **With and without.** Compare the Sharpe, the Deflated Sharpe, the hit rate, the average win and loss, and the
  trades taken and passed on. A filter that raises the hit rate but also drops most of the winners is not an
  improvement. A statistic under its threshold says "Not enough yet", not a number.
- **The curve** (growth of 100): a trade passed on is flat over its bars.
- **Refits.** One row a window, and a last row for the model the recommendations read: the model chosen (or "No filter" and
  why), its EPV and effective parameters, the trades it learnt from (earned or not), the features left out, and how
  many of the window's trades it took.
- **The curves.** The recommendations' model, a feature each: its term in the log-odds over the feature's own values, with
  $\pm 2$ posterior deviations shaded. Above the dashed zero, that value raises P(earn). A linear model shows its
  slope. A wide band means the data is thin there.
- **P(earn) against whether the trade earned**: a reliability diagram and a Brier score, as for the forecast (see
  [Forecast probability](learn:forecast-probability)). A calibrated filter has points near the diagonal.
- **A recommendation's line** reads **Meta-label filter**: Take or Pass on, P(earn), the model and its EPV, or why
  there is no filter. It does not change the order of the list.

The filter's trials are recorded under `meta:<profile>` (one for each symbol, the rule's hash in its name) and counted
with the profile's leaderboard trials in the Deflated Sharpe. Every change to the rule is therefore paid for, in the
same way as any other configuration tried (see [Backtesting honestly](learn:backtesting-honestly)).

## Where it comes from

- **Meta-labeling**: M. López de Prado, *Advances in Financial Machine Learning* (2018), chapter 3. The same book
  gives the **uniqueness weights** of overlapping labels (chapter 4) and the **purging and embargo** of a
  cross-validation (chapter 7).
- **P-splines**: P. Eilers and B. Marx, "Flexible smoothing with B-splines and penalties" (1996).
- **Fellner–Schall update and the marginal likelihood**: S. Wood and M. Fasiolo, "A generalized Fellner-Schall
  method for smoothing parameter optimization" (2017); S. Wood, *Generalized Additive Models* (2nd ed., 2017).
- **The moderated output** of a Laplace-approximated classifier: D. MacKay, "The evidence framework applied to
  classification networks" (1992).
- **Events per variable**: P. Peduzzi et al. (1996), the origin of the "10 events per parameter" rule of thumb.
- ChartLab's design, the numbers above and the choice of two models: ADR 0097 and the answers 89 to 99 in
  `docs/PHASE5_PLAN.md`. The code is `backend/app/analysis/meta_models.py` (the two models and the rule) and
  `backend/app/agent/meta_filter.py` (features, weights, the walk, the null).

## Limits

- **It is shown only.** Acting on the filter (an account's or an agent's trades) is a later step, and only once it
  beats the null. Nothing in a recommendation, an account or the journal changes with it.
- **Small samples.** 50 events of the smaller class is a high bar on purpose. A Long-term or Position model may say
  "Not enough yet" for years. Below it there is no filter, never a number.
- **Only ranks, six features.** The model reads six numbers and learns nothing else about the market. It can find that
  trades taken in a calm market earn more; it cannot find a pattern in the price itself.
- **Smoothness is learnt, so it can be wrong.** With a few hundred trades the GAM's curves are noisy, and the Laplace
  approximation is only an approximation. The penalty is set at the fixed point of the update (PQL's REML), which is
  close to, not exactly, the maximum of the marginal likelihood.
- **The null judges the filter's mean return**, not its Sharpe. A filter can lower the mean and still look better by
  the Sharpe; the card shows both.
- **Walked on today's data.** The record is the model's family walked forward again. If the data there is now differs
  from what its leaderboard run saw, the card says so ("Walked on the data there is now, not exactly as its
  leaderboard run").
- **No line on a past day's recommendations.** The current refit learnt from trades that closed after that day, so showing its
  line there would be a lookahead (see [Lookahead and replay](learn:lookahead-and-replay)). The recommendations the
  agent service stores for an account or a paper agent have none either.
- **Not advice.** A past record of a filter is research on past data.
