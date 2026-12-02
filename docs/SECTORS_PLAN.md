# Phase E — Equities by sector, and more of Alpaca's market data (plan)

- Status: **in progress**: E0 done and approved by the user on 2026-11-30 (ADR 0064); E1, E2 and E3 done and approved by the user on 2026-12-01 (ADR 0066, 0067, 0068); E4 done on 2026-12-01 (ADR 0069); E5 done on 2026-12-02 (ADR 0070), waiting for the user's demo. Asked for by the user on 2026-11-30, after Phase A.
- Out of order, at the user's request (2026-12-01, while E5 was in progress): E6 (ADR 0071), E10 (ADR 0072), E7
  (ADR 0077), E8 (ADR 0078) and E9 (ADR 0080) done on 2026-12-01, waiting for the user's demo.
- Rounds: E0 to E4 (sectors), then E5 to E10 (more of Alpaca's market data); sizes and models in the table under
  [Rounds](#rounds). One round per session. E1 to E4 run in order; E5 to E10 in any order the user picks, except
  E6, which needs E1's backfill. E11 (implied volatility from options) was taken out of the plan by the user on
  2026-12-01 (see [Out of scope](#out-of-scope-for-now)).

## Goal

More symbols to learn from and research: the eleven S&P sectors, their leading stocks and the leading Tel Aviv
shares, with the data and the research views to compare them. Before E0 the universe held ten large technology
stocks and four broad ETFs; since E0 it holds 97 symbols. Rounds E5 to E10 add more kinds of market data from
Alpaca (crypto, realized volatility, auctions, halts, news, order flow), so forecasts and backtests rest on more
than daily bars.

## The user's answers (2026-11-30)

| Question | Answer |
|---|---|
| How many symbols | The 11 sector ETFs and about 5 leading stocks in each sector (about 56 new US symbols) |
| Israel | Yes: the leading TA-35 shares (about 12), daily bars from Yahoo (Alpaca has no Tel Aviv data) |
| Intraday depth | Daily for every symbol; 1h and 5m from 2016 for every US symbol; 1m from 2016 only for the symbols the user marks |
| What to build | Sector research views, and backtests by sector |
| Not now | Adding any ticker from a search; fundamentals (market cap, P/E) |

## The user's answers for E1, E2 and E3 (2026-11-30, one session)

| Question | Answer |
|---|---|
| A quote of a symbol with no cached daily bars (E1) | `/api/quotes` reads the cache only and downloads nothing: the row shows "loading" until the queue reaches it, a stale series is shown as it is and refreshed in the background |
| When the queue starts by itself (E1) | Daily bars of every symbol at every start of the app; 1h, 5m and 1m only after Start, resumed after a restart unless paused |
| What the daily collector collects (E1) | Only what cannot be recovered later: Yahoo's short windows (1m, 5m, 1h of symbols Alpaca does not serve) and every symbol's daily bars; Alpaca's symbols are left to the queue |
| Where the backfill runs (E1) | In the app (the buttons) and in `scripts/backfill.ps1` without the app; a lock file in `data/` keeps two queues from running at once |
| Extended hours (E1) | Not backfilled: the `+ext` series keep loading as the chart scrolls back |
| The corporate-actions table (E1) | One row per US symbol (checked when, events compared, disagreements, error), disagreements first; the queue checks each symbol once a day and stores it; Tel Aviv, indices and futures are "not checked" |
| Where the Sectors view lives (E2) | A full-window "Research" view next to the Planner; the Research area of ideas stays in the Strategy tab |
| Tel Aviv (E2) | Its own row "Tel Aviv 35" against `TA35.TA`, not inside the 11 US sectors; against the index both sides are price returns (the index pays no dividends) |
| A Tel Aviv share's relative strength (E2) | Against `TA35.TA` in shekels, and also against SPY in dollars (converted by `ILS=X` of the same day; the result carries the shekel's move, said in the view) |
| Periods and the return shown (E2) | By calendar date from the last bar (1W = 7 days, 1M/3M/1Y/3Y the same day of the month, YTD from the last bar of the year before); total return by default, a switch to price return |
| The rotation formula (E3) | The ratio over its EMA, centred at 100: `X = 100 R / EMA63(R)`, `Y = 100 X / EMA21(X)` with `R` the price over SPY's; a trail of 8 weekly points; the lengths can be chosen |
| The price each measure reads (E2, E3) | `adj_close` (total return) for returns, relative strength, correlation and rotation; `close` for breadth |
| Breadth groups (E3) | All 55 US stocks by default; one sector (5 members) or Tel Aviv (12) on choice; one year shown by default, with the survivorship warning |
| The correlation matrix (E3) | A 63-session window by default (21, 126, 252 on choice); the 11 ETFs and SPY, `TA35.TA` can be added with a note that the closes are hours apart; by member: the ETF and its five members |
| Git | `main`, pushed after each round; the session's branch kept in sync |
| ADRs | 0066 (E1), 0067 (E2), 0068 (E3) |

## The user's answers for E4 and E5 (2026-12-01, one session)

| Question | Answer |
|---|---|
| A sector's ETF in a watchlist run (E4) | The sector's benchmark: the sector's portfolio holds its stocks only and is set against buying and holding the ETF; the ETF keeps its own row in the symbols table |
| What the split by sector shows (E4) | Both: the one portfolio's result attributed to each sector (the parts add up to the whole), and a separate portfolio per sector on the full capital |
| The leaderboard by sector (E4) | A filter over the rows that exist (no new run; a note that the numbers were chosen on all the symbols), and a button that fills the profile's symbol list with the sector's stocks (the run starts only when the user clicks) |
| Where the split lives (E4) | A "Sectors" tab in the Strategy results, next to Symbols, Portfolio and Screener |
| Crypto symbols (E5) | BTC, ETH and SOL against the dollar; each checked by the probe, one Alpaca does not serve is dropped |
| Where a crypto day ends (E5) | Midnight UTC (the probe confirms what Alpaca's and Yahoo's daily bars use) |
| The Day profile on crypto (E5) | Flat at the day's boundary: the position closes on the day's last bar, no entry in its last 15 minutes |
| E5's scope | One round, the stream, the quotes and the measured spread included (not split into E5a and E5b) |
| Daily crypto bars (E5) | Yahoo (the long history); intraday from Alpaca; the probe compares the two daily closes |
| Crypto in the backfill queue (E5) | Like stocks: 1h and 5m after Start, 1m only for a marked symbol; the disk estimate counts 1,440 bars a day |
| Default fees of a crypto backtest (E5) | 0.25% a side (the user can change it in every run): one commission field whose default follows the chart's symbol until a number is typed; a watchlist of stocks and crypto pays the one number shown, and the leaderboard keeps its own field |
| The order of work | The crypto probe script first (the user runs it while E4 is built), E4 closed in full, then E5 in the same session from the probe's output |
| Git | `main`, pushed after each round; the session's branch kept in sync |
| ADRs | 0069 (E4), 0070 (E5) |

## What the crypto probe measured (2026-12-02, before E5's code)

`scripts/alpaca_crypto_probe.py`, run by the user on 2026-12-02 at 15:09 UTC (a Wednesday) on the paper account
(free plan); the report stays in `data/alpaca-crypto-probe.txt` on the user's machine, the bodies in
`data/alpaca-recordings/` (never committed).

| Question | Measured |
|---|---|
| The REST endpoints | `/v1beta3/crypto/us/{bars,quotes,trades}` with the symbols in `symbols=`; the answer is keyed by symbol (`{"bars": {"BTC/USD": [...]}}`); `latest/{quotes,trades,bars}`, `snapshots` and `latest/orderbooks` answer too |
| The symbol | Only `BTC/USD` (the pattern `^[A-Z]+x?/[A-Z]+$`); `BTCUSD` and `BTC-USD` answer 400; several symbols in one call work |
| Depth | Bars of BTC, ETH and SOL from 2021-01-01 (the first minute at 06:00 UTC on `us`, 00:00 on `us-1` and `eu-1`); Yahoo's daily series from 2014-09-17 (BTC), 2017-11-09 (ETH), 2020-04-10 (SOL) |
| The daily bar | Starts at 00:00 UTC, on Alpaca and on Yahoo; Alpaca's 1Day bar is exactly its UTC day's minutes (open, high, low, close and volume) |
| Yahoo's close against Alpaca's | Within 3.3 bp on BTC and ETH and 7.3 bp on SOL over a week |
| The volume | Yahoo's is dollars over every exchange (BTC about $6·10^10 a day); Alpaca's is coins on its own venue (BTC about 10 a day) |
| A Saturday's minutes | 1,439 of 1,440 bars; 779 (BTC) and about 1,240 (ETH, SOL) without volume: a minute without trades still has a bar (`n=0`), with prices |
| 5Min, 1Hour, 4Hour bars | 288, 24 and 6 a day, on the UTC clock (00:00, 04:00, ...) |
| A delay | None like the stocks' 15 minutes: the newest 1Min bar opened 93 s before the call |
| A page | 10,000 bars, `next_page_token`; `x-ratelimit-limit` 200 |
| Quotes | `ap, as, bp, bs, t` (no exchange, no condition); median spread over a minute 3.0 bp (BTC) and 10.2 bp (SOL) in 2026, 12.8 bp in 2025, 38.5 bp in 2023; none in a minute of 2021 |
| Trades | `i, p, s, t, tks` (the taker's side, no condition); sparse: none in a minute of 2026-11-24 (BTC, SOL), 4 BTC trades in 70 s of stream |
| The stream | `wss://stream.data.alpaca.markets/v1beta3/crypto/us`: `authenticated`; trades, quotes and bars subscribed; 391 quotes, 4 trades and a bar a minute in 70 s; about 2 s late; `S` is `BTC/USD` |
| Beside the stocks' `iex` stream | Both connections authenticate; the `iex` one works on after it |

### The probe's `--more` steps (2026-12-02, 15:52 UTC)

| Question | Measured |
|---|---|
| The quote in force at midnight | `sort=desc&limit=1` with `end` at 00:00 answers the last quote before it (BTC 23:59:59.8) |
| Quotes an hour | About 16,500 on BTC (a page of 10,000 held 43 minutes): read only around the marks, never whole days |
| Trades a day | 852 on BTC in 24 hours, under one a minute |
| The first rows | The first quote of all three at 2023-03-08 09:42 UTC (so a measured spread from then, the fees alone before); the first trade at 2021-01-01 |
| The quote before a mark | At most 9.7 s old (SOL), 0.1 to 0.4 s on BTC |
| A minute without trades (`n=0`, 35 to 57 of 61) | Its close is the last quote's midpoint and its high and low near the midpoints' extremes: Alpaca's crypto bars are midpoint bars |

## The user's answers for E5 (2026-12-02, after the probe)

| Question | Answer |
|---|---|
| Markets (G5) | Tiles only: BTC, ETH and SOL in the top row, live; not in the sector map, Movers or Breadth |
| Research (sectors) | Left out: a coin has no GICS sector (a watchlist backtest keeps it under "No sector") |
| Compare across weekends | As today: the compared line takes only the main chart's bars |
| The volume | Each as its source serves it, with the unit named: daily and longer in dollars over every exchange (Yahoo), intraday in coins on Alpaca's venue; nothing converted |
| The live price | The midpoint of the latest quote (trades are too sparse to move a price) |
| The measured spread's marks | Every hour on the hour UTC, 24 a day; the 20 most recent UTC days and one a quarter |
| More features on crypto | Realized volatility (E6) on UTC days, and charts to the second built from the quotes' midpoints (the trades are too sparse: changed after `--more`; with the spread pane); order flow (E10), news (E9), auctions (E7) and halts (E8) stay off for crypto |
| `npm audit` (cross-spawn 7.0.6, pulled by eslint) | Fixed in the lock file, a separate commit |

## The user's answers for E6 and E10 (2026-12-01, one session)

| Question | Answer |
|---|---|
| Where the estimator is chosen (E6) | A selector in each tool: a new option in the Volatility tab's selector, a selector in Risk and in Trade plan, and a field of the strategy's sizing, saved with it; every default stays what it is |
| What the new estimator gives VaR, ES and the trade plan (E6) | Two options in the selector: the realized volatility of the last month (the direct swap of Yang-Zhang) and the HAR-RV forecast of the next day (walk-forward, refitted every 20 bars) |
| When the new estimator cannot be computed (E6) | A clear message and no number: no 5m bars (Tel Aviv, indices, futures), an interval other than daily, or too short a history. A backtest's entries stay unsized, are counted and the run's note says why; nothing falls back to another estimator |
| The realized volatility as a line on the chart (E6) | Not in this round: the tabs and the sizing only, the HV indicator is left as it is |
| How far back the order flow of a marked symbol goes (E10) | The 20 most recent sessions, and every new session after them |
| The resolution of the stored sums (E10) | A minute: the indicator on bars of 1m and longer; only sums are stored, never the trades |
| A trade without a valid quote at its time (E10) | The tick test (a price above the last different price is a buy, below it a sell); with no earlier different price in its session it is unclassified |
| The indicator's outputs (E10) | Buy volume, sell volume and the imbalance in percent, with a length over which the sums run; the unclassified share in the legend |
| Git | `main` only, pushed after each round; the branch that holds E5's work in progress is left alone |
| ADRs | 0071 (E6), 0072 (E10); 0070 stays reserved for E5 |

## The user's answers for E7 and E8 (2026-12-01, one session)

| Question | Answer |
|---|---|
| The order of work | A probe script first (`scripts/alpaca_auctions_probe.py`, the user runs it and pastes its output), then E7, then E8 |
| Which auctions, at which intervals (E7) | The opening and the closing auction, at every interval: a daily bar's open and close, an intraday bar's where it starts at the open or ends at the close |
| How a backtest uses them (E7) | A cost setting, "Auction fills", whose default leaves every run as it was |
| Which price is the auction's (E7) | The listing exchange's official price (its official open or close, else its auction print) |
| A session without its auction (E7) | The bar's own price, as without the setting, counted with its reason in the run's note |
| The auction volume (E7) | An indicator, "Auction volume": the opening and closing auctions' share of the day's volume, with the full DUT harness |
| How far back (E7) | Every US stock and ETF back to 2016, in the backfill queue, with a column in its table |
| The source of the statuses (E8) | Alpaca only: IEX if it sends statuses, else the delayed SIP feed with the badge saying it is 15 minutes late |
| The history (E8) | What is recorded from now on (there is none to download) |
| The rule (E8) | No fill during a halt, always on, in backtests and practice: orders, stops and targets fill at the first price after it, counted in the run's note |
| The display (E8) | A badge only: "Halted" or "LULD pause" with the reason and the time (and the delay) in the watchlist row and the chart's legend; "Resumed" for a few minutes |
| Which symbols (E8) | Every US symbol of the universe, on a connection of its own for the statuses |
| Git | `main` only, pushed after the session; the session's branch kept in sync |
| ADRs | 0077 (E7), 0078 (E8) |

## The proposed symbols (confirmed in E0, each checked on the user's machine)

| Sector | ETF | Stocks (existing ones in bold) |
|---|---|---|
| Information technology | XLK | **AAPL**, **MSFT**, **NVDA**, **AVGO**, **AMD** |
| Communication services | XLC | **GOOGL**, **META**, **NFLX**, DIS, TMUS |
| Consumer discretionary | XLY | **AMZN**, **TSLA**, HD, MCD, NKE |
| Financials | XLF | JPM, BRK-B, V, MA, GS |
| Health care | XLV | LLY, UNH, JNJ, ABBV, MRK |
| Industrials | XLI | GE, CAT, RTX, HON, UNP |
| Consumer staples | XLP | WMT, PG, COST, KO, PEP |
| Energy | XLE | XOM, CVX, COP, SLB, EOG |
| Utilities | XLU | NEE, SO, DUK, CEG, AEP |
| Materials | XLB | LIN, SHW, APD, FCX, NEM |
| Real estate | XLRE | PLD, AMT, EQIX, SPG, O |
| Tel Aviv (TA-35) | TA35.TA (index) | TEVA.TA, LUMI.TA, POLI.TA, DSCT.TA, MZTF.TA, NICE.TA, ESLT.TA, ICL.TA, BEZQ.TA, TSEM.TA, NVMI.TA, AZRG.TA |

Sectors follow GICS as the sector ETFs hold them. Yahoo quotes Tel Aviv shares in agorot; E0 shows them in shekels
(ADR 0064).

## Rounds

### Models
The model is chosen at the start of each round's session (`/model`); switching mid-session pays for the whole
context again. Prices and the effort notes are as in [REVIEW3_PLAN.md](REVIEW3_PLAN.md#the-rounds).

| Round | Size | Recommended | Economical | What the economical option gives up |
|---|---|---|---|---|
| E0 | S | Sonnet 5.5, high | Sonnet 5.5, medium | Almost nothing: mostly the symbol list, one model field and a script |
| E1 | M | Opus 5.5, xhigh | Opus 5.5, high | Some depth on resume, rate limits and concurrency; not lower than Opus here |
| E2 | M | Opus 5.5, high | Sonnet 5.5, high | Little: the golden harness checks the math; aligning NYSE and TASE calendars needs care |
| E3 | M | Opus 5.5, xhigh | Opus 5.5, high | Some care in the design (the rotation formula, survivorship in breadth) |
| E4 | M | Opus 5.5, xhigh | Opus 5.5, high | Little: the split is checked against the whole run; backtest numbers stay on Opus |
| E5 | L | Opus 5.5, xhigh | Opus 5.5, high | Some depth: a 24/7 market touches sessions, the calendar, the profiles and annualizing |
| E6 | M | Opus 5.5, xhigh | Opus 5.5, high | Little: the golden harness checks the estimator; the HAR fit needs care |
| E7 | S | Opus 5.5, high | Sonnet 5.5, high | Little: a new fill price is checked against hand vectors; engine numbers stay on Opus |
| E8 | S | Sonnet 5.5, high | Sonnet 5.5, medium | Almost nothing: a status feed and a no-fill rule |
| E9 | M | Opus 5.5, high | Sonnet 5.5, high | Some care in the event study (windows, overlap, no lookahead) |
| E10 | M | Opus 5.5, xhigh | Opus 5.5, high | Some depth: classifying trades against quotes, data volume |

- **The mixed choice** (recommended to save tokens): the economical column in every round; `code-review` at high in
  every round's cleanup pipeline whatever the model.
- **Not used:** Haiku 5.5: too much of each round is design, not typing.

### E0 — The sector universe (S) — done, approved 2026-11-30 (ADR 0064)
- `sector` (one of the 11 GICS sectors, or none) and `industry` on `SymbolInfo`; the symbols above in
  `config/universe.toml`; the existing ten stocks get their sectors.
- A "Sectors" watchlist with one section per sector (the user's own watchlists are left alone); the search and the
  legend show the sector.
- `scripts/check_universe.py` (the user's machine): for every symbol, Yahoo's first date, last close, currency and
  whether Alpaca serves it; a symbol that fails is dropped before the round closes.
- Tests: every stock has a known sector, every sector has its ETF, no duplicate; no network.
- Risks: the agorot unit; TASE's holidays and hours for intraday bars (daily only here); the live snapshot covers
  every watchlist symbol every 5 s (one batched call), the IEX stream stays at 30 symbols.

### E1 — Data at scale (M) — done, approved 2026-12-01 (ADR 0066)
- A background backfill queue: one symbol at a time, rate-limited, resumable after a restart, the newest data first.
  Daily for all; 1h and 5m from 2016 for the US symbols (about 20 MB each at 5m, about 1 GB in all); 1m from 2016
  for the symbols the user marks (about 100 MB each), with the disk estimate shown before it starts.
- A "Backfill" section in Data quality: progress, depth and the last error of each symbol; start, pause, mark for 1m.
- The corporate-actions check (A4b) for every symbol in one table; the collector (`install-collector.ps1`) covers the
  new watchlist.
- Tests: the queue's order, resume and back-off on fakes; no network.

### E2 — Sector research I: returns and relative strength (M) — done, approved 2026-12-01 (ADR 0067)
- A "Sectors" view in the Research area: returns by sector and period (1W, 1M, 3M, YTD, 1Y, 3Y, total return) as a
  heatmap; each sector's members against their ETF.
- Relative strength against SPY (the ratio of closes, rebased) and its trend, for a sector or a stock.
- `app/analysis/sectors.py`, pure numpy, formulas in docstrings; golden scalar models, hand vectors and properties
  (including no lookahead); learn pages.

### E3 — Sector research II: correlation, rotation and breadth (M) — done, approved 2026-12-01 (ADR 0068)
- A correlation matrix of daily log returns over a chosen window (rolling, by sector or by member).
- Sector rotation: relative strength against relative momentum, a quadrant chart with each sector's recent trail
  (an RRG-style chart; the published RRG formula is proprietary, so a documented formula and an ADR).
- Breadth inside the universe: the share of members above their 50- and 200-day averages, and an advance/decline line.
- Same test harness and learn pages as E2.

### E4 — Backtests by sector (M) — done 2026-12-01 (ADR 0069)
- Watchlist runs (B5) on a sector's watchlist, with results split by sector; a one-capital portfolio per sector.
- The leaderboard (B7) filtered by sector; the measured spread (A4b) where a symbol's table is sampled.
- Tests: the split adds up to the whole run; a symbol's result does not change with the sector it is grouped in.

## More of Alpaca's market data: E5–E10 (added 2026-11-30, the user's request)
Ideas from a conversation with the user, added to Phase E at their request; the user asked for crypto data in
particular. Every round stays inside CLAUDE.md §10 and ADR 0040: market data only, from `data.alpaca.markets` and
`stream.data.alpaca.markets` (no other Alpaca host, so `test_alpaca_safety.py` needs no change), no trading or
account endpoint, the keys in `.env` only. What each endpoint serves, how far back and on which feed is not taken
from memory: each round starts like A0, with a probe and recorded responses on the user's machine
(`alpaca-probe.ps1`, `record-alpaca.ps1` extended), and the tests run on those recordings, never on the network.
The existing indicators keep their ids, params, defaults and numbers: a new estimator is a new option or indicator.

### E5 — Crypto (L)
- From Alpaca: crypto bars (minute to daily, around the clock), crypto quotes and trades, and the crypto stream for
  live prices. The depth of history is checked by the probe; Yahoo's daily crypto series can extend it back.
- A "Crypto" group in `config/universe.toml` (e.g. BTC/USD, ETH/USD, SOL/USD; the list confirmed with the user and
  checked like E0), fractional units, prices in USD.
- A market that never closes: sessions, the trading calendar, the Day profile's session end and "no entry near the
  close" get a definition for a 24/7 market (one ADR); bars a year counted, not assumed (ADR 0011).
- Indicators, research, backtests (fees and the measured spread from crypto quotes), replay, practice and live
  prices work on a crypto symbol like on any other.
- Tests: the calendar has no gaps on weekends, a 24/7 day's 4h bars, annualizing over 365 days; no network.
- Risks: the stream's symbol format (`BTC/USD`) against the app's symbols; weekend bars in charts that skip them.

### E6 — Realized volatility from intraday bars (M, after E1) — done 2026-12-01 (ADR 0071)
- From Alpaca: nothing new, the SIP 1m and 5m bars E1 backfills.
- Realized variance from 5m returns (with the overnight return), and a HAR-RV forecast (daily, weekly and monthly
  realized variance as regressors) as a new estimator next to the OHLC ones; the user chooses which one feeds the
  volatility forecast, VaR and ES, position sizing by volatility and the trade plan's chances.
- Tests: hand vectors, a golden scalar model, no lookahead, the forecast against the realized variance (a score).

### E7 — Opening and closing auctions (S) — done 2026-12-01 (ADR 0077)
- From Alpaca: the daily opening and closing auction prices and sizes (the probe confirms the endpoint and its
  depth).
- A backtest fill "at the opening auction" as a choice next to the first bar's open (the default stays as it is, so no
  number changes); the closing auction's volume against the day's volume as a liquidity measure.
- Tests: hand vectors of a fill at the auction price; a day without an auction falls back to the bar's open.

### E8 — Trading halts and LULD (S) — done 2026-12-01 (ADR 0078)
- From Alpaca: halt and resume statuses and LULD bands from the stream (live; little or no history).
- Live: the chart and the watchlist show a halted symbol. Practice and the paper agent (P5) do not fill during a
  halt; backtests do so where a halt is recorded.
- Tests: a recorded halt stops fills until the resume.

### E9 — News (M) — done 2026-12-01 (ADR 0080)
- From Alpaca: headlines with their time and symbols (the probe checks how far back they go). Counts only: no
  sentiment score is made up.
- News marks on the chart; an event study (returns around a symbol's news days); a "news today" condition for the
  rule editor (e.g. no entry on a news day); a news-count indicator.
- Tests: the event study's windows on hand vectors, no lookahead (a headline counts from its own time).

### E10 — Order flow: buying against selling volume (M) — done 2026-12-01 (ADR 0072)
- From Alpaca: nothing new, the SIP trades and quotes A2a and A2b already download.
- Each trade classified as a buy or a sell against the quote at its time (a documented rule, e.g. Lee–Ready, in an
  ADR); buy and sell volume per bar and their imbalance as an indicator for the Day profile.
- Only for the symbols the user marks: trades and quotes are heavy (the disk estimate is shown first).
- Tests: classification hand vectors (at the bid, at the ask, at the midpoint), the bar sums equal the volume.

## Out of scope (for now)
- Adding any ticker from a Yahoo search inside the app (`config/universe.toml` stays the list).
- Fundamentals (market cap, P/E, earnings): Yahoo's fields change without notice and have no history.
- Intraday bars of Tel Aviv shares.
- **Implied volatility from options** (formerly E11: the option chain, implied volatility at a fixed horizon against
  our forecast, the skew): taken out of the plan by the user on 2026-12-01, as not needed for now. It can come back
  as a round of its own.
