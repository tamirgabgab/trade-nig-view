# ADR 0049 — A backtest in replay, practice by hand, and the learn pages on backtesting (B6)

- Status: Accepted (2026-11-29)

## Context
B6 of `docs/PHASE4_PLAN.md`: learn pages (Backtesting honestly; Position sizing; one page for each trading style),
replaying a backtest bar by bar (trades appear as they happen, the equity grows with the cursor), and a practice mode
where the user trades by hand in replay with the backtester's accounting, compared with the strategy and
buy-and-hold: the bridge to Phase 5's paper agent. The user's answers before B6 (2026-11-29) are in the plan:
- **The pages:** the two main pages and four profile pages, with the labs that exist.
- **Replay:** the backtest replays through the existing Bar Replay, the panel showing only what is known at the
  cursor.
- **Practice controls:** Buy, Sell, Close and a stop in the replay bar. Fills at the next open, as the tab's size and
  costs.
- **Positions:** long and short, one position, a stop for each order (the engine and its golden model extended).
- **Hidden strategy:** the strategy stays hidden until the practice ends.
- **The comparison:** from the practice's first bar to the cursor.
- **Sessions:** kept in a list. Not counted among the trials.

## Decision
- **The engine** takes `stops`: the stop, % of the fill, of an entry filled at each bar (NaN, or none given: the
  exits' stop). Indexing by the fill's bar is unambiguous for every fill kind (next open, a calendar rule's open or
  close). The golden model carries the same rule; the property test draws per-bar stops. Two mutations fail it: the
  stop of the bar before, and stops ignored. Every earlier result is unchanged (no `stops`, no change).
- **`/api/backtest` takes `cursor`:** the last bar shown, as `/api/bars` gives times. The run is cut there: the bars
  and the signals up to it, an open trade closed at its close. It is the same implementation, as if the data ended
  there, and it equals the run with `until` on daily bars. A replay's partial runs are not recorded among the trials.
- **The results panel follows a replay** of the run's own symbol and interval. It asks for the cut run, debounced
  (250 ms) and with the last result shown meanwhile. A trade still open at the cursor is drawn on the chart from its
  entry to the cursor, marked at the cursor's close.
- **Practice:** `/api/practice/run`.
  - **Orders to signals:** each order, placed on a bar, becomes signals on it (`buy`: a long entry and a short exit;
    `sell` the mirror; `close`: both exits). The engine's own rules then act on them: a reversal is an exit and the
    opposite entry, a buy while long does nothing. The entry fills at the next open with the order's stop.
  - **The run:** the tab's size and costs, no other exit, no trade cap, from the practice's first bar to the cursor
    (two bars at least). An order on the cursor has no bar to fill at yet. Orders must come forward in time (one on
    an earlier bar than the order before it was placed with hindsight: a 422), and the replay bar hides its jumps
    while a practice runs; exiting or restarting the replay drops the practice. Entries that got no size (a fixed
    risk without a stop %, a volatility target or a VaR cap before its history) are counted and shown. Times are
    typed (`date | int`): a malformed one is a 422.
  - **The result:** buy-and-hold over the same bars comes always. The strategy of the tab comes with `compare`: its
    signals cut at the cursor, from the same first bar.
  - **Sessions:** `/api/practice/sessions` keeps an ended one (the request, compared, with its three metrics) in
    `DocumentStore("practice")`, lists them newest first, deletes one.
- **The frontend:**
  - **The replay bar:** Practice (it needs a strategy in the tab), then Buy, Sell, Close, Stop %, the running result
    and End practice. The bar wraps to a second line rather than leave the chart.
  - **While practising:** the strategy's signals and trades leave the chart, and the results panel shows only the
    Practice tab. It shows your equity against buy-and-hold and your trades, refreshed as the cursor settles. Buy is
    off while long and Sell while short (they would change nothing, not even the stop).
  - **A replay before the run's first bar** shows "nothing traded yet", never the whole run.
  - **After End practice:** you, the strategy and buy-and-hold over the same bars (`MetricsTable` takes a `You` column
    and a column name; `EquityChart` a label), and the kept sessions to show again or delete. A replay ended
    mid-practice leaves it to discard.
- **The learn pages** (concept pages, existing labs): *Backtesting honestly* (lookahead, survivorship, costs,
  overfitting with the expected best Sharpe of $N$ trials and the Deflated Sharpe, luck, a routine), *Position
  sizing* (the app's sizes, a fixed risk, a volatility target, the Kelly fraction and the drawdown odds at a fraction
  of it, the VaR cap), and *The Day / Swing / Position / Long-term profile* (bars a year, typical costs, the history
  and the trades a conclusion needs). Five glossary terms. The Strategy tab links to them: the profile, the size,
  Research and Evaluate.

## Consequences
- **One implementation:** a replay and a practice add no new accounting. Every number comes from the engine through
  the same path as a backtest.
- **Practice accounting:** a manual order acts at the next open, like every signal, so a click on a bar never fills at
  a price seen on that bar.
- **Survivorship:** the pages say it cannot be fixed with the data at hand. Buy-and-hold of the same symbol is the
  benchmark that shares its luck.
- **Cost of a replay:** each settled replay step runs a backtest (or a practice) again, about 0.1 s on daily history.
