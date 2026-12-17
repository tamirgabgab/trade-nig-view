r"""Relative volume (RVOL) by time of day: a bar's volume against the usual volume of the same time
of day.

.. math:: \mathrm{RVOL}_t = \frac{V_t}{\frac1N \sum_{j=1}^{N} V_{t_j}}

where :math:`t_1, \ldots, t_N` are the last :math:`N` bars **before** :math:`t` that open at the
same wall-clock time in the exchange's time zone (``zone``; ``auto`` takes the symbol's), so on
intraday bars the baseline is the same minute of the previous :math:`N` sessions (the day itself
is left out) and a change of daylight saving time does not shift it. A half-day or a minute with
no trades has no bar there: the baseline then reaches back to earlier sessions until it has
:math:`N` bars. On daily and longer bars every bar is its own slot, so the baseline is the mean of
the previous :math:`N` bars. 1 is a usual volume, 2 twice the usual. NaN while fewer than
:math:`N` earlier bars of the slot are loaded, and where their mean volume is 0.
TradingView's default for the window: 20 sessions. Warm-up :math:`N` on daily bars (each slot's
first :math:`N` sessions on intraday bars: declared :math:`N`, the earliest it can be).
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.data.sessions import local_wall_seconds
from app.indicators import core
from app.indicators.calendar import ZONES
from app.indicators.registry import (
    MIN_LOOKBACK,
    IndicatorSpec,
    OutputSpec,
    Params,
    ParamSpec,
    ParamValue,
)
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.models.symbols import SymbolInfo

#: Bars of the longest session the lookback allows for: a day of minute bars round the clock
#: (crypto; forex and futures trade some 23 hours).
BARS_PER_SESSION = 1440


def rvol(volume: FloatArray, slot: IntArray, n: int) -> FloatArray:
    """Each bar's volume over the mean volume of the previous ``n`` bars of its ``slot``."""
    volume = core.as_float(volume)
    out = core.nan_like(volume)
    order = np.argsort(slot, kind="stable")  # by slot, in time within each slot
    keys = slot[order]
    bounds = np.flatnonzero(np.concatenate(([True], keys[1:] != keys[:-1], [True])))
    for lo, hi in zip(bounds[:-1].tolist(), bounds[1:].tolist(), strict=True):
        if hi - lo <= n:
            continue
        where = order[lo:hi]
        v = volume[where]
        base = sliding_window_view(v[:-1], n).mean(axis=1)  # bars j-n..j-1 for j = n..
        ratio = core.nan_like(base)
        np.divide(v[n:], base, out=ratio, where=base > 0)
        out[where[n:]] = ratio
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    if frame.session is None:  # daily and longer: one slot
        slot = np.zeros(len(frame), dtype=np.int64)
    else:
        zone = "UTC" if params["zone"] == "auto" else str(params["zone"])
        slot = local_wall_seconds(frame.time, zone) % SECONDS_PER_DAY
    return {"rvol": rvol(frame.volume, slot, int(params["length"]))}


def for_symbol(params: dict[str, ParamValue], info: SymbolInfo) -> dict[str, ParamValue]:
    """``auto`` becomes the symbol's time zone (one not listed stays ``auto``: UTC)."""
    if params.get("zone") == "auto" and info.timezone in ZONES:
        return {**params, "zone": info.timezone}
    return params


SPEC = IndicatorSpec(
    needs_volume=lambda _p: True,
    id="rvol",
    version=1,
    name="Relative Volume (time of day)",
    short_name="RVOL",
    category="volume",
    overlay=False,
    inputs=("volume",),
    params=(
        ParamSpec("length", "int", 20, "Sessions", min=1, max=500, step=1),
        ParamSpec(
            "zone",
            "enum",
            "auto",
            "Time of day in",
            options=("auto", *ZONES),
            option_labels=("By exchange", "New York", "Jerusalem", "UTC"),
        ),
    ),
    outputs=(OutputSpec("rvol", "RVOL", "histogram", "#26A69A"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="rvol",
    description="A bar's volume against the mean of the same time of day in the previous "
    "sessions (1 = usual, 2 = twice).",
    levels=(1.0,),
    # The previous N sessions of minute bars (on daily bars N + 1 bars).
    lookback=lambda p: max(MIN_LOOKBACK, (int(p["length"]) + 1) * BARS_PER_SESSION),
    for_symbol=for_symbol,
)
