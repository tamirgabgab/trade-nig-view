# ADR 0067 — Sector research I: returns by period and relative strength, in a full-window Research view (E2)

- Status: Accepted (2026-12-01)

## Context
E2 of `docs/SECTORS_PLAN.md`: a "Sectors" view with returns by sector and period as a heatmap, each sector's members
against their ETF, and relative strength against SPY with its trend; the math in `app/analysis/sectors.py`, verified
like an indicator (hand vectors, a golden scalar model, properties with no lookahead, learn pages). Two things need
care: New York and Tel Aviv trade on different days and in different currencies, and a total return is not a price
return. The user chose (2026-11-30): a full-window "Research" view next to the Planner; the Tel Aviv shares as their
own row against `TA35.TA` (price returns on both sides); a Tel Aviv share's relative strength against `TA35.TA` in
shekels and also against SPY in dollars; periods by calendar date from the last bar with total return by default
and a switch to price return; `adj_close` for returns and relative strength.

## Decision
- **The groups come from the universe** (`app/api/sectors.py: groups`, from `sectors_watchlist`, ADR 0064): one
  per GICS sector (its ETF, then the US stocks with that `sector`) and "Tel Aviv 35" (the index, then the shares of
  that `group`, whatever their GICS sector). A group's benchmark is its ETF or index. The market is `SPY`, named
  once in the backend. The frontend holds no list.
- **The return of a period** (`period_return`): `R = P_e / P_b - 1`, with `b` the last bar at or before the period's
  anchor, counted on the calendar from the last bar's date: 7 days for 1W; the same day of the month 1, 3, 12 or 36
  months back for 1M, 3M, 1Y, 3Y (the month's last day when it has none); 31 December of the year before for YTD.
  A history that starts after the anchor has no return (NaN, shown as an empty cell). `P` is the adjusted close for
  a total return and the close for a price return.
- **Two calendars are compared on the days both have** (`common_days`), and returns are taken after that: a move
  from Thursday to Monday on one side is set against the same days on the other.
- **Against its reference** a row carries the difference of the two returns, both taken on the days the two share
  (so a side whose last bar is newer does not shift the period), and the trend of the relative strength. A member's
  reference is its group's benchmark; an ETF's is the market; the Tel Aviv index has none here (another currency).
  Against an index both sides are price returns, whatever basis the page shows: an index pays no dividends.
- **Relative strength** (`relative_strength`): `RS_t = 100 (P_t / B_t) / (P_0 / B_0)` on the common days.
  Shown from a later day it is rebased at the first shown day that has a value (`rebased`).
- **Its trend** (`trend`): the least-squares slope `β` of `ln RS` over the last `W` bars (63 by default; 21 or 126),
  reported as the fitted line's change over the window, `T = exp(β (W-1)) - 1`. It does not depend on the rebase
  day, and it needs no "bars a year": a window that mixes two calendars has no fixed number of them (ADR 0011
  counts bars a year for one series). `direction` is up or down past 1 %, flat inside.
- **Two currencies** (`/sectors/strength`): when the two sides trade in different currencies, each side that is
  not in dollars is divided by its currency's rate of the same day (`ILS=X` for shekels) on the days it shares with
  the rate, and the response says `in_dollars`. A rate that is not in the universe is a 422; a rate whose bars are
  not here yet is a 503 the page asks again.
- **Read from the cache** (E1, ADR 0066): the endpoints download nothing. `/sectors/returns` reads each symbol's
  newest 1,200 daily bars, counted from its own last one (so a symbol not refreshed for weeks keeps its 3Y), lists
  the symbols still downloading (`missing`, the page asks again every 3 s) apart from those that could not be
  loaded (`failed`, no polling), and asks the queue for what is missing or stale.
- **The Research view** (`frontend/src/research/`, `view: 'research'` next to the Planner's): a "Returns" tab, the
  heatmap (a diverging scale: the app's up and down colours mixed into the background by the size of the return,
  scaled per period; the text keeps the text colour, the number and its sign carry the value), with a sector's
  members under it once opened; and a "Relative strength" tab, one pair's line with the 100 line, a readout under
  the pointer, the range (1Y, 3Y, 5Y, all) and the trend's window. A symbol's name charts it.
- **Learn pages:** `sector-returns` and `relative-strength`, with the planner pages' sections and symbol tables.
- **Verified:** hand vectors (anchors, a weekend anchor, YTD, a short history, the dividend, the two calendars,
  the trend of three points); golden scalar models (`tests/golden/sector_models.py`) on every bar of every golden
  data set, each against SPY, at `rtol=1e-9, atol=1e-12`; properties (no value reads a later bar, the price unit
  does not matter, a series against itself is 100, two series mirror each other, the common days are symmetric);
  the API against the CSV files.

## Consequences
- The e2e universe gained two sector ETFs, a second sector's stock and a Tel Aviv index and share on Tel Aviv's
  days, so the golden indicator tests run over five more series. It has no `ILS=X`: the Planner's e2e tests need the
  backend without Yahoo's rate; the conversion to dollars is tested on a universe built in the test.
- Each symbol's returns are as of its own last bar; a Tel Aviv row can be a day ahead of a New York one.
- A relative strength in dollars carries the exchange rate's move; the view says when a line was converted.
- The members were chosen in 2026: over past years they flatter their sector (said on the learn page; E3 says it in
  the view, where breadth and rotation make it matter more).
- `BarCache.read` and `BarService.cached` take `tail`, the newest bars only.

## Alternatives considered
- **Periods in bars** (5, 21, 63, 252, 756): simpler, but the same number of bars is a different date in New York
  and in Tel Aviv, and a holiday week would shorten "one week".
- **An annualised slope** for the trend: needs bars a year, which a window over two calendars does not have.
- **A z-scored or smoothed trend:** another window and another warm-up for a number that is already one fit.
- **Tel Aviv inside the GICS sectors:** mixes shekels with dollars and two calendars in one row (the user chose its
  own row).
- **Reading whole histories for the heatmap:** about a second for 80 series of decades; the newest 1,200 bars are
  enough for three years.
