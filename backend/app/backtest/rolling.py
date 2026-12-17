r"""Rolling statistics of a return series (XY1; AG5's rolling Sharpe, moved here and widened).

Over the :math:`w` returns ending at each one, with :math:`P` periods a year and the risk-free rate
of a period :math:`r_{f,p} = (1 + r_f)^{1/P} - 1` taken off the mean (Settings > Calculations, as
the run's own Sharpe, ``app.backtest.metrics``):

.. math:: S_t = \sqrt{P}\,\frac{\overline{r} - r_{f,p}}{s}, \qquad \sigma_t = \sqrt{P}\,s

:math:`s` the window's deviation (``ddof`` 1, the sample one, or 0, the population one). A window
with no spread (:math:`s = 0`: out of the market all along) has no Sharpe: ``flat``, 0 for Agents'
forward record (AG5, its numbers as before), NaN for a backtest. The rolling beta is
:func:`app.indicators.benchmark.rolling_beta`, not repeated here.

A backtest reads them on **session returns**: the equity at each session's last bar
(:func:`session_closes`), the returns from the capital (``metrics.bar_returns``).
"""

from __future__ import annotations

import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.models.bars import FloatArray, IntArray

#: Sessions a year (a coin's 365: it trades every day).
SESSIONS = 252
COIN_SESSIONS = 365


def rolling_sharpe(
    r: FloatArray,
    window: int,
    *,
    periods: int = SESSIONS,
    ddof: int = 1,
    risk_free_pct: float = 0.0,
    flat: float = 0.0,
) -> FloatArray:
    """:math:`S_t` of each ``window`` returns ending at each one from the ``window``-th (one value
    a window: ``len(r) - window + 1``; empty when ``r`` is shorter)."""
    if len(r) < window:
        return np.array([])
    w = sliding_window_view(r, window)
    sd = w.std(axis=1, ddof=ddof)
    rf = (1 + risk_free_pct / 100) ** (1 / periods) - 1 if risk_free_pct else 0.0
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(sd > 0, (w.mean(axis=1) - rf) / sd, flat) * math.sqrt(periods)


def rolling_volatility(
    r: FloatArray, window: int, *, periods: int = SESSIONS, ddof: int = 1
) -> FloatArray:
    """:math:`\\sigma_t` of each ``window`` returns, as :func:`rolling_sharpe` lays them out."""
    if len(r) < window:
        return np.array([])
    return sliding_window_view(r, window).std(axis=1, ddof=ddof) * math.sqrt(periods)


def session_closes(days: IntArray) -> IntArray:
    """The index of each session's last bar (``days``: each bar's session day, ascending)."""
    return np.flatnonzero(np.append(np.diff(days) != 0, True))


def padded(values: FloatArray, n: int) -> list[float | None]:
    """``values`` (one a window) on ``n`` points: None during the warm-up and where not finite."""
    out: list[float | None] = [None] * (n - len(values))
    out += [float(v) if math.isfinite(v) else None for v in values]
    return out
