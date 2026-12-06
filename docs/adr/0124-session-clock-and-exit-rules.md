# ADR 0124 — The session clock and exit rules in the Trade plan (DT2, DT3)

- Status: Accepted (2026-12-06). Rounds DT2 and DT3 of `docs/DT_PLAN.md`; the user's answers are in "Answers
  (before DT2/DT3)". Builds on ADR 0012 (the Trade plan), ADR 0122 (the setup's own history), the measured spread
  (A2b, `TableSpread`), the exchange calendar (`trading_calendar`) and ADR 0119 (the settings document). Runs in
  parallel with Phase DEF.

## Context
The Trade plan reads every past window of h bars. A day trade is not any window: it starts at one time of day and
is flat by the close, and the open, the lunch lull and the close each move differently. The drawing's stop and
target are also clicked by eye, while a day trader sets them by rules (the opening range, a distance, ATR, the
setup's own excursions) and has to know when a stop sits inside the spread.

## Decision
- **The session clock (`app/analysis/session_clock.py`), from the calendar only.** Each session's flat-by is its
  close (early closes included) or the earlier of it and a time of the user's own on the exchange's clock. A bar
  ends at min(t + step, close); its place is round((t − open) / step). The last bar inside flat-by and the entry's
  bars left are counted from the calendar, never from the bars after the entry. It models the NYSE's regular
  sessions and a coin's UTC days (`supported`); other calendars (futures, forex, Tel Aviv) are refused by the clock
  and "not checked" by the exits, and the History tab keeps the close for them.
- **Same time of day, a mode of the Plan tab** (`same_time`, intraday only). The paths are the bars of earlier
  sessions within ± k of the entry's place (k = 2), each to min(h, its last bar inside flat-by); the entry's horizon
  is min(h, its bars left). `simulate` masks the bars past a path's length, so a path still open at flat-by is closed
  at its last bar's close. The deterministic engine is unchanged: no draws, the same answer every run.
- **What the mode adds.** P(still open at flat-by | filled), the price at flat-by of those paths (5 %, median and
  95 %, ascending prices), and the recent window (the Day trading recent window, 60 days) beside all history; the
  heat map reads the clock's paths, the calibration stays the plain plan's. 100 paths are needed ("widen ± k"); the
  recent window shows its numbers from 20.
- **The History tab closes at the user's flat-by too.** With a time of the user's own, a firing's last bar is the
  last inside it and no firing enters in a bar that ends after it; the time joins the configuration counted for
  Šidák. With the close as flat-by, nothing changes: same numbers, same trial key.
- **Exit rules (`app/analysis/exit_rules.py`, `GET /api/trade-plan/exits`).** The stop from the opening range (mid,
  or low long / high short; the History tab's minutes; the `opening_range` indicator), %, K × ATR(14) (the `atr`
  indicator) or a price; the target as R (2) or a price. The stop is rounded away from the entry to the tick, the
  target to the nearest tick. Only the bars up to the entry are read. **Apply** moves the drawing's target and stop
  once; nothing new is stored in the drawing.
- **From history.** The History tab's last Run of the drawing returns `exit_levels`: the winners' MAE at a
  percentile (90) and every firing's MFE at another (50), in that Run's R. The Plan tab turns them into prices from
  the Run's own entry and stop (so a second Apply moves nothing) and asks for a new Run when the entry moved. They are
  marked in-sample; no new trial is counted.
- **Refusals with their fix**: a stop or target on the wrong side, a target the last close already passed, an
  entry whose bar ends after flat-by, an opening range still forming (or daily bars), no ATR yet, and the spread
  floor: |E − S| / E < m · spread(t₀), the full quoted spread at that time of day (m = 3); "not checked" without a
  table or on daily bars.
- **Settings.** `day_trading.session_clock` (k, flat-by, its time) and `day_trading.exits` (the target R, the MAE
  and MFE percentiles, the spread multiple) in Settings › Day trading; the exit form's rule, % and K as DEF0's
  "Save as my default" (`my_defaults.exits`). DEF0's mechanism is used as it is; no schema version change.
- **Tests.** A snapshot of the plan before the change (the clock off: every number equal); a scalar golden model of
  the clock's paths, half days included; hand vectors of flat-by, the bar's end and place, every rule and refusal;
  hypothesis properties (no lookahead, a wider k holds the narrower k's paths, an earlier flat-by only shortens
  them, a firing closed under the user's flat-by never changes, `check_no_lookahead` on the indicators read).

## Consequences
- A day trade is read on the paths that look like it, and the table says how many were still open at flat-by.
- The clock reads fewer, overlapping paths: the recent window more so. A plan, not a guarantee: a gap fills past
  the stop.
- Futures, forex and Tel Aviv symbols wait for their own session calendars before the clock reads them.
- DT5 (the pre-trade check) and DT7 (alerts) read the same clock and rules.
