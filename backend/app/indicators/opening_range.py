r"""Opening range: the high and low of each session's first ``m`` minutes, from the bar that
closes it.

For a session whose first bar starts at :math:`T_0`, the range bars are those starting before
:math:`T_0 + 60m`. The range is known at the close of the bar :math:`k` with
:math:`\tau_k + \ell_k \ge T_0 + 60m`, where :math:`\ell_k` is the bar length known by then (the
shortest step between two bars of one session up to bar :math:`k`; 0 before any). That bar and
every later bar :math:`t` of the session get

.. math:: H^{OR}_t = \max_{T_0 \le \tau_j \le \tau_k,\ \tau_j < T_0 + 60m} H_j, \qquad
   L^{OR}_t = \min_{T_0 \le \tau_j \le \tau_k,\ \tau_j < T_0 + 60m} L_j

and the bars before it ``NaN``. With a bar missing at the range's end (or no bar length known yet),
the first bar after the range closes it; with a gap before any step of one bar (in the data's first
session), :math:`\ell_k` is too long and the range closes a bar early. Publishing the range on its
own last bar (version 2, ADR 0054) lets a close above it on the very next bar cross it. The
session is the bar's trading session (``BarFrame.session``); on daily and longer bars there is none,
and every value is ``NaN``. On extended-hours bars the range is the regular open's (09:30), and the
pre-market bars are ``NaN`` (``regular_session``, ADR 0058). A bar longer than the range (a 1h bar,
a 30-minute range) is the range on its own.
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
    new = np.concatenate(([True], s[1:] != s[:-1]))
    # The bar length known at each bar: the shortest step inside a session so far (0: none yet).
    steps = np.where(new[1:], np.inf, np.diff(t).astype(np.float64))
    length = np.minimum.accumulate(np.concatenate(([np.inf], steps)))
    length[np.isinf(length)] = 0.0
    starts: list[int] = np.flatnonzero(new).tolist()
    for a, e in zip(starts, [*starts[1:], len(frame)], strict=True):
        end = int(t[a]) + span
        closing = t[a:e] + length[a:e] >= end  # this bar closes the range, or is after it
        if not closing.any():
            continue  # the session ends inside its range
        k = a + int(np.argmax(closing))
        last = k + 1 if t[k] < end else k  # the range's bars: a to last - 1
        high[k:e] = frame.high[a:last].max()
        low[k:e] = frame.low[a:last].min()
    return {"high": high, "low": low}


SPEC = IndicatorSpec(
    id="opening_range",
    higher_interval=False,
    version=3,  # 3: on extended hours, from the regular open (ADR 0058)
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
    regular_session=True,
    intraday_only=True,
    learn_slug="opening-range",
    description="The high and low of each session's first minutes, from the bar that closes "
    "them (intraday bars only).",
    lookback=lambda _p: WHOLE_HISTORY,
)
