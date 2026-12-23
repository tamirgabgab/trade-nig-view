# ADR 0186 — Small additions: recent symbols, the last look, notes, `.ics`, seasonality, volume profile

- Status: Accepted (2026-12-18); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (what enters Recent)
- Round: SA1 (`docs/SA_PLAN.md`). The user's answers are in its "Answers" section. Builds on ADR 0139 (my
  defaults, DEF10), ADR 0150 (the calendar), ADR 0176 (`app.db`'s schema version) and ADR 0015 (overlays as
  primitives).

## Context
The user picked six of eight small proposals and asked for them in one round. None of them changes an existing
number: no indicator, default or golden model moves.

## Decision
- **Recent symbols.** The chart's symbol, however it was picked, goes to the front of
  `tools.recent_symbols` in the settings document (10 kept, a subscription in `App.tsx`). Symbol search lists
  them first as **Recent** when the box is empty. **Clear recent** empties the list. It is the settings
  document's, like the indicators dialog's recent ones, so the backup holds it.
- **The last look of a tool.** A change of colour, width, style, fill or text size made by hand (the float
  toolbar or the settings) is remembered per tool (`tools.last_style`, the same `DrawingDefaults` with the same
  per-tool check as my defaults). A new drawing starts with it, else my default, else the app's. **The last one
  wins** (the user's answer). **Use my default** forgets it, and so does **Reset to app default**, each with
  Undo. The Desk's trade plan takes it too. A change of look is a change of the settings document, saved like
  the tool options.
- **A note per symbol.** One note per symbol, up to 500 characters with its time, in a new `app.db` table
  `symbol_notes` (a `DocumentStore`). That is schema version 3: `_v3_symbol_notes`, the fixture `app-v3.db`, a
  test from v2. `PUT` replaces, `DELETE` of nothing is a 204, last write wins (no revision to resolve). It shows on
  the legend, the symbol card and as a watchlist icon, from one `GET` of every note. **Claude does not read
  them** (the user's answer): no catalogue tool, no chat context and no screen state carries them, and a test
  checks that no tool's endpoint names them.
- **The calendar as `.ics`.** `GET /api/calendar.ics` takes `GET /api/calendar`'s query and writes RFC 5545:
  all-day events (an exclusive end on the next day), a timed one (an early close, a BoI decision) at its zone's
  local time in UTC for 30 minutes, a `UID` of day, kind and symbol so that a second import updates, escaped
  text, CRLF and folding at 75 octets without cutting a UTF-8 character. The page exports what it shows, from
  today to a year ahead, download only. With no kind ticked the button is disabled, because a missing `kinds`
  would mean every kind.
- **Seasonality** (`app.analysis.seasonality`, a section of the Statistics tab). Daily returns (log or simple,
  ADJ, up to the replay cursor) by month, weekday and turn of the month (the last trading day and the first 3 of
  the next, against the rest). The first and last calendar months are dropped. Each cell is tested against the
  rest of its cut with Welch's statistic and the **normal approximation**, since `scipy` is not a dependency and
  N ≥ 30 is required before a cell gets an interval or a p. When both sides are constant, p = 1 if they are
  equal, else 0. **Holm runs over every tested cell of the three cuts together.** A close at or under zero (a
  spread) is a 422. A scalar-loop golden model checks it on four calendars (NYSE log and simple, TASE Sunday to
  Thursday, crypto seven days).
- **Volume profile in the frontend, from the chart's bars** (`drawings/volumeProfile.ts`,
  `chart/volumeProfileLayer.ts`). The user chose the chart's bars as the source, so the profile follows the
  interval, ADJ, ETH and replay with no request, and it is instant on scroll. A backend endpoint would have to
  repeat all four of those. It has 24 rows of equal price height, and a bar's volume is spread evenly over its
  high–low (one row when high = low). Up or down is close against open, ties up. The POC is the lowest row of
  the most volume. The 70 % value area grows towards the bigger neighbour, up on a tie. It is one series
  primitive under the bars and draws three things: the visible range's profile (a quarter of the pane, against
  the right edge), each intraday session's (by the exchange's day, as the session breaks) and each
  `volume_profile` drawing's (a new two-point measurement tool). The profiles are kept by window until the bars
  change, and the day starts until the bars or the zone change. The two toggles are in the Structure menu,
  saved in this browser like Gaps and Forecast.

## Consequences
- `app.db` is at version 3. An older ChartLab refuses it and `rollback` puts back the v2 backup (ADR 0176).
- The volume profile is not a registry indicator: it has no params, no golden model on the backend and no
  learn-page stub of the indicator kind. Its learn page is a concept page (`volume-profile`), and its rules are
  tested by hand vectors in `volumeProfile.test.ts`.
- Seasonality's p-values are approximate for small N, which is why cells under 30 days show none.
