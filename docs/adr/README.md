# Architecture Decision Records

Format: Context → Decision → Consequences → Alternatives considered. One decision per file, numbered, never
rewritten after acceptance — supersede with a new ADR instead. A later ADR that changes part of an
earlier one is listed in the earlier one's status ("amended by"); none has been superseded whole so far.

| # | Title | Status |
|---|---|---|
| [0001](0001-stack.md) | Technology stack | Accepted |
| [0002](0002-charting-library.md) | Charting library: Lightweight Charts v5 | Accepted |
| [0003](0003-indicators-in-backend.md) | Indicators computed in the Python backend | Accepted |
| [0004](0004-own-drawing-framework.md) | Own drawing framework on v5 primitives | Accepted |
| [0005](0005-bar-cache-format.md) | Bar cache in SQLite | Accepted |
| [0006](0006-default-data-provider.md) | yfinance default, Tiingo fallback, fixtures offline | Accepted |
| [0007](0007-styling.md) | Styling: CSS Modules + CSS custom properties | Accepted |
| [0008](0008-openapi-typescript.md) | TypeScript API types generated with openapi-typescript | Accepted |
| [0009](0009-learn-markdown-katex.md) | Learn pages: Markdown + KaTeX via react-markdown | Accepted |
| [0010](0010-ohlc-forecast.md) | OHLC forecast: direct multi-horizon regressions, empirical joint distribution | Accepted |
| [0011](0011-volatility-engine.md) | Volatility engine: OHLC estimators, counted bars per year and the volatility cone | Accepted; amended by ADR [0058](0058-review3-v2-fixes.md) |
| [0012](0012-trade-plan.md) | Trade plan: chances from normalised historical paths, with the exact Brownian bridge | Accepted |
| [0013](0013-value-at-risk.md) | VaR and ES: standardised real h-bar returns, four methods, backtests with simulated p-values | Accepted |
| [0014](0014-market-regime.md) | Market regime: Chow–Denning variance ratios with a wild bootstrap, DFA, and a background tint | Accepted |
| [0015](0015-appearance.md) | Appearance: theme presets, a transparent chart over a static backdrop | Accepted; amended by ADR [0063](0063-review3-v6-accessibility.md) |
| [0016](0016-chart-tools.md) | Chart tools: compare, patterns, icons, eraser, zoom box, forecast pointer | Accepted |
| [0017](0017-minute-intervals.md) | Minute intervals: base intervals, resampled ones, accumulated history | Accepted |
| [0018](0018-macro-series.md) | Macro series from the Bank of Israel | Accepted |
| [0019](0019-planner-market-account.md) | The planner's market account and fill model | Accepted; amended by ADR [0057](0057-review3-v1b-fixes.md) |
| [0020](0020-planner-mortgage-apartment.md) | The planner's mortgage and apartment | Accepted |
| [0021](0021-planner-scenarios.md) | The planner's scenarios: two options on the same money | Accepted |
| [0022](0022-planner-simulation.md) | The planner's simulation: worlds, block bootstrap and the risk metrics | Accepted |
| [0023](0023-planner-explain.md) | The planner's layer 3: what the answer depends on | Accepted |
| [0024](0024-planner-two-options.md) | The planner's two options, saved scenarios and CSV | Accepted |
| [0025](0025-planner-learn-pages.md) | The planner's learn pages, their notation and the rate stress test | Accepted |
| [0026](0026-planner-withdrawals.md) | The planner's withdrawals: one lot, a cost share, and a month as one event | Accepted |
| [0027](0027-planner-withdrawals-apartment.md) | An owned apartment in a withdrawal plan: cash only, through `run_home` | Accepted |
| [0028](0028-planner-withdrawals-many.md) | A withdrawal plan over many realizations: one engine, a batch at a time | Accepted |
| [0029](0029-planner-withdrawals-lots.md) | Known lots in a withdrawal plan, and two plans side by side | Accepted |
| [0030](0030-planner-withdrawal-learn-pages.md) | The learn pages of the withdrawals, saved scenarios with them, and the Withdraw tab's polish | Accepted |
| [0031](0031-synthetic-symbols.md) | Synthetic symbols: definitions, hourly generation, and a symbol like any other | Accepted |
| [0032](0032-synthetic-dwelling-symbols.md) | Dwelling prices as a synthetic symbol, and two kinds of definition | Accepted |
| [0033](0033-synthetic-parametric-symbols.md) | A parametric synthetic symbol: the user's statistics and distribution | Accepted |
| [0034](0034-synthetic-shuffled-copies.md) | A shuffled copy of a market symbol | Accepted |
| [0035](0035-open-completions.md) | The open completions of Phases H and J (K4) | Accepted |
| [0036](0036-strategy-model-and-signals.md) | Trader profiles, the strategy model and causal signals (B0) | Accepted; amended by ADR [0053](0053-review3-v1a-fixes.md) |
| [0037](0037-backtest-engine.md) | The backtest engine: fills, exits, decisions and metrics (B1) | Accepted; amended by ADR [0053](0053-review3-v1a-fixes.md), [0054](0054-review3-v1a-fixes-part-two.md) |
| [0038](0038-calendar-and-same-bar-fills.md) | The calendar indicator, `eq` and `in`, same-bar fills and the rule editor (C0) | Accepted |
| [0039](0039-claude-strategy-assistant.md) | Claude turns a described strategy into rules (C1) | Accepted |
| [0040](0040-alpaca-market-data.md) | Alpaca's market data, data only: the section 10 amendment, keys, probe and recordings (A0) | Accepted |
| [0041](0041-research-in-depth.md) | Research in depth on a backtest (C2) | Accepted; amended by ADR [0053](0053-review3-v1a-fixes.md), [0054](0054-review3-v1a-fixes-part-two.md) |
| [0042](0042-alpaca-sip-bars.md) | Minute and hour bars from Alpaca's SIP: one source per series, scroll-back to 2016, the provisional tail (A1) | Accepted |
| [0043](0043-research-area-and-ideas.md) | The Research area and Ideas: Claude's ideas on a 70/30 hold-out (C3) | Accepted; amended by ADR [0053](0053-review3-v1a-fixes.md) |
| [0044](0044-backtest-results-panel.md) | The backtest results under the chart, and the trades on it (B2) | Accepted; amended by ADR [0054](0054-review3-v1a-fixes-part-two.md) |
| [0045](0045-data-quality-and-extended-hours.md) | The data-quality tab and extended trading hours (A4a) | Accepted |
| [0046](0046-sizing-and-costs.md) | Position sizing, the full cost model and the Day profile's early closes (B3) | Accepted |
| [0047](0047-honest-evaluation.md) | Honest evaluation: sweeps, walk-forward, the luck check and the trials of each set of rules (B4) | Accepted; amended by ADR [0053](0053-review3-v1a-fixes.md) |
| [0048](0048-watchlist-portfolio-screener.md) | A strategy over the watchlist: the symbols, a portfolio on one capital and a screener (B5) | Accepted |
| [0049](0049-replay-practice-learn.md) | A backtest in replay, practice by hand, and the learn pages on backtesting (B6) | Accepted |
| [0050](0050-leaderboard-final-models.md) | The leaderboard of each profile and its final models (B7a) | Accepted; amended by ADR [0053](0053-review3-v1a-fixes.md), [0054](0054-review3-v1a-fixes-part-two.md) |
| [0051](0051-intraday-forecast-claude-families.md) | Swing and Day families, the opening range and forecast indicators, Claude's families (B7b) | Accepted; amended by ADR [0054](0054-review3-v1a-fixes-part-two.md), [0058](0058-review3-v2-fixes.md) |
| [0052](0052-bars-to-the-second.md) | Bars to the second from SIP trades, and the trade rules learned from Alpaca's bars (A2a) | Accepted; amended by ADR [0059](0059-review3-v3-fixes.md) |
| [0053](0053-review3-v1a-fixes.md) | Review 3, V1a fixes: the whole history, the luck window, a ruin's returns, the trades counted, a faster forecast | Accepted |
| [0054](0054-review3-v1a-fixes-part-two.md) | Review 3, V1a fixes (part two): the opening range's last bar, windows at midnight, the CAGR's last bar, a week's year | Accepted |
| [0055](0055-quotes-and-the-spread.md) | The bid-ask spread from SIP quotes: the spread pane and the spread by time of day (A2b) | Accepted; amended by ADR [0059](0059-review3-v3-fixes.md) |
| [0056](0056-review3-v4-fixes.md) | Review 3, V4 fixes: this machine only, numbers within ±1e15, 2 GB of memory at most, one step for a check and its write | Accepted |
| [0057](0057-review3-v1b-fixes.md) | Review 3, V1b fixes: a timed deposit on the exchange's date, whole months for a horizon | Accepted |
| [0058](0058-review3-v2-fixes.md) | Review 3, V2 fixes: a year's intervals, a month of the chart's bars, an EMA after a gap, the regular open | Accepted |
| [0059](0059-review3-v3-fixes.md) | Review 3, V3 fixes: seconds bars on the clock, a breaker that closes, malformed responses | Accepted |
| [0060](0060-live-prices.md) | Live prices: the IEX stream moves the forming bar and the watchlist (A3) | Accepted |
| [0061](0061-measured-spread-in-backtests.md) | The measured spread in backtests, indicators over the provisional bars, and corporate actions (A4b) | Accepted |
| [0062](0062-review3-v5-fixes.md) | Review 3, V5 fixes: indicator lines that stay, 1D/5D on the exchange's date, the Planner and the Strategy tab on demand | Accepted |
| [0063](0063-review3-v6-accessibility.md) | Review 3, V6: text colour tokens, worded buttons named by their word, an axe scan in E2E | Accepted |
| [0064](0064-sector-universe.md) | The sector universe: sectors and a line on each symbol, Tel Aviv in shekels, a Sectors watchlist (E0) | Accepted |
| [0065](0065-review3-v7-v8-tests-ci-scripts.md) | Review 3, V7 and V8: tests in any order, a round closes on its CI run, an install tried again until it succeeds | Accepted |
| [0066](0066-backfill-queue.md) | The backfill queue: every symbol's history in the background, quotes read from the cache (E1) | Accepted |
| [0067](0067-sector-returns-and-relative-strength.md) | Sector research I: returns by period and relative strength, in a full-window Research view (E2) | Accepted |
| [0068](0068-sector-correlation-rotation-breadth.md) | Sector research II: correlation, a rotation formula of our own, breadth, and survivorship (E3) | Accepted |
| [0069](0069-backtests-by-sector.md) | Backtests by sector: one run split by sector, a sector's own portfolio, the leaderboard read on a sector (E4) | Accepted |
| [0070](0070-crypto.md) | Crypto: BTC, ETH and SOL on UTC days, daily from Yahoo, intraday, quotes, seconds and the live midpoint from Alpaca's crypto data, the spread hourly (E5) | Accepted |
| [0071](0071-realized-volatility.md) | Realized volatility from the 5m bars and a HAR-RV forecast, a choice in each tool; 0070 is reserved for E5 (E6) | Accepted |
| [0072](0072-order-flow.md) | Order flow: each trade a buy or a sell against the quote, per bar, for the symbols marked (E10) | Accepted |
| [0073](0073-look-and-feel-foundations-and-shell.md) | Look and feel I: a headline tier, the native controls styled once, number fields with separators and units, a sector palette; ChartLab's mark, a view switch, the rail in groups, a learn page beside the chart; 0072 is reserved for E10 (G0, G1) | Accepted |
| [0074](0074-verdict-cards.md) | Look and feel II: Regime, Forecast, Risk, Volatility and Trade plan open on a verdict card (a badge, one key number, its interval or test), the details folded under it (G2) | Accepted |
| [0075](0075-backtest-results.md) | Look and feel III: the backtest results open on a KPI strip against buy-and-hold, the equity on a log axis by a stated rule (Auto / Linear / Log), a thin drawdown strip, and Monthly becomes Calendar with the days for runs up to 504 sessions (G3) | Accepted |
| [0076](0076-indicators-dialog.md) | Look and feel IV: the indicators dialog in three columns (groups with counts, the list with descriptions, a preview on the chart's last 120 bars), favourites (F) and the last six added; the registry names the categories, `opening_range` intraday only (G7) | Accepted |
| [0077](0077-official-auctions.md) | Official auctions: each session's official open and close, fills there as an option, and their share of the day (E7) | Accepted |
| [0078](0078-trading-halts.md) | Trading halts and LULD pauses: recorded from Alpaca's statuses, no fill during one, a badge while it lasts (E8) | Accepted |
| [0079](0079-date-field.md) | Dates as DD/MM/YYYY everywhere, and one date field: typed, or picked on a small calendar of the days it offers (the user's request, between G3 and G7) | Accepted |
| [0080](0080-news.md) | News: Alpaca's headlines counted per bar, unusual against the symbol's usual, marks on the chart, a News tab with an event study against SPY (E9) | Accepted |
| [0081](0081-planner-results.md) | Planner results: a guide before a run, a date error under its input with the date that clears it (`field` and `fix` in problem+json), a headline with three groups (G6) | Accepted |
| [0082](0082-alerts.md) | Alerts: a price crossing a level, or an indicator condition at a bar's close, checked on the server while the app runs; a toast, a browser notification and an Alerts tab (G8) | Accepted |
| [0083](0083-research-full-width.md) | Research at full width: quadrant tints and a player for the rotation trail, a diverging correlation matrix with its legend, a Map tab of the sectors' members as a squarified treemap (G4) | Accepted |
| [0084](0084-market-overview.md) | The market overview, a fourth view: index tiles with their ETF live, the sector map, movers, breadth and news one market at a time on the day most of its stocks have, and the Bank of Israel's rate, inflation and dollar rate (G5) | Accepted |
| [0085](0085-several-charts.md) | Several charts at once: a grid of up to four, the active one in the chart and indicator stores, the crosshair and time span synced by time, one replay cursor, layout schema v2 (G9) | Accepted |
| [0086](0086-paper-agent-frame.md) | The paper agent's frame: a definition frozen by a hash, an append-only journal in `app.db`, the engine on each sleeve to a cursor of bars closed by then and `combine` for the account, late and gone events against the journal (AG0) | Accepted |
| [0087](0087-user-guide.md) | The user guide: chapters in `docs/guide` served as learn pages, a `?` per sidebar tab and dialog, and a coverage test that walks the UI against `docs/guide/controls.json` (UG0) | Accepted |
| [0088](0088-priced-entry-orders.md) | Priced entry orders: limit, stop, stop-limit and auction limits with a time in force, conservative fills inside a bar, a break-even stop and a scale-out; the order type a number the leaderboard walks; the default market order leaves every earlier result unchanged (AG1a) | Accepted |
| [0089](0089-recommendation-tickets.md) | Recommendations as order tickets: a profile's saved model run as a paper agent's sleeve to the cursor, the ticket sized by the engine's own `position_at`, the expected value after costs, the evidence (MinTRL) stored with the model, "no edge", and the Agents view (AG1b) | Accepted |
| [0090](0090-live-paper-accounts.md) | Live paper accounts in shekels on the real clock: an AG0 agent with an account block, a dollar sleeve translated at the BoI rate, decisions only on closed bars (Day and Swing at once, Position and Long-term 16 minutes later), `AgentService` with Update now, pause and retire in the journal, short only as an opt-in leaderboard side, and the background backend (AG2) | Accepted |
| [0091](0091-backups-and-windows-e2e.md) | Backups of `app.db` (daily, tiers of 7 days, 4 weeks and 12 months, a second folder) and `bars.db` (weekly, 2 kept) by the backend's online backup, a warning from the backend, a restore script that keeps the replaced file; E2E on Windows, a subset on every push and every spec nightly (M0, M1) | Accepted |
| [0092](0092-reconciliation.md) | Reconciliation against the final data: the bars each live run read beside the journal, a final run to the last final cursor, every difference matched with one reason from a closed list (or unexplained), the fills against SIP quotes and auctions as implementation shortfall, the tape check of limit orders, and a slippage proposal that changes nothing by itself (AG3) | Accepted |
| [0093](0093-rates-and-inflation-scenario.md) | Israel's rates and inflation over time in Markets (the CPI known from the 16th of the next month, the real rate a plain difference) and a rate and inflation scenario in the Planner, as steps or a period of history moved, through one seam (`cpi_path`) every reader of the CPI and the BoI rate takes, quotes that follow, and Compare with and without it (M2, M3) | Accepted |
| [0094](0094-portfolios-and-limits.md) | Portfolios, weights and limits: several models on one account (the Portfolio card, several, each named; a paper agent too) at equal, fixed or risk parity weights, entries gated by exposure, per symbol and positions (trimmed or blocked, journaled), a daily loss stop, a drawdown kill switch that stops an account for good, each profile's default limits, and the board's portfolio; without limits every result is unchanged (AG4) | Accepted |
| [0095](0095-honest-evaluation.md) | Honest evaluation: each saved model's record walked again (out of sample, then the holdout), a forward record against its stationary block bootstrap (5/50/95 % and a simultaneous lower band), the forward Deflated Sharpe, MinTRL, a rolling Sharpe, the forecast's calibration, practice sessions and a comparison, each from its threshold, and a note below the band (AG5) | Accepted |
| [0096](0096-tax-by-year-and-savings-vehicles.md) | The tax by year as the law takes it (FIFO lots, a year's sales taxed on its last month end, a loss set against the year's dividends then carried, the CPI or USD/ILS as the index by the law, tax withheld abroad credited, an optional yearly rebalance and tax shield), handed to Compare and Withdraw without tax twice, and a study fund and a provident fund beside the market account on its own deposits and prices, with 2026's ceilings moved by the CPI and every number's source (M4, M5) | Accepted |
| [0097](0097-meta-label-filter.md) | The meta-label filter, shown only: a Bayesian logistic regression or a P-spline logistic GAM (REML by Fellner–Schall) on a saved model's walked trades, picked by a fixed rule, refitted at each window on the trades known an embargo before it; with and without, against 1,000 random filters; a ticket's take or pass (AG6) | Accepted |
| [0098](0098-claude-research-assistant.md) | Claude as a research assistant: a ticket's Why from the card's facts only and a profile's review on demand (records and symbols as letters), every number a placeholder the app fills, each hypothesis an Idea and a leaderboard family walked now or queued and counted as the profile's trials, and a guard in every call that holds back a key, a `.env` path or a holdout field (AG7) | Accepted |
| [0099](0099-retirement-in-two-phases.md) | Retirement in two phases: the Market plan's deposits and then the withdrawals on every start and world, the switch handing each alternative over as parts with their own lots (no tax twice), each vehicle alone with its tax by month (a study fund's lock, a provident fund untaxed from 60); the months past the splice drawn and reported as data, the mean's uncertainty as a choice (M6) | Accepted |
| [0100](0100-phase5-close.md) | Phase 5's close: a forward record counted after its models' data, an agent's spread curves frozen at its first run (in its hash), an account retired before it is deleted, the paper agent's in-sample part shown (AG8) | Accepted |
| [0101](0101-attribution-in-about.md) | The chart library's attribution in Settings › About and a "Charts by TradingView" link in the bottom bar, a root `NOTICE`, and no logo on the charts (`attributionLogo: false`, supersedes ADR 0002's line; UX0) | Accepted |
| [0102](0102-decided-rules-and-long-runs.md) | The rules the user decided (kept and marked as the user's choice; the provident ceiling a field at 81,711; ceilings on 1 January with the study fund's 2025-2027 freeze; a lump sum or an annuity; a study fund's 3 years at retirement age), the real rate by Fisher, and the long runs in the background with their progress, time left and Cancel (M8) | Accepted |
| [0103](0103-shared-primitives.md) | Shared UI primitives (`Button`, `SegmentedControl`, `Badge`, `Kpi`, `Notice`, `EmptyState`), one validation pattern for fields (kept error, `data-refused` holds forms and actions, inclusive `min`, explicit units), and one trader profile shared by four screens (UX2, UX3) | Accepted |
| [0104](0104-equity-rules.md) | Employee equity's tax rules from the secondary sources: 15 rules, each `verified=False` with the sources whose title is about it, the user's decisions as `choice`, and `see` to the official rules of M4 and M5 they rest on; a few constants for ES3a, the tax tables left to ES1; backend only (ES0) | Accepted |
| [0105](0105-numbers-page-header-page-state.md) | One number formatter (`format(value, kind)`, `app.display.fmt`) and the user's 2-digit rule with its exceptions (a price by tick, statistics and the rate 3, a crypto quantity), P&L tones, correlation blue/orange; the PageHeader, the views named (Research is Sectors), pages kept under `<Activity>`, the palette and `?` on every view, a root error boundary (UX4, UX5) | Accepted |
| [0106](0106-income-tax-engine.md) | An employee's income tax by year: the brackets less credit points (2.25 by default), the surtax with 2% more on capital as the top slice, National Insurance and health by the month of a one-time amount; 2022–2026 from the booklets and the NII, 2027 frozen, the CPI from 2028; every year `verified=False`; backend only (ES1) | Accepted |
| [0107](0107-equity-tab.md) | The employer's ESPP and RSU stocks and the salary in a store of their own (the browser, to `app.db` with DEF), the Planner's Equity tab with the year's tax and marginal rate through `/api/planner/income-tax`, and one badge beside the stock in the watchlist, the symbol card and the chart's legend (ES2) | Accepted |
| [0108](0108-words-flows-and-planner-cards.md) | One meaning per word (Models and My strategies, Recommendations, Track record, Capital split, All symbols together, Rate path), flows that finish (from a saved model to its recommendations or an account, reasons before the click, empty states that act, Esc on side panels, a sector link to its row), intents numbered from one counter, long runs in the top bar with a done toast, Planner jobs that outlive a hidden page; the Planner in cards, errors that lead to the input across tabs and options, Undo for Reset and Load, Compare's summary of A and B and a saved option as B, short notes (UX6, UX7) | Accepted |
| [0109](0109-equity-on-the-chart.md) | Employee equity on the chart: the `espp_price` indicator over the whole history with a daily channel (`with_daily`) for the RSU line, generic output styles (`line_style`, `display`, `format: fraction`), the pure `equity_compare` behind `/api/planner/equity-compare`, and the Equity compare panel saved in the layout with its marks as series primitives and a gain pane (ES3a) | Accepted |
| [0110](0110-strategy-sections-and-kept-state.md) | The Strategy tab in five sections (Build, Backtest, Evaluate, Leaderboard, Ideas) under a sticky anchor menu, folds kept; a backtest's numbers in the results panel only; the strategy with its unsaved changes, the costs, the last backtest and the sidebar's tab kept across a reload, "Draft restored · Discard"; the profile's facts and the leaderboard's method behind "i" and "?" popovers; one Claude-off line and one disclaimer (UX8) | Accepted |
| [0111](0111-equity-sweep.md) | The Equity compare sweep: one engine on arrays over `espp_price` and `equity_compare`'s own helpers, up to two of the purchase day, the holding or the sale day, the marginal rate and the vesting, eleven net metrics with their statistics and the non-overlapping count, a background job, the settings in the layout, and the results in the backtest's row under the chart with a histogram, a line or a heatmap and a case shown on the chart (ES3c) | Accepted |
