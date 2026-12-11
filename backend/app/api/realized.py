"""The realized variance of a symbol's daily bars for the tools that can read it (E6, ADR 0071):
the Volatility tab, VaR and ES, the trade plan and a backtest's volatility sizing.

It exists only on daily bars of a symbol on the NYSE calendar that has regular 5m bars (in
practice Alpaca's SIP bars, the backfill queue's), or of a coin (E5), whose day is a UTC day of
288 5m bars and whose night return is the one between two midnights: Tel Aviv shares, futures and
currencies have none. A tool that asked for it and cannot have it answers with the reason, never
with another estimator's number.
"""

from __future__ import annotations

import threading
from http import HTTPStatus
from typing import Literal

import numpy as np

from app.analysis import realized
from app.analysis.volatility import HAR, month_bars
from app.backtest.sizing import H as SIZING_H
from app.data.bar_service import BarService
from app.data.trading_calendar import calendar_for, hours_of
from app.errors import ChartLabError
from app.indicators import hv
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, Interval, ts_to_iso_dates
from app.models.symbols import SymbolInfo

UnitVolatility = Literal["yang_zhang", "realized_5m", "har_rv"]
"""What VaR, ES and the trade plan measure a bar's volatility by: Yang-Zhang over a month (the
default), the realized volatility of the last month, or the HAR-RV forecast of the next day."""


class RealizedUnavailableError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "realized_unavailable"


def five_minute_bars(
    service: BarService, info: SymbolInfo, interval: Interval, adjusted: bool
) -> BarFrame:
    """The symbol's regular 5m bars for the realized variance of its ``interval`` bars;
    ``RealizedUnavailableError`` with the reason when it has none."""
    name = info.symbol
    if interval is not Interval.D1:
        raise RealizedUnavailableError(
            f"The realized volatility is measured per daily bar: not on {interval} bars"
        )
    if calendar_for(info) not in {"nyse", "always"}:
        raise RealizedUnavailableError(
            f"{name}: the realized volatility needs 5m bars of a US stock or ETF, or a coin's"
        )
    if not service.has_intraday(info, Interval.MIN5):
        raise RealizedUnavailableError(f"{name}: no 5m bars, which the realized volatility needs")
    return service.get_bars(name, Interval.MIN5, adjusted=adjusted, limit=1_000_000_000).frame


def variance_of(five: BarFrame, frame: BarFrame, info: SymbolInfo) -> FloatArray:
    """:math:`RV` of each bar of the daily ``frame`` from the 5m bars up to its last day (so a
    replay, or a run cut at a date, reads nothing after it)."""
    days = frame.time // SECONDS_PER_DAY
    if five.session is not None and len(days):
        five = five.take(five.session <= days[-1])
    rv = realized.daily_rv(five, days, hours_of(info))
    if not np.isfinite(rv).any():
        raise RealizedUnavailableError(
            f"{info.symbol}: no complete session of 5m bars (the backfill downloads them)"
        )
    return rv


def realized_variance(
    service: BarService, info: SymbolInfo, frame: BarFrame, interval: Interval, adjusted: bool
) -> FloatArray:
    """``variance_of`` the symbol's own 5m bars."""
    return variance_of(five_minute_bars(service, info, interval, adjusted), frame, info)


def unit_volatility(rv: FloatArray, frame: BarFrame, source: UnitVolatility) -> FloatArray:
    """The per-bar volatility known at each bar of ``frame`` by ``source`` (not Yang-Zhang's)."""
    if source == "har_rv":
        return realized.known(np.sqrt(realized.har_series(rv, 1)))
    # The month counted at each bar from the rate up to it, as Yang-Zhang's (ADR 0146).
    rate = hv.bars_per_year(frame.time)
    month = month_bars(np.where(np.isfinite(rate), rate, 252.0))
    sigma = np.full(len(rv), np.nan)
    for m in np.unique(month).tolist():
        sigma = np.where(month == m, realized.sigma_window(rv, m), sigma)
    return realized.known(sigma)


#: The longest mean the HAR-RV regression reads: a day without a value blanks this many after it.
MONTH = max(HAR)


def shortfall(rv: FloatArray, frame: BarFrame) -> str:
    """Why the realized volatility has no value at the last bar of ``frame``, or too little
    history behind it, for a message: a session without its 5m bars in the last month (the means
    that hold it have no value, ``app.analysis.realized``), else too few complete sessions."""
    held = np.flatnonzero(np.isfinite(rv))
    # A hole: a day without a value after the first with one, other than a last bar still trading.
    holes = np.flatnonzero(~np.isfinite(rv[: len(rv) - 1]))
    holes = holes[holes > held[0]] if len(held) else holes[:0]
    if len(holes) and len(rv) - 1 - holes[-1] <= MONTH:
        # The first day of the latest run of holes: the day after a missing one has no night.
        runs = np.flatnonzero(np.diff(holes) > 1)
        first = int(holes[runs[-1] + 1] if len(runs) else holes[0])
        day = ts_to_iso_dates(frame.time[first : first + 1])[0]
        return (
            f"the 5m bars of {day} are missing or incomplete, and the realized volatility has "
            f"no value for up to {MONTH} sessions after such a day"
        )
    return f"{len(held)} complete sessions of 5m bars are too few for the realized volatility"


class RealizedSizing:
    """One request's HAR-RV forecasts for a volatility sizing (``Settings.realized``): a symbol's
    5m bars are read once, and a frame's forecast is computed once (a research reruns one frame
    tens of times). A symbol or an interval without a realized variance gets ``NaN`` on every bar,
    so its entries are unsized, and ``note`` says why."""

    def __init__(self, service: BarService) -> None:
        self._service = service
        self._five: dict[str, BarFrame] = {}
        self._notes: dict[str, str] = {}
        self._done: dict[int, tuple[BarFrame, FloatArray]] = {}
        self._lock = threading.Lock()

    def variance(self, info: SymbolInfo, frame: BarFrame, interval: Interval) -> FloatArray:
        """The forecast of the mean variance of the next ``SIZING_H`` bars, known at each close
        of ``frame`` (walk-forward); ``NaN`` where there is none."""
        name = info.symbol
        with self._lock:
            held = self._done.get(id(frame))
            if held is not None and held[0] is frame:
                return held[1]
            out = np.full(len(frame), np.nan)
            try:
                if name not in self._five:
                    self._five[name] = five_minute_bars(self._service, info, interval, True)
                rv = variance_of(self._five[name], frame, info)
                out = realized.known(realized.har_series(rv, SIZING_H))
                # The note is of the symbol's last frame: one with a forecast clears it.
                self._notes.pop(name, None)
                if not np.isfinite(out).any():
                    self._notes[name] = f"{name}: no HAR-RV forecast: {shortfall(rv, frame)}"
            except RealizedUnavailableError as exc:
                self._notes[name] = exc.detail
            self._done[id(frame)] = (frame, out)
            return out

    def note(self, info: SymbolInfo) -> str | None:
        """Why the last frame of ``info`` asked for has no forecast on any bar; None when it
        has."""
        with self._lock:
            return self._notes.get(info.symbol)
