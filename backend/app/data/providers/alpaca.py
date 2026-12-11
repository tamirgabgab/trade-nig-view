"""Alpaca's market data: intraday bars from the consolidated tape (SIP). Data only.

CLAUDE.md section 10 and ADR 0040: only ``https://data.alpaca.markets``, plain HTTP with the keys in
two headers (the official SDK ships trading clients and is not used). ADR 0042 is this provider.

Every request asks ``feed=sip`` (all US venues; IEX, one venue, is never stored) and
``adjustment=split``: prices divided and volume multiplied by the later split factors, the ChartLab
convention. ``adj_close == close``: dividends come later from the daily factors.

What ``scripts/alpaca-probe.ps1`` measured (2026-11-28), and what follows from it:

* A bar carries its start time :math:`t`, and ``end`` keeps the bars that *start* by it.
* The free plan refuses SIP data of the last 15 minutes (HTTP 403). Every request ends at the cut
  :math:`t_{cut} = now - 16\\,min` and only bars that ended by it are kept,
  :math:`\\min(t + \\Delta, close) \\le t_{cut}`, so a still-forming bar is never returned.
* Responses include the extended hours (04:00-20:00 New York). Only the regular session is kept,
  :math:`open \\le t < close` by the NYSE calendar, whose half days close at 13:00.
* ``1Hour`` bars start on the clock hour (09:00-10:00 holds half an hour of pre-market), so ``1h``
  is built from ``30Min`` bars in hour blocks counted from the session's open,
  :math:`k = \\lfloor (t - open) / 3600 \\rfloor`; the session's last block may be half an hour
  long (15:30-16:00), as Yahoo's.
* Pages hold at most 10,000 bars and are linked by ``next_page_token``; a 429 retries that page.

Quotes (A2b, ADR 0055) are the NBBO; they share the token bucket with everything else, so the
calls of the background spread table wait while the chart loads anything (``_foreground``).

Crypto (E5, ADR 0070) has its own endpoints, ``/v1beta3/crypto/us/{bars,quotes,trades}``, with the
symbol in ``symbols=`` (only ``BTC/USD`` is accepted) and the answer keyed by it; no feed, no
adjustment. What ``scripts/alpaca_crypto_probe.py`` measured (2026-12-02): bars from 2021-01-01,
every minute of a UTC day (a minute without a trade has a bar priced by the quotes' midpoints),
``1Hour`` bars on the UTC clock, no 15-minute rule (a minute's bar is served about half a minute
after it ends), quotes from 2023-03-08 and under one trade a minute. So a crypto bar is kept when
:math:`t + \\Delta \\le now - 60\\,s`, ``1h`` comes as served, and a crypto second is built from the
quotes' midpoints (``crypto_partials``), its volume from the trades.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable, Generator, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, timedelta
from itertools import repeat
from typing import Any, cast
from urllib.parse import quote

import httpx2
import numpy as np

from app.data.auctions import VENUES, DayAuction, parse_day
from app.data.news import Headline, parse
from app.data.order_flow import Carry, FlowSums, flow_sums
from app.data.providers.alpaca_stream import crypto_symbol
from app.data.providers.base import ProviderError, RateLimitedError, parses
from app.data.quotes import Quotes, SpreadSample, SpreadSums, paid, spread_sums
from app.data.ratelimit import TokenBucket, retry_with_backoff
from app.data.resample import aggregate
from app.data.seconds import NS, Partial, Trades, flags, merge, partial
from app.data.sessions import local_wall_seconds
from app.data.trading_calendar import calendar_for, nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval, date_to_ts
from app.models.symbols import SymbolInfo

BASE_URL = "https://data.alpaca.markets"
HISTORY_START = date(2016, 1, 1)
"""Oldest SIP bars ChartLab asks for (Alpaca's history starts in 2016)."""
SIP_DELAY_S = 16 * 60
"""The free plan's 15 minutes, plus a minute against clock skew."""
PAGE_LIMIT = 10_000
HALT_PAGE = 100
"""Trades asked around a halt: enough to pass a burst of odd lots to a price-setting trade."""
NEWS_PAGE = 50
"""Headlines a page of ``/v1beta1/news`` (its largest, to be confirmed by the news probe)."""
SLICE_S = 5 * 60
"""Trades are asked in slices of this many seconds, each paged on its own, ``PARALLEL`` at once:
a busy symbol's half hour is several pages, and the token bucket (the free plan's 200 calls a
minute) lets a burst of ten through."""
PARALLEL = 4
QUOTE_SLICE_S = 60
"""Quotes are asked in slices of this many seconds, ``PARALLEL`` at once (a minute of SPY at the
open is four or five pages)."""
EXTENDED_OPEN_S, EXTENDED_CLOSE_S = 4 * 3600, 20 * 3600
"""The extended hours, New York wall clock: 04:00 to 20:00."""
TIMEFRAMES: dict[Interval, tuple[str, int]] = {
    Interval.MIN1: ("1Min", 60),
    Interval.MIN5: ("5Min", 300),
    Interval.H1: ("30Min", 1800),  # 1Hour bars start on the clock hour: 1h is built from 30Min
}
CRYPTO_PATH = "/v1beta3/crypto/us"
CRYPTO_HISTORY_START = date(2021, 1, 1)
"""Alpaca's first crypto bars (the probe): nothing before it is asked (its pages are empty), so a
coin's series is complete at ``HISTORY_START`` like a stock's, with its first bar here."""
CRYPTO_DELAY_S = 60
"""A crypto bar is served about half a minute after it ends (the probe); a minute's margin."""
CRYPTO_TIMEFRAMES: dict[Interval, tuple[str, int]] = {
    Interval.MIN1: ("1Min", 60),
    Interval.MIN5: ("5Min", 300),
    Interval.H1: ("1Hour", 3600),  # crypto's hours start on the UTC hour, as its days
}
FIRST_DAYS: dict[Interval, int | None] = {Interval.MIN1: 60, Interval.MIN5: 365, Interval.H1: None}
"""Days downloaded on a series' first request (None: everything since HISTORY_START). Older
bars load on demand, chunk by chunk (``app.data.bar_service``)."""
HTTP_TOO_MANY_REQUESTS = 429
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403


def first_start(base: Interval, today: date) -> date:
    """Oldest session date of a series' first download."""
    days = FIRST_DAYS[base]
    return HISTORY_START if days is None else max(HISTORY_START, today - timedelta(days=days))


@parses("Alpaca")
def frame_from_bars(rows: list[dict[str, Any]]) -> BarFrame:
    """Alpaca bar objects (``t, o, h, l, c, v``) as a frame, times in UTC epoch seconds."""
    if not rows:
        return BarFrame.empty()
    # "2026-11-24T14:30:00Z": seconds precision; numpy parses it without the zone letter.
    stamps = np.array([str(row["t"])[:19] for row in rows], dtype="datetime64[s]")

    def column(name: str) -> np.ndarray[Any, np.dtype[np.float64]]:
        return np.array([float(row[name]) for row in rows], dtype=np.float64)

    close = column("c")
    return BarFrame(
        time=stamps.astype(np.int64),
        open=column("o"),
        high=column("h"),
        low=column("l"),
        close=close,
        adj_close=close.copy(),
        volume=column("v"),
    )


def regular_hours(frame: BarFrame, step: int, cut: float) -> tuple[BarFrame, IntArray]:
    """The bars inside a NYSE regular session that ended by ``cut``, with each bar's session open.

    A bar at :math:`t` of length :math:`\\Delta` is kept when :math:`open \\le t < close` and
    :math:`\\min(t + \\Delta, close) \\le cut`.
    """
    days, opens, closes = nyse_hours()
    i = np.searchsorted(days, frame.time // SECONDS_PER_DAY)
    i = np.minimum(i, len(days) - 1)
    known = days[i] == frame.time // SECONDS_PER_DAY  # bar times are on their UTC session date
    o, c = opens[i], closes[i]
    keep = known & (frame.time >= o) & (frame.time < c) & (np.minimum(frame.time + step, c) <= cut)
    return frame.take(keep), o[keep]


def extended_hours(frame: BarFrame, step: int, cut: float) -> BarFrame:
    """The bars of NYSE session days by their New York date (the pre-market from 04:00 and the
    after-hours to 20:00 included) that ended by ``cut``; the night between sessions and
    holidays are dropped."""
    days = nyse_hours()[0]
    wall = local_wall_seconds(frame.time, "America/New_York")
    local, clock = wall // SECONDS_PER_DAY, wall % SECONDS_PER_DAY
    i = np.minimum(np.searchsorted(days, local), len(days) - 1)
    in_hours = (clock >= EXTENDED_OPEN_S) & (clock < EXTENDED_CLOSE_S)
    return frame.take((days[i] == local) & in_hours & (frame.time + step <= cut))


def hours_from_halves(frame: BarFrame, opens: IntArray, cut: float) -> BarFrame:
    """1h bars from regular-session 30-minute bars, in hour blocks from each session's open.

    A block's time is :math:`open + 3600 k`; a block that has not ended by ``cut`` is dropped
    (its second half is still inside the 15 minutes).
    """
    if len(frame) == 0:
        return frame
    start = opens + (frame.time - opens) // 3600 * 3600
    merged = aggregate(frame, start)  # frame is sorted, so each block is one run of `start`
    times = np.unique(start)
    days, _, closes = nyse_hours()
    close = closes[np.searchsorted(days, times // SECONDS_PER_DAY)]
    hours = BarFrame(
        times, merged.open, merged.high, merged.low, merged.close, merged.adj_close, merged.volume
    )
    return hours.take(np.minimum(times + 3600, close) <= cut)


class AlpacaProvider:
    """SIP bars for US stocks and ETFs: ``1m`` and ``5m`` as served, ``1h`` from ``30Min``.

    Daily bars stay with Yahoo (decades of history; Alpaca starts in 2016).
    """

    id = "alpaca"

    def __init__(
        self,
        key_id: str,
        secret_key: str,
        *,
        client: httpx2.Client | None = None,
        bucket: TokenBucket | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not key_id or not secret_key:
            raise ValueError("AlpacaProvider needs ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY")
        self._secrets = (key_id, secret_key)
        self._client = client or httpx2.Client(base_url=BASE_URL, timeout=30.0)
        self._headers = {
            "APCA-API-KEY-ID": key_id,
            "APCA-API-SECRET-KEY": secret_key,
            "Accept": "application/json",
        }
        # The free plan allows 200 calls a minute; stay just under it.
        self._bucket = bucket or TokenBucket(rate=190 / 60, capacity=10)
        self._clock = clock
        self._sleep = sleep
        # Split factor per (symbol, session day) for trades, which come unadjusted. A split
        # announced later changes them: restart to re-read (A4 watches corporate actions).
        self._factors: dict[tuple[str, int], float] = {}
        self._gate = threading.Condition()
        self._loading = 0  # chart loads running: background calls wait for none
        self._thread = threading.local()  # .background: this thread is the backfill queue (E1)

    def supports(self, symbol: SymbolInfo) -> bool:
        return False  # no daily bars from Alpaca

    def fetch_daily(self, symbol: SymbolInfo, start: date, end: date) -> BarFrame:
        raise ProviderError("ChartLab takes daily bars from Yahoo, not Alpaca")

    def fetch_daily_adjusted(self, symbol: SymbolInfo, start: date, end: date) -> BarFrame:
        """Daily bars adjusted for splits and dividends (``adjustment=all``) of a US stock or ETF
        from 2016, for the research universe only (QB4, ADR 0148): a past member of the S&P 500
        that Yahoo no longer lists. ``close`` is ``adj_close`` (there is no raw close); the bars
        end the day before ``end``, so none is still forming."""
        first = date_to_ts(max(start, history_start(symbol)))
        last = date_to_ts(end) - 1
        if last < first:
            return BarFrame.empty()
        params = {
            "timeframe": "1Day",
            "start": _rfc3339(first),
            "end": _rfc3339(last),
            "limit": str(PAGE_LIMIT),
            "adjustment": "all",
        }
        pages = self._series(symbol, "bars", params, background=True)  # the backfill queue's
        frame = frame_from_bars([row for page in pages for row in page])
        # A daily bar starts at midnight New York (04:00 or 05:00 UTC): its UTC date is its day.
        days = frame.time // SECONDS_PER_DAY * SECONDS_PER_DAY
        return BarFrame(
            days, frame.open, frame.high, frame.low, frame.close, frame.adj_close, frame.volume
        )

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return (base in TIMEFRAMES or base is Interval.SEC1) and (
            serves(symbol) or symbol.always_open
        )

    def fetch_extended(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame:
        """``1m`` or ``5m`` bars with the extended hours: every bar of a session's New York day
        (04:00-20:00) that ended by the cut (ADR 0045)."""
        if base not in {Interval.MIN1, Interval.MIN5}:
            raise ProviderError(f"Extended hours come as 1m and 5m bars, not {base}")
        return self.fetch_intraday(symbol, base, start, end, extended=True)

    def fetch_intraday(
        self,
        symbol: SymbolInfo,
        base: Interval,
        start: date,
        end: date,
        *,
        extended: bool = False,
    ) -> BarFrame:
        if base is Interval.SEC1:
            return self.fetch_seconds(
                symbol, date_to_ts(start), date_to_ts(end) + SECONDS_PER_DAY - 1
            )
        if self._in_background():
            return self._fetch_bars(symbol, base, start, end, extended=extended)
        with self._foreground():
            return self._fetch_bars(symbol, base, start, end, extended=extended)

    def _fetch_bars(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date, *, extended: bool
    ) -> BarFrame:
        crypto = symbol.always_open
        timeframe, step = (CRYPTO_TIMEFRAMES if crypto else TIMEFRAMES)[base]
        cut = self._clock() - delay_of(symbol)
        first = date_to_ts(max(start, history_start(symbol)))
        last = min(date_to_ts(end) + SECONDS_PER_DAY - 1, int(cut))
        if last < first:
            return BarFrame.empty()
        params = {
            "timeframe": timeframe,
            "start": _rfc3339(first),
            "end": _rfc3339(last),
            "limit": str(PAGE_LIMIT),
        }
        if not crypto:
            params["adjustment"] = "split"
        rows = [row for page in self._series(symbol, "bars", params) for row in page]
        if crypto:  # every bar of the UTC day, none still forming
            frame = frame_from_bars(rows)
            return frame.take(frame.time + step <= cut)
        if extended:
            return extended_hours(frame_from_bars(rows), step, cut)
        frame, opens = regular_hours(frame_from_bars(rows), step, cut)
        return hours_from_halves(frame, opens, cut) if base is Interval.H1 else frame

    def fetch_seconds(self, symbol: SymbolInfo, start: int, end: int) -> BarFrame:
        """1s bars built from the SIP trades of ``start..end`` (UTC epoch seconds, inclusive):
        regular sessions only, seconds that ended by the cut, split-adjusted.

        The range is asked in slices of ``SLICE_S`` seconds, ``PARALLEL`` at once; each page is
        reduced to bars as it comes (``app.data.seconds``), so the trades are never held at once,
        and the slices merge in time order.
        """
        cut = self._clock() - delay_of(symbol)
        first = max(start, date_to_ts(history_start(symbol)))
        last = min(end, int(cut) - 1)  # the last whole second before the cut
        if last < first:
            return BarFrame.empty()
        crypto = symbol.always_open
        size = QUOTE_SLICE_S if crypto else SLICE_S
        starts = range(first, last + 1, size)
        ends = [min(s + size - 1, last) for s in starts]
        reduce = self._crypto_partials if crypto else self._slice_partials
        with self._foreground(), ThreadPoolExecutor(min(PARALLEL, len(starts))) as pool:
            slices = list(pool.map(reduce, repeat(symbol), starts, ends))
            frame = merge([p for parts in slices for p in parts], 1)
            if crypto:
                return frame
            frame, _ = regular_hours(frame, 1, cut)
            return self._split_adjusted(symbol, frame)

    def fetch_spread(self, symbol: SymbolInfo, start: int, end: int) -> SpreadSums:
        """The spread sums (``app.data.quotes``) of every second of ``start..end`` (UTC epoch
        seconds, inclusive, inside one regular session) that ended by the cut, at the prices of
        the day (``day_factors`` brings :math:`Q` to the chart's prices).

        One call takes the quote in force before ``start``; the range follows in slices of
        ``QUOTE_SLICE_S`` seconds, ``PARALLEL`` at once, joined in time order and integrated as one
        run, so each slice starts from the last quote of the one before.
        """
        last = min(end, int(self._clock() - delay_of(symbol)) - 1)
        if last < start:
            return SpreadSums.empty()
        starts = range(start, last + 1, QUOTE_SLICE_S)
        ends = [min(s + QUOTE_SLICE_S - 1, last) for s in starts]
        with self._foreground(), ThreadPoolExecutor(min(PARALLEL, len(starts))) as pool:
            before = pool.submit(self.quote_before, symbol, start)
            parts = list(pool.map(self.quotes, repeat(symbol), starts, ends))
            run = Quotes.concat([before.result(), *parts])
        return spread_sums(run, start * NS, (last + 1) * NS)

    def quotes(
        self, symbol: SymbolInfo, first: int, last: int, *, background: bool = False
    ) -> Quotes:
        """Every quote of ``first..last`` (whole seconds, inclusive)."""
        params = {"start": _rfc3339(first), "end": _last_ns(last), "limit": str(PAGE_LIMIT)}
        pages = self._series(symbol, "quotes", params, background=background)
        return Quotes.concat([Quotes.from_rows(page) for page in pages])

    def quote_before(self, symbol: SymbolInfo, at: int, *, background: bool = False) -> Quotes:
        """The quote in force at ``at`` (UTC epoch seconds): the last one before it since its UTC
        day began (the pre-market included), or the day before (crypto, quoted across midnight);
        none on a symbol not quoted since."""
        since = (
            at - SECONDS_PER_DAY if symbol.always_open else at // SECONDS_PER_DAY * SECONDS_PER_DAY
        )
        params = {"start": _rfc3339(since), "end": _last_ns(at - 1), "limit": "1", "sort": "desc"}
        rows = next(self._series(symbol, "quotes", params, background=background, one=True))
        return Quotes.from_rows(rows)

    def trades(
        self, symbol: SymbolInfo, first: int, last: int, *, background: bool = False
    ) -> Trades:
        """Every trade of ``first..last`` (whole seconds, inclusive)."""
        params = {"start": _rfc3339(first), "end": _last_ns(last), "limit": str(PAGE_LIMIT)}
        pages = self._series(symbol, "trades", params, background=background)
        return Trades.from_rows([row for page in pages for row in page])

    def trade_pages(self, symbol: SymbolInfo, first: int, last: int) -> Iterator[Trades]:
        """``first..last``'s trades (whole seconds, inclusive), a page at a time as the caller
        reads them, in the background: a reconciliation's scan stops where it has its answer
        (AG3)."""
        params = {"start": _rfc3339(first), "end": _last_ns(last), "limit": str(PAGE_LIMIT)}
        for page in self._series(symbol, "trades", params, background=True):
            yield Trades.from_rows(page)

    def halt_prices(self, symbol: SymbolInfo, start: float, end: float) -> tuple[float, float]:
        """The last price-setting trade before a halt begun at ``start`` (since its UTC day
        began) and the first after it ended at ``end`` (to its UTC day's end), ``NaN`` where none:
        two background calls of a page each (E8). At the day's shares. The whole seconds around
        the halt add no trade: none prints during one."""

        def first(params: dict[str, str]) -> float:
            params |= {"limit": str(HALT_PAGE), "feed": "sip"}
            payload = self._one(_path(symbol, "trades"), params, background=True)
            trades = Trades.from_rows(payload.get("trades") or [])
            sets_price, _ = flags(trades)
            return float(trades.price[sets_price][0]) if sets_price.any() else math.nan

        a, b = int(start), int(end)
        day = b // SECONDS_PER_DAY * SECONDS_PER_DAY
        return (
            first(
                {
                    "start": _rfc3339(a // SECONDS_PER_DAY * SECONDS_PER_DAY),
                    "end": _last_ns(a),
                    "sort": "desc",
                }
            ),
            first({"start": _rfc3339(b), "end": _last_ns(day + SECONDS_PER_DAY - 1)}),
        )

    def spread_sample(self, symbol: SymbolInfo, at: int, span: int) -> SpreadSample:
        """The spread of ``at..at + span - 1`` (whole seconds) at the day's prices, for the
        time-of-day table: three background calls (the quote in force, the quotes, the trades),
        each waiting while the chart loads."""
        last = at + span - 1
        quotes = Quotes.concat(
            [
                self.quote_before(symbol, at, background=True),
                self.quotes(symbol, at, last, background=True),
            ]
        )
        trades = self.trades(symbol, at, last, background=True)
        sets_price, _ = flags(trades)
        off, share = paid(quotes, trades.time_ns[sets_price], trades.price[sets_price])
        sums = spread_sums(quotes, at * NS, (last + 1) * NS)
        return SpreadSample(sums, off, share, len(quotes))

    def fetch_flow(
        self, symbol: SymbolInfo, start: int, end: int, carry: Carry
    ) -> tuple[FlowSums, Carry]:
        """The buy, sell and unclassified volume (``app.data.order_flow``) of every minute of
        ``start..end`` (whole seconds inside one regular session, ended before the cut), and the
        tick test's state after them, from ``carry`` at ``start``. In shares of their day
        (``day_factors`` brings them to the bars' volume). Background calls (the quote in force,
        the quotes, the trades): each waits while a chart loads."""
        quotes = Quotes.concat(
            [
                self.quote_before(symbol, start, background=True),
                self.quotes(symbol, start, end, background=True),
            ]
        )
        return flow_sums(self.trades(symbol, start, end, background=True), quotes, carry)

    def latest_trades(self, symbols: Sequence[str]) -> dict[str, dict[str, Any]]:
        """Each of ``symbols``' (Alpaca's spelling) latest trade on IEX, in one call: the
        multi-symbol snapshot. Live prices for the watchlist beyond the stream's cap (A3)."""
        if not symbols:
            return {}
        payload = self._one("/v2/stocks/snapshots", {"symbols": ",".join(symbols), "feed": "iex"})
        # Keyed by symbol at the top level; some API versions wrap that in "snapshots".
        found: Any = payload.get("snapshots", payload)
        if not isinstance(found, dict):
            raise ProviderError("Unexpected Alpaca snapshot (not an object per symbol)")
        return {
            str(s): row["latestTrade"]
            for s, row in cast("dict[str, Any]", found).items()
            if isinstance(row, dict) and isinstance(row.get("latestTrade"), dict)  # pyright: ignore[reportUnknownMemberType]
        }

    def corporate_actions(
        self, symbol: SymbolInfo, start: date, end: date
    ) -> dict[str, list[dict[str, Any]]]:
        """Alpaca's ``corporate_actions`` object for ``symbol`` (every type, every page joined),
        ``start`` and ``end`` inclusive (without them Alpaca answers today only)."""
        params = {
            "symbols": symbol.symbol.replace("-", "."),
            "start": start.isoformat(),
            "end": end.isoformat(),
            "limit": "1000",
        }
        found: dict[str, list[dict[str, Any]]] = {}
        for page in self._pages("/v1/corporate-actions", params):
            actions: Any = page.get("corporate_actions") or {}
            if not isinstance(actions, dict):
                raise ProviderError("Unexpected Alpaca corporate actions (not an object by type)")
            for kind, rows in cast("dict[str, Any]", actions).items():
                if isinstance(rows, list):
                    found.setdefault(kind, []).extend(
                        cast("dict[str, Any]", r)
                        for r in cast("list[Any]", rows)
                        if isinstance(r, dict)
                    )
        return found

    def auctions(self, symbol: SymbolInfo, start: date, end: date) -> list[DayAuction]:
        """The official opening and closing auctions (``app.data.auctions``) of ``symbol``'s
        sessions ``start..end`` (inclusive), at the prices of their own day; a day without any
        is missing. Background calls: each page waits while a chart loads."""
        venue = VENUES.get(symbol.exchange)
        if venue is None:
            raise ProviderError(f"The listing exchange of {symbol.symbol} has no auctions here")
        name = symbol.symbol.replace("-", ".")
        params = {
            "symbols": name,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "limit": str(PAGE_LIMIT),
            "feed": "sip",
        }
        days: list[DayAuction] = []
        for page in self._pages("/v2/stocks/auctions", params, background=True):
            found: Any = page.get("auctions") or {}
            rows: object = (  # a symbol without any auction in the span is not listed
                cast("dict[str, Any]", found).get(name, []) if isinstance(found, dict) else found
            )
            if not isinstance(rows, list):
                raise ProviderError("Unexpected Alpaca auctions (not a list of days)")
            days += [parse_day(r, venue) for r in cast("list[dict[str, Any]]", rows)]
        return days

    def news(self, symbols: Sequence[SymbolInfo], first: int, last: int) -> list[Headline]:
        """The headlines (``app.data.news``) naming any of ``symbols``, created ``first..last``
        (UTC epoch seconds, inclusive). Background calls: each page waits while a chart loads."""
        params = {
            "symbols": ",".join(s.symbol.replace("-", ".") for s in symbols),
            "start": _rfc3339(first),
            "end": _rfc3339(last),
            "limit": str(NEWS_PAGE),
            "sort": "asc",
        }
        found: list[Headline] = []
        for page in self._pages("/v1beta1/news", params, background=True):
            items: object = page.get("news") or []
            if not isinstance(items, list):
                raise ProviderError("Unexpected Alpaca news (not a list of headlines)")
            found += [parse(n) for n in cast("list[dict[str, Any]]", items)]
        return found

    @contextmanager
    def background(self) -> Generator[None]:
        """The backfill queue's download (E1): it waits here until no chart loads, and the bars
        this thread then asks for inside the block do not count as a chart's load. The wait is
        once, before the block: BarService holds a series' lock for a whole download, and a
        chart of that series must not wait behind a queue that waits for other charts."""
        with self._gate:
            self._gate.wait_for(lambda: self._loading == 0)
        self._thread.background = True
        try:
            yield
        finally:
            self._thread.background = False

    def _in_background(self) -> bool:
        return getattr(self._thread, "background", False)

    @contextmanager
    def _foreground(self) -> Generator[None]:
        """A chart load: the background calls wait until none runs."""
        with self._gate:
            self._loading += 1
        try:
            yield
        finally:
            with self._gate:
                self._loading -= 1
                self._gate.notify_all()

    def _slice_partials(self, symbol: SymbolInfo, first: int, last: int) -> list[Partial]:
        """The pages of trades of ``first..last`` (whole seconds), each reduced to 1s bars."""
        params = {
            "start": _rfc3339(first),
            "end": _last_ns(last),  # the whole last second, to its last nanosecond
            "limit": str(PAGE_LIMIT),
            "feed": "sip",
        }
        out: list[Partial] = []
        for page in self._pages(_path(symbol, "trades"), params):
            trades = Trades.from_rows(page.get("trades") or [])
            out.append(partial(trades, *flags(trades), 1))
        return out

    def _crypto_partials(self, symbol: SymbolInfo, first: int, last: int) -> list[Partial]:
        """A crypto coin's ``first..last`` (whole seconds) as 1s bars: the quotes' midpoints set
        the price (``crypto_partials``), the trades only the volume."""
        params = {"start": _rfc3339(first), "end": _last_ns(last), "limit": str(PAGE_LIMIT)}
        quotes = [Quotes.from_rows(p) for p in self._series(symbol, "quotes", params)]
        trades = [Trades.from_rows(p) for p in self._series(symbol, "trades", params)]
        return crypto_partials(quotes, trades)

    def _split_adjusted(self, symbol: SymbolInfo, frame: BarFrame) -> BarFrame:
        """Trades come at the prices of their day: divide by the later splits' factor
        :math:`F_d = V^{split}_d / V^{raw}_d` of each session (from Alpaca's daily bars; the
        volume ratio is exact, the adjusted close is rounded to the cent) and multiply the volume.
        """
        if len(frame) == 0:
            return frame
        factor = self.day_factors(symbol, frame.time // SECONDS_PER_DAY)
        if np.all(factor == 1.0):
            return frame
        return BarFrame(
            frame.time,
            frame.open / factor,
            frame.high / factor,
            frame.low / factor,
            frame.close / factor,
            frame.adj_close / factor,
            frame.volume * factor,
        )

    def day_factors(self, symbol: SymbolInfo, days: IntArray) -> FloatArray:
        """:math:`F_d` of each UTC session day (1 on a day without bars), read once per process:
        a split announced later needs a restart."""
        if not len(days) or symbol.always_open:  # a coin has no splits
            return np.ones(len(days))
        first, last = int(days.min()), int(days.max())
        missing = [d for d in range(first, last + 1) if (symbol.symbol, d) not in self._factors]
        if missing:
            volumes: dict[str, dict[int, float]] = {}
            for adjustment in ("raw", "split"):
                params = {
                    "timeframe": "1Day",
                    "start": _rfc3339(missing[0] * SECONDS_PER_DAY),
                    "end": _rfc3339(missing[-1] * SECONDS_PER_DAY + SECONDS_PER_DAY - 1),
                    "limit": str(PAGE_LIMIT),
                    "adjustment": adjustment,
                    "feed": "sip",
                }
                rows: list[dict[str, Any]] = []
                for payload in self._pages(_path(symbol, "bars"), params):
                    rows += payload.get("bars") or []
                daily = frame_from_bars(rows)
                volumes[adjustment] = dict(
                    zip(
                        (daily.time // SECONDS_PER_DAY).tolist(), daily.volume.tolist(), strict=True
                    )
                )
            for d in missing:
                raw, split = volumes["raw"].get(d, 0.0), volumes["split"].get(d, 0.0)
                self._factors[(symbol.symbol, d)] = split / raw if raw > 0 and split > 0 else 1.0
        return np.array([self._factors[(symbol.symbol, int(d))] for d in days])

    def _series(
        self,
        symbol: SymbolInfo,
        what: str,
        params: dict[str, str],
        *,
        background: bool = False,
        one: bool = False,
    ) -> Iterator[list[dict[str, Any]]]:
        """The rows of ``what`` (bars, quotes, trades) of ``symbol``, a page at a time (the first
        page only with ``one``): a stock's SIP endpoint, or a coin's (keyed by its name)."""
        if symbol.always_open:
            name = crypto_symbol(symbol.symbol)
            path, params = f"{CRYPTO_PATH}/{what}", {**params, "symbols": name}
        else:
            name, path, params = "", _path(symbol, what), {**params, "feed": "sip"}
        pages = (
            iter([self._one(path, params, background=background)])
            if one
            else self._pages(path, params, background=background)
        )
        for page in pages:
            found: Any = page.get(what) or ([] if not name else {})
            if name:
                if not isinstance(found, dict):
                    raise ProviderError(f"Unexpected Alpaca crypto {what} (not keyed by symbol)")
                found = cast("dict[str, Any]", found).get(name) or []
            if not isinstance(found, list):
                raise ProviderError(f"Unexpected Alpaca {what} (not a list)")
            yield cast("list[dict[str, Any]]", found)

    def _pages(
        self, path: str, params: dict[str, str], *, background: bool = False
    ) -> Iterator[dict[str, Any]]:
        """Every page of a request, following ``next_page_token``; a 429 retries that page."""
        params = dict(params)
        while True:
            payload = self._one(path, params, background=background)
            yield payload
            token = payload.get("next_page_token")
            if not token:
                return
            params["page_token"] = str(token)

    def _one(
        self, path: str, params: dict[str, str], *, background: bool = False
    ) -> dict[str, Any]:
        """One page; a 429 retries it."""
        return retry_with_backoff(
            lambda p=dict(params): self._get(path, p, background=background),
            retry_on=(RateLimitedError,),
            attempts=4,
            sleep=self._sleep,
        )

    def _get(
        self, path: str, params: dict[str, str], *, background: bool = False
    ) -> dict[str, Any]:
        if background:
            with self._gate:
                self._gate.wait_for(lambda: self._loading == 0)
        self._bucket.acquire()
        try:
            response = self._client.get(path, params=params, headers=self._headers)
        except httpx2.HTTPError as exc:
            raise ProviderError(self._scrub(f"Alpaca request failed: {exc}")) from None
        if response.status_code == HTTP_TOO_MANY_REQUESTS:
            raise RateLimitedError("Alpaca rate limit (200 calls a minute on the free plan)")
        if response.is_error:
            raise ProviderError(self._scrub(error_text(response)))
        try:
            payload: Any = response.json()
        except ValueError:
            raise ProviderError("Alpaca returned a body that is not JSON") from None
        if not isinstance(payload, dict):
            raise ProviderError("Unexpected Alpaca response (not a JSON object)")
        return payload  # pyright: ignore[reportUnknownVariableType]

    def _scrub(self, text: str) -> str:
        """``text`` without the keys (they are never meant to be in it; this makes sure)."""
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text


def serves(symbol: SymbolInfo) -> bool:
    """US stocks and ETFs: what Alpaca has bars, trades and live prices for."""
    return symbol.type in {"stock", "etf"} and calendar_for(symbol) == "nyse"


def history_start(symbol: SymbolInfo) -> date:
    """The first day Alpaca has bars of ``symbol``: 2016, a coin's 2021."""
    return CRYPTO_HISTORY_START if symbol.always_open else HISTORY_START


def delay_of(symbol: SymbolInfo) -> int:
    """How far behind now Alpaca's data of ``symbol`` is asked: SIP's 15 minutes (and one), or
    crypto's minute."""
    return CRYPTO_DELAY_S if symbol.always_open else SIP_DELAY_S


def crypto_partials(quotes: Sequence[Quotes], trades: Sequence[Trades]) -> list[Partial]:
    """Pages of a coin's quotes and trades (in time order) as 1s partials (``app.data.seconds``):
    a second's open, high, low and close are its two-sided, uncrossed quotes' midpoints
    :math:`m_i = (a_i + b_i) / 2` (Alpaca's own crypto bars are priced so, the probe), and its
    volume is the size of its trades (none on most seconds). A second without a quote has no bar.
    """
    out: list[Partial] = []
    for q in quotes:
        ok = q.valid()
        n = len(q)
        mids = Trades(
            q.time_ns, (q.bid + q.ask) / 2, np.zeros(n), np.zeros(n, np.int64), (("", ()),)
        )
        out.append(partial(mids, ok, np.zeros(n, np.bool_), 1))
    for t in trades:
        n = len(t)
        out.append(partial(t, np.zeros(n, np.bool_), np.ones(n, np.bool_), 1))
    return out


def _path(symbol: SymbolInfo, what: str) -> str:
    """``/v2/stocks/<SYMBOL>/<what>``; Yahoo's class shares (``BRK-B``) are Alpaca's ``BRK.B``."""
    return f"/v2/stocks/{quote(symbol.symbol.replace('-', '.'), safe='.')}/{what}"


def _rfc3339(ts: int) -> str:
    return f"{np.datetime64(ts, 's')}Z"


def _last_ns(ts: int) -> str:
    """The last nanosecond of the second ``ts``: a range's inclusive end."""
    return f"{np.datetime64(ts, 's')}.999999999Z"


def error_text(response: httpx2.Response) -> str:
    """What to tell the user about an HTTP error: a rejected key, the 15-minute rule, or other."""
    try:
        body: Any = response.json()
        message = str(body.get("message", "")) if isinstance(body, dict) else ""  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
    except ValueError:
        message = response.text[:200]
    status = response.status_code
    if status == HTTP_FORBIDDEN and "recent" in message.lower():
        return f"Alpaca refused SIP data of the last 15 minutes (free plan): {message}"
    if status in {HTTP_UNAUTHORIZED, HTTP_FORBIDDEN}:
        return (
            "Alpaca rejected the keys (check ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY in .env)"
        )
    return f"Alpaca returned HTTP {status}: {message}"
