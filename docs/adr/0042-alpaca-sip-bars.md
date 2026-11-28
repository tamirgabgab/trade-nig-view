# ADR 0042 — Minute and hour bars from Alpaca's SIP (A1)

- Status: Accepted (2026-11-28)

## Context
A0 (ADR 0040) showed that the user's free paper account reads the consolidated tape (SIP) back to 2016, up to 15
minutes ago. The second probe (`scripts/alpaca-probe.ps1`, 2026-11-28) measured how the bars look: a bar carries its
start time and `end` keeps the bars that start by it; responses include the extended hours (04:00-20:00 New York),
and the half day of 2026-11-27 has 174 after-hours bars past its 13:00 close; `1Hour` bars start on the clock hour
(13:00, 14:00 UTC), `30Min` bars on the half hour; pages hold 10,000 bars (about 12 trading days of 1m) linked by
`next_page_token`; `adjustment=split` divides prices and multiplies volume (NVDA 10:1: volume exactly ten times).
The user chose (2026-11-28): drop the Yahoo-collected intraday bars once Alpaca takes a symbol over; a recent window
on the first open and older chunks on scrolling back; the newest 15 minutes from Yahoo, drawn faded; a backfill
command for the symbols the user names.

## Decision
- **`AlpacaProvider`** (`app/data/providers/alpaca.py`): `1m` and `5m` as served, `1h` built from `30Min` in hour blocks
  from each session's open (`1Hour` would mix half an hour of pre-market into 09:00-10:00), the last block of a
  session half an hour long, as Yahoo's. Every request: `feed=sip`, `adjustment=split`, `limit=10000`, an explicit
  `start` and `end`; a 429 retries the page, not the download. US stocks and ETFs only (NYSE calendar); no daily bars
  (`supports()` is false: daily stays Yahoo).
- **The 15 minutes:** every request ends at now − 16 minutes, and only bars that ended by then are kept
  (`min(t + step, close) <= cut`): a forming bar is never stored and the 403 never happens.
- **Regular hours:** bars with `open <= t < close` of the NYSE session (`trading_calendar.nyse_hours`, from
  `exchange_calendars`, early closes included); the rest are dropped.
- **One source per series:** an intraday series is refreshed only by the provider that filled it (daily bars keep the
  Yahoo-then-Tiingo chain). When Alpaca is in `DATA_PROVIDERS` and serves a symbol whose series another provider
  filled, the series is downloaded from Alpaca and replaces the old one (`replace_all`), as the user chose; if Alpaca
  fails, the old series keeps refreshing from its own provider. An Alpaca series whose provider fails, or is no longer
  in `DATA_PROVIDERS`, is served from the cache as stale with the reason; its bars never come from Yahoo.
- **Depth:** the first download is 60 days of `1m`, a year of `5m` and `1h` since 2016-01-01. Scrolling back
  (`/bars?before=`) downloads older chunks (30 days of `1m`, 180 of `5m`, at most four per page) until the page is
  full or 2016 is reached; `has_more_before` stays true until then. `collect --backfill SINCE SYMBOL...`
  (`collect-intraday.ps1 -Backfill`) extends the named symbols' series ahead of time. An older chunk keeps the
  series' `fetched_at`, so it does not delay the refresh of the newest bars.
- **The provisional tail:** while the session runs and the Alpaca series ends before now, `get_bars` appends Yahoo's
  bars after its last bar (newest page only, not in replay), fetched at most once a minute per series and never
  stored. `/bars` returns `provisional_from` (the output bar holding the first Yahoo bar: a 15m bar can mix both);
  the chart draws those candles and their volume at 40 % opacity, with a note under the legend. Yahoo is used because
  it too is consolidated; IEX (A3) is not stored either.
- **Scoreboard** (`python -m app.data.scoreboard SYMBOL [1m|5m|1h]`): on the bars Alpaca and Yahoo share, the close
  difference in basis points (median, p99, max) and the volume ratio, and the bars only one side has.
- **Tests:** hand-made payloads in Alpaca's shape (pages, the cut, regular hours and the half day, 1h from halves, the
  errors, the keys never in an error or a log line even when the server echoes them), the service rules (the switch,
  no splice, stale without Alpaca, chunks, backfill, the tail), mutation-checked; and `test_alpaca_recordings.py` on
  the user's real recordings where they exist (390 and 210 minutes, 5m equals its minutes, 1Hour on the clock, NVDA's
  split, two pages, the 403).

## Consequences
- Alpaca is on only when the user adds `alpaca` before `yahoo` in `DATA_PROVIDERS` (`.env`); the first minute chart of
  a symbol then replaces its Yahoo-collected bars.
- Ten years of `1m` for one symbol is about 200 pages (a minute at 190 calls a minute) and 60-100 MB in `bars.db`.
- During the session the newest 15 minutes are Yahoo's and provisional until A3 adds live IEX data.
