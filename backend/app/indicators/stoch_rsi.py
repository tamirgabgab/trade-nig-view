r"""Stochastic RSI (Chande and Kroll): the Stochastic of the RSI, where the RSI sits in its own
recent range.

.. math:: R = \mathrm{RSI}_r(x), \qquad
   K^{raw}_t = 100\,\frac{R_t - \min_{k<n} R_{t-k}}{\max_{k<n} R_{t-k} - \min_{k<n} R_{t-k}}

.. math:: K = \mathrm{SMA}_{s_k}(K^{raw}), \qquad D = \mathrm{SMA}_{s_d}(K)

with Wilder's RSI (``rsi.rsi``), as TradingView's built-in (``ta.stoch(rsi, rsi, rsi, n)``). A
window where the RSI did not move (a range of at most :math:`10^{-10}`) divides by zero: ``NaN``
there (Pine's ``na``), and the averages over it too. Both lengths are at least 2: an RSI of one
bar is only 0 or 100, and a window of one value never has a range.
Defaults RSI 14, Stochastic 14, K 3, D 3, levels 80 / 20. Warm-up: K
:math:`r + n + s_k - 2`, D :math:`r + n + s_k + s_d - 3`.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, length_lookback
from app.indicators.rsi import rsi
from app.models.bars import BarFrame, FloatArray

#: A range of the RSI at or below this is the rounding of an RSI that did not move, as when the
#: price stopped: it reaches 3e-13, and one tick on a price of 100,000 over 5,000 bars is 5e-9.
FLAT = 1e-10


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    r = rsi(core.source(frame, str(params["source"])), int(params["rsi_length"]))
    n = int(params["stoch_length"])
    low = core.lowest(r, n)
    span = core.highest(r, n) - low
    raw = core.nan_like(r)
    ok = span > FLAT
    raw[ok] = 100.0 * (r[ok] - low[ok]) / span[ok]
    k = core.sma(raw, int(params["k_smoothing"]))
    return {"k": k, "d": core.sma(k, int(params["d_smoothing"]))}


def warmup(p: Params) -> int:
    return (
        int(p["rsi_length"])
        + int(p["stoch_length"])
        + int(p["k_smoothing"])
        + int(p["d_smoothing"])
        - 3
    )


SPEC = IndicatorSpec(
    id="stoch_rsi",
    version=2,  # 2: NaN where the price stopped (ADR 0252)
    name="Stochastic RSI",
    short_name="Stoch RSI",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close"),
    params=(
        length_param(3, "k_smoothing", "K"),
        length_param(3, "d_smoothing", "D"),
        length_param(14, "rsi_length", "RSI length", minimum=2),
        length_param(14, "stoch_length", "Stochastic length", minimum=2),
        source_param(),
    ),
    outputs=(
        OutputSpec("k", "K", "line", "#2962FF"),
        OutputSpec("d", "D", "line", "#FF6D00"),
    ),
    warmup=warmup,
    lookback=lambda p: length_lookback(p) + int(p["k_smoothing"]) + int(p["d_smoothing"]),
    compute=compute,
    learn_slug="stochastic-rsi",
    description="Where the RSI sits in its own recent range, from 0 to 100.",
    levels=(80.0, 20.0),
    level_fill=(20.0, 80.0),
)
