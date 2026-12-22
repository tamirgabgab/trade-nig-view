r"""Know Sure Thing (Pring): four smoothed rates of change over longer and longer spans, weighted
1 to 4, with an SMA signal line, as TradingView's built-in.

.. math:: \mathrm{KST}_t = \sum_{i=1}^{4} i\;\mathrm{SMA}_{s_i}(\mathrm{ROC}_{r_i}(C))_t, \qquad
   \mathrm{signal} = \mathrm{SMA}_g(\mathrm{KST})

with :math:`\mathrm{ROC}_r(C)_t = 100\,(C_t / C_{t-r} - 1)` (``core.pct_change``). Defaults: ROC
10, 15, 20, 30, SMA 10, 10, 10, 15, signal 9, zero line. Warm-up: KST
:math:`\max_i(r_i + s_i) - 1`, the signal :math:`g - 1` later.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray

ROC = (10, 15, 20, 30)
SMA = (10, 10, 10, 15)


def _legs(p: Params) -> list[tuple[int, int]]:
    return [(int(p[f"roc{i}_length"]), int(p[f"sma{i}_length"])) for i in range(1, 5)]


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    close = core.as_float(frame.close)
    legs = [i * core.sma(core.pct_change(close, r), s) for i, (r, s) in enumerate(_legs(params), 1)]
    kst = legs[0] + legs[1] + legs[2] + legs[3]
    return {"kst": kst, "signal": core.sma(kst, int(params["signal_length"]))}


def _kst_warmup(p: Params) -> int:
    return max(r + s for r, s in _legs(p)) - 1


SPEC = IndicatorSpec(
    id="kst",
    version=1,
    name="Know Sure Thing",
    short_name="KST",
    category="oscillators",
    overlay=False,
    inputs=("close",),
    params=(
        *(length_param(r, f"roc{i}_length", f"ROC length #{i}") for i, r in enumerate(ROC, 1)),
        *(length_param(s, f"sma{i}_length", f"SMA length #{i}") for i, s in enumerate(SMA, 1)),
        length_param(9, "signal_length", "Signal length"),
    ),
    outputs=(
        OutputSpec("kst", "KST", "line", "#089981"),
        OutputSpec("signal", "Signal", "line", "#F23645"),
    ),
    warmup=lambda p: _kst_warmup(p) + int(p["signal_length"]) - 1,
    compute=compute,
    learn_slug="kst",
    description="Four smoothed rates of change, weighted 1 to 4, with a signal line.",
    levels=(0.0,),
)
