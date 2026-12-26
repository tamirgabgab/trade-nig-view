r"""Money Flow Index (Quong and Soudack, 1989): an RSI of the typical price weighted by volume.

With the typical price :math:`p_t = (H_t + L_t + C_t)/3` and the money flow :math:`p_t V_t`, a bar
whose :math:`p` rose counts in the positive flow, one whose :math:`p` fell in the negative flow
(an unchanged :math:`p` in neither), over the last :math:`n` bars:

.. math:: P_t = \sum_{k<n} [p_{t-k} > p_{t-k-1}]\, p_{t-k} V_{t-k}, \quad
   N_t = \sum_{k<n} [p_{t-k} < p_{t-k-1}]\, p_{t-k} V_{t-k}

.. math:: \mathrm{MFI}_t = \begin{cases}
   100 - \dfrac{100}{1 + P_t / N_t} & N_t > 0 \\
   100 & N_t = 0 < P_t \\
   \text{NaN} & P_t = N_t = 0
   \end{cases}

(Pine ``ta.mfi`` on hlc3). No flow at all (a symbol without volume, a flat window) is ``NaN``,
never a made-up 0 or 50. A negative typical price makes a negative flow, which can take the MFI
out of 0 to 100, as Pine's (``validate_bars`` drops CL=F's own, of 2020-04-20 and 21). The first
change needs a prior bar, so the MFI starts at bar :math:`n` (Pine counts bar 0's flow as positive
and starts one bar earlier). TradingView defaults: length 14, levels 80 / 50 / 20. Each window is
summed on its own (no running sum, so no drift).
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def mfi(frame: BarFrame, length: int) -> FloatArray:
    """The MFI of ``frame`` (module docstring)."""
    p = core.source(frame, "hlc3")
    flow = p * core.as_float(frame.volume)
    change = np.diff(p)
    out = core.nan_like(p)
    if len(change) < length:
        return out
    up = sliding_window_view(np.where(change > 0, flow[1:], 0.0), length).sum(axis=1)
    down = sliding_window_view(np.where(change < 0, flow[1:], 0.0), length).sum(axis=1)
    value = np.full_like(up, np.nan)
    # A negative typical price gives a negative flow: any non-zero sum counts (module docstring);
    # flows that cancel (up = -down) divide by 0, which is NaN as in Pine, never an infinity.
    some = (down != 0) & (up + down != 0)
    value[some] = 100.0 - 100.0 / (1.0 + up[some] / down[some])
    value[(down == 0) & (up != 0) & ~np.isnan(up)] = 100.0
    out[length:] = value
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    return {"mfi": mfi(frame, int(params["length"]))}


SPEC = IndicatorSpec(
    id="mfi",
    version=1,
    name="Money Flow Index",
    short_name="MFI",
    category="volume",
    overlay=False,
    inputs=("high", "low", "close", "volume"),
    params=(length_param(14),),
    outputs=(OutputSpec("mfi", "MFI", "line", "#7E57C2"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="mfi",
    description="An RSI of the typical price weighted by volume, from 0 to 100.",
    levels=(80.0, 50.0, 20.0),
    level_fill=(20.0, 80.0),
    needs_volume=lambda _p: True,
)
