# ADR 0081 — Alerts: a price crossing a level, or an indicator condition at a bar's close, checked on the server (G8)

- Status: Accepted (2026-12-01)

## Context
G8 of `docs/DESIGN_PLAN.md` asks for alerts: price and indicator conditions, a toast and a browser notification,
and a list to manage them. The user asked (2026-12-01) to take the recommended option for every open question
(the answers are in the plan's "G8" section). The risks named in the plan: checking conditions on live and cached
bars without lookahead and without firing twice.

## Decision
**What an alert is** (`app/data/alerts.py`)
- **Price:** the symbol's price crossing a level: Crossing, Crossing up or Crossing down. The alert keeps the side
  of the level its last price was on (`above`: at or over it); a price on the other side is a crossing.
- **Indicator:** one condition of the rule editor (`app.analysis.conditions`, ops `crosses_above`, `crosses_below`,
  `gt`, `lt`) on at most two of the chart's indicators, against a value, the close or another output, on the
  chart's interval and series (adjusted, transform, extended hours), **on closed bars only** (`last_closed`, moved
  from the watchlist runs to `app.backtest.market`). The alert keeps the time of the last closed bar it checked,
  so each bar is checked once. Bars under a minute are refused (they are the chart's only), and so are bars the
  symbol never has (a synthetic symbol's minutes, extended hours on a daily chart): a 422 at creation, never an
  alert that is silently never checked.
- **Trigger:** `once` pauses the alert after it fires; `every` fires a price alert on each crossing (at most once a
  minute) and an indicator alert on each closed bar the condition holds on.
- **History never fires.** A new or resumed alert first takes its state (the side, the last closed bar) without
  firing. Bars that closed while the app was closed are checked at the start and fire once, with the count of the
  earlier ones (`earlier`).

**Which price** (the live feed, ADR 0060)
- A US stock or ETF the live feed streams: **its last regular-session trade only**. Before the first one (or out of
  hours) the alert waits, unarmed. A delayed 1m close set against live trades would cross for nothing (the review
  found an alert firing on its first live trade because of it).
- Anything else (no Alpaca keys, Tel Aviv, crypto, a synthetic symbol): the close of its newest 1m bar, read every
  `POLL_S` (15 s; the provider refreshes it at most once a minute), else the last daily close.
- The alerts subscribe to the live feed **in the background**: under the stream's cap of 30 symbols every page's
  symbols come first, and an alert's symbol past the cap is read from the snapshots as a page's would be.

**The checking thread** (`AlertService`)
- One daemon thread, started at the first active alert: woken by each live trade of a watched symbol (at most once
  a second) or every `POLL_S`; indicator alerts are checked once a minute (a bar's close is noticed a minute late at
  most). One alert's failure is logged and never stops the others.
- A result is stored only if the alert is still the one checked (not paused, resumed or deleted meanwhile).
- **Stored** as one document (`alerts`/`state`) in `app.db` (`DocumentStore`): the alerts with their state, the
  last 200 firings and the firing counter `seq`. At start each stored alert is validated on its own; one that no
  longer validates (an indicator a later version dropped) is dropped with a warning, not a failed start. At most
  100 alerts.

**The API** (`app/api/alerts.py`)
- `GET /api/alerts` (the alerts newest first, the log, `seq`), `POST /api/alerts` (201), `PUT /api/alerts/{id}`
  (`{"active": bool}`: pause or resume; PUT because CORS allows no PATCH), `DELETE /api/alerts/{id}`,
  `DELETE /api/alerts/log` (the log; `seq` keeps counting). Errors are problem+json: `alert_not_found` (404),
  `too_many_alerts`, `interval_unavailable` and validation (422), `symbol_not_found` (404).

**The screens**
- **Create alert** (the top bar's Alert button, Alt+A, the command palette): Watch (Price or each output of the
  chart's indicators), Condition, Level or Against + Value, Trigger. Prefilled with the last close, or the output's
  last value. Validated on blur and on submit. On a chart under a minute it offers Price only, and says why.
- **The Alerts tab** in the rail's Market group: the alerts (a click shows the symbol; Pause / Resume; Delete is
  instant with Undo, which restores the alert paused or active as it was), and the log (Clear log behind a
  confirmation naming the count). Browser notifications are asked for here, by a button, never on load.
- **Firings:** the page polls `/api/alerts` every 5 s (no SSE: one more stream for a few events a day was not worth
  it). Each new `seq` shows a toast; while the page is hidden, and the browser allows it, a notification each,
  tagged by `seq` so several tabs show it once. The first answer is where the page starts: nothing old pops up.

## Consequences
- Alerts work only while ChartLab runs (the backend is the checker): no e-mail, no phone, no sound.
- Shortcuts, each named in the code: a price that crosses and comes back between two samples (a second for live
  trades, `POLL_S` for 1m closes) is missed, as is one while the app is closed (a price on the other side at the
  start fires once); upgrade to the minute bars' highs and lows if that matters. Live prices are IEX trades
  (ADR 0060), not the consolidated tape. A weekly or monthly bar is still forming until its period ends.
- An indicator alert checks the closed bars it is given; a later revision of a bar (SIP replacing IEX, a corporate
  action) does not re-check one already checked.
- The frontend sends the chart's indicator ids and params; the server validates them against the registry, so
  an alert can never ask for an indicator or a param range that does not exist.
