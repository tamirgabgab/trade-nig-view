# Factor exposure

How much of a stock's, a strategy's or a paper account's return came from the market and from five well-known
tilts, and whether what is left (alpha) is more than noise. It describes the past on paper; it is not investment
advice.

## What it answers

*"Is this strategy just the market with leverage? Did it win because it held momentum stocks? Is its alpha real?"*

## Formula

Daily simple returns $y_t = P_t/P_{t-1} - 1$ (they add across a portfolio) are regressed with an intercept on

| Factor | Series |
|---|---|
| Market | SPY |
| Momentum | MTUM − SPY |
| Quality | QUAL − SPY |
| Value | VLUE − SPY |
| Low volatility | USMV − SPY |
| Size | IWM − SPY |

by least squares, on the $T$ days every series has:

$$
y_t = \alpha + \sum_k \beta_k f_{kt} + e_t, \qquad \hat b = (X^\top X)^{-1} X^\top y, \qquad R^2 = 1 - \frac{\sum_t e_t^2}{\sum_t (y_t - \bar y)^2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $y_t$ | the series' simple return on day $t$ | about −0.05 to 0.05 a day |
| $f_{kt}$ | factor $k$ on day $t$: SPY's return, or a factor ETF's return less SPY's | a day |
| $\alpha$ | the intercept: the mean return the factors leave unexplained | a day; shown a year |
| $\beta_k$ | the loading on factor $k$ | market about 0 to 2; tilts about −1 to 1 |
| $e_t$ | the residual | a day |
| $X$ | the $T \times (K+1)$ matrix of a 1 and the factors | |
| $\hat b$ | the estimates $(\hat\alpha, \hat\beta_1, \ldots, \hat\beta_K)$ | |
| $R^2$ | the share of the return's variance the factors explain | 0 to 1 |

Each t-statistic uses the **Newey-West** (HAC) standard error, Bartlett weights over $L$ lags, which allows for
autocorrelated and uneven noise, with no small-sample scaling:

$$
\hat V = (X^\top X)^{-1}\Big(\sum_t e_t^2 x_t x_t^\top + \sum_{l=1}^{L}\big(1-\tfrac{l}{L+1}\big)\sum_t e_t e_{t-l}(x_t x_{t-l}^\top + x_{t-l}x_t^\top)\Big)(X^\top X)^{-1}, \qquad L = \lfloor 4(T/100)^{2/9}\rfloor, \qquad t_k = \frac{\hat b_k}{\sqrt{\hat V_{kk}}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_t$ | row $t$ of $X$ | |
| $L$ | the Newey-West lag (Newey and West 1994) | 5 at $T = 504$ |
| $l$ | a lag, 1 to $L$ | days |
| $\hat V$ | the estimates' covariance | |
| $t_k$ | estimate $k$'s t-statistic | $\lvert t \rvert \ge 2$ reads as significant |

**Where the return comes from.** With an intercept the mean return splits exactly into the factors' parts and
alpha's; each part a year is:

$$
\bar y = \hat\alpha + \sum_k \hat\beta_k \bar f_k, \qquad \text{part}_k = P\,\hat\beta_k \bar f_k, \qquad \text{part}_\alpha = P\,\hat\alpha
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar y$, $\bar f_k$ | the mean return and factor $k$'s mean over the $T$ days | a day |
| $P$ | the periods a year | 252 for daily returns; about 52 for a weekly backtest |
| $\text{part}_k$ | factor $k$'s part of the mean return a year | a year, as a fraction |

**The sentence**, by rule, in this order: under 60 days, too few to say; a mean return at or below 0, nothing to
explain; the largest positive part with $\lvert t \rvert \ge 2$ at least half of the mean return, "mostly" that
factor; a positive alpha with $\lvert t \rvert \ge 2$, it earns beyond the market and the tilts; any factor with
$\lvert t \rvert \ge 2$, it leans to them but they explain less than half; otherwise no factor is significant.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Factor window (a stock) | 504 days | Settings › Quant › Relationships |
| A backtest | its whole equity curve, in its own periods | Backtest › Calendar tab |
| A paper account | its whole history, in dollars (the shekel's rate is not a factor) | the account's detail |
| Fewest days for a regression | 60 | Settings › Quant › Relationships (DEF13) |
| Significant from | $\lvert t \rvert$ = 2 | Settings › Quant › Relationships (DEF13) |
| Periods a year | 252 | `app.analysis.factors.BARS_A_YEAR` |
| Newey-West lag | $\lfloor 4(T/100)^{2/9}\rfloor$ | `app.analysis.factors.lags_for` |

## Worked example

A strategy over $T = 504$ days: $L = \lfloor 4 \cdot 5.04^{2/9} \rfloor = \lfloor 5.73 \rfloor = 5$ lags. It has
$\hat\beta_{\text{market}} = 1.2$ ($t = 15$), $\hat\beta_{\text{momentum}} = 0.4$ ($t = 3.1$) and $\hat\alpha$ worth
1% a year ($t = 0.6$). SPY averaged 0.04% a day and MTUM beat SPY by 0.01% a day over these days. The parts a year:

- market: $252 \times 1.2 \times 0.0004 = 0.121$, so 12.10%;
- momentum: $252 \times 0.4 \times 0.0001 = 0.0101$, so 1.01%;
- alpha: 1%; the other tilts 0.

The mean return is $12.10 + 1.01 + 1 = 14.11\%$ a year. The market's part is significant and
$12.10 / 14.11 = 85.76\%$ of it, more than half, so the card reads *"This strategy's return is mostly the market:
85.76% of it."* Alpha's $t = 0.6$ is not significant: the 1% a year is within noise.

## How to read it

- The card is **Factor exposure** (in the Relations tab, *"&lt;symbol&gt;'s factor exposure"*), with the sentence on top,
  then the table: **Factor**, **On** (the series), **Beta**, **t (Newey-West)** and **A year** (the part of the mean
  return). Rows with $\lvert t \rvert \ge 2$ are bold.
- The note under the table gives the days, the dates, **R²**, the Newey-West lag and the mean return a year.
- **R²** near 1: the factors explain almost all of it; a low R² leaves room for alpha, or for noise.
- *"Mostly the market"* says the return is mostly beta: a leveraged SPY would have done the same.
- *"Earns beyond the market and the tilts"* is the only line that points to an edge, and only in the past window.
- **These are long-only tilts, not the academic factors.** The card's own note: *"Long-only factor ETFs less SPY
  measure tilts, not the academic long-short factors (Fama-French); no risk-free rate is taken off, so alpha holds
  the cash rate."*

## Evidence

The regression and its standard errors are estimation tools: the evidence behind them is statistical, not a profit.

- Newey and West (1987) gave a covariance estimator that stays positive semi-definite and is consistent under
  heteroskedasticity and autocorrelation; Newey and West (1994) chose its lag from the data, the $\lfloor
  4(T/100)^{2/9}\rfloor$ used here.
- The tilts copy the academic factors only roughly. Fama and French (1993) built their market, size and value factors,
  and Fama and French (2015) added profitability and investment, from long-short portfolios of all US stocks; Carhart
  (1997) added momentum, from Jegadeesh and Titman (1993), who found 3 to 12 month momentum holds significant
  (about 1% a month for 6 months formed, 6 held, US 1965-1989). A long-only ETF holds only the long side of its
  index, after its fees: its excess over SPY is a weaker, noisier version of the factor.
- Low volatility relates to Frazzini and Pedersen (2014): high-beta assets had low alpha in US stocks, 20
  international markets, bonds and futures. Their betting-against-beta portfolio's alpha is about 55 bp a month as
  cited by a later replication (Herculano 2024), and Novy-Marx and Velikov (2018) argue it leans on micro and nano
  caps.

## Decay

- **The loadings drift.** A beta over 504 days is an average; a stock's or a strategy's exposure changes, and
  Newey-West corrects the standard error for autocorrelation, not for a change in the loadings. Compare two windows
  before trusting one.
- **The factor premia decay.** Across 97 published predictors, McLean and Pontiff (2016) found returns 26% lower out
  of sample and 58% lower after publication. A tilt that paid in the papers' samples need not pay in yours.
- **Momentum crashes.** Daniel and Moskowitz (2016) found momentum crashes in panic states, after market falls and in
  high volatility (1932, and March to May 2009). A positive momentum part over a calm window says nothing about such a
  rebound.
- No study cited here measures how long a factor ETF's tilt keeps its loading on the academic factor.

## Limits

- **Tilts, not factors:** MTUM, QUAL, VLUE, USMV and IWM are long-only ETFs; less SPY they measure a tilt, not the
  long-short Fama-French factors. They overlap with each other and with SPY, so their betas can trade off: two
  correlated tilts may each look insignificant.
- **No risk-free rate** is taken off, so alpha holds the cash rate.
- **Different starts:** the ETFs start at different years (MTUM, QUAL and VLUE in 2013): an older window has fewer
  days.
- **In sample:** the betas, the alpha and the parts all come from the same window; a significant alpha is not a
  forecast.
- Out of scope: the Fama-French five factors with momentum, and portfolio optimisation on the factors.

## Where it comes from

- Sharpe, W. F. (1992), *Asset allocation: management style and performance measurement*, Journal of Portfolio
  Management 18(2), on style analysis.
- Fama, E. F. and French, K. R. (1993), *Common risk factors in the returns on stocks and bonds*, Journal of Financial
  Economics 33(1).
- Fama, E. F. and French, K. R. (2015), *A five-factor asset pricing model*, Journal of Financial Economics 116(1).
- Carhart, M. M. (1997), *On persistence in mutual fund performance*, Journal of Finance 52(1).
- Jegadeesh, N. and Titman, S. (1993), *Returns to buying winners and selling losers*, Journal of Finance 48(1).
- Newey, W. K. and West, K. D. (1987), *A simple, positive semi-definite, heteroskedasticity and autocorrelation
  consistent covariance matrix*, Econometrica 55(3).
- Newey, W. K. and West, K. D. (1994), *Automatic lag selection in covariance matrix estimation*, Review of Economic
  Studies 61(4).
- Frazzini, A. and Pedersen, L. H. (2014), *Betting against beta*, Journal of Financial Economics 111(1).
- Novy-Marx, R. and Velikov, M. (2018), *Betting against betting against beta*, working paper.
- McLean, R. D. and Pontiff, J. (2016), *Does academic research destroy stock return predictability?*, Journal of
  Finance 71(1).
- Daniel, K. and Moskowitz, T. J. (2016), *Momentum crashes*, Journal of Financial Economics 122(2).
- ChartLab: `app/analysis/factors.py`, `app/api/relations.py`, ADR 0149. The same tab's matrix and breaks:
  [Relationships](learn:relationships).
