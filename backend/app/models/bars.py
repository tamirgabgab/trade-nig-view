"""Columnar OHLCV bars.

Conventions (see docs/ARCHITECTURE.md section 6):

* ``time`` is UTC epoch seconds. For daily and longer bars it is the **session date at 00:00 UTC**
  (so ``time // 86400`` is the day number since 1970-01-01), independent of the exchange time zone.
  For intraday bars (``1m`` … ``4h``) it is the real UTC instant the bar **starts**.
* ``open/high/low/close`` are **split-adjusted only** (what TradingView shows with ADJ off).
* ``adj_close`` is split **and** dividend adjusted; ``adj_close / close`` is the dividend factor.
* Arrays are sorted by ``time``, strictly increasing, all the same length.
* ``session`` (optional) is the trading session of each intraday bar as a day number
  (``app.data.sessions.session_days``); ``BarService`` sets it for intraday frames, it is ``None``
  for daily+ and synthetic frames. Session-anchored indicators (VWAP) need it.
* ``flow`` (optional) is the order flow of each bar, one row a bar: its buy, sell and unclassified
  volume (``app.data.order_flow``, E10), ``NaN`` where the bar's trades are not all downloaded.
  ``BarService`` sets it on the intraday bars of a symbol whose order flow is stored; it is
  ``None`` elsewhere.
* ``auction`` (optional) is the official opening and closing auction of each bar, one row a bar:
  the open's price and size, the close's price and size (``app.data.auctions``, E7), ``NaN`` where
  the bar does not open or close a session or the auction is not stored. ``BarService`` sets it on
  the bars of a US stock or ETF whose auctions are stored; it is ``None`` elsewhere.
* ``halt`` (optional) is where a trading halt keeps a fill from each bar's price, one row a bar
  (``app.data.halts``, E8): whether the whole bar lies in a halt, whether its close does, and the
  last price before and the first after a halt that begins and ends inside it (``NaN``: none).
  ``BarService`` sets it on the bars of a symbol with a halt recorded in their span; it is
  ``None`` elsewhere.
* ``news`` (optional) is the number of news headlines each bar counts (``app.data.news``, E9),
  ``NaN`` where its window was not downloaded. ``BarService`` sets it on the bars of a US stock or
  ETF whose headlines are downloaded; it is ``None`` elsewhere.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

import numpy as np
import numpy.typing as npt

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

SECONDS_PER_MINUTE = 60
SECONDS_PER_DAY = 86_400
#: No bar for this long while other symbols have theirs: the symbol stopped trading.
ENDED = 10 * SECONDS_PER_DAY


class Interval(StrEnum):
    """Bar intervals served by the API.

    Five are downloaded (the *base* intervals): ``1s``, ``1m``, ``5m``, ``1h`` and ``1D``. ``5s``,
    ``10s``, ``15s`` and ``30s`` are resampled from ``1s`` (built from SIP trades, Alpaca only,
    ``app.data.seconds``); ``2m`` from ``1m``; ``10m``, ``15m``, ``30m`` and ``90m`` from ``5m``
    (Yahoo has no 10m); ``4h`` from ``1h``; ``1W`` and ``1M`` from ``1D``.
    """

    SEC1 = "1s"
    SEC5 = "5s"
    SEC10 = "10s"
    SEC15 = "15s"
    SEC30 = "30s"
    MIN1 = "1m"
    MIN2 = "2m"
    MIN5 = "5m"
    MIN10 = "10m"
    MIN15 = "15m"
    MIN30 = "30m"
    MIN90 = "90m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1D"
    W1 = "1W"
    M1 = "1M"

    @property
    def is_intraday(self) -> bool:
        return self in _INTRADAY_SECONDS

    @property
    def seconds(self) -> int:
        """Length of an intraday bar in seconds (ValueError for daily and longer)."""
        if self not in _INTRADAY_SECONDS:
            raise ValueError(f"{self} is not an intraday interval")
        return _INTRADAY_SECONDS[self]

    @property
    def is_seconds(self) -> bool:
        """Bars shorter than a minute (from trades: the chart and its indicators only)."""
        return self.is_intraday and _INTRADAY_SECONDS[self] < SECONDS_PER_MINUTE

    @property
    def base(self) -> Interval:
        """The downloaded interval this one is derived from."""
        return _BASE.get(self, Interval.D1)


#: The intervals an indicator can be computed on besides the chart's (LP8, ADR 0160).
HIGHER_INTERVALS = (Interval.H1, Interval.H4, Interval.D1, Interval.W1, Interval.M1)

_INTRADAY_SECONDS: dict[Interval, int] = {
    Interval.SEC1: 1,
    Interval.SEC5: 5,
    Interval.SEC10: 10,
    Interval.SEC15: 15,
    Interval.SEC30: 30,
    Interval.MIN1: 60,
    Interval.MIN2: 120,
    Interval.MIN5: 300,
    Interval.MIN10: 600,
    Interval.MIN15: 900,
    Interval.MIN30: 1800,
    Interval.MIN90: 5400,
    Interval.H1: 3600,
    Interval.H4: 14_400,
}
_BASE: dict[Interval, Interval] = {
    Interval.SEC1: Interval.SEC1,
    Interval.SEC5: Interval.SEC1,
    Interval.SEC10: Interval.SEC1,
    Interval.SEC15: Interval.SEC1,
    Interval.SEC30: Interval.SEC1,
    Interval.MIN1: Interval.MIN1,
    Interval.MIN2: Interval.MIN1,
    Interval.MIN5: Interval.MIN5,
    Interval.MIN10: Interval.MIN5,
    Interval.MIN15: Interval.MIN5,
    Interval.MIN30: Interval.MIN5,
    Interval.MIN90: Interval.MIN5,
    Interval.H1: Interval.H1,
    Interval.H4: Interval.H1,
}
#: The intervals that are downloaded and cached.
BASE_INTERVALS = frozenset({Interval.SEC1, Interval.MIN1, Interval.MIN5, Interval.H1, Interval.D1})


def date_to_ts(day: date) -> int:
    """Session date -> UTC epoch seconds of that date at 00:00 UTC."""
    return day.toordinal() * SECONDS_PER_DAY - date(1970, 1, 1).toordinal() * SECONDS_PER_DAY


def ts_to_date(ts: int) -> date:
    """Inverse of :func:`date_to_ts`."""
    return date.fromordinal(ts // SECONDS_PER_DAY + date(1970, 1, 1).toordinal())


def ts_to_iso_dates(times: IntArray) -> list[str]:
    """Vectorised ``YYYY-MM-DD`` strings for daily timestamps."""
    days = (times // SECONDS_PER_DAY).astype("datetime64[D]")
    return [str(day) for day in days]


_COLUMNS = ("time", "open", "high", "low", "close", "adj_close", "volume")


@dataclass(frozen=True, slots=True, eq=False)
class BarFrame:
    """Immutable column store of OHLCV bars (numpy arrays, one entry per bar)."""

    time: IntArray
    open: FloatArray
    high: FloatArray
    low: FloatArray
    close: FloatArray
    adj_close: FloatArray
    volume: FloatArray
    session: IntArray | None = None
    flow: FloatArray | None = None
    auction: FloatArray | None = None
    halt: FloatArray | None = None
    news: FloatArray | None = None

    def __post_init__(self) -> None:
        lengths = {len(getattr(self, name)) for name in _COLUMNS}
        for extra in (self.session, self.flow, self.auction, self.halt, self.news):
            if extra is not None:
                lengths.add(len(extra))
        if len(lengths) > 1:
            raise ValueError(f"BarFrame columns have different lengths: {sorted(lengths)}")

    def __len__(self) -> int:
        return len(self.time)

    @classmethod
    def empty(cls) -> BarFrame:
        floats = np.empty(0, dtype=np.float64)
        return cls(np.empty(0, dtype=np.int64), floats, floats, floats, floats, floats, floats)

    @classmethod
    def from_columns(
        cls,
        time: Sequence[int] | IntArray,
        open: Sequence[float] | FloatArray,
        high: Sequence[float] | FloatArray,
        low: Sequence[float] | FloatArray,
        close: Sequence[float] | FloatArray,
        adj_close: Sequence[float] | FloatArray | None = None,
        volume: Sequence[float] | FloatArray | None = None,
    ) -> BarFrame:
        """Build a frame from plain sequences; ``adj_close`` defaults to ``close``, volume to 0."""
        close_arr = np.asarray(close, dtype=np.float64)
        return cls(
            time=np.asarray(time, dtype=np.int64),
            open=np.asarray(open, dtype=np.float64),
            high=np.asarray(high, dtype=np.float64),
            low=np.asarray(low, dtype=np.float64),
            close=close_arr,
            adj_close=close_arr.copy()
            if adj_close is None
            else np.asarray(adj_close, dtype=np.float64),
            volume=np.zeros_like(close_arr)
            if volume is None
            else np.asarray(volume, dtype=np.float64),
        )

    def with_session(self, session: IntArray | None) -> BarFrame:
        """The same bars with ``session`` as their session column."""
        return replace(self, session=session)

    def take(self, index: npt.NDArray[np.intp] | npt.NDArray[np.bool_] | slice) -> BarFrame:
        """Select bars by integer index array, boolean mask or slice (sessions, the order flow,
        the auctions, the halts and the news counts included)."""
        return BarFrame(
            self.time[index],
            self.open[index],
            self.high[index],
            self.low[index],
            self.close[index],
            self.adj_close[index],
            self.volume[index],
            None if self.session is None else self.session[index],
            None if self.flow is None else self.flow[index],
            None if self.auction is None else self.auction[index],
            None if self.halt is None else self.halt[index],
            None if self.news is None else self.news[index],
        )

    @staticmethod
    def concat(frames: Sequence[BarFrame]) -> BarFrame:
        """Concatenate frames (no sorting or de-duplication; see ``validate_bars``). Sessions,
        the order flow, the auctions, the halts and the news counts are kept only if every frame
        has them."""
        if not frames:
            return BarFrame.empty()
        sessions = [f.session for f in frames]
        flows = [f.flow for f in frames]
        auctions = [f.auction for f in frames]
        halts = [f.halt for f in frames]
        news = [f.news for f in frames]
        return BarFrame(
            np.concatenate([f.time for f in frames]),
            np.concatenate([f.open for f in frames]),
            np.concatenate([f.high for f in frames]),
            np.concatenate([f.low for f in frames]),
            np.concatenate([f.close for f in frames]),
            np.concatenate([f.adj_close for f in frames]),
            np.concatenate([f.volume for f in frames]),
            None
            if any(s is None for s in sessions)
            else np.concatenate([s for s in sessions if s is not None]),
            None
            if any(f is None for f in flows)
            else np.concatenate([f for f in flows if f is not None]),
            None
            if any(a is None for a in auctions)
            else np.concatenate([a for a in auctions if a is not None]),
            None
            if any(h is None for h in halts)
            else np.concatenate([h for h in halts if h is not None]),
            None
            if any(n is None for n in news)
            else np.concatenate([n for n in news if n is not None]),
        )

    def equals(self, other: BarFrame, *, rtol: float = 0.0) -> bool:
        """Column-wise equality (exact for time, ``rtol`` for prices and volume; sessions are
        not compared)."""
        if len(self) != len(other) or not np.array_equal(self.time, other.time):
            return False
        return all(
            np.allclose(getattr(self, name), getattr(other, name), rtol=rtol, atol=0.0)
            for name in _COLUMNS[1:]
        )
