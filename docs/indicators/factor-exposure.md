# Factor exposure

How much of a stock's, a strategy's or a paper account's return came from the market and from five well-known
tilts, and whether what is left (alpha) is more than noise.

## What it answers

*"Is this strategy just the market with leverage? Did it win because it held momentum stocks? Is its alpha real?"*

## Formula

Daily simple returns $y_t$ are regressed with an intercept on

| Factor | Series |
|---|---|
| Market | SPY |
| Momentum | MTUM − SPY |
| Quality | QUAL − SPY |
| Value | VLUE − SPY |
| Low volatility | USMV − SPY |
| Size | IWM − SPY |

$$y_t = \alpha + \sum_k \beta_k f_{kt} + e_t$$
by least squares. Each t-statistic uses the **Newey-West** (HAC) standard error, Bartlett weights over
$L = \lfloor 4(T/100)^{2/9}\rfloor$ lags, which allows for autocorrelated and uneven noise:
$$\hat V = (X^\top X)^{-1}\Big(\sum_t e_t^2 x_t x_t^\top + \sum_{l=1}^{L}\big(1-\tfrac{l}{L+1}\big)\sum_t e_t e_{t-l}(x_t x_{t-l}^\top + x_{t-l}x_t^\top)\Big)(X^\top X)^{-1}.$$
A factor's part of the mean return a year is $P\,\beta_k \bar f_k$ ($P$ = 252 for daily returns); alpha's is
$P\,\alpha$. $|t| \ge 2$ reads as significant. At least 60 days are needed.

## Defaults

The stock's window is Settings › Quant's **Factor window** (504 days); a backtest uses its whole equity, a paper
account its whole history (in dollars: the shekel's rate is not a factor).

## Worked example

A strategy with $\beta_{\text{market}} = 1.2$ ($t = 15$), $\beta_{\text{momentum}} = 0.4$ ($t = 3.1$) and
$\alpha$ worth 1% a year ($t = 0.6$): *"This strategy moves 1.20 times the market and tilts toward momentum; its
alpha is not significant."*

## How to read it

- The sentence says the market's beta, every significant tilt, and whether alpha is significant.
- **R²** near 1: the factors explain almost all of it; a low R² leaves room for alpha, or for noise.
- **These are long-only tilts, not the academic factors.** MTUM, QUAL, VLUE, USMV and IWM are long-only ETFs; less
  SPY they measure a tilt, not the long-short Fama-French factors. No risk-free rate is taken off, so alpha holds the
  cash rate.

## Where it comes from

Sharpe (1992) on style analysis; Fama and French (1993, 2015) and Carhart (1997) on the academic factors; Newey and
West (1987, 1994) on the standard errors.

## Limits

- The ETFs start at different years (MTUM, QUAL and VLUE in 2013): an older window has fewer days.
- Out of scope: the Fama-French five factors with momentum, and portfolio optimisation on the factors.
