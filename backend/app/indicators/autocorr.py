r"""Rolling lag-1 autocorrelation of the returns: does a move carry into the next bar?

The Pearson correlation of the last :math:`n` pairs :math:`(r_t, r_{t-1})` of log returns, each
side about its own mean (``sectors.rolling_correlation``, pandas ``rolling(n).corr``):

.. math:: \rho_t = \mathrm{corr}\big((r_{t-k})_{k<n},\,(r_{t-1-k})_{k<n}\big), \qquad
    \text{band} = \pm\frac{1.96}{\sqrt n}

Above 0 a move tends to be followed by one the same way (momentum), below 0 by the opposite one
(mean reversion). The band holds about 95% of the values when the returns are independent
(Bartlett's large-sample deviation :math:`1/\sqrt n`): inside it the line is noise, and a
twentieth of independent windows are outside it too. ``NaN`` where the returns did not vary and
with a price that is not positive in the window. Default :math:`n = 63` pairs, at least 3 (two
pairs always correlate fully). Warm-up :math:`n + 1` bars (a pair needs three closes).
"""

from __future__ import annotations

import math

import numpy as np

from app.analysis.sectors import log_returns, rolling_correlation
from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import MIN_LOOKBACK, IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray

#: The normal's two-sided 5%.
Z95 = 1.96


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    r = log_returns(core.as_float(frame.close))
    band = core.nan_like(r)
    band[n + 1 :] = Z95 / math.sqrt(n)
    return {
        "autocorr": rolling_correlation(r, core.lagged(r, 1), n),
        "upper": band,
        "lower": np.negative(band),
    }


SPEC = IndicatorSpec(
    id="autocorr",
    version=1,
    name="Rolling Autocorrelation (lag 1)",
    short_name="AC1",
    category="oscillators",
    overlay=False,
    inputs=("close",),
    params=(length_param(63, label="Window, bars", minimum=3),),
    outputs=(
        OutputSpec("autocorr", "Autocorrelation", "line", "#2962FF"),
        OutputSpec("upper", "+95%", "line", "#9598A1", 1, style={"line_style": "dashed"}),
        OutputSpec("lower", "-95%", "line", "#9598A1", 1, style={"line_style": "dashed"}),
    ),
    warmup=lambda p: int(p["length"]) + 1,
    compute=compute,
    learn_slug="rolling-autocorrelation",
    description="Above the band moves carry on, below it they reverse; inside it is noise.",
    levels=(0.0,),
    lookback=lambda p: max(MIN_LOOKBACK, int(p["length"]) + 2),
)
