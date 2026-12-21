r"""Chande Momentum Oscillator (Chande and Kroll): the gains less the losses of the last
:math:`n` bars over their sum, as TradingView's built-in.

.. math:: U_t = \max(x_t - x_{t-1}, 0), \quad D_t = \max(x_{t-1} - x_t, 0), \qquad
   \mathrm{CMO}_t = 100\,\frac{\sum_{k<n} U_{t-k} - \sum_{k<n} D_{t-k}}
   {\sum_{k<n} U_{t-k} + \sum_{k<n} D_{t-k}}

Plain sums, Chande's definition: TA-Lib's ``CMO`` smooths the gains and losses with Wilder's RMA
(which makes it :math:`2\,\mathrm{RSI} - 100`). A window with no move at all is 0/0: ``NaN``.
From -100 to +100; Chande's levels +50 / -50. Defaults length 9, close. Warm-up :math:`n`.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    x = core.source(frame, str(params["source"]))
    change = x - core.lagged(x, 1)
    ones = np.ones(n)
    up = core.fir(np.maximum(change, 0.0), ones)
    down = core.fir(np.maximum(-change, 0.0), ones)
    total = up + down
    out = np.divide(up - down, total, out=np.full_like(total, np.nan), where=total > 0)
    return {"cmo": 100.0 * out}


SPEC = IndicatorSpec(
    id="cmo",
    version=1,
    name="Chande Momentum Oscillator",
    short_name="ChandeMO",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close"),
    params=(length_param(9), source_param()),
    outputs=(OutputSpec("cmo", "ChandeMO", "line", "#2962FF"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="chande-momentum",
    description="The gains less the losses of the last bars over their sum, -100 to +100.",
    levels=(50.0, 0.0, -50.0),
)
