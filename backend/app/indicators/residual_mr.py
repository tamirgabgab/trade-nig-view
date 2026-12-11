r"""Residual mean reversion: the s-score of a stock against the market and its sector's ETF
(QB1, ADR 0142; Avellaneda and Lee, 2010).

Over the last :math:`w` bars (``length``, 60), the stock's log returns are regressed on SPY's and
on its sector ETF's, the ETF orthogonalised against SPY; the residual's cumulative sum is fitted
as an AR(1), :math:`X_{j+1} = a + b X_j + \zeta`, and

.. math:: s = \frac{X_w - m}{\sigma_{eq}}, \qquad m = \frac{a}{1-b}, \qquad
          \sigma_{eq} = \sqrt{\frac{\operatorname{Var}(\zeta)}{1-b^2}}

The formulas and their conventions are ``app.analysis.beta``'s. The line exists only where the
residual mean-reverts with a half-life :math:`-\ln 2 / \ln b` inside the band (2 to 30 bars by
default); elsewhere it is NaN, a gap. A negative value: the stock is below where the market and its
sector put it; the classic rule buys under -1.25 and sells over 1.25, out near 0.

It reads two other symbols' bars on the chart's interval (``IndicatorSpec.peers``): SPY and the
ETF of the stock's GICS sector (``benchmark = auto``), or the ETF chosen. Without them (a symbol
that is not a US stock, or bars not loaded) every value is NaN.
"""

from __future__ import annotations

from app.analysis import beta
from app.indicators.core import nan_like
from app.indicators.registry import (
    ComputeFn,
    IndicatorSpec,
    InvalidParamsError,
    OutputSpec,
    Params,
    ParamSpec,
    ParamValue,
    PeerFrames,
)
from app.models.bars import BarFrame, FloatArray
from app.models.symbols import Sector, SymbolInfo

#: The market every stock is set against.
MARKET = "SPY"
#: The ETF of each GICS sector (the Select Sector SPDRs, as the universe holds them).
SECTOR_ETFS: dict[Sector, str] = {
    "Information Technology": "XLK",
    "Communication Services": "XLC",
    "Consumer Discretionary": "XLY",
    "Financials": "XLF",
    "Health Care": "XLV",
    "Industrials": "XLI",
    "Consumer Staples": "XLP",
    "Energy": "XLE",
    "Utilities": "XLU",
    "Materials": "XLB",
    "Real Estate": "XLRE",
}
#: The classic thresholds (Avellaneda and Lee): open beyond 1.25, close inside 0.5.
ENTRY, EXIT = 1.25, 0.5


def benchmark_of(info: SymbolInfo) -> str | None:
    """The ETF of a US stock's sector (None for anything else)."""
    if info.type != "stock" or info.currency != "USD" or info.sector is None:
        return None
    return SECTOR_ETFS.get(info.sector)


def for_symbol(params: dict[str, ParamValue], info: SymbolInfo) -> dict[str, ParamValue]:
    """``auto`` becomes the stock's sector ETF (it stays ``auto``, with no values, otherwise)."""
    etf = benchmark_of(info) if params.get("benchmark") == "auto" else None
    return params if etf is None else {**params, "benchmark": etf}


def peers(params: Params) -> tuple[str, ...]:
    etf = str(params["benchmark"])
    return () if etf == "auto" else (MARKET, etf)


def _band(params: Params) -> tuple[float, float]:
    lo, hi = float(params["min_half_life"]), float(params["max_half_life"])
    if lo > hi:
        raise InvalidParamsError(
            f"'min_half_life' ({lo:g}) must not be above 'max_half_life' ({hi:g})"
        )
    return lo, hi


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    """No other symbol's bars: no value."""
    _band(params)
    return {"s": nan_like(frame.close)}


def with_peers(frames: PeerFrames) -> ComputeFn:
    def run(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
        names = peers(params)
        if not names or any(n not in frames for n in names):
            return compute(frame, params)
        market, sector = (beta.align(frame.time, frames[n].time, frames[n].close) for n in names)
        fit = beta.fit_closes(frame.close, market, sector, int(params["length"]), _band(params))
        return {"s": fit.s}

    return run


SPEC = IndicatorSpec(
    id="residual_mr",
    version=1,
    name="Residual Mean Reversion (s-score)",
    short_name="s-score",
    category="oscillators",
    overlay=False,
    inputs=("close",),
    params=(
        ParamSpec(
            "benchmark",
            "enum",
            "auto",
            "Sector ETF",
            options=("auto", *SECTOR_ETFS.values()),
            option_labels=("By the stock's sector", *SECTOR_ETFS.values()),
        ),
        ParamSpec("length", "int", beta.WINDOW, "Window, bars", min=20, max=500, step=1),
        ParamSpec(
            "min_half_life", "float", beta.HALF_LIFE[0], "Half-life from, bars", min=1, max=500
        ),
        ParamSpec(
            "max_half_life", "float", beta.HALF_LIFE[1], "Half-life to, bars", min=1, max=500
        ),
    ),
    outputs=(OutputSpec("s", "s-score", "line", "#2962FF"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="residual-mean-reversion",
    description="How far a stock is from where SPY and its sector ETF put it, in the residual's "
    "own standard deviations; only where the residual mean-reverts (half-life 2 to 30 bars).",
    levels=(-ENTRY, -EXIT, 0.0, EXIT, ENTRY),
    level_fill=(-ENTRY, ENTRY),
    lookback=lambda p: int(p["length"]) + 1,
    for_symbol=for_symbol,
    peers=peers,
    with_peers=with_peers,
)
