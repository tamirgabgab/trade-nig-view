r"""Bull flag and its breakout (DT6, ADR 0127), on closes only: a pole, a tight flag, and a close
above the flag.

With the pole's ``p`` bars, the flag's ``f`` bars, the rise ``r`` % and the range ``w`` %:

.. math:: \frac{C_{t-f}}{C_{t-f-p}} - 1 > \frac{r}{100},\qquad
   \frac{\max_{1 \le j \le f} C_{t-j}}{\min_{1 \le j \le f} C_{t-j}} - 1 \le \frac{w}{100},\qquad
   C_t > \max_{1 \le j \le f} C_{t-j}

The pole runs from :math:`C_{t-f-p}` to the flag's first close :math:`C_{t-f}`; the flag is the
``f`` closes before :math:`t`. False for :math:`t < f + p` and on any NaN close.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from app.models.bars import BarFrame

SPEC: dict[str, Any] = {
    "description": "Matched: a rise of more than R % over the pole, then F closes inside W %, "
    "then a close above the flag (the pack's bull flag, with its breakout).",
    "params": {
        "pole": {"type": "int", "default": 10, "min": 1, "max": 200, "label": "Pole bars"},
        "flag": {"type": "int", "default": 5, "min": 2, "max": 100, "label": "Flag bars"},
        "rise_pct": {"type": "float", "default": 10.0, "min": 0, "max": 1000, "label": "Rise %"},
        "range_pct": {"type": "float", "default": 5.0, "min": 0, "max": 100, "label": "Range %"},
    },
}


def rule(
    close: np.ndarray[Any, Any], pole: int, flag: int, rise_pct: float, range_pct: float
) -> np.ndarray[Any, Any]:
    n = len(close)
    out = np.zeros(n, dtype=np.bool_)
    start = flag + pole
    if n <= start:
        return out
    windows = np.lib.stride_tricks.sliding_window_view(close, flag)[:-1]  # closes t-f .. t-1
    hi, lo = windows.max(axis=1)[pole:], windows.min(axis=1)[pole:]
    t = np.arange(start, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        rose = close[t - flag] / close[t - flag - pole] - 1 > rise_pct / 100
        tight = hi / lo - 1 <= range_pct / 100
    out[start:] = rose & tight & (close[start:] > hi)
    return out


def signals(
    bars: BarFrame, params: dict[str, Any], ind: Callable[..., dict[str, Any]]
) -> dict[str, np.ndarray[Any, Any]]:
    p = params
    return {
        "long_entry": rule(
            bars.close, int(p["pole"]), int(p["flag"]), float(p["rise_pct"]), float(p["range_pct"])
        )
    }
