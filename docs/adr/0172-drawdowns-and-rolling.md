# ADR 0172 — Drawdown periods and rolling statistics of a backtest

- Status: Accepted (2026-12-17)
- Round: XY1 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-17, before XY1)". Builds on ADR 0053
  (the backtest's metrics), ADR 0131 (Settings › Calculations) and AG5 (Agents' rolling Sharpe).

## Context
A backtest showed one max drawdown, one Sharpe and one volatility for the whole run. They hide whether the worst
fall was long or short, whether it ever recovered, and whether a good Sharpe came from one stretch that has faded.
Agents already drew a rolling Sharpe of 63 sessions for the paper accounts, in its own function.

## Decision
- **Drawdown periods** (`app.backtest.drawdowns`): runs of the curve from the capital under its running peak, the
  same curve and peaks as `metrics.compute`, so the deepest period's depth is the max drawdown and the longest run
  `max_drawdown_bars` (property tests). Each has its peak, trough (the first lowest), recovery (or none) and depth.
  The response's `drawdowns` holds the 5 deepest of the strategy and of buy-and-hold, with bar times, indices into
  `equity`, and their lengths in trading days of the symbol's calendar (`calendar_for`, `sessions`) and in
  calendar days (answer 5).
- **Rolling statistics on session returns** (`app.backtest.rolling`, answer 2): a session's return is read on the
  equity at its last bar (`days`), so an intraday run rolls over days. The Sharpe and the volatility are scaled by
  252 sessions (365 for a coin) with Settings › Calculations' sigma and risk-free rate; the beta is
  `rolling_beta` on log returns against the run's buy-and-hold (answer 3), so it is not defined after a ruin. The
  response's `rolling` holds all three windows, 63, 126 and 252 sessions (answer 4), null for weekly and monthly
  bars, whose bars are not sessions. A window with no spread has no Sharpe (null) here; Agents' function keeps its
  0, its 63 sessions and its 0% rate as defaults, and `test_xy1_unchanged` shows its numbers did not move.
- **One tab** (answer 1): the results panel's **Risk over time** holds both periods tables above the three rolling
  charts, with a 63/126/252 picker; buy-and-hold has its own table and its line on the Sharpe and volatility charts,
  not on the beta's, which against itself is always 1 (answer 6). Overview's drawdown strip shades the strategy's
  5 periods. The tab's **Download CSV** writes both tables at full precision.
- **A learn page**, `drawdowns-rolling`, in LP's template (answer 7), its worked example computed by the app's own
  functions in `tests/unit/test_backtest_report.py`.

## Consequences
- `BacktestResponse` gains two fields, an addition only (the OpenAPI diff adds and removes nothing else). The
  snapshots of earlier rounds that compare the whole response leave the two keys out.
- A day outside the calendar's known range (the NYSE's starts in 1990, while daily history may go back further)
  counts the run's own bar days instead, found by the round's review.
- Only the 5 deepest periods are sent and downloaded; the shallow ones are not shown anywhere.
- The beta's benchmark is the symbol, not an index: the strategy against its own buy-and-hold. A benchmark of the
  user's choice is left for later.
