# Portfolio optimization

How to split money over a set of symbols: equally (1/N), for the least variance, for the best trade of mean against
variance, for the highest Sharpe ratio, for equal risk from each, or by clusters of correlation. The Sectors view's
**Portfolio** tab draws the in-sample frontier with all six and, more importantly, walks each one forward against
1/N. Paper only: the weights are candidates to study, not investment advice and not a recommendation to buy.

## What it answers

*"Would a cleverer split of the sector ETFs have done better than an equal one, once it had to be chosen without
knowing the future? How much of a day's bad loss comes from each holding?"*

Usually the honest answer is "not by much, and often not at all" (see
[Evidence](learn:portfolio-optimization#evidence)). The tab is built to show that, not to hide it.

## Formula

### Returns and the covariance

Close-to-close simple returns of adjusted closes, $r_{t,i} = P_{t,i}/P_{t-1,i} - 1$, on the days every symbol has
(a day one symbol lacks is left out for all, never filled; a set that mixes Tel Aviv and New York uses weekly
returns, each symbol's last close of the Monday-to-Sunday week). A set that mixes currencies is in dollars first: a
shekel price $P_t$ becomes $P_t / X_{t^-}$, $X_{t^-}$ the last shekels-per-dollar rate published before day $t$. A
group whose benchmark is a price index (TA35) is its members alone: their adjusted closes earn the dividends the
index does not. A portfolio's return is then exactly $w^\top r_t$.
Over the last $T$ returns (Settings › Quant's window, 252 by default):

| Estimator | $\hat\Sigma$ |
|---|---|
| Sample | $S = \frac1T \sum_t (r_t - \bar r)(r_t - \bar r)^\top$ (population, as everywhere in ChartLab) |
| Ledoit-Wolf (default) | $\delta F + (1-\delta) S$: the sample $S$ pulled toward $F$, every pair at the average correlation $\bar\rho$ ($F_{ij} = \bar\rho\sqrt{s_{ii}s_{jj}}$), by the $\delta \in [0,1]$ that minimises the expected error (Ledoit and Wolf 2004, their closed form, as the authors' own code computes it) |
| EWMA | $\sum_t a_t r_t r_t^\top$ with $a_t \propto \lambda^{T-t}$ summing to 1 over the window, zero mean, $\lambda$ 0.94 by default (RiskMetrics) |
| Yang-Zhang × shrunk correlation | $D C D$: $D$ each symbol's Yang-Zhang volatility (opens, highs, lows and closes), $C$ the Ledoit-Wolf correlation |

With two symbols the target equals the sample ($F = S$), so Ledoit-Wolf shrinks nothing: $\delta = 0$.

The **condition number** of $\hat\Sigma$,

$$
\kappa = \frac{\lambda_{max}}{\lambda_{min}},
$$

says how much an error in the returns is magnified in $\hat\Sigma^{-1}$; above 10,000 the tab warns that the optimal
weights are unstable.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\hat\Sigma$ | the estimated covariance of the returns | a day (a week) |
| $\lambda_{max}, \lambda_{min}$ | the largest and smallest eigenvalue of $\hat\Sigma$ | a day's variance |
| $\kappa$ | the condition number | 1 and up; above 10,000 "Unstable" |
| $T$ | returns in the window | 252 days by default |

### The closed forms

With $x_1 = \Sigma^{-1}\mathbf 1$, $x_\mu = \Sigma^{-1}\mu$ (solved, never inverted), $A = \mathbf 1^\top x_1$,
$B = \mathbf 1^\top x_\mu$, $C = \mu^\top x_\mu$, $D = AC - B^2$, and weights that add up to 1 (short positions
allowed):

$$
w_{mv} = \frac{x_1}{A}, \qquad
w^* = w_{mv} + \frac1\lambda\Big(x_\mu - \frac BA x_1\Big), \qquad
w_{tan} = \frac{x_\mu}{B}\ (B > 0)
$$

$$
\sigma^2(m) = \frac{Am^2 - 2Bm + C}{D}, \quad m \ge \frac BA
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mu$ | each symbol's mean return | a day (a week); shown a year |
| $\Sigma$ | the covariance | a day (a week) |
| $\lambda$ | the risk aversion in $\max_w\ w^\top\mu - \frac\lambda2 w^\top\Sigma w$ | 3 by default; no unit |
| $w_{mv}$ | minimum variance: the least $w^\top\Sigma w$ | sums to 1 |
| $w^*$ | the mean-variance optimum; $\lambda\to\infty$ gives $w_{mv}$ | sums to 1 |
| $w_{tan}$ | tangency: the highest Sharpe ratio (cash earns 0); undefined when $B \le 0$ | sums to 1 |
| $\sigma^2(m)$ | the frontier: the least variance for the mean $m$ | the efficient branch drawn |

### The mean

$\hat\mu$ is the weakest input: a year's mean has a standard error of $\sigma/\sqrt{\text{years}}$ (25% volatility
over 10 years gives about 8% a year either way), and $\Sigma^{-1}$ bets most on its largest errors (Michaud's "error
maximiser"). **Bayes-Stein** (Jorion 1986, the default) pulls each mean toward the minimum variance portfolio's mean
$\mu_0$:

$$
\hat\mu_{BS} = (1-\phi)\hat\mu + \phi\mu_0\mathbf 1, \qquad \phi = \frac{N+2}{(N+2) + Tq}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\hat\mu$ | the window's sample mean of each symbol | a day (a week) |
| $\mu_0$ | the minimum variance portfolio's mean | a day (a week) |
| $\phi$ | the shrinkage toward $\mu_0$ | 0 to 1 |
| $N$ | the number of symbols | 2 to a few dozen |
| $q$ | the distance of $\hat\mu$ from $\mu_0$ in $S^{-1}$, $S = X^\top X/(T-N-2)$ | 0 and up |

Settings › Quant can use the sample mean instead.

### Equal risk contribution and hierarchical risk parity

Holding $i$'s share of the variance and the correlation distance HRP clusters on:

$$
RC_i = \frac{w_i(\Sigma w)_i}{w^\top\Sigma w}, \qquad d_{ij} = \sqrt{\frac{1-\rho_{ij}}{2}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $RC_i$ | holding $i$'s share of the portfolio's variance | sums to 1 |
| $(\Sigma w)_i$ | holding $i$'s covariance with the portfolio | a day's variance |
| $\rho_{ij}$ | the correlation of $i$ and $j$ | −1 to 1 |
| $d_{ij}$ | the correlation distance | 0 (identical) to 1 (opposite) |

**ERC** solves $RC_i = 1/N$ for every $i$ with $w > 0$ (Newton's method on $\frac12 y^\top\Sigma y - \frac1N\sum\ln
y_i$, then $w = y/\mathbf 1^\top y$; Spinu 2013). **HRP** (López de Prado 2016) clusters the symbols by the distance
between the columns of $d$ (single linkage, ties broken by name so the order of the symbols does not matter), orders
them so similar ones sit together, and splits the money top-down between each cluster's halves in inverse proportion
to their variances. Neither needs $\mu$ or $\Sigma^{-1}$.

### The VaR and each holding's part

At the level $\alpha$ (95% by default), a day's (a week's) loss of the portfolio $w$, with
$\sigma_p = \sqrt{w^\top\Sigma w}$ and $z_\alpha = \Phi^{-1}(\alpha)$:

$$
\text{VaR} = z_\alpha\sigma_p - w^\top\mu, \qquad
\text{ES} = \sigma_p\frac{\varphi(z_\alpha)}{1-\alpha} - w^\top\mu
$$

$$
\text{CVaR}_i = w_i\Big(z_\alpha\frac{(\Sigma w)_i}{\sigma_p} - \mu_i\Big), \qquad
\sum_i \text{CVaR}_i = \text{VaR}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\alpha$ | the VaR level | 0.95 or 0.99 |
| $z_\alpha$ | the normal quantile at $\alpha$ | 1.645 at 95%, 2.326 at 99% |
| $\sigma_p$ | the portfolio's volatility | a day (a week) |
| $\varphi$ | the normal density | |
| $\text{CVaR}_i$ | holding $i$'s part of the VaR (component VaR) | a fraction of the portfolio |

The parts add up exactly (Euler's theorem, since the VaR scales with $w$); the ES splits the same way with
$\varphi(z_\alpha)/(1-\alpha)$ in place of $z_\alpha$. The **filtered historical** VaR replays each past day's returns
rescaled from that day's EWMA volatility to today's, and takes the loss at the quantile; each holding's part is its
loss on that scenario (interpolated the same way), so the parts add up to the VaR there too. Its ES is the mean loss
at or beyond the VaR.

### The bias of the in-sample Sharpe ratio

Fitted and scored on the same $T$ returns, the best Sharpe ratio is biased up (Kan and Zhou 2007):

$$
E[\hat\theta^2] = \frac{T\theta^2 + N}{T-N-2}, \qquad \hat\theta^2_u = \frac{(T-N-2)\hat\theta^2 - N}{T}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\theta$ | the true best Sharpe ratio | a period |
| $\hat\theta$ | the in-sample best Sharpe ratio | a period; its square about $N/T$ too high |
| $\hat\theta^2_u$ | its unbiased estimate | can fall below 0 |

The tab shows both; when the unbiased one is below zero, nothing is left.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Covariance | Ledoit-Wolf | Settings › Quant |
| Covariance window | 252 days, 60 to 1,000 (on the weekly grid: the days / 5, so 50 weeks) | Settings › Quant |
| EWMA decay λ | 0.94 (0.5 to 0.999) | Settings › Quant |
| Risk aversion λ | 3 (0.1 to 100) | Settings › Quant |
| Expected return | Bayes-Stein | Settings › Quant |
| VaR level | 95% (or 99%) | the tab |
| Unstable warning | condition number above 10,000 | fixed |
| Walk forward | estimate on the last window, hold a month (21 days, 4 weeks), again | fixed |
| The paper accounts' ERC and HRP weighting | Ledoit-Wolf over the year before the entry; no allocation under 60 common returns (a fifth of that on weekly returns) | fixed |

## Worked example

Two symbols, $\sigma_1 = 20\%$, $\sigma_2 = 10\%$, $\rho = 0.5$, $\mu = (10\%, 5\%)$, a year:

$$
\Sigma = \begin{pmatrix} 0.04 & 0.01 \\ 0.01 & 0.01 \end{pmatrix}, \quad
\Sigma^{-1} = \frac{100}{3}\begin{pmatrix} 1 & -1 \\ -1 & 4 \end{pmatrix}, \quad
x_1 = \begin{pmatrix} 0 \\ 100 \end{pmatrix}, \quad
x_\mu = \begin{pmatrix} 5/3 \\ 10/3 \end{pmatrix}
$$

So $A = 100$, $B = 5$, $C = 1/3$. Minimum variance is all in the second symbol, $w_{mv} = (0, 1)$, with
$\sigma = 10\%$ and a mean of 5%. Tangency is $w_{tan} = (1/3, 2/3)$, a mean of 6.67% at a volatility of 11.55%:
a Sharpe ratio of $\sqrt C = 0.58$. With $\lambda = 3$, $w^* = (0, 1) + \frac13(5/3, -5/3) = (0.56, 0.44)$. ERC
weighs two symbols by inverse volatility, $(1/3, 2/3)$, here the same as tangency.

The VaR of $w = (1/3, 2/3)$ at 95% on these yearly numbers: $\Sigma w = (0.02, 0.01)$, $\sigma_p = 11.55\%$, so

$$
\text{VaR} = 1.645 \times 11.55\% - 6.67\% = 12.33\%
$$

and each holding's part is $\frac13(1.645 \times 0.02/0.1155 - 10\%) = 6.16\%$ and
$\frac23(1.645 \times 0.01/0.1155 - 5\%) = 6.16\%$: half each. That takes both equal risk contributions
($RC = (0.5, 0.5)$) and equal parts of the mean ($w_i\mu_i = 3.33\%$ each); with unequal means the parts would
differ. A loss of 12.33% of the portfolio in one year of twenty, 6.16% from each.

## How to read it

- **The walked-forward columns are the ones that count.** The table's groups are **In sample**, **Walked forward,
  gross of costs**, **Normal** and **Filtered historical**. In sample every optimized portfolio beats 1/N by
  construction (the tab's **In sample:** note says so).
- **Against 1/N** reads **Beats 1/N** or **Does not beat 1/N** (1/N itself is **The benchmark**). "Does not beat
  1/N" is the usual verdict, and the line above the table says it in words: "Out of sample none of the ... methods
  beat 1/N's Sharpe ratio over this window."
- **Minimum variance, ERC and HRP need no mean** and are the ones most likely to hold up out of sample; the
  optimum and tangency lean on $\hat\mu$ and swing with it.
- **Unstable:** the condition number is above 10,000; try Ledoit-Wolf, a longer window or fewer symbols.
- **The parts of the VaR show concentration:** a holding with 20% of the weight and 50% of the VaR is where the
  risk is (the **Holdings** table: **Part of the VaR**, **Part of the ES** and their filtered historical twins).
- **These are candidates to study, not trades.** No cost, tax or slippage is in this walk forward (the constrained
  walk below it is net of costs: [Constrained portfolios](learn:constrained-portfolios)).

## Evidence

These are estimation methods: the research on them is about how well they estimate risk and weights out of sample,
not about profit.

- **1/N is hard to beat.** DeMiguel, Garlappi and Uppal (2009) ran 14 optimizing models on 7 datasets: none
  consistently beat 1/N out of sample. By their estimate, mean-variance needs about 3,000 months of data for 25
  assets, and about 6,000 for 50, before its edge over 1/N shows through the estimation error.
- **Hierarchical risk parity.** López de Prado (2016) showed in a Monte Carlo study that HRP has a lower out-of-sample
  variance than the critical line algorithm (Markowitz's minimum variance) and is less risky than traditional risk
  parity. It is a simulation, not a record of real portfolios.
- **Shrinkage.** Ledoit and Wolf (2004) derived the $\delta$ that minimises the expected distance of
  $\delta F + (1-\delta)S$ from the true covariance: a method to cut estimation error, with no claim on returns.
- **ERC.** Maillard, Roncalli and Teïletche (2010) showed that the ERC portfolio's volatility lies between that of
  minimum variance and that of 1/N: a property of the weights, not a return record.
- **The mean and the bias.** Jorion (1986) built Bayes-Stein to cut the estimation error of $\hat\mu$; Kan and Zhou
  (2007) derived the in-sample Sharpe bias above. Both are results about estimation.

## Decay

These methods predict no returns, so there is no alpha to decay after publication, and no study measures such a
decay. What decays is the estimate itself:

- **Estimation error.** ChartLab's default window is 252 days, about 12 months. DeMiguel and co-authors' 3,000 months
  for 25 assets is far beyond any window here, so the mean-based weights (the optimum, tangency) cannot be expected to
  beat 1/N reliably out of sample, and the tab shows when they do not.
- **Regime change.** A year's $\hat\Sigma$ averages calm and stress; correlations rise in sell-offs, when
  diversification is wanted most ([correlation](learn:correlation)). Weights fitted in a calm year carry more risk
  than they showed.
- **The walk forward is the test.** Each month's weights are scored only on the month after, so the walked-forward
  columns are the out-of-sample check of every method on this set.

## Limits

- **One history.** The walk forward is one path; a method that beat 1/N on it may not on the next.
- **No constraints.** Short positions and leverage are allowed here (QB2b adds limits:
  [Constrained portfolios](learn:constrained-portfolios)); ERC and HRP are long only.
- **Members are today's.** A group's members are the leading stocks of 2026, so their past looks better than it
  was; see [market breadth](learn:market-breadth#limits).
- **Normal tails are thin.** The normal VaR understates a crash; the filtered historical one knows only the window's
  days.
- **The covariance moves.** See [Decay](learn:portfolio-optimization#decay): the window's estimate is an average of
  regimes.
- **Gross of costs.** This walk pays no commission, spread or tax.

## Where it comes from

- Markowitz, H. (1952), "Portfolio selection", *Journal of Finance*: the frontier.
- Merton, R. C. (1972), "An analytic derivation of the efficient portfolio frontier", *Journal of Financial and
  Quantitative Analysis*: the closed forms.
- Jorion, P. (1986), "Bayes-Stein estimation for portfolio analysis", *Journal of Financial and Quantitative
  Analysis*: Bayes-Stein.
- Michaud, R. (1989), "The Markowitz optimization enigma: is 'optimized' optimal?", *Financial Analysts Journal*: the
  error maximiser.
- Ledoit, O. and Wolf, M. (2004), "Honey, I shrunk the sample covariance matrix", *Journal of Portfolio Management*:
  the shrinkage, checked against the authors' own code.
- Kan, R. and Zhou, G. (2007), "Optimal portfolio choice with parameter uncertainty", *Journal of Financial and
  Quantitative Analysis*: the bias.
- DeMiguel, V., Garlappi, L. and Uppal, R. (2009), "Optimal versus naive diversification: how inefficient is the 1/N
  portfolio strategy?", *Review of Financial Studies* 22(5): 1/N as the benchmark.
- Maillard, S., Roncalli, T. and Teïletche, J. (2010), "The properties of equally weighted risk contribution
  portfolios", *Journal of Portfolio Management*; Spinu, F. (2013), "An algorithm for computing risk parity weights"
  (working paper): ERC.
- López de Prado, M. (2016), "Building diversified portfolios that outperform out of sample", *Journal of Portfolio
  Management*: HRP.
- RiskMetrics (1996), *Technical document*: the EWMA.

Jorion's and Kan and Zhou's formulas were checked against reproductions and a simulation, the papers themselves not
reached (ADR 0143). The research notes are in `docs/QB2_RESEARCH.md`.

ChartLab: `app/analysis/covariance.py`, `app/analysis/optimal.py`, `app/analysis/frontier.py`,
`app/analysis/portfolio_risk.py`, `app/backtest/portfolio.py` (the paper accounts' ERC and HRP), ADR 0143.
