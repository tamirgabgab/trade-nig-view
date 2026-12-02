# ADR 0084 — The market overview: a fourth view of indexes, sectors, movers, breadth, news and Israel's macro values

- Status: Accepted (2026-12-01)

## Context
G5 (`docs/DESIGN_PLAN.md`) is the Markets view the shell's view switch left for later: one page of what is already
served, read at a glance. The user's answers (2026-12-01, G5-1 to G5-12, recorded in `docs/DESIGN_PLAN.md`): index
tiles on top (SPX, NDX, DJI, VIX, TA35, TA125; a US index with its ETF live on a line under it); the sector map large
on the left (equal tiles, as G4's), with a column beside it of the movers (up, down, unusual volume, 5 each, one
market at a time), breadth, today's news and the Bank of Israel's rate, yearly inflation and official dollar rate,
each with its date and its change from the value before; stacked below 1100 px. One Period select (1D by default,
then `/sectors/returns`' periods) for the map and the movers. Live in market hours for the US stocks and ETFs, the
rest from the cache every minute. No market-status line. A click charts a symbol; a news row opens it with the News
tab; a sector's title opens Research. No dividends or splits.

## Decision
- **Two endpoints.** `GET /api/markets/overview` reads the daily bars from the cache through `/sectors`' reader
  (`Daily`, never a download; `missing` and `failed` as there) and reuses `/sectors`' functions, so its numbers are
  theirs: the returns over each period are `return_row` on the total-return basis (no basis switch; the day is a
  price change), the above-50/200-day shares are `breadth_of`. A stock row adds its sector and its last volume over
  the mean of the 20 bars before it. The news is the News indicator's default rule (length 60, factor 3, at least 3
  headlines) on each US stock's last day, attached on a short tail of its bars. `GET /api/markets/macro` is apart:
  the Bank of Israel's series may be refreshed from the network (`MacroService`), and one slow answer must not hold
  the page; one series that fails leaves the others.
- **A market at a time.** A market is the currency of a group's benchmark (dollars: US; shekels: Tel Aviv). Each is
  ranked and counted on its own, so a part day of one is never set against a full day of the other.
- **The market's day is the day most of its stocks have.** One stock with a bar ahead of the rest (a fresh download,
  a different calendar) does not move the day: on the backend the day is the last of `breadth_of`'s calendar (a day
  at least half the members traded), on the frontend `marketDay` takes the newest day at least half the market's
  stocks reach, for the bars (`barDay`) and for the live sessions (`session`) apart. Only the stocks of that day are
  ranked and counted; the rest are left out and the count says so ("of the 3 of 4 stocks priced on that day").
- **A bar's date and a trade's session are two fields.** The live price (`liveTick`, the watchlist's rule: a
  regular-session trade no older than 15 minutes, never of a session before the quote's) moves a row's price, change
  and `session`; its `time`, returns and volume stay the bar's. A trade of a newer session is measured from the bar's
  close. The frontend merges the live prices; the backend never sees them.
- **The day's heat.** The map and the movers colour the day on the returns heatmap's scale with its full colour at
  ±3% (`HEAT_FULL['1D']`). At 1D a tile whose stock is not priced on its market's day is left plain and its tooltip
  says so. G4's treemap moves to `research/SectorTreemap.tsx`, shared by Research's Map tab and this page.
- **Index tiles.** The index from the cache (its last close, change and a 20-close sparkline); its ETF on a line
  under it, priced live. An index not in the universe is left out.
- **Unusual volume.** The last bar's volume over the mean of the 20 sessions before it. While the market is open on
  the bars' day (by its hours, `isMarketOpen`, not by live ticks) the line says the volume is so far.
- **Macro values.** The yearly inflation is the CPI's change over the 12 months before it (matched by date). The
  rate's daily series repeats the rate, so it is read as its decisions (the first day of each run): its date is the
  decision's and the value before is the rate before it. The dollar rate is the last day against the one before.

## Consequences
- The page adds no number of its own beyond the volume ratio, the yearly inflation and the decisions: everything
  else is `/sectors`' or the News indicator's, and the tests check the returns against `/sectors/returns`.
- The members are today's leaders of their sectors, so over past periods they look better than their sectors were;
  the survivorship warning is shown for every period but the day.
- Refreshed every minute (every 3 s while bars are still downloading); the US stocks and ETFs move with the stream.
- Below 1100 px the column goes under the map; 375 px is out of the profile's scope.
- The view switch now has four views: below 1100 px the chart's fullscreen button leaves the top bar (F11
  remains), as the Alert button does, so the chart's bar fits at 960 px. The other views keep it.
