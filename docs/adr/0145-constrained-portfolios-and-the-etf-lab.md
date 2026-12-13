# ADR 0145 — Constrained portfolios solved in numpy, walked net of costs, and the ETF lab (QB2b)

- Status: Accepted (2026-12-11). Round QB2b of `docs/QB_PLAN.md` (the research: `docs/QB2_RESEARCH.md` §3–6); the
  user's answers are in "Answers (2026-12-11, before QB2b)". Builds on ADR 0143 (the covariance, the closed forms,
  the Portfolio tab and the agents' ERC and HRP), 0036's backtester costs, the trials registry of B4 and the
  Planner's background jobs (ADR 0102). ADR 0144 was taken by DT17 in a parallel session.

## Context
QB2a's closed forms short freely and swing with the estimates, and its walk forward was gross of costs. The plan
asked for the constraints a real book has (long-only and a cap, an $L_1$ limit, an $L_2$ pull toward 1/N, a turnover
cost), a risk that is not the variance (MAD), and an honest question: would the best mix of an ETF's members have
beaten the ETF, once it had to be chosen in advance and paid for? Smart App Control rules out `scipy` and solver
binaries, so every solver is numpy.

## Decision
- **Solvers (`app.analysis.constrained`).** Each minimises $\tfrac12 w^\top Q w - q^\top w$ (plus a penalty) under
  $\mathbf 1^\top w = 1$, $q = \mu/\lambda$ ($0$ for minimum variance).
  - *Capped and turnover:* the exact prox of the box and the budget (and of $\kappa\lVert w - p\rVert_1$) is a
    breakpoint search on the budget's multiplier $\nu$, $w_i(\nu) = \mathrm{clip}(p_i + \mathrm{soft}(z_i + \nu -
    p_i, t\kappa), 0, c)$ (Duchi and co-authors 2008 without the cost). Projected gradient (FISTA with
    O'Donoghue-Candès restarts) gives the start; a **primal active-set method** (Nocedal and Wright 16.3) finishes
    exactly, the free weights' KKT system solved by `solve`, and the KKT residual is checked to $10^{-10}$
    (`kkt_box`). **Deviation from the plan:** projected gradient alone took thousands of steps at these covariances'
    condition numbers; it stays the start, the prox and the fallback.
  - *$L_1$ limit:* $\delta \le 1$ is the capped problem; an unconstrained optimum inside the ball is kept; otherwise an
    active set on the weights' signs on $\lVert w\rVert_1 = \delta$ from a feasible start, with a lifted
    ($w = u - v$ on two scaled simplices) FISTA fallback; residual `kkt_l1`.
  - *$L_2$:* the closed form on $\Sigma + \eta\bar\sigma^2 I$ ($\bar\sigma^2$ the average variance, so $\eta$ has no
    unit): $\eta = 0$ the mean-variance optimum at the risk aversion (minimum variance at $\lambda = \infty$),
    $\eta\to\infty$ 1/N (corrected in QB9's review).
  - *MAD (Konno and Yamazaki 1991):* a linear programme; iteratively reweighted least squares (a floor of $10^{-6}$)
    with a vertex search every 5 steps (simplex pivots with Bland's rule, accepted on a dual certificate
    $\lvert\beta\rvert \le 1$, $\lambda \ge 0$).
  - The cap is raised to $1/N$ when below it. **Golden models** enumerate every active set (every vertex for MAD) in
    plain loops; the solvers match them to `rtol=1e-9, atol=1e-12` on covariances where the limits bind.
- **The walk net of costs (`app.analysis.etf_lab.walk`).** From the first full window, every 21 days (4 weeks
  weekly) each method is estimated on the window before; the book trades from the drifted weights $h$ to $w$, paying
  the backtester's commission (`engine.Settings().cost`) on $\sum\lvert w - h\rvert$; the first purchase is free, as
  the ETF's; between estimates $h_i \leftarrow h_i(1 + r_i)/(1 + h^\top r)$. It reports the return, volatility,
  Sharpe ratio, turnover and costs a year, the average effective holdings $1/\sum w^2$, and against an ETF the
  tracking error and the active share against the ETF's style weights at the same date. QB2a's own walk stays gross
  and unchanged.
- **Style analysis and reverse optimisation.** Sharpe's (1992) long-only weights are the capped problem with
  $Q = \mathrm{Cov}(R)$, $q = \mathrm{Cov}(R, r_{\mathrm{ETF}})$, with $R^2$ (below 0 when the sum-to-one mix fits
  worse than the mean); $\pi = \lambda\Sigma s$ shown centred on the window's mean. The ETFs' holdings are not read
  (the user's answer to question 10: no new host).
- **The screen.** Settings › Quant gains the cap (0.25), the $L_1$ limit (1.6), $\eta$ (1) and $\tau$ (0.5).
  `/sectors/portfolio` adds the constrained portfolios (in sample, and walked net of costs except MAD, the slowest:
  it walks in the grid). `GET /sectors/etf-lab` (the user's four sets: SPY against the sector ETFs, each sector ETF
  against its stocks, QQQ against its members in the universe — a code constant, checked by hand — and TA35 against
  the Tel Aviv shares; a set shows when its ETF and two members are here) walks each method under the current
  settings over the last three years after its window (`SCREEN_WALK`, so the request stays inside its budget) with
  the ETF over the same days, the style weights, the implied returns, the deflated Sharpe over the
  trials so far and the last kept grid. A new **ETF lab** tab in Sectors shows it with "Beats/Does not beat 1/N" and
  the ETF in words, the survivorship and paper-only warnings always, and "candidates".
- **Every setting.** `POST /sectors/etf-lab/grid/job` runs each method on windows 126/252/504 and $\lambda$ 1/3/10/∞
  (67 walks: the optimum's ∞ is the minimum variance, walked once) over ten years from the same day, each window
  with its own Yang-Zhang volatility (the hybrid estimator's $D$), in a **worker process** (`ProcessPoolExecutor`, one worker, `spawn`, so a pure-Python
  loop never holds the API's threads), inside a Planner job with progress and Cancel. Each walk is a trial of the
  ETF in the registry (`etf-lab`, keyed by the method and only the settings it reads, and the cost: a repeated run
  adds nothing, and a setting a method ignores is not a new trial of it), and the result is kept in `app.db`
  (`etf_lab`) with `computed_at` and its settings' key; the screen says when Settings › Quant has moved since.
- **Agents.** One new weighting, `capped`: the long-only minimum variance on the same Ledoit-Wolf covariance as ERC
  and HRP, under a fixed `AGENT_CAP` of 0.25 (raised to 1/N), not Settings › Quant's, so a saved account's numbers
  never move (the user's answer). Equal stays the default; the other weightings are untouched (their tests pin them).
- **Budgets.** Each solver on 60 symbols in under 50 ms (a test); the screen's requests in under 200 ms once their
  bars are read (tests).

## Consequences
- Every constrained result is one history over today's members: the screen says both, and the deflated Sharpe counts
  every setting tried, not only the shown one.
- Semivariance and CVaR (the plan's other risks) are deferred (the user's answer).
- MAD on the Portfolio tab is in sample only; its walk is in the ETF lab's grid.
