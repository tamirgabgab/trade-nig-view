r"""Ichimoku Kinko Hyo (Hosoda): four midpoints of the recent range and the close, read together.

With the midpoint of the last :math:`k` bars' range
:math:`M_k(t) = \tfrac12\,(\max_{j<k} H_{t-j} + \min_{j<k} L_{t-j})`:

.. math:: \text{Tenkan}_t = M_{c}(t), \quad \text{Kijun}_t = M_{b}(t), \quad
   A_t = \tfrac12\,(\text{Tenkan}_t + \text{Kijun}_t), \quad B_t = M_{s}(t), \quad
   \text{Chikou}_t = C_t

with :math:`c, b, s` the conversion, base and span B lengths. **Every value at bar t uses bars
:math:`\le t` only**; the shifts are drawing only (``offsets``, ADR 0176): the leading spans
:math:`A, B` are drawn :math:`d - 1` bars to the RIGHT (past the last bar: the cloud ahead), the
lagging span :math:`d - 1` bars to the LEFT, where :math:`d` is the displacement (Pine's
``offset = displacement - 1``). The cloud under bar :math:`t` is therefore the spans of bar
:math:`t - d + 1`, given as ``cloud_a`` and ``cloud_b`` (not drawn; for rules:
"close above the cloud"). The lagging span is not readable by a rule: where it is drawn, it shows
a close the bar under it did not know yet. TradingView defaults: 9 / 26 / 52 / 26. Warm-up: the
cloud under the bar starts last, at :math:`s - 1 + d - 1`.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import MAX_OFFSET, length_param
from app.indicators.registry import MIN_LOOKBACK, IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray

CLOUD_UP = "rgba(67, 160, 71, 0.1)"
CLOUD_DOWN = "rgba(244, 67, 54, 0.1)"


def midpoint(frame: BarFrame, length: int) -> FloatArray:
    """The middle of the high-low range of the last ``length`` bars (Donchian's basis)."""
    return (core.highest(frame.high, length) + core.lowest(frame.low, length)) / 2.0


def lead(params: Params) -> int:
    """Bars the leading spans are drawn ahead (and the lagging span back): ``d - 1``."""
    return int(params["displacement"]) - 1


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    tenkan = midpoint(frame, int(params["conversion_length"]))
    kijun = midpoint(frame, int(params["base_length"]))
    span_a = (tenkan + kijun) / 2.0
    span_b = midpoint(frame, int(params["span_b_length"]))
    d = lead(params)
    return {
        "tenkan": tenkan,
        "kijun": kijun,
        "chikou": core.as_float(frame.close).copy(),
        "span_a": span_a,
        "span_b": span_b,
        "cloud_a": core.lagged(span_a, d),
        "cloud_b": core.lagged(span_b, d),
    }


def _lengths(params: Params) -> int:
    return max(int(params[k]) for k in ("conversion_length", "base_length", "span_b_length"))


SPEC = IndicatorSpec(
    id="ichimoku",
    higher_interval=False,
    version=1,
    name="Ichimoku Cloud",
    short_name="Ichimoku",
    category="bands",
    overlay=True,
    inputs=("high", "low", "close"),
    params=(
        length_param(9, "conversion_length", "Conversion line length"),
        length_param(26, "base_length", "Base line length"),
        length_param(52, "span_b_length", "Leading span B length"),
        ParamSpec("displacement", "int", 26, "Displacement", min=1, max=MAX_OFFSET, step=1),
    ),
    outputs=(
        OutputSpec("tenkan", "Conversion line", "line", "#2962FF", line_width=1),
        OutputSpec("kijun", "Base line", "line", "#B71C1C", line_width=1),
        OutputSpec("chikou", "Lagging span", "line", "#43A047", line_width=1, readable=False),
        OutputSpec(
            "span_a",
            "Leading span A",
            "line",
            "#A5D6A7",
            line_width=1,
            style={"fill_to": "span_b", "fill": CLOUD_UP, "fill_down": CLOUD_DOWN},
        ),
        OutputSpec("span_b", "Leading span B", "line", "#EF9A9A", line_width=1),
        OutputSpec(
            "cloud_a", "Cloud A (under the bar)", "line", "#A5D6A7", style={"display": "none"}
        ),
        OutputSpec(
            "cloud_b", "Cloud B (under the bar)", "line", "#EF9A9A", style={"display": "none"}
        ),
    ),
    warmup=lambda p: int(p["span_b_length"]) - 1 + lead(p),
    compute=compute,
    learn_slug="ichimoku",
    description="Tenkan, Kijun and a cloud drawn ahead: trend, support and momentum in one view.",
    lookback=lambda p: max(_lengths(p) + lead(p), MIN_LOOKBACK),
    offsets=lambda p: {"span_a": lead(p), "span_b": lead(p), "chikou": -lead(p)},
)
