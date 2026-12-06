# ADR 0127 — Setups, the ORB scan and the alerts of the plan and the clock (DT6, DT7)

- Status: Accepted (2026-12-06). Rounds DT6 and DT7 of `docs/DT_PLAN.md`; the user's answers are in "Answers
  (before DT6/DT7)". Builds on ADR 0036 (Python strategies), ADR 0082 (alerts), ADR 0122 (the setup's own history,
  its ORB), ADR 0124 (the session clock), ADR 0126 (the pre-trade check's entry window) and ADR 0119 (the settings
  document). Runs in parallel with Phase DEF.

## Context
The pack's daily setups (a 20-day closing high, a bull flag, a reclaim of the 20-day mean, RSI under 30, an oversold
bounce) were nowhere in ChartLab, and the ORB could be played on the past (DT1) but not watched today. A plan drawn in
the Trade plan tab had no way to tell its owner when its stop, its target or its flat-by came; the alerts knew a price
level and a bar's condition, not a time of day, the open, a move from yesterday or a re-arm.

## Decision
- **The five daily rules are built-in Python strategies** (`backend/app/setups/daily_*.py`, the ADR 0036 contract:
  `SPEC` and `signals` with `long_entry`), each a pure `rule(...)` on closes (and the registry's `sma` and `rsi`), so
  the backtester, the agents, the History tab ("a strategy's entries") and the Strategy tab read one implementation.
  `PythonStrategies` lists them beside the user's files, read only: a built-in name wins and cannot be saved over
  (409 `python_strategy_exists`). A rule fires on every bar its condition holds; the value at t reads bars ≤ t.
  Tests: hand vectors, a scalar golden loop each (rtol 1e-9, atol 1e-12), hypothesis with `check_no_lookahead`.
- **The ORB scan** (`app/analysis/orb_scan.py`, `POST /api/scan/orb`): stage 1 on closes (a close after the range
  at or beyond the range's extreme close: necessary, since the range's high bounds every range close), stage 2 the
  trigger: the first closed 5m bar beyond the range's high (low), its volume ≥ x × the range bars' mean (off by
  default), its close by the end of the pre-trade check's entry window (an early close's included,
  `pre_trade.session_window`). With the volume off and no window the trigger is DT1's `orb_firings`, bar for bar
  (a property test). Shortcut, stated: ChartLab's bars come with their highs and lows, so the stages split the work,
  not the downloads. States: not open yet, forming, waiting (distance %), triggered (bar, price), expired, no data
  (a partial scan says how partial). Ranked by relative volume over N = 20 sessions in the same span (or today's
  dollar volume, a setting), after a liquidity minimum ($5M mean daily dollar volume). US stocks and ETFs on the NYSE
  calendar only; up to 200 symbols, one at a time through `BarService` (its cache, token bucket, backoff and circuit
  breaker). Each answer states the survivorship bias of today's universe. Wording: "matched a rule", never "a buy".
- **The Scan tab** (the rail's Market group): the open watchlist or the universe, a side (Long by default, Short,
  Both), Scan now and a refresh at each 5m bar's close while the window is open; Alert me sets an ORB alert.
- **New alert kinds** (`app/data/alerts.py`): a time of day on trading days (`before_close` keeps a time after an
  early close at its distance to the close; without it such a time rings at the close), the opening bell (NYSE), a % move
  from the last unadjusted daily close before today (up, down or either, once a day), the ORB trigger (the day's
  closed 5m bars, dated to the session not closed yet, once), and a `rearm` trigger for a price alert (after it fires it waits until the
  price is back across the level by `rearm_pct` %). A coin's time is on the UTC clock; the bell and the ORB are
  refused on it (422 `alert_rule_unavailable`), as is a time on a calendar not modelled.
- **History never fires.** Every alert stores `armed_at`; a time rings only if it was armed before its instant, late
  (`late`, with `due`) when the app was closed at it, on the same trading day only. A condition already true at
  creation (a time past, a move made, a price beyond, an ORB already triggered) is silent that day, with a `note`.
- **A date** (`date`, the exchange's): watched that day only; before it a price alert follows the price without
  firing; after it the alert is paused and `expired` (a resumed one too), and deleted 7 days later
  (`DELETE /api/alerts/expired` at once); a date more than 7 days past is refused.
- **Alert my plan** (`POST /api/alerts/plan`): the drawing's stop and target (directions from its side) and flat-by
  less a lead (5 minutes, from `session_clock.hours`), dated to the entry's trading day or today's or the next when
  it has passed; one call, under one lock, refused whole over the 100 alerts with how many to delete.
- **Kept:** at most 100 alerts and 30 streamed symbols (the alerts past them are polled every 15 s; the snapshot's
  `polled` names them), POLL_S, the cool-down and the log's 200. Every new field has a default: a document stored
  before DT7 loads whole (a test with a hand-written document).
- **Settings** (`day_trading.scan`, `day_trading.alerts`, DEF0's mechanism as it is): the range, the volume
  multiple, the side, the ranking, its days, the liquidity minimum and the universe; the re-arm distance, the %
  move, the flat-by lead and the bell's minutes. An alert copies them when it is made; the checking thread never
  reads the settings.

## Consequences
- Without the new kinds and settings, the Trade plan, History, Size & check, the screener, the agents and the old
  alerts behave as before.
- A scan of the universe reads up to 200 symbols' 5m bars; the cache makes a refresh cheap, a cold one is slow.
- The rules' backtest of rankings (relative vs dollar volume) waits for a later round; the rank is a parameter now.
