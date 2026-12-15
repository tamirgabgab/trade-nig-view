# ADR 0169 — The live board: every watcher and symbol, its state and its distance to firing (NT6)

- Status: Accepted (2026-12-14)
- Round: NT6 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-14, before NT6)". Builds on ADR 0165
  (watchers), ADR 0166 (expressions), ADR 0161 (LP9's groups), ADR 0162 (Telegram), ADR 0060 and 0070 (the live
  feed) and ADR 0105 (numbers on screen).

## Context
With watchers running on whole universes, the user wants one table of every active watcher × symbol: what state it
is in, how far it is from firing and how fresh its data is, updated live, without polling the whole table and
without slowing the alerts' check.

## Decision
- **The rows are the check's.** Each watcher's check (`app.data.alerts`) writes a symbol's row when a new bar closed,
  or when the row is missing or holds a failed read's `no_data` (a later check writes it again). The row is copied
  from the arrays the verdicts already used (`app.analysis.board.conditions`): nothing is computed twice except
  ATR 14 for a row whose two sides are prices, cached per check by the bars read (symbol, interval, adjusted,
  extended, research) and bar. Rows are written once at the end of the check (`_flush_board`), only for watchers
  still active, with their current pause and mute; the rows of a watcher deleted, paused, faulted or expired go
  then. A board failure never fails the check. A new or resumed watcher is checked on the next wake, not at the next
  watchers' turn.
- **Distances** (formulas in `app/analysis/board.py`): a row's gap to its threshold in % of the threshold and, for
  prices, in ATR 14; a cross below its line counts the gap to cross, one already past "must cross back first"; `eq`,
  `in` and a true/false expression that is not one comparison have none. A group joins its rows as LP9 (AND: the
  farthest missed row, OR: the nearest, XOR: none); the watcher is its farthest missed group, unknown (never a
  guess) when a deciding row has none; "N of M" beside it. Closed bars only.
- **Stored** in `app.db`'s `watch_board` (`BoardStore`), so a restart shows the last rows at once; `BoardService`
  numbers every change (rows, removals kept to 5000, prices, Telegram's state) with one sequence and a boot id.
- **The stream**: `GET /api/board` (a snapshot) and `GET /api/board/events` (server-sent events: a `snapshot`, then
  `changes` with only what changed, id `boot:seq`; `Last-Event-ID` resumes from its number, another boot's or one
  behind the removals kept takes a snapshot). The page opens the stream again when the browser gives up on it.
- **Prices** come from the live feed while a board is open: one subscription ranked after the pages' and the alerts'
  under the 30-symbol cap (`background=2`), read every Settings › Notifications' "Board prices every" seconds (2, 1 to
  30); a symbol new to the board takes its last tick at once; each row's feed is live, polled, delayed or nightly
  (the research universe).
- **Pause and mute a row**: `PUT /api/board/{alert_id}/{symbol}` (only a symbol the watcher watches). A paused symbol
  is not checked; resumed, it takes its state at the next check without firing. A muted symbol's firings skip
  Telegram only; NT8 (ADR 0171) silences its follow-up's check-ins and exit as well, while the follow-up still runs.
- **The screen** is the Watch board view (Alt+Shift+8, a start view, Alerts › Watchers' Open the board): sorted by
  "closest to firing" (fewest conditions missing, then the distance; no data and paused last), filters by watcher and
  state, hideable columns, CSV, a row's conditions with their values (a sector or a regime by name), a symbol's click
  opens the chart with the watcher's indicators.

## Consequences
- Every existing number is unchanged (`tests/api/test_nt6_unchanged.py`: every alert kind, NT2 and NT3 watchers,
  follow-ups, the registry and the settings document). The check only copies; a timing test bounds the board's
  extra time on a check of NT2's 1,000 pairs on 1m bars (1 s on CI; about 0.3 s on a laptop).
- Distances are of closed bars: between closes only the price and its age move. A watcher's first row now comes on
  the wake its save sends.
