# ADR 0164 — Watchers: LP9's groups on each closed bar, fired on the edge (NT2)

- Status: Accepted (2026-12-13)
- Round: NT2 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-13, before NT2)". Builds on ADR 0161
  (the free screener's groups and fields), ADR 0162 (Telegram's outbox and channels), ADR 0160 (an indicator from
  another interval) and ADR 0148 / QB-D8 (the research universe, re-read after each close).

## Context
The screener answers "who passes now" when it is run. The user wants to be told when a symbol starts to pass, on a
symbol, a watchlist, the trading universe and, once a night, the research universe, without the history ringing,
without lookahead, and without reading every symbol's whole history each minute.

## Decision
- **A new kind of alert, not a new service.** `WatcherRule` (kind `watcher`) lives in `app/data/alerts.py`: the
  same thread, the same document in `app.db`, the same log and outbox. Its rule is LP9's `ScreenFilters` (groups of
  rows, AND/OR/XOR, every group needed), on `interval` (1m to 1M, not seconds), `scope` (the alert's symbol, a
  watchlist, `universe: "trading"` or `"research"`), `rearm_bars` and `cooldown`. Triggers: `rearm` and `every`;
  `once` and a date are refused. Each symbol's state (`WatchState`: the last checked bar, the last decided verdict,
  armed, the false run, the cooldown) is stored on the alert (`states`, left out when empty).
- **One verdict a bar, the screener's.** `app.analysis.watch.verdicts` evaluates every bar with the screener's
  three-valued logic (true, false, undecided); a hypothesis test checks it equals `judge` on every prefix, and the
  no-lookahead property on a prefix.
- **The edge machine.** `watch.step`: a bar fires when the verdict turns true (from false, or from the start) and
  the watcher is armed (`rearm`: after `rearm_bars` false bars in a row; `every`: always) and out of its cooldown; an
  undecided bar neither fires nor counts as false. A scalar golden model checks it, also split in pieces. A new or
  resumed watcher replays the bars closed by its arming without firing (history never fires); one firing a symbol a
  check, its newest edge, with the earlier ones counted. A bar closed before the service started fires late. A gap
  longer than the bars read takes the state without firing, with a note.
- **The tail.** A check reads `tail_bars(lookback)` = 20 × the rule's longest look-back, 500 to 5,000, plus 500 to
  catch up; OBV and Anchored VWAP (they read the whole history) are refused, as are indicators confirmed later
  (Pivots) and intraday-only ones on daily bars. `test_watch_tail.py` checks every bounded indicator's last value on
  the tail equals the whole history's (rel 1e-9) on 6,500 daily bars. The daily fields are offered on 1D only; on
  other bars, the price (the close).
- **Cost.** Each (symbol, interval) is read once a check for every watcher; a check spends at most 5 s on watchers
  and carries the rest to the next turn, where that watcher goes on from the symbol it stopped at (a pass over its
  scope can take several turns; its symbols already checked keep their state). Timing tests: 100 symbols × 10 watchers on 1m (4 s bound, 0.6 s measured),
  600 research members × 4 watchers on daily bars (12 s bound over turns, 2.7 s measured).
- **The cap.** Settings › Notifications' `watcher_cap` (1,000 watcher × symbol pairs, 10 to 10,000) refuses a save
  over it (422); only a save or a resume that adds pairs is refused, so a cap lowered under the pairs held refuses
  no price alert. A watchlist that grows past it later checks its first symbols, with a note; a deleted watchlist
  watches nothing (a note), refusing nothing else. The research universe is not counted.
- **Extended hours** (1m to 30m only) reach the symbols that have them; a scope's coin or TASE symbol reads its
  regular bars.
- **The research universe, nightly.** `ResearchFeed` (wired in `app.main`) gives the members on a session less those
  stored as missing, and their cached daily bars (no download: the backfill queue re-reads them after each close).
  A research watcher runs once after each NYSE session, from `research_at` (06:00, Settings › Dates' zone) after its
  close, once 95% of the members with bars have its bar (as QB5's `_caught_up`); a member still without it is left
  out and counted, keeping its state for the night its bar comes. It needs Load (Sectors › Universe); 1D only, daily indicators only. Its members' `sector` field is
  their own.
- **The message.** `watch.describe` writes the rule's values on the fired bar (`SMA 50 231.40 crosses above SMA 200
  228.10`, groups joined by "; "), numbers through `app.display.fmt`, prices in the symbol's tick; "condition met",
  never buy or sell. It goes through NT1's outbox only, with a **Watcher** row in the Channels table; a check's
  firings are one message, cut with "… and N more in ChartLab".
- **The screen.** A Watchers tab in Alerts; Create watcher, a wide dialog reusing the screener's group editor
  (`screener/RuleGroups.tsx`), with four templates on daily bars (moving averages lined up, golden cross, a 52-week
  high on RVOL > 2, the Keltner squeeze releasing; `watcherTemplatesSaved.json` is checked by vitest against the
  templates and by pytest against `WatcherRule`); the screener's Watch this screen opens it on the screen.
- **Nothing before changes.** `test_nt2_unchanged.py` compares the alerts' API, the stored document, a message, the
  indicator registry and the settings (less NT2's own fields) with snapshots taken before the round.

## Consequences
- A universe check that fires on hundreds of symbols fills the log (Settings' firings kept, 200) with that check's
  firings; Telegram gets one message.
- From Yahoo alone, minute bars come late and refresh at Yahoo's pace; the guide says how soon a watcher sees a bar.
- NT4's fields (fundamentals) wait for NT4; the DT1 link waits for NT5.
