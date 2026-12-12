r"""ADX and DMI (Wilder): how strong the trend is, and which side leads.

Directional moves from bar :math:`t-1` to :math:`t` (none on bar 0):

.. math::

    u_t = H_t - H_{t-1}, \qquad d_t = L_{t-1} - L_t, \qquad
    DM^+_t = \begin{cases} u_t & u_t > d_t,\ u_t > 0 \\ 0 & \text{otherwise} \end{cases}, \qquad
    DM^-_t = \begin{cases} d_t & d_t > u_t,\ d_t > 0 \\ 0 & \text{otherwise} \end{cases}

With the true range :math:`TR_t` (none on bar 0: Pine ``ta.tr``, not ``ta.tr(true)``) and
Wilder's RMA of length :math:`n` (``di_length``):

.. math::

    DI^\pm_t = 100\,\frac{\mathrm{RMA}_n(DM^\pm)_t}{\mathrm{RMA}_n(TR)_t}, \qquad
    DX_t = \frac{|DI^+_t - DI^-_t|}{DI^+_t + DI^-_t}, \qquad
    ADX_t = 100\,\mathrm{RMA}_m(DX)_t

(:math:`m` = ``adx_smoothing``; :math:`DX = 0` where both DIs are 0, and a DI where the average
true range is 0 keeps its last value: Pine's ``ta.dmi`` with ``fixnan``). Each RMA is seeded by the
SMA of its first values (``core.rma``). TradingView defaults: 14 and 14; levels 20 and 25 (under
20 no trend to speak of, over 25 a trend). Warm-up: the DIs :math:`n` (bar 0 has no move), the ADX
:math:`n + m - 1`. TA-Lib's ``PLUS_DI``, ``MINUS_DI`` and ``ADX`` seed Wilder's sums differently:
the same values once the seeds have faded.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def _fixnan(x: FloatArray) -> FloatArray:
    """Each NaN after the first value replaced by the last value before it (Pine ``fixnan``)."""
    index = np.where(np.isnan(x), -1, np.arange(len(x)))
    last = np.maximum.accumulate(index) if len(x) else index
    return np.where(last >= 0, x[np.maximum(last, 0)], np.nan)


def dmi(
    high: FloatArray, low: FloatArray, close: FloatArray, di_length: int, adx_length: int
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """(+DI, -DI, ADX) as the module docstring says."""
    high, low, close = core.as_float(high), core.as_float(low), core.as_float(close)
    up, down = core.nan_like(high), core.nan_like(high)
    up[1:], down[1:] = high[1:] - high[:-1], low[:-1] - low[1:]
    with np.errstate(invalid="ignore"):
        plus_dm = np.where((up > down) & (up > 0), up, 0.0)
        minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    plus_dm[:1] = minus_dm[:1] = np.nan
    tr = core.true_range(high, low, close)
    tr[:1] = np.nan
    atr = core.rma(tr, di_length)
    ok = atr > 0
    plus, minus = core.nan_like(high), core.nan_like(high)
    np.divide(100.0 * core.rma(plus_dm, di_length), atr, out=plus, where=ok)
    np.divide(100.0 * core.rma(minus_dm, di_length), atr, out=minus, where=ok)
    plus, minus = _fixnan(plus), _fixnan(minus)
    total = plus + minus
    dx = np.abs(plus - minus) / np.where(total == 0, 1.0, total)
    return plus, minus, 100.0 * core.rma(dx, adx_length)


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    plus, minus, adx = dmi(
        frame.high,
        frame.low,
        frame.close,
        int(params["di_length"]),
        int(params["adx_length"]),
    )
    return {"adx": adx, "plus_di": plus, "minus_di": minus}


SPEC = IndicatorSpec(
    id="adx",
    version=1,
    name="ADX and DMI",
    short_name="ADX",
    category="oscillators",
    overlay=False,
    inputs=("high", "low", "close"),
    params=(
        length_param(14, name="adx_length", label="ADX smoothing"),
        length_param(14, name="di_length", label="DI length"),
    ),
    outputs=(
        OutputSpec("adx", "ADX", "line", "#FF6D00"),
        OutputSpec("plus_di", "+DI", "line", "#089981", line_width=1),
        OutputSpec("minus_di", "-DI", "line", "#F23645", line_width=1),
    ),
    warmup=lambda p: int(p["di_length"]) + int(p["adx_length"]) - 1,
    compute=compute,
    learn_slug="adx",
    description="Trend strength (ADX: under 20 no trend, over 25 a trend) and which side leads "
    "(+DI over -DI: the up moves).",
    levels=(20.0, 25.0),
)
