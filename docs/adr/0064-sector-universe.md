# ADR 0064 — The sector universe: sectors and a line on each symbol, Tel Aviv in shekels, a Sectors watchlist (E0)

- Status: Accepted (2026-11-30)

## Context
Phase E (`docs/SECTORS_PLAN.md`) adds the eleven S&P sectors, their leading stocks and the leading Tel Aviv shares.
The user asked for one line on each symbol shown: what it is, its name, its sector. The user chose (2026-11-30): the
line in English; Tel Aviv prices in shekels; a "Sectors" watchlist created by itself once; the symbols as proposed.

## Decision
- **Three fields on `SymbolInfo`**, all optional: `sector` (one of the 11 GICS sectors, a `Literal`), `industry`
  (free text) and `about` (one line). A stock has a sector and an industry; an ETF, an index, a future or a currency
  has only `about`. They come from `config/universe.toml`; nothing is fetched (fundamentals stay out, the plan).
- **69 new symbols** (97 in all, after the check dropped `^XNDX`): the sector ETFs XLK…XLRE, five leading stocks per sector (the plan's table; the
  ones already there got their sector), the TA-35 index `TA35.TA` and twelve TA-35 shares. A sector's group is its
  name; the Tel Aviv symbols are the group "Tel Aviv 35" (exchange TASE, `Asia/Jerusalem`;
  daily bars are the point, intraday only Yahoo's short window, as for TA125).
- **The line** is `industry · sector: about` (`symbolLine`, `frontend/src/api/market.ts`): under the legend's OHLC,
  in the watchlist row's tooltip and in the search; a search word matches the sector or the industry last ("bank"
  finds the banks).
- **Tel Aviv shares in shekels.** Yahoo quotes a `.TA` share in agorot; the Yahoo provider divides its prices by 100
  (volume unchanged) and its dividends, so the chart, the indicators and the backtests see shekels. A `.TA` index
  stays in points (an ad-hoc Planner ticker starting with `^` is an index). The
  cache heals by itself: the overlap check sees a 100× jump and downloads the daily bars again (ADR 0005) or
  rescales the intraday ones (ADR 0017).
- **The Sectors watchlist** is built from the universe (one section per sector, its ETF first, then "Tel Aviv 35")
  and saved once at start-up. A `seeds` document in `app.db` remembers it, so a user who deletes or edits it keeps
  their choice; when nothing is saved yet, the default watchlist is saved first so it does not disappear. The
  default watchlist leaves the sector and Tel Aviv groups to it, so the two do not repeat each other.
- **Quotes of what is shown.** The watchlist, the symbol card and the tape ask for the quotes of the charted
  symbol and the shown watchlist (`useShownQuotes`), not of the whole universe: a symbol's first quote downloads
  its history. `/api/quotes` takes a full watchlist (200) and the chart's symbol. This only moves the cost: the
  first opening of Sectors still downloads about 80 histories in one call (about 40 s at Yahoo's 2 requests a
  second, once); E1's backfill queue is the cure.
- **A check on the user's machine**, `scripts/check_universe.py`: every symbol's first and last daily bar on Yahoo,
  the last close, and whether Alpaca serves its 1h bars; a symbol that fails is dropped before the round closes.
  The user's run (2026-11-30): every new symbol is there and Alpaca serves every US stock and ETF. Two findings:
  `^XNDX` (in the universe since H0) has one daily bar on Yahoo, so it is dropped and the script now fails a
  series shorter than a year; and Yahoo's Tel Aviv row of today has a NaN close until it settles, so the Yahoo
  provider leaves out a row without an open, high, low or close (a NaN bar turns every indicator after it NaN).

## Consequences
- The daily collector (`collect-intraday`) refreshes every saved watchlist's symbols, now Sectors' too: about 80
  more symbols' 1m, 5m and 1h windows a weekday, until E1 decides what is collected.
- The live snapshot every 5 s is one batched call for up to 100 symbols; the IEX stream stays at its 30.
- The planner already converted agorot (`app/planner/data.py`); it now reads shekels as they come.
- A wrong `about` or sector is a line in `universe.toml`, checked by `test_universe.py` (every stock has a sector,
  every sector its ETF, every symbol a line).
