# ADR 0161 — The free screener: fields on the last closed daily bar, filter groups, saved screens (LP9)

- Status: Accepted (2026-12-13)
- Round: LP9 (`docs/LP_PLAN.md`); the user's answers are in "Answers (2026-12-13, before LP9)", question 11.
  Builds on ADR 0048 (B5's strategy screener), ADR 0036 (`IndicatorSource`, `align_context`), ADR 0102 (background
  jobs), ADR 0156 (templates' document store) and ADR 0160 (an indicator from another interval).

## Context
B5's screener runs one strategy's signals over a watchlist. The user wanted a free screener: rows over fields that
are already computed, combined freely, run on a watchlist or the trading universe, and kept by name.

## Decision
- **Where (answer 1).** A page of its own on the rail, `#/screener` (`Alt+Shift+7`, "Open screener" in the palette),
  like the calendar; not a start view.
- **One bar (answer 3).** Every value is read on each symbol's last closed daily bar (`last_closed`), on the bars up
  to it only, so later bars never change it (a property test). No live price.
- **The fields (answer 4).** `app.analysis.screen.FIELDS`: price and its age, change and gap %, volume and its ratio
  to the 20 bars before (`rvol`), the distance from the 252-bar high (`high_52w` on the highs) and low, ATR %
  (`atr`), the volatility's percentile and the regime (B5's same series), the sector (an index into a
  fixed list, the eleven GICS sectors, Tel Aviv 35 and No sector, so a saved screen's value never moves with the
  universe's order); each computed through the registry's one implementation where one exists. Any
  indicator output with its parameters, on daily bars or on 1W or 1M through `IndicatorSource` and `check_higher`
  (the calculator's `indicator_interval` value on the same bar, a test). Blocked, with the reason: an
  `intraday_only` indicator and one drawn to the left of its bar (`display_shift > 0`, `pivots`): neither has an
  honest value on a daily screen's last bar. Every other indicator is allowed, heavy ones too (answer 5).
- **One rule engine.** A row is `app.analysis.conditions.Condition` (crosses and `ago` included); the fields are one
  more `outputs` entry, so `Operand` (shared with strategies and alerts) is unchanged. The screen's own operand
  model (`ScreenOperand`: a field, an indicator output, a value or a set) translates to it.
- **Groups (answer 2).** Each group joins its rows by AND, OR or XOR (answer 2a: an odd number true), and every
  group must pass. A NaN is never read as false: three-valued (Kleene) logic, a row undecided when a value it reads
  is NaN at the bar (and at the bar before for a cross). A symbol passes when every group is true, is counted as
  failed when a group is false, and is otherwise **left out** with the first undecided row's reason (too young for
  a field, naming the bars it needs; no volume; an indicator with no value on the last bar).
- **Left out, also:** no data, no closed bar yet, and a **stale** last bar (answer 9): older than the newest last
  bar among the run's symbols on the same trading calendar (`calendar_for`), so one row never mixes days.
- **The run.** `POST /api/screens/run` checks the filters (422 before any job; a research universe is refused by
  the source's model) and starts a Planner job (`/planner/jobs` has its progress and Stop). Stop returns the symbols
  reached, `partial`; the client stops and keeps polling for that result.
- **Saved screens (answer 6).** Their own document store in `app.db` (`screens`), so the backup holds them; the last
  whole run of a saved screen in a second store (`screen_results`) with the hash of its filters and source, listed
  with it while they match (milliseconds), carried by a rename and kept by a delete (an Undo lists it again). A run
  is stored only when it is whole and its filters and source are the saved screen's own (an edited draft run under
  the name is not). Saving or importing other filters on the name hides the old result. A save and an import are
  checked alike (422). The settings file's export carries the
  screens (not their results); its import merges them by name.
- **Numbers on screen.** A result's price columns show each symbol's tick (`ScreenHit.decimals`).
- **No existing number changes.** B5's screener, the registry, the settings document and a watchlist read as before
  (`test_lp9_unchanged.py`); the screen's row models are `FilterRow`/`FilterGroup`, so B5's `ScreenRow` keeps its
  OpenAPI name.
- **Alerts on a screen (answer 7)** are left to Phase NT (NT1).

## Consequences
- A symbol with a shorter history is left out of a row that needs more bars, with the count; the user sees why
  instead of a silent "no".
- The trading universe runs in seconds (about 0.05 to 0.15 s a symbol from the cache, measured on the fixtures).
