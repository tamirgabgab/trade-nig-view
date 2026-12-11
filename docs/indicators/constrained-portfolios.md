# Constrained portfolios and the ETF lab

The closed forms of [Portfolio optimization](learn:portfolio-optimization) short freely and swing hard with the
estimates. Limits tame them: no shorts and a cap on each weight, a limit on the sum of the weights' sizes, a pull
toward 1/N, a price on trading, or a risk that ignores the normal curve. The Sectors view's **Portfolio** tab walks
each one forward net of costs against 1/N, and its **ETF lab** sets them against an ETF built from the same members.

## What it answers

*"If I could not short and could not put more than a quarter in one name, would the optimum still beat an equal
split once I pay to trade? And would the best mix of a sector's stocks have beaten the sector's own ETF?"*

Usually not by much. Jagannathan and Ma (2003) showed that a long-only limit helps minimum variance because it acts
like shrinking the covariance; DeMiguel and co-authors (2009) found that 1/N is hard to beat once the weights are
chosen without knowing the future. Every result here sits beside 1/N and says in words when it does not beat it.

## Formula

Each method minimises $\tfrac12 w^\top\Sigma w - q^\top w$ (plus its penalty) under $\mathbf 1^\top w = 1$, with
$\Sigma$ and $\mu$ the window's covariance and mean (Settings › Quant's, as in Portfolio optimization) and
$q = \mu/\lambda$; $\lambda = \infty$ ($q = 0$) is minimum variance.

| Method | Problem |
|---|---|
| Long-only, capped | $0 \le w_i \le c$ (the cap $c$ raised to $1/N$) |
| L1 limit | $\lVert w\rVert_1 = \sum_i \lvert w_i\rvert \le \delta$: $\delta = 1$ long-only, $1.6$ a 130/30 book |
| L2 (ridge) | $\Sigma + \eta\bar\sigma^2 I$, $\bar\sigma^2$ the average variance: $\eta = 0$ minimum variance, $\eta\to\infty$ 1/N |
| Turnover cost | capped, plus $\tau\bar\sigma^2\lVert w - p\rVert_1$ from the weights $p$ held |
| Least MAD | $\min \tfrac1T\sum_t \lvert (r_t - \bar r)^\top w\rvert$, long-only under the cap (Konno and Yamazaki 1991) |

**Solved in numpy.** The capped and turnover problems start with projected gradient steps (Duchi and co-authors
2008: the projection on the capped simplex is a search for the budget's multiplier $\nu$, each
$w_i = \mathrm{clip}(z_i + \nu, 0, c)$; with the turnover cost the projection soft-thresholds around $p$ first), then
an active-set finish solves the free weights' linear system exactly and checks the KKT conditions to $10^{-10}$. The
L1 limit is the same finish on the sign of each weight. L2 is the closed form on $\Sigma + \eta\bar\sigma^2 I$. MAD is
a linear programme, solved by iteratively reweighted least squares and a vertex search with a dual certificate.
Each solver is checked against an enumeration of every active set (or vertex) to $10^{-9}$.

**Walked forward net of costs.** From the first full window, every 21 days (4 weeks on the weekly grid) each method's
weights are estimated on the window before; the book trades from the weights it holds $h$ to the new $w$, paying the
backtester's commission $c$ on the value traded, $c\sum_i\lvert w_i - h_i\rvert$ of the equity (the first purchase
is free, as the ETF's is); between estimates each weight drifts with its price,
$h_i \leftarrow h_i(1+r_i)/(1 + h^\top r)$. The daily net returns give the return, volatility and Sharpe ratio a
year, the **turnover** $\sum\lvert w - h\rvert$ a year, the **costs** a year and the average **effective number of
holdings** $1/\sum_i w_i^2$.

**Against an ETF.** The **tracking error** is $\sqrt{252}\,\mathrm{sd}(r_p - r_{\mathrm{ETF}})$; the **active
share** $\tfrac12\sum_i\lvert w_i - s_i\rvert$ against the ETF's style weights $s$ at the same date. The **style
weights** (Sharpe 1992) are the long-only mix closest to the ETF's returns,
$s = \arg\min \mathrm{Var}(r_{\mathrm{ETF}} - Rs)$, $s \ge 0$, $\mathbf 1^\top s = 1$, with
$R^2 = 1 - \mathrm{Var}(r_{\mathrm{ETF}} - Rs)/\mathrm{Var}(r_{\mathrm{ETF}})$. **Reverse optimisation**:
$\pi = \lambda\Sigma s$ are the means under which $s$ is the optimum (Black and Litterman 1992), shown centred on the
window's mean (the budget leaves a constant free).

**Every setting** walks each method on windows of 126, 252 and 504 days and, where it reads one, $\lambda$ of 1, 3,
10 and $\infty$ (the optimum's $\infty$ is the minimum variance, walked once), all from the same day; each is a
trial of the ETF in the registry, keyed by only the settings its method reads, and the **deflated Sharpe**
(Bailey and López de Prado 2014) discounts each Sharpe ratio by the number and spread of the trials so far.

## Defaults

| Setting | Default | Range |
|---|---|---|
| Most in one symbol $c$ | 0.25 of the book | above 0 to 1 (raised to $1/N$) |
| Gross limit (L1) $\delta$ | 1.6 | 1 to 5 |
| L2 penalty $\eta$ | 1 average variance | 0 to 100 |
| Turnover cost $\tau$ | 0.5 average variance | 0 to 100 |
| The agents' capped weighting | a fixed cap of 0.25 | not a setting: a saved account never moves |

The commission is the backtester's (0.05% of each trade's value by default).

## Worked example

Two symbols with variances 1 and 4 and covariance 1.8. With $w = (x, 1 - x)$ the variance falls until $x = 11/7$:
minimum variance is $(1.571, -0.571)$, a short of the second. With an L1 limit of 1.6, $\lvert x\rvert + \lvert 1 -
x\rvert = 2x - 1 \le 1.6$ stops it at $x = 1.3$: $(1.3, -0.3)$. Long-only ($\delta = 1$) stops it at $(1, 0)$.

Two uncorrelated symbols with variances 1 and 4: minimum variance is $(0.8, 0.2)$; a cap of 0.7 gives $(0.7, 0.3)$.
Held at $(0.5, 0.5)$ with a turnover cost $k$, the slope $5x - 4 + 2k$ is zero at $x = (4 - 2k)/5$: $0.7$ for
$k = 0.25$, and from $k = 0.75$ on the book does not trade at all.

## How to read it

- **Against 1/N** and **Against** the ETF are the columns that matter; the in-sample numbers flatter every method.
- A **Deflated** Sharpe near 1 survives the trials so far; under 0.5 the Sharpe ratio is what the best of that many
  tries would show by luck.
- **Holdings** near 1 means one name carries the book; the cap and the L2 penalty raise it.
- High **Turnover** with **Costs** close to the gain over 1/N: the edge is paid away.
- A low **R²**: today's members explain little of the ETF, so beating it says little.

## Where it comes from

Jagannathan and Ma (2003), *Risk reduction in large portfolios*; DeMiguel, Garlappi, Nogales and Uppal (2009), *A
generalized approach to portfolio optimization*; Duchi, Shalev-Shwartz, Singer and Chandra (2008), *Efficient
projections onto the ℓ1-ball*; Konno and Yamazaki (1991), *Mean-absolute deviation portfolio optimization*; Sharpe
(1992), *Asset allocation: management style and performance measurement*; Black and Litterman (1992); Cremers and
Petajisto (2009), *How active is your fund manager?*; Bailey and López de Prado (2014), *The deflated Sharpe ratio*.

## Limits

- **Survivorship:** the members are today's, chosen in 2026; the ETF held whatever its index held at the time. Every
  result says so.
- **A part of the index:** the universe holds a few of each ETF's members; the style analysis's R² says how much.
- **One history:** each walk is one path; the deflated Sharpe corrects for the number of tries, not for the period.
- **Paper only:** candidates to study, not a recommendation to buy.
