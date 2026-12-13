r"""News: how many headlines a bar has, against the symbol's usual (E9, ADR 0080).

With :math:`n_t` the headlines that came out after the previous bar's close and by this bar's
close (``app.data.news``: a headline after the close counts in the next session's bar), and
:math:`u_t` the median of the :math:`L` bars before it,

.. math::
    u_t = \operatorname{median}(n_{t-L}, \dots, n_{t-1}), \qquad
    \text{ratio}_t = \frac{n_t}{\max(u_t, 1)}

(a median under one headline counts as one, so a quiet symbol's first headline is not an
infinite ratio). Bar :math:`t` is **unusual** when it has at least :math:`m` headlines and at
least :math:`k` times the usual:

.. math:: n_t \ge m \quad\text{and}\quad \text{ratio}_t \ge k.

Defaults :math:`L = 60`, :math:`k = 3`, :math:`m = 3`. Counts only: a headline has no sentiment
score here, so the news says how much was written, never which way.

Outputs: ``count`` (:math:`n_t`), ``unusual`` (:math:`n_t` on an unusual bar, 0 on another, drawn
over the count in its own colour) and ``ratio``. ``NaN`` where a bar's headlines were not
downloaded (a symbol without news: Tel Aviv, indices, futures, currencies; before 2015; a window
not asked yet) and, for the ratio and ``unusual``, until :math:`L` known bars precede the bar.
Never a made-up zero. Warm-up :math:`L + 1` bars (a frame's first bar has no window).
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.analysis.conditions import BoolArray
from app.indicators import core
from app.indicators.registry import MIN_LOOKBACK, IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray

#: Window values per block of the median (bounds its temporaries to ~8 MB).
_BLOCK = 1 << 20


def usual(n: FloatArray, length: int) -> FloatArray:
    """:math:`u_t`: the median of the ``length`` bars before each bar; ``NaN`` while fewer
    precede it or one of them is ``NaN``."""
    out = core.nan_like(n)
    if len(n) <= length:
        return out
    windows = sliding_window_view(n[:-1], length)  # window j: bars j .. j + L - 1, before j + L
    rows = max(1, _BLOCK // length)
    for lo in range(0, len(windows), rows):
        out[length + lo : length + lo + rows] = np.median(windows[lo : lo + rows], axis=1)
    return out


def ratio(n: FloatArray, length: int) -> FloatArray:
    return n / np.maximum(usual(n, length), 1.0)


def unusual(n: FloatArray, length: int, factor: float, min_count: int) -> BoolArray:
    """Bars with at least ``min_count`` headlines and ``factor`` times the usual (False where
    unknown)."""
    with np.errstate(invalid="ignore"):
        return (n >= min_count) & (ratio(n, length) >= factor)


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = core.nan_like(frame.close) if frame.news is None else core.as_float(frame.news)
    length = int(params["length"])
    r = ratio(n, length)
    hit = unusual(n, length, float(params["factor"]), int(params["min_count"]))
    return {"count": n, "unusual": np.where(np.isnan(r), np.nan, np.where(hit, n, 0.0)), "ratio": r}


SPEC = IndicatorSpec(
    id="news",
    higher_interval=False,
    version=1,
    name="News (headlines a bar, against the usual)",
    short_name="News",
    category="volume",
    overlay=False,
    inputs=(),
    params=(
        ParamSpec("length", "int", 60, "Usual over (bars)", min=5, max=500, step=1),
        ParamSpec("factor", "float", 3.0, "Unusual at (x the usual)", min=1, max=20, step=0.5),
        ParamSpec("min_count", "int", 3, "Unusual from (headlines)", min=1, max=100, step=1),
    ),
    outputs=(
        OutputSpec(
            "count",
            "Headlines",
            "histogram",
            "#787B86",
            style={"up": "#787B86", "up_weak": "#787B86"},
        ),
        OutputSpec(
            "unusual",
            "Unusual",
            "histogram",
            "#FF6D00",
            style={"up": "#FF6D00", "up_weak": "#FF6D00"},
        ),
        OutputSpec("ratio", "x usual", "line", "#2962FF", line_width=1),
    ),
    warmup=lambda p: int(p["length"]) + 1,
    compute=compute,
    learn_slug="news",
    description="Headlines a bar (Benzinga, via Alpaca), in orange where the bar has at least 3 "
    "and 3 times its usual (the median of the 60 bars before): US stocks and ETFs, from 2015.",
    lookback=lambda p: max(MIN_LOOKBACK, int(p["length"]) + 2),
)
