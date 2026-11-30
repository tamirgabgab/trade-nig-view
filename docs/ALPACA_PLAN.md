# Phase A — Market data from Alpaca (plan)

- Status: **done** (A4b approved 2026-11-30). A0 (ADR 0040) and A1 (ADR 0042) done 2026-11-28; A2a (ADR 0052) and A4a (ADR 0045) done
  2026-11-29; A2b (ADR 0055) done and approved 2026-11-30; A3 (ADR 0060) done and approved 2026-11-30. A4b built (ADR 0061: the measured spread in
  backtests, indicators over the provisional bars, corporate actions against Yahoo, the bars' source in a run's note).
- Rounds: A0 (gate) → A1 → A2 → A3 → A4. Sizes: A0 S, A1 M, A2 L, A3 L, A4 M.

## Goal
Deeper and finer US market data than Yahoo gives: minute bars for years instead of 30/60 days, bars down to the
second built from the trades themselves, the bid and the ask, and prices that arrive live. The data feeds the chart,
the indicators, Replay and Phase 4's backtester (the Day profile is the one that needs it, `PHASE4_PLAN.md`, "Data per
profile"). **Data only**: ChartLab never trades through Alpaca (see "Safety").

## What Alpaca gives over Yahoo
| | Yahoo (today, ADR 0017) | Alpaca |
|---|---|---|
| 1m bars | the last ~30 days (accumulated by the collector since D0) | since 2016 (*web*) |
| 5m / 15m / 30m | the last ~60 days | since 2016, any 1–59 minutes natively (*SDK*) |
| 1h | ~730 days | since 2016, 1–23 hours natively (*SDK*) |
| Seconds | none | no second bars (*SDK*: the smallest unit is the minute); built from the trades |
| Trades and quotes | none | every trade and every quote with its exchange and conditions (*SDK*: `/v2/stocks/trades`, `/v2/stocks/quotes`) |
| Live | polled every 60 s (ADR 0017) | a websocket stream of trades, quotes and bars (*SDK*) |
| Extended hours | not used (regular hours only) | included in the bars (*web*); overnight trading from the BOATS feed (*SDK*) |
| Corporate actions | from Yahoo's adjusted closes | an API with 13 action types (splits, dividends, spin-offs, mergers, name changes, ...) (*SDK*) |
| Coverage | indices, TASE, FX, futures, crypto, US stocks | US stocks and ETFs (plus crypto and US options, not in this phase); **no indices** (`^GSPC`: use SPY), **no TASE**, no FX, no futures |

Daily bars stay on Yahoo (decades of history; Alpaca's start in 2016 is too short). Alpaca is for the intraday bases
and below, for the symbols it covers; everything else keeps today's providers.

## The facts, and where each one comes from
The official documentation (`docs.alpaca.markets`) and the data hosts (`data.alpaca.markets`,
`stream.data.alpaca.markets`) are **not reachable from the cloud session** (DNS blocked, checked 2026-11-28). The
facts below come from two places, marked in the tables:
- *SDK*: read in the source of the official Python client `alpaca-py` 0.45.0 (downloaded from PyPI, 2026-11-28).
- *web*: search results quoting the docs, the community forum and third-party guides (October–November 2026). **Each
  of these is confirmed or corrected by the A0 probe** on the user's machine before anything is built on it.

| Fact | Source |
|---|---|
| Hosts: market data `https://data.alpaca.markets` (`/v2/stocks/...`, corporate actions `/v1/corporate-actions`), stream `wss://stream.data.alpaca.markets/v2/{iex,sip,delayed_sip}` (`/v1beta1/{boats,overnight}`); trading hosts are separate (`api.alpaca.markets`, `paper-api.alpaca.markets`) | SDK |
| Authentication: headers `APCA-API-KEY-ID` and `APCA-API-SECRET-KEY` | SDK |
| Feeds: `iex`, `sip`, `delayed_sip`, `otc`, `boats`, `overnight` | SDK |
| Bar timeframes: 1–59 Min, 1–23 Hour, 1 Day, 1 Week, 1/2/3/6/12 Month; no seconds | SDK |
| Adjustment: `raw`, `split`, `dividend`, `all` (the reference also lists `spin-off`; default `raw`) | SDK (*web* for spin-off) |
| Bar fields: open time, OHLC, volume, trade count, VWAP | SDK |
| Request fields: `start`, `end` (UTC), `limit`, `sort`, `currency`, `feed`, `asof`; pages by `page_token` | SDK |
| `limit` default 1,000, at most 10,000 per call, counted across all the symbols of a call | web |
| History from 2016 | web |
| Plans: **Basic** (free): real-time IEX only, 200 calls/min, 30 stream symbols; **Algo Trader Plus** ($99/month): real-time SIP, 10,000 calls/min, no symbol cap | web |
| Basic may read SIP history whose `end` is at least 15 minutes old (the docs, staff on the forum, a measured 403 inside the delay) | web |
| ~~A paper-only account is entitled to IEX data only~~ **Refuted by the probe (2026-11-28): a paper-only Basic account reads SIP history older than 15 minutes** | web, then probe |
| Anyone in the world can open a paper-only account with an email; a live account outside the US needs a tax id and documents; **Israel is not confirmed** either way | web |
| One stream connection per account (a second gets error 406); 405 = too many symbols, 407 = the client is too slow | web |
| A test stream (`v2/test`, fake symbols such as FAKEPACA, 24/7) | web |
| Minute bars are built from the trades by their SIP timestamp; condition codes decide which trades update OHLC (an extended-hours trade "T" does, "U" only the volume); a minute with no valid trade has no bar | web |

## Probe results (2026-11-28, the user's paper-only account on Basic)
`scripts/alpaca-probe.ps1`, run on Saturday 2026-11-28 19:32 UTC (market closed), AAPL 1-minute bars:

| Question | Result |
|---|---|
| IEX depth | first bar 2020-07-27 13:30 UTC: IEX history starts mid-2020, not 2016 |
| SIP depth | 200; the first bar at or after 2016-01-01 is 2016-01-01 00:00 UTC (an after-hours minute of 2015-12-31): SIP reaches at least 2016 |
| Same 30 minutes (2026-11-24 10:00-10:30 ET) | IEX 31 bars, volume 125,086; SIP 31 bars, volume 2,643,435: **IEX carries 4.7 % of the consolidated volume** |
| SIP ending 20 minutes ago | 200 (no bars: weekend): allowed |
| SIP ending now | 403 `subscription does not permit querying recent SIP data`: the 15-minute rule of Basic, as expected |
| IEX ending now | 200 (no bars: weekend) |
| Rate limit | 200 calls/min (Basic) |

**Outcome: the best free case.** The paper keys read **SIP history** (consolidated, since 2016) up to 15 minutes ago; only
the newest 15 minutes need another source (Yahoo's polled bars or the IEX stream, labelled provisional, as A1 and A3
already describe). IEX is not a usable history source here (4.7 % of the volume, history from 2020-07). So
`ALPACA_FEED=sip` for A1-A2, no paid plan is needed for history, and live keys are not needed. Still to confirm
during market hours: that lines 5 and 7 return bars (they did not today only because the market was closed).

## The decision that sets everything: which feed the account may use
**Resolved by the probe (above): the paper-only Basic account reads SIP history up to 15 minutes ago.** The
analysis below is the pre-probe reasoning, kept for the record.

- **SIP** is the consolidated tape: every US exchange and off-exchange trade, the same picture as Yahoo but to the
  trade. With SIP, Alpaca is both **deeper and more precise** than Yahoo.
- **IEX** is one exchange, a few percent of US volume (an estimate, not from the sources above). Its minute bars are other bars: sparse minutes, a fraction of
  the volume, highs and lows that miss the other venues. With IEX only, Alpaca is **deeper but less precise** than
  Yahoo, and second bars built from IEX trades would be thinner still.
- Which one the user gets depends on the account (the user's sign-up link was `signup/pending`):
  - a **paper-only account** (open to everyone): IEX only, by the terms (*web*);
  - a **live account approved, Basic plan** (free): SIP history older than 15 minutes, IEX live (*web*): **the
    consolidated data is always 15 minutes behind**;
  - **Algo Trader Plus** ($99/month): SIP history and SIP live (*web*). If the paid plan does not lift the paper-only
    restriction (one guide says it does not), an account that stays paper-only has **no way to SIP at all**.
- **What the user checks in the dashboard** (A0): is the account paper-only or approved for live trading, and which
  data plan does "Plans & Features" show?
- **The trade-off of the keys:** paper keys cannot move money, but may mean IEX only. Live keys may unlock SIP history,
  but they are keys of a real brokerage account that can place real orders: if they leak, someone else can trade. The
  plan's defense: ChartLab's code can only reach the two data hosts (enforced by a test) and the keys never leave
  `.env`; an unfunded live account also has no money to trade with. **The choice of key is the user's.**
- A0 measures what the keys can actually do (feeds, depth, limits) and the user decides; A1 to A3 are written below for
  both outcomes.

## Safety: a proposed amendment to CLAUDE.md §10 (needs the user's approval before A0)
Today §10 says "no broker APIs or credentials", and `PHASE4_PLAN.md` says "a paid data source (data only, never a
broker)". Alpaca is a broker that also sells market data, so this phase needs the rule amended. **Proposed text**
(added to §10 only once the user approves it, with an ADR at A0):

> Market data may come from a broker's **market-data API only** (Alpaca: `data.alpaca.markets` and
> `stream.data.alpaca.markets`). No trading, account or order endpoint is ever called, no trading client is imported
> (`alpaca.trading`, `alpaca.broker`), and a test fails if the code names any other Alpaca host. Paper-account keys are
> preferred; the keys live only in `.env` (`ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY`), never committed, logged,
> recorded in fixtures or sent to the frontend.

Not in this phase, and still forbidden: real orders, paper orders through Alpaca (Phase 5's agent stays inside
ChartLab), account or position reads.

## How it fits ChartLab
- **Provider contract** (`app/data/providers/base.py`): `AlpacaProvider` implements `DataProvider` like Tiingo
  (key in `.env` via `Settings`, an error that names the key when it is rejected). It serves the intraday bases `1m`,
  `5m`, `1h` (resampling to 2m … 4h stays as in ADR 0017, so every interval comes from one download per base), **regular
  hours only, split-adjusted OHLC** as the contract says (`adjustment=split`; dividends from the daily factors as today),
  and an explicit `feed` on every request (never the account's default).
- **Plain HTTP, no SDK:** the REST calls are a few GETs with two headers and a page token, made with the project's
  `httpx`; the official SDK also carries the trading and broker clients, which the safety rule keeps out. The stream in
  A3 needs a websocket client: the candidate libraries and the Windows Smart App Control check are A3's first task
  (the `websockets` package has a native module SAC may block, `pyproject.toml`).
- **Rate limits:** a token bucket at the plan's rate (200/min on Basic), exponential backoff with jitter on 429, the
  circuit breaker and the cache, as for Yahoo (§8). `OFFLINE=1` = fixtures only.
- **The cache must know the source and the feed.** `bars.db` keeps a `source` per bar, but ADR 0017's rule "an overlap
  within 1 % of the cached closes is a late-print correction: the fresh bars replace the cached ones" would splice
  Alpaca bars over the Yahoo-collected ones without a word, and on IEX the volumes differ many times over. A1 keeps
  **one source per symbol and base**: the source and feed are recorded with the coverage, a change of source is a new
  series (the old bars kept apart, not mixed), and the chart says which one it shows.
- **Depth in the UI:** the minutes menu and the line under the legend (ADR 0017) show Alpaca's depth ("1m since 2016,
  SIP") instead of "~30 days".
- **Not reachable from the cloud.** Every real call runs on the user's Windows machine: a probe script and a fixture
  recorder like `make-fixtures.ps1`, whose output is stripped of keys and account ids before it is committed. Tests
  never hit the network (§8) and use those recordings.

## Data sources by time (decided 2026-11-28, after the probe)
| Time range | Source | Quality |
|---|---|---|
| The newest 15 minutes | Yahoo's polled bars for the closed minutes; Alpaca's IEX stream (up to 30 symbols) moves the forming bar's price and the watchlist, Alpaca snapshots (`iex`) the rest of the watchlist (as built in A3, ADR 0060) | Prices close for liquid stocks, volume not real (IEX = 4.7 % of AAPL's volume in the probe). **Provisional:** labelled on the chart, never stored, replaced by SIP |
| From 15 minutes ago back to 2016 | Alpaca SIP: bars, trades, quotes | Consolidated, all US venues. **The stored series** that the indicators, Replay and the backtester see |
| Daily bars; indices, TASE, FX, futures | Yahoo, as today | Unchanged |

Rules that follow:
- **IEX is never a history source.** Trades seen on the IEX stream are not saved as the record; the seconds and
  minutes of the past are built from SIP once they are 15 minutes old.
- **One rate budget.** History pages, snapshots and the SIP catch-up share Basic's 200 calls/min in one token bucket,
  with history yielding to the live parts.
- **Rejected alternatives** (an outside suggestion, 2026-11-28):
  - Finnhub's free stream (50 symbols): another key and provider, personal-use terms, an unclear source of its
    trades, and a second source inside one chart.
  - Interactive Brokers' free Cboe One + IEX data: its API runs through TWS or the Gateway logged into a real
    trading account (against §10), and Cboe One + IEX is still not the consolidated tape.
  - A separate script that stores IEX trades in its own database with the official SDK: IEX as history, and the
    SDK carries the trading clients.

## Rounds

### A0 — The safety rule, settings, the full probe and the recordings (S) — the gate
**Done 2026-11-28 (ADR 0040).** Changed from the text below by the user's answers: no `ALPACA_FEED` (history is
always SIP), the stream checks moved to A3, and the recordings stay on the user's machine
(`scripts/record-alpaca.ps1` → `data/alpaca-recordings/`, gitignored; the public repository holds hand-made payloads).
- The ADR and the §10 amendment as approved; `ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY` (already in `.env.example`
  and filled by `scripts/alpaca-keys.ps1`) and `ALPACA_FEED` (default `sip`) in `Settings`; `alpaca` in
  `DATA_PROVIDERS`.
- `scripts/alpaca-probe.ps1` (the first version ran on 2026-11-28) grows: SPY beside AAPL; one call each to
  `/v2/stocks/trades` and `/v2/stocks/quotes` on `sip` (older than 15 minutes); the multi-symbol snapshot on `iex`
  and on `delayed_sip`; a few seconds of the streams `v2/test`, `v2/iex` and `v2/delayed_sip` (.NET
  `ClientWebSocket`, no new tool); the report without keys in `data/alpaca-probe.txt`.
- `scripts/make-alpaca-fixtures.ps1`: records 1m/5m/1h bars, a page with a `next_page_token`, trades, quotes, a
  snapshot, a 403, a 429 and stream messages into `backend/tests/fixtures/alpaca/`, headers removed. First a check:
  may recorded Alpaca data be committed (the repository's visibility, Alpaca's terms on redistribution)? If not, the
  tests use hand-made payloads of the same shape.
- Tests: the hosts test (no Alpaca host other than `data.alpaca.markets` and `stream.data.alpaca.markets` anywhere in
  the code, no `alpaca.trading` / `alpaca.broker` import), the key never in a log line, an error or a response, the
  settings.
- **Exit:** whether `delayed_sip` streams on Basic (it decides A3's catch-up), and the user's go for A1.

### A1 — Minute and hour bars from SIP, ten years back (M)
**Done 2026-11-28 (ADR 0042).** The probe's second run settled the open points: 1h is built from `30Min` (the `1Hour`
bars start on the clock hour), every request ends 16 minutes ago and keeps only bars that ended by then, and the
half day is cut at its early close. The user chose to drop the Yahoo-collected bars on the switch.
- `providers/alpaca.py`: bars for `1m`, `5m`, `1h` on `sip` by pages of 10,000 (ten years of one symbol's 1m bars:
  ~100 calls for the regular hours, two to three times that with the extended hours cut afterwards; one to a few
  minutes at 200/min), regular hours only (09:30–16:00 New York, half days included), `adjustment=split`;
  `INTRADAY_MAX_DAYS` becomes per provider (Alpaca: from 2016-01-01).
- Provider order for intraday: Alpaca for the US stocks and ETFs it covers, Yahoo for the rest and as the fallback
  when a whole Alpaca request fails (the chart then says so); daily stays Yahoo.
- **The newest 15 minutes:** every SIP request ends at now − 15 minutes, clamped before it is sent, so the 403 never
  happens. The chart draws the minutes after it from Yahoo's polled bars as a labelled provisional tail, never written
  into the Alpaca series, replaced as the SIP minutes become readable (A3, by the user's choice, keeps Yahoo's minutes and moves only the
  forming bar's price with IEX's trades, ADR 0060).
- **The cache keeps one source per symbol and base:** source and feed recorded with the coverage, a change of source
  is a new series (the Yahoo-collected bars kept apart), and ADR 0017's late-print rule never splices sources.
- History on demand (scrolling back fetches older pages) and `collect --backfill SINCE` for a chosen list; ~1 M rows a
  symbol for ten years of 1m bars (60–100 MB), so the backfill is per symbol.
- The depth in the UI: the minutes menu and the line under the legend say "1m since 2016, SIP".
- **Scoreboard against Yahoo** (the DUT angle): on the days both have, the close difference per bar (SIP: within a few
  basis points, asserted) and the volume ratio (reported); minutes missing on one side listed.
- Tests: the pages and their token, the regular-hours cut, the split adjustment, the clamp, 429 handling, the
  no-splice cache rule, the resampled intervals over Alpaca's bases (counts, totals, no lookahead), from recordings.

### A2 — Trades, quotes and bars to the second (L)
**Split 2026-11-28:** A2a, bars to the second (done, ADR 0052); A2b, quotes and the spread. **The user's choices for
A2b (2026-11-29):** the spread in a separate pane under the chart (the time-weighted spread of each bar, in cents and
bps), off by default and turned on by a button, so the first load stays as fast; A2b measures the spread and builds
its table by time of day, and **A4b** connects it to the backtester (A2b leaves `app/backtest` alone: Day's costs
change results, and Review 3 has open findings there); **measure first**, as in A2a: `record-alpaca.ps1` saves the
quotes of the three-minute windows whose trades are recorded (with the 1,000 quotes before each) and `app.data.quote_rules` reports what a quote row is (the NBBO or one
exchange's quote, the `bx != ax` share and a rebuilt NBBO), its conditions, crossed time, the trades within a cent of
the bid and ask, the spread by time of day and the download per half hour. The days, symbols, depth and intervals of
the line wait for those numbers.
**Stage 1 results (2026-11-29, windows of 2–3 minutes on 2026-11-24):** a row is the NBBO (72% of the rows name two
exchanges; a book rebuilt from them is crossed almost all the time); PASS (crossed 0.01% of the time, 96.91% of 58,745
price-setting trades within a cent of the quote). Time-weighted spread in cents (bps), open / mid / close: AAPL 13.66
(3.94) / 5.34 (1.52) / 1.74 (0.49); SPY 5.23 (0.73) / 3.10 (0.43) / 1.64 (0.23); BRK.B 124.08 (21.66) / 19.84 (3.44) /
14.09 (2.44); AAPL on 2016-01-05 1.09 (1.05). Quotes per minute: SPY 18–43 thousand, AAPL 2–17 thousand, BRK.B 100–1,400,
so a half hour of SPY is 54–129 pages (at least 17–41 s at 190 calls a minute). Quotes reach 2016. **The width is real**
(the rerun, 2026-11-29): the time-weighted median is next to the mean in every window, no zero sizes or rows out of
order, and the rows behind the mean are ordinary `R` quotes, so no row is filtered. In bps AAPL's midday is 1.05 in 2016
against 1.52 in 2026 (the price went from $104 to $351), so the table stores bps. What the price-setting trades paid,
the median of `2|p - mid|`, is below the quoted median (cents, open / mid / close: SPY 5/3, 3/2, 1/1; AAPL 13/5, 5/2,
2/1; BRK.B 105/32, 19/11, 12/5): most AAPL and BRK.B trades print between the bid and the ask. A per-trade median of
mixed prints from three-minute windows of one day, so it does not decide what A4b charges; the pane shows the quoted
spread. The official open prints within half a second of 09:30:00, before BRK.B's widest quotes (184–262 c,
09:30:08–09:30:41): the 09:30 slot is the market right after the auction (ADR 0055).
**Done (2026-11-30, ADR 0055).** The user's choices for stage 2: the pane on bars to the second only (on 1m and longer
the button is off and points to the Data quality tab); the table's days are the last 20 sessions and one a quarter
since 2016, 23 marks a full day (every 5 minutes in the first and last half hour, every 30 minutes between), a 10 s
sample at each (checked against the minute on the user's recordings and kept); symbols on demand, the first time
the pane is turned on (A4b: when backtested), kept forever; both the quoted and the paid spread stored. The pane loads five-minute
chunks of the visible span, newest first, and caches them in `bars.db` at the day's prices (split-adjusted on read).
- `/v2/stocks/trades` on `sip` → base `1s` bars built by ChartLab from the trades that update OHLC by the SIP condition
  rules (the table in the ADR); intervals `1s`, `5s`, `10s`, `15s`, `30s`. A busy symbol has several hundred thousand
  trades a day, so seconds are **on demand, by day, for a limited number of recent days**, cached by day.
- `/v2/stocks/quotes` on `sip`: the national best bid and ask per second, an optional spread line, and the spread
  statistics by time of day that Phase 4's Day costs need.
- The chart: seconds on the interval menu (Alpaca's symbols only), the time axis to the second, Replay at seconds.
- Golden model and properties: a scalar loop that builds the bars from the trades; 60 one-second bars aggregate to
  Alpaca's own 1m SIP bar on OHLC and volume within a stated tolerance; every second uses only its own trades.

### A3 — Live: the IEX stream, snapshots and the SIP catch-up (L)
- The backend holds the account's one stream connection on `iex`: up to 30 symbols (those open on charts first, then
  the top of the watchlist), passed to the browser over server-sent events (one way, no new frontend library);
  reconnect with backoff; 405/406/407 answered with a clear status line. The websocket library and its Windows Smart
  App Control check are the first task.
- **Snapshots** for the watchlist beyond the 30: one multi-symbol call every few seconds (`iex`), inside the shared
  rate budget; it replaces Yahoo's 60-second poll for the US stocks and ETFs.
- The chart's last bar moves with every trade (the chart engine's update, not a reload): a labelled provisional tail,
  never stored.
- **The SIP catch-up:** each minute that turns 15 minutes old is fetched from SIP (or taken from the `delayed_sip`
  stream if A0 shows it works on Basic) and replaces the provisional minute, so what is stored stays consolidated.
- Tests: recorded stream messages, a fake clock, the catch-up's replacement; `v2/test` for a manual check after hours.

**The user's choices (2026-11-30), one round:** the closed minutes of the newest 15 stay Yahoo's (their volume is
consolidated; IEX carries about 5% of it, which would break VWAP, OBV and Volume SMA in the tail) and IEX moves only
the forming bar's price; charts to the second stay 15 minutes behind, all SIP; the watchlist streams up to 30 symbols
(the open chart first, then the top of the list) and takes a snapshot every 5 s for the rest. A live spread is out of
scope: IEX's quotes are one venue's, not the NBBO. **Stage 1 (the gate):** `scripts/alpaca_stream_probe.py` on the
user's machine checks the websocket library under Smart App Control, the frames of a session, the 30-symbol cap, a
second connection, `delayed_sip` on Basic, the multi-symbol snapshot and IEX bars ending now, and records them.

**Done (2026-11-30, ADR 0060).** The probe passed on every line: the library loads, the cap is 30 (the 31st answers
405), a second connection to `iex` answers 406 and the first lives on, `delayed_sip` streams on Basic exactly 900 s
late (not used: the catch-up by REST already replaces the provisional minutes), and one snapshot call serves the
whole watchlist. The user's clock runs 4.5 s ahead, so a trade is placed by its own time. Built: the feed
(`app/data/live.py`), `GET /api/live` (server-sent events), the live minutes laid over Yahoo's tail in `/api/bars`,
the chart engine's last-bar update, the watchlist's live price and a Live badge.

### A4 — Corporate actions, data quality and Phase 4 (M)
**Split 2026-11-28.** A4a (done, ADR 0045): the data-quality tab and the extended hours, which need no new check of
Alpaca. A4b: corporate actions (a real response first) and Phase 4's inputs (A2b's spread).
- Corporate actions from `/v1/corporate-actions` checked against Yahoo's splits and dividends; a disagreement is a
  warning on the chart. **Done (ADR 0061):** the user's recording first; once a day when the chart opens; a list in the
  Data quality tab.
- A data-quality page per symbol: the A1/A2 scoreboards, gaps, minutes without trades, the source and feed of each
  series, the depth.
- Phase 4 inputs: the Day profile's history (years of 5m/15m bars), the default spread from A2's statistics, and the
  backtester's note of the feed it ran on. **Done (ADR 0061):** the measured spread by time of day in every run; the
  note names the bars' span and source; the history stays the user's to download (scroll back or `-Backfill`).
- Optional, by the user's choice: the extended hours as a chart setting, with session shading.

## Model and effort per round (the user's request, 2026-11-28)
Chosen at the start of a session (Claude Code's `/model`), not mid-round: a switch drops the conversation cache.

| Round | Recommended | Cheaper option | Why |
|---|---|---|---|
| A0 | Opus 5.5, high | Sonnet 5.5, high | Small, but the key-safety tests must be right |
| A1 | Opus 5.5, xhigh | Opus 5.5, high | Many data edge cases: pages, half days, the clamp, the no-splice cache |
| A2 | Fable 5.2, high | Opus 5.5, xhigh | The hardest correctness: SIP condition codes, a golden model to the second |
| A3 | Fable 5.2, high | Opus 5.5, xhigh | Asynchronous code: stream, reconnects, SSE, the catch-up's timing |
| A4 | Opus 5.5, high | Sonnet 5.5, high | Routine comparisons and a page |
| Questions, help, plans | Sonnet 5.5, medium | Sonnet 5.5, low | No code |

## Order and size
- **Recommended: before Phase 4** (A0 → A1 at least): the Day profile gets years of SIP minutes instead of a year of
  collecting. A2 and A3 can also come after B0–B2.
- Sizes: A0 S, A1 M, A2 L, A3 L, A4 M.

## Questions for the user
Answered by the probe and the dashboard (2026-11-28): the account is paper-only on Basic; paper keys; no paid plan
(SIP history is free); IEX is not a history source. Open:
1. **The amendment:** approve the data-only text for §10 as written above (or change it)? Blocks A0.
2. **Order:** Phase A before Phase 4 (recommended), only A0–A1 before it, or after it?
3. **Backfill (A1):** which symbols get ten years of minutes (the watchlist, a list, on demand only)?
4. **Seconds (A2):** which intervals, and how many recent days on demand?
5. **Extended hours (A4):** keep regular hours only, or add the setting?

## Sources (2026-11-28)
- Official client: `alpaca-py` 0.45.0 on PyPI (`alpaca/common/enums.py`, `alpaca/data/enums.py`,
  `alpaca/data/timeframe.py`, `alpaca/data/historical/*.py`, `alpaca/data/live/stock.py`).
- [About Market Data API](https://docs.alpaca.markets/us/docs/about-market-data-api),
  [Market Data FAQ](https://docs.alpaca.markets/us/docs/market-data-faq),
  [Historical API](https://docs.alpaca.markets/us/docs/historical-api),
  [Historical bars](https://docs.alpaca.markets/us/reference/stockbarsingle-1),
  [Paper Trading](https://docs.alpaca.markets/us/docs/paper-trading),
  [Is Alpaca available outside the US?](https://alpaca.markets/support/is-alpaca-available-outside-the-us)
  (quoted by search; not opened from the cloud).
- Forum: [IEX or SIP with a free account](https://forum.alpaca.markets/t/iex-or-sip-with-a-free-account/17141),
  [Paper account data query denied](https://forum.alpaca.markets/t/paper-account-data-query-denied/13822),
  [Multiple connections to the market data websocket](https://forum.alpaca.markets/t/multiple-connections-to-market-data-websocket/6291),
  [Premarket data in Python](https://forum.alpaca.markets/t/premarket-data-in-python/14012).
- Guides: [narwhalapi review](https://narwhalapi.com/compare/alpaca-review),
  [jorgai: free plan vs $99](https://jorgai.com/blog/alpaca-api-key-pricing),
  [quantvps: Python bot](https://www.quantvps.com/blog/alpaca-api-python-trading-bot),
  [hmmtrade: paper gotchas](https://hmmtrade.com/blog/alpaca-paper-gotchas),
  [a Basic key's measured 403](https://github.com/degenview/degenview/pull/634),
  [Alpaca's stream AsyncAPI](https://apis.io/asyncapis/alpaca/alpaca-asyncapi/),
  [Fetch historical data](https://alpaca.markets/learn/fetch-historical-data).
