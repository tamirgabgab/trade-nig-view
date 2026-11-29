# Phase 4 — Strategies and backtesting: the plan

> Written at Review 2 (2026-11-26). One round per session, as in Phases 1–3: a Hebrew plan and questions first, then
> the round, the full suite, the cleanup pipeline (CLAUDE.md §9) and a demo checklist. Every number the backtester
> reports is treated like an indicator: a golden model, directed cases, properties and a stated tolerance.
> **Paper only (CLAUDE.md §10):** nothing here places an order anywhere.

> **Order (the user, 2026-11-27):** Phase J (withdrawals, `WITHDRAWAL_PLAN.md`) and Phase K (synthetic symbols and
> completions, `ROADMAP.md`) run before this phase. Phase K's shuffled copy of a real symbol is an input to B4's
> honest evaluation: a strategy can be run on reordered histories of the same symbol.

## Goal
Write a trading idea as rules, run it on a symbol's history with realistic fills and costs, and see honestly whether
it worked: trades on the chart, an equity curve against buy-and-hold, the standard metrics, and the tests that tell
skill from luck (out-of-sample, walk-forward, multiple-testing corrections). The same engine later runs on a
watchlist (screener, portfolio) and, in Phase 5, drives a paper agent.

## Trader profiles: the organising principle (user, 2026-11-26)
Every strategy, forecast model, default and report in Phase 4 belongs to one of **four trader profiles**, set by how
often the trader acts. The user picks a profile; the whole Strategy tab (intervals, horizons, costs, constraints,
evaluation windows, metrics) follows it. **The final models of Phase 4 are one honest, validated model set per
profile** (B7).

| Profile | Trades at most (default cap, a parameter) | Decision bars | Context bars | Typical hold | Forecast horizon | Overnight |
|---|---|---|---|---|---|---|
| **Day** | 10 a day | 5m (15m) | 1h, the day's open, the previous close | minutes to hours | the next 1–12 bars (≤ 1 hour), the rest of the session | none: flat at the close |
| **Swing** | 10 a week | 1h | 1D | hours to ~10 days | 1–10 daily bars | allowed |
| **Position** | 10 a month | 1D | 1W | days to weeks | 5–20 daily bars | allowed |
| **Long-term** | 12 a year | 1W (1M) | 1M | weeks to months | 1–12 months | allowed |

What a profile fixes (`TraderProfile` in the backend, one object per profile, tested):
- **The trade cap**, enforced by the engine per calendar period in the exchange time zone (a day, an ISO week, a
  month, a year): a signal past the cap is skipped and counted in the report, never silently dropped.
- **Intervals:** the decision interval and the context intervals (a higher interval's values reach a lower one only
  once its bar has closed: no lookahead across intervals).
- **Session rules:** the Day profile is flat at the session close and opens nothing in the last N minutes; the others
  may hold overnight and over weekends (gaps are part of their risk).
- **Default costs:** per-trade costs matter most for Day (spread, commission on every trade), much less for
  Long-term (where turnover and holding time dominate).
- **Forecast horizons and models:** the OHLC forecast (ADR 0010) and the HAR volatility forecast (ADR 0011) are
  refitted per profile on its decision interval with its horizons; features stay causal.
- **Evaluation windows:** walk-forward windows sized to the profile (Day: weeks of 5m bars; Swing: months of 1h;
  Position: years of 1D; Long-term: decades of 1W), and a minimum number of trades before any statistic is shown
  (e.g. 30), with a warning when the history cannot supply it.
- **Metrics in front:** Day: the distribution of daily P&L, the worst day, trades a day, hit rate and average
  win/loss; Swing and Position: Sharpe, max drawdown, profit factor, exposure; Long-term: CAGR, max drawdown and its
  length, the gap to buy-and-hold, turnover.

### Data per profile (the main constraint)
| Profile | Data needed | What Yahoo gives | Consequence |
|---|---|---|---|
| Day | 5m/15m, years | 2m … 90m: only the **last 60 days** (10m built from 5m); 1m: 30 days | not enough history for honest statistics out of the box |
| Swing | 1h, years | 1h: ~730 days | about 2 years: enough for a first evaluation, growing with the cache |
| Position | 1D, decades | full daily history | fine |
| Long-term | 1W/1M, decades | resampled from 1D | fine |

Intraday history (round **D0**, done 2026-11-26, ADR 0017): 1m, 2m, 5m, 10m, 15m, 30m and 90m bars, everything ever
downloaded stays in the cache so history **accumulates**, and a daily collector (a Windows scheduled task that runs
`scripts/collect-intraday.ps1` after the US close) keeps the 30/60-day windows from leaving gaps. After a year of
collecting, the Day profile has a year of minute bars. A paid data source (data only, never a broker) is the other
way, for the user to decide. Phase A ([ALPACA_PLAN.md](ALPACA_PLAN.md), planned 2026-11-28) proposes Alpaca's market-data API:
1m bars since 2016, data only, once the user approves an amendment to CLAUDE.md §10 (Alpaca is also a broker).

## What Phases 1–3 already give us
| Piece | Where | Used for |
|---|---|---|
| Causal bars up to a cursor | `BarService.get_bars(until=...)` | the backtest never sees the future |
| 35 causal indicators, one implementation | `indicators/`, `check_no_lookahead` | signals |
| Rule conditions on indicator outputs and prices (`lt`, `gt`, `crosses_above`, `crosses_below`, `ago`) | `analysis/conditions.py` | entry and exit rules |
| Event studies (forward returns after a signal vs every bar) | `analysis/events.py` | a quick "is there an edge" check before a full backtest |
| Forecast quantiles, HAR volatility, VaR/ES, regime label | `analysis/forecast.py`, `volatility.py`, `risk.py`, `regime.py` | filters and position sizing |
| Synthetic markets with known answers | `analysis/synthetic.py` | known-answer tests and tool calibration |
| Trade plan zones, markers output, background tint | `drawings/render.ts`, `chart/` | trades on the chart |
| Replay clock | `replayStore`, R7 | stepping through a backtest bar by bar |

## Conventions (decided now, open to the user's change in B0)
- **Decision at the close of bar t, fill at the open of bar t+1** (default). A same-bar-close fill is an option,
  marked "optimistic" in the results.
- **Stops and targets inside a bar:** the open first; if the bar gaps through the level, the fill is the open.
  If both the stop and the target are inside one bar, the **stop counts first** (conservative), unless the
  Brownian-bridge option (from the trade plan, ADR 0012) is chosen.
- **Prices:** dividend-adjusted by default (ADJ), so returns include dividends; unadjusted is an option.
- **Known biases, stated in the UI:** the universe is today's (survivorship), Yahoo's history can be revised, and
  1h history is about two years deep.

## Rounds

### D0 — Intraday data for the Day profile (M) — ✅ done 2026-11-26 (ADR 0017)
- 1m and 5m base intervals from Yahoo (30 and 60 days), 2m and 10m/15m/30m/90m resampled from them, cached and
  accumulated (older bars rescaled after a split); sessions and adjustment as for 1h; replay and indicators work on
  them unchanged.
- `scripts/collect-intraday.ps1` + `install-collector.ps1` (a weekday Windows scheduled task) refresh 1m, 5m and 1h
  for every watchlist symbol; the minutes menu and a line under the legend show how far back each interval goes.
- Tests: the 1m request chunks, resampling counts, totals and no lookahead for every minute interval, 5m blocks of an
  hour equal the 1h bars, a split keeps the older bars rescaled, the collector on fixtures, E2E on 15m bars.

### B0 — Trader profiles, strategy model and signals (M) — ✅ done 2026-11-28 (ADR 0036)
- **`TraderProfile`** (the four profiles above) in the backend and a profile picker at the top of the Strategy tab;
  the chart opens on the profile's decision interval.
- A **strategy document** (stored like layouts, `DocumentStore("strategies")`): name, **profile**, symbol(s), side
  (long, short or both), entry rules and exit rules as groups of conditions (AND within a group, OR between groups),
  filters (regime label, volatility percentile, forecast P(up) above a level), and exits (the opposite signal, a stop
  and a target in % or ATR multiples, a time stop in bars, a trailing stop).
- **Signal evaluation**, vectorised and causal: entry and exit booleans per bar from the same `conditions.py`.
- `POST /strategies/signals` (the booleans and the bars they fire on) and `GET/PUT/DELETE /strategies/{name}`.
- **Tests:** hand vectors; the property that signals are prefix-invariant (`check_no_lookahead` on the signal
  arrays); a strategy round-trips through storage; bad rules are a 422.
- **Output:** signals as markers on the chart (no trades yet).

### B1 — The backtest engine, one symbol (L) — ✅ done 2026-11-28 (ADR 0037)
- A **bar loop** in Python (25 years of daily bars is about 6,300 iterations; a year of 5m bars about 20,000: fast
  enough; vectorise later only if B4's sweeps need it): position state (flat, long, short), pending orders, fills at
  the next open, stop and target and trailing exits inside the bar by the conventions above, mark-to-market at each
  close; **the profile's trade cap and session rules** (the Day profile closes at the session's end).
- **Outputs:** the trade list (entry and exit time and price, reason, P&L in money and %, R multiple, MAE and MFE,
  bars held), the equity and drawdown curves, exposure, and buy-and-hold over the same bars as the benchmark.
- **Metrics:** total return, CAGR, annualised volatility, Sharpe, Sortino, max drawdown and its length, Calmar, win
  rate, profit factor, expectancy, average R, exposure, trade count. Formulas in the docstrings and on a learn page.
- `POST /backtest` (a strategy inline or by name, a date range or `until`).
- **Tests (the engine is the DUT):**
  - a scalar golden model of the same loop, written independently, equal to 1e-9 on every bar of every curve;
  - directed scenarios with hand-computed trades: a gap through the stop, stop and target in one bar, a trailing stop
    that ratchets, a time stop, a signal on the last bar (no fill);
  - properties: no lookahead (a backtest to `until` equals the prefix of the full one); equity = cash + position value
    on every bar; determinism; a strategy that never trades equals cash;
  - metrics checked against known series (a constant return, a single drawdown).

### C0–C3 — Composing and researching strategies in the tab (asked for by the user, 2026-11-28; before B2)
All work with strategies happens in the Strategy tab, without code and without the chat. Four rounds, each with its
own demo and approval:

- **C0 — Calendar rules and the rule editor (L, no language model).** ✅ done 2026-11-28 (ADR 0038)
  - A `calendar` indicator in the registry: weekday, day of the month, month, hour and minute (intraday, exchange
    time), the trading day of the month from its start and from its end (first and last trading day). Trading days
    from the exchange calendar (`exchange_calendars`: NYSE holidays and early closes, published in advance, so not
    lookahead); the library's Tel Aviv calendar fails to build, so TASE uses its weekdays (Sunday to Thursday, Monday
    to Friday from 2026-01-05) without holidays; 24-hour markets use Monday to Friday. The full indicator harness and
    a learn page.
  - `eq` and `in` in `conditions.py` ("weekday in {Monday, Tuesday}").
  - **Same-bar fills** for calendar rules only (the user, 2026-11-28): an entry or an exit may fill at the open or
    the close of the bar its calendar condition holds on ("buy Monday at the open, sell Wednesday at the close");
    a rule that reads a price or any other indicator fills at the next open, as before. Validated in the strategy
    model; the engine and its golden model extended.
  - In the tab: a rule editor (rows of indicator, operator, value or another output; long and short; entries and
    exits; OR groups; menus for weekdays and months; the fill), save as.
- **C1 — A strategy in free text (M–L).** ✅ done 2026-11-28 (ADR 0039). A text box; the backend sends the text to Claude (the official `anthropic`
  SDK, structured output in the shape of the strategy schema; the model chosen in the tab: Opus 5.5 by default,
  Sonnet 5.5 or Haiku 5.5) and gets rules as JSON plus the run (symbol, dates, profile, interval), what it
  understood, its assumptions and open questions, in the language the user wrote. Nothing runs before the user
  confirms or corrects. When rules cannot express it, a proposed Python file is shown and saved to `strategies/` only
  after an explicit confirmation (no sandbox). The key only in `.env`; without it the feature says so; tests use a
  mocked client. The text, the schema and the indicator list are what is sent (no bars, no keys).
- **C2 — Research in depth (L).** ✅ done 2026-11-28 (ADR 0041). After a run, automatic robustness runs: by year, at several costs, small variations
  of the rule (each one counted), the watchlist's symbols (cached bars only), by regime, and against shuffled copies
  of the symbol (K3) for a luck check. A summary from the numbers by a fixed template (reproducible, never
  promises), plus an optional explanation in words from Claude. A warning that B4 does the full walk-forward. Save
  and reopen.
- **C3 — The Research area and Ideas (M).** ✅ done 2026-11-28 (ADR 0043). In the tab: a goal in free text, a list of Ideas (each with its rules in
  words, the results on the held-out last 30 % of the history, the risks, how many variations were tried), and Run,
  Research deeper, Save, Show on chart. Ideas are stored (`DocumentStore("ideas")`). The first source: Claude
  proposes 3 to 5 variations of the strategy at hand, each backtested and researched as in C2. The rule that cannot
  be bypassed: every idea is tested on past data only, and the number of variations tried is shown.

### B2 — Results and trades on the chart (L)
✅ done 2026-11-28 (ADR 0044).
- The rule builder moved to C0; B2 is the results. They also show inside an Idea's card (C3).
- **Results:** the metrics table with buy-and-hold beside it; the equity curve (and buy-and-hold) and the drawdown
  under it (SVG, like the volatility cone); the trades table (a click scrolls the chart to the trade); a monthly
  returns heat map.
- **On the chart:** entry and exit markers and each trade as a box (green or red, like the trade plan's zones),
  toggled from the tab.
- **Tests:** Vitest for the pure parts (heat map bins, table formatting), E2E: build a rule, run, see trades on the
  chart and in the table, click one, save and reload.

### B3 — Costs, sizing and risk exits (M)
✅ done 2026-11-29 (ADR 0046).
- **Costs:** a commission (per share, % of value or fixed per trade) and slippage (bps, or a fraction of the bar's
  range), applied on both sides; a borrow cost for shorts (annual %).
- **Position sizing:** fixed units, fixed money, % of equity, **fixed risk** (the % of equity lost at the stop, the
  trade plan's formula), and **volatility targeting** (size by the HAR volatility forecast, V1). Leverage capped at 1
  unless the user raises it.
- **Risk exits:** ATR stop and trailing stop, a VaR-based size cap (R2).
- **Tests:** hand vectors of every cost and sizing rule; properties: a higher cost never raises net P&L; the fixed-risk
  loss at the stop equals the chosen % (before slippage).

### B4 — Honest evaluation (L)
✅ done 2026-11-29 (ADR 0047).
- **A source of Ideas** (C3): walk-forward searches and parameter sweeps put their results in the Research area. The
  Deflated Sharpe uses the Ideas' count of variations tried; walk-forward replaces C3's simple 70/30 hold-out and
  formalises C2's luck check.
- **In-sample and out-of-sample split**, and **walk-forward optimisation**: optimise the parameters on a rolling
  window, trade the next window with them, stitch the out-of-sample trades (the forecast's walk-forward pattern).
- **Parameter sweep:** a grid over one or two parameters, the metric as a heat map, the chosen point and how flat its
  neighbourhood is (robustness over a single best cell).
- **Luck vs skill:** a bootstrap of trades and of returns (the distribution of CAGR and max drawdown); the
  **Deflated Sharpe Ratio** (Bailey and López de Prado) for the number of variants tried; the **probability of
  backtest overfitting** (combinatorially symmetric cross-validation). The count of variants tried is tracked
  automatically, so the correction is never forgotten.
- **Breakdowns:** results by regime (G1), by volatility percentile (V1), long vs short, by year.
- **Calibration of the tool itself:** on `random_walk` scenarios the Sharpe of a strategy after costs centres on
  zero, and the Deflated Sharpe rejects about 5 % of them; a test checks both.

### B5 — Watchlist runs, portfolio and screener (M)
✅ done 2026-11-29 (ADR 0048).
- Builds on C2's watchlist runner. The portfolio comes in equal weight and in risk parity (inverse volatility), with
  a risk level the user chooses (the user, 2026-11-28).
- Run a strategy over a watchlist: a table per symbol (the metrics), sortable; an equal-weight portfolio of the
  symbols' strategies with its own equity curve and metrics (rebalanced at trades).
- **Screener:** which symbols' rules fire on the last bar, with filters (regime, volatility percentile, forecast
  P(up)); a click opens the chart with the strategy's markers.
- Cache-first and rate-limit aware: a watchlist run reads cached bars and refreshes at most the stale ones.

### B6 — Learn pages and the replay link (M)
✅ done 2026-11-29 (ADR 0049).
- The calendar learn page comes with C0; "Backtesting honestly" links to the research of C2.
(Also per profile: a learn page for each of the four trading styles: what the numbers mean for it, its typical
costs, and the history it needs.)
- Learn pages: **Backtesting honestly** (lookahead, survivorship, costs, overfitting, the Deflated Sharpe) and
  **Position sizing** (fixed risk, volatility targeting, the Kelly fraction and why to use less), with live widgets
  on synthetic markets.
- **Replay a backtest:** step through it bar by bar; trades appear as they happen, the equity curve grows with the
  cursor.
- **Practice mode:** the user trades by hand in replay (buy, sell, a stop) with the same accounting and metrics as
  the backtester; the results compare the user with the strategy and with buy-and-hold. This is the bridge to the
  Phase 5 paper agent.

### B7 — The final models: one validated set per profile (L)
B7a ✅ done 2026-11-29 (ADR 0050); B7b ✅ done 2026-11-29 (ADR 0051). Split in two (the user, 2026-11-29): **B7a** the leaderboard, its UI, saving v1, the synthetic tests and the
Position and Long-term families (full daily history); **B7b** Swing and Day on Alpaca's 1h and 5m bars, the
forecast-driven rules and the families Claude proposes.
- The leaderboard per profile lives in the Research area (C3); every final model is an Idea. Claude may propose
  strategy families as a further source, always tested walk-forward.
- For each profile, a **model set**: the strategy families that suit it (e.g. Day: opening-range breakout, VWAP
  reversion, momentum bursts; Swing: pullbacks in a trend, RSI and Bollinger reversion by regime; Position: MA and
  breakout trends with volatility sizing; Long-term: trend and momentum on weekly/monthly bars, buy-and-hold with a
  regime or drawdown filter), plus forecast-driven rules (enter when the profile's forecast P(up) and the expected
  move beat the costs).
- Each family is tuned **walk-forward only**, under the profile's trade cap and costs, on several symbols; the
  results go to a **leaderboard per profile** ranked by the out-of-sample Deflated Sharpe, with the trade count, the
  worst drawdown and buy-and-hold beside it. A model that does not beat buy-and-hold after costs says so.
- The chosen model of each profile is saved as a named strategy ("Day — v1", …) the user can open, replay, practise
  against (B6) and, in Phase 5, hand to the paper agent. Re-running the leaderboard later (new data) gives v2.
- Tests: the leaderboard on synthetic markets ranks a planted edge first and finds nothing on a random walk.

## Order and size
D0 can run first or in parallel with B0–B2 (only the Day profile needs it). B0 → B1 → B2 is the core (a usable
backtester for the Swing, Position and Long-term profiles after three rounds). B3 and B4 make the numbers honest; B5
and B6 widen and teach; B7 delivers the final per-profile models. Sizes: D0 M, B0 M, B1 L, B2 L, B3 M, B4 L, B5 M,
B6 M, B7 L. Before B2: C0 L, C1 M–L, C2 L, C3 M (the user, 2026-11-28). Noted for later: the Day profile's early
closes from the exchange calendar (B3), which removes B1's guess at the next open.

## Architecture notes
- New backend package `app/backtest/` (`strategy.py` models, `signals.py`, `engine.py`, `metrics.py`,
  `evaluation.py`), routers `api/strategies.py` and `api/backtest.py`; the engine and fill conventions get an ADR at B1 and the evaluation statistics one at B4 (numbered
  after Phase H's, which runs first).
- Frontend: `components/StrategyPanel` and friends, `api/backtest.ts`, a `strategyStore`; trades drawn by a
  `TradeLayer` primitive in `chart/` (the only place that imports the chart library).
- Performance targets: one daily backtest over 25 years under 200 ms on the server; a 100-point sweep under 5 s.

## The user's answers (2026-11-28, before B0)
1. **Authoring:** both: a rule builder and strategies written in Python files (`strategies/` at the repo root, in
   git).
2. **Side:** long and short, always.
3. **Fills:** the next bar's open (the recommendation).
4. **Profiles first:** Position, then Swing and Long-term, Day last.
5. **Day data:** the data collected so far (D0); a paid feed (Phase A) later.
6. **Results:** net profit after costs, or the equivalent net annual return, comes first (B2, B3).
7. **Portfolio (B5):** both equal weight and risk parity, with a risk level the user chooses.
8. **Trade cap:** 10 (12 for Long-term) is only a default parameter; the profiles differ by the period it counts
   over, and a higher cap that earns more out of sample may be chosen (B4, B7).
9. **Both entries on one bar:** take the side whose closed trades so far earned more per unit of time (net annual
   return), causally; neither while it cannot tell (B1).

## The user's answers before B1 (2026-11-28)
1. **An opposite entry while in a position:** chosen from the past. After each earlier opposite entry whose window
   of H bars has ended, the engine scores reversing, closing and holding by the net annual return over that window;
   the best average decides. Until 5 such windows have ended it reverses. H is a parameter (by default the profile's
   long horizon: Day 12, Swing 70, Position 20, Long-term 12 decision bars). A **hindsight ceiling** (the same run
   deciding with the future window) is shown beside it, for comparison only.
2. **Both entries on one bar while flat:** the side whose closed trades earned the higher net annual return, after 5
   closed trades on each side; neither before.
3. **Size:** 100 % of equity, compounding (B3 adds the other sizing rules).
4. **Costs:** a simple cost per side as a percent of the traded value (0.05 % by default) from B1, so every number
   is net (B3 adds the full cost model).
5. **UI:** a minimal results table in the Strategy tab (B2 adds the equity curve and the trades on the chart).
6. **Sharpe and Sortino:** a risk-free rate of 0.

## The user's answers before C0 (2026-11-28)
1. Four rounds, C0 to C3, each with its own demo and approval.
2. The official `anthropic` SDK; the model is the user's choice in the tab (Opus 5.5, Sonnet 5.5, Haiku 5.5).
3. The user has an API key and puts it in `.env`.
4. Holidays from `exchange_calendars`.
5. Same-bar fills for calendar rules only.
6. Claude answers in the language the user wrote; the app's own labels stay English.
7. The research summary from a fixed template, with Claude's explanation as an option.

## The user's answers before C1 (2026-11-28)
1. An answer that fails the app's checks is sent back to Claude once, automatically.
2. A correction continues the same conversation (kept in the open tab only).
3. The effort is chosen in the tab (low, medium or high; medium by default).
4. Each answer shows its tokens and an estimated cost.

## The user's answers before C2 (2026-11-28)
1. Research runs from a Research button after a backtest (a backtest alone stays fast).
2. Variations: each number of the rules one at a time, at ±10 %, ±25 % and ±50 % (six a number); all counted.
3. The luck check runs on 50 shuffled copies of the symbol.
4. The watchlist runs use the watchlist open in the app, cached bars only.
5. Claude's explanation of a research is in English (the template summary too, as the whole UI).
6. Costs: 0, the backtest's cost, twice and four times it.
7. A research is saved in a list of its own (with a copy of its strategy and settings), the list C3 builds on.
8. The Day profile (minute bars) skips the luck check with a note: the shuffled copies are daily.

## The user's answers before C3 (2026-11-28)
1. Claude sees the in-sample results only (the first 70 %); the out-of-sample results are never sent to it.
2. Every idea is saved at once, and counted (failed and deleted ones too).
3. Ideas are rules only (no Python), and may be new strategies, not only variations of the one in the tab.
4. Research deeper runs on the in-sample bars only (`until` the day before the split).
5. The user picks 3, 4 or 5 ideas a request (3 by default).
6. A fixed 70/30 split of the bars of the chosen range (or of the whole history); its dates are shown.
7. An idea's words (why, risks) are in the goal's language; metric names stay English.
8. The count of ideas tried is grouped by goal and symbol, across sessions; deleted ideas stay counted.

## The user's answers before B3 (2026-11-29)
1. The position size belongs to the strategy (saved with it, Claude and ideas may set it); the costs to the backtest.
2. A detailed cost model (commission a %, a unit or a fill; slippage in bps or a % of the bar's range; a short's
   borrow), its defaults keeping today's results (0.05 % commission, no slippage, no borrow).
3. Whole units for stocks and ETFs, fractions for the rest.
4. No leverage: never more than the equity.
5. Volatility targeting by the HAR forecast of V1 (15 % a year by default).
6. A VaR cap as an option (off by default; a one-bar 99 % VaR at most 2 % of the equity when on).
7. Fix B1's metrics now (from the capital, not the first equity).
8. The Day profile's early closes from the exchange calendar.
9. Extend the golden model to the new rules (approved).
10. Fixed-risk sizing without a stop is refused when the strategy is saved.
11. Cash not invested earns nothing.

## The user's answers before B7 (2026-11-29)
B7a:
1. The families are built-in rules strategies (open in the editor); a Donchian Channels indicator is added with the
   full harness so breakouts are rules too.
2. A fixed set of symbols per profile, shown in the leaderboard and editable.
3. A family's rank is the median of its out-of-sample Deflated Sharpe across the symbols; beside it, on how many
   symbols it beat buy-and-hold after costs.
4. A final holdout: the last 30 % (as C3) stays out of all tuning and of the family choice; only the chosen model is
   run on it.
5. The leaderboard runs as a background job in the app with a progress bar; each finished part is saved at once, so
   a run stopped midway resumes where it stopped.
6. The trials: every family of the profile together, on each symbol (the conservative count).
7. Default costs per profile (0.05 % commission; slippage Day 3 bps, Swing 2, Position and Long-term 1; a short's
   borrow 1 % a year), shown and editable.
8. Walk-forward windows per profile (Long-term 10 years in sample and 3 out, Position 4 and 1, Swing 1 year and 3
   months, Day 3 months and 1), editable.
9. Each family runs twice: long only, and long and short; both compete and both count among the trials.
10. When nothing beats buy-and-hold after costs, the best is still saved as v1, marked so in its name and
    description.
11. A family needs 30 out-of-sample trades over all the symbols to be ranked ("not enough trades" otherwise).
12. v1 keeps the numbers checked on the holdout (the last window's); you save it with Save as v1, the top row marked.

B7b:
13. Day and Swing run on Alpaca's SIP bars since 2016 (5m and 1h), filled by the existing backfill command, US
    stocks and ETFs; the real runs are on the user's machine, the tests on synthetic markets.
14. An `opening_range` indicator (the high and low of the session's first minutes, known once the range has closed),
    full harness, so the opening-range breakout is rules.
15. A causal forecast indicator (P(up) and the expected move at the profile's horizon, refitted on the past only),
    full harness and a learn page, and a forecast family in each profile.
16. A button asks Claude for up to three more families for a profile (rules; model and effort as in C3), each
    walked forward like the built-in ones and counted; Claude never sees the holdout.

Two details decided while planning (2026-11-29): in each window the point is chosen jointly, by the median of its
in-sample scores over the symbols, so v1 has one set of numbers; and the holdout starts on one date for every symbol
(at 70 % of the span from the set's earliest bar), so no symbol's later bars inform a choice checked on another's
holdout.

## The user's answers before B6 (2026-11-29)
1. Learn pages: Backtesting honestly and Position sizing, and one page for each of the four profiles (Day, Swing,
   Position, Long-term).
2. The pages use the labs that exist (no new widget kinds).
3. A backtest replays through the existing Bar Replay: an open trade shows from its entry and grows with the cursor,
   and the results panel shows only what is known at the cursor (the equity, the drawdowns, the closed trades, the
   months and the metrics so far).
4. Practice mode: Buy, Sell and Close buttons and a stop in the replay bar; an order fills at the next bar's open, as
   the backtester's, with the tab's capital, costs and sizing; a Practice tab compares the user with the strategy and
   with buy-and-hold over the same bars.
5. Practice sessions are saved, in a list of their own (the bridge to Phase 5's paper agent).
6. Long and short, one position at a time, a stop optional.
7. The size as in the tab.
8. The strategy's signals and trades stay hidden until the practice ends.
9. A stop for each order (the engine and the golden model learn a stop set at the entry).
10. The comparison runs from the practice's first bar to the cursor; a position still open closes at the last close.
11. A practice session is not counted among the trials (the user's own decisions, not a configuration of rules).

## The user's answers before B5 (2026-11-29)
1. A Watchlist section in the Strategy tab (under Evaluate); its results as new tabs of the results panel.
2. The symbols are the watchlist open in the app.
3. The bars come from the cache; only the stale ones are refreshed (the rate limiter as always).
4. The portfolio shares one capital: each symbol's entry takes its weight of the portfolio's equity at that moment
   (equal weight 1/N, or risk parity); idle cash waits; no trades between entries.
5. The risk level is an annual target volatility: in risk parity each position gets an equal share of it (assuming
   full correlation, conservative); never more than the equity in all.
6. Risk parity weighs by the HAR volatility forecast (B3's) at the entry.
7. The portfolio is compared with buy-and-hold of the same symbols in equal weight, at the same costs.
8. Watchlist and portfolio runs are not kept: run again (as B2).
9. The screener shows the entries and exits on the last bar, long and short, and how many bars since the last
   entry.
10. Regime and volatility percentile always; the forecast's P(up) on request (it tunes a model per symbol).
11. The last bar is the last closed one: a bar still forming is left out.
12. A watchlist run counts in B4's trials, on each symbol (as a backtest on it), with each symbol's Deflated Sharpe.

## The user's answers before B4 (2026-11-29)
1. An Evaluate section under the backtest; its results as new tabs of the results panel (Sweep, Walk-forward, Luck).
   The point a sweep or a walk-forward chose is saved as an Idea, with its trial count.
2. The user picks each number's range and step; a sweep has 400 points at most.
3. The metric to choose by is the user's (Sharpe by default; net annual return, Calmar, net profit).
4. Walk-forward windows roll: 3 years in sample, 1 out; anchored on request; the lengths editable.
5. A persistent trial counter per set of rules and symbol, across sessions: sweep and walk-forward points, C2's
   variations and C3's ideas (and every backtest) count.
6. PBO by CSCV with 10 blocks.
7. A bootstrap of the trades and of the returns, 1,000 draws each (the 5/50/95 % points and the share that lost).
8. C3's 70/30 split stays; each idea card gets a Walk-forward button.
9. "The same strategy" is its rules without the numbers; a Python file is identified by its name.
10. A table by volatility tercile in C2's research.
11. A walk-forward has 100 points at most and runs as one request with a "running" note; every point of every
    window is counted.

## The user's answers before B2 (2026-11-28)
1. The results in a panel under the chart, like a strategy tester (tabs Overview, Performance, Trades, Monthly).
2. Each trade on the chart as markers and a box (green or red, with its return), toggled from the tab.
3. The equity chart shows the strategy, buy-and-hold and both drawdowns (a log scale on request).
4. The monthly heat map shows the strategy; its tooltip adds buy-and-hold's month.
5. An idea's card gets a Results button: the idea over its whole range in the panel, the split marked.
6. The trades by side (All, Long, Short) come now, in B2.
7. The panel opens after each Run backtest.
8. Results are not kept across a reload: the strategy is saved, the run is repeated.

