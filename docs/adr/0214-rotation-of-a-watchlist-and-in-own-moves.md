# ADR 0214 — Rotation: a watchlist, an indicator, and distances in own moves

- Status: Accepted (2026-12-21)
- Round: LK5 (`docs/LK_PLAN.md`); extends ADR 0068. Additions only: the map's default numbers, ids and parameters did
  not move. No new dependency and no `app.db` change.

## Context
LK5 asked for a relative-rotation indicator and a quadrant view of a watchlist. The view was mostly there: Sectors ›
Rotation (E3, ADR 0068) has the quadrants, the trails, the player and the table, for sector ETFs and a sector's members.
Two things were missing: the user's own lists, and one symbol's rotation over time on its chart. A mixed list also
raises a problem that sector ETFs do not: a wild stock stands far from the centre because it is wild.

## Decisions
- **One formula.** `sectors.rotation` serves the map and the new indicator (`rotation`), so there is no second
  implementation. The published graph's formula is proprietary; ours stays as ADR 0068 has it.
- **Own moves (`normalized`, off by default).** Both distances from 100 are divided by $\sigma_t$, the population
  deviation of the relative price's last $n$ log returns, in percent. One positive divisor for both axes keeps every
  point on its own ray from the centre, so the quadrant and the direction never change; only the distance does. A
  window with no spread has no value.
- **A watchlist is a set of the same tab,** against SPY, by its own query parameter (`watchlist`). SPY itself is the
  map's centre, not a point. Only saved lists: an account's holdings (XY16) are not offered and not read.
- **Another currency** is taken to dollars at the day's rate, as `/sectors/strength` does, so a share in shekels
  carries the rate's move, and the page names those symbols. An exchange rate is itself a price and is not converted.
  An index in the list is set against SPY by price on both sides (it pays no dividends).
- **What a list can hold and a sector cannot:** a synthetic symbol or a pair is computed (a pair from its legs' cached
  bars, `BarService.read_daily`, as its quote is), because the backfill queue never holds it. A symbol whose last shared
  day is more than 10 calendar days behind the benchmark's has no point, only its last day in the table: it is not
  there today.
- **Above 25 symbols** only the one pointed at or followed draws its trail. A list holds up to 200, and all the trails
  at once hide the heads.
- **The quadrant is a number in the legend** (1 leading, 2 weakening, 3 lagging, 4 improving, clockwise), so that an
  alert and a strategy can read it with one condition. The indicator reads the chart's prices and defaults to the
  benchmark **Auto**, as every benchmark indicator does (ADR 0152). A bar the benchmark lacks is passed over: an EMA
  starts again after a gap, and on an intraday chart a coin against SPY would never warm up.

## Alternatives
- **A z-score of each axis** (its own mean and deviation, as some public scripts do): it moves the centre, so the
  quadrant would depend on the switch, and a symbol that leads for a year would read as average.
- **A deviation for each axis:** the quadrant would hold, but a point would turn about the centre, and the angle is what
  a trail is read by.
- **A side-panel map:** a second home for the same view.

## Consequences
- The chart and a watchlist's map can differ for one symbol: Auto is the sector's ETF and the list is against SPY; ADJ
  off is the map's price return; the indicator does not convert a currency. The learn page lists the three. On the
  same benchmark and prices a test holds them equal.
- With the switch on, a line moves when the volatility does, not only when the price does.

## Answers (2026-12-21, before LK5)
The existing formula with a normalised mode off by default; SPY for the whole list; inside Sectors › Rotation; the trail
as it was (8 points, 5 days apart); two lines and the quadrant's number; the chart's prices. One answer was not the
recommended one: symbols in another currency are shown on the map with the rest, their move including the exchange
rate's, and not only listed in the table.
