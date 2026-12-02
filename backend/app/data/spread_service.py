"""The spread pane's data (A2b, ADR 0055): the time-weighted spread of each bar to the second.

A chart asks for one five-minute chunk at a time (``CHUNK_S``, on the clock's grid, so a session's
open and close are chunk edges). A chunk not stored whole is downloaded from the quotes
(``AlpacaProvider.fetch_spread``), once per symbol at a time, and stored as per-second sums at the
day's prices; the chunk that reaches the free plan's 15-minute cut is stored but not marked whole,
so the next request takes it again. On the way out :math:`Q` is divided by the day's split factor
(``AlpacaProvider.day_factors``), so a later split never leaves stale cents in the cache. Bars of
5 to 30 seconds are the sums of their seconds.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Protocol, runtime_checkable

import numpy as np

from app.data.cache.spread_cache import SpreadCache
from app.data.providers.alpaca import delay_of
from app.data.providers.base import ProviderError
from app.data.quotes import SpreadSample, SpreadSums, spread_bars
from app.data.trading_calendar import hours_of
from app.errors import DataUnavailableError, IntervalUnavailableError
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

CHUNK_S = 300


@runtime_checkable
class SpreadSource(Protocol):
    """A provider of the spread sums of a range of one regular session (Alpaca)."""

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool: ...

    def fetch_spread(self, symbol: SymbolInfo, start: int, end: int) -> SpreadSums: ...

    def day_factors(self, symbol: SymbolInfo, days: IntArray) -> FloatArray: ...

    def spread_sample(self, symbol: SymbolInfo, at: int, span: int) -> SpreadSample: ...


class SpreadService:
    def __init__(
        self,
        providers: Sequence[object],
        cache: SpreadCache,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._sources = [p for p in providers if isinstance(p, SpreadSource)]
        self._cache = cache
        self._clock = clock
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def source(self, info: SymbolInfo) -> SpreadSource:
        for source in self._sources:
            if source.supports_intraday(info, Interval.SEC1):
                return source
        raise IntervalUnavailableError(
            f"{info.symbol}: the spread comes from Alpaca's quotes, for US stocks, ETFs and "
            "crypto with alpaca in DATA_PROVIDERS"
        )

    def bars(
        self, info: SymbolInfo, interval: Interval, start: int, end: int
    ) -> tuple[IntArray, FloatArray, FloatArray]:
        """(bar start, cents, bps) of every ``interval`` bar from ``start`` to ``end`` (UTC epoch
        seconds, inclusive) inside a regular session (a coin's: every UTC day); the chunks not
        stored whole are downloaded first."""
        if not interval.is_seconds:
            raise IntervalUnavailableError(
                f"The spread pane shows bars of 1s to 30s, not {interval}"
            )
        source = self.source(info)
        _, opens, closes = hours_of(info)
        grid = np.arange(start // CHUNK_S * CHUNK_S, end + 1, CHUNK_S, dtype=np.int64)
        i = np.minimum(np.searchsorted(closes, grid, side="right"), len(closes) - 1)
        chunks = grid[(opens[i] <= grid) & (grid < closes[i])].tolist()  # in a regular session
        cut = int(self._clock()) - delay_of(info)
        try:
            with self._lock_for(info.symbol):
                for chunk in sorted(set(chunks) - self._cache.done(info.symbol, chunks)):
                    sums = source.fetch_spread(info, chunk, chunk + CHUNK_S - 1)
                    self._cache.store(info.symbol, sums, chunk if chunk + CHUNK_S <= cut else None)
            sums = self._cache.read(info.symbol, start, end)
            factor = source.day_factors(info, sums.second // SECONDS_PER_DAY)
        except ProviderError as exc:
            raise DataUnavailableError(f"No spread for {info.symbol}: {exc}") from exc
        return spread_bars(replace(sums, quoted=sums.quoted / factor), interval.seconds)

    def _lock_for(self, symbol: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(symbol, threading.Lock())
