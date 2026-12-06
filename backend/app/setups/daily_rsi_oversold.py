r"""RSI under 30 (DT6, ADR 0127): the registry's RSI (Wilder) of ``n`` closes under a line.

.. math:: \text{long}_t = \text{RSI}_t < L

False while the RSI is NaN (its warm-up).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from app.models.bars import BarFrame

SPEC: dict[str, Any] = {
    "description": "Matched: RSI(N) is under the line (the pack's RSI(14) under 30).",
    "params": {
        "n": {"type": "int", "default": 14, "min": 2, "max": 200, "label": "RSI length"},
        "line": {"type": "float", "default": 30.0, "min": 1, "max": 99, "label": "Under"},
    },
}


def rule(rsi: np.ndarray[Any, Any], line: float) -> np.ndarray[Any, Any]:
    return rsi < line  # NaN compares False


def signals(
    bars: BarFrame, params: dict[str, Any], ind: Callable[..., dict[str, Any]]
) -> dict[str, np.ndarray[Any, Any]]:
    rsi = ind("rsi", length=int(params["n"]))["rsi"]
    return {"long_entry": rule(rsi, float(params["line"]))}
