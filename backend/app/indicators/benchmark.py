r"""What the indicators against a benchmark share (QB6, ADR 0152): the benchmark param, "auto", the
benchmark's bars on the chart's, and the rolling beta.

The benchmark is a symbol of the trading universe (``config/universe.toml``), read through
``IndicatorSpec.peers``: the caller loads its bars on the chart's interval. ``auto`` is a US
stock's sector ETF (``residual_mr.benchmark_of``, QB1's), SPY for any other symbol in dollars
(an ETF, an index), and nothing for a symbol in another currency or a crypto (it stays ``auto``).
Without the benchmark's bars every value is NaN: an indicator never makes up another symbol's
bars. The benchmark's close is taken on the chart's own bars (``beta.align``: a bar it does not
have is NaN, never filled), so a value at bar :math:`t` reads both symbols' bars up to :math:`t`.
Given the interval, daily and longer bars first keep only the periods both have
(``registry.on_common_bars``, QB-D11): a crypto against SPY reads SPY's trading days.
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.analysis import beta
from app.analysis.sectors import NO_SPREAD
from app.config import Settings
from app.data.universe import Universe
from app.indicators.registry import Params, ParamSpec, ParamValue, PeerFrames
from app.indicators.residual_mr import MARKET, benchmark_of
from app.models.bars import BarFrame, FloatArray
from app.models.symbols import SymbolInfo

#: The trading universe's symbols, the benchmark's choices: the committed file's, read once, as the
#: registry is built at import (a custom ``UNIVERSE_FILE``'s other symbols are not offered).
_UNIVERSE = Universe.load(Settings.model_fields["universe_file"].default).symbols


def benchmark_param() -> ParamSpec:
    return ParamSpec(
        "benchmark",
        "enum",
        "auto",
        "Benchmark",
        options=("auto", *(info.symbol for info in _UNIVERSE)),
        option_labels=(
            "Auto (sector ETF, else SPY)",
            *(f"{info.display} · {info.name}" for info in _UNIVERSE),
        ),
    )


def auto_benchmark(info: SymbolInfo) -> str | None:
    """A US stock's sector ETF, SPY for any other symbol in dollars but a crypto, else None;
    never the symbol itself (SPY has none: against itself every value would be 1)."""
    etf = benchmark_of(info)
    if etf is None and info.currency == "USD" and info.type != "crypto":
        etf = MARKET
    return None if etf == info.symbol else etf


def for_symbol(params: dict[str, ParamValue], info: SymbolInfo) -> dict[str, ParamValue]:
    """``auto`` becomes the symbol's benchmark (it stays ``auto``, with no values, without one)."""
    chosen = auto_benchmark(info) if params.get("benchmark") == "auto" else None
    return params if chosen is None else {**params, "benchmark": chosen}


def peers(params: Params) -> tuple[str, ...]:
    name = str(params["benchmark"])
    return () if name == "auto" else (name,)


def aligned(frame: BarFrame, frames: PeerFrames | None, params: Params) -> FloatArray | None:
    """The benchmark's close on each of ``frame``'s bars, or None without its bars."""
    names = peers(params)
    if frames is None or not names or names[0] not in frames:
        return None
    other = frames[names[0]]
    return beta.align(frame.time, other.time, other.close)


def rolling_beta(y: FloatArray, m: FloatArray, window: int) -> FloatArray:
    r""":math:`\beta_t = \sum \tilde y \tilde m / \sum \tilde m^2` over the last ``window``
    returns (:math:`\tilde y = y - \bar y`, the window's mean taken out); NaN during warm-up,
    with a missing return in the window, and where the benchmark has no spread there
    (:math:`\sum \tilde m^2 \le` ``NO_SPREAD`` :math:`\sum m^2`)."""
    out = np.full(len(y), np.nan)
    if window < 2 or len(y) < window:  # noqa: PLR2004 - a variance needs two points
        return out
    wy, wm = sliding_window_view(y, window), sliding_window_view(m, window)
    cy = wy - wy.mean(axis=1, keepdims=True)
    cm = wm - wm.mean(axis=1, keepdims=True)
    smm = (cm * cm).sum(axis=1)
    moved = smm > NO_SPREAD * (wm * wm).sum(axis=1)  # False with a NaN in either window
    slope = np.full(len(smm), np.nan)
    np.divide((cy * cm).sum(axis=1), smm, out=slope, where=moved & ~np.isnan(cy).any(axis=1))
    out[window - 1 :] = slope
    return out
