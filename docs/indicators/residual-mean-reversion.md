# Residual mean reversion: the s-score (`residual_mr`)

Strip a stock's daily move of what the market and its sector explain. What is left is the stock's own move: news,
flows, a large order. Does that leftover drift back, and how far is it from where it usually sits? The
**s-score** answers this in standard deviations. A large negative value says the stock fell more than SPY and its
sector ETF explain, by more than it usually strays. It is a candidate for a rebound against them. This is Avellaneda
and Lee's statistical arbitrage signal (2010).

It is a research tool, not investment advice. The signal is old and widely known, and its record after costs since
the paper is modest: expect a net Sharpe well under 1. Its value is a candidate with an honest track record, not a
promise.

## What it measures
Each bar, over the last $w$ daily returns (default 60):
1. **The betas.** The stock's log return is regressed on SPY's and on its sector ETF's. The ETF's return is first
   cleaned of the market's part, so the two betas are stable when SPY and the ETF move together:
   - $\beta_m$: the stock's whole market beta (the sector's market part included).
   - $\beta_s$: its beta to the sector beyond the market.
2. **The residual.** The part of each day's return the two do not explain, $\varepsilon$. Its running sum $X$ is the
   stock's price relative to where SPY and the sector put it.
3. **Mean reversion.** $X$ is fitted as an AR(1), $X_{j+1} = a + b X_j + \zeta$: the discrete
   [Ornstein-Uhlenbeck](glossary:mean-reversion) process. When $0 < b < 1$ it pulls back to its mean $m$ with a
   half-life of $-\ln 2 / \ln b$ bars.
4. **The s-score.** How far $X$ is from $m$, in the standard deviations it has in equilibrium.

## Formula
In the window, with every return less its window mean ($\tilde y$, $\tilde m$, $\tilde s$):

$$
s_\perp = \tilde s - \gamma \tilde m, \quad \gamma = \frac{\sum \tilde s \tilde m}{\sum \tilde m^2}, \qquad
\beta_m = \frac{\sum \tilde y \tilde m}{\sum \tilde m^2}, \qquad
\beta_s = \frac{\sum \tilde y s_\perp}{\sum s_\perp^2}
$$

$$
\varepsilon_k = \tilde y_k - \beta_m \tilde m_k - \beta_s s_{\perp,k}, \qquad X_j = \sum_{k \le j} \varepsilon_k
$$

$$
X_{j+1} = a + b X_j + \zeta, \qquad m = \frac{a}{1-b}, \qquad
\sigma_{eq} = \sqrt{\frac{\operatorname{Var}(\zeta)}{1-b^2}}, \qquad
\textcolor{#2962FF}{s} = \frac{X_w - m}{\sigma_{eq}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $w$ | the window | bars, 20–500 (default 60) |
| $\beta_m$, $\beta_s$ | market beta, sector beta beyond the market | about 0.5–1.5; about −1 to 1 |
| $b$ | the AR(1) slope of the cumulative residual | under 1 to mean-revert |
| $\tau_{1/2} = -\ln 2 / \ln b$ | the half-life | bars; the line exists only for 2–30 (a setting) |
| $\kappa = -\ln b \cdot 252$ | the speed of mean reversion a year | the Residuals tab shows it |
| $s$ | the s-score | about −3 to 3 |

The sector's return is orthogonalised against the market's. The residual is the same as a plain regression on both
returns: the two span the same columns. Only the betas become stable and readable.

## How to read it
- **The line exists only where the residual mean-reverts fast enough** (half-life 2 to 30 bars). A gap means it
  does not, or its benchmarks' bars are missing. No signal then.
- **The classic rule** (the dashed levels): buy under −1.25, out over −0.5; sell short over 1.25, out under 0.5.
- **Only US stocks.** The ETF is the stock's GICS sector ETF (Settings: `Sector ETF` = by the stock's sector), or one
  you choose. On anything else the line is empty.
- **The Sectors view's Residuals tab** shows every stock's betas, R², residual volatility, s-score and half-life side
  by side.

## Where ChartLab uses it
- **The Residual mean reversion family** in the leaderboard (Position profile): the entry and exit levels are walked
  forward, and every grid point counts as a trial. Its short side is for backtests only, with the borrow cost; a
  paper account takes the long side only.
- **DT11's odds:** the sixth source, kept only if it improves the out-of-sample Brier score.

## Pitfalls
- **Survivorship.** The universe holds today's stocks: the ones that fell and never came back are missing.
- **One window, many assumptions.** The betas move; the regression assumes they did not inside the window.
- **Costs.** A reversion of half a standard deviation is a small move: commissions, the spread and the borrow eat
  much of it.

## Sources
- M. Avellaneda and J.-H. Lee, *Statistical arbitrage in the US equities market*, Quantitative Finance 10(7), 2010.
- ChartLab: `app/analysis/beta.py`, ADR 0142, `docs/QB_PLAN.md` (QB1).
