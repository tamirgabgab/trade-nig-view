"""The official auctions of every US stock and ETF (E7, ADR 0077): what is downloaded, and how a
bar reads it.

**What is downloaded.** Every session from 2016 (``HISTORY_START``) to the last one closed (the
free plan's delay behind, ``SIP_DELAY_S``): first the newest year, then each new day, and a year
further back a step until 2016. One step is one job of the backfill queue (``app.data.backfill``),
which runs it in the background like the daily bars, not only while the intraday backfill runs.
What is asked of a symbol is one unbroken span of days.

**What is stored** is each session's official open and close (``app.data.auctions``), split-
adjusted like the bars: divided (the sizes multiplied) by the split factor of their day, which is
stored with them; once a run of the app each stored day's factor is read again, so a split since
the download rescales them.

**What a bar reads.** ``attach`` gives the bars of a symbol with stored days their official
open and close (``app.data.auctions.place``); a day not stored stays ``NaN``. Dividend-adjusted bars
(``app.data.adjust``) get the prices times their day's dividend factor, as their own are.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from typing import Protocol, runtime_checkable

import numpy as np

from app.data.adjust import Dividends
from app.data.auctions import DayAuction, has_auctions, place
from app.data.cache.auction_cache import AuctionCache
from app.data.providers.alpaca import HISTORY_START, SIP_DELAY_S
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

YEAR_DAYS = 366
#: Day number of the first session asked (2016-01-01).
FIRST_DAY = (HISTORY_START - date(1970, 1, 1)).days
#: The longest a bar spans past its first day (a month), for the days ``attach`` reads.
SPAN_DAYS = 31


@runtime_checkable
class AuctionSource(Protocol):
    """A provider of the official auctions (Alpaca)."""

    def auctions(self, symbol: SymbolInfo, start: date, end: date) -> list[DayAuction]: ...

    def day_factors(self, symbol: SymbolInfo, days: IntArray) -> FloatArray: ...


def _date(day: int) -> date:
    return date(1970, 1, 1) + timedelta(days=day)


class AuctionService:
    def __init__(
        self,
        providers: Sequence[object],
        cache: AuctionCache,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._source = next((p for p in providers if isinstance(p, AuctionSource)), None)
        self._cache = cache
        self._clock = clock
        self._rescaled: set[str] = set()  # the symbols whose stored days were checked this run

    def offered(self, info: SymbolInfo) -> bool:
        """Whether ``info``'s auctions can be downloaded (a US stock or ETF with a known listing
        exchange, and a provider)."""
        return self._source is not None and has_auctions(info)

    def last_day(self) -> int:
        """The newest session whose closing auction can be asked (closed the delay ago)."""
        days, _, closes = nyse_hours()
        at = int(np.searchsorted(closes + SIP_DELAY_S, self._clock(), side="right")) - 1
        return int(days[max(at, 0)])

    def depths(self) -> dict[str, tuple[date, date | None, bool]]:
        """symbol -> (the first day asked, the oldest stored, whether 2016 to the last closed
        session are all asked), for the Backfill table."""
        last, oldest = self.last_day(), self._cache.oldest()
        return {
            s: (
                _date(a),
                None if s not in oldest else _date(oldest[s]),
                a <= FIRST_DAY <= b >= last,
            )
            for s, (a, b) in self._cache.spans().items()
        }

    def pending(self, symbol: str) -> tuple[int, int] | None:
        """The next days to ask (first, last), the newest first; None when 2016 to the last
        closed session are all asked."""
        last, span = self.last_day(), self._cache.spans().get(symbol)
        if span is None:
            return max(FIRST_DAY, last - YEAR_DAYS + 1), last
        first, done = span
        if done < last:
            return done + 1, min(last, done + YEAR_DAYS)
        if first > FIRST_DAY:
            return max(FIRST_DAY, first - YEAR_DAYS), first - 1
        return None

    def step(self, info: SymbolInfo) -> bool:
        """Download and store the next days of ``info``; False when none are left (or no
        provider has its auctions)."""
        pending = self.pending(info.symbol)
        if self._source is None or pending is None or not self.offered(info):
            return False
        self._rescale(self._source, info)
        first, last = pending
        days = self._source.auctions(info, _date(first), _date(last))
        factors = self._source.day_factors(info, np.array([a.day for a in days], dtype=np.int64))
        scaled = [a.scaled(f) for a, f in zip(days, factors.tolist(), strict=True)]
        self._cache.store(info.symbol, first, last, scaled, factors.tolist())
        return True

    def _rescale(self, source: AuctionSource, info: SymbolInfo) -> None:
        """Once a run: a stored day whose split factor has changed since (a split after it) is
        brought to today's shares, as the bars are."""
        if info.symbol in self._rescaled:
            return
        stored = self._cache.factors(info.symbol)
        days = np.array(sorted(stored), dtype=np.int64)
        for day, factor in zip(days.tolist(), source.day_factors(info, days).tolist(), strict=True):
            if factor != stored[day]:
                self._cache.rescale(info.symbol, day, factor / stored[day], factor)
        self._rescaled.add(info.symbol)

    def attach(
        self,
        info: SymbolInfo,
        interval: Interval,
        frame: BarFrame,
        dividends: Dividends | None = None,
    ) -> BarFrame:
        """``frame`` (bars of ``interval``, in time order) with its official auctions, when any
        of its days are stored; else as it is. ``dividends``: the bars are dividend-adjusted, and
        so are the prices (not the sizes)."""
        if not len(frame):
            return frame
        first, last = (int(frame.time[i]) // SECONDS_PER_DAY for i in (0, -1))
        stored = self._cache.read(info.symbol, first, last + SPAN_DAYS)
        if not stored:
            return frame
        if dividends is not None:
            f = dividends(np.array([a.day for a in stored], dtype=np.int64)).tolist()
            stored = [
                replace(a, open_price=a.open_price * k, close_price=a.close_price * k)
                for a, k in zip(stored, f, strict=True)
            ]
        return replace(frame, auction=place(frame, interval, stored))
