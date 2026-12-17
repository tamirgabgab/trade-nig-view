r"""Aroon (Chande, 1995): how many bars ago the highest high and the lowest low of the last
:math:`n + 1` bars were, as a share of :math:`n`.

.. math:: \mathrm{Up}_t = 100\,\frac{n - a_t}{n}, \quad
   a_t = \min\{\,k \le n : H_{t-k} = \max_{j \le n} H_{t-j}\,\}

and :math:`\mathrm{Down}_t` alike with the lows' minimum. 100: the high (low) is this bar; 0: it
is :math:`n` bars old, about to leave the window. On a tie the newest bar counts, as TA-Lib's
``AROON`` (TradingView's tie is not documented). TradingView default: length 14 (a window of 15
bars).
Warm-up :math:`n`.
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray

BLOCK = 1 << 20  # window values per block


def bars_since_extreme(x: FloatArray, length: int, sign: float) -> FloatArray:
    """Bars back to the newest maximum (``sign`` +1) or minimum (-1) of the last ``length + 1``
    values; ``NaN`` before bar ``length`` and where the window holds a ``NaN``."""
    y = sign * core.as_float(x)
    out = core.nan_like(y)
    if len(y) <= length:
        return out
    windows = sliding_window_view(y, length + 1)
    rows = max(1, BLOCK // (length + 1))  # argmax copies its rows: a long length in blocks
    for lo in range(0, len(windows), rows):
        newest_first = windows[lo : lo + rows, ::-1]
        since = np.argmax(newest_first, axis=1).astype(np.float64)  # first = newest on a tie
        since[np.isnan(newest_first).any(axis=1)] = np.nan
        out[length + lo : length + lo + len(since)] = since
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    up = 100.0 * (n - bars_since_extreme(frame.high, n, 1.0)) / n
    down = 100.0 * (n - bars_since_extreme(frame.low, n, -1.0)) / n
    return {"up": up, "down": down}


SPEC = IndicatorSpec(
    id="aroon",
    version=1,
    name="Aroon",
    short_name="Aroon",
    category="oscillators",
    overlay=False,
    inputs=("high", "low"),
    params=(length_param(14),),
    outputs=(
        OutputSpec("up", "Aroon Up", "line", "#FB8C00"),
        OutputSpec("down", "Aroon Down", "line", "#2962FF"),
    ),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="aroon",
    description="How recent the highest high and the lowest low are, from 0 to 100.",
)
