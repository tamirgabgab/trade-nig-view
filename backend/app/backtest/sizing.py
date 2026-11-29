"""What the engine's sizing reads at each close (B3, ADR 0046): pure, causal, one value per bar.

* ``har_volatility``: the HAR forecast (V1, ``app.analysis.volatility``) of the mean variance over
  the next ``H`` bars, refitted every ``REFIT`` bars on the pairs whose outcome is known by then
  (walk-forward), as a volatility a year: :math:`\\sigma_t = \\sqrt{\\hat q_t\\,B}`.
* ``var99``: the one-bar 99 % VaR of a long and of a short, historical over the ``VAR_BARS``
  close-to-close returns up to the bar: :math:`-Q_{1\\%}(r)` and :math:`Q_{99\\%}(r)` (0 at least).

Both are NaN until they can be computed: a size that reads one opens nothing then.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.analysis.volatility import REFIT, har_features, har_fit, har_target
from app.models.bars import BarFrame, FloatArray

#: The forecast's horizon in bars: a week of daily bars.
H = 5
VAR_BARS = 250


@lru_cache(maxsize=8)
def har_volatility(frame: BarFrame, bars_per_year: float) -> FloatArray:
    """The volatility a year forecast at each bar's close (NaN before the first fit). Cached by
    the frame object (a research reruns one frame tens of times); callers only read it."""
    x = har_features(frame, H)
    y = har_target(frame, "yang_zhang", H)
    out = np.full(len(frame), np.nan)
    model: tuple[FloatArray, float] | None = None
    for t in range(len(frame)):
        if t % REFIT == 0:  # rows whose outcome ends by t only (har_fit)
            fit = har_fit(x, y, H, t)
            if fit is not None:
                beta, resid = fit
                model = (beta, float(np.mean(np.exp(resid))))
        if model is not None and np.isfinite(x[t]).all():
            beta, smear = model
            out[t] = math.sqrt(math.exp(float(x[t] @ beta)) * smear * bars_per_year)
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
