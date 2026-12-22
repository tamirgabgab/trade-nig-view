r"""Rolling Sharpe ratio: the return of the last :math:`n` bars for each unit of its noise, a year.

With the simple returns :math:`r_t = C_t/C_{t-1} - 1`, their mean :math:`\bar r` and sample
deviation :math:`s` (:math:`n - 1`) over the window, :math:`B_t` the bars a year measured from the
bars' own times (``hv.bars_per_year``, causal) and :math:`R` the risk-free rate a year:

.. math:: S_t = \frac{\bar r - r_f}{s}\sqrt{B_t}, \qquad r_f = (1 + R)^{1/B_t} - 1

the backtest's Sharpe (``app.backtest.metrics``: simple returns, sample deviation, the rate a bar)
of holding the symbol over the window. A short window is noisy: its standard error is about
:math:`\sqrt{B/n}`, 2 for a quarter of daily bars. ``NaN`` where the returns did not vary
(:math:`s \le` ``core.FLAT``) and with a price that is not positive in the window: a return from
0 or below it has no meaning. Defaults :math:`n = 63` (at least 2) and :math:`R = 0`. Warm-up
:math:`n` bars.
"""

from __future__ import annotations

import math

import numpy as np

from app.analysis.sectors import log_returns
from app.indicators import core, hv
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n, rate = int(params["length"]), float(params["risk_free_pct"])
    r = np.expm1(log_returns(core.as_float(frame.close)))  # simple, NaN unless both are positive
    s = core.stdev(r, n) * math.sqrt(n / (n - 1))
    bars = hv.bars_per_year(frame.time)
    excess = core.sma(r, n) - ((1 + rate / 100) ** (1 / bars) - 1)
    out = core.nan_like(r)
    np.divide(excess * np.sqrt(bars), s, out=out, where=s > core.FLAT)
    return {"sharpe": out}


SPEC = IndicatorSpec(
    id="rolling_sharpe",
    version=1,
    name="Rolling Sharpe Ratio",
    short_name="Sharpe",
    category="oscillators",
    overlay=False,
    inputs=("close",),
    params=(
        length_param(63, label="Window, bars", minimum=2),
        ParamSpec(
            "risk_free_pct", "float", 0.0, "Risk-free rate, % a year", min=0.0, max=20.0, step=0.25
        ),
    ),
    outputs=(OutputSpec("sharpe", "Sharpe", "line", "#089981"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="rolling-sharpe",
    description="The window's return for each unit of its volatility, annualised.",
    levels=(0.0,),
    lookback=hv.lookback,
)
