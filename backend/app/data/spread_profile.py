"""The spread by time of day (A2b, ADR 0055): short samples of past sessions, for the Data quality
tab now and the backtester's costs later (A4b).

**Marks.** Every 5 minutes in a session's first and last half hour, every 30 minutes between: 23
on a full day, 17 on a half day. A mark's slot is its distance from 09:30 on a full day; the last
half hour keeps its distance to the close, so a half day's 12:55 is the 15:55 slot. A coin (E5,
``always``) is marked every hour on the hour of its UTC day, 24 a day, the slot its distance from
midnight.

**Days.** The ``RECENT`` most recent sessions that have closed (the close ``SIP_DELAY_S`` behind)
and one session a quarter since 2016, the first on or after the 15th of the quarter's middle
month (a fixed rule: a picked day never moves). Newest first. A coin's sessions are its UTC days,
closed a minute behind, since 2021 (its quotes start on 2023-03-08: an earlier day is one call that
finds no quote at midnight, stored empty).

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
from typing import Literal, Protocol

import numpy as np

from app.data.cache.spread_cache import SpreadCache, SpreadMark
from app.data.providers.alpaca import (
    CRYPTO_DELAY_S,
    CRYPTO_HISTORY_START,
    HISTORY_START,
    SIP_DELAY_S,
)
from app.data.quotes import SpreadSample
from app.data.trading_calendar import nyse_hours, utc_days
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.models.symbols import SymbolInfo

logger = logging.getLogger(__name__)

SPAN_S = 10
RECENT = 20
FULL_DAY_S = 23_400  # 09:30 to 16:00
EDGE_S = 30 * 60
EDGE_STEP_S = 5 * 60
MID_STEP_S = 30 * 60
HOUR_S = 3600
QUARTER_MONTHS = (2, 5, 8, 11)
QUARTER_DAY = 15
_EPOCH = date(1970, 1, 1)


class Sampler(Protocol):
    def spread_sample(self, symbol: SymbolInfo, at: int, span: int) -> SpreadSample: ...


def session_marks(open_: int, close: int, *, always: bool = False) -> list[tuple[int, int]]:
    """(slot, at) of a session's marks (UTC epoch seconds), in time order; ``always``: a coin's
    UTC day, every hour on the hour."""
    if always:
        return [(at - open_, at) for at in range(open_, close, HOUR_S)]
    ats = {
        *range(open_, open_ + EDGE_S, EDGE_STEP_S),
        *range(open_ + EDGE_S, close - EDGE_S, MID_STEP_S),
        *range(close - EDGE_S, close, EDGE_STEP_S),
    }
    return [
        (at - open_ if at < close - EDGE_S else FULL_DAY_S - (close - at), at) for at in sorted(ats)
    ]


def _hours(always: bool) -> tuple[IntArray, IntArray, IntArray]:
    return utc_days() if always else nyse_hours()


def _closed(now: float, *, always: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """(indexes into ``_hours`` of the closed sessions since 2016 (a coin's: 2021), of the
    quarterly picks)."""
    days, _, closes = _hours(always)
    first = CRYPTO_HISTORY_START if always else HISTORY_START
    delay = CRYPTO_DELAY_S if always else SIP_DELAY_S
    usable = (closes + delay <= now) & (days >= (first - _EPOCH).days)
    closed = np.flatnonzero(usable)
    if not len(closed):
        return closed, closed
    last_year = (_EPOCH + timedelta(days=int(days[closed[-1]]))).year
    targets = [
        (date(year, month, QUARTER_DAY) - _EPOCH).days
        for year in range(first.year, last_year + 1)
        for month in QUARTER_MONTHS
    ]
    picks = np.searchsorted(days, targets)
    picks = picks[picks < len(days)]
    return closed, np.unique(picks[usable[picks]])


def profile_days(now: float, *, always: bool = False) -> list[tuple[int, int, int]]:
    """(UTC day number, open, close) of the sessions to sample, newest first."""
    days, opens, closes = _hours(always)
    closed, quarterly = _closed(now, always=always)
    pick = np.union1d(closed[-RECENT:], quarterly)[::-1]
    return [(int(days[k]), int(opens[k]), int(closes[k])) for k in pick]


def recent_days(now: float, *, always: bool = False) -> set[int]:
    """The day numbers of the ``RECENT`` most recent closed sessions."""
    days, _, _ = _hours(always)
    return {int(days[k]) for k in _closed(now, always=always)[0][-RECENT:]}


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
    always = info.always_open
    stored = {m.at for m in cache.marks(info.symbol) if m.span == SPAN_S}
    for day, open_, close in profile_days(now, always=always):
        todo = [
            (slot, at)
            for slot, at in session_marks(open_, close, always=always)
            if at not in stored
        ]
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


def progress(cache: SpreadCache, info: SymbolInfo, now: float) -> tuple[int, int]:
    """(marks stored, marks to sample) of ``profile_days(now)``."""
    always = info.always_open
    planned = {
        at
        for _, o, c in profile_days(now, always=always)
        for _, at in session_marks(o, c, always=always)
    }
    stored = {m.at for m in cache.marks(info.symbol) if m.span == SPAN_S}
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


def daily(marks: list[SpreadMark]) -> tuple[IntArray, FloatArray]:
    """(each sampled day, the median quoted spread of its samples in bps), in day order: the days
    without a quoted value are left out (AG6's spread, known at the day's end)."""
    by_day: dict[int, list[float]] = {}
    for m in marks:
        if m.span == SPAN_S and m.quoted_bps is not None:
            by_day.setdefault(m.day, []).append(m.quoted_bps)
    days = sorted(by_day)
    return np.array(days, dtype=np.int64), np.array([np.median(by_day[d]) for d in days])


Column = Literal["quoted", "paid"]
MIN_SESSIONS = 5
"""Recent sessions a slot needs before the backtester charges from the table."""


@dataclass(frozen=True, slots=True)
class SpreadCurve:
    """The spread a fill pays, by its time of day and its year (A4b, ADR 0061).

    At an instant :math:`\\tau` of year :math:`Y`, inside a regular session,

    .. math:: s(\\tau) = b(\\mathrm{slot}(\\tau)) \\cdot \\frac{m_Y}{m_{recent}} \\quad \\text{bps},

    where :math:`b` is the recent sessions' median at each mark, linear between marks (the slot of
    an instant as a mark's: its distance from the open, or to the close in the last half hour),
    :math:`m_Y` the median of every sample of year :math:`Y` and :math:`m_{recent}` that of the
    recent sessions :math:`b` came from. A year without samples takes the nearest year's. A fill
    pays half of it, against the order: :meth:`half` is :math:`s / 2 \\cdot 10^{-4}` of the price,
    and 0 outside the regular sessions. A coin's (``always``) slot is its distance from midnight
    UTC, every instant inside.
    """

    column: Column
    slots: FloatArray
    bps: FloatArray
    years: IntArray
    ratio: FloatArray
    sessions: int  # recent sessions behind the slots
    as_of: int  # the newest of them, a UTC day number
    always: bool = False  # a coin's: by the UTC clock

    def half(self, at: IntArray) -> FloatArray:
        """Half the spread at each instant ``at`` (UTC s), a fraction of the price. The close
        itself is the session's last instant."""
        if self.always:
            inside, slot = np.ones(len(at), np.bool_), at % SECONDS_PER_DAY
        else:
            _, opens, closes = nyse_hours()
            i = np.clip(np.searchsorted(opens, at, side="right") - 1, 0, None)
            to_close = closes[i] - at
            inside = (at >= opens[i]) & (to_close >= 0)
            slot = np.where(to_close <= EDGE_S, FULL_DAY_S - to_close, at - opens[i])
        year = (at // SECONDS_PER_DAY).astype("datetime64[D]").astype("datetime64[Y]")
        nearest = np.abs(year.astype(np.int64)[:, None] + 1970 - self.years[None, :]).argmin(axis=1)
        bps = np.interp(slot, self.slots, self.bps) * self.ratio[nearest]
        return np.where(inside, bps / 2e4, 0.0)


def spread_curve(
    marks: list[SpreadMark], recent: set[int], column: Column, *, always: bool = False
) -> SpreadCurve | None:
    """The curve of ``column`` from a symbol's samples, or None until every mark of a full day has
    a value on ``MIN_SESSIONS`` of the ``recent`` days."""

    def values(ms: Iterable[SpreadMark]) -> list[float]:
        each = (m.quoted_bps if column == "quoted" else m.paid_bps for m in ms)
        return [v for v in each if v is not None]

    mine = [m for m in marks if m.span == SPAN_S]
    new = [m for m in mine if m.day in recent]
    day = SECONDS_PER_DAY if always else FULL_DAY_S
    by_slot = {
        slot: values(m for m in new if m.slot == slot)
        for slot, _ in session_marks(0, day, always=always)
    }
    if not new or min(len(v) for v in by_slot.values()) < MIN_SESSIONS:
        return None
    overall = float(np.median(values(new)))
    by_year: dict[int, list[float]] = {}
    for m in mine:
        by_year.setdefault((_EPOCH + timedelta(days=m.day)).year, []).extend(values([m]))
    sampled = {y: float(np.median(v)) for y, v in sorted(by_year.items()) if v}
    return SpreadCurve(
        column=column,
        slots=np.array(sorted(by_slot), dtype=np.float64),
        bps=np.array([np.median(by_slot[s]) for s in sorted(by_slot)]),
        years=np.array(list(sampled), dtype=np.int64),
        # A recent median of 0 (paid at the mid) scales no year: its ratio would be inf or NaN.
        ratio=np.array(list(sampled.values())) / overall if overall > 0 else np.ones(len(sampled)),
        sessions=len({m.day for m in new}),
        as_of=max(m.day for m in new),
        always=always,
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

    def busy(self) -> tuple[str | None, int]:
        """(the symbol whose table is filled now, how many wait)."""
        with self._lock:
            return None if self._current is None else self._current.symbol, len(self._queue)

    def progress(self, info: SymbolInfo) -> tuple[int, int]:
        return progress(self._cache, info, self._clock())

    def curve(self, info: SymbolInfo, column: Column) -> SpreadCurve | None:
        always = info.always_open
        recent = recent_days(self._clock(), always=always)
        return spread_curve(self._cache.marks(info.symbol), recent, column, always=always)

    def daily(self, info: SymbolInfo) -> tuple[IntArray, FloatArray]:
        return daily(self._cache.marks(info.symbol))

    def table(self, info: SymbolInfo) -> tuple[list[tuple[int, Cell]], list[tuple[int, Cell]]]:
        recent = recent_days(self._clock(), always=info.always_open)
        return table(self._cache.marks(info.symbol), recent)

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
