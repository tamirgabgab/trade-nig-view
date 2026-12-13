# Phase QB — The quant bot: relationships between stocks, fundamentals, portfolio risk (plan)

- Status: **done** (2026-12-12). QB1 (ADR 0142), QB2a (ADR 0143), QB2b (ADR 0145), QB3 (ADR 0147), QB4 (ADR 0148),
  QB5 (ADR 0149), QB6 (ADR 0152) and QB8 (ADR 0155) are built; QB7 is deferred; QB9, the close (ADR 0157), wrote the
  review register [QB_REVIEW.md](QB_REVIEW.md), whose findings that change a number (QB-D1 to QB-D27) wait for the
  user's decisions in a follow-up round, QB10. QB2 was widened
  and split into QB2a and QB2b on 2026-12-11 (the user's request; the research: [QB2_RESEARCH.md](QB2_RESEARCH.md)).
- Asked for by the user on 2026-12-10: research common mathematical methods and GitHub repos for a bot that "relies on
  fundamental and mathematical analysis, finds the relationships between certain stocks and proposes future
  positions", compare them with what ChartLab has, and say what is worth adding. The research, its sources and its
  evidence: [QUANT_RESEARCH.md](QUANT_RESEARCH.md).
- **The user's filter (2026-12-10):** keep only the rounds that give the paper agent real value, show the best trading
  plan, bring the information the decision needs, or add good and interesting indicators. Seven rounds and the close
  remained; the rest are kept under "Deferred" with the reason, not deleted. Then (the same day) the research
  universe was added as QB4: all of the S&P 500, daily bars only, apart from the trading universe.
- Order (the user's decision, 2026-12-10): the critical rounds first, then the less critical ones, the riskiest last.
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
| 5 | How many rounds | 8 to 12 rounds, one theme and one session each (not 29 sub-rounds) |
| 6 | Which rounds | Only those that add real value to the agent, the trading plan, the information or the indicators |
| 7 | How many stocks | All of the S&P 500 as a research universe (daily bars, background runs), the trading universe unchanged; loaded in stages, about 200 balanced by sector first (QB4) |
| 8 | The Nasdaq-100 and ETFs | The Nasdaq-100 is not needed (most of it is in the S&P 500; the rest are mostly foreign listings with 20-F filings): only its US members outside the S&P 500, optional. About 25 ETFs added in QB4: industry, factor and cross-asset ETFs, no leveraged or inverse ETFs |

## The research in one paragraph
ChartLab's evaluation is already stronger than almost every open-source trading repo (DSR, PBO/CSCV, the trial
registry, purged walk-forward, calibrated stacked odds, conformal ranges, meta-labeling); what it lacks is **inputs**:
no beta or residuals, no covariance, no fundamentals, and the agent looks at one symbol at a time. The published
evidence for relationship strategies is modest after costs and decaying (residual mean reversion Sharpe 1.44 in
1997–2007, falling since; pairs ~0.3 %/month net; fundamental anomalies ~4–20 bp/month net). So Phase QB adds
**honest signals fed to the existing odds stack, portfolio risk that knows the correlations, and a ranking across
symbols**, not a "high win-rate" engine. Frameworks (Qlib, FinRL, vectorbt, backtrader) are not adopted; their ideas
are.

## Rules for every round
- **Paper only (CLAUDE.md §10).** Nothing calls a trading, account or order endpoint. A QB candidate becomes at most a
  ticket for ChartLab's own paper agents. Not financial advice.
- **Honest wording.** "A candidate", "matched", never "a buy". Every result shows gross and net of the engine's costs
  (B3, the measured spread, short borrow for a short leg). The survivorship limit is written beside every result
  that uses the universe (as DT1 does), with the share of the index's past members missing (QB4).
- **Point in time, everywhere.** A value at day $t$ uses only what was known at $t$: rolling windows end at $t$; a
  fundamental is known from its `filed` date + 1 day (QB7, deferred). Every new series has a `check_no_lookahead` property test.
- **Indicators are DUTs (CLAUDE.md §6).** A new indicator: a pure numpy function, its registry entry, hand vectors, a
  golden scalar-loop model, properties with `check_no_lookahead`, and a learn-page stub. Never change an existing
  indicator's id, params, defaults, numeric results or golden model.
- **Dependencies.** numpy (and pandas) at runtime, as today (Smart App Control, CLAUDE.md §3). Reference libraries
  (`statsmodels`, `skfolio`, `arch`) only as **dev-only test oracles**, the way TA-Lib is used, if the user agrees
  (question 2). No code copied from GPL or AGPL repos; code copied from a BSD or MIT repo (`arbitragelab`, `skfolio`,
  `edgartools`) keeps its notice in `NOTICE`.
- **Data through `BarService`.** A new source (an index-membership list in QB4, SEC EDGAR in QB7, deferred) is a provider under `app/data/providers` with
  fixtures, rate limits, a circuit breaker and `OFFLINE=1`, and only with the user's approval (question 4). Tests
  never hit the network.
- **Multiple testing.** Every search over candidates (parameters, features, clusters) records its trials in the
  registry (`app/api/trials.py`) so DSR knows $N$; after QB3, every scan over many candidates also reports its
  false-discovery-controlled result.
- **Settings go to DEF's frame.** Every default a round adds (windows, thresholds, benchmarks) is a field of a new
  "Quant" section of `AppSettings` with its guide line, not a constant of its own.
- Every displayed number through `format(value, kind)` (ADR 0105); the guide follows the UI (ADR 0087); an ADR for
  every round (the next free number is 0140 today).

## Performance (the user's concern, 2026-12-10)
The chart, its indicators and today's tabs must stay as fast as they are. Estimated costs (numpy, one core; each
round's timing test measures its own): beta and residuals for the universe over 10 years of daily bars, well under a
second; Ledoit-Wolf and HRP on the universe's covariance, milliseconds; the ranking's nightly run, seconds. The risky
parts are QB4's first backfill (about 500 symbols, once, in the background), QB7's first load of about 500
companies' filings (QB7 is deferred), the existing universe-wide scans if the universe simply grew (QB4 keeps them on the trading
universe), and Python loops in a thread of the API's process
(`app/api/jobs.py` runs its jobs as threads: numpy releases the GIL, a pure-Python loop does not, and then every
request waits).

1. **Precompute; the screen reads.** Heavy runs (universe-wide beta, clusters, the ranking, the fundamentals' load)
   run in the background after the close or on a click. Their results are stored with `computed_at` and a hash of
   their inputs and settings; the screen shows "computed X hours ago" and never recomputes on render.
2. **A separate process, not a thread.** QB's heavy runs go to a worker process (`ProcessPoolExecutor` or a
   subprocess), so the API stays free while a core is busy. Today's jobs keep their threads.
3. **A latency budget.** An endpoint a screen calls on opening answers from the cache in under 200 ms (p95, on the
   user's machine). Anything longer is a job with progress, the time left and Cancel, like the Planner's (ADR 0102).
4. **A timing test per round** for its core computation, with a generous stated bound (for example, beta and
   residuals for 100 symbols × 2,500 days under 1 s on CI's ubuntu runner), so a slowdown shows in a test, not on
   the screen.
5. **Memory.** Runs respect Settings › Storage's memory limit for runs (ADR 0129); a run streams symbols rather than
   loading every symbol's bars at once.
6. **The screen.** Long tables are virtualised; a cluster map shows the clusters that matter (50 nodes by default, a
   setting).
7. **Two universes.** The research universe (QB4) has daily bars only and is read by background runs; the chart,
   the watchlists, the ORB scan (DT6), the screener (B5), live prices and intraday bars stay on the trading
   universe, as today.

## What ChartLab already has (mapped)
| Area | ChartLab today | Gap (a round below) |
|---|---|---|
| Relationships | Pearson and rolling correlation, relative strength and its slope, RRG rotation, breadth (`analysis/sectors.py`); the correlated-loss haircut (`analysis/position_size.py`) | Beta and residuals (QB1); clusters and correlation breaks (QB5) |
| Portfolio | 1/N, fixed, inverse volatility assuming full correlation (`backtest/portfolio.py`); limits and the kill switch | Covariance, true risk parity, HRP, portfolio VaR/ES (QB2) |
| Rigor | PSR, DSR, MinTRL, PBO/CSCV, bootstraps, the trial registry, purged walk-forward | Family-wise tests (QB3) |
| Signals | 44 indicators, rule families, F1, the regime, DT11's stack, AG6's meta-label | Residual mean reversion (QB1); missing indicators (QB6); fundamental features (QB7, deferred) |
| Data | Bars (Yahoo, Tiingo, Alpaca), Bank of Israel macro, headline counts, a hand-typed earnings date; 100 symbols, 67 of them stocks | The S&P 500 as a research universe (QB4); point-in-time fundamentals from EDGAR (QB7, deferred) |
| The agent | Tickets per (strategy, symbol), ranked by EV | Ranking across symbols, limited by the covariance (QB8) |

## Rounds at a glance
Nine rounds and the close, one session each, after the user's filter, the research universe and QB2's split. **Importance**: critical (the agent's
recommendations are not trustworthy without it), high (a real gain). **Model**: Opus 5.5 for statistics whose
correctness is hard to see on the screen, for the engine and for shared code (the registry, `AppSettings`, the
agent); Sonnet 5.5 for work that follows a pattern the project already has (indicators with the harness, the docs).
**Why kept**: what the round gives the agent, the plan, the information or the chart.

| Round | What | Importance | Model | Why kept |
|---|---|---|---|---|
| QB1 | Beta and residuals against SPY and the sector ETF; residual mean reversion (Avellaneda-Lee): the OU s-score and half-life, a rule family, a sixth source in DT11's odds | Critical | Opus 5.5, high | A new signal for the agent, from the relationship between a stock and its sector |
| QB2a | Covariance (sample, Ledoit-Wolf, EWMA, a Yang-Zhang hybrid); the closed-form optimal weights (minimum variance, mean-variance with a risk aversion λ, tangency) and the efficient frontier; true risk parity (ERC) and HRP; portfolio VaR/ES with component VaR | Critical | Opus 5.5, high | The best plan for several positions at once: how much each adds to the risk, and where 1/N stands against the optimum |
| QB2b | Optimal weights under constraints, solved numerically (long-only and a cap, L1, L2, turnover); an ETF's weights against the optimum walked forward, style analysis and reverse optimisation | High | Opus 5.5, high | Weights a paper account can really hold, and an honest answer to "would the optimum have beaten the index" |
| QB3 | Family-wise tests: Benjamini-Hochberg FDR, Hansen SPA, Romano-Wolf StepM | Critical | Opus 5.5, high | The right information: a signal that won by luck among many is flagged before the agent uses it |
| QB4 | The research universe: all of the S&P 500 and about 25 ETFs (industry, factor, cross-asset), daily bars only, apart from the trading universe; membership as of each date where a source has it; loaded in stages (about 200 balanced by sector first) | High | Opus 5.5, high | Statistical power for QB5, QB7 and QB8 (a rank-IC of 0.03 shows in about 9 months of data instead of about 66), real clusters, survivorship partly fixed; industry benchmarks for QB1, factor and cross-asset series with no new source |
| QB5 | The relationships lab: denoised correlation clusters, the MST map, correlation breaks as alerts; exposure to the factor ETFs of a stock, a strategy or a paper account | High | Opus 5.5, high | Shows which stocks move together, warns when a relationship breaks, and says whether a strategy's edge is only a factor |
| QB6 | Indicators: ADX/DMI, Supertrend, Keltner and the squeeze, 12-1 momentum, distance from the 52-week high, RVOL, anchored VWAP; beta, correlation and RS against a benchmark on the chart | High | Sonnet 5.5, high | Good and interesting indicators, and features for the odds |
| QB7 | Point-in-time fundamentals from SEC EDGAR (DT9, widened): the store, DT9's quarterly report, the ratios (GP/A, E/P, B/M, asset growth) | **Deferred** (2026-12-12) | Opus 5.5, high | The fundamental information the decision needs, without lookahead |
| QB8 | Ranking across symbols for the paper agent: candidates scored by QB1 and QB6's features, with cross-asset regime features from QB4's ETFs, each through DT11, DT4 and DT5, limited by QB2's covariance, shown only first | High | Opus 5.5, high | The agent's best plan across the whole universe, not one symbol at a time |
| QB9 | The close: learn pages, the guide's chapter, a review of the phase, one combined demo | High | Sonnet 5.5, medium | The project's rule for closing a phase |
| QB10 | The review's decisions (`docs/QB_REVIEW.md`, QB-D1 to QB-D27): the numbers the user chose to change, each with a test that fails before it | High | Opus 5.5, high | The numbers the agent reads are the ones the docs promise |

QB1 and QB7 are the largest; either may be split in two at the start of its session if the plan says it does not fit
(the user decides). QB7 is deferred (2026-12-12, the user's decision; see its round below): QB8 follows QB6.

## Rounds
Each round lists what it builds, where, and the repos it takes ideas from. Every round ends with the cleanup
pipeline, the area's tests, the guide, its ADR and a demo line in `HANDOFF.md` (CLAUDE.md §9).

### Critical

- **QB1 — Beta, residuals and residual mean reversion.** *Opus 5.5, high.*
  - `app/analysis/beta.py`: rolling OLS of a stock's daily log return on SPY's and on its benchmark ETF's, over $w$ days (default 60, a setting): $r_i = \alpha + \beta_m r_m + \beta_s r_s +
    \varepsilon_i$; outputs $\beta$, $R^2$, the residual $\varepsilon_i$, its cumulative sum and its volatility.
    Calendar alignment through `sectors.common_days`; a missing day is a gap, never filled.
  - The benchmark is a per-symbol mapping, a setting: the sector ETF (from the universe's `sector` field) today; once
    QB4 adds the industry ETFs, the industry ETF where one exists (NVDA against SMH rather than XLK, as Avellaneda &
    Lee's ETF version did), else the sector ETF.
  - On the cumulative residual $X_t$: fit $X_{t+1} = a + b X_t + \zeta$ over the window; $\kappa = -\ln b \cdot 252$
    (a year), the half-life $-\ln 2 / \ln b$ in days, $m = a / (1-b)$,
    $\sigma_{eq} = \sqrt{\operatorname{Var}(\zeta)/(1-b^2)}$, and the s-score $s = (X_t - m)/\sigma_{eq}$. Valid only
    when $0 < b < 1$ and the half-life is inside a band (default 2 to 30 days); otherwise "not mean-reverting" and no
    signal.
  - A rule family in `backtest/families.py` (open at $|s| > 1.25$, close near 0.5, the thresholds walked forward by
    the leaderboard), the s-score as an indicator output, and a sixth source in DT11's stacked odds with its "why"
    terms (DT12). Beta and the residual are shown in the Sectors view beside relative strength.
  - A short leg is allowed only in a backtest with borrow costs; the paper agent's long-only profiles see the long
    side only (question 8).
  - Golden models: scalar loops per window; oracle: `statsmodels.RollingOLS` (dev only, question 2). Ideas from:
    Avellaneda & Lee (2010); `arbitragelab`'s `optimal_mean_reversion` (read, BSD). Expect a net Sharpe well below 1;
    its value is a candidate generator with an honest record.
- **QB2a — Covariance, the closed-form weights and portfolio risk.** *Opus 5.5, high.* (QB2, widened on 2026-12-11:
  [QB2_RESEARCH.md](QB2_RESEARCH.md).)
  - `app/analysis/covariance.py`: the sample covariance, Ledoit-Wolf shrinkage to constant correlation, an EWMA
    covariance, and the hybrid $\Sigma = D\,C\,D$ ($D$ from Yang-Zhang volatilities, `indicators/hv.py`; $C$ the
    shrunk correlation of close-to-close returns); each with its condition number. Returns are close-to-close on
    adjusted closes; the window is a setting; a pair across markets is on weekly returns.
  - `app/analysis/frontier.py`: with $A = \mathbf 1^\top\Sigma^{-1}\mathbf 1$, $B = \mathbf 1^\top\Sigma^{-1}\mu$,
    $C = \mu^\top\Sigma^{-1}\mu$, $D = AC - B^2$: minimum variance $w_{mv} = \Sigma^{-1}\mathbf 1 / A$; the
    mean-variance optimum for a risk aversion $\lambda$ (a setting),
    $w^* = w_{mv} + \tfrac1\lambda(\Sigma^{-1}\mu - \tfrac BA\Sigma^{-1}\mathbf 1)$; the tangency portfolio; the
    frontier $\sigma^2(m) = (Am^2 - 2Bm + C)/D$. Solved with `np.linalg.solve`, never an explicit inverse. $\mu$ is
    shrunk (Bayes-Stein) or left out; the in-sample Sharpe is shown with its bias (about $N/T$) beside it.
  - One screen: the frontier with the points 1/N, minimum variance, tangency, ERC and HRP, each one's weights, and
    the warning that the optimum is in sample.
  - `backtest/portfolio.py`: true equal risk contribution ($w_i (\Sigma w)_i = \sigma_p^2 / N$, solved by Newton or
    cyclical coordinate descent in numpy) and HRP (Lopez de Prado: quasi-diagonalisation and recursive bisection), as
    new weighting modes beside 1/N, fixed and today's inverse volatility (kept, unchanged); the paper accounts may
    use them.
  - Portfolio VaR and ES from the covariance (normal and filtered historical simulation), component and marginal
    VaR; the correlated-loss haircut (DT5) may read the shrunk correlation (question 6).
  - Oracle: `skfolio` or `PyPortfolioOpt` (dev only), or numpy only as in QB1 (asked before the round). Ideas from:
    `skfolio`, `Riskfolio-Lib`, DeMiguel et al. (2009) for the 1/N baseline that every mode is compared with.
- **QB2b — Weights under constraints, and an ETF against the optimum.** *Opus 5.5, high.* (High, not critical:
  placed here because it builds on QB2a alone.) **Built (ADR 0145):** the projected gradient starts and an
  active-set method finishes each solver exactly; MAD only (semivariance and CVaR deferred); the ETF lab in a new
  Sectors tab with every setting as a background job.
  - Numerical solvers in numpy: long-only and a cap by projected gradient on the simplex; an $L_1$ limit on the
    weights (sparse; $\delta = 1$ is long-only, 1.6 is 130/30) and an $L_1$ cost on the turnover by proximal
    gradient; $L_2$ in closed form ($\Sigma \to \Sigma + \eta I$). Each checked against the closed form where the
    constraint does not bind, and for its KKT conditions.
  - Other risks, optional: the mean absolute deviation ($L_1$) and the semivariance. CVaR needs a linear program
    and is deferred.
  - The comparison lab: an ETF against the optimum of its parts, walked forward (estimate, hold a month, rebalance,
    pay the engine's costs), with active share, tracking error, the out-of-sample Sharpe, turnover and the
    effective number of holdings. First SPY against the 11 sector ETFs (no holdings needed); returns-based style
    analysis for the effective weights; reverse optimisation $\pi = \lambda\Sigma w_{etf}$ for the returns the
    ETF's weights imply. The issuer's holdings files are a new host: only if the user agrees (question 10).
  - Every (method, window, $\lambda$) is a trial in the registry, judged with the deflated Sharpe; the survivorship
    warning beside every result on today's members.
- **QB3 — Family-wise tests.** *Opus 5.5, high.*
  - `backtest/evaluation.py`: Benjamini-Hochberg FDR over a scan's p-values; Hansen's SPA and Romano-Wolf StepM on
    the leaderboard's and a sweep's strategies against buy-and-hold, with the stationary bootstrap ChartLab already
    has.
  - Shown beside DSR and PBO on the backtest and the leaderboard; the Harvey-Liu-Zhu $t > 3$ line as a note; QB5 and
    QB8 use the FDR.
  - Oracle: `arch.bootstrap.SPA` and `StepM` (dev only). Ideas from: White (2000), Hansen (2005), Romano & Wolf (2005).

### High

- **QB4 — The research universe.** *Opus 5.5, high.*
  - All of the S&P 500 (about 500 symbols) as a **research universe**: daily bars only, read by background runs
    (QB5, QB7, QB8 and the leaderboard if the user asks). The **trading universe** stays the 100 symbols of
    `config/universe.toml`: the chart, the watchlists, the ORB scan (DT6), the screener (B5), live prices and
    intraday bars do not see the new symbols, so today's screens and scans keep their speed.
  - `data/universe.py` learns the two groups (a symbol may be in both); each research symbol keeps its GICS sector,
    so a sector has about 45 members instead of 6 to 10.
  - **About 25 ETFs** in the research universe (daily bars from today's providers, no new source; no leveraged or
    inverse ETFs, whose decay by construction distorts research), each verified on the providers at the round's start:
    - industry ETFs, finer than the sectors, as QB1's benchmarks: for example SMH (semiconductors), IGV (software),
      XBI (biotech), KRE (regional banks), XOP (oil and gas), ITB (homebuilders), XRT (retail);
    - factor ETFs, for QB5's factor exposure: MTUM (momentum), QUAL (quality), VLUE (value), USMV (low volatility),
      RSP (equal weight; RSP against SPY measures the market's concentration);
    - cross-asset ETFs, for QB8's regime features: TLT and IEF (Treasuries; their ratio stands in for the curve),
      HYG and LQD (credit; their ratio stands in for the credit spread), GLD (gold), UUP (the dollar).
    Whether some of them also join the trading universe (the chart and the watchlists) is the user's choice
    (question 9).
  - **The Nasdaq-100 (the user's question, 2026-12-10):** most of its members are already in the S&P 500 (to be
    counted at the round's start); the rest are mostly foreign listings, which file 20-F and 6-K under IFRS, some
    only twice a year (QB7's quarterly report does not fit them), and move with their home markets (a noisier
    residual against US ETFs). So it is not added as an index; its US members outside the S&P 500 may join the
    research universe, flagged (question 9).
  - Membership as of each date from a source the user approves (question 5), checked at the round's start: which
    sources exist, how far back, and whether the providers still have bars for members that left the index. Past
    members with bars are kept; the share missing is stated on every universe-wide result.
  - Loaded in stages through the backfill queue (ADR 0066): about 200 symbols balanced by sector first (about 18 a
    sector, by liquidity, not by past return), so QB5 to QB8 can start; the rest follows in the background within
    the providers' limits. The code does not depend on the list's size.
  - Index changes (about 20 to 25 a year) and renamed tickers through a refresh the user starts; `data/validate.py`
    checks the new bars like the old ones.
  - Why 500 and not 200 (the user's question, 2026-12-10): the IC's error per month is about $1/\sqrt{N}$, so a
    rank-IC of 0.03 reaches $t \approx 2$ in about 66 months with 67 stocks, 22 with 200 and 9 with 500 (a rough
    bound: the IC also varies between periods); deciles hold 50 stocks; and survivorship can be fixed only with the
    whole index's history. Daily bars for 500 symbols are about 1.3 million rows; QB2's covariance needs shrinkage
    when there are more stocks than days, as planned.

- **QB5 — The relationships lab.** *Opus 5.5, high.*
  - Correlation of returns or of QB1's residuals over a window; Marchenko-Pastur denoising (eigenvalues below
    $\lambda_+ = \sigma^2(1+\sqrt{N/T})^2$ replaced by their mean); hierarchical clusters on $d = \sqrt{2(1-\rho)}$;
    the minimum spanning tree (Mantegna) as a map in the Sectors view.
  - A correlation break: the rolling correlation of a stock with its cluster or sector falling outside its own
    conformal range, as an alert kind; the agent's board sees it beside a ticket.
  - Factor exposure: a stock's, a strategy's or a paper account's daily returns regressed on SPY and QB4's factor
    ETFs (MTUM, QUAL, VLUE, USMV, and IWM against SPY for size), with HAC t-statistics: "this strategy's edge is
    mostly momentum" in plain words. Long-only ETFs measure tilts, not the academic long-short factors; the learn page
    says so.
  - A background run (Performance rules 1 and 2). Ideas from: `skfolio` (denoising, clustering), `pyfolio-reloaded`
    (attribution).
- **QB6 — Indicators.** *Sonnet 5.5, high.*
  - One symbol each, the full harness with TA-Lib where it applies: ADX and DMI (trend strength), Supertrend,
    Keltner channels and the Bollinger-inside-Keltner squeeze, 12-1 momentum, the distance from the 52-week high
    (George & Hwang 2004), relative volume (RVOL by time of day on intraday bars), anchored VWAP (from a drawn anchor).
  - A benchmark input: beta, rolling correlation and relative strength against a chosen symbol, as chart indicators.
    The registry takes one symbol today, so this adds a benchmark param (a symbol) to `IndicatorSpec` (shared code,
    under the registry's full suite); the frontend must still need no change per indicator (CLAUDE.md §6).
  - Each is a feature for DT11's stack and QB8's ranking; the learn pages say what the evidence is (12-1 momentum and
    the 52-week high have published evidence; the rest describe the trend, the range or the volume).
- **QB7 — Point-in-time fundamentals (DT9, widened).** *Opus 5.5, high.*
  - **Deferred (2026-12-12, the user's decision).** The ratios forecast over months and years, the paper agent trades
    over days and weeks, and QB8 tests every feature and drops those that fail; the earnings dates, the part a short
    horizon uses, already come from LP1 and DT8. The cost is the phase's largest round: a new source, XBRL tag upkeep,
    about 500 companies' filings, the user's name and email in the SEC's User-Agent, and no cover of Tel Aviv
    listings. Back as a round of its own if QB8's forward record shows the features carry information and a slow
    signal is missing, or if the user wants DT9's quarterly report on screen.
  - A provider for SEC EDGAR's XBRL company facts (`data.sec.gov`, 10 requests a second, a User-Agent with the
    user's name and email kept in `.env`): one company-facts file per company of QB4's research universe (about
    500 requests, about a minute at the limit), in the background; the full bulk `companyfacts.zip` is not needed.
  - Each fact stored with `filed`, `accn`, `form`, `fy` and `fp`; the **first-filed** value per (concept, period) is
    what was known, from `filed` + 1 day. The Frames API is not used (it returns restated values).
  - DT9's report: revenue, gross, operating and net margins, net income and diluted EPS by quarter against the same
    quarter a year before, TTM, a derived Q4 marked as such, a one-off flag, banks without a gross margin; the next
    report's date from the filings beside the hand-typed one (DT8).
  - Ratios for QB8: GP/A (Novy-Marx), E/P, B/M (with ChartLab's prices), asset growth.
  - Ideas from: `edgartools` (MIT). Risks: XBRL tags that change between filers and years, about 15 years of history.
- **QB8 — Ranking across symbols for the agent.** *Opus 5.5, high.*
  - Each feature (QB1's s-score, QB6's 12-1 momentum and 52-week high; no fundamental ratios, QB7 is deferred) checked
    first: its rank-IC by horizon and its quantile returns net of costs over the universe, through QB3's FDR; a
    feature that fails is not used. On QB4's research universe; while it loads, the screen says how many stocks the test had.
  - A composite of the surviving features ranks the universe; the top candidates each go through DT11's odds, DT4's
    size and DT5's check; the board ranks by calibrated E[R] net of costs and its interval, and QB2's covariance
    limits how many correlated candidates one board takes.
  - Cross-asset regime features from QB4's ETFs, point in time: the TLT/IEF ratio's trend (the curve), the HYG/LQD
    ratio's trend (credit), the dollar (UUP), RSP against SPY (concentration); each a candidate source in DT11's stack,
    kept only if it passes the same out-of-sample test as the others.
  - **Shown only first**, like AG6's meta-label: the tickets do not change until the forward record (AG5) says the
    ranking beats today's (question 7).
  - Ideas from: `alphalens-reloaded` (its rank-IC and quantile analyses, not the package), Jensen, Kelly & Pedersen
    (2023), Chen & Velikov (2023) for the expected size.
- **QB9 — The close.** *Sonnet 5.5, medium.* Learn pages for every method (with the evidence and its decay), the
  guide's chapter, a review of the phase, one combined demo.

## Deferred (the user's filter, 2026-12-10)
Kept for later, each its own round if the user asks for it:

| Idea | Why deferred |
|---|---|
| QB7, point-in-time fundamentals from SEC EDGAR (DT9's report, GP/A, E/P, B/M, asset growth) | Deferred on 2026-12-12 (the user): slow features for a fast agent, and the phase's largest round with a new source; back if QB8's record asks for a slow signal (its plan is kept under QB7 above) |
| A full factor lab (IC decay, turnover, composites over many factors) | QB8 keeps the part the agent needs; worth a round once QB8's record shows the features carry information |
| The academic long-short factors (Fama-French 5 + momentum, Kenneth French's library) | QB5's factor ETFs cover the long-only tilts with no new source |
| US macro from FRED | QB8's cross-asset ETFs cover the curve, credit and the dollar with no new source |
| Lead-lag between stocks (cross-correlation with FDR) | Mostly noise on daily bars |
| Combinatorial purged CV | ChartLab's purged walk-forward covers today's models |
| Pairs with cointegration and two-leg sleeves in the engine | About 0.3 %/month net and shrinking; the engine's largest change |
| MFI, CMF, ROC | Little beyond the indicators kept |
| A LightGBM ranker, DCC, peer momentum, headline sentiment, HMM and GARCH | Optional; new dependencies or unproven edge |

## Not in Phase QB (from the research)
Copula pairs (about 5 bp/month net), deep-learning stat-arb (not reproducible with retail data), reinforcement
learning (FinRL), Qlib, backtrader, vectorbt, `mlfinlab` (proprietary), transfer-entropy and Granger networks on
daily bars, yfinance fundamentals in backtests (not point in time), and any feature sold on its win rate without its
tail.

## Answers (2026-12-11, before QB1)
The user's answers to the questions asked at the start of QB1 (ADR 0142):
- **Regression:** SPY and the sector ETF with SPY taken out of it (orthogonal), so β market is the whole market
  beta and β sector the sector's own part; the residual is the same as the plain two-factor regression's.
- **Data path:** the indicator reads other symbols' bars from QB1 on (`IndicatorSpec.peers`, brought forward from
  QB6); without them its output is NaN, never a guess. The "auto" benchmark is the sector SPDR of the stock's GICS
  sector (`SECTOR_ETFS`); QB4 adds the industry ETFs.
- **Size:** one round, not split.
- **Oracle:** numpy only (an `lstsq` golden per window and exact fractions for the hand vectors); no `statsmodels`.
- **Screen:** a new Residuals tab in the Sectors view, and Settings › Quant.
- **Short side:** in backtests only; a paper account refuses a strategy that goes short on the s-score.

## Answers (2026-12-11, before QB2a)
The user's answers to the questions asked at the start of QB2a (ADR 0143):
- **Oracle:** numpy only, as in QB1; no `skfolio`, `PyPortfolioOpt` or `scipy`.
- **DT5's haircut:** keeps Pearson on returns (question 6).
- **Screen:** a Portfolio tab in Sectors; ERC and HRP also join the paper accounts' weights in Agents.
- **A new account's default:** stays Equal.
- **The mean:** both, Bayes-Stein by default and the sample's, a switch in Settings › Quant.
- **ERC and HRP in the accounts:** their weights add up to the whole equity, like Equal (no target volatility).
- **Size:** one session.

## Answers (2026-12-11, before QB2b)
The user's answers to the questions asked at the start of QB2b:
- **Holdings (question 10):** style analysis only; no issuer's holdings files and no new host (QB4 or later, if
  ever).
- **Agents:** one new weighting for the paper accounts, minimum variance long-only with a cap (fixed constants,
  so a saved account's hash never moves); the default stays Equal. $L_1$, $L_2$ and the turnover cost on the screen
  only.
- **Other risks:** the mean absolute deviation (Konno and Yamazaki 1991) now; the semivariance and CVaR deferred.
- **Screen:** the constrained portfolios join the Portfolio tab; the comparison with an ETF is a new tab in Sectors.
- **Which ETFs:** SPY against the 11 sector ETFs, each sector ETF against its members, QQQ against its members in
  the universe, and the TA-35 against the Tel Aviv shares; each against today's members only (the survivorship
  warning), with the style analysis's $R^2$ saying how much of the ETF they explain.
- **Oracle:** numpy only, as in QB1 and QB2a.
- **Compute:** the screen computes its current settings only (under 200 ms); the grid of (method, window,
  $\lambda$) is a job started by a click, in a worker process, with progress and Cancel, that records the trials and
  stores its result with `computed_at`.

## Answers (2026-12-11, before QB3)
The user's answers to the questions asked at the start of QB3 (ADR 0147):
- **Oracle:** numpy only, as in QB1 to QB2b; no `arch` (it brings `scipy` and `statsmodels` and draws its own
  indices). A scalar-loop golden model on the same bootstrap indices is the exact check.
- **The family:** one scan's run: a sweep's points, one leaderboard run's rows (on each symbol) and one ETF lab
  grid's settings. The trials registry keeps only Sharpes, so it stays DSR's count of $N$ and is not a family.
- **FDR:** Benjamini-Hochberg by default, Benjamini-Yekutieli as a choice in Settings › Quant.
- **The null of each p-value fed to BH:** no better than the benchmark: the stationary bootstrap's p-value of the
  mean excess $\bar d_k$, the same null and the same indices as SPA and StepM (never $1 - \mathrm{DSR}$, which is
  already deflated for $N$).
- **Benchmarks:** buy-and-hold of the symbol on the same bars (Backtest, Leaderboard); in the ETF lab two tests,
  against the ETF and against 1/N.
- **The agent:** marked only, like AG6's meta-label: a ticket shows "Does not survive the family" in words; no
  decision of a paper account changes.
- **The words on each row:** StepM decides "Survives the family" / "Does not survive the family"; BH's q-value and
  SPA's three p-values beside it; "Not tested" without a result, and a stale result marked when its settings moved.
- **Leaderboard:** one test per symbol (the rows against that symbol's buy-and-hold on the same out-of-sample bars);
  a row shows "Survives on k of n symbols".
- **Screens:** Backtest (the sweep beside PBO and DSR, and B4's luck panel), Leaderboard, the ETF lab's grid, and
  Odds (BH over DT11's sources against the constant). Not Setup history or Residuals (no family of p-values there).
- **Defaults (Settings › Quant):** $q = 0.10$, $\alpha = 0.05$, a mean block of a month of bars; the draws and the
  seed are Settings › Calculations' (DEF6), not duplicated.
- **Compute:** the bootstrap's means are one matrix product $\bar D^* = \tfrac1T W D$ ($W$ the counts of each bar in
  each resample), measured at 0.03 s for 400 strategies × 2,520 days × 1,000 draws against 2.9 s for gathering the
  indices; so the sweep computes its family inside its own response (the user's choice after the measurement), and
  the ETF lab inside its existing grid job.
- **Size:** one session.

## Answers (2026-12-11, before QB4)
The user's answers to the questions asked at the start of QB4 (questions 5 and 9 among them):
- **The index's membership (question 5):** the open historical-components CSV on GitHub (`fja05680/sp500`, built
  from Wikipedia's table of changes), kept as a file under `backend/config` and refreshed by a script the user runs;
  its licence is checked at the round's start (if it does not fit, Wikipedia read by a script on the user's machine).
- **Past members:** kept where a provider has their bars; a research run sees each stock only while it was in the
  index, and the share of past members without bars is written beside every universe-wide result.
- **The ETFs (question 9):** all of the ~25 ETFs also join the trading universe, in a group of their own (the chart,
  the watchlists and their intraday bars like every ETF): the trading universe grows to about 125 symbols.
- **The Nasdaq-100 (question 9):** not added; the research universe is the S&P 500 and the ETFs.
- **Depth:** daily bars from 2016 (Alpaca's first day): one crisis (2020) inside, and past members' bars more likely
  to exist.
- **Loading:** on a click (Load), then by itself: after the first load, the research symbols' new daily bars join
  the backfill queue after the trading universe's. Nothing loads before the user decides.
- **The screen:** a new Universe tab in Research: the load's state, Load and a refresh of the membership, and a table
  by sector; QB5 to QB8 read from it.
- **Leaderboard:** not in QB4; QB4 supplies the data only.
- **The source, checked:** `fja05680/sp500` is MIT-licensed (its notice goes to `NOTICE`, beside Wikipedia's
  CC BY-SA, which the data comes from); the history is one row per date with that day's tickers, the current list
  has each member's GICS sector, sub-industry and CIK.
- **Past members' sector:** unknown; they count in index-wide research, not in the sector tables, and their number
  is written beside the table.
- **Load order:** round-robin over the sectors (current members first, then past members), so any partial load is
  balanced; no first stage of 200 and no liquidity ranking (a daily series from 2016 is one call, so the whole
  universe loads in minutes, and nothing measures liquidity before the bars exist).
- **Renamed tickers:** the refresh script on the user's machine reads Alpaca's `name_changes` (the corporate
  actions A4b already reads) and stores a table of old to new tickers in git; a renamed company is one research
  symbol across its names.

## Answers (2026-12-12, before QB5)
The user's answers to the questions asked at the start of QB5 (ADR 0149):
- **Size:** one session, not split.
- **Source:** returns by default; QB1's residuals (SPY and the sector ETF) as a switch in Settings › Quant (a member
  with no sector, such as every past member, has no residual and is left out of that matrix, its count written).
- **Windows:** 504 days for the matrix, the clusters and the map (N/T near 1 with about 500 stocks); 63 days for the
  rolling correlation of a break.
- **A break is measured against** the stock's sector ETF (as QB1's benchmark); a stock with no sector is not checked.
- **Alerts:** one alert on a whole watchlist, a new kind "Correlation break": it fires once for each stock of the list
  that enters a break, and again only after the stock is back in its range.
- **How strict:** one-sided (a fall below the range only), 95 % coverage, and Benjamini-Hochberg over the scan's
  conformal p-values with Settings › Quant's $q$ (as QB3); the screen also marks the stocks outside the range that do
  not pass BH.
- **When it runs:** by itself once a day, when the day's daily bars are cached, and by a click (Recompute); a job in a
  worker process with progress and Cancel; the screen shows when it was computed.
- **Partial history:** the members of the index on the window's last day (point in time, by the stays) with bars on
  at least 95 % of the window's sessions; a missing day's standardised return is 0 (the matrix stays positive
  semi-definite); the count left out is written.
- **Screen:** a new Relations tab in the Sectors view (the map, the clusters, the breaks and a stock's factor
  exposure); a strategy's exposure in the Backtest's results, a paper account's in its detail in Agents.
- **Factor targets:** all three: a stock, a strategy (its backtest's daily returns) and a paper account (its returns
  in dollars, before the ₪ rate).
- **Factors:** SPY, and each factor ETF less SPY (MTUM−SPY, QUAL−SPY, VLUE−SPY, USMV−SPY, IWM−SPY): the market beta
  and the tilts beyond the market.
- **Oracle:** numpy only, as in QB1 to QB4 (scipy and statsmodels are not installed): scalar-loop golden models and
  hand vectors in exact fractions.
- **The map's 50 nodes:** a chosen group (a watchlist, a sector, a cluster, or the trading universe's stocks), its own
  tree on the denoised matrix; a group above the setting keeps the nodes with the most edges in the group's tree.

## Answers (2026-12-12, before QB6)
The user's answers to the questions asked at the start of QB6 (ADR 0152):
- **Anchored VWAP:** an indicator (`avwap`) with an anchor param of a new generic type, a time, plus a tool in the
  drawing toolbar: a click on a bar adds the indicator anchored there; the settings panel shows the anchor as a date
  (and time) and can pick it again on the chart. One generic frontend change (`ParamType` "time"), in the ADR.
- **The benchmark picker:** an `enum` param of "auto" and every symbol of the trading universe (with its name as the
  label); no frontend change.
- **"auto":** a US stock's sector ETF (`benchmark_of`); SPY for every other symbol in dollars (an ETF, an index); a
  symbol in shekels or a crypto has no value (NaN) until a benchmark is chosen.
- **Shape:** three indicators, each in its own pane: rolling beta, rolling correlation, relative strength. RS is the
  plain ratio $P/B$ (not rebased, so it does not depend on where the loaded history starts); a `show` param switches
  it to its slope (the change of the least-squares line through $\ln(P/B)$ over 63 bars, as in Sectors).
- **The squeeze:** inside the Keltner indicator, against the channel on the screen: TradingView's Keltner defaults
  (EMA 20, ATR 10, ×2), a "Mark squeeze" switch (on by default) and the Bollinger Bands' length and multiplier (20,
  2); the squeeze's bars are shaded in the chart's background, as the regime is.
- **RVOL:** by bar only: a bar's volume over the mean volume of the same time of day in the previous $N$ sessions
  ($N = 20$, the day itself left out), a level at 1. On daily and longer bars each bar is its own slot, so it is the
  volume over the mean of the previous $N$ bars.
- **12-1 momentum and the 52-week high on other intervals:** their lengths are params in bars (252 and 21; 252),
  computed on the chart's bars; the learn pages say the evidence is on daily bars.
- **Beta and correlation:** log returns (as QB1 and Sectors), a window of 60 bars by default.
- **The 52-week high:** both, by a param: the closes' high (default, George & Hwang) or the bars' highs.
- **Category:** a new one, "Versus a benchmark", for beta, correlation and RS; ADX and the momentum features join
  Oscillators, Supertrend and Keltner Bands & channels, RVOL and anchored VWAP Volume.
- **Supertrend:** a two-coloured line only (TradingView's defaults: ATR 10 by RMA, factor 3, hl2): green below the
  price in an up trend, red above it in a down trend; no flip markers.

## Answers (2026-12-12, before QB8)
The user's answers to the questions asked at the start of QB8 (ADR 0155):
- **Size:** one round, not split into QB8a and QB8b.
- **Candidates:** the board's candidates are the trading universe's US stocks only (live prices, the measured
  spread); the research universe (all of the S&P 500, point in time) is where the features are tested.
- **Horizons:** 1, 5, 10 and 21 trading days, a setting; the board is built on 10 days (a setting), and its
  composite reads only the features that pass the FDR at that horizon. With none, the board is empty and says so.
- **Features:** QB1's s-score, QB6's 12-1 momentum and 52-week high, and the rolling beta against SPY (the
  low-beta anomaly): 4 features × 4 horizons = 16 hypotheses in one family.
- **Rank-IC:** each day's Spearman correlation (average ranks for ties) between a feature and the forward return,
  averaged over the days, with a Newey-West t-statistic (at least $h - 1$ lags, for the overlap); a day with
  under 30 stocks that have both values does not count (a setting). The p-value is two-sided.
- **The composite:** equal weights on cross-sectional z-scores of each surviving feature's ranks, each signed by its
  IC; no fitted weights.
- **Correlated candidates:** a pairwise limit on QB2a's Ledoit-Wolf correlation: in the board's order, a candidate is
  taken only if its correlation with each one already taken is under 0.7; at most 10 candidates (both settings).
- **Costs:** 10 bps a side for a symbol without a measured spread (a setting).
- **Regime:** all four (TLT/IEF, HYG/LQD, UUP, RSP/SPY) as candidate sources in QB8's own stack of DT11's sources,
  each the 63-day change of the log ratio (a setting); a source stays only if it beats the constant out of sample
  after the sources' FDR, else its weight is 0 and the screen says so. DT11's own `/api/odds` does not change.
- **When:** by itself once a day after the day's daily bars are cached (as QB5), or when Settings > Quant changes;
  and by a click (Recompute): a job in a worker process with progress and Cancel.
- **Screen:** a new Ranking tab in Agents.
- **The agent (question 7):** shown only, like AG6's meta-label: no ticket and no paper account changes. Each night's
  board is kept, and its forward record says whether the ranking beats the alternative.
- **The candidate's plan for DT11:** long, entry at the last close, stop $1\sigma\sqrt h$ below it and target
  $1.5\sigma\sqrt h$ above it ($\sigma$ DT1's daily volatility at the close; both multiples settings). The user first
  chose $\pm 1\sigma\sqrt h$; 1.5 because DT4 and DT5 refuse a reward:risk under Settings > Day trading's 1.5.
- **DT4 and DT5:** on Settings > Day trading's account and today's entries (read only).
- **The gate, changed after the code review (2026-12-12):** with BH over 16 pairs, likely no feature passes on real
  data. Asked how to handle it, the user chose one pre-registered composite (recommended) over changing only the
  settings (fewer horizons, a larger q) or an unvetted "to study" tier: each feature gets a direction set before the
  data from the literature (a low s-score, high momentum, near the 52-week high, a low beta rank higher); their
  equal-weight signed z-scores are tested one-sided at each horizon, BH over the composite's own horizons, and the
  composite (all four) ranks the board when it passes at the board's horizon. Each feature alone is still tested
  (two-sided, BH over 16) as information. This replaces "the features that pass, signed by their IC" above.

## Answers (2026-12-12, before QB9)
The user's answers to the questions asked at the start of QB9 (the close):
- **A finding that changes an existing number** (a result of QB1 to QB8): recorded in `docs/QB_REVIEW.md` with its
  failure scenario and the proposed fix, and moved to a follow-up round (QB10, as DT17 followed DT16); QB9 changes no
  number. Every finding that changes no number is fixed in QB9.
- **Evidence on the learn pages:** the studies' numbers too (effect size, years, markets, the decay after publication,
  e.g. McLean and Pontiff 2016), each with its source; a number that could not be checked against its source is
  marked so, or left out.
- **The guide:** an entry section "Quant: where to start" at the head of the Research chapter (as DT16's "Day
  trading: where to start" in the desk chapter), in the natural order: the research universe, Relations, the ETF lab,
  Ranking; with how to read the verdicts (Passes, Fails, Not tested, q, BH against BY). The existing sections stay.
- **The combined demo** replaces the nine QB paths in `HANDOFF.md` (steps 690 to 856); the old paths move as they are
  to the end of `docs/history/handoff-log.md`, as in DT16. The LP and DT17 paths between them stay.
- **Real data:** yes, at the end of the round: PowerShell commands for one Relations run and one Ranking run on the
  user's research universe; `QB_REVIEW.md` has a "Real data" section that waits for the output.
- **QB6's ten indicator pages** take the uniform QB template as well (a test enforces the order on every QB page); a
  page with no published evidence says so in its Evidence section.
- **QB4** gets a learn page of its own, `research-universe`.

## Answers (2026-12-13, before QB10)
The user's decisions on the review's QB-D items (`docs/QB_REVIEW.md`), asked at the start of QB10. Each "fix" changes
a number on the screen; each "keep" is documented as kept.
- **Ranking:** fix QB-D1 (two columns, gross hi − lo and net hi − lo after each stock's cost, in the direction set in
  advance for each feature and for the composite), QB-D2 (each stock pays its measured B3 spread where it has one;
  Cost a side only for a stock without one) and QB-D5 (each board is stored with its own cost, and the forward record
  uses it). Keep QB-D3.
- **Relations:** fix QB-D6 (the residuals read Settings › Quant's regression window, which joins the stale flag),
  QB-D7 (the 95% rule counts bars present out of the trading days) and QB-D9 (the factor card resolves a stock of the
  research universe too). Keep QB-D23.
- **Data and skills:** fix QB-D8 (research members are read again after each close, not once per app run), QB-D4
  (`/chartlab-odds` and `/chartlab-why` send Settings › Quant as the screen does) and QB-D25 (the board uses finished
  bars only). Keep QB-D10.
- **Residuals and strategies:** fix QB-D12 (the cumulative residual shows a gap and carries on from its last value),
  QB-D15 (the family's short side mirrors the long side at every point), QB-D16 (a 1% yearly borrow is the default for
  s-score shorts on the Strategy tab, as on the leaderboard) and QB-D24 (a NaN Sharpe reads "Not enough data").
- **ETF lab and Portfolio:** fix QB-D18 (a book that reaches zero ends that day at −100% and stays flat; its row reads
  "Ruined"), QB-D19 (the grid also stores each setting's Sharpe over the screen's span, and the screen's deflated
  Sharpe takes its variance from there) and QB-D21 (the labs use Settings › Backtests' commission and slippage, and
  short legs pay a yearly borrow). Keep QB-D20.
- **QB-D11:** align by day and week: daily and longer bars are matched by their date in their exchange, weekly bars by
  ISO week, crypto against SPY on SPY's trading days only. The golden model's function stays; the alignment is a new
  step with its own harness (as in DT16).
- **QB-D13:** daily bars always: the residual source computes the s-score on closed daily bars (up to the day before)
  on an intraday plan too, as ADR 0142 says.
- **QB-D14:** keep the sector: 'auto' stays the sector SPDR, an industry ETF is picked by hand; ADR 0142 is corrected.
- **Asked after QB10 closed (2026-12-13, QB10c):**
  - **QB-D17:** drop TA35 (a price-only index) from its group's set: Portfolio's Tel Aviv 35 set holds the shares only,
    and the ETF lab lists no lab whose yardstick is a price-only index (TA35 against Tel Aviv 35 goes).
  - **QB-D22:** with "Add the other markets' indexes", a shekel series is put in dollars before the covariance (the
    app's one rate, DEF5, the last one published before each day, as LP7's pairs).
  - **QB-D26:** split the rows: the regime sources are chosen on the earlier half of the first walk's out-of-sample
    rows (only rows whose label is known before the later half starts), and "beats the base rate" and the skill are
    judged on the later half only.
  - **QB-D27:** keep the entries and say so on the board: the plan enters at the as-of close, the IC tests and the
    forward record at the next close.
  - QB-26 (a Residuals cache) was not asked and stays open.

## Questions still open (asked before QB1)
1. **When:** after DEF11 and DT16, or now beside them?
2. **Dependencies:** `statsmodels`, `skfolio` and `arch` as dev-only test oracles (like TA-Lib)? Or numpy-only oracles?
   (QB1: numpy only.)
3. **Where on screen:** a "Relations" tab in the Sectors view, a group in Research, or a view of its own? (QB1: a
   Residuals tab in Sectors.)
4. **SEC EDGAR (QB7):** yes, no or later? This would answer DT_PLAN's question 9 and replace DT9. (Answered on
   2026-12-12: later; QB7 is deferred.)
5. **The index's membership (QB4):** which source of the S&P 500's past members, and keep past members' bars where
   a provider has them?
6. **The correlated-loss haircut (DT5):** keep Pearson on returns, or read QB2's shrunk correlation? (Answered
   before QB2a: Pearson.)
7. **The agent:** QB8's ranking shown only until the forward record supports it, or used at once? (Answered
   before QB8: shown only.)
8. **Short legs:** QB1's short side in backtests only, or also in paper accounts (borrow modelled)? (Answered:
   backtests only.)
9. **The ETFs and the Nasdaq-100 (QB4):** which of the ~25 ETFs also join the trading universe (the chart and the
   watchlists)? Add the Nasdaq-100's US members outside the S&P 500?
10. **Holdings (QB2b):** read an ETF's real weights from its issuer's holdings files (a new host), or stay with
    style analysis and the sector ETFs? (Answered before QB2b: style analysis only.)
