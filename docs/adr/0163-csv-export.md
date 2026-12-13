# ADR 0163 — CSV export everywhere it helps (LP10)

- Status: Accepted (2026-12-13)
- Round: LP10 (`docs/LP_PLAN.md`); the user's answers are in "Answers (2026-12-13, before LP10)". Builds on ADR 0024
  (the Planner's CSV files), ADR 0105 and 0120 (numbers on screen: exports keep full precision).

## Context
The Planner was the only screen that saved its tables as CSV. The user wanted the same for the tables they analyse
elsewhere: a backtest's trades, the chart's bars with their indicators, the decision journal, the paper accounts,
the alerts' log, the screener, the leaderboard and the ranking.

## Decision
- **Made in the browser (answer 1).** Every table already holds the API's values at full precision (the backend
  rounds none of them before sending; `app.display.fmt` is only used in prose), so each file is built from the data
  on screen. No endpoint and no API change; `test_lp10_unchanged.py` holds the backtest, the journal and a paper
  account as recorded before the round (the alerts are held by `test_alerts_before_lp5.py`).
- **One button.** The Planner's `CsvButton` and `toCsv` moved to `components/` unchanged in what they write (a vitest
  snapshot of the Planner's bytes, recorded before the move). `toCsv` now writes NaN and the infinities as an empty
  cell and a boolean as `true`/`false`; `CsvButton` takes the table and the file's name as functions run on the
  click, so a table never downloaded costs nothing and the file's date is the day of the download.
- **The tables (answers 7, 9, 10).** `components/csvTables.ts` builds each one as a pure function: the backtest's
  trades and equity, the chart's bars, the journal's decisions (the main fields, the outcome and a column per tag
  group), a paper account's trades (the open ones too) and journal (its `detail` as JSON), the alerts' log, the
  screener's rows and the symbols left out (a separate file, answer 8), the leaderboard's rows, and the ranking's
  board and forward record. Headers are the API's field names in English.
- **Full precision.** Numbers go through `String(x)`, which reads back as the same number; never through `format`
  (the rule's exception for exports). Fractions stay fractions; a missing value is an empty cell.
- **Times (answer 4).** A daily, weekly or monthly bar keeps its date; a moment is ISO 8601 UTC
  (`2026-12-12T14:30:00Z`, milliseconds only when there are some) with the symbol's exchange zone in `exchange_tz`.
  Files of dates only (the screener, the leaderboard, the forward record) have no zone column.
- **The rows on screen (answer 14).** The journal's Only and Tag filters (and a day of the lessons' calendar), the
  leaderboard's sector and the screener's sort are the file's too.
- **The chart (answers 2, 3, 13).** "Download CSV: bars" in the chart's right-click menu and the command palette
  saves the active chart's published bars (`chartDataStore`: every loaded page, cut at a replay's cursor) with each
  output drawn of a visible indicator (no markers or backgrounds; an indicator from a longer interval with its value
  on each chart bar, as drawn), plus `adjusted` and `transform` (the bars as drawn: Heikin Ashi's when on).
- **Names (answer 6).** `csvFileName`: what and when, `AAPL_1D_bars_2026-12-13.csv`, with the strategy's, screen's
  or account's name where there is one; the day is the local one; a character a file name cannot hold is a dash.
- **Excel (answer 5).** UTF-8 with a byte-order mark, commas and CRLF, as the Planner's files; a text cell that
  starts with `=`, `+`, `-` or `@` gets an apostrophe.

## Consequences
- A file holds what the browser loaded: the chart's bars are the loaded ones (5000 at first), not the whole
  history; scrolling left loads more.
- A new table gets a file with one pure function and a `CsvButton`; the guide's "CSV files" section describes the
  format once.
