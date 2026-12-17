r"""Parabolic SAR (Wilder, 1978): a trailing stop that speeds up toward the price while the trend
makes new extremes, and flips to the other side when the price crosses it.

In an up trend the SAR is below the bars: with the extreme point :math:`EP` (the highest high of
the trend) and the acceleration factor :math:`a`,

.. math:: S_t = S_{t-1} + a\,(EP - S_{t-1}), \qquad S_t \le \min(L_{t-1}, L_{t-2})

and each new high moves :math:`EP` to it and :math:`a` up by the increment, to the maximum. When
:math:`S_t > L_t` the trend flips down: :math:`S_t = \max(H_t, EP)`, :math:`EP = L_t`,
:math:`a` = start. The down trend is the mirror (above the bars, the lowest low,
:math:`S_t \ge \max(H_{t-1}, H_{t-2})`).

Pine ``ta.sar`` exactly, its order included: the first trend is set on bar 1 by
:math:`C_1 > C_0` (up from :math:`S = L_0`, :math:`EP = H_1`; else down from :math:`H_0`,
:math:`EP = L_1`), and on a trend's first bar :math:`EP` and :math:`a` are not moved. TA-Lib's
``SAR`` decides the first trend from the first two bars' directional movement, so its values agree
from the first flip both share. Each value depends on the previous one, its extreme point and its
factor: a recursion with branches cannot be vectorised, so the core is a scalar loop over the
bars (as ``supertrend``). TradingView defaults: start 0.02, increment 0.02, maximum 0.2, drawn as
dots. First value on bar 1.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray


def psar(
    high: FloatArray, low: FloatArray, close: FloatArray, start: float, step: float, cap: float
) -> FloatArray:
    """Pine's ``ta.sar(start, step, cap)`` (module docstring); ``NaN`` on bar 0."""
    high, low, close = core.as_float(high), core.as_float(low), core.as_float(close)
    out = core.nan_like(close)
    if len(close) < 2:  # noqa: PLR2004 - bar 1 starts the first trend
        return out
    below = bool(close[1] > close[0])  # the SAR under the bars: an up trend
    ep = float(high[1] if below else low[1])
    sar = float(low[0] if below else high[0])
    af = start
    for t in range(1, len(close)):
        first = t == 1
        sar += af * (ep - sar)
        if below and sar > low[t]:
            first, below, af = True, False, start
            sar, ep = max(float(high[t]), ep), float(low[t])
        elif not below and sar < high[t]:
            first, below, af = True, True, start
            sar, ep = min(float(low[t]), ep), float(high[t])
        if not first:
            if below and high[t] > ep:
                ep, af = float(high[t]), min(af + step, cap)
            elif not below and low[t] < ep:
                ep, af = float(low[t]), min(af + step, cap)
        if below:
            sar = min(sar, float(low[t - 1]), float(low[t - 2]) if t > 1 else sar)
        else:
            sar = max(sar, float(high[t - 1]), float(high[t - 2]) if t > 1 else sar)
        out[t] = sar
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    start, step, cap = (float(params[k]) for k in ("start", "increment", "maximum"))
    return {"sar": psar(frame.high, frame.low, frame.close, start, step, cap)}


def _factor(name: str, default: float, label: str) -> ParamSpec:
    return ParamSpec(name, "float", default, label, min=0.001, max=1.0, step=0.01)


SPEC = IndicatorSpec(
    id="psar",
    version=1,
    name="Parabolic SAR",
    short_name="SAR",
    category="bands",
    overlay=True,
    inputs=("high", "low", "close"),
    params=(
        _factor("start", 0.02, "Start"),
        _factor("increment", 0.02, "Increment"),
        _factor("maximum", 0.2, "Maximum"),
    ),
    outputs=(OutputSpec("sar", "SAR", "line", "#2962FF", style={"line_style": "dots"}),),
    warmup=lambda _p: 1,
    compute=compute,
    learn_slug="parabolic-sar",
    description="A trailing stop under an up trend and over a down trend; it flips when crossed.",
)
