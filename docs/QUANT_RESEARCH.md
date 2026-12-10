# Quant Research: relationships between stocks, fundamentals, and what is worth adding

> Status: research only, verified **2026-12-10**. No code was changed. Repo stars, licences and release dates were
> read from github.com and pypi.org on that day; paper figures come from the papers' abstracts or published summaries,
> and figures marked *(unverified)* could not be checked against the full text. Re-verify before relying on any of
> them in code.

The question: should ChartLab grow a bot that uses fundamental and mathematical analysis, finds relationships between
stocks, and proposes positions "with a high probability of maximum profit"? Which published methods and open-source
repos are worth taking ideas or algorithms from, and what would they add to what ChartLab already has?

## 1. The short answer

- ChartLab's **evaluation layer is already stronger than almost every open-source trading repo**: deflated Sharpe,
  PBO via CSCV, a global trial registry, purged and embargoed walk-forward, stationary block bootstrap, calibrated
  stacked odds, split conformal ranges and a meta-label filter. Most GitHub "trading bots" have none of this. Do not
  replace it with a framework (Qlib, FinRL, vectorbt, backtrader); **feed it new signals instead**.
- What ChartLab lacks is **inputs**, not statistics: no fundamentals, no cross-asset econometrics (cointegration,
  residuals against a factor, beta, PCA), no covariance-based portfolio, and a fixed universe of 67 stocks.
- The published evidence for the "relationship" strategies is **modest after costs and decaying**: simple pairs trading
  earns roughly 0.3%/month net and has been shrinking since 2009; customer-supplier momentum turned negative after
  publication; deep-learning stat-arb is not reproducible with retail data. The real added value is a set of weak,
  honest signals combined through the existing odds stack, plus better portfolio risk, not a "high win-rate" engine.
- "High probability of profit" is the wrong objective. Mean-reversion trades win often and lose big (the Aug 2007
  quant unwind, Khandani & Lo). Rank on calibrated **E[R] after costs** and its interval, which ChartLab already does
  for single-symbol plans.

## 2. What exists today (from the code, 2026-12-10)

| Area | In ChartLab | Missing |
|---|---|---|
| Data | Bars from Yahoo, Tiingo, Alpaca (SIP intraday, quotes, trades, auctions, halts); Bank of Israel macro; headline counts and keyword tags | **Any fundamentals** (DT9 deferred); US macro (FRED); sentiment; point-in-time universe |
| Universe | `backend/config/universe.toml`: 100 symbols, 67 stocks with a GICS sector (6–10 per sector) | Breadth for cross-sectional work (S&P 500 or Russell 1000) |
| Relationships | `analysis/sectors.py`: Pearson correlation, rolling correlation, relative strength and its slope, RRG-style rotation, breadth; `position_size.py`: correlated-loss haircut | Cointegration (Engle-Granger, Johansen), spread z-score and OU half-life, hedge ratio (rolling OLS, Kalman), market and sector beta, residual returns, PCA factors, lead-lag, clustering, denoised correlation |
| Forecasting and odds | F1 OLS/ridge multi-horizon forecast; HAR and HAR-RV volatility; variance-ratio and DFA regime; trade-plan FHS with Brownian bridge; DT11 stacked logistic + isotonic/Platt; split conformal; AG6 meta-labeling (Bayesian logistic, P-spline GAM) | Cross-sectional models (rank by factor scores); a pair or residual source in the DT11 stack |
| Backtest rigor | Costs incl. measured spread and borrow; PSR, DSR, MinTRL, PBO/CSCV, trade and block bootstrap, trial registry, anchored walk-forward, holdout, luck check on shuffled copies | Two-leg (pair) sleeves in the engine; family-wise tests across many candidates (White RC, Hansen SPA, Romano-Wolf, BH-FDR); combinatorial purged CV for strategies |
| Portfolio | 1/N, fixed, inverse-volatility ("risk parity" assuming full correlation); exposure, per-symbol and drawdown limits; fractional Kelly from the lower Wilson bound | Covariance estimation (Ledoit-Wolf), true ERC risk parity, HRP, portfolio VaR/ES and component VaR |
| Agent | Tickets per (strategy, symbol), ranked by EV; meta-label shown only | Ranking across symbols; any relationship-aware candidate selection |

Constraints that shape any addition (CLAUDE.md): paper-only agent, no broker or order routing; every indicator treated
like a DUT with a golden model and a no-lookahead property test; tests never hit the network; no scipy, statsmodels,
scikit-learn or arch at runtime today (Windows Smart App Control and "ask before a heavy dependency"); every feature
gets an ADR.

## 3. Methods and repos, with the evidence

### 3.1 Pairs and stat-arb

| Method | Math | Net evidence | Verdict |
|---|---|---|---|
| Distance (Gatev, Goetzmann & Rouwenhorst 2006) | Normalised prices, pick min Σ(Pᵢ−Pⱼ)², open at 2σ | ~11%/yr 1962–2002 gross, falling; Do & Faff (2010): 0.86 → 0.37%/month | Baseline only |
| Cointegration (Engle-Granger, Johansen) | ADF on s = y − βx; Johansen for baskets | Rad, Low & Faff (2016), US 1962–2014: ~33 bp/month after costs; trades much rarer since 2009 | Worth a paper experiment with strict controls |
| OU half-life, Bertram / Leung-Li bands | dS = κ(θ−S)dt + σdW; half-life = −ln2/λ | Tunes entries and exits, creates no edge | Use as a filter (2–30 days) |
| Kalman hedge ratio | βₜ random walk, yₜ = αₜ + βₜxₜ + v | Thin; most papers ignore costs; can hide a breaking spread | Compare against rolling OLS, do not assume it wins |
| Copula pairs | Trade extremes of P(U≤u \| V=v) | ~5 bp/month after costs (Rad et al.) | Skip |
| Residual mean reversion (Avellaneda & Lee 2010) | Rᵢ = βᵢ·F + εᵢ (sector ETF + SPY or PCA); OU s-score on Σε; open at \|s\| > 1.25 | Sharpe 1.44 (1997–2007), 0.9 in 2003–07, falling; no post-2010 after-cost replication found | **Best fit for ChartLab**: uses the sectors and ETFs it already has |
| Deep-learning stat-arb (Guijarro-Ordonez, Pelger & Zanotti, Mgmt Sci 2026) | CNN+transformer on factor residuals, Sharpe-maximising policy | Claims net profitability on ~550 large caps with CRSP-grade data | Not reproducible with retail data; skip |

Repos: `statsmodels` (BSD-3, `coint`, `coint_johansen`, `grangercausalitytests`) as the reference;
`hudson-and-thames/arbitragelab` (BSD-3, open source, dormant since May 2024, hard-pins pandas 2.0 and TensorFlow, so
**read or copy modules, do not install**); `pykalman` (BSD-3, revived, v0.11.2 Jan 2026); `bashtage/arch` (NCSA, v9.0.0
Nov 2026: Engle-Granger and Phillips-Ouliaris tests). No well-maintained standalone pairs repo was found; most are
notebooks that fail walk-forward.

### 3.2 Lead-lag, causality, networks

- Granger causality, transfer entropy and lead-lag networks (Bennett, Cucuringu & Reinert 2022) report significant
  daily lead-lag clusters, but testing N² pairs mostly mines noise without Benjamini-Hochberg control; net-of-cost
  figures *(unverified)*. Repos: `jakobrunge/tigramite` (GPL-3, PCMCI), `pwollstadt/IDTxl` (GPL-3). Verdict: low
  priority for daily bars.
- Correlation structure (Mantegna MST, hierarchical clustering, Marchenko-Pastur denoising, graphical lasso, DCC-GARCH):
  **risk and peer-selection tools, not alpha**. They build cleaner peer baskets for 3.1 and improve the correlated-entries
  check. Best single repo: `skfolio` (BSD-3, v1.15.10 Dec 2026: denoising, GraphicalLassoCV, Ledoit-Wolf, HRP/HERC/NCO,
  `CombinatorialPurgedCV`).

### 3.3 Momentum spillovers ("connected firms")

| Signal | Published | After publication |
|---|---|---|
| Industry momentum (Moskowitz-Grinblatt 1999) | Explains much of stock momentum | Stops working around 2000 (Ehsani & Linnainmaa) |
| Customer-supplier (Cohen-Frazzini 2008) | 1.55%/month long-short | Negative 2005–2018 (Pinchuk 2023) |
| Technological links (Lee et al. 2019) | 117 bp/month EW, 69 bp VW | No post-publication study found |
| Shared analyst coverage (Ali-Hirshleifer 2020) | 1.68%/month, subsumes the others | No post-publication study found |

The link data (Compustat segments, patents, I/B/E/S) is not available to ChartLab. Practical proxies: peers from
clusters of residual correlations, Hoberg-Phillips TNIC peers (free), 10-K "major customer" text. Use peer-basket
returns as **features** in the DT11 stack, not as a standalone strategy. `OpenSourceAP/CrossSection` (GPL-2.0) publishes
signal returns to check decay without WRDS.

### 3.4 Fundamentals

- Evidence: McLean & Pontiff (2016): anomaly returns ~58% lower after publication *(figure unverified)*; Hou, Xue &
  Zhang (2020): most of 452 anomalies fail with microcaps controlled; Jensen, Kelly & Pedersen (2023): most factors
  replicate as 13 themes; **Chen & Velikov (2023): after costs and decay the average anomaly nets ~4 bp/month, the best
  ~10, combinations ~20**. Harvey, Liu & Zhu: a new factor needs t > 3.
- What plausibly survives in large and mid caps: slow composites of value, gross profitability (Novy-Marx GP/A), low
  asset growth and 12-1 momentum, rebalanced monthly or quarterly. Small premium, long droughts, ~55% monthly hit rate
  *(estimate)*. Weak alone in large caps: PEAD (gone 2001–2006 per Martineau 2022, disputed since), Piotroski F-score,
  accruals. Altman Z is a distress filter, not alpha.
- Data: **SEC EDGAR XBRL companyfacts** (free, User-Agent required, 10 req/s, bulk `companyfacts.zip`). Each fact
  carries `filed`, `accn`, `form`, `fy`/`fp`: keep the **first-filed** value per (concept, period), known from `filed`
  + 1 day, to avoid restatement lookahead. The Frames API returns the latest value and leaks restatements. History from
  ~2009–2011. `dgunning/edgartools` (MIT, very active) parses statements. Tiingo Fundamentals (paid add-on) advertises
  point-in-time as-reported data. yfinance fundamentals cover ~4–5 periods and are not point-in-time: screening only.
- Free FF5 + momentum factor returns from the Kenneth French library allow **attribution today**, with no fundamentals:
  regress each leaderboard strategy on them to see whether its alpha is factor exposure.

### 3.5 Machine learning

Gu, Kelly & Xiu (2020): trees and nets beat linear models, monthly OOS R² ≈ 0.4% *(unverified)*. Avramov, Cheng &
Metzker (2023): the profits come mostly from microcaps and hard-to-arbitrage stocks, and are largely insignificant after
costs. Expect a LightGBM cross-sectional ranker on large caps to reach a rank-IC of ~0.02–0.05 *(estimate)*. Reference:
`stefan-jansen/machine-learning-for-trading` (MIT, 3rd edition). Build only after fundamentals and the factor lab exist.

### 3.6 Overfitting guards and portfolio

- Already in ChartLab: DSR, PBO/CSCV, purged walk-forward. Worth adding for any search over many pairs or features:
  Hansen SPA and Romano-Wolf StepM (`arch` has both), Benjamini-Hochberg FDR, combinatorial purged CV. `mlfinlab` is
  proprietary; `pypbo` is AGPL and dormant (reimplement, ~60 lines).
- Portfolio: equal weight is hard to beat (DeMiguel et al. 2009), so use Ledoit-Wolf shrinkage + HRP or true ERC
  rather than mean-variance. Real-time volatility targeting does not beat unmanaged strategies on average (Cederburg
  et al. 2020): keep it as risk control. Cap Kelly at 0.25–0.5 with estimated edges, which ChartLab already does.
  Libraries: `skfolio` (best fit), `Riskfolio-Lib` (BSD-3, cvxpy-heavy), `PyPortfolioOpt` (MIT, slower cadence).

### 3.7 Frameworks: take ideas, not dependencies

| Repo | Status 2026-12 | Use for ChartLab |
|---|---|---|
| microsoft/qlib (MIT, 51k★) | Slowing; official dataset disabled; China-centric; Alpha158 is price-volume | Skip |
| FinRL (MIT, 17k★) | Self-described educational, no performance claims | Skip |
| vectorbt (Apache + Commons Clause) | Community edition of a paid PRO | Skip |
| backtrader (GPL-3) | Stalled | Skip |
| alphalens-reloaded (Apache-2.0) | Fixes only | Copy the analyses (rank-IC by horizon, quantile returns, turnover, IC decay), ~200 lines |
| NautilusTrader, Lean | Active, event-driven, live trading | More than a paper-only platform needs |

## 4. Recommended additions, ranked by value for effort

All of these fit the project's rules if written in numpy (as ChartLab already does for IRLS, PAVA, GPD) with
`statsmodels`/`skfolio` as **dev-only test oracles**, the way TA-Lib is used for the indicators.

1. **Residual and beta engine (S–M).** β to SPY and to the sector ETF by rolling OLS, residual returns, the
   Avellaneda-Lee OU s-score and half-life. New indicator(s) with golden models and no-lookahead tests, a new family in
   `backtest/families.py`, and a new source in the DT11 odds stack. Uses only data ChartLab has. Expected: a candidate
   generator with honest net Sharpe well below 1, plus beta for risk.
2. **Covariance and portfolio risk (M).** Ledoit-Wolf shrinkage, true ERC risk parity or HRP in
   `backtest/portfolio.py`, portfolio VaR/ES and component VaR, and a correlation-cluster view on the Sectors page.
   Fixes the "assumes full correlation" simplification; it improves every existing strategy, not just new ones.
3. **Point-in-time EDGAR fundamentals (M–L).** DT9 widened: first-filed values keyed on `filed`, a provider with
   fixtures and the SEC rate limit, plus an alphalens-style factor lab (GP/A, B/M, E/P, asset growth, 12-1 momentum)
   and French-library attribution of the leaderboard. Needs a wider universe (S&P 500) to mean anything
   cross-sectionally; survivorship stays a limit because delisted tickers' bars are hard to get.
4. **Pairs as a paper experiment (M–L).** Engle-Granger within a sector, rolling OLS vs Kalman β, two-leg sleeves in
   the engine with borrow on the short leg, formation/trading split, time and divergence stops, and BH-FDR over all
   pairs tested logged in the trial registry. With 6–10 stocks per sector the candidate set is ~300 pairs.
5. **Family-wise tests (S).** SPA/StepM and BH-FDR for the leaderboard and any scan over many candidates.
6. **Later, only after 1–5:** peer-momentum features, a LightGBM ranker, DCC correlation regimes.

Not worth adding: copula pairs, deep-learning stat-arb, RL agents, Granger/transfer-entropy networks on daily bars,
Qlib, mlfinlab, yfinance fundamentals in backtests, and any feature sold on its win rate without its tail.

## 5. Open questions for the user

- Widen the universe beyond the 67 stocks of `universe.toml` (needed for items 3 and 4)?
- Allow `statsmodels`/`skfolio` as dev-only test oracles, or runtime dependencies if Smart App Control accepts them?
- Fundamentals: free EDGAR only, or a paid point-in-time source (Tiingo Fundamentals)?

## Sources

Papers: Gatev et al. https://nber.org/papers/w7032 · Do & Faff 2010 https://ideas.repec.org/a/taf/ufajxx/v66y2010i4p83-95.html ·
Rad, Low & Faff 2016 https://econpapers.repec.org/RePEc:taf:quantf:v:16:y:2016:i:10:p:1541-1558 ·
Krauss 2017 https://econpapers.repec.org/RePEc:bla:jecsur:v:31:y:2017:i:2:p:513-545 ·
Avellaneda & Lee https://ideas.repec.org/a/taf/quantf/v10y2010i7p761-782.html ·
Guijarro-Ordonez et al. https://pubsonline.informs.org/doi/10.1287/mnsc.2022.03132 ·
Bennett et al. https://econpapers.repec.org/paper/arxpapers/2201.08283.htm ·
Khandani & Lo https://nber.org/system/files/working_papers/w14465/w14465.pdf ·
Ehsani & Linnainmaa https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2018/03/Juhani.pdf ·
Pinchuk https://ideas.repec.org/p/arx/papers/2301.11394.html ·
Lee et al. 2019 https://econpapers.repec.org/RePEc:eee:jfinec:v:132:y:2019:i:3:p:76-96 ·
Ali & Hirshleifer https://www.nber.org/papers/w25201 ·
McLean & Pontiff https://econpapers.repec.org/RePEc:bla:jfinan:v:71:y:2016:i:1:p:5-32 ·
Hou, Xue & Zhang https://www.nber.org/papers/w23394 · Jensen, Kelly & Pedersen https://www.nber.org/papers/w28432 ·
Chen & Velikov https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/zeroing-in-on-the-expected-returns-of-anomalies/945133D5A3ECEEAF466AEE91551FD225 ·
Harvey, Liu & Zhu https://www.nber.org/papers/w20592 · Martineau https://cfr.ivo-welch.info/published/papers/martineau2021rest.pdf ·
Gu, Kelly & Xiu https://www.nber.org/papers/w25398 · Avramov et al. https://papers.ssrn.com/abstract=3450322 ·
Cederburg et al. https://www.lehigh.edu/~xuy219/research/COWY.pdf

Data: https://www.sec.gov/search-filings/edgar-application-programming-interfaces ·
https://api.tiingo.com/products/fundamental-data-api

Repos: https://github.com/statsmodels/statsmodels · https://github.com/hudson-and-thames/arbitragelab ·
https://github.com/pykalman/pykalman · https://github.com/bashtage/arch · https://github.com/skfolio/skfolio ·
https://github.com/dcajasn/Riskfolio-Lib · https://github.com/robertmartin8/PyPortfolioOpt ·
https://github.com/dgunning/edgartools · https://github.com/stefan-jansen/alphalens-reloaded ·
https://github.com/stefan-jansen/machine-learning-for-trading · https://github.com/OpenSourceAP/CrossSection ·
https://github.com/jakobrunge/tigramite · https://github.com/gregzanotti/dlsa-public · https://github.com/microsoft/qlib
