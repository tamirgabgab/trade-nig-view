# ADR 0175 — Watchlist columns from the screener's fields, and the journal's daily note

- Status: Accepted (2026-12-17)
- Round: XY4 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-17, before XY4)". Builds on ADR 0161
  (LP9's screener and its fields), ADR 0133 (the decision journal) and ADR 0153 (LP4's Lessons and their calendar).

## Context
The watchlist showed four fixed columns from `/quotes`. The screener computes more on each symbol's last closed daily
bar (`app.analysis.screen.FIELDS`), but only inside a run, as a job. The journal had notes on decisions, none on a day.

## Decision
- **Columns are a view of the list** (answers 1 to 4): `WatchlistDocument.view` holds the columns in order and the
  sort (`column`, `descending`, or null), in the list's own document in `app.db`. A `PUT` without `view` keeps the
  stored one, so a save of the sections alone (an older page, the clean-up of a deleted synthetic symbol) never drops
  it; the page sends the view with every save, on the same queue and revision as the sections (a second endpoint
  would race them). A list saved before XY4 reads the default: the quotes' four columns, as before.
- **Which columns:** the quotes' (sparkline, last, change, change %) and the screener's fields but `price` and
  `change_pct`, which repeat the quotes' on the last closed bar: with the forming bar in the quotes, the two Chg%
  would show different numbers side by side. `WatchColumn` is checked by the backend; a column twice is a 422.
- **One implementation:** `GET /api/screens/values?symbols=…&fields=…` runs the screener's own `_screen_one` with
  no filter on each symbol, so every value is a run's on the same bar (tested field by field against a run, and a
  snapshot recorded before XY4 proves a run reads as before). It reads the cache only (`cache_only()`): nothing
  downloads; the quotes' backfill fills the cache.
- **The cost, and the background:** a cold list of 200 symbols with every field took 7.75 s here (about 39 ms a
  symbol, mostly `regime` and `hv_percentile` on the full history), over the phase's 200 ms. So
  `FieldValuesCache` (two worker threads) computes each symbol's every field once and serves them for 5 minutes,
  then serves them while it computes them again; a symbol never computed is `pending`, and the page asks again in 2
  s while any is, as for `/quotes`. A symbol without values (no bars yet) is tried again after a minute. The cache is
  by symbol, not by the bars' identity: synthetic symbols and pairs have no cached series to fingerprint, and a value
  at most 5 minutes old is within the bars' own refresh. `age_days` is therefore up to 5 minutes old too.
- **A bar behind its calendar's newest** keeps its values (the screener leaves the symbol out), muted, with the
  run's own reason in the tooltip: the watchlist shows every symbol it holds.
- **The request:** one for the whole list, none while no field is shown; keyed by the sets of symbols and fields,
  not their order, so a drag or a sort asks nothing again; the previous values stay on screen during a refresh.
- **The sort** (answers 3 and 4) is within each section, by a column's title: up, down, then the list's own order;
  an empty value is last either way (`sortBy`, now shared with the screener's results table). While sorted,
  dragging is off: the order set by dragging is never changed by a sort.
- **The daily note** (answers 5 to 8): its own document store, `journal_days` in `app.db` (so the backup holds it),
  keyed by the day, apart from the decisions' append-only table: a note changes no number. Up to 2,000 characters,
  no tags (LP3's tags count against decisions' R, and a day's would not join that count). `PUT` with an empty text
  deletes it; a stale revision is a 409. Every day of Lessons' calendar is a button: one with a result filters the
  decisions as before, every one opens its note under the month; a noted day has a dot, its first line in the
  tooltip. **Day note** beside the decisions opens the picked day's note, else today's on the user's own clock (not
  UTC's), and shows before any decision too. The notes download as a CSV of their own (day, text, when saved).

## Consequences
- The side panel scrolls sideways once the columns are wider than it.
- `ActionMenu` items may keep the menu open (`keepOpen`), for several ticks in a row.
- A new field of the screener is a new column once it is added to `WatchColumn` and to the page's `COLUMNS` (a test
  fails while `WatchColumn` and `FIELDS` disagree).
