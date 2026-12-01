r"""Realized volatility from 5-minute bars and its HAR-RV forecast (E6, ADR 0071).

**The realized variance of a session.** With the session's regular 5m bars :math:`i = 1..n` (open
:math:`O_i`, close :math:`C_i`, in time order) and :math:`C^-` the last 5m close of the session
before:

.. math::
    RV_d = o_d^2 + \sum_{i=1}^{n} r_i^2, \qquad o_d = \ln\frac{O_1}{C^-}, \quad
    r_1 = \ln\frac{C_1}{O_1}, \quad r_i = \ln\frac{C_i}{C_{i-1}}

The returns telescope to the close-to-close return of the day, so :math:`RV_d` is the variance of
one daily bar, the overnight move included: the unit of the OHLC estimators (``app.indicators.hv``).
A half day sums its own bars and is not scaled: it is the variance that day had.

**A session counts** only when it is complete: with :math:`N = (close - open) / 300` slots in the
exchange calendar, at least :math:`\lceil 0.9 N \rceil` bars inside ``[open, close)``, the first in
the first two slots and the last in the last two; and the calendar's session before has its closing
bar (its last bar in its last two slots), so :math:`o_d` is one night's move. Any other day is
``NaN``: a session still trading, a day with missing bars, a day whose bars were not downloaded.

**HAR-RV** (Corsi, 2009, in logs). For a horizon of h bars, a direct regression on the pairs whose
outcome is known at the origin (``app.analysis.volatility``'s fit, bands and walk-forward check):

.. math::
    \ln \overline{RV}_{t+1..t+h} = c + b_d \ln RV_t + b_w \ln \overline{RV}^{(5)}_t
        + b_m \ln \overline{RV}^{(22)}_t + e_t

with :math:`\overline{RV}^{(m)}_t` the mean of the last m days. A ``NaN`` day leaves the means
and the targets that hold it ``NaN``: nothing is filled in. The mean forecast is
:math:`\exp(\hat y)\,\overline{e^{e}}` (the smearing factor). A variance that does not move
leaves the regression without rank; the fit is then the least-squares solution of least norm.

**Known at a bar.** The volatility a tool reads at bar t is the value of bar t, or of bar t - 1
when bar t has none (the session still trading): the last complete session, one bar back at most.
"""

from __future__ import annotations

import math

import numpy as np

from app.analysis import volatility as vol
from app.indicators import hv
from app.models.bars import BarFrame, FloatArray, IntArray

STEP_S = 300
#: The least share of a session's 5m slots a complete session has.
COVERAGE = 0.9
#: The first bar must be in the first ``EDGE`` slots of the session and the last in its last.
EDGE = 2
Calendar = tuple[IntArray, IntArray, IntArray]
"""(session day numbers, open, close) of an exchange, UTC epoch seconds (``nyse_hours``)."""


def daily_rv(five: BarFrame, days: IntArray, calendar: Calendar) -> FloatArray:
    """:math:`RV_d` of each day number in ``days`` from the 5m bars ``five`` (the formulas
    above); ``NaN`` on a day that does not count."""
    out = np.full(len(days), np.nan)
    cal_days, opens, closes = calendar
    if five.session is None or len(five) == 0 or len(cal_days) == 0:
        return out
    at = np.minimum(np.searchsorted(cal_days, five.session), len(cal_days) - 1)
    regular = (cal_days[at] == five.session) & (opens[at] <= five.time) & (five.time < closes[at])
    at, time = at[regular], five.time[regular]
    o, c = five.open[regular], five.close[regular]
    if len(at) == 0:
        return out
    first = np.flatnonzero(np.concatenate(([True], at[1:] != at[:-1])))
    last = np.concatenate((first[1:], [len(at)])) - 1
    session = at[first]  # the calendar row of each session with bars
    r = np.log(c / np.concatenate(([np.nan], c[:-1])))
    r[first] = np.log(c[first] / o[first])
    inside = np.add.reduceat(r * r, first)
    slots = (closes[session] - opens[session]) // STEP_S
    closed = time[last] >= closes[session] - EDGE * STEP_S
    complete = (
        (last - first + 1 >= np.ceil(COVERAGE * slots))
        & (time[first] < opens[session] + EDGE * STEP_S)
        & closed
    )
    night = np.full(len(first), np.nan)
    follows = np.concatenate(([False], (session[1:] == session[:-1] + 1) & closed[:-1]))
    night[1:] = np.log(o[first[1:]] / c[last[:-1]])
    rv = np.where(complete & follows, night * night + inside, np.nan)
    i = np.minimum(np.searchsorted(cal_days[session], days), len(session) - 1)
    hit = cal_days[session][i] == days
    out[hit] = rv[i[hit]]
    return out


def known(x: FloatArray) -> FloatArray:
    """``x`` with each ``NaN`` replaced by the value of the bar before (one bar back at most)."""
    out = x.copy()
    gap = np.flatnonzero(~np.isfinite(x[1:])) + 1
    out[gap] = x[gap - 1]
    return out


def sigma_window(rv: FloatArray, m: int) -> FloatArray:
    """The per-bar realized volatility over the last ``m`` days: :math:`\\sqrt{\\overline{RV}}`."""
    return np.sqrt(vol.trailing_mean(rv, m))


def har_design(rv: FloatArray, h: int) -> tuple[vol.Matrix, FloatArray]:
    """(features, target) of the HAR-RV regression for a horizon of ``h`` bars."""
    cols = [np.log(np.maximum(vol.trailing_mean(rv, m), vol.FLOOR)) for m in vol.HAR]
    x = np.column_stack([np.ones(len(rv)), *cols])
    return x, np.log(np.maximum(vol.forward_mean(rv, h), vol.FLOOR))


def har_series(rv: FloatArray, h: int) -> FloatArray:
    """The HAR-RV forecast of the mean variance over the next ``h`` bars at every bar,
    walk-forward: refitted every ``REFIT`` bars on the pairs whose outcome is known by then
    (``NaN`` before the first fit and where a bar's features are not known)."""
    x, y = har_design(rv, h)
    out = np.full(len(rv), np.nan)
    for t in range(0, len(rv), vol.REFIT):
        fit = vol.har_fit(x, y, h, t)
        if fit is not None:
            beta, resid = fit
            out[t : t + vol.REFIT] = np.exp(x[t : t + vol.REFIT] @ beta) * np.mean(np.exp(resid))
    return out


def cone(
    frame: BarFrame,
    rv: FloatArray,
    squeeze_horizon: vol.Label = "month",
    threshold: float = 10.0,
    factor: float = 1.5,
) -> vol.Cone | None:
    """``app.analysis.volatility.cone`` of the realized variance ``rv`` (one value per bar of the
    daily ``frame``): the windows are means of :math:`RV`, the forecast is HAR-RV, and the scores
    are QLIKE against the realized variance of the next h bars."""
    n = len(frame)
    if n < hv.MIN_WINDOW + 1:
        return None
    per_year = float(hv.bars_per_year(frame.time)[-1])
    horizons: list[vol.Horizon] = []
    walks: dict[int, FloatArray] = {}
    for label, h in vol.horizon_bars(per_year).items():
        v = vol.trailing_mean(rv, h)
        values = np.sqrt(v[np.isfinite(v)])
        if len(values) < vol.MIN_WINDOWS or not np.isfinite(v[-1]):
            continue
        now = math.sqrt(float(v[-1]))
        x, y = har_design(rv, h)
        wf = vol.walk_forward(x, y, h, n - 1)
        walks[h] = wf[:, 2]
        horizons.append(
            vol.Horizon(
                label=label,
                bars=h,
                current=now,
                ci=vol.current_ci(rv[-h:], h, float(v[-1])),
                percentiles=tuple(float(p) for p in np.percentile(values, vol.PERCENTILES)),
                rank=float(100 * np.mean(values <= now)),
                forecast=vol.har_forecast(x, y, wf, v, h, n - 1),
            )
        )
    if not horizons:
        return None
    main = next((hz for hz in horizons if hz.label == squeeze_horizon), horizons[0])
    h = main.bars
    year = max(round(per_year), hv.MIN_WINDOW)
    trailing = vol.trailing_mean(rv, h)
    forecasts = {e: hv.rolling_variance(frame, e, h) for e in hv.ESTIMATORS}
    forecasts["realized_5m"] = trailing
    forecasts["har_rv"] = walks[h]
    overnight, downside = vol.shares(frame, h)
    return vol.Cone(
        estimator="realized_5m",
        bars_per_year=per_year,
        horizons=tuple(horizons),
        squeeze=vol.squeeze(frame, trailing, main.label, h, year, threshold, factor),
        overnight=overnight,
        downside=downside,
        scores=vol.scores(vol.forward_mean(rv, h), forecasts, h, rv, reference="realized_5m"),
        main=main,
    )
