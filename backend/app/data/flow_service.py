"""The order flow of the symbols the user marks (E10, ADR 0072): what is downloaded, and how a
bar reads it.

**What is downloaded.** For a marked symbol, the ``SESSIONS`` most recent regular sessions that
have closed (the close ``SIP_DELAY_S`` behind, as the free plan serves it), so every new session
joins them and nothing older is deleted. A session is downloaded in five-minute chunks
(``CHUNK_S``, on the clock's grid: a session's open and close are chunk edges), **in time order**:
the tick test of a chunk starts from the state the chunk before ended in, and from nothing at the
session's open. The newest session comes first. One chunk is one step of the backfill queue
(``app.data.backfill``), which calls ``step`` in the background, behind the charts.

**What is stored** is the per-minute sums of ``app.data.order_flow``, and which chunks are whole.
Never a trade or a quote. The sums are split-adjusted like the bars' volume: multiplied by the
split factor of their day, which is stored with them, and once a run of the app each stored day's
factor is read again, so a split since the download rescales what is stored.

**What a bar reads.** ``attach`` gives the intraday bars (a minute and longer) of a symbol with
stored order flow their buy, sell and unclassified volume: the sums of the minutes in
``[start, end)``, where a bar ends at the next bar's grid step or at its session's close. A bar
any of whose chunks is not stored whole is ``NaN``, and so is every bar of a symbol never marked:
a value is never made up. An unmarked symbol keeps what it has and gets nothing new.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Protocol, runtime_checkable

import numpy as np

from app.data.cache.flow_cache import FlowCache
from app.data.order_flow import Carry, FlowSums, flow_bars
from app.data.providers.alpaca import SIP_DELAY_S
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

CHUNK_S = 300
#: The most recent closed sessions a marked symbol's order flow covers (the user, 2026-12-01).
SESSIONS = 20
#: A stored minute: three sums, its time and the symbol in a clustered index (an estimate).
BYTES_PER_MINUTE = 64


@runtime_checkable
class FlowSource(Protocol):
    """A provider of the classified trades of a range of one regular session (Alpaca)."""

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool: ...

    def fetch_flow(
        self, symbol: SymbolInfo, start: int, end: int, carry: Carry
    ) -> tuple[FlowSums, Carry]: ...

    def day_factors(self, symbol: SymbolInfo, days: IntArray) -> FloatArray: ...


def recent_sessions(now: float) -> list[tuple[int, int]]:
    """(open, close) of the ``SESSIONS`` most recent closed sessions, the newest first."""
    _, opens, closes = nyse_hours()
    last = int(np.searchsorted(closes + SIP_DELAY_S, now, side="right"))
    first = max(last - SESSIONS, 0)
    return list(
        zip(opens[first:last].tolist()[::-1], closes[first:last].tolist()[::-1], strict=True)
    )


def next_session(now: float) -> float:
    """When the next session's trades and auctions can be downloaded: its close, the delay
    behind."""
    _, _, closes = nyse_hours()
    ready = closes + SIP_DELAY_S
    return float(ready[min(int(np.searchsorted(ready, now, side="right")), len(ready) - 1)])


def _missing(done: IntArray, sessions: list[tuple[int, int]]) -> list[int]:
    """How many chunks of each session are not among ``done`` (the stored chunks' starts)."""
    return [
        (closed - opened) // CHUNK_S
        - int(np.searchsorted(done, closed) - np.searchsorted(done, opened))
        for opened, closed in sessions
    ]


class FlowService:
    def __init__(
        self,
        providers: Sequence[object],
        cache: FlowCache,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._sources = [p for p in providers if isinstance(p, FlowSource)]
        self._cache = cache
        self._clock = clock
        self._rescaled: set[str] = set()  # the symbols whose stored days were checked this run

    def _source(self, info: SymbolInfo) -> FlowSource | None:
        if info.always_open:  # a coin's trades are too sparse to split its volume (E5)
            return None
        return next((s for s in self._sources if s.supports_intraday(info, Interval.SEC1)), None)

    def offered(self, info: SymbolInfo) -> bool:
        """Whether ``info``'s order flow can be downloaded (a provider serves its trades; not a
        coin's)."""
        return self._source(info) is not None

    def progress(self) -> tuple[dict[str, int], int]:
        """(the recent sessions stored whole, by symbol; the recent sessions there are). A
        symbol with none stored is not in the first."""
        sessions = recent_sessions(self._clock())
        if not sessions:
            return {}, 0
        stored = self._cache.done_by_symbol(sessions[-1][0], sessions[0][1])
        whole = {
            s: sum(left == 0 for left in _missing(done, sessions)) for s, done in stored.items()
        }
        return whole, len(sessions)

    def pending(self, symbol: str) -> tuple[int, Carry] | None:
        """The next chunk to download (its start) and the tick test's state it starts from; None
        when the recent sessions are all stored."""
        sessions = recent_sessions(self._clock())
        if not sessions:
            return None
        done = self._cache.done(symbol, sessions[-1][0], sessions[0][1])
        for (opened, closed), left in zip(sessions, _missing(done, sessions), strict=True):
            if left:
                # A session is stored in order: its first chunk not stored follows the stored.
                chunk = closed - CHUNK_S * left
                carry = Carry() if chunk == opened else self._cache.carry(symbol, chunk - CHUNK_S)
                return chunk, carry or Carry()
        return None

    def step(self, info: SymbolInfo) -> bool:
        """Download and store the next chunk of ``info``; False when none is left (or no
        provider serves its trades)."""
        source, pending = self._source(info), self.pending(info.symbol)
        if source is None or pending is None:
            return False
        self._rescale(source, info)
        chunk, carry = pending
        sums, carry = source.fetch_flow(info, chunk, chunk + CHUNK_S - 1, carry)
        factor = float(source.day_factors(info, np.array([chunk // SECONDS_PER_DAY]))[0])
        scaled = replace(
            sums, buy=sums.buy * factor, sell=sums.sell * factor, other=sums.other * factor
        )
        self._cache.store(info.symbol, scaled, chunk, carry, factor)
        return True

    def _rescale(self, source: FlowSource, info: SymbolInfo) -> None:
        """Once a run: a stored day whose split factor has changed since it was downloaded (a
        split after it) is brought to today's shares, as the bars' volume is."""
        if info.symbol in self._rescaled:
            return
        stored = self._cache.factors(info.symbol)
        days = np.array(sorted(stored), dtype=np.int64)
        for day, factor in zip(days.tolist(), source.day_factors(info, days).tolist(), strict=True):
            if factor != stored[day]:
                self._cache.rescale(info.symbol, day, factor / stored[day], factor)
        self._rescaled.add(info.symbol)

    def attach(self, info: SymbolInfo, interval: Interval, frame: BarFrame) -> BarFrame:
        """``frame`` (bars of ``interval``, in time order) with its order flow, when the symbol
        has any stored for these bars; else as it is."""
        if not len(frame) or not interval.is_intraday or interval.is_seconds:
            return frame
        start = frame.time
        _, opens, closes = nyse_hours()
        session = np.maximum(np.searchsorted(opens, start, side="right") - 1, 0)
        close = closes[session]
        # A regular bar ends at its session's close at the latest (a day's last 1h bar is half
        # an hour); a bar outside the regular hours is in no chunk, so it stays NaN.
        end = np.where(start < close, np.minimum(start + interval.seconds, close), start)
        first, last = int(start[0]) // CHUNK_S * CHUNK_S, int(end.max())
        done = self._cache.done(info.symbol, first, last)
        if not len(done):
            return frame
        sums = self._cache.read(info.symbol, first, last)
        return replace(frame, flow=flow_bars(sums, done, CHUNK_S, start, end))
