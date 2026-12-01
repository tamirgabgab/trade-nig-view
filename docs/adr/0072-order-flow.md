# ADR 0072 — Order flow: each trade a buy or a sell against the quote, per bar, for the symbols marked (E10)

- Status: Accepted (2026-12-01)

## Context
A bar's volume says how much traded, not which side was paying to trade. A2a builds bars to the second from the
SIP trades and A2b measures the spread from the SIP quotes (ADR 0052, 0055); with both, each trade can be placed
on a side. E10 of `docs/SECTORS_PLAN.md` asks for buy volume, sell volume and their imbalance per bar, as an
indicator for the Day profile, with nothing new asked of Alpaca (the same two endpoints on `data.alpaca.markets`:
`test_alpaca_safety.py` is unchanged), and only for the symbols the user marks: trades and quotes are heavy.
The user chose (2026-12-01): the 20 most recent sessions of a marked symbol and each new one after them; sums
stored per minute (the indicator on bars of a minute and longer); a trade without a valid quote goes to the tick
test; and the outputs buy volume, sell volume and the imbalance in percent, the unclassified share in the legend.

## Decision
**The rule** (`app/data/order_flow.py`, formulas in its docstring)
- **Which trades and quotes count is A2a's and A2b's, not a second set.** A trade is classified only when it
  **sets the price** by `seconds.RULES` (a regular sale, an intermarket sweep, an extended-hours trade): the set
  `quotes.paid` already uses. A quote counts by `Quotes.valid`: two-sided and not crossed. The quote in force is
  `quotes.in_force` (made public), the last row at or before the trade's time.
- **Lee and Ready (1991), without their five-second lag** (the SIP stamps both to the nanosecond). With $p$ the
  trade's price and $m = (a + b)/2$ of the quote in force: $p > m$ a **buy**, $p < m$ a **sell**, $p = m$ the
  **tick test** (prices within `quotes.TICK`, $10^{-9}$, are equal: a midpoint is not exact in floats).
- **The tick test**: the sign of the last change of price among the session's price-setting trades up to this
  one, $\operatorname{sign}(p - p^-)$ with $p^-$ the last price different from $p$ (a zero tick takes the last
  change). **The tie rule's own tie**: while the session has had no change of price the trade is
  **unclassified**.
- **A trade with no quote before it**, a one-sided quote or a crossed one: the tick test (the user's choice).
- **No lookahead.** A trade reads the quotes and the price-setting trades at or before its own time, nothing
  later; a quote stamped on the same nanosecond counts.
- **The sums.** Of the trades that count in the volume (`RULES`), per minute: $B$ (buys), $S$ (sells), $U$ (the
  rest). $U$ holds the trades the tick test left unclassified and every trade that counts in the volume without
  setting the price: odd lots, opening and closing prints, average-price and late reports. Those are **not placed
  on a side**: placing them would be a second set of rules. So $B + S$ is the classified volume and $B + S + U$
  the volume.
- **The tick test's state** (the last price, the sign of the last change) at the end of a range starts the next,
  so a range split anywhere gives the same sums when each part starts from the quote in force. It starts from
  nothing at each session's open: the test does not cross a night.

**What is downloaded** (`app/data/flow_service.py`, `app/data/cache/flow_cache.py`)
- **Only marked symbols.** A mark per symbol in the Data quality tab's Backfill table (and
  `scripts/backfill -Flow`), stored with the queue's intent. Before it is set a dialog shows the estimate: the
  disk (about 0.5 MB for the 20 sessions: a row a minute at 64 bytes) and that the download, not the disk, is the
  heavy part.
- **The 20 most recent closed sessions**, the close 16 minutes behind (the free plan's SIP delay): each new
  session joins after it closes and nothing older is deleted. Today's session has no order flow until then.
- **Five-minute chunks in time order** inside a session (the tick test's state passes from one to the next), the
  newest session first; each chunk is three calls (the quote in force, the quotes, the trades) plus their pages.
- **A job of the backfill queue** (ADR 0066), kind `flow`, one chunk a job: while the backfill runs, after every
  bar job, as background calls behind the charts, under the lock that keeps the app and `scripts/backfill` apart,
  with the queue's back-off and its error on the symbol's row.
- **Only sums are stored**, in the bar cache's file: `flow` (a row a minute) and `flow_chunks` (the chunks
  stored whole, each with the state at its end). Never a trade or a quote.
- **Split-adjusted like the bars' volume, and kept so.** The sums are multiplied by their day's split factor
  (Alpaca's daily bars, as A2a's seconds), and the factor is stored with each chunk. Once a run of the app the
  factor of every stored day is read again before a symbol's next chunk: a day whose factor changed (a split
  since the download) is rescaled in place. So a window of several bars across a split stays in one unit.
- **The queue wakes for the next session.** With a symbol marked and nothing left to do, the app's queue sleeps
  until the next session's close plus the SIP delay, not until something is asked; `scripts/backfill` ends when
  nothing is left.
- **A marked symbol no longer served** (its type changed in the universe) gets no job, and its mark can still
  be taken back in the table; a job that downloads nothing is a failure with the queue's wait, never a success
  that repeats. A row is "queued" until its marked order flow is in, and an order-flow error leaves with the
  mark.

**How a bar reads it**
- **One optional column on the frame:** `BarFrame.flow`, a row a bar (buy, sell, unclassified), like
  `session`. `BarService` attaches it to the intraday bars (a minute and longer) of a
  symbol with stored order flow, after the window is cut, so the chart, the backtest's decision and context
  bars, replay and Python strategies read the same numbers and the indicator stays a pure function.
- **A bar** is `[start, end)` with the end at the bar's length or its session's close (the day's last 1h bar is
  half an hour); its sums are those of its minutes.
- **NaN, never a made-up value.** A bar is `NaN` unless every chunk it touches is stored whole: a symbol never
  marked (the frame carries no order flow at all), a bar not downloaded yet, a bar partly downloaded, a bar
  outside the regular session, a daily bar. A stored minute without a trade is a zero. An unmarked symbol keeps
  what it has and gets nothing new.

**The indicator** (`order_flow`, a registry entry; the frontend draws it with no change)
- **Outputs** over the last `length` bars (default 1): buy volume and sell volume (below zero) as histograms on
  the volume scale, the imbalance $100\,(B - S)/(B + S)$ and the unclassified share $100\,U/(B + S + U)$ as
  lines on the pane's own scale, a level at 0. Intraday only. The imbalance is `NaN` when nothing was classified.
- **In strategies** it is an indicator like any other: a rule may read `imbalance`; a bar without order flow is
  no signal.

## Verified
- **Hand vectors:** at the bid, at the ask, inside the spread, outside it, at the midpoint (uptick, downtick,
  zero tick, no change yet, the float midpoint), no quote, a quote after the trades, a crossed quote, each
  one-sided quote, a quote on the trade's own instant; which trades count; a minute's and a bar's sums.
- **A golden scalar model** (one trade at a time, sharing no code) on generated tapes with every kind of trade
  and quote, exactly; the indicator's golden model on every bar, `rtol=1e-9, atol=1e-12`.
- **Properties** (Hypothesis): buy + sell + unclassified is the volume of the trades that count and buy + sell
  at most the price-setting volume; a trade's side does not change when later trades and quotes arrive; any split
  of a range gives the same sums; a bar outside the stored chunks is `NaN` and inside them the sum of its
  minutes; the indicator bounded and unchanged in replay.
- **The service and the queue on fakes:** the order of sessions and chunks, the state from chunk to chunk, a
  half day, bars of 1m to 1h, the jobs after the bars and under the lock, a failure's back-off.
- **Through the API** with the cache filled by the test; **in the browser** with the e2e cache seeded
  (`e2e/data/seed_flow.py`): the pane draws from the registry entry alone.
- **Nothing existing moved:** the 64 captured responses are identical; the registry gained one entry and the
  backfill status its new fields.

## Consequences
- + The side of the tape for the symbols that matter, from the consolidated trades and quotes, with one set of
  rules for what a trade and a quote are.
- − **A session costs minutes of calls.** By ADR 0055's measurements a session of SPY is 700 to 1,700 pages of
  quotes: 4 to 10 minutes at 190 calls a minute; a quieter stock 2 to 4. Twenty sessions are one to three hours
  a symbol, after the bars. **An estimate: none of it ran against Alpaca here.**
- − **The unclassified share is not known yet.** Odd lots are a large part of a high-priced stock's trades, and
  the auctions' prints are large; how much of the volume that leaves out is measured on the user's recordings
  (`test_alpaca_recordings.py` prints it for every recorded window) and shown as the indicator's fourth line.
- − **It lags a session**, and covers 20 sessions: enough to look at, short for a backtest. A longer window is a
  constant (`SESSIONS`) and hours of download.
- − **A split announced while the app runs** reaches the stored volumes at the next start (the provider reads
  a day's factor once a run, as for A2a's seconds), and only for a symbol still marked while the backfill runs.
  Until then a window across the split mixes two share counts.
- − The frame's order flow is lost by code that builds a new frame from columns (a transform applied after the
  bars are read); none does today.

## Alternatives considered
- **Classifying every trade that counts in the volume.** More volume classified, but an odd lot or an auction
  print placed by the midpoint is a second rule about which trades mean what; rejected by the task's own terms.
- **The tick test alone** (no quotes): a third of the calls, and wrong at the bid and the ask more often.
- **Bulk volume classification** (a bar's volume split by its return): no trades needed at all, and it measures
  something else.
- **Storing per second**: the indicator on bars to the second too, at 60 times the rows; the user chose minutes.
- **An API-layer hook** that adds the columns to the indicator's response only: the backtester and Python
  strategies would not see it.
- **A worker of its own** (like the spread table's): a second thing downloading from Alpaca next to the queue;
  the queue already has the order, the lock and the back-off.
