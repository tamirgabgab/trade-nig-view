# Constrained portfolios and the ETF lab

The closed forms of [Portfolio optimization](learn:portfolio-optimization) short freely and swing hard with the
estimates. Limits tame them: no shorts and a cap on each weight, a limit on the sum of the weights' sizes, a pull
toward 1/N, a price on trading, or a risk that ignores the normal curve. The Sectors view's **Portfolio** tab walks
each one forward net of costs against 1/N, and its **ETF lab** sets them against an ETF built from the same members.
Paper only: every result is a candidate to study, not investment advice and not a recommendation to buy.

## What it answers

*"If I could not short and could not put more than a quarter in one name, would the optimum still beat an equal
split once I pay to trade? And would the best mix of a sector's stocks have beaten the sector's own ETF?"*

Usually not by much (see [Evidence](learn:constrained-portfolios#evidence)). Every result here sits beside 1/N and
says in words when it does not beat it.

## Formula

### The problems

Each method minimises a quadratic over the budget, plus its penalty or under its limit:

$$
\min_w\ \tfrac12 w^\top\Sigma w - q^\top w \quad \text{s.t.}\ \mathbf 1^\top w = 1, \qquad q = \frac{\mu}{\lambda}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $w$ | the weights | sum to 1 |
| $\Sigma$ | the window's covariance (Settings › Quant's estimator, as in Portfolio optimization) | a day (a week) |
| $\mu$ | the window's mean (Bayes-Stein or sample) | a day (a week) |
| $\lambda$ | the risk aversion; $\lambda = \infty$ ($q = 0$) is minimum variance | 3 by default; no unit |
| $q$ | the linear term | a day (a week) |

| Method | Problem |
|---|---|
| Long-only, capped | $0 \le w_i \le c$ (the cap $c$ raised to $1/N$) |
| L1 limit | $\lVert w\rVert_1 = \sum_i \lvert w_i\rvert \le \delta$: $\delta = 1$ long-only, $1.6$ a 130/30 book |
| L2 (ridge) | $\Sigma + \eta\bar\sigma^2 I$, $\bar\sigma^2$ the average variance: $\eta = 0$ the mean-variance optimum at the risk aversion (minimum variance at $\lambda = \infty$), $\eta\to\infty$ 1/N |
| Turnover cost | capped, plus $\tau\bar\sigma^2\lVert w - p\rVert_1$ from the weights $p$ held |
| Least MAD | $\min \tfrac1T\sum_t \lvert (r_t - \bar r)^\top w\rvert$, long-only under the cap (Konno and Yamazaki 1991) |

### Solved in numpy

The capped and turnover problems start with projected gradient steps (Duchi and co-authors 2008: the projection on
the capped simplex is a search for the budget's multiplier $\nu$, each $w_i = \mathrm{clip}(z_i + \nu, 0, c)$; with
the turnover cost the projection soft-thresholds around $p$ first), then an active-set finish solves the free
weights' linear system exactly and checks the KKT conditions to $10^{-10}$. The L1 limit is the same finish on the
sign of each weight. L2 is the closed form on $\Sigma + \eta\bar\sigma^2 I$. MAD is a linear programme, solved by
iteratively reweighted least squares and a vertex search with a dual certificate. Each solver is checked against an
enumeration of every active set (or vertex) to $10^{-9}$.

### Walked forward net of costs

From the first full window, every 21 days (4 weeks on the weekly grid) each method's weights are estimated on the
window before; the book trades from the weights it holds $h$ to the new $w$, paying a side's cost $c$ (Settings ›
Backtests' commission plus its slippage) on the value traded (the first purchase is free, as the ETF's is); each
day the short legs pay the borrow $b$ a year; between estimates each weight drifts with its price:

$$
\text{cost} = c\sum_i\lvert w_i - h_i\rvert, \qquad \text{borrow}_t = \frac{b}{P}\sum_i\max(-h_{i,t}, 0),
\qquad h_i \leftarrow \frac{h_i(1+r_i)}{1 + h^\top r}, \qquad \text{holdings} = \frac{1}{\sum_i w_i^2}
$$

A book whose value reaches zero (a short leg that more than doubles a levered book) is **ruined**: that day's
return is −100% and it stays flat, with no further trades.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c$ | Settings › Backtests' commission plus slippage | 0.05% of the value traded by default |
| $b$ | the short legs' borrow | 1% a year |
| $P$ | periods a year | 252 days (52 weeks) |
| $h$ | the weights held, drifted with the prices | sum to 1 |
| $r_i$ | symbol $i$'s return over the period | a day (a week) |
| holdings | the effective number of holdings | 1 (one name) to $N$ (equal) |

The daily net returns give the return, volatility and Sharpe ratio a year, the **turnover** $\sum\lvert w - h\rvert$ a
year, the **costs** a year and the average effective number of holdings.

### Against an ETF

The **style weights** (Sharpe 1992) are the long-only mix of the members closest to the ETF's returns; the
**tracking error**, the **active share** (Cremers and Petajisto 2009) and **reverse optimisation** (Black and
Litterman 1992) follow:

$$
s = \arg\min_{s \ge 0,\ \mathbf 1^\top s = 1} \mathrm{Var}(r_{\mathrm{ETF}} - Rs), \qquad
R^2 = 1 - \frac{\mathrm{Var}(r_{\mathrm{ETF}} - Rs)}{\mathrm{Var}(r_{\mathrm{ETF}})}
$$

$$
\mathrm{TE} = \sqrt{252}\,\mathrm{sd}(r_p - r_{\mathrm{ETF}}), \qquad
\mathrm{AS} = \tfrac12\sum_i\lvert w_i - s_i\rvert, \qquad
\pi = \lambda\Sigma s
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $s$ | the ETF's style weights over the window, at the same date | sum to 1, each $\ge 0$ |
| $R$ | the members' returns over the window | a day |
| $R^2$ | how much of the ETF the members explain | below 1; below 0 they explain less than their average would |
| $\mathrm{TE}$ | the tracking error | a year |
| $\mathrm{AS}$ | the active share against $s$ | 0 (the same) to 1 (nothing shared) |
| $\pi$ | the implied returns: the means under which $s$ is the optimum | shown a year, centred on the window's mean |

The implied returns are centred on the window's mean because the budget leaves a constant free. The ETF's holdings
are not read: the style weights stand in for them.

### Every setting

Each method is walked on windows of 126, 252 and 504 days and, where it reads one, $\lambda$ of 1, 3, 10 and
$\infty$ (the optimum's $\infty$ is the minimum variance, walked once), all from the same day. Each is a trial of the
ETF in the registry, keyed by only the settings its method reads, and the **deflated Sharpe** (Bailey and López de
Prado 2014) discounts each Sharpe ratio by the number of the trials so far and the variance of their Sharpe ratios
over the same days (the last three years). The methods' table reads that variance from the last run of Every setting
with the same settings, and shows no deflated Sharpe until there is one. The family of settings is also
tested against 1/N at once: [Tests on a family](learn:multiple-testing).

## Defaults

| Setting | Default | Range | Where |
|---|---|---|---|
| Most in one symbol $c$ | 0.25 of the book | above 0 to 1 (raised to $1/N$) | Settings › Quant › Constraints |
| Gross limit (L1) $\delta$ | 1.6 | 1 to 5 | same |
| L2 penalty $\eta$ | 1 average variance | 0 to 100 | same |
| Turnover cost $\tau$ | 0.5 average variance | 0 to 100 | same |
| Commission and slippage | 0.05% and 0 bps of each trade's value | | Settings › Backtests |
| Borrow on the short legs | 1% a year | fixed | |
| Re-estimate | every 21 days (4 weeks) | fixed | |
| Every setting's grid | windows 126, 252, 504 days; $\lambda$ 1, 3, 10, $\infty$ | fixed | |
| The agents' capped weighting | a fixed cap of 0.25 | not a setting: a saved account never moves | |

The window, the estimator, the mean and $\lambda$ are Portfolio optimization's
([Defaults](learn:portfolio-optimization#defaults)).

## Worked example

Two symbols with variances 1 and 4 and covariance 1.8. With $w = (x, 1 - x)$ the variance
$x^2 + 4(1-x)^2 + 3.6x(1-x)$ has the slope $2.8x - 4.4$, zero at $x = 11/7$: minimum variance is $(1.57, -0.57)$,
a short of the second. With an L1 limit of 1.6, $\lvert x\rvert + \lvert 1 - x\rvert = 2x - 1 \le 1.6$ stops it at
$x = 1.3$: $(1.3, -0.3)$. Long-only ($\delta = 1$) stops it at $(1, 0)$.

Two uncorrelated symbols with variances 1 and 4: minimum variance is $(0.8, 0.2)$; a cap of 0.7 gives $(0.7, 0.3)$
(the default cap of 0.25 would be raised to $1/N = 0.5$ here, which forces 1/N). Held at $(0.5, 0.5)$ with a turnover
cost $k = \tau\bar\sigma^2$ (here $\bar\sigma^2 = 2.5$), the slope of $\tfrac12 w^\top\Sigma w + k\lVert w - p\rVert_1$
in $x$ is $5x - 4 + 2k$, zero at $x = (4 - 2k)/5$: $0.7$ for $k = 0.25$ ($\tau = 0.1$), and from $k = 0.75$
($\tau = 0.3$) on the book does not trade at all.

## How to read it

- **Against 1/N** and **Against** the ETF are the columns that matter: **Beats 1/N** or **Does not beat 1/N**, and
  the same with the ETF's name. 1/N (or the ETF) itself is **The benchmark**. The in-sample numbers flatter every
  method.
- A **Deflated** Sharpe near 1 survives the trials so far; under 0.5 the Sharpe ratio is what the best of that many
  tries would show by luck.
- **Holdings** near 1 means one name carries the book; the cap and the L2 penalty raise it.
- High **Turnover/yr** with **Costs/yr** close to the gain over 1/N: the edge is paid away.
- **Tracking error** and **Active share** say how far a method strays from the ETF's style weights.
- A low **R²** under **Style analysis and implied returns**: today's members explain little of the ETF, so beating
  it says little. **Implied return/yr** beside **Window's mean/yr** shows what the ETF's weights would need to be
  optimal.
- **Family vs 1/N** under **Every setting** is the family test of all the settings at once
  ([Tests on a family](learn:multiple-testing)).

## Evidence

These are estimation methods: the research is about the error in the weights out of sample, not about profit.

- **1/N is hard to beat.** DeMiguel, Garlappi and Uppal (2009) ran 14 optimizing models on 7 datasets: none
  consistently beat 1/N out of sample. By their estimate mean-variance needs about 3,000 months of data for 25
  assets, and about 6,000 for 50.
- **A long-only limit acts like shrinkage.** Jagannathan and Ma (2003) showed that imposing no-shorts on minimum
  variance has the same effect as shrinking the covariance, which is why the limit can help even when it is
  "wrong". DeMiguel, Garlappi, Nogales and Uppal (2009) put the L1 and L2 norm limits in the same frame.
- **Constrained minimum variance against HRP.** López de Prado (2016) compared HRP with the critical line algorithm,
  the classic solver for long-only minimum variance, in a Monte Carlo study: HRP had the lower out-of-sample variance.
  A simulation, not a record of real portfolios.
- **MAD.** Konno and Yamazaki (1991) proposed the mean absolute deviation as a risk that a linear programme can
  minimise without a covariance matrix. For normal returns it is a fixed multiple of the standard deviation, so it
  picks the same portfolios; it can differ when returns are not normal.
- **Style analysis.** Sharpe (1992) introduced it to read a fund's effective mix from its returns alone. It is a
  measurement tool; the paper makes no claim of profit from it.
- **Reverse optimisation.** Black and Litterman (1992) used the implied returns of the market's weights as a neutral
  starting point in place of the noisy historical means. It too is about estimation.

## Decay

These methods predict no returns, so there is no alpha to decay after publication, and no study measures such a
decay. What decays is the estimate:

- **Estimation error.** The window is 252 days by default (126 to 504 in Every setting), far below the thousands of months DeMiguel and
  co-authors estimate mean-variance needs. Limits narrow the error; they do not remove it.
- **Regime change.** The covariance and the means of a calm window do not hold in a sell-off. The turnover cost and
  the cap keep the weights steadier from month to month, which also means they adapt more slowly.
- **The walk is the test.** Each month's weights are scored only on the month after, net of costs; the deflated Sharpe
  discounts the best of the settings for the number of tries.

## Limits

- **Survivorship:** the members are today's, chosen in 2026; the ETF held whatever its index held at the time. Every
  result says so. A study that keeps only the survivors overstates their past (Brown, Goetzmann, Ibbotson and Ross
  1992; Elton, Gruber and Blake 1996, for funds).
- **A part of the index:** the universe holds a few of each ETF's members; the style analysis's R² says how much.
- **One history:** each walk is one path; the deflated Sharpe corrects for the number of tries, not for the period.
- **Costs:** the commission, the slippage and a flat borrow are charged; no measured spread, hard-to-borrow fee or
  tax.
- **Paper only:** candidates to study, not a recommendation to buy.

## Where it comes from

- Jagannathan, R. and Ma, T. (2003), "Risk reduction in large portfolios: why imposing the wrong constraints helps",
  *Journal of Finance*.
- DeMiguel, V., Garlappi, L. and Uppal, R. (2009), "Optimal versus naive diversification: how inefficient is the 1/N
  portfolio strategy?", *Review of Financial Studies* 22(5).
- DeMiguel, V., Garlappi, L., Nogales, F. J. and Uppal, R. (2009), "A generalized approach to portfolio optimization:
  improving performance by constraining portfolio norms", *Management Science*.
- Duchi, J., Shalev-Shwartz, S., Singer, Y. and Chandra, T. (2008), "Efficient projections onto the ℓ1-ball for
  learning in high dimensions", *ICML*.
- Konno, H. and Yamazaki, H. (1991), "Mean-absolute deviation portfolio optimization model and its applications to
  Tokyo stock market", *Management Science*.
- Sharpe, W. F. (1992), "Asset allocation: management style and performance measurement", *Journal of Portfolio
  Management*.
- Black, F. and Litterman, R. (1992), "Global portfolio optimization", *Financial Analysts Journal*.
- Cremers, M. and Petajisto, A. (2009), "How active is your fund manager? A new measure that predicts performance",
  *Review of Financial Studies*.
- Bailey, D. H. and López de Prado, M. (2014), "The deflated Sharpe ratio", *Journal of Portfolio Management*.
- López de Prado, M. (2016), "Building diversified portfolios that outperform out of sample", *Journal of Portfolio
  Management*.
- Brown, S. J., Goetzmann, W., Ibbotson, R. G. and Ross, S. A. (1992), "Survivorship bias in performance studies",
  *Review of Financial Studies*; Elton, E. J., Gruber, M. J. and Blake, C. R. (1996), "Survivorship bias and mutual
  fund performance", *Review of Financial Studies*.

The research notes are in `docs/QB2_RESEARCH.md` §3 and §4.

ChartLab: `app/analysis/constrained.py`, `app/analysis/etf_lab.py`, `app/api/etf_lab.py` (the grid of every
setting), `app/backtest/portfolio.py` (the agents' capped weighting), ADR 0145.
