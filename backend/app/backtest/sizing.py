"""What the engine's sizing reads at each close (B3, ADR 0046): pure, causal, one value per bar.

* ``har_volatility``: the HAR forecast (V1, ``app.analysis.volatility``) of the mean variance over
  the next ``H`` bars, refitted every ``REFIT`` bars on the pairs whose outcome is known by then
  (walk-forward), as a volatility a year: :math:`\\sigma_t = \\sqrt{\\hat q_t\\,B}`.
* ``var99``: the one-bar 99 % VaR of a long and of a short, historical over the ``VAR_BARS``
  close-to-close returns up to the bar: :math:`-Q_{1\\%}(r)` and :math:`Q_{99\\%}(r)` (0 at least).

Both are NaN until they can be computed: a size that reads one opens nothing then.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.analysis.volatility import MIN_INDEPENDENT, MIN_TRAIN, REFIT, har_features, har_target
from app.models.bars import BarFrame, FloatArray

#: The forecast's horizon in bars: a week of daily bars.
H = 5
VAR_BARS = 250
#: Below this condition number of X'X the running sums' solve is within 1e-12 of ``har_fit``'s
#: least squares (its error is about the condition number times the machine epsilon).
COND = 1e4


@lru_cache(maxsize=8)
def har_volatility(frame: BarFrame, bars_per_year: float) -> FloatArray:
    """The volatility a year forecast at each bar's close (NaN before the first fit).

    Each refit is ``har_fit``'s least squares solved from running sums :math:`X^\\top X` and
    :math:`X^\\top y` (a refit only adds rows), on the columns centred at the first usable row so
    that :math:`X^\\top X` stays well conditioned; past ``COND``, the least squares on the rows
    themselves. It matches ``har_fit`` to 1e-12 (V1a-5, ADR 0053). Cached by the frame object (a
    leaderboard reruns a symbol's frame at every point, a research one frame tens of times);
    callers only read it."""
    x = har_features(frame, H)
    y = har_target(frame, "yang_zhang", H)
    rows = np.flatnonzero(np.isfinite(y) & np.isfinite(x).all(axis=1))
    out = np.full(len(frame), np.nan)
    if len(rows) == 0:
        return out
    x[:, 1:] -= x[rows[0], 1:].copy()  # centred: the slopes and the fitted values do not move
    xs, ys = x[rows], y[rows]
    k = x.shape[1]
    xtx, xty, used = np.zeros((k, k)), np.zeros(k), 0
    model: tuple[FloatArray, float] | None = None
    for t in range(0, len(frame), REFIT):
        m = int(np.searchsorted(rows, t - H, side="right"))  # the rows s with s + H <= t
        xtx += xs[used:m].T @ xs[used:m]
        xty += xs[used:m].T @ ys[used:m]
        used = m
        if m >= max(MIN_TRAIN, MIN_INDEPENDENT * H):
            if np.linalg.cond(xtx) < COND:
                beta = np.linalg.solve(xtx, xty)
            else:  # nearly collinear features: har_fit's own least squares on the rows
                beta = np.linalg.lstsq(xs[:m], ys[:m], rcond=None)[0]
            model = (beta, float(np.mean(np.exp(ys[:m] - xs[:m] @ beta))))
        if model is not None:  # NaN where a bar's features are not known yet
            beta, smear = model
            out[t : t + REFIT] = np.sqrt(np.exp(x[t : t + REFIT] @ beta) * smear * bars_per_year)
    return out


@lru_cache(maxsize=8)
def var99(frame: BarFrame) -> tuple[FloatArray, FloatArray]:
    """(long, short) one-bar 99 % VaR at each close, fractions of the position (NaN before
    ``VAR_BARS`` returns)."""
    long_, short = np.full(len(frame), np.nan), np.full(len(frame), np.nan)
    r = frame.close[1:] / frame.close[:-1] - 1
    if len(r) >= VAR_BARS:
        windows = sliding_window_view(r, VAR_BARS)
        low, high = np.quantile(windows, (0.01, 0.99), axis=1)
        long_[VAR_BARS:] = np.maximum(-low, 0.0)
        short[VAR_BARS:] = np.maximum(high, 0.0)
    return long_, short
