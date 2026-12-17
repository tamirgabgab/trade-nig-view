# ADR 0173 — Saved backtest runs, two side by side, and a printed report

- Status: Accepted (2026-12-17)
- Rounds: XY2 and XY3 (`docs/XY_PLAN.md`), in one session; the user's answers are in "Answers (2026-12-17, before
  XY2 and XY3)". Builds on ADR 0037 (the backtest), ADR 0047 (the trials) and ADR 0172 (XY1's periods and rolling
  statistics, which the report prints).

## Context
A backtest lived only as long as its query: the results panel ran it again after a reload, on whatever bars the
cache held by then, and two runs could not be put side by side. Nothing could be handed to someone else but CSV
files.

## Decision
- **Every finished run is saved, on the backend** (answer 1): `POST /backtest` saves its request and its response
  in `app.db`'s `backtest_runs` table (`app.storage.backtest_runs`), whoever asked: the Strategy tab, an idea's run,
  the `chartlab-backtest` skill. A replay's cut (`cursor`) is not saved, as it is not a trial.
- **The same run is one row:** the key is a hash of the request and the response. A reload of the page asks for the
  last run again and adds nothing; the same request on bars that grew since is a new row. A deleted row stays
  deleted when the same run comes again.
- **What is kept** (answer 4): the request as sent (`history_limit` too, `cursor` not), a summary for the list
  (symbol, interval, the strategy's name, first and last bars, bars, capital, total return against buy-and-hold's,
  a Python file's hash), and the whole response as JSON compressed with zlib. `GET /backtest/runs/{id}` returns the response as saved, without validating it
  against today's `BacktestResponse`, so a run saved before a later round adds a required field still opens
  (tested with a response from before XY1).
- **The strategy's name** is found on the backend: the example or the saved strategy with these very rules, else a
  Python file's stem, else *Unsaved* (a draft edited since it was saved). The name stays with the run when the
  strategy is deleted or renamed.
- **The cap** (answer 2): the newest 50 Recent runs, and, our addition, within 100 MB together (the newest always
  stays). A daily run of 6,500 bars takes about 0.9 MB compressed (the three rolling windows are most of it); a
  long intraday run may take several MB, so 50 of them could have grown `app.db`, and its daily backup, by GBs.
  A kept run, named with **Keep**, is outside both limits.
- **Delete with Undo:** a delete marks the row; `POST /backtest/runs/{id}/restore` clears the mark. Marked rows go
  for good on the next save after an hour, before the new run's key is looked up (the same run again is then
  saved anew).
- **Reopening never runs again:** the store's `Run` carries the saved run's id, and one hook (`useRunResult`)
  serves the results panel, the chart's trade boxes and the Strategy tab from `GET /backtest/runs/{id}` instead of
  `POST /backtest`. Nothing is counted among the trials (the Deflated Sharpe's count is unchanged). A replay does not
  cut a saved run (that would run it again on today's bars): it stays as it was saved.
- **The list and the comparison** (answers 3 and 5): **Saved runs** in the Strategy tab's Backtest section (open,
  keep, unkeep, delete, pick two); **Compare** in the results panel: both equities as a cumulative return from each
  run's own capital on one UTC time axis (a day at its midnight, intraday bars at their seconds), the metrics with
  B − A, and every leaf of the two requests that differs, the bars when the cache grew, a Python file's hash.
- **The report** (answers 6 to 8): **Print report** in the results panel's header, on every tab of a run, saved or
  not, mounts a report into `document.body`, drawn off screen at A4's text width (186 mm) so the SVG charts measure
  the width they print at, with `data-theme="light"` on white; it calls `window.print()` once the charts have
  measured, and unmounts on `afterprint`. While it is up, `body.printing-report` hides everything else in print
  and an `@page` rule inside it sets A4 portrait: printing anything else is unchanged. The first page holds the
  header, the key numbers, the equity with the drawdown strip, Performance and the trades by side, the 5 deepest
  drawdowns and the rolling Sharpe and volatility (63 sessions); the months and the first 10 trades start the
  second. `EquityChart` gained `controls={false}` to leave the Scale selector off paper.

## Consequences
- `app.db` grows by up to 100 MB of Recent runs, plus whatever is kept; it is in the daily backup.
- A saved run shows what was seen then; it does not follow later fixes to the engine. Running it again is
  **Run backtest** with the same strategy.
- The E2E test prints the report to a PDF with Chromium and checks it has at most two pages on 26 years of daily
  bars; a browser's own print margins may differ slightly from Chromium's.
- A run's split (an idea's first out-of-sample day) is not saved: a reopened idea run has no split line.
