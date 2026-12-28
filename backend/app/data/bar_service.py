"""Bar orchestration: cache -> providers -> validate -> adjust -> resample -> truncate.

Four **base** intervals are downloaded and cached: ``1D`` (full history) and ``1h``, ``5m``,
``1m`` (the last :data:`~app.data.providers.yahoo.INTRADAY_MAX_DAYS` days the provider allows; the
cache keeps older bars it already has, so local intraday history grows over time). ``1W``/``1M``
are resampled from ``1D``, ``4h`` from ``1h``, ``10m``/``15m``/``30m``/``90m`` from ``5m`` and
``2m`` from ``1m``.

Freshness policy (docs/ARCHITECTURE.md section 8), per symbol and base interval:

* First request downloads the full available history (one provider request).
* Later requests are served from the cache for ``refresh_ttl_s`` (``minute_ttl_s`` for ``1s``,
  ``1m`` and ``5m``); after that the last ``tail_days`` days (daily), ``hourly_tail_days`` (1h) or
  ``minute_tail_days`` (1m, 5m) are re-downloaded (late corrections, the still-forming bar).
* If the refreshed overlap disagrees with the cache (a new split or dividend changed the adjusted
  history), the full history is downloaded again and replaces the cache. Intraday bars older than
  the provider's window are kept, rescaled to the new adjustment (:func:`rescaled_before`).
* If every provider fails, cached data is served with ``stale=True``; with no cache the request
  fails with ``DataUnavailableError``.

Every derived series honours ``until`` (replay cursor) **before** adjustment and resampling, so no
bar after the cursor can influence a returned value. For intraday intervals ``start``, ``end`` and
``until`` select whole trading sessions by session date (``app.data.sessions``).

Intraday bars are dividend-adjusted with the factor of their session's daily bar, so with ADJ on the
last 1h close of a session equals that session's adjusted daily close. Intraday frames carry their
session day numbers (``BarFrame.session``) for session-anchored indicators such as VWAP.
"""

from __future__ import annotations

import copy
import threading
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from itertools import repeat
from typing import Protocol, overload, runtime_checkable

import numpy as np

from app.analysis.transforms import Transform, apply_transform
from app.data.adjust import Dividends, dividend_adjust
from app.data.cache.bar_cache import BarCache, Coverage
from app.data.corporate_actions import Event
from app.data.live import Minute
from app.data.pairs import Rate, in_dollars, pair_bars
from app.data.providers.alpaca import HISTORY_START as ALPACA_HISTORY_START
from app.data.providers.alpaca import AlpacaProvider, delay_of, history_start
from app.data.providers.alpaca import first_start as alpaca_first_start
from app.data.providers.base import DataProvider, ProviderError, RateLimitedError
from app.data.providers.yahoo import INTRADAY_MAX_DAYS, YahooProvider
from app.data.ratelimit import CircuitBreaker, retry_with_backoff
from app.data.resample import aggregate, resample, resample_intraday
from app.data.sessions import daily_factor_per_session, session_days, session_offsets
from app.data.trading_calendar import calendar_for, hours_of, nyse_hours, open_days, unpriced_days
from app.data.universe import Universe
from app.data.validate import validate_bars
from app.errors import (
    ChartLabError,
    DataUnavailableError,
    IntervalUnavailableError,
    NoDataError,
    PairNotPositiveError,
    SymbolNotFoundError,
)
from app.models.bars import (
    BASE_INTERVALS,
    SECONDS_PER_DAY,
    BarFrame,
    FloatArray,
    IntArray,
    Interval,
    date_to_ts,
    ts_to_date,
)
from app.models.symbols import SymbolInfo
from app.models.synthetic import PairDefinition, is_pair, is_synthetic

HISTORY_START = date(1970, 1, 1)
OVERLAP_RTOL = 1e-5
#: Intraday closes that moved less than this on the overlap are late-print corrections (the fresh
#: bars simply replace them), not a split (a full re-download and rescale).
SPLIT_MIN_CHANGE = 0.01
QUOTE_WORKERS = 4
CHUNK_DAYS: dict[Interval, int] = {Interval.MIN1: 30, Interval.MIN5: 180}
"""Days of one older chunk of an Alpaca series (scrolling back, a backfill): a few pages each.
1h needs none: its first download already starts in 2016."""
MAX_CHUNKS_PER_PAGE = 4
SECONDS_WINDOW_S = 30 * 60
"""Trades loaded at once for a 1s series: the first open shows the newest half hour, and each
page of scrolling back adds the half hour before (a busy symbol's half hour takes a second or
two; a whole session, at the free plan's 200 calls a minute, half a minute)."""
SECONDS_WINDOWS_PER_PAGE = 13
"""Half hours one page of scrolling back may try while they hold no trade (a quiet symbol): a
session."""
EXTENDED_INTERVALS = frozenset(
    {Interval.MIN1, Interval.MIN2, Interval.MIN5, Interval.MIN10, Interval.MIN15, Interval.MIN30}
)
"""Intervals with extended hours (the user's choice, ADR 0045): 90m and 1h blocks counted from
04:00 would not meet the 09:30 open."""
STATUS_SERIES = (
    (Interval.D1, False),
    (Interval.H1, False),
    (Interval.MIN5, False),
    (Interval.MIN1, False),
    (Interval.SEC1, False),
    (Interval.MIN5, True),
    (Interval.MIN1, True),
)
"""The series the data-quality tab lists, longest bars first."""
PRE_MARKET_S = 5 * 3600 + 1800  # 04:00 to the 09:30 open
REGULAR_OPEN_S = 9 * 3600 + 1800  # 09:30 New York, seconds after local midnight
AFTER_HOURS_S = 4 * 3600  # the close to 20:00 (17:00 on a half day)
DIVIDEND_TYPES = frozenset({"stock", "etf"})
"""Symbol types whose adjusted close can differ from the close (pay dividends)."""


def _utc_today() -> date:
    return datetime.now(UTC).date()


@dataclass(frozen=True, slots=True)
class CachedBars:
    """Validated, split-adjusted history of one symbol and base interval as currently cached."""

    frame: BarFrame
    source: str
    stale: bool
    fetched_at: float
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BarsResult:
    symbol: SymbolInfo
    interval: Interval
    adjusted: bool
    frame: BarFrame
    has_more_before: bool
    source: str
    stale: bool
    warnings: tuple[str, ...] = ()
    #: Start (UTC epoch seconds) of the oldest bar of this interval that exists, before paging.
    history_start: int | None = None
    #: Days of this interval the provider keeps (intraday only): older bars exist only if the
    #: cache collected them.
    provider_window_days: int | None = None
    #: Start of the first provisional bar (UTC epoch seconds): from there on the bars are Yahoo's,
    #: drawn faded, until SIP serves those minutes (Alpaca series during the session).
    provisional_from: int | None = None
    #: With the extended hours: (open, close) of each session's regular hours, for the shading.
    regular_hours: list[tuple[int, int]] | None = None


@dataclass(frozen=True, slots=True)
class SeriesStatus:
    """What the cache holds of one series (the data-quality tab, ADR 0045)."""

    key: str
    source: str
    bars: int
    first: int | None
    last: int | None
    covered_from: date
    covered_to: date
    fetched_at: float
    stale: bool
    #: Days the provider keeps (Yahoo's minute bars), or None.
    window_days: int | None
    #: Older bars can still be downloaded (an Alpaca series not yet back to 2016).
    more_on_scroll: bool
    #: The daily series only, on a calendar with known holidays (NYSE, TASE): the days the exchange
    #: was open from its first bar to its last, and those of them with no bar (AB4); else None.
    open_days: int | None = None
    unpriced_days: int | None = None


#: Daily closes in a watchlist sparkline.
SPARK_BARS = 20
YEAR_SECONDS = 365 * 86_400


@dataclass(frozen=True, slots=True)
class Quote:
    """Latest daily close vs the previous one (unadjusted), with the ranges the watchlist shows."""

    symbol: SymbolInfo
    time: int | None = None
    last: float | None = None
    #: The session before it, and the provider of both (what ``change`` is from, WV8).
    previous: float | None = None
    previous_time: int | None = None
    source: str | None = None
    change: float | None = None
    change_pct: float | None = None
    stale: bool = False
    error: str | None = None
    #: The backfill queue is downloading its daily bars (none yet) or refreshing them (E1).
    pending: bool = False
    #: The last ``SPARK_BARS`` daily closes, oldest first (sparkline).
    spark: tuple[float, ...] = ()
    day_low: float | None = None
    day_high: float | None = None
    #: Lowest low and highest high of the daily bars in the 365 days up to the last bar.
    low_52w: float | None = None
    high_52w: float | None = None


DailyReader = Callable[[SymbolInfo], CachedBars | None]
"""A symbol's daily bars without a download, or None while there are none."""


@dataclass
class _FetchResult:
    frame: BarFrame
    source: str
    warnings: list[str] = field(default_factory=list[str])


def overlap_consistent(cached: BarFrame, fresh: BarFrame, *, rtol: float = OVERLAP_RTOL) -> bool:
    """True if ``fresh`` agrees with ``cached`` on their common dates.

    The newest cached bar is excluded: it may have been a still-forming bar of today's session.
    """
    if len(cached) == 0 or len(fresh) == 0:
        return True
    common, i_cached, i_fresh = np.intersect1d(
        cached.time[cached.time < cached.time[-1]], fresh.time, return_indices=True
    )
    if len(common) == 0:
        return True
    return bool(
        np.allclose(cached.close[i_cached], fresh.close[i_fresh], rtol=rtol, atol=0.0)
        and np.allclose(cached.adj_close[i_cached], fresh.adj_close[i_fresh], rtol=rtol, atol=0.0)
    )


def overlap_ratio(cached: BarFrame, fresh: BarFrame) -> float | None:
    """:math:`\\operatorname{median}(C^{fresh}_t / C^{cached}_t)` over the common bars (the newest
    cached bar excluded, as in :func:`overlap_consistent`); None without common bars."""
    if len(cached) == 0 or len(fresh) == 0:
        return None
    _, i_cached, i_fresh = np.intersect1d(cached.time[:-1], fresh.time, return_indices=True)
    if len(i_cached) == 0:
        return None
    return float(np.median(fresh.close[i_fresh] / cached.close[i_cached]))


def rescaled_before(cached: BarFrame, fresh: BarFrame) -> BarFrame:
    """The cached bars older than ``fresh``, brought to ``fresh``'s adjustment (a split since).

    With :math:`r` = :func:`overlap_ratio`, prices are multiplied by :math:`r` and volume divided
    by it, so price times volume is unchanged. Without common bars the two cannot be linked and
    nothing is kept.
    """
    r = overlap_ratio(cached, fresh)
    old = cached.take(cached.time < fresh.time[0]) if len(fresh) else BarFrame.empty()
    if r is None or len(old) == 0:
        return BarFrame.empty()
    return BarFrame(
        old.time,
        old.open * r,
        old.high * r,
        old.low * r,
        old.close * r,
        old.adj_close * r,
        old.volume / r,
    )


def series_key(base: Interval, extended: bool = False) -> str:
    """The cache's name of a series: the base interval, ``+ext`` for the extended hours."""
    return f"{base}+ext" if extended else str(base)


@runtime_checkable
class ExtendedSource(Protocol):
    """A provider of intraday bars with the extended hours (04:00-20:00 New York)."""

    def fetch_extended(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame: ...


@runtime_checkable
class SecondsSource(Protocol):
    """A provider of 1s bars from trades (Alpaca): ``start..end`` in UTC epoch seconds."""

    @property
    def id(self) -> str: ...

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool: ...

    def fetch_seconds(self, symbol: SymbolInfo, start: int, end: int) -> BarFrame: ...


class LiveMinutes(Protocol):
    """The live feed's newest minutes of a symbol, oldest first (``app.data.live.LiveFeed``)."""

    def minutes(self, symbol: str) -> Sequence[Minute]: ...


class FlowReader(Protocol):
    """Gives a symbol's bars counts stored beside them: their order flow (intraday bars,
    ``app.data.flow_service``, E10) or their news headlines (``app.data.news_service``, E9)."""

    def attach(self, info: SymbolInfo, interval: Interval, frame: BarFrame) -> BarFrame: ...


class PriceReader(Protocol):
    """Gives a symbol's bars prices stored beside them: its official auctions
    (``app.data.auction_service``, E7) or its recorded trading halts
    (``app.data.cache.halt_cache``, E8), times ``dividends`` for dividend-adjusted bars."""

    def attach(
        self, info: SymbolInfo, interval: Interval, frame: BarFrame, dividends: Dividends | None
    ) -> BarFrame: ...


class SyntheticSource(DataProvider, Protocol):
    """The synthetic symbols' provider: bars, and whether the data behind them is stale."""

    def generate(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> tuple[BarFrame, bool, tuple[str, ...]]: ...

    def pair(self, symbol: SymbolInfo) -> PairDefinition: ...


#: Every bar of a leg: a pair is joined first, then cut to the request's window.
_ALL_BARS = 10**9


class BarService:
    """Thread-safe facade used by the API (and later by indicators, backtests and replay)."""

    def __init__(
        self,
        universe: Universe,
        cache: BarCache,
        providers: Sequence[DataProvider],
        *,
        clock: Callable[[], float] = time.time,
        today: Callable[[], date] = _utc_today,
        refresh_ttl_s: float | Callable[[], float] = 900.0,
        minute_ttl_s: float | Callable[[], float] = 60.0,
        tail_days: int = 10,
        hourly_tail_days: int = 5,
        minute_tail_days: int = 2,
        provider_limits: bool = True,
        retry_sleep: Callable[[float], None] = time.sleep,
        synthetic: SyntheticSource | None = None,
        live: LiveMinutes | None = None,
    ) -> None:
        self._universe = universe
        self._live = live
        self._cache = cache
        self._providers = tuple(providers)
        # Serves the synthetic symbols, uncached, whatever the provider chain (OFFLINE=1 too).
        self._synthetic = synthetic
        self._clock = clock
        self._today = today
        # A number, or a reader of Settings > Market data (DEF5: each request reads it).
        self._minute_ttl = minute_ttl_s if callable(minute_ttl_s) else lambda: minute_ttl_s
        self._refresh_ttl = refresh_ttl_s if callable(refresh_ttl_s) else lambda: refresh_ttl_s
        # Off for OFFLINE=1: a fixture snapshot has no "last N days" (they would age out).
        self._provider_limits = provider_limits
        self._tail_days = {
            Interval.D1: tail_days,
            Interval.H1: hourly_tail_days,
            Interval.MIN5: minute_tail_days,
            Interval.MIN1: minute_tail_days,
        }
        self._retry_sleep = retry_sleep
        self._breakers = {p.id: CircuitBreaker() for p in self._providers}
        self._locks: dict[str, threading.Lock] = {}
        self._tails: dict[str, tuple[float, BarFrame]] = {}  # provisional tails, per series
        self._locks_guard = threading.Lock()
        #: Gives intraday bars their order flow (E10, ``app.data.flow_service``); set by the app.
        self.flow: FlowReader | None = None
        #: Gives the bars their official auctions (E7, ``app.data.auction_service``); the app sets
        #: it.
        self.auctions: PriceReader | None = None
        #: Gives the bars their recorded trading halts (E8); set by the app.
        self.halts: PriceReader | None = None
        #: Gives the bars their news headline counts (E9, ``app.data.news_service``); set by the
        #: app.
        self.news: FlowReader | None = None
        #: Shekels per dollar by day, the app's one rate (DEF5): a pair of a shekel leg and a
        #: dollar leg reads it (LP7); set by the app.
        self.usd_ils: Callable[[], Rate] | None = None

    def _ttl(self, base: Interval) -> float:
        """How long a series of ``base`` is served from the cache."""
        minute = base in (Interval.SEC1, Interval.MIN1, Interval.MIN5)
        return self._minute_ttl() if minute else self._refresh_ttl()

    @property
    def provider_ids(self) -> tuple[str, ...]:
        return tuple(p.id for p in self._providers)

    def resolve(self, symbol: str) -> SymbolInfo:
        info = self._universe.resolve(symbol)
        if info is None:
            raise SymbolNotFoundError(f"Unknown symbol '{symbol}' (not in the universe)")
        return info

    # ------------------------------------------------------------------ cached history

    def cache_only(self) -> BarService:
        """The same service without its providers: it serves what the cache holds and downloads
        nothing (a stale cache is served as stale; no cache is a ``DataUnavailableError``). A
        research's watchlist runs (C2) read through it."""
        out = copy.copy(self)
        out._providers = ()
        out._breakers = {}
        return out

    def cached(
        self, info: SymbolInfo, base: Interval, tail: int | None = None
    ) -> CachedBars | None:
        """The cached series as it is (its newest ``tail`` bars, when given), with no download
        and no wait for one: None while nothing is cached, stale once its refresh interval has
        passed (E1: quotes and the sector views read this and leave the downloading to the
        backfill queue)."""
        key = series_key(base)
        coverage = self._cache.coverage(info.symbol, key)
        if coverage is None:
            return None
        ttl = self._ttl(base)
        return CachedBars(
            self._cache.read(info.symbol, key, tail),
            coverage.source,
            stale=self._clock() - coverage.fetched_at >= ttl,
            fetched_at=coverage.fetched_at,
        )

    def coverage(self, info: SymbolInfo, base: Interval) -> Coverage | None:
        """What was asked of a provider for a series, read from the cache (nothing downloads)."""
        return self._cache.coverage(info.symbol, series_key(base))

    def depths(self) -> dict[tuple[str, str], tuple[Coverage, int | None]]:
        """(coverage, time of the oldest bar) of every cached series, by (symbol, series key):
        a symbol listed after 2016 is covered from 2016 and has its first bar later."""
        return self._cache.depths()

    def clear_cache(self, used: Iterable[str] = ()) -> int:
        """Settings > Storage's *Clear the bars cache* (DEF5): every series that can be
        downloaded again, kept aside for :meth:`undo_clear`; the bars moved. The daily bars of a
        symbol ``used`` that the universe no longer knows stay."""
        now = int(self._clock())
        keep: dict[str, int] = {}
        for base, days in INTRADAY_MAX_DAYS.items():
            keep[series_key(base)] = keep[series_key(base, True)] = now - days * SECONDS_PER_DAY
        unlisted: set[str] = set()
        for symbol in used:
            try:
                self.resolve(symbol)
            except SymbolNotFoundError:
                unlisted.add(symbol)
        return self._cache.clear(keep, unlisted)

    def undo_clear(self) -> int:
        """Put the last clear's bars back (none after a restart); the bars back."""
        return self._cache.undo_clear()

    def can_undo_clear(self) -> bool:
        return self._cache.can_undo()

    def has_intraday(self, info: SymbolInfo, base: Interval) -> bool:
        """Whether ``base`` bars of ``info`` can be read: a provider serves them, or (a cache-only
        service has no providers) the cache holds them. Told apart from a provider that failed,
        which is a 503 of ``get_bars``."""
        return (
            any(p.supports_intraday(info, base) for p in self._providers)
            or self.coverage(info, base) is not None
        )

    def backfills(self, info: SymbolInfo, base: Interval) -> bool:
        """Whether a provider serves ``base`` bars of ``info`` back to 2016 (Alpaca's SIP): the
        backfill queue's symbols, and the ones the daily collector leaves to it (E1)."""
        return base.is_intraday and any(
            p.id == AlpacaProvider.id and p.supports_intraday(info, base) for p in self._providers
        )

    def take_from_backfilled(self, info: SymbolInfo, base: Interval) -> bool:
        """Replace a cached series another provider filled by the backfilling provider's, now
        (the backfill queue: with Yahoo ahead of Alpaca in ``DATA_PROVIDERS`` a series' first
        download is Yahoo's short window, and only Alpaca's goes back to 2016). False when it
        is Alpaca's already, or Alpaca is off or fails."""
        key = series_key(base)
        with self._lock_for(f"{info.symbol}|{key}"):
            coverage = self._cache.coverage(info.symbol, key)
            if coverage is None:
                return False
            switched = self._switch_to_alpaca(
                info, base, coverage.source, self._today(), self._clock()
            )
            return switched is not None

    def extendable(self, coverage: Coverage | None) -> bool:
        """Whether older bars of a cached series can still be downloaded."""
        return self._extendable(coverage)

    def paused(self, info: SymbolInfo, base: Interval) -> bool:
        """Whether every provider of ``base`` bars of ``info`` is paused after repeated failures:
        the backfill queue waits then, so its retries do not keep the chart's provider closed."""
        serving = [
            p
            for p in self._providers
            if (p.supports_intraday(info, base) if base.is_intraday else p.supports(info))
        ]
        return bool(serving) and not any(self._breakers[p.id].allow() for p in serving)

    def daily(self, info: SymbolInfo) -> CachedBars:
        """Return the cached daily history, downloading or refreshing it when needed."""
        return self.history(info, Interval.D1)

    def daily_since(self, info: SymbolInfo, close: float) -> CachedBars:
        """The daily history as it was read at ``close`` (epoch seconds) or later, whatever its TTL;
        else ``daily``: hundreds of symbols are not read again with every run on them (ADR 0287)."""
        key = series_key(Interval.D1)
        coverage = self._cache.coverage(info.symbol, key)
        if coverage is None or coverage.fetched_at < close:
            return self.daily(info)
        bars = self._cache.read(info.symbol, key)
        return CachedBars(bars, coverage.source, stale=False, fetched_at=coverage.fetched_at)

    def read_daily(self, info: SymbolInfo, read: DailyReader) -> CachedBars | None:
        """The daily history with no download: through ``read`` (the backfill queue's cached one,
        E1), but for a synthetic symbol's, which is computed, and a pair's, computed from its
        legs' cached bars. None while some are not here yet."""
        if is_pair(info):
            return self._pair_history(info, Interval.D1, read)
        return self.daily(info) if is_synthetic(info) else read(info)

    def history(
        self,
        info: SymbolInfo,
        base: Interval,
        extended: bool = False,
        fresh_after: float | None = None,
    ) -> CachedBars:
        """The cached series of ``base``; ``extended``: the separate series with the extended
        hours (US stocks and ETFs, 1m and 5m, ADR 0045); ``fresh_after`` (epoch seconds): a
        series fetched before it is refreshed, whatever its TTL (a live account's bar closed)."""
        if base not in BASE_INTERVALS:
            raise ValueError(f"{base} is not a base interval")
        if is_pair(info):
            return self._pair_history(info, base)
        if is_synthetic(info):
            return self._synthetic_history(info, base)
        with self._lock_for(f"{info.symbol}|{series_key(base, extended)}"):
            if base is Interval.SEC1:
                return self._ensure_seconds(info)
            return self._ensure(info, base, extended, fresh_after)

    def research_daily(
        self,
        info: SymbolInfo,
        since: date,
        fallback: Callable[[SymbolInfo, date, date], BarFrame] | None = None,
        after: int = 0,
    ) -> CachedBars:
        """A research symbol's daily bars from ``since`` (QB4, ADR 0148), read once a day and
        again when fetched before ``after`` (a close, UTC seconds; QB-D8): the
        provider chain's, else ``fallback``'s (Alpaca's, adjusted for splits and dividends, for a
        past member that Yahoo no longer lists), stored as that source's. A series that starts
        after ``since`` (the first year moved earlier) is downloaded again in full; one from
        ``fallback`` is refreshed by it only. Raises NoDataError when no one has any."""
        key = series_key(Interval.D1)
        lock = self._lock_for(f"{info.symbol}|{key}")
        with lock:
            coverage = self._cache.coverage(info.symbol, key)
            today = self._today()
            whole = coverage is not None and ts_to_date(coverage.start_ts) <= since
            if coverage is not None and whole:
                fetched = int(coverage.fetched_at)
                fresh = ts_to_date(fetched) >= today and fetched >= after
                if fresh or (coverage.source == AlpacaProvider.id and fallback is None):
                    frame = self._cache.read(info.symbol, key)
                    return CachedBars(
                        frame, coverage.source, stale=not fresh, fetched_at=coverage.fetched_at
                    )
        if coverage is not None and whole and coverage.source != AlpacaProvider.id:
            return self.history(info, Interval.D1, fresh_after=after or None)  # the tail
        with lock:
            frame: BarFrame | None = None
            source = AlpacaProvider.id
            if coverage is None or coverage.source != AlpacaProvider.id:
                try:
                    result = self._fetch(info, Interval.D1, since, today, require_data=True)
                    frame, source = result.frame, result.source
                except NoDataError:
                    if fallback is None:
                        raise
            if frame is None:
                if fallback is None:
                    raise DataUnavailableError(
                        f"No 1d data for {info.symbol}: its bars come from Alpaca, not set up"
                    )
                try:
                    frame, _ = validate_bars(fallback(info, since, today), symbol=info.symbol)
                except ProviderError as exc:
                    raise DataUnavailableError(f"No 1d data for {info.symbol}: {exc}") from exc
                if len(frame) == 0:
                    if coverage is not None:  # nothing new: the bars kept are still its own
                        frame = self._cache.read(info.symbol, key)
                        return CachedBars(
                            frame, coverage.source, stale=True, fetched_at=coverage.fetched_at
                        )
                    raise NoDataError(f"No 1d data for {info.symbol}: no provider has its bars")
            now = self._clock()
            self._cache.store(
                info.symbol,
                key,
                frame,
                covered_start_ts=date_to_ts(since),
                covered_end_ts=date_to_ts(today),
                fetched_at=now,
                source=source,
                replace_all=True,
            )
            return CachedBars(
                self._cache.read(info.symbol, key), source, stale=False, fetched_at=now
            )

    # ------------------------------------------------------------------ bars to the second

    def series_status(self, info: SymbolInfo) -> list[SeriesStatus]:
        """Every cached series of ``info``, read from the cache only (nothing is downloaded)."""
        out: list[SeriesStatus] = []
        now = self._clock()
        for base, ext in STATUS_SERIES:
            key = series_key(base, ext)
            coverage = self._cache.coverage(info.symbol, key)
            if coverage is None:
                continue
            bars, first, last = self._cache.stats(info.symbol, key)
            ttl = self._ttl(base)
            limited = base in INTRADAY_MAX_DAYS and coverage.source != AlpacaProvider.id
            open_, unpriced = None, None
            calendar = open_days(info) if (base, ext) == (Interval.D1, False) else None
            if calendar is not None:
                days = self._cache.read(info.symbol, key).time // SECONDS_PER_DAY
                open_, unpriced = unpriced_days(calendar, days)
            out.append(
                SeriesStatus(
                    key=key,
                    source=coverage.source,
                    bars=bars,
                    first=first,
                    last=last,
                    covered_from=ts_to_date(coverage.start_ts),
                    covered_to=ts_to_date(coverage.end_ts),
                    fetched_at=coverage.fetched_at,
                    stale=now - coverage.fetched_at >= ttl,
                    window_days=INTRADAY_MAX_DAYS[base] + 1 if limited else None,
                    more_on_scroll=self._extendable(coverage),
                    open_days=open_,
                    unpriced_days=unpriced,
                )
            )
        return out

    def yahoo_window(self, info: SymbolInfo, base: Interval) -> BarFrame:
        """Yahoo's whole window of ``base`` bars (the scoreboard's reference), never cached, through
        the same breaker and backoff as every download. Raises DataUnavailableError."""
        today = self._today()
        start = today - timedelta(days=INTRADAY_MAX_DAYS[base])
        return self._fetch(info, base, start, today, require_data=True, only=YahooProvider.id).frame

    def yahoo_actions(
        self, info: SymbolInfo, start: date, end: date
    ) -> tuple[list[Event], date | None]:
        """Yahoo's dividends and splits of ``info`` (the corporate-actions check, ADR 0061),
        through Yahoo's breaker and backoff, never cached here. Raises DataUnavailableError."""
        yahoo = next((p for p in self._providers if isinstance(p, YahooProvider)), None)
        if yahoo is None:
            raise DataUnavailableError("Yahoo is not in DATA_PROVIDERS")
        breaker = self._breakers[yahoo.id]
        if not breaker.allow():
            raise DataUnavailableError("Yahoo is paused after repeated failures")
        try:
            found = retry_with_backoff(
                lambda: yahoo.fetch_actions(info, start, end),
                retry_on=(RateLimitedError,),
                attempts=3,
                sleep=self._retry_sleep,
            )
        except ProviderError as exc:
            breaker.record_failure()
            raise DataUnavailableError(
                f"Yahoo's corporate actions for {info.symbol}: {exc}"
            ) from exc
        breaker.record_success()
        return found

    def has_extended_hours(self, info: SymbolInfo) -> bool:
        """Whether ``info`` trades outside the regular session in ChartLab: a US stock or ETF,
        with a provider that serves the extended hours."""
        return (
            info.type in {"stock", "etf"}
            and calendar_for(info) == "nyse"
            and any(
                isinstance(p, ExtendedSource) and p.supports_intraday(info, Interval.MIN1)
                for p in self._providers
            )
        )

    def has_seconds(self, info: SymbolInfo) -> bool:
        """Whether ``info`` has bars to the second (a provider builds them from trades)."""
        try:
            self._seconds_source(info)
        except IntervalUnavailableError:
            return False
        return True

    def _seconds_source(self, info: SymbolInfo) -> SecondsSource:
        for provider in self._providers:
            if isinstance(provider, SecondsSource) and provider.supports_intraday(
                info, Interval.SEC1
            ):
                return provider
        raise IntervalUnavailableError(
            f"{info.symbol}: bars to the second are built from Alpaca's trades (US stocks and "
            "ETFs) or quotes (crypto), with alpaca in DATA_PROVIDERS"
        )

    def _ensure_seconds(self, info: SymbolInfo) -> CachedBars:
        """1s bars: the newest half hour SIP serves on the first request (``SECONDS_WINDOW_S``),
        then only the trades since the last cached second (once a minute), never through
        ``_ensure``'s day-based refresh.

        The series runs from its oldest second to the newest without a gap. A cache of an older
        session, or last refreshed more than a half hour ago, starts again from the newest half
        hour (older ones load again on scrolling back) rather than download the whole gap; a quiet
        newest half hour walks back to one with trades. The free plan's 15 minutes stay empty
        until A3.
        """
        coverage = self._cache.coverage(info.symbol, Interval.SEC1)
        now = self._clock()
        if coverage is not None and now - coverage.fetched_at < self._minute_ttl():
            return CachedBars(
                self._cache.read(info.symbol, Interval.SEC1),
                coverage.source,
                stale=False,
                fetched_at=coverage.fetched_at,
            )
        try:
            source = self._seconds_source(info)
        except IntervalUnavailableError as exc:
            if coverage is None:
                raise
            return self._stale_seconds(info, coverage, exc.detail)
        day, open_, close = _newest_session(info, now)
        cached = self._cache.read(info.symbol, Interval.SEC1) if coverage else BarFrame.empty()
        behind = (
            coverage is None
            or int(coverage.end_ts) // SECONDS_PER_DAY != day
            or now - coverage.fetched_at > SECONDS_WINDOW_S
        )
        newest = min(close, int(now) - delay_of(info)) - SECONDS_WINDOW_S
        newest = max(open_, newest - newest % 30)  # on the 30 s grid: the first 5s-30s bar is whole
        since = int(cached.time[-1]) + 1 if not behind and len(cached) else newest
        breaker = self._breakers[source.id]
        paused = not breaker.allow()
        try:
            if paused:
                raise ProviderError("paused after repeated failures")
            frame, _ = validate_bars(source.fetch_seconds(info, since, close), symbol=info.symbol)
            breaker.record_success()
        except ProviderError as exc:
            if not paused:  # a skipped call is no new failure (it would re-open the breaker)
                breaker.record_failure()
            if coverage is None:
                raise DataUnavailableError(f"No 1s data for {info.symbol}: {exc}") from exc
            return self._stale_seconds(info, coverage, str(exc))
        self._cache.store(
            info.symbol,
            Interval.SEC1,
            frame,
            covered_start_ts=since if behind or coverage is None else int(coverage.start_ts),
            covered_end_ts=day * SECONDS_PER_DAY,
            fetched_at=now,
            source=source.id,
            replace_all=behind,
        )
        if behind and not len(frame):
            self._seconds_back_to_trades(info)
        return CachedBars(
            self._cache.read(info.symbol, Interval.SEC1), source.id, stale=False, fetched_at=now
        )

    def _seconds_back_to_trades(self, info: SymbolInfo) -> None:
        """Older half hours, a session at most, until one holds trades (a quiet symbol's chart
        would otherwise open empty, with no bar to scroll back from)."""
        for _ in range(SECONDS_WINDOWS_PER_PAGE):
            coverage = self._cache.coverage(info.symbol, Interval.SEC1)
            if coverage is None or not self._extendable(coverage):
                return
            try:
                if not self._extend_seconds_back(info, coverage):
                    return
            except DataUnavailableError:
                return  # the chart opens empty; the next refresh tries again
            if self._cache.stats(info.symbol, Interval.SEC1)[0]:
                return

    def _stale_seconds(self, info: SymbolInfo, coverage: Coverage, reason: str) -> CachedBars:
        return CachedBars(
            self._cache.read(info.symbol, Interval.SEC1),
            coverage.source,
            stale=True,
            fetched_at=coverage.fetched_at,
            warnings=(f"Serving cached data; refresh failed: {reason}",),
        )

    def _extend_seconds_back(self, info: SymbolInfo, coverage: Coverage) -> bool:
        """The half hour before the oldest cached second (scrolling back a 1s chart): earlier in
        its session, or the last half hour of the session before."""
        days, opens, closes = hours_of(info)
        oldest = int(coverage.start_ts)
        i = int(np.searchsorted(opens, oldest)) - 1  # the newest session that opened before it
        if i < 0 or days[i] < date_to_ts(history_start(info)) // SECONDS_PER_DAY:
            return False
        end = min(oldest, int(closes[i])) - 1  # the last regular second before it
        start = max(int(opens[i]), end + 1 - SECONDS_WINDOW_S)
        try:
            raw = self._seconds_source(info).fetch_seconds(info, start, end)
        except (ProviderError, IntervalUnavailableError) as exc:
            raise DataUnavailableError(f"No older 1s data for {info.symbol}: {exc}") from exc
        self._cache.store(
            info.symbol,
            Interval.SEC1,
            validate_bars(raw, symbol=info.symbol)[0],
            covered_start_ts=start,
            covered_end_ts=coverage.end_ts,
            fetched_at=coverage.fetched_at,
            source=coverage.source,
        )
        return True

    def _synthetic_history(self, info: SymbolInfo, base: Interval) -> CachedBars:
        """Generated on every call: no cache, no refresh, nothing stale."""
        provider = self._synthetic
        if provider is None or (base.is_intraday and not provider.supports_intraday(info, base)):
            raise IntervalUnavailableError(
                f"{info.symbol} is synthetic: it has 1h, 4h, 1D, 1W and 1M bars, no minute bars"
            )
        today = self._today()
        try:
            frame, stale, warnings = provider.generate(info, base, HISTORY_START, today)
        except ProviderError as exc:
            raise DataUnavailableError(str(exc)) from exc
        return CachedBars(
            frame, provider.id, stale=stale, fetched_at=self._clock(), warnings=warnings
        )

    def _pair_legs(self, info: SymbolInfo) -> tuple[PairDefinition, SymbolInfo, SymbolInfo]:
        if self._synthetic is None:
            raise DataUnavailableError(f"{info.display}: no synthetic symbols here")
        definition = self._synthetic.pair(info)
        return definition, self.resolve(definition.a), self.resolve(definition.b)

    def _pair_frame(
        self, definition: PairDefinition, a: BarFrame, b: BarFrame, days: tuple[IntArray, IntArray]
    ) -> BarFrame:
        """The pair of the legs' bars, the shekel leg first put in dollars (``days``: each leg's
        bars' days, for the rate before them)."""
        if definition.dollars is not None:
            if self.usd_ils is None:
                raise DataUnavailableError("No dollar rate here to convert a shekel leg")
            rate = self.usd_ils()
            if definition.dollars == "a":
                a = in_dollars(a, days[0], rate)
            else:
                b = in_dollars(b, days[1], rate)
        return pair_bars(a, b, definition.op)

    @overload
    def _pair_history(self, info: SymbolInfo, base: Interval) -> CachedBars: ...
    @overload
    def _pair_history(
        self, info: SymbolInfo, base: Interval, read: DailyReader
    ) -> CachedBars | None: ...
    def _pair_history(
        self, info: SymbolInfo, base: Interval, read: DailyReader | None = None
    ) -> CachedBars | None:
        """A pair's series of ``base`` from its legs' (``adj_close`` is the pair of their adjusted
        closes, so the quotes read it as any symbol's); built on every call, never cached.
        ``read``: the legs' daily bars from it (the quotes', E1), None while a leg has none.
        shortcut: a shekel leg's rate is still read through ``daily``, which may download it;
        give ``usd_ils`` the reader if a quote is ever seen waiting on it."""
        definition, a_info, b_info = self._pair_legs(info)
        a, b = (self.history(leg, base) if read is None else read(leg) for leg in (a_info, b_info))
        if a is None or b is None:
            return None
        days = (a.frame.time // SECONDS_PER_DAY, b.frame.time // SECONDS_PER_DAY)
        return CachedBars(
            self._pair_frame(definition, a.frame, b.frame, days),
            "pair",
            stale=a.stale or b.stale,
            fetched_at=min(a.fetched_at, b.fetched_at),
            warnings=_leg_warnings((a_info, a.warnings), (b_info, b.warnings)),
        )

    def _pair_bars(
        self,
        info: SymbolInfo,
        interval: Interval,
        adjusted: bool,
        start: date | None,
        end: date | None,
        until: date | None,
        limit: int,
        before: int | None,
        transform: Transform,
        positive: bool,
        load_older: bool,
    ) -> BarsResult:
        """A pair's bars: its legs' (adjusted or not, cut at ``until``, older ones downloaded with
        ``load_older``) joined, then resampled (daily and longer: from the daily pair),
        transformed and windowed as any symbol's."""
        if interval.is_seconds:
            raise IntervalUnavailableError(f"{info.display} is a pair: 1m bars at the finest")
        definition, a_info, b_info = self._pair_legs(info)
        leg_interval = interval if interval.is_intraday else Interval.D1
        if load_older and before is not None and interval.is_intraday:
            for leg in (a_info, b_info):  # a page of each leg, as on its own chart
                self._load_older(leg, interval, self.history(leg, interval.base), before, limit)
        a, b = (
            self.get_bars(
                leg.symbol,
                leg_interval,
                adjusted=adjusted,
                until=until,
                limit=_ALL_BARS,
            )
            for leg in (a_info, b_info)
        )
        days_a, days_b = (
            r.frame.session if r.frame.session is not None else r.frame.time // SECONDS_PER_DAY
            for r in (a, b)
        )
        frame = self._pair_frame(definition, a.frame, b.frame, (days_a, days_b))
        if not interval.is_intraday:
            frame = resample(frame, interval)
        frame = apply_transform(frame, transform)
        sessions = frame.session if frame.session is not None else frame.time // SECONDS_PER_DAY
        history_start = int(frame.time[0]) if len(frame) else None
        frame, has_more_before = _window(frame, sessions, start, end, limit, before)
        if positive and bool(np.any((frame.open <= 0) | (frame.close <= 0))):
            raise PairNotPositiveError(
                f"{info.display} has bars at or below zero: this needs a positive price (a"
                " spread can be drawn, given indicators, compared and alerted on)"
            )
        return BarsResult(
            symbol=info,
            interval=interval,
            adjusted=a.adjusted and b.adjusted,
            frame=frame,
            has_more_before=has_more_before,
            source="pair",
            stale=a.stale or b.stale,
            warnings=_leg_warnings((a_info, a.warnings), (b_info, b.warnings)),
            history_start=history_start,
        )

    def _lock_for(self, key: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(key, threading.Lock())

    def _first_start(self, provider_id: str, base: Interval, today: date) -> date:
        """Oldest session date of a series' first download from ``provider_id``."""
        if not base.is_intraday or not self._provider_limits:
            return HISTORY_START
        if provider_id == AlpacaProvider.id:
            return alpaca_first_start(base, today)
        return today - timedelta(days=INTRADAY_MAX_DAYS[base])

    def _oldest_start(self, provider_id: str, base: Interval, today: date) -> date:
        """Oldest session date ``provider_id`` serves: a refresh never asks before it."""
        if base.is_intraday and self._provider_limits and provider_id == AlpacaProvider.id:
            return ALPACA_HISTORY_START
        return self._first_start(provider_id, base, today)

    def _extendable(self, coverage: Coverage | None) -> bool:
        """Whether older bars of a cached intraday series can still be downloaded (Alpaca: back
        to 2016, chunk by chunk); Yahoo's window ends where it ends."""
        return (
            coverage is not None
            and self._provider_limits
            and coverage.source == AlpacaProvider.id
            and ts_to_date(coverage.start_ts) > ALPACA_HISTORY_START
        )

    def _ensure(
        self, info: SymbolInfo, base: Interval, ext: bool = False, fresh_after: float | None = None
    ) -> CachedBars:
        key = series_key(base, ext)
        coverage = self._cache.coverage(info.symbol, key)
        now = self._clock()
        ttl = self._ttl(base)
        if (
            coverage is not None
            and now - coverage.fetched_at < ttl
            and coverage.fetched_at >= (fresh_after or 0)
        ):
            return CachedBars(
                self._cache.read(info.symbol, key),
                coverage.source,
                stale=False,
                fetched_at=coverage.fetched_at,
            )

        today = self._today()
        if coverage is not None and base.is_intraday:
            switched = self._switch_to_alpaca(info, base, coverage.source, today, now, ext)
            if switched is not None:
                return switched
        # An intraday series is refreshed by its own provider only: sources are never spliced
        # (ADR 0042). Daily bars keep the provider chain (Yahoo, then Tiingo).
        only = coverage.source if coverage is not None and base.is_intraday else None
        full = coverage is None
        start = (
            None
            if coverage is None
            else max(
                min(ts_to_date(coverage.end_ts), today) - timedelta(days=self._tail_days[base]),
                self._oldest_start(coverage.source, base, today),
            )
        )
        try:
            result = self._fetch(info, base, start, today, require_data=full, only=only, ext=ext)
            if coverage is not None:
                cached = self._cache.read(info.symbol, key)
                ratio = overlap_ratio(cached, result.frame)
                corrected = (
                    base.is_intraday and ratio is not None and abs(ratio - 1.0) < SPLIT_MIN_CHANGE
                )
                if not corrected and not overlap_consistent(cached, result.frame):
                    result = self._fetch(
                        info, base, None, today, require_data=True, only=only, ext=ext
                    )
                    kept = rescaled_before(cached, result.frame) if base.is_intraday else None
                    if kept is not None and len(kept):
                        result.frame = BarFrame.concat([kept, result.frame])
                        start = ts_to_date(coverage.start_ts)
                    else:
                        start = None
                    result.warnings.append(
                        f"{info.symbol}: adjustment changed (split or dividend), "
                        f"full {base} history re-downloaded"
                    )
                    full = True
        except DataUnavailableError as exc:
            if coverage is None:
                raise
            return CachedBars(
                self._cache.read(info.symbol, key),
                coverage.source,
                stale=True,
                fetched_at=coverage.fetched_at,
                warnings=(f"Serving cached data; refresh failed: {exc.detail}",),
            )

        self._cache.store(
            info.symbol,
            key,
            result.frame,
            covered_start_ts=date_to_ts(
                start if start is not None else self._first_start(result.source, base, today)
            ),
            covered_end_ts=date_to_ts(today),
            fetched_at=now,
            source=result.source,
            replace_all=full,
        )
        return CachedBars(
            self._cache.read(info.symbol, key),
            result.source,
            stale=False,
            fetched_at=now,
            warnings=tuple(result.warnings),
        )

    def _switch_to_alpaca(
        self,
        info: SymbolInfo,
        base: Interval,
        source: str,
        today: date,
        now: float,
        ext: bool = False,
    ) -> CachedBars | None:
        """Replace a series another provider collected once Alpaca serves the symbol.

        The user chose (ADR 0042) to drop the Yahoo-collected bars rather than keep or splice
        them: SIP covers the same days and more. None while Alpaca is off or fails: the old series
        keeps being refreshed by its own provider.
        """
        key = series_key(base, ext)
        alpaca = next((p for p in self._providers if p.id == AlpacaProvider.id), None)
        if (
            source == AlpacaProvider.id
            or alpaca is None
            or not alpaca.supports_intraday(info, base)
        ):
            return None
        try:
            result = self._fetch(
                info, base, None, today, require_data=True, only=alpaca.id, ext=ext
            )
        except DataUnavailableError:
            return None
        self._cache.store(
            info.symbol,
            key,
            result.frame,
            covered_start_ts=date_to_ts(self._first_start(alpaca.id, base, today)),
            covered_end_ts=date_to_ts(today),
            fetched_at=now,
            source=alpaca.id,
            replace_all=True,
        )
        note = (
            f"{info.symbol} {base}: now from Alpaca (SIP); "
            f"the bars collected from {source} were dropped"
        )
        return CachedBars(
            self._cache.read(info.symbol, key),
            alpaca.id,
            stale=False,
            fetched_at=now,
            warnings=(*result.warnings, note),
        )

    def extend_back(self, info: SymbolInfo, base: Interval, ext: bool = False) -> bool:
        """Download the next older chunk of an Alpaca series (scrolling back, a backfill).

        Returns whether the series grew; False once it reaches 2016 or for other providers.
        Raises DataUnavailableError when Alpaca fails.
        """
        key = series_key(base, ext)
        with self._lock_for(f"{info.symbol}|{key}"):
            coverage = self._cache.coverage(info.symbol, key)
            if coverage is None or not self._extendable(coverage):
                return False
            if base is Interval.SEC1:
                return self._extend_seconds_back(info, coverage)
            oldest = ts_to_date(coverage.start_ts)
            start = max(ALPACA_HISTORY_START, oldest - timedelta(days=CHUNK_DAYS[base]))
            result = self._fetch(
                info,
                base,
                start,
                oldest - timedelta(days=1),
                require_data=False,
                only=coverage.source,
                ext=ext,
            )
            self._cache.store(
                info.symbol,
                key,
                result.frame,
                covered_start_ts=date_to_ts(start),
                covered_end_ts=coverage.end_ts,
                fetched_at=coverage.fetched_at,  # older bars do not refresh the newest ones
                source=coverage.source,
            )
            return True

    def backfill(self, info: SymbolInfo, base: Interval, since: date) -> int:
        """Extend a series back to ``since`` (an Alpaca series; ``collect --backfill``). Returns
        the number of chunks downloaded."""
        self.history(info, base)
        chunks = 0
        while True:
            coverage = self._cache.coverage(info.symbol, base)
            if coverage is None or ts_to_date(coverage.start_ts) <= since:
                return chunks
            if not self.extend_back(info, base):
                return chunks
            chunks += 1

    def _fetch(
        self,
        info: SymbolInfo,
        base: Interval,
        start: date | None,
        end: date,
        *,
        require_data: bool,
        only: str | None = None,
        ext: bool = False,
    ) -> _FetchResult:
        """Try each provider in order (only ``only`` when given); validate the first usable
        answer. ``start`` None asks each provider for its first download window; ``ext`` asks
        for the extended hours too (providers that serve them)."""
        errors: list[str] = []
        failed = False  # a provider failed or was paused: not a plain "no one has bars"
        for provider in self._providers:
            if only is not None and provider.id != only:
                continue
            if not (
                provider.supports_intraday(info, base)
                if base.is_intraday
                else provider.supports(info)
            ) or (ext and not isinstance(provider, ExtendedSource)):
                continue
            breaker = self._breakers[provider.id]
            if not breaker.allow():
                errors.append(f"{provider.id}: paused after repeated failures")
                failed = True
                continue
            first = start if start is not None else self._first_start(provider.id, base, end)
            try:
                raw = retry_with_backoff(
                    lambda p=provider, first=first: (
                        p.fetch_extended(info, base, first, end)
                        if ext and isinstance(p, ExtendedSource)
                        else p.fetch_intraday(info, base, first, end)
                        if base.is_intraday
                        else p.fetch_daily(info, first, end)
                    ),
                    retry_on=(RateLimitedError,),
                    attempts=3,
                    sleep=self._retry_sleep,
                )
            except ProviderError as exc:
                breaker.record_failure()
                errors.append(f"{provider.id}: {exc}")
                failed = True
                continue
            clean, report = validate_bars(raw, symbol=info.symbol)
            if require_data and len(clean) == 0:
                errors.append(f"{provider.id}: returned no data")
                continue
            breaker.record_success()
            return _FetchResult(clean, provider.id, list(report.warnings))
        if only is not None and self._providers and only not in self.provider_ids:
            errors.append(f"this series comes from {only}, which is not in DATA_PROVIDERS")
        detail = "; ".join(errors) or f"no provider has {base} bars for {info.symbol}"
        error = DataUnavailableError if failed or not errors else NoDataError
        raise error(f"No {base} data for {info.symbol}: {detail}")

    # ------------------------------------------------------------------ public queries

    def get_bars(
        self,
        symbol: str,
        interval: Interval,
        *,
        adjusted: bool = True,
        start: date | None = None,
        end: date | None = None,
        until: date | None = None,
        limit: int = 5000,
        before: int | None = None,
        transform: Transform = Transform.NONE,
        seconds: bool = False,
        load_older: bool = False,
        extended: bool = False,
        positive: bool = True,
    ) -> BarsResult:
        """Bars for the API. ``until`` (replay cursor) is applied before anything else.

        ``positive``: a spread (LP7) with a bar at or below zero is refused
        (:class:`PairNotPositiveError`); the chart, the indicators and the alerts pass False.

        ``load_older`` (the chart scrolling back, ``/api/bars``): an Alpaca series downloads older
        chunks until ``limit`` bars exist before ``before``; other callers read the cache only.

        ``extended``: the extended hours too (04:00-20:00 New York; US stocks and ETFs, 1m to
        30m, ADR 0045), with each session's regular hours in ``regular_hours`` for the shading.

        Intervals under a minute need ``seconds=True``: only the chart and its indicators ask for
        them (an analysis over a day of 1s bars would mean little and cost a session of trades).

        ``before`` (UTC epoch seconds, exclusive) pages backwards: pass the time of the oldest bar
        already loaded. ``transform`` (e.g. Heikin Ashi) runs on the whole history before the
        window is cut, so every page agrees with a full-history computation.
        """
        info = self.resolve(symbol)
        if extended and (interval not in EXTENDED_INTERVALS or not self.has_extended_hours(info)):
            raise IntervalUnavailableError(
                f"Extended hours are for US stocks and ETFs from 1m to 30m, not {info.symbol} "
                f"{interval}"
            )
        if interval.is_seconds and not seconds:
            raise IntervalUnavailableError(
                f"{interval} bars are for the chart and its indicators only; pick 1m or longer"
            )
        if is_pair(info):
            return self._pair_bars(
                info,
                interval,
                adjusted,
                start,
                end,
                until,
                limit,
                before,
                transform,
                positive,
                load_older,
            )
        if interval.is_intraday:
            return self._intraday_bars(
                info,
                interval,
                adjusted,
                start,
                end,
                until,
                limit,
                before,
                transform,
                load_older,
                extended,
            )
        daily = self.daily(info)
        frame = daily.frame
        if until is not None:
            frame = frame.take(frame.time <= date_to_ts(until))
        if adjusted:
            frame = dividend_adjust(frame)
        frame = apply_transform(resample(frame, interval), transform)
        history_start = int(frame.time[0]) if len(frame) else None
        frame, has_more_before = _window(
            frame, frame.time // SECONDS_PER_DAY, start, end, limit, before
        )
        frame = self._attach(info, interval, frame, adjusted)
        return BarsResult(
            symbol=info,
            interval=interval,
            adjusted=adjusted,
            frame=frame,
            has_more_before=has_more_before,
            source=daily.source,
            stale=daily.stale,
            warnings=daily.warnings,
            history_start=history_start,
        )

    def _attach(
        self, info: SymbolInfo, interval: Interval, frame: BarFrame, adjusted: bool
    ) -> BarFrame:
        """``frame`` with what is stored beside its bars (E10, E9, E7, E8); the stored prices
        dividend-adjusted as the bars are when ``adjusted``."""
        for counter in (self.flow, self.news):
            if counter is not None:
                frame = counter.attach(info, interval, frame)
        dividends = self._dividends(info) if adjusted and info.type in DIVIDEND_TYPES else None
        for reader in (self.auctions, self.halts):
            if reader is not None:
                frame = reader.attach(info, interval, frame, dividends)
        return frame

    def _dividends(self, info: SymbolInfo) -> Dividends:
        """Each UTC day's dividend factor of ``info``: its daily bar's ``adj_close / close``
        (``app.data.adjust``), the daily bars read only when a reader asks."""

        def factors(days: IntArray) -> FloatArray:
            daily = self.daily(info).frame
            return daily_factor_per_session(days, daily.time, daily.adj_close / daily.close)

        return factors

    def _intraday_bars(
        self,
        info: SymbolInfo,
        interval: Interval,
        adjusted: bool,
        start: date | None,
        end: date | None,
        until: date | None,
        limit: int,
        before: int | None,
        transform: Transform,
        load_older: bool = False,
        extended: bool = False,
    ) -> BarsResult:
        base = self.history(info, interval.base, extended)
        if before is not None and load_older:
            base = self._load_older(info, interval, base, before, limit, extended)
        frame = base.frame
        warnings = list(base.warnings)
        alpaca = base.source == AlpacaProvider.id and self._provider_limits
        tail = BarFrame.empty()
        # A page of older bars needs no tail; a request up to the chart's last bar does (an
        # indicator's ``before``): that bar starts less than an interval before the last stored
        # one when it holds both (a 15m bar of SIP's 5m bars and Yahoo's).
        newest = len(frame) > 0 and (before is None or before > frame.time[-1] - interval.seconds)
        if alpaca and until is None and newest:
            tail = self._provisional_tail(info, interval.base, int(frame.time[-1]), extended)
            frame = BarFrame.concat([frame, tail])
        sessions = session_days(frame.time, info.timezone, info.session_start_minutes)
        coverage = self._cache.coverage(info.symbol, series_key(interval.base, extended))
        if extended and coverage is not None:
            # Winter: the oldest UTC day opens at 19:00 New York, the day before's last hour.
            keep = sessions >= int(coverage.start_ts) // SECONDS_PER_DAY
            frame, sessions = frame.take(keep), sessions[keep]
        if until is not None:
            keep = sessions <= date_to_ts(until) // SECONDS_PER_DAY
            frame, sessions = frame.take(keep), sessions[keep]
        applied = False
        if adjusted:
            frame, applied = self._adjust_intraday(info, frame, sessions, warnings)
        frame_sessions = sessions
        if interval is not interval.base:
            offsets = session_offsets(frame.time, info.timezone, info.session_start_minutes)
            # Extended hours: blocks on the 09:30 open's grid, not the first pre-market bar's.
            # Seconds: on the clock (the 09:30 grid), not the first cached second's (ADR 0059).
            grid = REGULAR_OPEN_S if extended or interval.is_seconds else None
            frame = resample_intraday(frame, sessions, interval, offsets, grid)
            if interval.is_seconds:  # a block's first trade may come after its start
                frame = replace(frame, time=frame.time - frame.time % interval.seconds)
            frame_sessions = session_days(frame.time, info.timezone, info.session_start_minutes)
        frame = apply_transform(frame, transform).with_session(frame_sessions)
        history_start = int(frame.time[0]) if len(frame) else None
        # The output bar holding the first tail bar (a 15m bar can mix SIP and Yahoo minutes).
        provisional_from = None
        if len(tail):
            first_tail = int(tail.time[0])
            holder = int(np.searchsorted(frame.time, first_tail, side="right")) - 1
            provisional_from = int(frame.time[max(0, holder)])
        frame, has_more_before = _window(frame, frame_sessions, start, end, limit, before)
        frame = self._attach(info, interval, frame, applied)
        if alpaca and self._extendable(coverage):
            has_more_before = True  # older chunks load on demand, back to 2016
        return BarsResult(
            symbol=info,
            interval=interval,
            adjusted=applied,
            frame=frame,
            has_more_before=has_more_before,
            source=base.source,
            stale=base.stale,
            warnings=tuple(warnings),
            history_start=history_start,
            provider_window_days=INTRADAY_MAX_DAYS[interval.base] + 1
            if self._provider_limits and not is_synthetic(info) and not alpaca
            else None,
            provisional_from=provisional_from,
            regular_hours=_regular_hours(frame.time) if extended else None,
        )

    def _load_older(
        self,
        info: SymbolInfo,
        interval: Interval,
        cached: CachedBars,
        before: int,
        limit: int,
        extended: bool = False,
    ) -> CachedBars:
        """Extend an Alpaca series back until ``limit`` bars of ``interval`` exist before
        ``before`` (a page of scrolling back), or its history starts; a few chunks at most."""
        need = limit * (interval.seconds // interval.base.seconds)
        have = int(np.searchsorted(cached.frame.time, before))
        # A 1s chart takes one half hour of trades per page, the first that has any.
        for _ in range(SECONDS_WINDOWS_PER_PAGE if interval.is_seconds else MAX_CHUNKS_PER_PAGE):
            if have >= need:
                break
            try:
                if not self.extend_back(info, interval.base, extended):
                    break
            except DataUnavailableError as exc:
                note = f"Older bars could not be loaded: {exc.detail}"
                return replace(cached, warnings=(*cached.warnings, note))
            cached = self.history(info, interval.base, extended)
            had, have = have, int(np.searchsorted(cached.frame.time, before))
            if interval.is_seconds and have > had:
                break
        return cached

    def _provisional_tail(
        self, info: SymbolInfo, base: Interval, last: int, extended: bool = False
    ) -> BarFrame:
        """Yahoo's bars after ``last`` while the session runs: the minutes SIP cannot give yet
        (the free plan's 15 minutes). Never stored; fetched at most once a minute per series.
        A coin's (E5) are Alpaca's own minutes, a minute behind, on ``base``'s UTC grid: its
        stored bars end at the last whole one, so the forming bar would otherwise hold only the
        live feed's last minutes."""
        if info.always_open:
            coin = next((p for p in self._providers if p.id == AlpacaProvider.id), None)
            if coin is None:
                return BarFrame.empty()

            def fetch(since: date, until: date) -> BarFrame:
                return _on_utc_grid(coin.fetch_intraday(info, Interval.MIN1, since, until), base)

        else:
            yahoo = next((p for p in self._providers if p.id == YahooProvider.id), None)
            if (
                yahoo is None
                or not yahoo.supports_intraday(info, base)  # Yahoo has no seconds: no tail
                or (extended and not isinstance(yahoo, ExtendedSource))
                or not _sip_behind(last, base.seconds, self._clock(), extended)
            ):
                return BarFrame.empty()

            def fetch(since: date, until: date) -> BarFrame:
                if extended and isinstance(yahoo, ExtendedSource):
                    return yahoo.fetch_extended(info, base, since, until)
                return yahoo.fetch_intraday(info, base, since, until)

        key = f"{info.symbol}|{series_key(base, extended)}"
        with self._lock_for(f"{key}|tail"):
            now = self._clock()
            hit = self._tails.get(key)
            if hit is None or now - hit[0] >= self._minute_ttl():
                today = self._today()
                try:
                    frame = validate_bars(
                        fetch(today - timedelta(days=1), today), symbol=info.symbol
                    )[0]
                except ProviderError:
                    frame = BarFrame.empty()
                hit = (now, frame)
                self._tails[key] = hit
        tail = hit[1].take(hit[1].time > last)
        after = last if info.always_open else None
        return self._live_over(tail, hit[0], info, base, extended, after=after)

    def _live_over(
        self,
        tail: BarFrame,
        fetched: float,
        info: SymbolInfo,
        base: Interval,
        extended: bool,
        *,
        after: int | None = None,
    ) -> BarFrame:
        """``tail`` (Yahoo's, read at ``fetched``) with the live feed's minutes laid over it (A3).

        A tail bar's high and low stretch to hold the IEX trades of its span, and its close is
        theirs when the last of them came after Yahoo was read. A bar Yahoo has not served yet is
        added from the IEX trades alone, without volume, until it does (IEX is one venue: its
        volume is not the market's). Without a tail nothing is added: live bars straight after
        SIP's last one would hide the 15 minutes between them; unless ``after`` is given (a coin,
        whose REST bars end a minute ago): bars from the live minutes after it, on the UTC clock.
        """
        if self._live is None or not (len(tail) or after is not None):
            return tail
        step = base.seconds
        # Hours start on the half hour, minutes on the minute; a coin's on the UTC clock.
        phase = int(tail.time[0]) % step if len(tail) else 0
        last = int(tail.time[-1]) if len(tail) else after
        high, low, close = tail.high.copy(), tail.low.copy(), tail.close.copy()
        new: dict[int, list[float]] = {}  # start -> open, high, low, close
        for m in self._live.minutes(info.symbol):
            if not (extended or m.regular):
                continue
            start = (m.time - phase) // step * step + phase
            i = int(np.searchsorted(tail.time, start))
            if i < len(tail) and tail.time[i] == start:
                high[i], low[i] = max(high[i], m.high), min(low[i], m.low)
                if m.arrived > fetched:
                    close[i] = m.close
            elif last is not None and start > last:
                bar = new.setdefault(start, [m.open, m.high, m.low, m.close])
                bar[1:] = max(bar[1], m.high), min(bar[2], m.low), m.close
        added = np.array(list(new.values()), dtype=np.float64).reshape(-1, 4)
        return BarFrame.from_columns(
            np.concatenate([tail.time, np.array(list(new), dtype=np.int64)]),
            np.concatenate([tail.open, added[:, 0]]),
            np.concatenate([high, added[:, 1]]),
            np.concatenate([low, added[:, 2]]),
            np.concatenate([close, added[:, 3]]),
            volume=np.concatenate([tail.volume, np.zeros(len(added))]),
        )

    def _adjust_intraday(
        self, info: SymbolInfo, frame: BarFrame, sessions: IntArray, warnings: list[str]
    ) -> tuple[BarFrame, bool]:
        """Dividend-adjust intraday bars with their session's daily factor (returns whether
        applied)."""
        if info.type not in DIVIDEND_TYPES:
            return frame, True  # no dividends: adjusted == raw
        try:
            daily = self.daily(info).frame
        except DataUnavailableError as exc:
            warnings.append(f"Dividend adjustment skipped (no daily bars): {exc.detail}")
            return frame, False
        factor = daily_factor_per_session(sessions, daily.time, daily.adj_close / daily.close)
        with_factor = BarFrame(
            frame.time,
            frame.open,
            frame.high,
            frame.low,
            frame.close,
            frame.close * factor,
            frame.volume,
        )
        return dividend_adjust(with_factor), True

    def quote(self, symbol: str, read: DailyReader | None = None) -> Quote:
        """Last close and change vs the previous session (never raises). ``read`` gives the daily
        bars instead of ``daily`` (the backfill queue's cached ones, E1); None from it: the
        symbol's download is queued (``pending``), as is the refresh of bars past their interval
        (they are served meanwhile, so the page asks again soon)."""
        info = self._universe.resolve(symbol)
        if info is None:
            return Quote(
                symbol=SymbolInfo(
                    symbol=symbol, display=symbol, name=symbol, type="stock", group="", exchange=""
                ),
                error="unknown symbol",
            )
        try:
            daily = self.daily(info) if read is None else self.read_daily(info, read)
        except ChartLabError as exc:  # also a pair's leg gone from the universe
            return Quote(symbol=info, error=exc.detail)
        if daily is None:
            return Quote(symbol=info, pending=True)
        frame = daily.frame
        if len(frame) == 0:
            return Quote(symbol=info, error="no data")
        last = float(frame.close[-1])
        # Bars are sorted by time: the 52-week window is a suffix (a view, no mask or copy).
        year = int(np.searchsorted(frame.time, int(frame.time[-1]) - YEAR_SECONDS))
        ranges = Quote(
            symbol=info,
            time=int(frame.time[-1]),
            last=last,
            source=daily.source,
            stale=daily.stale,
            pending=read is not None
            and not daily.stale
            and self._clock() - daily.fetched_at >= self._refresh_ttl(),
            spark=tuple(float(c) for c in frame.close[-SPARK_BARS:]),
            day_low=float(frame.low[-1]),
            day_high=float(frame.high[-1]),
            low_52w=float(frame.low[year:].min()),
            high_52w=float(frame.high[year:].max()),
        )
        if len(frame) == 1:
            return ranges
        previous = float(frame.close[-2])
        return replace(
            ranges,
            previous=previous,
            previous_time=int(frame.time[-2]),
            change=last - previous,
            change_pct=(last / previous - 1.0) * 100.0,
        )

    def quotes(self, symbols: Sequence[str], read: DailyReader | None = None) -> list[Quote]:
        """Quotes for many symbols, fetched in parallel (each provider rate-limits itself)."""
        with ThreadPoolExecutor(max_workers=QUOTE_WORKERS) as pool:
            return list(pool.map(self.quote, symbols, repeat(read)))


def _on_utc_grid(minutes: BarFrame, base: Interval) -> BarFrame:
    """1m bars as ``base`` bars on the UTC clock (a coin's hours start on the UTC hour)."""
    if not len(minutes):
        return minutes
    keys = minutes.time // base.seconds
    bars = aggregate(minutes, keys)
    first = np.concatenate(([True], keys[1:] != keys[:-1]))
    return replace(bars, time=keys[first] * base.seconds)


def _newest_session(info: SymbolInfo, now: float) -> tuple[int, int, int]:
    """(day number, open, close) of the newest session Alpaca serves ``info`` in at ``now``: an
    NYSE one that opened at least 16 minutes ago, or (crypto) a UTC day a minute ago."""
    days, opens, closes = hours_of(info)
    i = max(0, int(np.searchsorted(opens, now - delay_of(info), side="right")) - 1)
    return int(days[i]), int(opens[i]), int(closes[i])


def _sip_behind(last: int, step: int, now: float, extended: bool = False) -> bool:
    """Whether the session running at ``now`` has bars after ``last`` that SIP cannot serve yet:
    it has opened and the last cached bar (length ``step``) ended before :math:`\\min(now, close)`.
    With ``extended`` the session runs from 04:00 to 20:00 New York (the open minus 5.5 h, the
    regular close plus 4 h, which on a half day ends the after-hours at 17:00), past midnight UTC
    in winter: the session is the UTC day's or the one before."""
    days, opens, closes = nyse_hours()
    today = int(now) // SECONDS_PER_DAY
    i = int(np.searchsorted(days, today, side="right")) - 1  # the latest session up to today
    for k in (i, i - 1):
        if k < 0 or days[k] < today - 1:
            continue
        first = opens[k] - PRE_MARKET_S if extended else opens[k]
        end = closes[k] + AFTER_HOURS_S if extended else closes[k]
        if first <= now <= end:
            return bool(last + step < min(now, end))
    return False


def _regular_hours(times: IntArray) -> list[tuple[int, int]]:
    """(open, close) in UTC epoch seconds of the NYSE sessions the bars at ``times`` fall on (by
    New York date), so the chart can shade what lies outside them."""
    if len(times) == 0:
        return []
    days, opens, closes = nyse_hours()
    local = session_days(times, "America/New_York")
    i = np.searchsorted(days, np.unique(local))
    i = i[(i < len(days)) & (days[np.minimum(i, len(days) - 1)] == np.unique(local))]
    return [(int(opens[k]), int(closes[k])) for k in i]


def _window(
    frame: BarFrame,
    days: IntArray,
    start: date | None,
    end: date | None,
    limit: int,
    before: int | None = None,
) -> tuple[BarFrame, bool]:
    """Bars whose (session) day is in ``[start, end]`` and that start before ``before`` (UTC
    epoch seconds, exclusive), the newest ``limit`` of them.

    Also returns whether older bars exist (before ``start`` or cut by ``limit``).
    """
    keep = np.ones(len(frame), dtype=np.bool_)
    if before is not None:
        keep &= frame.time < before
    older = False
    if start is not None:
        after_start = days >= date_to_ts(start) // SECONDS_PER_DAY
        older = not bool(after_start.all())
        keep &= after_start
    if end is not None:
        keep &= days <= date_to_ts(end) // SECONDS_PER_DAY
    frame = frame.take(keep)
    if len(frame) > limit:
        older = True
        frame = frame.take(slice(len(frame) - limit, None))
    return frame, older


def _leg_warnings(*legs: tuple[SymbolInfo, tuple[str, ...]]) -> tuple[str, ...]:
    """A pair's warnings: each leg's, named."""
    return tuple(f"{info.display}: {w}" for info, warnings in legs for w in warnings)
