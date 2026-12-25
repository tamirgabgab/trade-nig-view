# Markets

One page that shows the day across the indexes, the sectors, the movers, breadth, news and Israel's macro numbers.
It reads the daily bars already on disk and the live prices, and it never downloads by itself: a symbol it does not
have yet is queued for [the backfill](learn:guide-data#the-backfill) and fills in when it arrives.

![The Markets view: index tiles, the sector map, movers, breadth and the macro card](img/markets.png)

## Opening Markets

- **Markets:** the button in the top bar's **Views** group, or "Go to markets" in the command palette. **Chart**
  returns to the chart.
- The page refreshes every 60 seconds while it is shown, every 3 seconds while a symbol is still downloading. It keeps
  its period while you are in another view.
- Status lines: "Still downloading: …" lists the symbols on their way; "No daily bars could be loaded for …" lists
  the ones whose download failed.
- A click on any symbol on the page charts it and switches to the Chart view; a right-click opens [its
  menu](learn:guide-chart#the-symbol-menu).

## Index tiles

The **Indexes** row, in this order: Bitcoin, Ether and Solana; the S&P 500, the Nasdaq 100 and the Dow Jones, each
with the ETF that tracks it (SPY, QQQ, DIA); the VIX; and Tel Aviv's TA35 and TA125. A symbol that is not in the
universe is left out.

- **A tile** (its name reads "SPX 20/11/2026 16,218.48 +0.38%: S&P 500 Index. Chart it"): the date of the last bar,
  its close, the change against the close before, and a line of the last 20 daily closes. Click to chart it.
- **The ETF line** under a US index (e.g. "SPY 330.51 −0.44%: … Chart it"): the ETF's price and change. Click to
  chart the ETF.
- Indexes are not streamed: an index tile is as late as its cached daily bar, and during a session that bar may be
  the day's bar still forming (its "close" is then the price at the last refresh). The ETF lines and the coins can
  be live: a live price (a trade, or a coin's quote midpoint) replaces the last price when it is at most 15 minutes
  old, and the tile then reads "live" after its change. See [Live prices](learn:guide-data#live-prices).

## The sector map

The **Sectors** card shows every stock of the 11 US sectors (5 each) and of the Tel Aviv 35 group (12), one tile
each, all the same size.

- **Period:** 1D (the day's change, the default), 1W, 1M, 3M, YTD, 1Y or 3Y (the total return over that period,
  dividends included). It also sets the **Up** and **Down** lists of the movers.
- **A sector's name** (a button): opens the Sectors view on its Returns tab with that sector's row open (its
  members) and scrolled to. The sector's ETF return, or the TA35 index return for Tel Aviv, is in the sector's
  title.
- **A stock's tile** (e.g. "AAPL +0.80%: Apple Inc., the day. Chart it"): coloured green up and red down, stronger
  as the move nears the period's full scale (±3 % a day up to ±60 % over 3 years). Click to chart it.
- A plain tile has no value: at 1D, a stock whose last session is not its market's day (see below); over a period,
  a stock without that much history. A move of exactly 0 is plain too.
- **A market's day** is the newest day that at least half of that market's stocks have reached; only stocks on it
  are ranked or counted, so a stock whose bars lag does not pass for today's mover.
- From 1W on, the card shows the survivorship warning (see [Survivorship](learn:guide-research#survivorship)).
- More in [Sector returns](learn:sector-returns).

## Movers

One market at a time, five stocks.

- **Market:** **US** (the 55 stocks of the sectors, the default) or **Tel Aviv** (the 12 TA35 shares).
- **List:** **Up** and **Down** rank the stocks by the day's change at 1D, or by their total return over the
  card's period; **Volume** ignores the period and ranks the last bar's volume against the mean of the 20 bars
  before it ("so far" while the day's bar is still forming: a partial day against full days).
- **A symbol** in the table: charts it. Beside it, a line of its last 20 daily closes, whatever the period.
- `Ctrl`+click rows, or tick their boxes, for [one action on several symbols](learn:guide-chart#several-symbols).
- **Wall** shows the first 30 of the ranking as small charts, on [the wall](learn:guide-chart#the-wall).

## Breadth

**Breadth by market**, one row per market:

- **Up** and **Down:** how many of the market's stocks are up or down on the market's day, live where streamed.
- **> 50d** and **> 200d:** the share of the market's stocks whose close is above their own 50- or 200-day simple
  average, on the daily bars (not live).

This is the breadth of 55 or 12 chosen stocks, not of the S&P 500 or the TA-35. More in
[Market breadth](learn:market-breadth).

## News

The US stocks with the most headlines against their usual on the US market's day: the count of headlines, and its
ratio to the median of the 60 days before. A day is unusual at 3 headlines or more and 3 times the usual or more.
Only headlines already on disk count; Markets never fetches news. Without Alpaca keys there are none.

- **A symbol:** charts it and opens the sidebar's **News** tab.
- More in [News](learn:news).

## Israel

Three series from the Bank of Israel, with the previous value beside each:

- **Bank of Israel interest rate:** the rate since the last decision (prime is this plus 1.5).
- **Inflation over 12 months:** the CPI's change over 12 months, dated by its month. The CBS publishes it about the
  middle of the next month, so it lags.
- **USD/ILS official rate:** the Bank of Israel's representative rate.

A series is kept for 6 hours, then downloaded again. When the download fails the last copy is shown, marked "the
last refresh failed"; with no copy at all that one series reads "Not available". With `OFFLINE=1` the series come
from the committed snapshots.

## Israel over time

Under the other cards, one small chart for each of Israel's rates and prices, over the **Range** you choose (1, 5 or
10 years, or since 1994; the years before hold Israel's hyperinflation). Each chart names its last value; move the
pointer over it to read any day or month.

![Israel over time: the rate, the real rate, inflation and the dollar on the E2E data](img/markets-israel-over-time.png)

- **Bank of Israel rate:** a step for each decision, in effect until the next one.
- **Real rate:** the Bank of Israel rate deflated by the inflation over 12 months of the last CPI *known* that day. A
  month's CPI counts as known from the 16th of the next month (the CBS publishes it on the 15th, in the evening), so
  the real rate on a day uses no CPI published after it. It is the Fisher ratio, $(1 + i)/(1 + \pi) - 1$ in %, and it moves
  on a decision day or a publication day.
- **Inflation over 12 months** and **Monthly CPI change:** dated by the month they describe, not the day they came out.
- **USD/ILS official rate:** the Bank of Israel's representative rate, daily.
- **New mortgages: fixed, CPI-linked** and **fixed, not linked:** the average rate of each month's new loans, from
  July 2011.

The charts read the same cached series as the [Israel](#israel) card. How the real rate is built, with an example:
[The real rate, and what was known when](learn:real-rate).

## What Markets does not tell you

- **Weights.** Every tile is the same size and breadth is a head count; nothing is weighted by market value.
- **An index's own breadth.** The members are hand-picked stocks, not the index's members over time.
- **Survivorship.** The members are the leading stocks of 2026, so their past periods look better than their
  sectors did.
- **A session clock.** Indexes, Tel Aviv shares and TA indexes are never live; live prices are IEX trades, a single
  venue. Values are as of each symbol's own last bar, so Tel Aviv can be a day ahead of New York.
- **Dividends on the day.** 1D is a price change; only the periods are total returns, and there is no switch.
- More in [Market breadth](learn:market-breadth#limits).
