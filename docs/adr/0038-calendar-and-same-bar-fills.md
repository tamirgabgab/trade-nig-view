# ADR 0038 — The calendar indicator, `eq` and `in`, same-bar fills and the rule editor (C0)

- Status: Accepted (2026-11-28)

## Context
The user wants to write strategies in the Strategy tab without code (`docs/PHASE4_PLAN.md`, C0–C3), starting with
calendar rules such as "buy on Monday at the open, sell on Wednesday at the close". Before C0 the user chose
(2026-11-28): holidays from `exchange_calendars`, and same-bar fills for calendar rules only.

## Decision
- **Exchange calendars** (`app/data/trading_calendar.py`, the only importer of `exchange_calendars` 4.13.3, pure
  Python): `nyse` from the library's XNYS calendar (holidays and early closes, 1990 to about a year ahead), `tase` by
  its weekdays only (Sunday to Thursday, Monday to Friday from 2026-01-05) because the library's XTAE calendar fails
  to build (its special closes are no longer sessions after the 2026 change), `weekdays` (Monday to Friday) for
  24-hour markets and synthetic symbols. A symbol's calendar comes from its exchange (`calendar_for`).
- **The `calendar` indicator**: weekday (ISO, Monday = 1), day of the month, month, the hour and minute of an
  intraday bar's start (in the symbol's time zone by default, or New York, Jerusalem or UTC: the `zone` parameter), the trading day of the month and the trading days left in it (first = 1,
  last = 0), `NaN` where the calendar is unknown. Holidays are published in advance, so reading the calendar is not
  lookahead: every value depends on the bar's own date. The full harness: a scalar golden model (`datetime`, a day at
  a time, the library asked per day), hand vectors on known dates, `check_no_lookahead`, hypothesis cases on random
  dates and calendars (equal to the golden model, no lookahead), a learn page.
- **Binding to a symbol**: a generic `IndicatorSpec.for_symbol` hook; the parameters `calendar = auto` and
  `zone = auto` ("By exchange") become the symbol's calendar and time zone when an indicator is computed for a symbol
  (the chart, the strategies, the learn lab on a symbol). The response keeps "auto", so a chart keeps following its
  symbol.
- **`eq` and `in`** in `app/analysis/conditions.py`: equal to 1e-9; `in` with a set of 1 to 31 values on the right
  (`Operand.values`), only for `in`.
- **Same-bar fills**: `SideRules.entry_fill` and `exit_fill` (`next_open`, the default, or the bar's `open` or
  `close`). The strategy model allows `open` and `close` only when every operand the rules read is the calendar or a
  number (filters too, for entries): a price or another indicator is known only at the close. The engine (ADR 0037)
  takes a bar's open fills right after the orders of that open (an exit first, only of a position held from before
  that open; then, when flat, an entry, not in the Day profile's last minutes) and its close fills after the session
  end and before the mark. Both entries on one bar take no side, and no entry takes the side that was just closed
  at that same price (two fees for a trade of no time). Only next-open signals make reversal decisions and
  conflicts. The time stop counts whole bars held: a position entered at a close is held from the next bar. The
  golden model follows these rules (updated with the user's approval, 2026-11-28); the random cases draw the fills;
  each rule is caught when it is removed from the engine.
- **The rule editor** in the Strategy tab: rows of operand, operator and operand; groups as alternatives; long and
  short, entries and exits; weekdays and months by name, "is one of" as day buttons; the fill offered only for
  calendar rules; a new rules strategy or any rules strategy edited in place, then saved. An example strategy:
  Monday's open to Wednesday's close.

## Consequences
- + Calendar strategies are written in the tab and filled where the user means them, without lookahead.
- + The calendar knows NYSE holidays, which B3 can also use for the Day profile's early closes.
- − TASE has no holidays until the library's XTAE calendar is fixed; its trading day counts can be off around them.
- − A trade entered at a close counts its entry bar in `bars` (a whole bar it held only at the close); its time
  stop does not.
