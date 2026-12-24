r"""Squeeze Momentum (LazyBear's script after John Carter's TTM Squeeze): the Bollinger Bands
against the Keltner Channel, and the close's momentum against the range's midpoint.

The bands and the channel, both around an SMA of the close over their own length:

.. math:: \mathrm{BB}^\pm_t = \mathrm{SMA}_b(C)_t \pm m_b\,\sigma_b(C)_t, \qquad
   \mathrm{KC}^\pm_t = \mathrm{SMA}_k(C)_t \pm m_k\,\mathrm{SMA}_k(R)_t

with the population :math:`\sigma` (``core.stdev``) and the range :math:`R` the true range
(Pine's ``tr``, empty on bar 0) or :math:`H - L`. The state:

.. math:: S_t = \begin{cases}
   +1 & \mathrm{BB}^- > \mathrm{KC}^- \text{ and } \mathrm{BB}^+ < \mathrm{KC}^+ \ \text{(on)} \\
   -1 & \mathrm{BB}^- < \mathrm{KC}^- \text{ and } \mathrm{BB}^+ > \mathrm{KC}^+ \ \text{(off)} \\
   0 & \text{otherwise (mixed)}
   \end{cases}

and the momentum, the end point of a least-squares line (Pine ``ta.linreg``) over :math:`k` bars:

.. math:: M_t = \mathrm{linreg}_k\!\left(C - \tfrac12\left(\tfrac12(\mathrm{HH}_k + \mathrm{LL}_k)
   + \mathrm{SMA}_k(C)\right)\right)_t

The state is drawn as dots on the zero line, one series per state, and the momentum as a
histogram coloured by its sign and whether it grew. LazyBear's script multiplies the bands by the
channel's multiplier (a known slip: its "BB MultFactor" does nothing); here the bands use their
own (2.0 against 1.5, Carter's), and a band multiplier of 1.5 gives the script's values.
Defaults 20, 2.0, 20, 1.5, true range. Warm-up: the momentum :math:`2k - 2`, the state
:math:`\max(b - 1, k)` (the true range starts on bar 1).
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray

#: The dots' series, by the state they mark.
DOTS = {"on": 1.0, "mixed": 0.0, "off": -1.0}


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    high, low, close = (core.as_float(x) for x in (frame.high, frame.low, frame.close))
    b, k = int(params["length"]), int(params["kc_length"])
    mid, dev = core.sma(close, b), float(params["mult"]) * core.stdev(close, b)
    if params["use_true_range"]:
        span = core.true_range(high, low, close)
        span[:1] = np.nan  # Pine's ``tr`` has no previous close on bar 0
    else:
        span = high - low
    centre, width = core.sma(close, k), float(params["kc_mult"]) * core.sma(span, k)
    on = (mid - dev > centre - width) & (mid + dev < centre + width)
    off = (mid - dev < centre - width) & (mid + dev > centre + width)
    state = np.where(on, 1.0, np.where(off, -1.0, 0.0))
    state[np.isnan(mid + dev + centre + width)] = np.nan
    anchor = (core.highest(high, k) + core.lowest(low, k)) / 2
    momentum = core.lsma(close - (anchor + centre) / 2, k)
    dots = {name: np.where(state == value, 0.0, np.nan) for name, value in DOTS.items()}
    return {"momentum": momentum, "state": state, **dots}


SPEC = IndicatorSpec(
    id="squeeze",
    version=1,
    name="Squeeze Momentum",
    short_name="SQZ",
    category="volatility",
    overlay=False,
    inputs=("high", "low", "close"),
    params=(
        length_param(20, label="BB length"),
        ParamSpec("mult", "float", 2.0, "BB multiplier", min=0.01, max=50.0, step=0.1),
        length_param(20, name="kc_length", label="KC length"),
        ParamSpec("kc_mult", "float", 1.5, "KC multiplier", min=0.01, max=50.0, step=0.1),
        ParamSpec("use_true_range", "bool", True, "Use true range"),
    ),
    outputs=(
        OutputSpec(
            "momentum",
            "Momentum",
            "histogram",
            "#00E676",
            style={
                "up": "#00E676",
                "up_weak": "#1B5E20",
                "down": "#FF5252",
                "down_weak": "#B71C1C",
            },
        ),
        OutputSpec(
            "state",
            "Squeeze (1 on, 0 mixed, -1 off)",
            "line",
            "#787B86",
            style={"display": "legend"},
        ),
        OutputSpec("on", "On", "line", "#F23645", style={"line_style": "dots"}, readable=False),
        OutputSpec(
            "mixed", "Mixed", "line", "#2962FF", style={"line_style": "dots"}, readable=False
        ),
        OutputSpec("off", "Off", "line", "#089981", style={"line_style": "dots"}, readable=False),
    ),
    warmup=lambda p: max(2 * int(p["kc_length"]) - 2, int(p["length"]) - 1, int(p["kc_length"])),
    compute=compute,
    learn_slug="squeeze",
    description="Bollinger Bands inside the Keltner Channel (a squeeze) and the momentum after it.",
    levels=(0.0,),
)
