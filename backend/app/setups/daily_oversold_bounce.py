r"""Oversold bounce (DT6, ADR 0127): RSI under a line on the bar before, and a higher close now.

.. math:: \text{long}_t = \text{RSI}_{t-1} < L \;\wedge\; C_t > C_{t-1}

False at :math:`t = 0` and while the RSI is NaN.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from app.models.bars import BarFrame

SPEC: dict[str, Any] = {
    "description": "Matched: RSI(N) was under the line on the bar before, and the close is up "
    "(the pack's oversold bounce).",
    "params": {
        "n": {"type": "int", "default": 14, "min": 2, "max": 200, "label": "RSI length"},
        "line": {"type": "float", "default": 30.0, "min": 1, "max": 99, "label": "Under"},
    },
}


def rule(
    close: np.ndarray[Any, Any], rsi: np.ndarray[Any, Any], line: float
) -> np.ndarray[Any, Any]:
    out = np.zeros(len(close), dtype=np.bool_)
    out[1:] = (rsi[:-1] < line) & (close[1:] > close[:-1])
    return out


def signals(
    bars: BarFrame, params: dict[str, Any], ind: Callable[..., dict[str, Any]]
) -> dict[str, np.ndarray[Any, Any]]:
    rsi = ind("rsi", length=int(params["n"]))["rsi"]
    return {"long_entry": rule(bars.close, rsi, float(params["line"]))}
