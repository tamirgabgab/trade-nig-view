# ADR 0167 — The follow-up: a paper shadow trade per firing, its check-ins and each alert's record (NT4)

- Status: Accepted (2026-12-14). Amended 2026-12-23: outside the regular hours the spread is the assumed one (below)
- Round: NT4 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-14, before NT4)". Builds on ADR 0165
  (watchers), ADR 0166 (expressions and strategy watchers), ADR 0162 (Telegram's outbox), ADR 0122 (DT1's setup
  history and random bar), ADR 0133 (DT13's journal) and ADR 0038 (the engine's fills).

## Context
A watcher says "the condition is met". The user wants to know whether following it would have paid: what one unit
entered after each firing made or lost, net of costs, against holding the market and against chance, and to hear
about it on Telegram while the trade runs. Everything is paper: no account, broker or order endpoint is touched
(CLAUDE.md §10), and Alpaca is read only for market data.

## Decision
- **One implementation of every number.** The exits are DT1's walk (`setup_history.walk`) and its net R
  (`setup_history.net_r`), the levels are the engine's (`engine._distance`: percent of the entry or ATR 14
  multiples), the random bar is DT1's (every bar entered alone through the same `setup_history.walk`), the intervals are the existing Wilson
  (`volatility.wilson`) and bootstrap of the mean (`evaluation.bootstrap_mean`). `app/analysis/follow_up.py` only
  composes them; its docstring has the formulas.
- **The trade.** Created when a watcher fires (its own plan, or Settings' default plan unless the watcher's
  follow-up is off), or when a price or indicator alert with a plan fires. The entry is the first price after the
  firing: the next bar's open for a closed-bar firing, the next regular-session trade for a price alert (else the
  next 1m bar's open). The exit is the first of the stop, the target, the horizon (bars, or sessions with
  `by_days`, counting the entry's) and the exit condition (a rows watcher's rule turning false or an exit expression,
  a strategy's exit signal), the condition filling at the next open. A gap through a level fills at the open; a bar
  touching both is the stop. One open trade per alert and symbol: a firing while one is open is counted
  (`fired_while_open`), not traded. Firings before NT4 get no trade (the plan would be chosen in hindsight).
- **Costs and units.** Frozen at the entry: Settings › Backtests' commission and slippage, and half a spread a side,
  measured where a spread table exists, else Settings' assumption per market (US 0.02 %, TASE 0.10 %, coins
  0.05 %). Unadjusted bars: a split after the entry is a ratio, a dividend a payout (a short pays it). One unit;
  returns in % and, with a stop, in R; no tax.
- **Stateless replay.** `FollowUpService.step` replays each live trade from its frozen entry on the closed bars
  inside the alerts check's budget (NT2's five seconds; an unfinished step goes on from a cursor next check), so a
  restart or a missed check gives the same trade. The step runs before the check's new firings, so a firing on the
  bar the old trade ends opens the next one. One trade's fault is its note; it never stops the others or the alerts.
- **Check-ins.** At Settings' delays (default 1h, 1d, 1w) in trading time, and the exit, through NT1's outbox only,
  as the Follow-up row of Settings › Notifications' channels. Every number through `fmt`; never "buy" or "sell"; a
  money amount (one unit's profit) only with Settings' money switch. A research-universe watcher's trades send only
  their exit. A row muted on NT6's board sends none of its lines (NT8, ADR 0171; the trade still runs).
- **The record** per alert, on its closed trades: the count, the mean net return with a bootstrap interval, the
  share of winners with a Wilson interval, the mean R with a stop, the hit rate (target first) with a stop and a
  target, against the same symbols' buy-and-hold over the same windows and DT1's random bar (every bar of the
  trades' span through the same plan and costs, at most `RANDOM_CAP` entries, kept until a trade closes). Under the
  minimum (Settings, 20) it says "too few". `research` is an empty slot for NT5.
- **"I took it"** posts DT13's decision (`POST /api/journal`'s own code), prefilled from the trade, with the user's
  probability, and links it to the trade (`POST /api/follow-ups/{id}/decision`).
- **Storage and API.** The `follow_ups` table in `app.db` (the trade as JSON); closed trades kept forever by default
  (Settings › Keep closed trades). `GET /api/follow-ups` serves the trades and the records; a deleted alert takes its
  trades with it.
- **Screen.** A Follow-ups tab in the Alerts panel (open, closed, records; CSV of trades and records), a Follow-up
  fieldset in Create watcher and Create alert, and a Follow-ups fieldset in Settings › Notifications.
- **Additive only.** `test_nt4_unchanged.py` was recorded before any change (the alerts, the watchers, the settings
  document and the registry) and reads the same; an alert saved before NT4 has no `follow_up` and reads as before.

## Consequences
- The record can be trusted only as far as its count: below the minimum it shows the count alone.
- The random bar replays a plan over a whole span, so it costs a read and a walk; it is cached per alert and
  redrawn only when a trade closes (or once an hour, so a session horizon that has ended joins).
- "I took it" sizes a horizon in sessions on intraday bars as a regular US session's bars (a shortcut noted in
  `frontend/src/components/tookIt.ts`); DT13's cap of 250 bars bounds it.
- NT5 fills `research` and flags a record outside the research's interval.

## Amendment (2026-12-23, the user's decision)
A spread table is sampled in the regular sessions only, and answers 0 outside them. An entry before the open or after
the close was recorded as "measured" with a spread of 0, so its trade looked too cheap. LK15's review found it. Such an
entry now pays Settings' assumption, and its trade says so, as LK15's measure (ADR 0243) does. The spread is frozen at
the entry, so the trades already entered, open or closed, keep the one they were given, and a record that holds such
trades stays a little too good: less as newer ones join it.
