"""The spread by time of day (A2b, ADR 0054): short samples of past sessions, for the Data quality
tab now and the backtester's costs later (A4b).

**Marks.** Every 5 minutes in a session's first and last half hour, every 30 minutes between: 23
on a full day, 17 on a half day. A mark's slot is its distance from 09:30 on a full day; the last
half hour keeps its distance to the close, so a half day's 12:55 is the 15:55 slot.

**Days.** The ``RECENT`` most recent sessions that have closed (the close ``SIP_DELAY_S`` behind)
and one session a quarter since 2016, the first on or after the 15th of the quarter's middle
month (a fixed rule: a picked day never moves). Newest first.

**A sample** spans ``SPAN_S`` seconds from its mark: the time-weighted quoted spread
(``app.data.quotes``) and the median of what the price-setting trades paid,
:math:`\\operatorname{median}_j 2|p_j - m_j|`, both in cents at the day's own prices (what was
quoted that day, not the chart's split-adjusted prices) and in bps of the mid. A mark without a
quote stores a null spread, one without a trade a null paid; a provider error stores nothing and
ends the symbol's run, and the next request goes on from there. Samples of another span are
taken again.

One worker thread fills one symbol at a time, the latest request first; its calls wait while a
chart loads (``AlpacaProvider.spread_sample``).
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

import numpy as np

from app.data.cache.spread_cache import SpreadCache, SpreadMark
from app.data.providers.alpaca import HISTORY_START, SIP_DELAY_S
from app.data.quotes import SpreadSample
from app.data.trading_calendar import nyse_hours
from app.models.symbols import SymbolInfo

logger = logging.getLogger(__name__)

SPAN_S = 10
RECENT = 20
FULL_DAY_S = 23_400  # 09:30 to 16:00
EDGE_S = 30 * 60
EDGE_STEP_S = 5 * 60
MID_STEP_S = 30 * 60
QUARTER_MONTHS = (2, 5, 8, 11)
QUARTER_DAY = 15
_EPOCH = date(1970, 1, 1)


class Sampler(Protocol):
    def spread_sample(self, symbol: SymbolInfo, at: int, span: int) -> SpreadSample: ...


def session_marks(open_: int, close: int) -> list[tuple[int, int]]:
    """(slot, at) of a session's marks (UTC epoch seconds), in time order."""
    ats = {
        *range(open_, open_ + EDGE_S, EDGE_STEP_S),
        *range(open_ + EDGE_S, close - EDGE_S, MID_STEP_S),
        *range(close - EDGE_S, close, EDGE_STEP_S),
    }
    return [
        (at - open_ if at < close - EDGE_S else FULL_DAY_S - (close - at), at) for at in sorted(ats)
    ]


def _closed(now: float) -> tuple[np.ndarray, np.ndarray]:
    """(indexes into ``nyse_hours`` of the closed sessions since 2016, of the quarterly picks)."""
    days, _, closes = nyse_hours()
    usable = (closes + SIP_DELAY_S <= now) & (days >= (HISTORY_START - _EPOCH).days)
    closed = np.flatnonzero(usable)
    if not len(closed):
        return closed, closed
    last_year = (_EPOCH + timedelta(days=int(days[closed[-1]]))).year
    targets = [
        (date(year, month, QUARTER_DAY) - _EPOCH).days
        for year in range(HISTORY_START.year, last_year + 1)
        for month in QUARTER_MONTHS
    ]
    picks = np.searchsorted(days, targets)
    picks = picks[picks < len(days)]
    return closed, np.unique(picks[usable[picks]])


def profile_days(now: float) -> list[tuple[int, int, int]]:
    """(UTC day number, open, close) of the sessions to sample, newest first."""
    days, opens, closes = nyse_hours()
    closed, quarterly = _closed(now)
    pick = np.union1d(closed[-RECENT:], quarterly)[::-1]
    return [(int(days[k]), int(opens[k]), int(closes[k])) for k in pick]


def recent_days(now: float) -> set[int]:
    """The day numbers of the ``RECENT`` most recent closed sessions."""
    days, _, _ = nyse_hours()
    return {int(days[k]) for k in _closed(now)[0][-RECENT:]}


def mark_of(day: int, slot: int, at: int, sample: SpreadSample) -> SpreadMark:
    held = float(sample.sums.held.sum())
    ok = np.isfinite(sample.paid)
    return SpreadMark(
        at=at,
        day=day,
        slot=slot,
        span=SPAN_S,
        quoted=100 * float(sample.sums.quoted.sum()) / held if held > 0 else None,
        quoted_bps=1e4 * float(sample.sums.rel.sum()) / held if held > 0 else None,
        paid=100 * float(np.median(sample.paid[ok])) if ok.any() else None,
        paid_bps=1e4 * float(np.median(sample.paid_share[ok])) if ok.any() else None,
        trades=int(ok.sum()),
    )


def fill(
    source: Sampler,
    cache: SpreadCache,
    info: SymbolInfo,
    now: float,
    carry_on: Callable[[], bool] = lambda: True,
) -> None:
    """Sample every mark of ``profile_days(now)`` not stored yet, newest day first, while
    ``carry_on()``; a ``ProviderError`` propagates."""
    stored = {m.at for m in cache.marks(info.symbol) if m.span == SPAN_S}
    for day, open_, close in profile_days(now):
        todo = [(slot, at) for slot, at in session_marks(open_, close) if at not in stored]
        for slot, at in todo:
            if not carry_on():
                return
            sample = source.spread_sample(info, at, SPAN_S)
            if sample.rows == 0 and at == open_:
                # Not quoted since the UTC day began (not listed yet): nor at its other marks.
                empty = [SpreadMark(a, day, s, SPAN_S, None, None, None, None, 0) for s, a in todo]
                cache.store_marks(info.symbol, empty)
                break
            cache.store_marks(info.symbol, [mark_of(day, slot, at, sample)])


def progress(cache: SpreadCache, symbol: str, now: float) -> tuple[int, int]:
    """(marks stored, marks to sample) of ``profile_days(now)``."""
    planned = {at for _, o, c in profile_days(now) for _, at in session_marks(o, c)}
    stored = {m.at for m in cache.marks(symbol) if m.span == SPAN_S}
    return len(planned & stored), len(planned)


@dataclass(frozen=True, slots=True)
class Cell:
    """Medians of the samples with a value; ``n`` samples had a quote."""

    n: int
    quoted_cents: float | None
    quoted_bps: float | None
    paid_cents: float | None
    paid_bps: float | None


def _median(values: Iterable[float | None]) -> float | None:
    kept = [v for v in values if v is not None]
    return float(np.median(kept)) if kept else None


def cell(marks: list[SpreadMark]) -> Cell:
    return Cell(
        n=sum(m.quoted is not None for m in marks),
        quoted_cents=_median(m.quoted for m in marks),
        quoted_bps=_median(m.quoted_bps for m in marks),
        paid_cents=_median(m.paid for m in marks),
        paid_bps=_median(m.paid_bps for m in marks),
    )


def table(
    marks: list[SpreadMark], recent: set[int]
) -> tuple[list[tuple[int, Cell]], list[tuple[int, Cell]]]:
    """(by slot over the ``recent`` days, by year over every sample), each in order."""
    mine = [m for m in marks if m.span == SPAN_S]
    slots: dict[int, list[SpreadMark]] = {}
    years: dict[int, list[SpreadMark]] = {}
    for m in mine:
        if m.day in recent:
            slots.setdefault(m.slot, []).append(m)
        years.setdefault((_EPOCH + timedelta(days=m.day)).year, []).append(m)
    return (
        [(slot, cell(ms)) for slot, ms in sorted(slots.items())],
        [(year, cell(ms)) for year, ms in sorted(years.items())],
    )


class SpreadProfiles:
    """The worker filling the table: one symbol at a time, the latest request first."""

    def __init__(
        self,
        source_of: Callable[[SymbolInfo], Sampler],
        cache: SpreadCache,
        *,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._source_of = source_of
        self._cache = cache
        self._clock = clock
        self._lock = threading.Condition()
        self._queue: list[SymbolInfo] = []
        self._current: SymbolInfo | None = None
        self._asked = 0  # requests so far: one made during a run moves ahead of it
        self._started = 0
        self._errors: dict[str, str] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def request(self, info: SymbolInfo) -> None:
        """Fill ``info``'s table next (``source_of`` refuses a symbol without quotes first)."""
        self._source_of(info)
        with self._lock:
            self._errors.pop(info.symbol, None)
            if self._stop.is_set() or (self._current and self._current.symbol == info.symbol):
                return
            self._queue = [info, *(q for q in self._queue if q.symbol != info.symbol)]
            self._asked += 1
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(
                    target=self._work, daemon=True, name="spread-profile"
                )
                self._thread.start()
            self._lock.notify_all()

    def state(self, symbol: str) -> tuple[bool, bool, str | None]:
        """(running, queued, the last run's error)."""
        with self._lock:
            running = self._current is not None and self._current.symbol == symbol
            queued = any(q.symbol == symbol for q in self._queue)
            return running, queued, self._errors.get(symbol)

    def progress(self, symbol: str) -> tuple[int, int]:
        return progress(self._cache, symbol, self._clock())

    def table(self, symbol: str) -> tuple[list[tuple[int, Cell]], list[tuple[int, Cell]]]:
        return table(self._cache.marks(symbol), recent_days(self._clock()))

    def stop(self, timeout: float = 30) -> None:
        self._stop.set()
        with self._lock:
            self._lock.notify_all()
        if self._thread is not None:
            self._thread.join(timeout)

    def _work(self) -> None:
        while True:
            with self._lock:
                self._lock.wait_for(lambda: bool(self._queue) or self._stop.is_set())
                if self._stop.is_set():
                    return
                info = self._current = self._queue.pop(0)
                self._started = self._asked
            try:
                fill(self._source_of(info), self._cache, info, self._clock(), self._carry_on)
            except Exception as exc:  # the worker outlives a symbol; GET shows why
                logger.warning("Spread table of %s stopped: %s", info.symbol, exc)
                with self._lock:
                    self._errors[info.symbol] = str(exc)
            finally:
                with self._lock:
                    self._current = None

    def _carry_on(self) -> bool:
        """False on shutdown, or after a request made during this run: the symbol asked goes
        first, this one right after it."""
        with self._lock:
            if self._stop.is_set():
                return False
            if self._asked == self._started or self._current is None:
                return True
            self._queue.insert(1, self._current)
            return False
