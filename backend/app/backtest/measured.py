"""The measured bid-ask spread a backtest's fills pay (A4b, ADR 0061).

A2b samples each symbol's spread by time of day (``app.data.spread_profile``). With the cost
setting on, a fill on an intraday bar of a symbol whose table is ready pays half of that spread at
its instant, on top of the other costs (``SpreadCurve``: the recent sessions' shape of the day,
scaled to the fill's year). A symbol without a ready table pays none, and is queued to be sampled,
so a later run finds it. Daily and longer bars pay none: their fills are the auctions.

One :class:`TableSpread` serves one request (or one leaderboard job): a symbol's curve is read
once and kept, so every run of the request is charged alike although the table is being filled
meanwhile. A paper agent's is given the curves its first run read (``fixed``): its past fills
keep their prices as the table rolls on (AG8).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping

import numpy as np

from app.data.spread_profile import Column, SpreadCurve, SpreadProfiles
from app.data.trading_calendar import hours_of
from app.errors import ChartLabError
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.models.symbols import SymbolInfo


class TableSpread:
    def __init__(
        self,
        profiles: SpreadProfiles,
        column: Column,
        fixed: Mapping[str, SpreadCurve | None] | None = None,
    ) -> None:
        self._profiles = profiles
        self._column: Column = column
        self._curves: dict[str, SpreadCurve | None] = dict(fixed or {})
        self._lock = threading.Lock()

    def curve(self, info: SymbolInfo) -> SpreadCurve | None:
        """``info``'s curve as it was when this request first asked, or None (no table yet, or
        not a symbol whose quotes are sampled)."""
        with self._lock:
            if info.symbol not in self._curves:
                try:
                    self._profiles.request(info)  # sample it, or top it up, in the background
                    curve = self._profiles.curve(info, self._column)
                except ChartLabError:  # no quotes for this symbol (not Alpaca's, or offline)
                    curve = None
                self._curves[info.symbol] = curve
            return self._curves[info.symbol]

    def halves(self, info: SymbolInfo, times: IntArray) -> tuple[FloatArray, FloatArray] | None:
        """Half the spread, a fraction of the price, at the open and at the close of the bars
        starting at ``times``; None when ``info`` pays none, and for daily and longer bars (their
        fills are the auctions). A bar's length is the shortest step between two bars; a regular
        bar ends at its session's close at the latest (the last 1h bar of a day is half an hour)."""
        step = int(np.diff(times).min()) if len(times) > 1 else 0
        if not 0 < step < SECONDS_PER_DAY:
            return None
        curve = self.curve(info)
        if curve is None:
            return None
        _, opens, closes = hours_of(info)  # a coin's day closes at midnight UTC
        close = closes[np.clip(np.searchsorted(opens, times, side="right") - 1, 0, None)]
        end = np.where(times < close, np.minimum(times + step, close), times + step)
        return curve.half(times), curve.half(end)
