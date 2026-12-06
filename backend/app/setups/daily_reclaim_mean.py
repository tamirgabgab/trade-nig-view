r"""Reclaim of the 20-day mean (DT6, ADR 0127): the close back above its simple moving average.

With :math:`M_t` the registry's ``sma`` of ``n`` closes:

.. math:: \text{long}_t = C_{t-1} < M_{t-1} \;\wedge\; C_t > M_t

False at :math:`t = 0` and while the mean is NaN (its warm-up).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from app.models.bars import BarFrame

SPEC: dict[str, Any] = {
    "description": "Matched: the close was under its N-bar mean on the bar before and is above it "
    "now (the pack's reclaim of the 20-day mean).",
    "params": {"n": {"type": "int", "default": 20, "min": 2, "max": 400, "label": "Mean of"}},
}


def rule(close: np.ndarray[Any, Any], mean: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    out = np.zeros(len(close), dtype=np.bool_)
    out[1:] = (close[:-1] < mean[:-1]) & (close[1:] > mean[1:])  # NaN compares False
    return out


def signals(
    bars: BarFrame, params: dict[str, Any], ind: Callable[..., dict[str, Any]]
) -> dict[str, np.ndarray[Any, Any]]:
    return {"long_entry": rule(bars.close, ind("sma", length=int(params["n"]))["ma"])}
