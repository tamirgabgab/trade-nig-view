r"""20-day closing high (DT6, ADR 0127): the close above every close of the ``n`` bars before it.

.. math:: \text{long}_t = C_t > \max_{1 \le j \le n} C_{t-j}

False for :math:`t < n` (fewer than ``n`` closes before it) and on any NaN close.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from app.models.bars import BarFrame

SPEC: dict[str, Any] = {
    "description": "Matched: the close is above every close of the N bars before it (the pack's "
    "20-day closing high).",
    "params": {"n": {"type": "int", "default": 20, "min": 2, "max": 400, "label": "Closes"}},
}


def rule(close: np.ndarray[Any, Any], n: int) -> np.ndarray[Any, Any]:
    out = np.zeros(len(close), dtype=np.bool_)
    if len(close) > n:
        prior = np.lib.stride_tricks.sliding_window_view(close, n)[:-1].max(axis=1)
        out[n:] = close[n:] > prior  # NaN compares False
    return out


def signals(
    bars: BarFrame, params: dict[str, Any], ind: Callable[..., dict[str, Any]]
) -> dict[str, np.ndarray[Any, Any]]:
    return {"long_entry": rule(bars.close, int(params["n"]))}
