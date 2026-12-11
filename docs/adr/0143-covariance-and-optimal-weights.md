# ADR 0143 — Covariance, the closed-form optimal weights, ERC, HRP and portfolio VaR (QB2a)

- Status: Accepted (2026-12-11). Round QB2a of `docs/QB_PLAN.md` (the research: `docs/QB2_RESEARCH.md`); the user's
  answers are in "Answers (2026-12-11, before QB2a)". Builds on ADR 0094 (the paper accounts' weights and limits),
  0068 (the Sectors view's correlation and survivorship warning), 0142 (Settings › Quant) and the Yang-Zhang
  volatility of `indicators/hv.py`.

## Context
ChartLab split a portfolio's money equally, by fixed weights or by inverse volatility, and had no covariance, no
optimal weights and no portfolio-level risk. Optimal weights are the textbook answer and a known trap: they lean on
$\hat\mu$ and on $\hat\Sigma^{-1}$, which magnify estimation error, and DeMiguel, Garlappi and Uppal (2009) found none
of fourteen optimized portfolios reliably beat 1/N out of sample. The round had to add them without overselling them.

## Decision
- **Covariance (`app.analysis.covariance`).** Simple close-to-close returns of adjusted closes on the days every
  symbol has (a day one lacks is left out for all), weekly (each symbol's last close of the week) when the set's
  calendars differ. Four estimators: the sample (divided by $T$); Ledoit-Wolf toward constant correlation with the
  closed-form $\delta$ (checked line by line against the authors' `covCor.m`, 2014: demeaned data, every moment over
  $T$, $\delta$ clipped to $[0, 1]$; $\delta = 0$ when the sample already has constant correlation, to $10^{-24}$
  relative, so float noise in $\gamma$ does not set $\delta = 1$ for two symbols); EWMA (zero mean, $\lambda$ a
  setting, 0.94); and $D C D$ with $D$ the Yang-Zhang volatility and $C$ the Ledoit-Wolf correlation (a symbol without
  a Yang-Zhang value keeps its close-to-close one). The condition number is reported, with a warning above 10,000.
- **The closed forms (`app.analysis.frontier`).** $A, B, C, D$ from one `np.linalg.solve` on $[\mathbf 1, \mu]$, never
  an explicit inverse; minimum variance, the mean-variance optimum for the risk aversion $\lambda$ (a setting, 3),
  tangency without a risk-free rate (defined only for $B > 0$) and the efficient branch $\sigma^2(m)$. Short positions
  are allowed: constraints are QB2b's. The mean is Jorion's Bayes-Stein (the default) or the sample's, a setting
  (the user's answer: both, with a switch). The in-sample Sharpe ratio is shown beside Kan and Zhou's unbiased
  estimate $((T-N-2)\hat\theta^2 - N)/T$. **Verification:** Jorion's and Kan and Zhou's formulas were checked against
  reproductions (DeMiguel, Garlappi and Uppal's replication code, a textbook, an R package) and a seeded Monte Carlo
  test; the papers' own text could not be reached from the session (the proxy refused), so that check is still owed.
- **ERC and HRP (`backtest/portfolio.py`).** ERC by Newton's method on $\frac12 y^\top\Sigma y - b^\top\ln y$ (Spinu
  2013) with a halving line search that accepts a step within $f$'s own rounding (without it Newton stalled at a
  residual of $3\cdot10^{-9}$), to $\max|y_i(\Sigma y)_i - b_i| < 10^{-12}$; its golden model is cyclical coordinate
  descent. HRP (López de Prado 2016): single linkage on $\sqrt{(1-\rho)/2}$ with ties within $10^{-12}$ broken by
  name, so the weights do not depend on the symbols' order; quasi-diagonal order; recursive bisection by halves with
  inverse-variance cluster weights. Both are new weighting modes of the paper accounts (`Weighting` "erc", "hrp"),
  summing to the whole equity like equal (the user's answer; no target volatility). They read the Ledoit-Wolf
  covariance of the last 252 daily returns of adjusted closes strictly before each entry's day (50 weekly returns
  before its week when the symbols' calendars differ, as the screen does) and give nothing with fewer than 60 (12
  weekly, and never $N + 2$ or fewer) or with a symbol that did not move in the window (fixed constants, not Settings
  › Quant, so a saved account's hash never moves). A Newton step that no halving makes acceptable ends the
  iteration at the last accepted point. Equal, fixed and risk parity are
  untouched: a test pins their numbers from before the round. The new account default stays Equal; the board and
  the watchlist runs keep their own choices.
- **Portfolio VaR and ES (`app.analysis.portfolio_risk`).** Normal ($z\sigma_p - \mu_p$) with marginal and Euler
  component VaR and ES, and filtered historical simulation (each day's returns rescaled from that day's EWMA
  volatility to today's) whose components are each holding's loss on the quantile's scenarios, interpolated as the
  quantile is, so they add up to the VaR exactly.
- **The screen.** `GET /api/sectors/portfolio` (the set as Correlation's, the window, estimator, $\lambda$s, mean and
  level; a note instead of points when the window holds $N + 2$ returns or fewer, or fewer than 20, or a symbol did
  not move in it; a return over a missing or bad price left out as a gap; on the weekly grid, as of the earliest of
  the symbols' last days in the last common week) and a **Portfolio** tab in Sectors (the user's answer): the frontier with 1/N, minimum variance, the
  optimum, tangency, ERC and HRP; a table of each one in sample and **walked forward** (estimated on the window
  before each month, held the month, gross of costs, tangency in cash where undefined) with "Beats 1/N" or "Does not
  beat 1/N" in words and a line naming the winners; each one's weights and component VaR/ES. An in-sample warning
  always, the survivorship warning for a group's members, an instability warning above the condition limit.
  Settings › Quant gains the window, the estimator, EWMA's $\lambda$, the risk aversion and the mean.
- **Tests.** Hand vectors for $N = 2$ (exact fractions) and $N = 3$; scalar-loop golden models for every estimator,
  the closed forms, Bayes-Stein, ERC, HRP and both VaRs at `rtol=1e-9, atol=1e-12`; hypothesis: symmetric PSD
  covariances, weights summing to 1, equal risk contributions, components summing to the VaR and ES, invariance to
  the symbols' order, minimum variance below every other portfolio, $\lambda\to\infty$ giving minimum variance, and no
  lookahead in the accounts' weights; 60 symbols fit in under 50 ms and the screen's request in under 200 ms.
  Numpy only, no `scipy`, `skfolio` or `PyPortfolioOpt` (the user's answer).
- **DT5's correlated-loss haircut** keeps Pearson on returns (the user's answer to the plan's question 6).

## Consequences
- QB2b adds constraints (long-only, caps, $L_1$, $L_2$, turnover) on the same covariance, and QB8 limits its
  ranking by it.
- The walk forward is one history, gross of costs; the screen says so, and calls its outputs candidates.
- A paper account on ERC or HRP buys nothing until its symbols share 60 days of returns.
