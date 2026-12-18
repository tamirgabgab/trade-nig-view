"""Yahoo Finance via ``yfinance`` (unofficial; personal use). The only module importing yfinance.

``Ticker.history(auto_adjust=False)`` returns ``Open/High/Low/Close`` that are split-adjusted and an
``Adj Close`` that is split- and dividend-adjusted, which is exactly the ChartLab convention.

Intraday bars (regular trading hours) are split-adjusted too, and Yahoo keeps them for a limited
time only: ``1h`` for 730 days, ``5m`` for 60 days and ``1m`` for 30 days (at most 8 days of ``1m``
per request). ChartLab never asks for more than :data:`INTRADAY_MAX_DAYS` and splits ``1m``
requests into :data:`INTRADAY_REQUEST_DAYS` chunks.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal, cast

import numpy as np
import pandas as pd

from app.data.corporate_actions import Event, Kind
from app.data.providers.base import ProviderError, RateLimitedError
from app.data.ratelimit import TokenBucket
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval, date_to_ts
from app.models.symbols import SymbolInfo

HistoryFn = Callable[[str, date, date], pd.DataFrame]
"""(ticker, start, end_exclusive) -> DataFrame shaped like ``yfinance.Ticker.history``."""

IntradayHistoryFn = Callable[[str, date, date, str], pd.DataFrame]
"""(ticker, start, end_exclusive, yahoo interval) -> DataFrame like ``Ticker.history``."""

EarningsDatesFn = Callable[[str], pd.DataFrame]
"""ticker -> ``Ticker.get_earnings_dates``' frame (tz-aware index of past and coming reports)."""
EarningsCalendarFn = Callable[[str], Mapping[str, Any]]
"""ticker -> ``Ticker.calendar`` (its ``Earnings Date``: one date, or two when Yahoo estimates)."""

SearchFn = Callable[[str], list[dict[str, object]]]
"""query -> ``yfinance.Search``'s quotes (each a dict: symbol, exchange, quoteType, longname...)."""
MetaFn = Callable[[str], dict[str, str]]
"""ticker -> the text fields of ``Ticker.get_history_metadata`` (currency, instrumentType...)."""
META_KEYS = ("currency", "exchangeName", "instrumentType", "longName", "shortName")

EARNINGS_ROWS = 25
"""Reports asked of Yahoo: the coming ones and about five years back."""
NEW_YORK = "America/New_York"

INTRADAY_MAX_DAYS: dict[Interval, int] = {Interval.H1: 729, Interval.MIN5: 59, Interval.MIN1: 29}
"""Oldest intraday bar requested per base interval, in days before today (one day inside the
730 / 60 / 30 days Yahoo keeps)."""

INTRADAY_REQUEST_DAYS: dict[Interval, int] = {Interval.MIN1: 7}
"""Longest span of one request, in days, where Yahoo limits it (``1m``: 8 days)."""


def _yfinance_daily(ticker: str, start: date, end_exclusive: date) -> pd.DataFrame:
    return _yfinance_history(ticker, start, end_exclusive, "1d")


def _yfinance_actions(ticker: str, start: date, end_exclusive: date) -> pd.DataFrame:
    return _yfinance_history(ticker, start, end_exclusive, "1d", actions=True)


def _yfinance_history(
    ticker: str,
    start: date,
    end_exclusive: date,
    interval: str,
    *,
    prepost: bool = False,
    actions: bool = False,
) -> pd.DataFrame:
    # Imported lazily: yfinance pulls in curl_cffi and is slow to import; tests never load it.
    # yfinance ships no type information: this function is the typed boundary around it.
    import yfinance  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]
    from yfinance.exceptions import (  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]
        YFRateLimitError,
        YFTickerMissingError,
    )

    try:
        history: pd.DataFrame = yfinance.Ticker(ticker).history(  # pyright: ignore[reportUnknownMemberType]
            start=start.isoformat(),
            end=end_exclusive.isoformat(),
            interval=interval,
            auto_adjust=False,
            prepost=prepost,
            actions=actions,
            raise_errors=True,
        )
    except YFRateLimitError as exc:
        raise RateLimitedError(f"Yahoo rate limit for {ticker}") from exc
    except YFTickerMissingError:
        # No bars in the range (a weekend, a holiday, before the open) or a ticker Yahoo does not
        # know: an empty answer. One empty 1m chunk must not fail the whole download, and a
        # mistyped ticker (the planner takes any) must not count against Yahoo's circuit breaker.
        # No data at all is reported upstream.
        return pd.DataFrame()
    except Exception as exc:  # yfinance raises many ad-hoc exception types
        raise ProviderError(f"Yahoo request for {ticker} failed: {exc}") from exc
    return history


def _yfinance_search(query: str) -> list[dict[str, object]]:
    """Yahoo's search of ``query`` (XY11b): its quotes only, no news, lists or research."""
    import yfinance  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    try:
        found = yfinance.Search(
            query,
            max_results=20,
            news_count=0,
            lists_count=0,
            recommended=0,
            include_cb=False,
            raise_errors=True,
        )
        quotes = cast("list[dict[str, object]]", found.quotes)  # pyright: ignore[reportUnknownMemberType]
    except Exception as exc:  # yfinance raises many ad-hoc exception types
        raise ProviderError(f"Yahoo's search for {query!r} failed: {exc}") from exc
    return [q for q in quotes if isinstance(q, dict)]  # pyright: ignore[reportUnnecessaryIsInstance]


def _yfinance_meta(ticker: str) -> dict[str, str]:
    """The text fields of ``ticker``'s chart metadata (XY11b): the unit is ``currency``."""
    import yfinance  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    try:
        meta = cast("dict[str, object]", yfinance.Ticker(ticker).get_history_metadata())  # pyright: ignore[reportUnknownMemberType]
    except Exception as exc:  # yfinance raises many ad-hoc exception types
        raise ProviderError(f"Yahoo request for {ticker}'s details failed: {exc}") from exc
    fields = {k: v for k in META_KEYS if isinstance(v := meta.get(k), str)}
    if not fields:  # yfinance answers {} for a request that failed (down, rate limited)
        raise ProviderError(f"Yahoo gave no answer for {ticker}'s details: try again later")
    return fields


def frame_from_history(history: pd.DataFrame) -> BarFrame:
    """Convert a ``Ticker.history`` DataFrame (tz-aware daily index) to a :class:`BarFrame`."""
    if history.empty:
        return BarFrame.empty()
    history = _priced(history)
    index = pd.DatetimeIndex(history.index)
    # The index is midnight in the exchange time zone; the session date is its local date.
    local_dates = index.tz_localize(None) if index.tz is not None else index
    days = local_dates.normalize().to_numpy(dtype="datetime64[D]").astype(np.int64)
    close = history["Close"].to_numpy(dtype=np.float64)
    adj_close = history["Adj Close"].to_numpy(dtype=np.float64) if "Adj Close" in history else close
    volume = (
        history["Volume"].to_numpy(dtype=np.float64)
        if "Volume" in history
        else np.zeros_like(close)
    )
    return BarFrame(
        time=days * SECONDS_PER_DAY,
        open=history["Open"].to_numpy(dtype=np.float64),
        high=history["High"].to_numpy(dtype=np.float64),
        low=history["Low"].to_numpy(dtype=np.float64),
        close=close,
        adj_close=adj_close,
        volume=volume,
    )


def events_from_history(history: pd.DataFrame) -> tuple[list[Event], date | None]:
    """The ``Dividends`` and ``Stock Splits`` of a daily ``Ticker.history(actions=True)``, and the
    date of its last bar. Yahoo's dividends are per share of today (divided by later splits)."""
    if history.empty:
        return [], None
    index = pd.DatetimeIndex(history.index)
    days = (index.tz_localize(None) if index.tz is not None else index).date
    events: list[Event] = []
    columns: tuple[tuple[str, Kind], ...] = (("Dividends", "dividend"), ("Stock Splits", "split"))
    for column, kind in columns:
        if column in history:
            values = history[column].to_numpy(dtype=np.float64)
            events += [Event(kind, d, float(v)) for d, v in zip(days, values, strict=True) if v > 0]
    return events, days[-1]


def _yfinance_earnings_dates(ticker: str) -> pd.DataFrame:
    import yfinance  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    try:
        found: pd.DataFrame | None = yfinance.Ticker(ticker).get_earnings_dates(limit=EARNINGS_ROWS)
    except Exception as exc:  # yfinance raises many ad-hoc exception types
        raise ProviderError(f"Yahoo earnings dates for {ticker} failed: {exc}") from exc
    return pd.DataFrame() if found is None else found


def _yfinance_earnings_calendar(ticker: str) -> Mapping[str, Any]:
    import yfinance  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    try:
        found = cast("dict[str, Any] | None", yfinance.Ticker(ticker).calendar)  # pyright: ignore[reportUnknownMemberType]
    except Exception as exc:  # yfinance raises many ad-hoc exception types
        raise ProviderError(f"Yahoo calendar for {ticker} failed: {exc}") from exc
    return found or {}


@dataclass(frozen=True, slots=True)
class Report:
    """An earnings report on Yahoo's calendar (unofficial, may move): its day in the exchange's
    zone, when in it, and whether Yahoo calls the date an estimate."""

    day: date
    when: Literal["before_open", "after_close", "unknown"]
    estimated: bool = False


def _when(stamp: pd.Timestamp) -> Literal["before_open", "after_close", "unknown"]:
    """Before 09:30 New York: before the open; from 16:00: after the close; midnight (Yahoo's
    "no time") or inside the session: unknown."""
    hm = (stamp.hour, stamp.minute)
    if hm == (0, 0) or (9, 30) <= hm < (16, 0):
        return "unknown"
    return "before_open" if hm < (9, 30) else "after_close"


def earnings_from_yahoo(
    dates: pd.DataFrame, calendar: Mapping[str, Any], zone: str = NEW_YORK
) -> list[Report]:
    """The reports of ``get_earnings_dates``' frame (its index read in the exchange's ``zone``),
    oldest first; before the open or after the close on New York's session only (elsewhere the
    time of day is unknown).
    ``calendar``'s ``Earnings Date`` is a window when it holds two dates: the report inside it
    (a day either side) is an estimate. With no report in ``dates``, the calendar's first date
    is the one known (its time unknown; yfinance gives it as a plain date)."""
    window = [d for d in calendar.get("Earnings Date", []) if isinstance(d, date)]
    reports: list[Report] = []
    if not dates.empty:
        index = pd.DatetimeIndex(dates.index)
        local = index.tz_convert(zone) if index.tz is not None else index
        us = zone == NEW_YORK
        reports = [Report(s.date(), _when(s) if us else "unknown") for s in local]
    elif window:
        reports = [Report(window[0], "unknown")]
    if len(window) == 2:  # noqa: PLR2004 - a window: its first and last day
        lo, hi = window[0] - timedelta(days=1), window[1] + timedelta(days=1)
        reports = [replace(r, estimated=lo <= r.day <= hi) for r in reports]
    return sorted(set(reports), key=lambda r: r.day)


def _yfinance_extended(
    ticker: str, start: date, end_exclusive: date, interval: str
) -> pd.DataFrame:
    """Intraday bars with the pre-market and after-hours (US stocks: 04:00-20:00 New York)."""
    return _yfinance_history(ticker, start, end_exclusive, interval, prepost=True)


def _priced(history: pd.DataFrame) -> pd.DataFrame:
    """``history`` without the rows Yahoo has not priced: a Tel Aviv day's close is NaN until it
    settles (E0), and a NaN bar would turn every indicator after it into NaN."""
    return history.dropna(subset=["Open", "High", "Low", "Close"])


def frame_from_intraday_history(history: pd.DataFrame) -> BarFrame:
    """An intraday ``Ticker.history`` DataFrame (tz-aware bar starts) as a :class:`BarFrame`.

    ``adj_close`` is set to ``close``: dividends are applied later from the daily factors.
    """
    if history.empty:
        return BarFrame.empty()
    history = _priced(history)
    index = pd.DatetimeIndex(history.index)
    if index.tz is None:
        raise ProviderError("Intraday history without a time zone: cannot place bars in UTC")
    times = index.tz_convert("UTC").as_unit("s").asi8.astype(np.int64)
    close = history["Close"].to_numpy(dtype=np.float64)
    volume = (
        history["Volume"].to_numpy(dtype=np.float64)
        if "Volume" in history
        else np.zeros_like(close)
    )
    return BarFrame(
        time=times,
        open=history["Open"].to_numpy(dtype=np.float64),
        high=history["High"].to_numpy(dtype=np.float64),
        low=history["Low"].to_numpy(dtype=np.float64),
        close=close,
        adj_close=close.copy(),
        volume=volume,
    )


def _utc_today() -> date:
    return datetime.now(UTC).date()


def in_agorot(symbol: SymbolInfo) -> bool:
    """Yahoo quotes Tel Aviv shares and ETFs (not indices) in agorot, a hundredth of a shekel."""
    return symbol.symbol.upper().endswith(".TA") and symbol.type != "index"


def _in_shekels(symbol: SymbolInfo, frame: BarFrame) -> BarFrame:
    """``frame``'s prices in shekels when Yahoo gave them in agorot (volume is in shares)."""
    if not in_agorot(symbol):
        return frame
    f = frame
    return replace(
        f,
        open=f.open / 100,
        high=f.high / 100,
        low=f.low / 100,
        close=f.close / 100,
        adj_close=f.adj_close / 100,
    )


class YahooProvider:
    """Default provider: deepest free history; covers indices, futures and forex."""

    id = "yahoo"

    def __init__(
        self,
        *,
        history: HistoryFn = _yfinance_daily,
        actions_history: HistoryFn = _yfinance_actions,
        intraday_history: IntradayHistoryFn = _yfinance_history,
        extended_history: IntradayHistoryFn = _yfinance_extended,
        earnings_dates: EarningsDatesFn = _yfinance_earnings_dates,
        earnings_calendar: EarningsCalendarFn = _yfinance_earnings_calendar,
        search: SearchFn = _yfinance_search,
        meta: MetaFn = _yfinance_meta,
        bucket: TokenBucket | None = None,
        today: Callable[[], date] = _utc_today,
    ) -> None:
        self._history = history
        self._actions_history = actions_history
        self._intraday_history = intraday_history
        self._extended_history = extended_history
        self._earnings_dates, self._earnings_calendar = earnings_dates, earnings_calendar
        self._search, self._meta = search, meta
        self._today = today
        # Undocumented limits: stay conservative (2 req/s, bursts of 4).
        self._bucket = bucket or TokenBucket(rate=2.0, capacity=4)

    def supports(self, symbol: SymbolInfo) -> bool:
        return True

    def fetch_daily(self, symbol: SymbolInfo, start: date, end: date) -> BarFrame:
        self._bucket.acquire()
        history = self._history(symbol.symbol, start, end + timedelta(days=1))
        return _in_shekels(symbol, frame_from_history(history))

    def fetch_actions(
        self, symbol: SymbolInfo, start: date, end: date
    ) -> tuple[list[Event], date | None]:
        """Yahoo's dividends and splits of ``symbol`` (one daily request with its actions); a Tel
        Aviv share's dividends in shekels, like its bars."""
        self._bucket.acquire()
        events, last = events_from_history(
            self._actions_history(symbol.symbol, start, end + timedelta(days=1))
        )
        if in_agorot(symbol):
            events = [
                replace(e, value=e.value / 100) if e.kind == "dividend" else e for e in events
            ]
        return events, last

    def search(self, query: str) -> list[dict[str, object]]:
        """Yahoo's search (XY11b): one request, through the rate limit."""
        self._bucket.acquire()
        return self._search(query)

    def details(self, ticker: str) -> dict[str, str]:
        """``ticker``'s unit, exchange, type and names (XY11b), through the rate limit."""
        self._bucket.acquire()
        return self._meta(ticker)

    def fetch_earnings(self, symbol: SymbolInfo) -> list[Report]:
        """Yahoo's earnings dates of ``symbol``, past and coming (two requests: the dates with
        their times, and the calendar that says whether the next one is an estimate)."""
        self._bucket.acquire()
        dates = self._earnings_dates(symbol.symbol)
        self._bucket.acquire()
        return earnings_from_yahoo(dates, self._earnings_calendar(symbol.symbol), symbol.timezone)

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        """Not crypto (E5, ADR 0070): its intraday bars come from one venue only (Alpaca's), and
        Yahoo's are another venue's prices and volume; its daily bars are Yahoo's."""
        return base in INTRADAY_MAX_DAYS and not symbol.always_open

    def fetch_intraday(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame:
        return self._intraday(self._intraday_history, symbol, base, start, end)

    def fetch_extended(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame:
        """Like :meth:`fetch_intraday`, with the pre-market and after-hours bars."""
        return self._intraday(self._extended_history, symbol, base, start, end)

    def _intraday(
        self,
        history_fn: IntradayHistoryFn,
        symbol: SymbolInfo,
        base: Interval,
        start: date,
        end: date,
    ) -> BarFrame:
        oldest = self._today() - timedelta(days=INTRADAY_MAX_DAYS[base])
        if end < oldest:
            return BarFrame.empty()
        # yfinance reads the dates in the exchange time zone: ask for one extra day on each side
        # (never past Yahoo's limit) and cut to the requested UTC dates.
        first, stop = max(start - timedelta(days=1), oldest), end + timedelta(days=2)
        step = timedelta(days=INTRADAY_REQUEST_DAYS.get(base, (stop - first).days))
        frames: list[BarFrame] = []
        while first < stop:
            chunk_end = min(first + step, stop)
            self._bucket.acquire()
            history = history_fn(symbol.symbol, first, chunk_end, base.value)
            frames.append(frame_from_intraday_history(history))
            first = chunk_end
        frame = BarFrame.concat(frames)
        mask = (frame.time >= date_to_ts(start)) & (frame.time < date_to_ts(end) + SECONDS_PER_DAY)
        return _in_shekels(symbol, frame.take(mask))
