r"""Opening range: the high and low of each session's first ``m`` minutes, from the bar after it.

For a session whose first bar starts at :math:`T_0`, the range bars are those starting before
:math:`T_0 + 60m`; every later bar :math:`t` of the session gets

.. math:: H^{OR}_t = \max_{T_0 \le \tau_k < T_0 + 60m} H_k, \qquad
   L^{OR}_t = \min_{T_0 \le \tau_k < T_0 + 60m} L_k

and the range bars themselves ``NaN`` (the range is not known until its last bar has closed).
The session is the bar's trading session (``BarFrame.session``); on daily and longer bars there is
none, and every value is ``NaN``. A bar longer than the range (a 1h bar, a 30-minute range) is
the range on its own.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.obv import WHOLE_HISTORY
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    high, low = core.nan_like(frame.high), core.nan_like(frame.low)
    if frame.session is None or len(frame) == 0:
        return {"high": high, "low": low}
    span = int(params["minutes"]) * 60
    s, t = frame.session, frame.time
    starts: list[int] = np.flatnonzero(np.concatenate(([True], s[1:] != s[:-1]))).tolist()
    for a, e in zip(starts, [*starts[1:], len(frame)], strict=True):
        k = a + int(np.searchsorted(t[a:e], int(t[a]) + span))  # the first bar after the range
        high[k:e] = frame.high[a:k].max()
        low[k:e] = frame.low[a:k].min()
    return {"high": high, "low": low}


SPEC = IndicatorSpec(
    id="opening_range",
    version=1,
    name="Opening Range",
    short_name="OR",
    category="structure",
    overlay=True,
    inputs=("high", "low"),
    params=(ParamSpec("minutes", "int", 30, "Minutes", min=1, max=390, step=1),),
    outputs=(
        OutputSpec("high", "OR high", "line", "#089981", line_width=1, style={"line_type": "step"}),
        OutputSpec("low", "OR low", "line", "#F23645", line_width=1, style={"line_type": "step"}),
    ),
    warmup=lambda _p: 0,
    compute=compute,
    learn_slug="opening-range",
    description="The high and low of each session's first minutes, from the bar after them "
    "(intraday bars only).",
    lookback=lambda _p: WHOLE_HISTORY,
)
