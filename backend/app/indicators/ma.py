r"""Moving-average types (``MA_TYPES``) and factories for MA indicators.

Every MA is implemented once in :mod:`app.indicators.core`; ``MA_TYPES`` wraps each as
:math:`(x, n, V) \mapsto y` with its warm-up, lookback and minimum length. Single-line MA
indicators, the generic "Moving Average" (type enum) and the composites (MA Cross, Ribbon,
Envelope, the Bollinger basis, MACD, the RSI smoothing, ATR) all pick their averages from it.
Types with extra inputs (ALMA, KAMA, T3) use their TradingView/author defaults here; their own
indicators expose those inputs.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.indicators import core
from app.indicators.registry import (
    LOOKBACK_PER_LENGTH,
    MIN_LOOKBACK,
    IndicatorSpec,
    InvalidParamsError,
    OutputSpec,
    Params,
    ParamSpec,
)
from app.models.bars import BarFrame, FloatArray

MaFn = Callable[[FloatArray, int, FloatArray], FloatArray]


def _default_warmup(n: int) -> int:
    return n - 1


def _default_lookback(n: int) -> int:
    return LOOKBACK_PER_LENGTH * n


def kama_lookback(n: int, slow: int = core.KAMA_SLOW) -> int:
    r"""Bars until KAMA's seed weight is below :math:`e^{-25}` even in a flat market. Its slowest
    smoothing is :math:`s^2` with :math:`s = \frac{2}{S+1}`, so the seed fades like
    :math:`(1 - s^2)^k`: :math:`25 / s^2` bars (6,006 for S = 30)."""
    return max(LOOKBACK_PER_LENGTH * n, int(LOOKBACK_PER_LENGTH * ((slow + 1) / 2) ** 2) + n)


@dataclass(frozen=True, slots=True)
class MaType:
    """One moving-average type: label, function, first valid index and lookback."""

    id: str
    label: str
    fn: MaFn
    warmup: Callable[[int], int] = _default_warmup
    lookback: Callable[[int], int] = _default_lookback
    min_length: int = 1
    uses_volume: bool = False


def _plain(f: Callable[[FloatArray, int], FloatArray]) -> MaFn:
    """An MA of ``(x, n)`` as an ``MaFn`` (ignores volume)."""
    return lambda x, n, _v: f(x, n)


MA_TYPES: dict[str, MaType] = {
    t.id: t
    for t in (
        MaType("sma", "SMA", _plain(core.sma)),
        MaType("ema", "EMA", _plain(core.ema)),
        MaType("wma", "WMA", _plain(core.wma)),
        MaType("smma", "SMMA (RMA)", _plain(core.rma)),
        MaType("dema", "DEMA", _plain(core.dema), lambda n: 2 * (n - 1)),
        MaType("tema", "TEMA", _plain(core.tema), lambda n: 3 * (n - 1)),
        MaType(
            "hma",
            "HMA (Hull)",
            _plain(core.hma),
            lambda n: n + core.hma_lengths(n)[1] - 2,
            min_length=core.HMA_MIN_LENGTH,
        ),
        MaType("lsma", "LSMA", _plain(core.lsma)),
        MaType("alma", "ALMA", _plain(core.alma)),
        MaType("swma", "SWMA", lambda x, _n, _v: core.swma(x), lambda _n: 3),
        MaType("vwma", "VWMA", lambda x, n, v: core.vwma(x, v, n), uses_volume=True),
        MaType("mcginley", "McGinley", _plain(core.mcginley)),
        MaType("kama", "KAMA", _plain(core.kama), lambda n: n, lookback=kama_lookback),
        MaType(
            "t3",
            "T3 (Tillson)",
            _plain(core.t3),
            lambda n: 6 * (n - 1),
            lookback=lambda n: 2 * LOOKBACK_PER_LENGTH * n,
        ),
        MaType("zlema", "ZLEMA", _plain(core.zlema), lambda n: n - 1 + core.zlema_lag(n)),
    )
}
MA_TYPE_IDS: tuple[str, ...] = tuple(MA_TYPES)

MAX_LENGTH = 5000
MAX_OFFSET = 500


def apply_ma(type_id: str, x: FloatArray, length: int, volume: FloatArray) -> FloatArray:
    """The ``type_id`` MA of ``x``; ``InvalidParamsError`` if ``length`` is below its minimum."""
    return _checked(type_id, length).fn(x, length, volume)


def _checked(type_id: str, length: int) -> MaType:
    ma = MA_TYPES[type_id]
    if length < ma.min_length:
        raise InvalidParamsError(f"{ma.label} needs a length of at least {ma.min_length}")
    return ma


def apply_ma_valid(type_id: str, x: FloatArray, length: int, volume: FloatArray) -> FloatArray:
    """``apply_ma`` on a derived series that starts with ``NaN`` (an MACD line, an RSI).

    The average runs on ``x[f:]`` (and ``volume[f:]``) from the first finite value ``f`` and the
    head is padded with ``NaN``, so every type is seeded on the first valid values exactly as on a
    fresh series (Pine semantics: ``na`` inputs before the first value do not exist for the
    average). First valid output: ``f + ma_warmup(type_id, length)``. The length is checked even
    when ``x`` has no valid value yet.
    """
    _checked(type_id, length)
    start = core.first_valid(x)
    out = core.nan_like(x)
    if start < len(x):
        out[start:] = apply_ma(type_id, x[start:], length, volume[start:])
    return out


def ma_warmup(type_id: str, length: int) -> int:
    return MA_TYPES[type_id].warmup(length)


def ma_lookback(type_id: str, length: int) -> int:
    return max(MA_TYPES[type_id].lookback(length), MIN_LOOKBACK)


def offset_shift(params: Params) -> int:
    """``IndicatorSpec.shift`` of indicators whose ``offset`` is a plot offset."""
    return int(params["offset"])


def source_param(default: str = "close") -> ParamSpec:
    return ParamSpec("source", "source", default, "Source", options=core.SOURCES)


def length_param(
    default: int, name: str = "length", label: str = "Length", minimum: int = 1
) -> ParamSpec:
    return ParamSpec(name, "int", default, label, min=minimum, max=MAX_LENGTH, step=1)


def offset_param() -> ParamSpec:
    return ParamSpec("offset", "int", 0, "Offset", min=0, max=MAX_OFFSET, step=1)


def type_param(default: str = "sma", name: str = "ma_type", label: str = "MA type") -> ParamSpec:
    return ParamSpec(
        name,
        "enum",
        default,
        label,
        options=MA_TYPE_IDS,
        option_labels=tuple(t.label for t in MA_TYPES.values()),
    )


def ma_indicator(
    ma_type: str,
    *,
    name: str,
    default_length: int,
    color: str,
    description: str,
    learn_slug: str | None = None,
) -> IndicatorSpec:
    """A one-line overlay MA with ``length``, ``source`` and ``offset`` (TradingView's inputs)."""
    kind = MA_TYPES[ma_type]

    def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
        x = core.source(frame, str(params["source"]))
        y = kind.fn(x, int(params["length"]), frame.volume)
        return {"ma": core.shift(y, int(params["offset"]))}

    def warmup(params: Params) -> int:
        return kind.warmup(int(params["length"])) + offset_shift(params)

    short = kind.label.split(" ")[0]
    return IndicatorSpec(
        id=ma_type,
        version=1,
        name=name,
        short_name=short,
        category="moving_averages",
        overlay=True,
        inputs=("open", "high", "low", "close", "volume")
        if kind.uses_volume
        else ("open", "high", "low", "close"),
        params=(
            length_param(default_length, minimum=kind.min_length),
            source_param(),
            offset_param(),
        ),
        outputs=(OutputSpec("ma", short, "line", color),),
        warmup=warmup,
        compute=compute,
        learn_slug=learn_slug or ma_type,
        description=description,
        lookback=lambda p: ma_lookback(ma_type, int(p["length"])),
        shift=offset_shift,
        needs_volume=lambda _p: kind.uses_volume,
    )
