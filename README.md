# ChartLab

A personal, local, TradingView-style charting, analysis and research platform: candles, indicators, drawing tools,
gap detection and bar replay — built so that education pages, custom indicators, backtesting and a **paper-only**
trading agent can plug in later.

> **Status (2026-11-28):** Phases 1–3 are complete and the Phase-1 review is done; **Phase 4 (backtesting) has
> started** ([docs/PHASE4_PLAN.md](docs/PHASE4_PLAN.md)): B0, the trader profiles, strategies and their signals; B1,
> the backtest engine; C0, calendar rules and the rule editor; C1, a strategy described in words to Claude; C2, research in depth on a backtest; C3, the Research area with
> Claude's ideas tested on a held-out 30 %; B2, the results under the chart and the trades on it;
> B3, position sizing and the full cost model; B4, honest evaluation (sweeps, walk-forward, the luck check and the
> Deflated Sharpe over every variant tried); B5, a strategy over the watchlist with its portfolio and a screener; B6, a backtest in replay,
> practice by hand, and the learn pages on backtesting; B7a and B7b, the leaderboard of each profile (Position, Long-term,
> Swing and Day families, forecast families and Claude's) and its saved final models.
> - **Charting:** candles and other chart types, 39 indicators (each verified like a DUT against scalar golden
>   models, TA-Lib and property tests incl. no lookahead), 20+ drawing tools (lines, Fib, channels, measuring and
>   statistics tools, the trade plan, patterns, icons), market structure, compare, layouts, undo/redo, bar replay.
> - **Learning:** a learn page for every indicator with live widgets, event studies and guided replay exercises.
> - **Research tools:** OHLC forecast with walk-forward validation and forecast-vs-actual, volatility cone, trade
>   plan probabilities, VaR/ES with backtests, market regime tests.
> - **Look:** six theme presets, accents, text size, chart backgrounds (static and animated).
>
> See [HANDOFF.md](HANDOFF.md) for the live status (Hebrew), [PLAN.md](PLAN.md) for the sequencing and
> [docs/ROADMAP.md](docs/ROADMAP.md) for the rounds.

![ChartLab: AAPL daily with Bollinger Bands, RSI and the forecast fan](docs/img/chartlab.png)

The screenshot uses the synthetic end-to-end fixtures; real data comes from Yahoo (or Tiingo) on the user's machine.

## Features

| Feature | Status |
|---|---|
| Research, architecture, ADRs | ✅ Done |
| Scaffolding, CI, quality gates, dark app shell (R0) | ✅ Done |
| Market data: yfinance + Tiingo fallback, SQLite cache, validated daily/weekly/monthly bars, live watchlist prices (R1a) | ✅ Done |
| 1h and 4h intervals (session-aware, shown in the display time zone: Israel by default, configurable in chart settings), generated API types, fixture download script (R1b) | ✅ Done |
| Chart: candles + volume, OHLC legend on the crosshair, D/W/M intervals, symbol from the watchlist, pan/zoom (R2a) | ✅ Done |
| Chart types (bars/hollow/line/area/Heikin Ashi), log/% scale, range buttons, symbol search, lazy history (R2b) | ✅ Done |
| Indicator engine + SMA, EMA, WMA, SMMA: `/` dialog, legend values under the crosshair, live settings, saved between visits (R3a) | ✅ Done |
| Generalised MAs (DEMA, TEMA, HMA, ALMA, LSMA, VWMA, SWMA, McGinley, KAMA, T3, ZLEMA), generic MA, MA Cross with arrows, Ribbon, Envelope (R3b) | ✅ Done |
| Learn drawer for the MA family: derived formulas (KaTeX), lag, noise reduction, and a Filter view with the measured impulse, step and frequency response plus an MA-vs-MA compare (L1) | ✅ Done |
| Indicators: BB, VWAP, RSI (+ smoothing and BB), MACD, Stochastic, ATR, OBV, Volume SMA, oscillator panes with level lines, band fills, coloured MACD histogram — golden-tested (R3c) | ✅ Done |
| UX pass 1: UX profile, dimmed coming-soon buttons, key caps in tooltips, sliding pills, exit animations, price flashes, legend hover focus, undo toast, RSI/Stoch band shading, resizable panes, jump to latest, floating watchlist below 1100 px, `?` shortcuts (U1a) | ✅ Done |
| Wider side panels: the side panel and the learn panel widen by a drag on their left edge (or ←/→ on it; double click for the default), remembered between visits; display equations a size larger | ✅ Done |
| Appearance: Settings → Appearance with six theme presets (Dark, Light, Midnight, Graphite, Amber terminal, Paper), one accent (blue, purple, teal, amber), text size 100/110/125 %, chart backgrounds (solid, gradient, topographic lines, the symbol's ghost history, your own image dimmed and blurred), a Market pulse tint by the day's change, the symbol watermark, quiet volume and a watchlist heatmap of the day's change | ✅ Done |
| Chart tools (U3): compare up to three symbols as % lines (+ beside the symbol); patterns (XABCD and ABCD with their Fibonacci ratios, head and shoulders with its neckline); 14 icons; an eraser; a zoom-in box; Go to date in the bottom bar; a tooltip on forecast candles and a click on the fan for the Forecast tab; Ctrl+K for every side tab; animated chart backgrounds (drifting candles, ticker tape, aurora) | ✅ Done |
| UX pass 2: watchlist sparklines and symbol card, market status, `Ctrl+K` command palette, chart context menu, light/dark theme, chart snapshot (U1b) | ✅ Done |
| Drawing tools 1: trend line, ray, extended line, horizontal line/ray, vertical line, rectangle, text; select, move, resize, Shift 45°, weak/strong magnet, lock/hide all, Del with undo, floating toolbar, live settings panel, saved per symbol and shown on every interval (R4a) | ✅ Done |
| Drawing tools 2: Fib retracement and trend-based extension (editable level table, bands, ratio+price labels), parallel channel, price / date / date-and-price ranges (change, bars, time span, volume), trash menu to remove drawings, indicators or both with confirmation and undo, `Alt+F` (R4b) | ✅ Done |
| Market structure (R5): Structure menu; gap zones (open in colour, filled faded) with a Gaps panel (min size, partial gaps, click to scroll); previous day/week/month high, low, close as step lines; pivot points (5/5 fractals, drawn on the pivot bar); Data window with every value under the crosshair | ✅ Done |
| Workspace (R6): named layouts that autosave (chart, indicators, pane sizes, visible bars) with rename / copy / open / delete and `Ctrl+S`; several watchlists (create, rename, delete, sections, add through search, drag to reorder, right-click menu); one undo/redo history for the chart (`Ctrl+Z` / `Ctrl+Y`: symbol and interval, indicators, drawings); chart settings (time zone, candle colours, last-price line, volume); object tree; fullscreen; `Alt+R` reset view | ✅ Done |
| Bar replay (R7): start by a click, a day in a DD/MM/YYYY calendar (only days with bars), the last bar or at random; play/pause, `Shift+→` step, 0.5–10 bars/s; chart, legend, Data window, indicators and gaps end at the cursor; interval locked; no lookahead, tested for every registered indicator | ✅ Done |
| Learn platform (P2a): learn index (sidebar button, `Ctrl+K` → "Learn: …"); interactive widgets inside the pages on a random stock (six scenarios: random walk, uptrend, range, reversal, shock, volatility regime) or any symbol: move a parameter, an event study of a signal ("what followed it" vs an average bar, with the 95 % interval and the two distributions), combine up to three rules; a **Try it** tab with every parameter live; exercise cards that start the bar replay on a symbol and date; the MA family's pages rewritten with coloured equations, a "where" table for every variable, how to read it, why it works and what to combine it with | ✅ Done |
| Learn pages for the oscillators (P2b): RSI (Wilder's RMA as an IIR filter, why 70/30 from its distribution on a random walk), Stochastic (fast vs slow, pinned in a trend), MACD (a band-pass filter: its measured frequency response drawn inside the page), and "Combining indicators" (filter, trigger, confirmation; the mathematics of AND; redundant rules; multiple testing) | ✅ Done |
| Learn pages for bands, volatility and volume (P2c): Bollinger Bands, ATR, OBV, VWAP, Volume SMA, with hourly lab data in sessions and an accumulation scenario where volume leads price | ✅ Done |
| Structure, concepts and exercises (P2d): pivots, previous-period levels, gaps; concept pages (bars and sessions, adjusted prices, warm-up, lookahead and replay, lag and noise); a glossary whose terms show their definition on hover in every page; links between pages; guided Replay exercises with steps and a hidden answer | ✅ Done |
| Custom tools (P3): **Return** (two points: the change and the equivalent compound return per year, month, week, day or bar) and **Statistics** (a range: histograms of the returns and of their change with the normal curve, mean, standard deviation, annualised mean and volatility, in a Statistics side-panel tab) | ✅ Done |
| OHLC forecast (P3 F1–F2): the next k bars' open, high, low and close as probabilities (models A: OLS, C: ridge + HAR volatility), validated walk-forward against a naive benchmark and auto-tuned on past data; on the chart (Structure → Forecast: a fan of 50/80/95 % intervals and median candles), a Forecast tab with the validation and coefficients, frozen at the start of a replay ("Forecast from here") or made at any past bar (right-click → "Forecast from this bar"), compared with what happened (band-coloured dots on the actual closes; a Forecast vs actual section with the error, band and percentile per bar), calibration charts (coverage vs target, PIT histogram with a verdict), and a Forecasting OHLC learn page with a live widget | ✅ Done |
| Volatility (P3 V1): Historical Volatility from OHLC (Yang-Zhang, Garman-Klass, Rogers-Satchell, Parkinson, close-to-close; % a year from the bars counted per year) and Volatility Percentile on the chart; a Volatility tab with the cone per calendar horizon, the HAR forecast checked walk-forward, the squeeze probability against its base rate, the overnight and downside shares and the estimators' QLIKE scores (with the 1h realised variance); a learn page with a live widget | ✅ Done |
| Trade plan (P3 T1): a drawing tool for an entry, a target and a stop over a holding time; the Trade plan tab gives P(fill), P(target first), P(stop first) and P(neither) from the history's own paths at today's volatility (gaps, limit orders and the Brownian bridge for bars that touch both levels), the expected result in R, the loss when stopped, Kelly and the position size, an EV heat map of other distances, a calibration of past plans and what actually happened; a learn page | ✅ Done |
| Value at Risk (P3 R2): VaR Bands (FHS) on the chart with breach markers; a Risk tab with VaR and ES at 90/95/99 % for the next bar, a week and a month, for a long or a short, by four methods (normal, Cornish-Fisher, historical, extreme value), the 1-bar backtests (Kupiec, Christoffersen, Acerbi-Szekely) and the fitted tail; a learn page with a live widget | ✅ Done |
| Market regime (P3 G1): Variance Ratio (Chow-Denning, robust to volatility), Hurst Exponent (DFA) and a Market Regime tint behind the bars (trend / mean reversion at 5 %); a Regime tab with the wild-bootstrap p-value, Hurst against shuffles, the multifractal spectrum, the regime x volatility map and whether trend and reversion rules worked better in their regime; a learn page with a live widget | ✅ Done |
| Alpaca market data, data only (ADR 0040, 0042): US stocks and ETFs take their 1m, 5m and 1h bars from the consolidated tape (SIP) back to 2016 (free paper account, regular hours, 1h built from half hours); older bars load as you scroll back; the newest 15 minutes come from Yahoo, drawn faded, until SIP serves them; `collect-intraday.ps1 -Backfill 2016-01-01 AAPL` downloads ten years ahead; on with `DATA_PROVIDERS=alpaca,yahoo,tiingo` | ✅ Done |
| Bars to the second (ADR 0052): 1s, 5s, 10s, 15s and 30s charts of US stocks and ETFs, built from the consolidated tape's trades by rules learned from Alpaca's own 1m bars (every regular-hours minute of a day the rules never saw rebuilt exactly); a chart opens on the newest half hour in a second or two and loads the half hours before as you scroll back | ✅ Done |
| Data quality and extended hours (ADR 0045): a "Data quality" tab (opened also from the depth line under the legend) lists each cached series of the symbol with its source, span, freshness and depth, and compares an Alpaca series with Yahoo on request; an ETH button in the bottom bar shows the extended hours (04:00-20:00 New York) of US stocks and ETFs from 1m to 30m, with the hours outside the session shaded | ✅ Done |
| Minute intervals (ADR 0017): 1m, 2m, 5m, 10m, 15m, 30m and 90m in a minutes menu that says how far back each goes; a note under the legend with the chart's actual history ("5m data since …"); minute charts update every minute; the local cache keeps every bar it downloaded, and a daily collector (`install-collector.ps1`) grows the minute history past Yahoo's 30/60 days | ✅ Done |
| Home vs Market, data (Phase H, H0; ADR 0018): Bank of Israel series (USD/ILS, CPI, the CBS dwelling index national and by district, the BoI rate, mortgage rates) behind `/api/macro`, cached and offline-testable; a Benchmarks group in the watchlist (S&P 500 and Nasdaq-100 total return, TA-125) and USD/ILS | ✅ Done |
| Planner, market account (Phase H, H1; ADR 0019): a Planner page for deposits (one-off and recurring) into any mix of Yahoo tickers, with or without USD/ILS; deposit, commission, management and monthly fees; dividends net of tax; capital-gains tax on the nominal, real or dollar gain; a row per deposit with its buy price, gross and net gain; XIRR nominal and real; six models of the buy price inside a bar, one estimated by Monte Carlo; an assumed inflation model; the data history of every ticker in one click | ✅ Done |
| Planner, apartment (Phase H, H2; ADR 0020): an Apartment tab for a purchase with a mortgage of up to three tracks (fixed, prime or variable; CPI-linked or not; Spitzer, equal principal, grace or balloon), the Bank of Israel rate from history or assumed with a shock, the value from the CBS dwelling index or an assumed growth, rent saved or received, purchase, owner and selling costs, purchase-tax and betterment-tax tables (the Tax Authority's 2026 amounts, editable and saved under a name); the payments of every track, the whole schedule, and the net worth if sold in any month | ✅ Done |
| Planner, comparison (Phase H, H3a; ADR 0021): a Compare tab for the apartment against the same money in the market (each option tops up to the other's spending, so both put in the same money on the same days), with or without the apartment's own market account; what each is worth at the end and its XIRR, breakeven rates (appreciation, market return, mortgage rates, rent), net worth averaged over the exit month; over history, a start on every month the data allows with P(apartment > market), the median difference, the effective number of independent windows, and a win map by start year and horizon | ✅ Done |
| Planner, simulation (Phase H, H3b; ADR 0022): the comparison over a thousand simulated worlds, by a block bootstrap of history (every series of a month together, the Bank of Israel rate's level with its block) or with a modelled market estimated from the mix; a histogram of the two options with two draggable handles and the share of worlds between them with its interval; percentiles and CVaR, the chance of ending below the money put in, regret, stochastic dominance, the certainty equivalent, and the risks on the way (negative equity, payment stress against an income, time under water, max drawdown, Sharpe and Sortino) | ✅ Done |
| Planner, what the answer depends on (Phase H, H3c; ADR 0023): the apartment's return shared between appreciation, rent, mortgage leverage and costs so that the shares add up; a tornado of each input moved both ways; who leads at every exit month and from when, with a chart that also shows a forced sale; liquidity; the correlation of dwelling prices with the market; and the same money split between the two options over the simulated worlds | ✅ Done |
| Planner, two options (Phase H, H4; ADR 0024): the Market and the Apartment tabs hold an option A and an option B (one set of forms until "Option B is the same as option A" is unticked), the Compare tab says what each contains, so an apartment can be set against another apartment or a mix against another mix; comparisons saved under a name by the backend; every results table as a CSV file; an apartment's own volatility on top of its index in a simulation | ✅ Done |
| Planner, learn pages and the rate stress test (Phase H, H5; ADR 0025): eight learn pages (XIRR and the three kinds of yearly rate, mortgage tracks, the apartment's ledger, the same money rule, overlapping windows, simulated worlds, risk metrics, what the answer depends on), each with its formulas, a table of every symbol, a worked example checked against the engine and a short derivation, opened from the section of the planner each explains; and the apartment's payments if the Bank of Israel rate rose by 1, 2 or 3 points | ✅ Done |
| Planner completions (Phase K, K4; ADR 0035): each apartment of a comparison sold on its own day (an earlier sale's money waits in its option's mix, so apartments bought on different days of the month compare); loading a saved scenario runs the comparison; both options' net worth along the plan as a chart with its CSV; the charts' text at its own size in a narrow column; a layout change made right after a reload is kept | ✅ Done |
| Planner, withdrawals (Phase J, J0; ADR 0026): a Withdraw tab: a starting capital, a fixed net amount (indexed or not) or a percent of the account sold every month, on the Market tab's mix over history or on an assumed yearly return; when the money ends or what income it pays, the tax between its two bounds (the purchases behind the capital are not known), a chart of the balance and the income, a table by year and CSV | ✅ Done |
| Planner, withdrawals with an apartment (Phase J, J1; ADR 0027): an apartment already owned in the balance: its value (assumed growth or the dwelling index), lived in or rented out, its costs, what is left of its mortgage, kept, sold on a date or sold when the account runs out (and sold if the account cannot pay its costs), betterment tax on its own cost and purchase day; the net worth, what became of it at each tax bound, and the account with it in the chart | ✅ Done |
| Planner, withdrawals over many realizations (Phase J, J2; ADR 0028): Run history starts the plan on every month the mix's history allows, Simulate runs it on worlds (a block bootstrap of the mix, or a modelled market); how often it lasts, a histogram of what is left (a percent of the start or shekels), the share still paying or the income fan by year, the sustainable amount, the tax bounds, the evidence behind every share, and the plan's months in reverse order | ✅ Done |
| Planner, withdrawals from the Market plan's lots (Phase J, J4; ADR 0029): the account can be what the Market tab's plan accumulated, withdrawn from its last day with every deposit's own cost, first in first out, so the tax is exact and has no bounds; and the two options have Withdraw settings of their own, shown side by side | ✅ Done |
| Planner, withdrawals explained and kept (Phase J, J3; ADR 0030): three learn pages (what is left and for how long, the cost of what is sold, how much can be taken), both options' Withdraw settings in saved scenarios, and the tab's polish (learn links, folded sections, the study first, framed tables) | ✅ Done |
| Synthetic symbols (Phase K, K0; ADR 0031): a `SYN:` symbol of your own from the learn lab's scenarios (random walk, uptrend, range, reversal, shock, volatility regime, accumulation, regimes), with a seed, a first date and price, a length and a currency; 1h, 4h, daily, weekly and monthly bars (the hours aggregate to the scenario's daily bar), charted, compared, put in a watchlist or a Planner mix like any symbol; created and edited from the symbol search, the legend or the watchlist, with what points at it listed before an edit or a delete; marked "SYN" wherever it is listed and "Synthetic" on the chart | ✅ Done |
| Dwelling prices as a symbol (Phase K, K1; ADR 0032): the CBS dwelling price index (Israel from 1994, or one of six districts from 2017) as a `SYN:` symbol's close, with a first price of your own, a little noise that lands on the index on every month date, and a choice of interpolated (smooth, looks ahead) or causal (each value from its assumed publication, for replay and backtests); 1h to monthly bars, no volume; a learn page on how synthetic symbols are built, read inside their dialog | ✅ Done |
| A parametric synthetic symbol (Phase K, K2; ADR 0033): a `SYN:` symbol drawn from statistics of your own: the expected yearly return and volatility, a distribution for the daily return (normal, Student-t, uniform, Laplace, skew-normal), in the distribution or exact in the path, and optional layers (AR(1) memory, Merton jumps, GARCH(1,1) volatility clusters) that keep the mean and the volatility; a live preview in the dialog (the drawn daily returns over the family's density, the drawn mean, volatility, skewness and kurtosis next to the asked ones); 1h to monthly bars with volume; the formulas on the synthetic-symbols learn page | ✅ Done |
| A shuffled copy of a market symbol (Phase K, K3; ADR 0034): a `SYN:` symbol made of a real symbol's days in a frozen range, cut into blocks of a length of your own and put in another order, on the source's dates, from its dividend-adjusted prices: the same first bar, last close, total return and set of days, another path; 1h bars that land exactly on each real daily bar; a preview in the dialog of the source against the copy with both paths' sequence measures (total return, deepest drawdown, worst year, longest losing streak); the copy opens next to its source in Compare; without the source's bars a stored copy shows a flat placeholder at 100 and says so | ✅ Done |
| Strategies and their signals (Phase 4, B0; ADR 0036): a Strategy tab with four trader profiles (Day, Swing, Position, Long-term: the bars a profile decides on, the longer bars it may read once they have closed, and the period its trade cap counts over, a parameter), strategies as rules (OR of AND groups for long and short entries and exits, filters, exits) or as Python files in `strategies/` (checked for lookahead on every run), two examples and a Python example, saved strategies, and the signals on the chart: arrows for entries, dots for exits, a square where both entries fire | ✅ Done |
| The backtest engine (Phase 4, B1; ADR 0037): a strategy run on a symbol's history from the Strategy tab, filled at the next open, stops, targets and trailing stops inside the bar (a gap fills at the open, the stop before the target), the profile's trade cap per period, a cost per fill so every number is net, the Day profile flat at the close, opposite entries reversed, closed or held by what that earned before, conflicts settled by the closed trades; the net profit and net annual return, drawdown, Sharpe, trades and win rate beside buy-and-hold over the same bars, and a hindsight ceiling (not achievable) | ✅ Done |
| Calendar rules and the rule editor (Phase 4, C0; ADR 0038): a Calendar indicator (weekday, day, month, the time of day in exchange time, the trading day of the month from its start and its end) on the exchange's trading calendar with its holidays (NYSE; TASE by its weekdays), conditions "=" and "is one of", a rule editor in the Strategy tab (rows of price, indicator or number; and / or groups; long and short; weekdays and months by name), and calendar rules filled at their own bar's open or close ("buy Monday at the open, sell Wednesday at the close") | ✅ Done |
| A strategy described in words (Phase 4, C1; ADR 0039): write it in Hebrew or English in the Strategy tab, Claude (Opus 5.5, Sonnet 5.5 or Haiku 5.5, at the effort you choose) answers with the rules, what it understood, its assumptions and open questions, and the symbol and dates to run on; an answer that fails the app's checks is sent back once, a correction continues the conversation, and each answer shows its tokens and estimated cost. Nothing runs until you take the strategy and press Run backtest; a Python file Claude proposes is saved only after you read it. Needs `ANTHROPIC_API_KEY` in `.env` | ✅ Done |
| Research in depth (Phase 4, C2; ADR 0041): after a backtest, one click runs the strategy by year, at no cost and at two and four times its cost (with the cost where the profit is gone), with each of its numbers moved by 10 %, 25 % and 50 % (every variation counted), on the other symbols of the open watchlist (cached bars only), by the market regime when entering, and against 50 shuffled copies of the symbol (a luck check drawn as a histogram); a summary in fixed sentences that never promises, Claude's reading in words on request, and research saved to reopen | ✅ Done |
| Research area and Ideas (Phase 4, C3; ADR 0043): a goal in your own words; Claude proposes 3 to 5 rules ideas from the results of the first 70 % of the bars only (never the symbol, the dates or the rest); each idea is tested on the last 30 % too, against buy-and-hold, with warnings when it fades; every idea is saved and counted by goal and symbol (failed and deleted ones too); show one on the chart or research it in sample | ✅ Done |
| Backtest results (Phase 4, B2; ADR 0044): a panel under the chart after each run, like a strategy tester: the equity against buy-and-hold with both drawdowns (log scale on request, an idea's split marked), the metrics and the trades by side (all, long, short), every trade with the running net profit (a click scrolls the chart to it), and a monthly heat map; each trade on the chart as a green or red box with its return and entry and exit markers | ✅ Done |
| Position sizing and costs (Phase 4, B3; ADR 0046): the size of each trade saved with the strategy (a share of the equity, fixed units or money, a fixed risk at the stop, a volatility target by the HAR forecast, an optional 99 % VaR cap; never more than the equity; whole shares for stocks and ETFs); every fill pays a commission (a %, a unit, a fill) and slippage (bps, or a share of the bar before's range), shorts pay a borrow; buy-and-hold pays the same; the Day profile closes at each NYSE session's own close (half days at 13:00); the metrics count from the capital | ✅ Done |
| Honest evaluation (Phase 4, B4; ADR 0047): an Evaluate section under the backtest: a sweep of one or two numbers (a heat map, the best point's neighbours, the probability of backtest overfitting by CSCV), a walk-forward (rolling or anchored windows; each chooses its numbers on the years before it and trades the next; the windows stitched against buy-and-hold, the efficiency) and the luck check (the trades and the bars redrawn 1,000 times, the Probabilistic Sharpe); every configuration tried on the same rules and symbol is counted across sessions for the Deflated Sharpe; the chosen points become ideas, and each idea can walk forward; C2's research adds the trades by volatility tercile | ✅ Done |
| A strategy over the watchlist (Phase 4, B5; ADR 0048): the Watchlist section runs the strategy on every symbol of the open watchlist (cached bars, the stale ones refreshed; each run counted in its symbol's trials) in a sortable table; its portfolio on one capital, in equal weight or in risk parity at a target volatility (each entry takes its share of the equity at the last close, no leverage), against buy-and-hold in equal weight; the screener on each symbol's last closed bar (its signals, its last entry, the regime, the volatility percentile and, on request, the forecast's P(up)), filtered, a click opening the chart with the signals | ✅ Done |
| Leaderboard and final models (Phase 4, B7a; ADR 0050): every family of a profile (Position: MA trend, channel breakout with the new Donchian Channels, pullback in a trend; Long-term: weekly trend, cross and breakout, the monthly average), long only and long and short, walked forward on the profile's symbols together as a background job (stop and resume), the numbers chosen jointly by the median in-sample Sharpe; ranked by the median out-of-sample Deflated Sharpe over every trial of the profile, beside buy-and-hold after costs, 30 trades needed; the top row run once on a holdout of the last 30 %; Save as "<Profile> — vN" (marked when it does not beat buy-and-hold) and open it in the tab | ✅ Done |
| Swing, Day, forecast and Claude's families (Phase 4, B7b; ADR 0051): the Opening Range and Forecast (P(up), expected return, refitted on the past at each session, week or month) indicators; Swing (pullback in a daily trend, band reversion outside trends, hourly breakout) and Day (opening-range breakout, reversion to VWAP, momentum burst) families on Alpaca's bars, a forecast family in every profile; Claude proposes families for a profile from the ones already there (no data, no result), walked like the others and removable | ✅ Done |
| Replay and practice (Phase 4, B6; ADR 0049): a backtest replays with the Bar Replay (the results panel shows only what is known at the cursor, an open trade grows on the chart); Practice in the replay bar trades by hand (Buy, Sell, Close, a stop each; fills at the next open with the tab's capital, costs and size; the strategy hidden until the end), then compares you with the strategy and buy-and-hold over the same bars and keeps the session; learn pages Backtesting honestly, Position sizing and one per profile, linked from the Strategy tab | ✅ Done |
| Final models per profile (Phase 4, B7), paper agent (Phase 5) | 🗺️ Roadmap |

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) (installs Python 3.13 for you), Node.js 22+, Git.

### Windows (PowerShell)

```powershell
# one-time: allow local scripts
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
# install uv if needed
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# reload PATH so this window sees uv (or open a new, non-admin PowerShell window)
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"

# clone into your user folder - never inside C:\Windows\System32 (no write access there)
cd $HOME
git clone https://github.com/tamirgabgab/trade-nig-view.git chartlab; cd chartlab
Copy-Item .env.example .env        # optional API keys
.\scripts\setup.ps1                # backend + frontend dependencies
.\scripts\dev.ps1                  # backend :8000 + frontend :5173
.\scripts\test.ps1                 # all tests, lint, typecheck
.\scripts\install-shortcut.ps1     # optional: "ChartLab" icon on the Desktop and in Start
```

After `install-shortcut.ps1`, double-click **ChartLab** on the Desktop: it downloads the latest version
(`git pull --ff-only`, libraries reinstalled only if they changed), starts the backend and the frontend and
opens the app in your browser. Offline or if the pull fails, it starts the version already on disk. Close the
black ChartLab window to stop it. To update without starting: `.\scripts\update.ps1`.

Maintenance scripts:

```powershell
.\scripts\make-fixtures.ps1        # download daily + 1h fixtures from Yahoo, test, commit and push them
.\scripts\install-collector.ps1    # once: collect 1m/5m/1h bars every weekday at 23:30 (Task Scheduler)
.\scripts\collect-intraday.ps1     # collect them now (log: data\collect-intraday.log)
.\scripts\gen-api.ps1              # after a backend API model change: regenerate openapi.json + schema.ts
```

> **Windows with Smart App Control on:** use the official, signed Python from python.org instead of uv's
> downloaded Python (SAC blocks its unsigned `.pyd` files):
> `winget install -e --id Python.Python.3.13`, then
> `[Environment]::SetEnvironmentVariable('UV_PYTHON_PREFERENCE','only-system','User')`, open a new PowerShell,
> delete `backend\.venv` and run `.\scripts\setup.ps1` again.

### macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone <repo-url> chartlab && cd chartlab
cp .env.example .env
./scripts/setup.sh
./scripts/dev.sh
./scripts/test.sh
```

Pip fallback (no uv): `cd backend; python -m venv .venv; .venv\Scripts\Activate.ps1; pip install -e . httpx2 pandas-stubs pyright pytest pytest-cov hypothesis ruff`
(add `ta-lib` for the TA-Lib reference tests).

Then open http://localhost:5173 (app) and http://127.0.0.1:8000/api/docs (API docs).

Offline mode: set `OFFLINE=1` in `.env` to serve committed fixture data only (no network). The real fixtures
(`backend/fixtures/`) are committed only once `.\scripts\make-fixtures.ps1` has run on a machine with internet
access; until then offline mode has no symbol data.

End-to-end tests (Playwright + Chromium; they start their own backend on synthetic data, ports 8010/5183):

```bash
cd frontend
npx playwright install chromium   # once
npm run e2e -- --trace off
```

On the chart: type any letter to search symbols; press `/` to add an indicator (gear icon on its legend row = live
settings); range buttons (1D … All) pick a fitting interval; scrolling to the left edge loads older history.

Indicator verification: `cd backend; uv run python -m pytest tests/golden` writes a scoreboard to
`backend/.reports/indicator_scoreboard.csv`. To cross-check against TradingView, type the values listed in
`backend/tests/golden/tv_crosscheck.json` (two or three dates per indicator; instructions inside) and run the tests.

## Project layout

```
backend/    FastAPI app, data providers + cache, indicators, analysis, storage, tests
frontend/   React + TypeScript + Vite app, ChartEngine wrapper, drawings, UI components
docs/       ROADMAP, ARCHITECTURE, TRADINGVIEW_RESEARCH, ADRs, indicator learn pages
strategies/ your Python strategies (see strategies/README.md), with an example
scripts/    setup / dev / test / lint / update / gen-api scripts (PowerShell + bash), make-fixtures and
            install-shortcut (PowerShell)
```

## Documentation

- [Roadmap](docs/ROADMAP.md) · [Architecture](docs/ARCHITECTURE.md) · [TradingView research](docs/TRADINGVIEW_RESEARCH.md)
- [Architecture decision records](docs/adr/README.md)
- [CLAUDE.md](CLAUDE.md) — operating manual for AI-assisted development sessions

## Data sources and terms

ChartLab is a private, local research tool. Market data comes from:

- **Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance)** (default, no key). Unofficial API; Yahoo's
  data is intended for personal use. Rate limits are undocumented — ChartLab throttles and caches aggressively.
- **[Tiingo](https://www.tiingo.com/)** (optional key, free tier) — fallback for stocks and ETFs.
- Optional key-based providers (later): Twelve Data (free tier is internal, non-display use only), Massive (formerly
  Polygon.io), Stooq.
- Committed CSV fixtures: today only small synthetic test fixtures (`backend/tests/fixtures/`); real snapshots for
  offline use (`backend/fixtures/`) are pending until `make-fixtures.ps1` runs.

Respect each provider's terms. Do not redistribute downloaded data.

**Claude (Anthropic API, optional key):** only when you press Translate (or Explain in words, for a research) in the Strategy tab, your text (or the research's numbers), the
conversation so far, the app's indicator, profile and symbol lists and the chart's symbol are sent to Anthropic under
your API key's terms. Propose ideas sends your goal, the profile, the strategy in the tab and the in-sample results
(never the symbol, the dates or the out-of-sample results). No bars are sent, and the key stays in the backend (it goes only in that request's header).

## Disclaimer

ChartLab is for education and research only. **Nothing in this project is financial advice.** Indicator values,
backtests and any agent output may be wrong. The project contains no real-money trading functionality and never will
without a separately designed phase.

## Attribution

Charts are rendered with [TradingView Lightweight Charts™](https://github.com/tradingview/lightweight-charts)
(Apache License 2.0), Copyright © TradingView, Inc. The TradingView attribution logo on the chart is kept enabled.
ChartLab is not affiliated with TradingView; "TradingView" is a trademark of TradingView, Inc.
