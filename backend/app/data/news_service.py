"""The news headlines of every US stock and ETF (E9, ADR 0080): what is downloaded, and how a bar
reads it.

**What is downloaded.** Every headline from 2015 (``NEWS_START``) on: first the newest year, then
a year further back a step until 2015, and forward again when the app was closed long enough for
the span to fall behind (``FRESH_S``). One step is one job of the backfill queue
(``app.data.backfill``), which runs it in the background like the auctions. While the app runs,
``poll`` asks every five minutes (``POLL_S``) for the headlines of all the fresh symbols since
the oldest of their spans' ends, in one request chain, ``OVERLAP_S`` back to catch a headline that
came out a little after its own time.

**What a bar reads.** ``attach`` gives the bars of a symbol with a span their headline count
(``app.data.news.counts``); a bar whose window was not downloaded stays ``NaN``.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Protocol, runtime_checkable

import numpy as np

from app.data.cache.news_cache import NewsCache
from app.data.news import NEWS_START, Headline, counts, ends
from app.data.providers.alpaca import serves
from app.models.bars import BarFrame, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from app.pulse import Pulse

logger = logging.getLogger(__name__)

YEAR_S = 366 * 86_400
#: The first second asked (2015-01-01, UTC).
FIRST_S = date_to_ts(NEWS_START)
POLL_S = 300.0
#: The wait is looked at again this often: Settings may have shortened it.
LOOK_S = 60.0
#: A span this far behind now is brought forward by the queue, not by the poll.
FRESH_S = 6 * 3600
#: The poll asks again this far back: a headline can come out after its own time.
OVERLAP_S = 600


@runtime_checkable
class NewsSource(Protocol):
    """A provider of news headlines (Alpaca)."""

    def news(self, symbols: Sequence[SymbolInfo], first: int, last: int) -> list[Headline]: ...


class NewsService:
    def __init__(
        self,
        providers: Sequence[object],
        cache: NewsCache,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._source = next((p for p in providers if isinstance(p, NewsSource)), None)
        self._cache = cache
        self._clock = clock

    def offered(self, info: SymbolInfo) -> bool:
        """Whether ``info``'s headlines can be downloaded (a US stock or ETF, and a provider)."""
        return self._source is not None and serves(info)

    def depths(self) -> dict[str, tuple[date, date | None, bool]]:
        """symbol -> (the first day asked, the day of its oldest headline, whether 2015 to now
        are all asked), for the Backfill table."""
        now, oldest = self._clock(), self._cache.oldest()
        return {
            s: (
                _date(a),
                None if s not in oldest else _date(oldest[s]),
                a <= FIRST_S and b >= now - FRESH_S,
            )
            for s, (a, b) in self._cache.spans().items()
        }

    def since(self, symbol: str) -> date | None:
        """The first day asked of ``symbol``'s headlines; None while none is."""
        span = self._cache.spans().get(symbol)
        return None if span is None else _date(span[0])

    def pending(self, symbol: str) -> tuple[int, int] | None:
        """The next seconds to ask (first, last), the newest first; None when 2015 to now are all
        asked (the poll keeps a fresh span fresh)."""
        return _window(self._cache.spans().get(symbol), int(self._clock()))

    def due(self, symbols: Sequence[SymbolInfo]) -> list[str]:
        """The offered ``symbols`` with headlines still to download, the newest window first:
        every symbol has its newest year before any has an older one."""
        now, spans = int(self._clock()), self._cache.spans()
        windows = {
            i.symbol: w
            for i in symbols
            if self.offered(i) and (w := _window(spans.get(i.symbol), now)) is not None
        }
        return sorted(windows, key=lambda s: -windows[s][1])

    def step(self, info: SymbolInfo) -> bool:
        """Download and store the next headlines of ``info``; False when none are left (or no
        provider has them)."""
        pending = self.pending(info.symbol)
        if self._source is None or pending is None or not self.offered(info):
            return False
        first, last = pending
        self._cache.store([info.symbol], first, last, self._source.news([info], first, last))
        return True

    def poll(self, symbols: Sequence[SymbolInfo]) -> int:
        """The new headlines of the fresh ``symbols`` (their spans reach ``FRESH_S`` back), in
        one request chain; how many came."""
        now, spans = int(self._clock()), self._cache.spans()
        fresh = [
            i
            for i in symbols
            if self.offered(i) and spans.get(i.symbol, (0, 0))[1] >= now - FRESH_S
        ]
        if self._source is None or not fresh:
            return 0
        first = min(spans[i.symbol][1] for i in fresh) - OVERLAP_S
        found = self._source.news(fresh, first, now)
        self._cache.store([i.symbol for i in fresh], first, now, found)
        return len(found)

    def attach(self, info: SymbolInfo, interval: Interval, frame: BarFrame) -> BarFrame:
        """``frame`` (bars of ``interval``, in time order) with each bar's headline count, when
        ``info`` has a span; else as it is."""
        span = self._cache.spans().get(info.symbol)
        if span is None or not len(frame):
            return frame
        close = ends(frame, interval)
        times = self._cache.times(info.symbol, int(close.min()), int(close.max()))
        return replace(frame, news=counts(close, times, span, self._clock()))

    def covers(self, symbol: str, start: int, end: int) -> bool:
        """Whether every headline of ``symbol`` in ``(start, end]`` was downloaded (up to now, for
        a window still open), by the News indicator's rule."""
        span = self._cache.spans().get(symbol)
        none = np.empty(0, dtype=np.int64)
        return bool(np.isfinite(counts(np.array([start, end]), none, span, self._clock())[-1]))

    def headlines(self, symbol: str, first: int, last: int) -> list[Headline]:
        return self._cache.read(symbol, first, last)


class NewsPoller:
    """Runs ``NewsService.poll`` every ``POLL_S`` seconds on a thread of its own.

    Not under the backfill's lock (``app.data.backfill.LOCKED``): like a chart's own loads it is
    small (one request chain every five minutes) and goes on while ``scripts/backfill`` runs; its
    writes and the script's merge in the cache (a span only grows, a headline is keyed by id)."""

    def __init__(
        self,
        service: NewsService,
        symbols: Sequence[SymbolInfo],
        every_s: Callable[[], float] = lambda: POLL_S,
    ) -> None:
        self._service, self._symbols = service, list(symbols)
        self._every_s = every_s  # Settings > Market data's news (DEF5), read before each wait
        self._stop = threading.Event()
        self.pulse = Pulse()
        self._thread = threading.Thread(target=self._run, name="news-poll", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5.0)

    def _run(self) -> None:
        self.pulse.begin()
        since = time.monotonic()
        while not self._stop.is_set():
            try:
                left = since + self._every_s() - time.monotonic()
                if left > 0:
                    self._stop.wait(min(LOOK_S, left))
                    continue
                self._service.poll(self._symbols)
            except Exception as exc:  # a failed poll is retried at the next one
                logger.warning("The news poll failed", exc_info=True)
                self.pulse.end(exc)
                self._stop.wait(1.0)  # with settings that cannot be read there is no wait above
            else:
                self.pulse.end()
            since = time.monotonic()


def _window(span: tuple[int, int] | None, now: int) -> tuple[int, int] | None:
    if span is None:
        return max(FIRST_S, now - YEAR_S), now
    first, last = span
    if last < now - FRESH_S:
        return last + 1, min(now, last + YEAR_S)
    if first > FIRST_S:
        return max(FIRST_S, first - YEAR_S), first - 1
    return None


def _date(seconds: int) -> date:
    return datetime.fromtimestamp(seconds, UTC).date()
