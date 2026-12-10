# Phase QB — The quant bot: relationships between stocks, fundamentals, portfolio risk (plan)

- Status: **planned 2026-12-10**; nothing is built yet. Every round is a future task.
- Asked for by the user on 2026-12-10: research common mathematical methods and GitHub repos for a bot that "relies on
  fundamental and mathematical analysis, finds the relationships between certain stocks and proposes future
  positions", compare them with what ChartLab has, and say what is worth adding. The research, its sources and its
  evidence: [QUANT_RESEARCH.md](QUANT_RESEARCH.md). Then: "give me rounds, from the most critical to the less
  important, indicators, relationships between stocks, and ideas from other repos".
- Order (the user's decision, 2026-12-10): **the critical rounds first, then the less critical ones, and last the
  rounds with the most risk** (new data sources, a larger universe, the engine's two-leg trades, new dependencies).
- Performance (the user's concern, 2026-12-10: "will it make my interface slower, will it get stuck?"): the rules
  under "Performance" below are part of every round, not a fix after it.
- Not before Phase DEF's DEF11 and Phase DT's DT16 close, unless the user decides otherwise (question 1).

## The user's answers (2026-12-10, while planning)
| # | Question | Answer |
|---|---|---|
| 1 | What to research | Common mathematical methods and GitHub repos for relationships between stocks and fundamentals, against what ChartLab has, and whether they add value ([QUANT_RESEARCH.md](QUANT_RESEARCH.md)) |
| 2 | The order of the rounds | Critical first, then less critical, last the riskiest |
| 3 | The interface's speed | Must not get slower or get stuck: performance rules in every round |
| 4 | Where the plan goes | `docs/QB_PLAN.md`, pushed to `main` |

## The research in one paragraph
ChartLab's evaluation is already stronger than almost every open-source trading repo (DSR, PBO/CSCV, the trial
registry, purged walk-forward, calibrated stacked odds, conformal ranges, meta-labeling); what it lacks is **inputs**:
no beta or residuals, no covariance, no cointegration, no fundamentals, 67 stocks. The published evidence for
relationship strategies is modest after costs and decaying (pairs ~0.3 %/month net; residual mean reversion Sharpe
1.44 in 1997–2007, falling since; fundamental anomalies ~4–20 bp/month net). So Phase QB adds **honest weak signals
fed to the existing odds stack, and better portfolio risk**, not a "high win-rate" engine. Frameworks (Qlib, FinRL,
vectorbt, backtrader) are not adopted; their ideas are.

## Rules for every round
- **Paper only (CLAUDE.md §10).** Nothing calls a trading, account or order endpoint. A QB candidate becomes at most a
  ticket for ChartLab's own paper agents. Not financial advice.
- **Honest wording.** "A candidate", "matched", never "a buy". Every result shows gross and net of the engine's costs
  (B3, the measured spread, short borrow for a short leg). The survivorship limit is written beside every result
  that uses the universe (as DT1 does), until QB9 fixes what it can.
- **Point in time, everywhere.** A value at day $t$ uses only what was known at $t$: rolling windows end at $t$; a
  fundamental is known from its `filed` date + 1 day (QB10); universe membership is as of the date (QB9). Every new
  series has a `check_no_lookahead` property test.
- **Indicators are DUTs (CLAUDE.md §6).** A new indicator: a pure numpy function, its registry entry, hand vectors, a
  golden scalar-loop model, properties with `check_no_lookahead`, and a learn-page stub. Never change an existing
  indicator's id, params, defaults, numeric results or golden model.
- **Dependencies.** numpy (and pandas) at runtime, as today (Smart App Control, CLAUDE.md §3). Reference libraries
  (`statsmodels`, `skfolio`, `arch`) only as **dev-only test oracles**, the way TA-Lib is used, if the user agrees
  (question 2). No code copied from GPL or AGPL repos (`tigramite`, `pypbo`, OpenSourceAP); code copied from a BSD or
  MIT repo (`arbitragelab`, `skfolio`, `edgartools`) keeps its notice in `NOTICE`.
- **Data through `BarService`.** A new source (Kenneth French's library, FRED, SEC EDGAR, an index-membership list)
  is a provider under `app/data/providers` with fixtures, rate limits, a circuit breaker and `OFFLINE=1`, and only
  with the user's approval (question 4). Tests never hit the network.
- **Multiple testing.** Every search over candidates (pairs, lead-lags, factors, parameters) records its trials in
  the registry (`app/api/trials.py`) so DSR knows $N$; after QB3, every scan over many candidates also reports its
  false-discovery-controlled result.
- **Settings go to DEF's frame.** Every default a round adds (windows, thresholds, benchmarks) is a field of a new
  "Quant" section of `AppSettings` with its guide line, not a constant of its own.
- Every displayed number through `format(value, kind)` (ADR 0105); the guide follows the UI (ADR 0087); an ADR for
  every round (the next free number is 0140 today).

## Performance (the user's concern, 2026-12-10)
The chart, its indicators and today's tabs must stay as fast as they are. Estimated costs (numpy, one core; each round's timing test measures its own):
beta and residuals for 500 stocks over 10 years of daily bars, under a second; Ledoit-Wolf on a 500 × 500 covariance
and HRP, milliseconds; a monthly factor lab, seconds. The risky parts are scans over many candidates (~11,000
same-sector pairs on the S&P 500, each walked forward; lead-lag over $N^2$ pairs), the first downloads (QB9's
backfill, QB10's bulk file of about a gigabyte), and Python loops in a thread of the API's process (`app/api/jobs.py`
runs its jobs as threads: numpy releases the GIL, a pure-Python loop does not, and then every request waits).

1. **Precompute; the screen reads.** Heavy scans (universe-wide beta, clusters, pairs, the factor lab, the ranking)
   run in the background after the close or on a click. Their results are stored with `computed_at` and a hash of
   their inputs and settings; the screen shows "computed X hours ago" and never recomputes on render.
2. **A separate process, not a thread.** QB's heavy runs go to a worker process (`ProcessPoolExecutor` or a
   subprocess), so the API stays free while a core is busy. Today's jobs keep their threads.
3. **A latency budget.** An endpoint a screen calls on opening answers from the cache in under 200 ms (p95, on the
   user's machine). Anything longer is a job with progress, the time left and Cancel, like the Planner's (ADR 0102).
4. **A timing test per round** for its core computation, with a generous stated bound (for example, beta and
   residuals for 100 symbols × 2,500 days under 1 s on CI's ubuntu runner), so a slowdown shows in a test, not on
   the screen.
5. **Memory.** Runs respect Settings › Storage's memory limit for runs (ADR 0129); a scan streams symbols rather than
   loading the universe's bars at once.
6. **The screen.** Long tables are virtualised; a cluster map shows the clusters that matter (50 nodes by default, a
   setting), not 500 nodes at once.
7. **Storage.** A larger universe (QB9) keeps daily bars only; intraday bars stay for the watchlists, as today.

## What ChartLab already has (mapped)
| Area | ChartLab today | Gap (a round below) |
|---|---|---|
| Relationships | Pearson and rolling correlation, relative strength and its slope, RRG rotation, breadth (`analysis/sectors.py`); the correlated-loss haircut (`analysis/position_size.py`) | Beta and residuals (QB1); clusters, denoising, lead-lag (QB5); cointegration and pairs (QB13) |
| Portfolio | 1/N, fixed, inverse volatility assuming full correlation (`backtest/portfolio.py`); limits and the kill switch | Covariance, true risk parity, HRP, portfolio VaR/ES (QB2) |
| Rigor | PSR, DSR, MinTRL, PBO/CSCV, bootstraps, the trial registry, purged walk-forward | Family-wise tests and CPCV (QB3) |
| Signals | 44 indicators, rule families, F1, the regime, DT11's stack, AG6's meta-label | Residual mean reversion (QB4); missing indicators (QB6); factors (QB7, QB11); macro (QB8) |
| Data | Bars (Yahoo, Tiingo, Alpaca), Bank of Israel macro, headline counts, 67 stocks | French factors (QB7), FRED (QB8), the S&P 500 (QB9), EDGAR fundamentals (QB10) |
| The agent | Tickets per (strategy, symbol), ranked by EV | Ranking across symbols (QB12) |

## Rounds at a glance
Split into sub-rounds of one session each (the user's request, 2026-12-10). **Importance**: critical (the bot's
recommendations are not trustworthy without it), high (a real gain), medium (useful, smaller gain), low (optional,
small or unproven edge). **Model**: Opus 5.5 for statistics whose correctness is hard to see from the screen, for the
engine and for shared code (the registry, `AppSettings`, the agent); Sonnet 5.5 for work that follows an existing
pattern (an indicator with the harness, a provider with fixtures, a screen, the docs). "Session" groups sub-rounds
that can share one session (the user decides, CLAUDE.md §9); a session runs at the highest model and effort among
its sub-rounds.

| Sub-round | What | Tier | Importance | Model | Session |
|---|---|---|---|---|---|
| QB1 | Beta and residuals: rolling OLS against SPY and the sector ETF, residual returns, idiosyncratic volatility, in the Sectors view and the strategies' `ind` | A | Critical | Opus 5.5, high | S1, alone (QB2, QB4, QB5, QB12, QB13 build on it) |
| QB2a | Covariance estimators (sample, Ledoit-Wolf, EWMA) and portfolio VaR/ES with component and marginal VaR | A | Critical | Opus 5.5, high | S2, with QB2b |
| QB2b | Weighting modes: true risk parity (ERC) and HRP in `backtest/portfolio.py`, against 1/N; the paper accounts may use them | A | Critical | Opus 5.5, high | S2, with QB2a |
| QB3a | Family-wise tests: Benjamini-Hochberg FDR, Hansen SPA and Romano-Wolf StepM on the leaderboard and sweeps | A | Critical | Opus 5.5, high | S3, with QB3b |
| QB3b | Combinatorial purged CV for fitted models: a distribution of out-of-sample Sharpes | A | High | Opus 5.5, high | S3, with QB3a |
| QB4a | Residual mean reversion: the OU fit, half-life and s-score as an indicator output, and a rule family walked forward by the leaderboard | A | Critical | Opus 5.5, high | S4, with QB4b |
| QB4b | The s-score as a sixth source in DT11's stacked odds, with its "why" terms (DT12) | A | High | Opus 5.5, high | S4, with QB4a |
| QB5a | Clusters: Marchenko-Pastur denoising, hierarchical clusters, the MST map in the Sectors view (a background run) | B | High | Opus 5.5, high | S5 |
| QB5b | Correlation breaks as an alert kind, and lead-lag of residuals at lags 1–5 through QB3a's FDR | B | Medium | Opus 5.5, high | S6 |
| QB6a | Trend and volatility indicators: ADX/DMI, Supertrend, Keltner channels and the squeeze | B | Medium | Sonnet 5.5, high | S7, with QB6b |
| QB6b | Momentum and volume indicators: ROC, 12-1 momentum, distance from the 52-week high, RVOL, MFI, CMF, anchored VWAP | B | Medium | Sonnet 5.5, high | S7, with QB6a |
| QB6c | A benchmark input in `IndicatorSpec` (shared code), then beta, correlation and RS against a benchmark as chart indicators | B | Medium | Opus 5.5, high | S8 |
| QB7 | Factor attribution: Kenneth French's library as a provider, every strategy and paper account on FF5 + momentum with HAC t-statistics | B | High | Sonnet 5.5, high | S9, with QB8 |
| QB8 | US macro from FRED (curve, credit spreads, VIX term structure) as regime features | B | Medium | Sonnet 5.5, high | S9, with QB7 |
| QB9a | The S&P 500's membership as of each date (a source the user approves), the universe group, survivorship stated | C | High | Opus 5.5, high | S10, alone |
| QB9b | The backfill at scale: daily bars for 500+ symbols in the background, rate limits, `bars.db`'s size, renamed symbols | C | High | Sonnet 5.5, high | S11, alone |
| QB10a | SEC EDGAR provider and the point-in-time store: first-filed values keyed on `filed`, the bulk first load | C | High | Opus 5.5, high | S12, alone |
| QB10b | DT9's quarterly report on screen: revenue, margins, net income and EPS against a year before, TTM, a derived Q4 | C | Medium | Sonnet 5.5, high | S13, with QB10c |
| QB10c | Fundamental ratios for the factor lab: GP/A, E/P, B/M, asset growth, accruals | C | High | Opus 5.5, high | S13, with QB10b |
| QB11 | The factor lab: rank-IC by horizon, quantile returns net of costs, turnover, IC decay, a composite of the survivors | C | High | Opus 5.5, high | S14, alone |
| QB12 | Ranking across symbols for the paper agent: candidates through DT11, DT4 and DT5, limited by QB2's covariance, shown only first | C | High | Opus 5.5, high | S15, alone |
| QB13a | Pair selection: Engle-Granger within a sector, MacKinnon's critical values, rolling OLS against Kalman beta, FDR over the pairs tested | C | Medium | Opus 5.5, high | S16 |
| QB13b | Two-leg sleeves in the engine: hedge-ratio sizing, borrow on the short leg, time and divergence stops (the engine's largest change) | C | Medium | Opus 5.5, high | S17, alone |
| QB14a | Optional: a LightGBM cross-sectional ranker (a native dependency, Smart App Control first) | C | Low | Opus 5.5, high | Alone, asked first |
| QB14b | Optional: DCC correlation as a regime overlay | C | Low | Opus 5.5, high | Alone, asked first |
| QB14c | Optional: peer momentum from QB5a's clusters as a feature | C | Low | Sonnet 5.5, high | Alone, asked first |
| QB14d | Optional: headline sentiment by Claude, within ADR 0134's budget | C | Low | Sonnet 5.5, high | Alone, asked first |
| QB14e | Optional: HMM regimes and GARCH volatility beside ChartLab's own | C | Low | Opus 5.5, high | Alone, asked first |
| QB15 | The close: learn pages, the guide's chapter, a review of the phase, one combined demo | — | High | Sonnet 5.5, medium | Last |

Eighteen sessions as grouped above (S1 to S17 and the close), plus one for each optional QB14 the user asks for;
fewer when the user merges more.

## Rounds
Each round lists what it builds, where, and the repos it takes ideas from. Every round ends with the cleanup
pipeline, the area's tests, the guide, its ADR and a demo line in `HANDOFF.md` (CLAUDE.md §9).

### Tier A — critical (today's data, low risk)

- **QB1 — Beta and residuals.** *Opus 5.5, high.*
  - `app/analysis/beta.py`: rolling OLS of a stock's daily log return on SPY's and on its sector ETF's (from the
    universe's `sector` field), over $w$ days (default 60, a setting): $r_i = \alpha + \beta_m r_m + \beta_s r_s +
    \varepsilon_i$; outputs $\beta$, $R^2$, the residual $\varepsilon_i$, its cumulative sum and its volatility.
  - Calendar alignment through `sectors.common_days`; a missing day is a gap, never filled.
  - Shown in the Sectors view beside relative strength, and available to the strategies' `ind` and to QB2, QB4, QB5.
  - Golden model: a scalar loop per window; oracle: `statsmodels.RollingOLS` (dev only, question 2).
  - Ideas from: Avellaneda & Lee (2010); `statsmodels`.
- **QB2 — Covariance and portfolio risk.** *Opus 5.5, high.*
  - `app/analysis/covariance.py`: the sample covariance, Ledoit-Wolf shrinkage to constant correlation, and an EWMA
    covariance; each with its condition number.
  - `backtest/portfolio.py`: true equal risk contribution ($w_i (\Sigma w)_i = \sigma_p^2 / N$, solved by Newton or
    cyclical coordinate descent in numpy) and HRP (Lopez de Prado: quasi-diagonalisation and recursive bisection), as
    new weighting modes beside 1/N, fixed and today's inverse volatility (kept, unchanged).
  - Portfolio VaR and ES from the covariance (normal and filtered historical simulation), component and marginal
    VaR; the correlated-loss haircut (DT5) may read the shrunk correlation (question 6).
  - Oracle: `skfolio` or `PyPortfolioOpt` (dev only). Ideas from: `skfolio`, `Riskfolio-Lib`, DeMiguel et al. (2009)
    for the 1/N baseline that every mode is compared with.
- **QB3 — Family-wise tests.** *Opus 5.5, high.*
  - `backtest/evaluation.py`: Benjamini-Hochberg FDR over a scan's p-values; Hansen's SPA and Romano-Wolf StepM on
    the leaderboard's and a sweep's strategies against buy-and-hold, with the stationary bootstrap ChartLab already
    has; combinatorial purged CV (C(N, k) splits, a distribution of out-of-sample Sharpes) for fitted models.
  - Shown beside DSR and PBO on the backtest and the leaderboard; the Harvey-Liu-Zhu $t > 3$ line as a note.
  - Oracle: `arch.bootstrap.SPA` and `StepM` (dev only). Ideas from: White (2000), Hansen (2005), Romano & Wolf
    (2005), `skfolio.model_selection.CombinatorialPurgedCV`.
- **QB4 — Residual mean reversion.** *Opus 5.5, high.*
  - On QB1's cumulative residual $X_t$: fit $X_{t+1} = a + b X_t + \zeta$ over the window; $\kappa = -\ln b \cdot 252$ (a year),
    the half-life $-\ln 2 / \ln b$ in days, $m = a / (1-b)$, $\sigma_{eq} = \sqrt{\operatorname{Var}(\zeta)/(1-b^2)}$,
    and the s-score $s = (X_t - m)/\sigma_{eq}$. Valid only when $0 < b < 1$ and the half-life is inside a band
    (default 2 to 30 days); otherwise "not mean-reverting" and no signal.
  - A rule family in `backtest/families.py` (open at $|s| > 1.25$, close near 0.5, the thresholds walked forward by
    the leaderboard), the s-score as an indicator output, and a sixth source in DT11's stacked odds.
  - A short leg is allowed only in a backtest with borrow costs; the paper agent's long-only profiles see the long
    side only.
  - Ideas from: Avellaneda & Lee (2010); `arbitragelab`'s `optimal_mean_reversion` (read, BSD). Expect a net Sharpe
    well below 1; its value is a candidate generator with an honest record.

### Tier B — important, less critical

- **QB5 — The relationships lab.** *Opus 5.5, high.*
  - Correlation of returns or of QB1's residuals over a window; Marchenko-Pastur denoising (eigenvalues below
    $\lambda_+ = \sigma^2(1+\sqrt{N/T})^2$ replaced by their mean); hierarchical clusters on $d = \sqrt{2(1-\rho)}$;
    the minimum spanning tree (Mantegna) as a map in the Sectors view.
  - A correlation break: the rolling correlation of a stock with its cluster or sector falling outside its own
    conformal range, as an alert kind.
  - Lead-lag: the cross-correlation of residuals at lags 1 to 5 days, every pair's p-value through QB3's FDR; only
    the pairs that survive are shown, with the count tested.
  - A background run (Performance rules 1 and 2). Ideas from: `skfolio` (denoising, clustering), Bennett, Cucuringu
    & Reinert (2022). Not built: transfer entropy and Granger networks (they mostly mine noise on daily bars).
- **QB6 — Missing indicators.** *Sonnet 5.5, high.*
  - QB6a, one symbol each, the full harness with TA-Lib where it applies: ADX and DMI, Supertrend, Keltner channels
    and the Bollinger-inside-Keltner squeeze, ROC, 12-1 momentum, the distance from the 52-week high (George & Hwang
    2004), relative volume (RVOL by time of day on intraday bars), MFI, CMF, anchored VWAP (from a drawn anchor).
  - QB6b, a benchmark input: beta, rolling correlation and relative strength against a chosen symbol, as chart
    indicators. The registry takes one symbol today, so QB6b adds a benchmark param (a symbol) to `IndicatorSpec`;
    the frontend must still need no change per indicator (CLAUDE.md §6).
  - These are features for the models and the scans, not edges on their own; the learn pages say so.
- **QB7 — Factor attribution.** *Sonnet 5.5, high.*
  - A provider for Kenneth French's data library (daily and monthly FF5 and momentum, US), with fixtures.
  - Each leaderboard strategy's and paper account's returns regressed on the six factors: the alpha with its
    t-statistic (HAC, Newey-West), the loadings and $R^2$. "Your alpha is mostly momentum exposure" in plain words.
  - Ideas from: Fama & French (2015), `pyfolio-reloaded`'s attribution.
- **QB8 — US macro.** *Sonnet 5.5, high.*
  - A provider for FRED (a free key, or the public CSV; verified before the round): 10y−2y and 10y−3m spreads,
    high-yield and investment-grade credit spreads, VIX and VIX3M; each with its publication lag, point in time.
  - As regime features: a column in the regime card, and inputs available to DT11's stack and the meta-label.

### Tier C — the most risk (new data at scale, the engine, dependencies)

- **QB9 — The S&P 500 universe.** *Opus 5.5, high.*
  - Membership as of each date from a source the user approves (question 5); the universe file keeps the curated 100
    and adds the index's members as a group; daily bars only (Performance rule 7); a backfill in the background with
    progress (the existing queue, ADR 0066).
  - Survivorship: delisted members kept with their bars where a provider has them, and the share missing stated on
    every universe-wide result.
  - Risks: provider rate limits for 500+ symbols, `bars.db`'s size, symbols renamed or reused.
- **QB10 — Point-in-time fundamentals (DT9, widened).** *Opus 5.5, high.*
  - A provider for SEC EDGAR's XBRL company facts (`data.sec.gov`, 10 requests a second, a User-Agent with the
    user's name and email kept in `.env`), with the nightly bulk `companyfacts.zip` for the first load.
  - Each fact stored with `filed`, `accn`, `form`, `fy` and `fp`; the **first-filed** value per (concept, period) is
    what was known, from `filed` + 1 day. The Frames API is not used (it returns restated values).
  - DT9's report on top: revenue, gross, operating and net margins, net income and diluted EPS by quarter against
    the same quarter a year before, TTM, a derived Q4 marked as such, a one-off flag, banks without a gross margin.
  - Ratios for QB11: GP/A, E/P, B/M (with QB9's prices), asset growth, accruals.
  - Ideas from: `edgartools` (MIT). Risks: XBRL tags that change between filers and years, about 15 years of history.
- **QB11 — The factor lab.** *Opus 5.5, high.*
  - For a factor (QB10's ratios, QB6's 12-1 momentum and 52-week high, QB4's s-score): rank-IC by horizon, quantile
    returns, the long-short spread net of costs, turnover and IC decay, on monthly rebalances.
  - A composite of the factors that survive QB3's tests, with the expected size stated (Chen & Velikov 2023: about
    4–20 bp/month net for published anomalies).
  - Ideas from: `alphalens-reloaded` (its analyses, about 200 lines, not the package), Jensen, Kelly & Pedersen
    (2023), Novy-Marx (2013).
- **QB12 — Ranking across symbols for the agent.** *Opus 5.5, high.*
  - Candidates from QB11's composite and QB4's s-score across the universe, each through DT11's odds, DT4's size and
    DT5's check; the board ranks by calibrated E[R] net of costs and its interval, and QB2's covariance limits how
    many correlated candidates one board takes.
  - **Shown only first**, like AG6's meta-label: the tickets do not change until the forward record (AG5) says the
    ranking beats today's (question 7).
- **QB13 — Pairs as a paper experiment.** *Opus 5.5, high.*
  - Engle-Granger within a sector: OLS hedge ratio, ADF on the spread with MacKinnon's critical values (written out,
    no runtime dependency), QB4's half-life filter; formation on one window, trading on the next.
  - The hedge ratio by rolling OLS and by a two-state Kalman filter ($\beta_t = \beta_{t-1} + w$,
    $y_t = \alpha_t + \beta_t x_t + v$), compared, not assumed better.
  - **The engine's largest change:** a two-leg sleeve (long one, short the other, sized by the hedge ratio), borrow
    on the short leg, a time stop and a divergence stop; every pair tested recorded in the trial registry and the
    survivors through QB3's FDR.
  - Oracles: `statsmodels.tsa.stattools.coint` and `pykalman` (dev only). Ideas from: Gatev et al. (2006), Rad, Low
    & Faff (2016), `arbitragelab` (read, BSD). Expected: about 0.3 %/month net historically, shrinking since 2009.
- **QB14 — Optional additions.** *Opus 5.5, high.* Each asked first, each its own round:
  - A LightGBM cross-sectional ranker (a new native dependency; Smart App Control first), judged by net IC and PBO
    under purged CV; reference: `stefan-jansen/machine-learning-for-trading`.
  - DCC correlation (Engle 2002) as a regime overlay for QB2 and QB5.
  - Peer momentum: the past return of a stock's QB5 cluster as a feature (Ali & Hirshleifer 2020; decay expected).
  - Headline sentiment by Claude (the SDK is in the app; the monthly budget of ADR 0134 applies).
  - HMM regimes and GARCH volatility beside ChartLab's own.
- **QB15 — The close.** *Sonnet 5.5, medium.* Learn pages for every method (with the evidence and its decay), the
  guide's chapter, a review of the phase, one combined demo.

## Not in Phase QB (from the research)
Copula pairs (about 5 bp/month net), deep-learning stat-arb (not reproducible with retail data), reinforcement
learning (FinRL), Qlib, backtrader, vectorbt, `mlfinlab` (proprietary), transfer-entropy and Granger networks on
daily bars, yfinance fundamentals in backtests (not point in time), and any feature sold on its win rate without its
tail.

## Questions still open (asked before QB1)
1. **When:** after DEF11 and DT16, or now beside them?
2. **Dependencies:** `statsmodels`, `skfolio`, `arch` and `pykalman` as dev-only test oracles (like TA-Lib)? Or
   numpy-only oracles?
3. **Where on screen:** a "Relations" tab in the Sectors view, a group in Research, or a view of its own?
4. **New sources**, each yes, no or later: Kenneth French's library (QB7), FRED (QB8), an S&P 500 membership list
   (QB9), SEC EDGAR (QB10; this would answer DT_PLAN's question 9 and replace DT9).
5. **The universe:** the S&P 500, or wider (Russell 1000)? Daily bars only?
6. **The correlated-loss haircut (DT5):** keep Pearson on returns, or read QB2's shrunk correlation?
7. **The agent:** QB12's ranking shown only until the forward record supports it, or used at once?
8. **Short legs:** QB4 and QB13 short in backtests only, or also in paper accounts (borrow modelled)?
