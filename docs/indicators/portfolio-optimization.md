# Portfolio optimization

How to split money over a set of symbols: equally (1/N), for the least variance, for the best trade of mean against
variance, for the highest Sharpe ratio, for equal risk from each, or by clusters of correlation. The Sectors view's
**Portfolio** tab draws the in-sample frontier with all six and, more importantly, walks each one forward against
1/N.

## What it answers

*"Would a cleverer split of the sector ETFs have done better than an equal one, once it had to be chosen without
knowing the future? How much of a day's bad loss comes from each holding?"*

Usually the honest answer is "not by much, and often not at all": DeMiguel, Garlappi and Uppal (2009) found that none
of fourteen optimized portfolios reliably beat 1/N out of sample. The tab is built to show that, not to hide it.

## Formula

### Returns and the covariance

Close-to-close simple returns of adjusted closes, $r_{t,i} = P_{t,i}/P_{t-1,i} - 1$, on the days every symbol has
(a day one symbol lacks is left out for all; a set that mixes Tel Aviv and New York uses weekly returns, each
symbol's last close of the week). Over the last $T$ returns (Settings › Quant's window, 252 by default):

| Estimator | $\hat\Sigma$ |
|---|---|
| Sample | $\frac1T \sum_t (r_t - \bar r)(r_t - \bar r)^\top$ |
| Ledoit-Wolf (default) | $\delta F + (1-\delta) S$: the sample $S$ pulled toward $F$, every pair at the average correlation $\bar\rho$ ($F_{ij} = \bar\rho\sqrt{s_{ii}s_{jj}}$), by the $\delta \in [0,1]$ that minimises the expected error (Ledoit and Wolf 2004, their closed form) |
| EWMA | $\Sigma_t = \lambda\Sigma_{t-1} + (1-\lambda) r_t r_t^\top$, zero mean, $\lambda$ 0.94 by default (RiskMetrics) |
| Yang-Zhang × shrunk correlation | $D C D$: $D$ each symbol's Yang-Zhang volatility (opens, highs, lows and closes), $C$ the Ledoit-Wolf correlation |

The **condition number** $\kappa = \lambda_{max}/\lambda_{min}$ of $\hat\Sigma$ says how much an error in the returns
is magnified in $\hat\Sigma^{-1}$; above 10,000 the tab warns that the optimal weights are unstable.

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

$\hat\mu$ is the weakest input: a year's mean has a standard error of $\sigma/\sqrt{\text{years}}$, and $\Sigma^{-1}$
bets most on its largest errors. **Bayes-Stein** (Jorion 1986, the default) pulls each mean toward the minimum
variance portfolio's mean $\mu_0$:

$$
\hat\mu_{BS} = (1-\phi)\hat\mu + \phi\mu_0\mathbf 1, \qquad \phi = \frac{N+2}{(N+2) + Tq}
$$

with $q$ the distance of $\hat\mu$ from $\mu_0$ in $S^{-1}$, $S = X^\top X/(T-N-2)$. Settings › Quant can use the
sample mean instead.

### Equal risk contribution and hierarchical risk parity

$RC_i = w_i(\Sigma w)_i / w^\top\Sigma w$ is holding $i$'s share of the variance. **ERC** solves $RC_i = 1/N$ for
every $i$ with $w > 0$ (Newton's method on $\frac12 y^\top\Sigma y - \frac1N\sum\ln y_i$, Spinu 2013). **HRP**
(López de Prado 2016) clusters the symbols by the distance $\sqrt{(1-\rho)/2}$ (single linkage), orders them so
similar ones sit together, and splits the money top-down between each cluster's halves in inverse proportion to
their variances. Neither needs $\mu$ or $\Sigma^{-1}$.

### The VaR and each holding's part

At the level $\alpha$ (95% by default), a day's (a week's) loss of the portfolio $w$:

$$
\text{VaR} = z_\alpha\sqrt{w^\top\Sigma w} - w^\top\mu, \qquad
\text{CVaR}_i = w_i\Big(z_\alpha\frac{(\Sigma w)_i}{\sqrt{w^\top\Sigma w}} - \mu_i\Big), \qquad
\sum_i \text{CVaR}_i = \text{VaR}
$$

(Euler's theorem, since the VaR scales with $w$). The **filtered historical** VaR replays each past day's returns
rescaled from that day's EWMA volatility to today's, and takes the loss at the quantile; each holding's part is its
loss on that scenario (interpolated the same way), so the parts add up to the VaR there too. The ES is the mean loss
beyond the VaR.

### The bias of the in-sample Sharpe ratio

Fitted and scored on the same $T$ returns, the best Sharpe ratio is biased up: $E[\hat\theta^2] = (T\theta^2 +
N)/(T-N-2)$, about $N/T$ too high (Kan and Zhou 2007), and $\hat\theta^2_u = ((T-N-2)\hat\theta^2 - N)/T$ is its
unbiased estimate. The tab shows both; when the unbiased one is below zero, nothing is left.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Covariance | Ledoit-Wolf | Settings › Quant |
| Covariance window | 252 days (52 weeks for a mixed set) | Settings › Quant |
| EWMA decay $\lambda$ | 0.94 | Settings › Quant |
| Risk aversion $\lambda$ | 3 | Settings › Quant |
| Expected return | Bayes-Stein | Settings › Quant |
| VaR level | 95% (99% on choice) | the tab |
| Walk forward | estimate on the last window, hold a month (21 days, 4 weeks), again | fixed |

## Worked example

Two symbols, $\sigma_1 = 20\%$, $\sigma_2 = 10\%$, $\rho = 0.5$, $\mu = (10\%, 5\%)$:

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

## How to read it

- **The walked-forward columns are the ones that count.** In sample every optimized portfolio beats 1/N by
  construction. "Does not beat 1/N" is the usual verdict, and the tab says it plainly.
- **Minimum variance, ERC and HRP need no mean** and are the ones most likely to hold up out of sample; the
  optimum and tangency lean on $\hat\mu$ and swing with it.
- **The parts of the VaR show concentration:** a holding with 20% of the weight and 50% of the VaR is where the
  risk is.
- **These are candidates to study, not trades.** No cost, tax or slippage is in the walk forward.

## Where it comes from

Markowitz (1952) for the frontier; Merton (1972) for the closed forms; Jorion (1986) for Bayes-Stein; Ledoit and
Wolf (2004) for the shrinkage, checked against the authors' own code; Kan and Zhou (2007) for the bias; Maillard,
Roncalli and Teïletche (2010) and Spinu (2013) for ERC; López de Prado (2016) for HRP; DeMiguel, Garlappi and Uppal
(2009) for 1/N as the benchmark. Jorion's and Kan and Zhou's formulas were checked against reproductions and a
simulation, the papers themselves not reached (ADR 0143).

## Limits

- **One history.** The walk forward is one path; a method that beat 1/N on it may not on the next.
- **No constraints.** Short positions and leverage are allowed (QB2b adds limits); ERC and HRP are long only.
- **Members are today's.** A group's members are the leading stocks of 2026, so their past looks better than it
  was; see [market breadth](learn:market-breadth#limits).
- **Normal tails are thin.** The normal VaR understates a crash; the filtered historical one knows only the window's
  days.
- **The covariance moves.** A year's $\hat\Sigma$ averages calm and stress; correlations rise in sell-offs, when
  diversification is wanted most ([correlation](learn:correlation)).
