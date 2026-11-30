# ADR 0055 — The bid-ask spread from SIP quotes: the spread pane and the spread by time of day (A2b)

- Status: Accepted (2026-11-30)

## Context
Phase 4's Day costs need the spread a fill pays, and the chart has none: Yahoo serves no quotes. Alpaca serves the
SIP quotes (`/v2/stocks/{symbol}/quotes?feed=sip`), back to 2016, on the free paper account. Their documentation calls
a row only "Level 1 ask/bid pair", so A2b measured first (`app/data/quote_rules.py`, run by the user on
`scripts/record-alpaca.ps1`'s recordings, which stay out of git), as A2a did for the trades. The user chose
(2026-11-29): the spread in a separate pane, off by default and turned on by a button, so the first load stays as fast;
A2b measures, shows and builds the table by time of day, and **A4b** connects it to the backtester (A2b leaves
`app/backtest` alone).

**What was measured** (windows of 2 to 3 minutes on 2026-11-24, `docs/ALPACA_PLAN.md` §A2):
- **A row is the NBBO:** 72% of the rows name two exchanges (`bx != ax`), and a book rebuilt from them as one
  exchange's quote each is crossed almost all the time. The rows are read as they are.
- **The criterion, fixed before the run, passed:** crossed 0.01% of the time (at most 1%), and 96.91% of 58,745
  price-setting trades within a cent of the bid and the ask (at least 95%).
- **The width is real:** the time-weighted median sits next to the mean in every window; no zero sizes, no rows out
  of order; the rows behind the mean are ordinary `R` quotes. No row is filtered.
- **Time-weighted spread, cents (bps), open / mid / close:** AAPL 13.66 (3.94) / 5.34 (1.52) / 1.74 (0.49); SPY 5.23
  (0.73) / 3.10 (0.43) / 1.64 (0.23); BRK.B 124.08 (21.66) / 19.84 (3.44) / 14.09 (2.44). AAPL on 2016-01-05: 1.09 c
  (1.05 bps): in cents AAPL's spread grew with its price ($104 to $351), in bps it barely moved.
- **What the trades paid,** the median of `2|p - mid|` of the price-setting trades, is below the quoted spread (cents,
  open / mid / close: SPY 5/3, 3/2, 1/1; AAPL 13/5, 5/2, 2/1; BRK.B 105/32, 19/11, 12/5): most AAPL and BRK.B trades
  print between the bid and the ask.
- **Volume:** 18 to 43 thousand rows a minute for SPY, 100 to 1,400 for BRK.B: a half hour of SPY is 54 to 129 pages.
  A whole session of quotes is far too much to load on demand on the free plan's 190 calls a minute.

## Decision
- **The spread of a second** (`app/data/quotes.py`): row `i` holds from its time to the next row's; it counts when it
  is two-sided and not crossed, whatever its condition (the 2016 rows carry `?`). With `s = ask - bid`,
  `m = (ask + bid) / 2` and `d_ik` the time row `i` holds inside second `k`, the store keeps per second
  `Q_k = Σ s d_ik`, `R_k = Σ (s / m) d_ik` and `D_k = Σ d_ik`. A bar of `Δ` seconds (key `⌊k/Δ⌋Δ`, the bars' own grid)
  is `100 ΣQ / ΣD` cents and `10^4 ΣR / ΣD` bps. The sums add up, so any split of a range gives the same bars when
  each part starts from the quote in force (the last row before it). Tests: hand vectors, a golden scalar model, the
  split property, and on the user's recordings the same numbers as `quote_rules`.
- **The pane** shows the quoted spread, time-weighted, on bars of 1s to 30s only (where a bar's own spread is what a
  fill of that bar meets), for the US stocks and ETFs that have seconds. `SPR` in the bottom bar turns it on
  (persisted, off by default); on 1m and longer it is disabled and its title points to the Data quality tab.
  `GET /api/spread` serves at most an hour a request; a 422 for minutes and longer or a symbol without Alpaca.
- **Five-minute chunks** (`app/data/spread_service.py`, `CHUNK_S`), on the clock's grid and only inside regular
  sessions (a half day ends at its early close), so the session's edges are chunk edges.
  - **The browser** asks the chunks of the visible span one at a time, newest first, so bar requests never queue
    behind them; a chunk is asked again 60 to 75 s after each load until the backend can have stored it whole
    (its five minutes, the 16-minute cut, that refresh and a minute's margin: about 23 minutes after its start).
  - **The backend** downloads a chunk not cached whole once per symbol at a time (the quote in force, then 60 s
    slices in parallel within the token bucket) and stores its per-second sums in `bars.db`. A chunk that reaches the
    free plan's cut (the quotes are 16 minutes behind) is stored but not marked whole, so the next request takes it
    again.
- **Split-adjusted cents on read:** the store keeps `Q` at the day's own prices; the pane divides it by the day's split
  factor (`AlpacaProvider.day_factors`, A2a's), so a split never leaves stale cents in the cache. bps need no factor.
  A failure to read the factors is a 503, like a chunk's.
- **The spread by time of day** (`app/data/spread_profile.py`), the table A4b will charge from:
  - **Marks:** every 5 minutes in a session's first and last half hour, every 30 minutes between: 23 a full day, 17 a
    half day. A mark's slot is its distance from 09:30 on a full day; the last half hour keeps its distance to the
    close, so a half day's 12:55 is the 15:55 slot.
  - **Days:** the 20 most recent sessions that have closed (the close 16 minutes behind) and one session a quarter
    since 2016, the first on or after the 15th of February, May, August and November (a fixed rule: a picked day never
    moves). 63 days as of 2026-11-30, newest first.
  - **A sample** is the 10 s from its mark (`SPAN_S`): the time-weighted quoted spread and the median of what the
    price-setting trades paid against the quote in force (A2a's `RULES` decide which trades set the price), in cents at
    the day's own prices and in bps of the mid. **Both are stored**, quoted and paid, so A4b can choose. Three calls a
    sample (the quote in force, the quotes, the trades); about 4,300 calls a symbol, some 23 minutes at 190 a minute.
  - **On demand, kept forever:** a symbol is sampled the first time its pane is turned on (and, in A4b, when it is
    backtested). One worker thread fills one symbol at a time, the latest request first: a request made during a run
    stops it after the current sample and puts the running symbol right after the new one. Every call it makes waits
    while a chart loads (the provider's priority gate).
  - **Gaps and errors:** a mark without a quote stores a null spread, one without a price-setting trade a null paid. A
    session with no quote at its open mark (the symbol was not listed yet) is stored empty after that one call. A
    provider error stores nothing for that mark and ends the symbol's run; the error is kept for the tab, and the next
    request goes on from there. A sample of another span than `SPAN_S` is taken again.
  - **The table:** `GET /api/spread/profile` gives the medians by slot over the recent sessions and by year over every
    sample, the progress and the run's state; `POST` queues the symbol first. The Data quality tab shows both tables.

## Consequences
- 1s to 30s charts get a spread pane from the consolidated quotes, and the backtester (A4b) gets a measured spread by
  time of day per symbol in place of a guess.
- **The 10 s span stands** (measured on the user's recordings of one day, kept by the user 2026-11-30). `quote_rules`
  puts a window's first 10 s against its first minute: within 12% in 7 of 11 windows, the median ratio about 1.05, and
  8 of 11 above 1. The outliers are AAPL's open (+49%: the spread narrows fast in the first minute, 15.9, 13.2 and
  11.9 c a minute) and thin BRK.B (±23%: about 100 quotes a minute at midday, one quote held 23 s). The 10 s after a
  mark are what an order at a bar's boundary meets, each slot is a median over 20 sessions, and a whole minute would
  cost 1.2 to 1.5 times the calls. A thin symbol's sample is noisier. If `SPAN_S` ever changes, every sample of the old
  span is taken again on the next request.
- **The 09:30 slot is the market right after the opening auction.** The official open prints within half a second of
  09:30:00 (AAPL at .160, SPY at .427, BRK.B at .441), and BRK.B's widest quotes (184 to 262 c, 09:30:08 to 09:30:41)
  come after it. Before the print the spread is narrower (SPY 1.43 c before and 5.44 after, AAPL 14.13 and 23.84). So
  the slot is what a market order pays in the open's first seconds; a fill at the official open (the auction) pays no
  spread. A4b decides which of the two the Day profile assumes.
- **A split while the app runs:** the provider reads each day's factor once per process, so a split announced while
  the app runs reaches the pane's cents from the next restart. The bps and the table (cents at the day's prices) are unaffected.
- **The table's cents are at each day's own prices,** not the chart's split-adjusted ones: they are what was quoted.
  Across years and splits compare the bps.
- **Paid is a median per trade** of mixed prints (odd lots, sweeps, midpoint fills): it is what trades paid, not what a
  given order type would pay. A4b decides which column it charges.
- **The cost of the table** is a background download per symbol (some 23 minutes on an idle plan), paid once; the
  chart's own loads always go first.
