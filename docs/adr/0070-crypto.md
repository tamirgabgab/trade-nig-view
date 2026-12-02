# ADR 0070 — Crypto: BTC, ETH and SOL on UTC days, from Yahoo and Alpaca's crypto data

- Status: Accepted (2026-12-02)

## Context
Round E5 of [SECTORS_PLAN.md](../SECTORS_PLAN.md) adds coins to a platform built around exchange sessions. The user's
answers (2026-12-01 and 2026-12-02, recorded in the plan) fix the scope: BTC, ETH and SOL against the dollar; a day
ends at midnight UTC; daily bars from Yahoo, intraday bars, quotes and the live price from Alpaca; one round with the
stream, the quotes and the measured spread. The crypto probe (`scripts/alpaca_crypto_probe.py`, 2026-12-02) measured
what Alpaca serves:
- bars from 2021-01-01, every minute of a UTC day, `1Hour` bars on the UTC clock;
- a minute's bar about half a minute after it ends, with no 15-minute rule;
- quotes from 2023-03-08, about six a second on BTC, and under one trade a minute;
- one stream, `/v1beta3/crypto/us`, that authenticates with the same keys as IEX and runs beside it.

## Decision
- **Universe:** a Crypto group after Forex: `BTC-USD`, `ETH-USD` and `SOL-USD`, with `type = "crypto"`, exchange
  `CCC` and timezone `UTC`. `SymbolInfo.always_open` marks a coin.
  - Its calendar is `always`: `trading_calendar.utc_days()` has the shape of `nyse_hours()`, every UTC day open at
    its midnight. `hours_of(info)` picks one or the other for every user of sessions: realized volatility, the
    measured spread, the 1s window and the spread profile.
- **Endpoints:** Alpaca's crypto data comes from `data.alpaca.markets` (`/v1beta3/crypto/us/{bars,quotes,trades}`) and
  `stream.data.alpaca.markets` (`/v1beta3/crypto/us`) only, through `httpx` and `websockets`. No SDK and no trading
  client are used; `test_alpaca_safety.py` is unchanged.
  - One `AlpacaProvider._series` reads a stock's SIP endpoint or a coin's. A coin's endpoint takes
    `symbols=BTC/USD` (`crypto_symbol`) and keys the answer by it.
  - `history_start` (2021 for a coin) and `delay_of` (60 s, against SIP's 15 minutes and one) carry the
    differences.
- **Bars:**
  - Daily bars are Yahoo's, volume in dollars.
  - Intraday bars are Alpaca's, volume in coins. `1h` is served as is, and a bar is kept when
    $t + \Delta \le now - 60\,s$.
  - The legend and the Data window name the unit (`Vol … USD`, `Vol … BTC`); nothing is converted.
  - A coin's forming bars are Alpaca's own 1m bars after the last stored one, regrouped on the UTC clock and
    fetched at most once a minute, with the live minutes laid over them. This plays the part Yahoo's tail plays for
    a stock.
- **Seconds** (1s to 30s) are built from the quotes' midpoints $m = (a + b) / 2$, which is how Alpaca prices its own
  crypto bars; the volume comes from the trades (`crypto_partials`). A second without a quote has no bar.
- **Live price:** a second `LiveFeed` runs on the crypto stream (`Venue` `CRYPTO`); a tick is the midpoint of the
  latest two-sided, uncrossed quote.
  - `LiveFeeds` puts the IEX and crypto feeds behind one face. A subscriber's symbols go to the feed of their kind.
    The sequence number is $s_{stocks} \cdot 2^{32} + s_{coins}$, and the status is the worst one of the feeds a
    page watches.
  - Every tick carries `day`, the session it is of: New York's date for a stock, the UTC date for a coin. The
    frontend (`liveTick`, `placeTick`) uses it instead of computing New York's date itself.
- **Spread profile:** a coin is marked every hour on the hour of its UTC day. It takes the 20 most recent UTC days and
  one day a quarter since 2021; the profile answer carries `utc`. A day before the quotes start is one call that
  finds no quote and is stored empty.
- **Backfill:** works like a stock's (1h and 5m after Start, 1m only for a marked symbol). The disk estimate counts
  1,440 bars a UTC day from 2021. A coin has no order flow, since its trades are too sparse to split.
- **Research and backtests:**
  - The Day profile is flat on the day's last bar, with no entry in its last 15 minutes.
  - The default commission is 0.25% a side.
  - Crypto is left out of the sector views; in a backtest by sector it is "No sector".
  - Realized volatility (E6) works on UTC days of 288 5m bars.
  - The day calendar draws up to 731 days when a run has weekend days.
- **Markets page:** the three coins' tiles come first, priced live at the midpoint against the previous UTC day's
  close. Crypto is not in the map, Movers or Breadth.
- **Off for coins:** extended hours, auctions (E7), halts (E8), news (E9) and order flow (E10).

## Consequences
- Stocks are untouched: 119 AAPL answers of the API are identical before and after the round. Only the Markets tiles
  and a new Default watchlist, which now has a Crypto section, differ.
- A user's saved Default watchlist is left alone (E0's rule); the Crypto section is added from the section menu.
- The coin feed has no snapshot poller, so a coin past the stream's 30-symbol cap gets no live price. This is fine
  for three coins; the crypto snapshots would have to be polled if the universe ever has more than 30.
- The E2E data has BTC only (800 calendar days and 10 days of 1h bars); ETH and SOL are checked on the user's machine.
