r"""Anchored VWAP (QB6, ADR 0150): the volume-weighted average price from a chosen bar on.

.. math:: \mathrm{AVWAP}_t = \frac{\sum_{i=a}^{t} p_i V_i}{\sum_{i=a}^{t} V_i}, \qquad t \ge a

where :math:`a` is the anchor's bar and :math:`p` the source (default hlc3); NaN before it and
while the volume since it is 0. The anchor (``anchor``, a time: UTC epoch seconds, as a drawing's)
is placed by the Anchored VWAP tool of the chart's toolbar, a click on a bar; 0 means not placed
yet (every value NaN). The tool stores the open time of the bar clicked, so on the interval it was
placed on the anchor is that bar; on another interval its bar is the **first bar at or after** it:

* daily and longer bars: the first bar of the anchor's day or later (on weekly bars, an anchor
  placed inside a week on daily bars starts at the next week's bar);
* intraday bars: the first bar opening at or after the anchor, and an anchor at 00:00 UTC (a day:
  one placed on daily bars) starts at the first bar of that day's session (not at the previous
  evening's extended hours, which can open after midnight UTC).

"At or after", never "the bar before": a bar's value then never changes when later bars arrive
(the no-lookahead rule; the bar containing an instant is known only once the next bar opens). An
anchor before the first loaded bar, or after the last, has no bar: every value NaN, since the
sums from it cannot be known. The running sums restart from zero at the anchor (exact, not a
difference of global sums). The vwap indicator is the same average anchored to each session.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import source_param
from app.indicators.obv import WHOLE_HISTORY
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray

#: The latest anchor accepted (the year 2200): any bar's time fits.
MAX_ANCHOR = 7_258_118_400


def anchor_bar(frame: BarFrame, anchor: int) -> int | None:
    """The index of the anchor's bar in ``frame`` (as the module docstring says), or None."""
    time = frame.time
    if anchor <= 0 or len(time) == 0:
        return None
    day = anchor // SECONDS_PER_DAY
    if frame.session is None:  # daily and longer: the first bar of the anchor's day or after
        days = time // SECONDS_PER_DAY
        first = int(np.searchsorted(days, day, side="left"))
        return None if day < days[0] or first == len(time) else first
    if anchor % SECONDS_PER_DAY == 0:  # a day on intraday bars: its session's first bar
        first = int(np.searchsorted(frame.session, day, side="left"))
        return None if day < frame.session[0] or first == len(time) else first
    first = int(np.searchsorted(time, anchor, side="left"))
    return None if anchor < time[0] or first == len(time) else first


def avwap(price: FloatArray, volume: FloatArray, start: int | None) -> FloatArray:
    """The running VWAP from bar ``start`` on (all NaN without one)."""
    out = core.nan_like(price)
    if start is None:
        return out
    total = np.cumsum(volume[start:])
    ok = total > 0
    out[start:][ok] = np.cumsum((price * volume)[start:])[ok] / total[ok]
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    x = core.source(frame, str(params["source"]))
    start = anchor_bar(frame, int(params["anchor"]))
    return {"vwap": avwap(x, core.as_float(frame.volume), start)}


SPEC = IndicatorSpec(
    id="avwap",
    version=1,
    name="Anchored VWAP",
    short_name="AVWAP",
    category="volume",
    overlay=True,
    inputs=("high", "low", "close", "volume"),
    params=(
        ParamSpec("anchor", "time", 0, "Anchor", min=0, max=MAX_ANCHOR),
        source_param("hlc3"),
    ),
    outputs=(OutputSpec("vwap", "AVWAP", "line", "#E91E63"),),
    warmup=lambda _p: 0,
    compute=compute,
    learn_slug="avwap",
    description="The volume-weighted average price from the bar you anchor it to (the "
    "toolbar's Anchored VWAP tool, then a click on a bar).",
    # Back to the anchor, wherever it is.
    lookback=lambda _p: WHOLE_HISTORY,
)
