r"""Chandelier Exit (Le Beau): a trailing stop a multiple of the ATR from the highest close (long)
or the lowest close (short) of the last :math:`n` bars, as the common TradingView script
(everget's "Chandelier Exit"), with Buy and Sell where it flips.

With Wilder's ATR (``core.true_range``, RMA; Pine ``ta.atr``) and the extremes of the close
(or of the high and low with "Use close" off):

.. math:: \ell_t = \max_{k<n} C_{t-k} - m\,ATR_t, \qquad s_t = \min_{k<n} C_{t-k} + m\,ATR_t

each stop only tightens while the close stays on its side:

.. math:: L_t = \begin{cases} \max(\ell_t, L_{t-1}) & C_{t-1} > L_{t-1} \\ \ell_t & \text{otherwise}
   \end{cases}, \qquad
   S_t = \begin{cases} \min(s_t, S_{t-1}) & C_{t-1} < S_{t-1} \\ s_t & \text{otherwise} \end{cases}

(on the first bar with a stop, :math:`L_{t-1} = \ell_t` and :math:`S_{t-1} = s_t`, Pine's ``nz``).
The direction starts long and turns long when the close is above :math:`S_{t-1}`, short when it
is below :math:`L_{t-1}`. The line is :math:`L` while long (``long``, green) and :math:`S` while
short (``short``, red); ``signals`` is +1 (Buy) on the bar it turns long and -1 (Sell) on the bar
it turns short (also the first bar with a stop, if it starts short: Pine's ``var int dir = 1``), and ``direction`` (+1 / -1) is readable in alerts. Defaults ATR 22, multiple 3,
use close. Warm-up :math:`n - 1`. The stops depend on the previous bar's, so the core is a scalar
loop (as ``supertrend``).
"""

from __future__ import annotations

import math

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n, m = int(params["length"]), float(params["mult"])
    high, low, close = (core.as_float(x) for x in (frame.high, frame.low, frame.close))
    atr = m * core.rma(core.true_range(high, low, close), n)
    use_close = bool(params["use_close"])
    raw_long = core.highest(close if use_close else high, n) - atr
    raw_short = core.lowest(close if use_close else low, n) + atr
    long_line, short_line = core.nan_like(close), core.nan_like(close)
    signals, direction = core.nan_like(close), core.nan_like(close)
    prev_long = prev_short = prev_close = math.nan
    side = 1
    for t, (lo, sh, c) in enumerate(
        zip(raw_long.tolist(), raw_short.tolist(), close.tolist(), strict=True)
    ):
        if math.isnan(lo) or math.isnan(sh):
            prev_close = c
            continue
        before_long = lo if math.isnan(prev_long) else prev_long
        before_short = sh if math.isnan(prev_short) else prev_short
        stop_long = max(lo, before_long) if prev_close > before_long else lo
        stop_short = min(sh, before_short) if prev_close < before_short else sh
        new_side = 1 if c > before_short else -1 if c < before_long else side
        if new_side != side:
            signals[t] = float(new_side)
        side = new_side
        direction[t] = float(side)
        (long_line if side == 1 else short_line)[t] = stop_long if side == 1 else stop_short
        prev_long, prev_short, prev_close = stop_long, stop_short, c
    return {"long": long_line, "short": short_line, "signals": signals, "direction": direction}


SPEC = IndicatorSpec(
    id="chandelier",
    version=1,
    name="Chandelier Exit",
    short_name="CE",
    category="bands",
    overlay=True,
    inputs=("high", "low", "close"),
    params=(
        length_param(22, label="ATR period"),
        ParamSpec("mult", "float", 3.0, "ATR multiplier", min=0.01, max=100.0, step=0.1),
        ParamSpec("use_close", "bool", True, "Use close price for extremums"),
    ),
    outputs=(
        OutputSpec("long", "Long stop", "line", "#089981"),
        OutputSpec("short", "Short stop", "line", "#F23645"),
        OutputSpec(
            "signals",
            "Buy / Sell",
            "markers",
            "#089981",
            style={"up": "#089981", "down": "#F23645"},
        ),
        OutputSpec(
            "direction",
            "Direction (1 long, -1 short)",
            "line",
            "#787B86",
            style={"display": "legend"},
        ),
    ),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="chandelier-exit",
    description="A trailing stop 3 ATR from the highest or lowest close, with Buy and Sell "
    "where it flips.",
)
