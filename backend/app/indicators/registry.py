"""Indicator metadata (``IndicatorSpec``) and parameter validation.

The frontend builds its whole indicator UI (dialog, settings panel, legend) from these specs, so an
indicator is added in the backend only (docs/ARCHITECTURE.md section 5.1).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import reduce
from http import HTTPStatus
from typing import Literal

import numpy as np

from app.data.resample import period_keys
from app.errors import ChartLabError
from app.models.bars import (
    HIGHER_INTERVALS,
    SECONDS_PER_DAY,
    BarFrame,
    FloatArray,
    IntArray,
    Interval,
)
from app.models.symbols import SymbolInfo

ParamValue = int | float | bool | str
Params = Mapping[str, ParamValue]
ComputeFn = Callable[[BarFrame, Params], dict[str, FloatArray]]
#: Other symbols' bars on the chart's interval, by symbol (``IndicatorSpec.with_peers``).
PeerFrames = Mapping[str, BarFrame]
CountFn = Callable[[Params], int]

#: ``time``: an instant as UTC epoch seconds (an int; 0 = not set), e.g. an anchor placed by a
#: click on a bar (``avwap``, ADR 0152); the settings panel shows it as a date and time.
ParamType = Literal["int", "float", "bool", "enum", "source", "time", "text"]
#: The longest text parameter (the Expression indicators' text: ``app.analysis.expr.MAX_LENGTH``).
MAX_TEXT = 500
PlotStyle = Literal["line", "histogram", "area", "markers", "background"]
Category = Literal[
    "moving_averages", "bands", "oscillators", "volatility", "volume", "structure", "benchmark"
]
#: Each category's name in the UI, in the order the UI lists them (the indicators dialog, ADR 0076).
CATEGORY_LABELS: dict[Category, str] = {
    "moving_averages": "Moving averages",
    "bands": "Bands & channels",
    "oscillators": "Oscillators",
    "volatility": "Volatility",
    "volume": "Volume",
    "structure": "Structure",
    "benchmark": "Versus a benchmark",
}
Input = Literal["open", "high", "low", "close", "volume"]

#: Minimum warm-up history added before the requested range (ARCHITECTURE section 3.2).
MIN_LOOKBACK = 250
#: Lookback per bar of the longest length: the RMA seed sits at bar n-1 of the loaded history, so
#: its weight on the first visible bar is at most e^-24 = 3.8e-11.
LOOKBACK_PER_LENGTH = 25


class UnknownIndicatorError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "indicator_not_found"


class InvalidParamsError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_params"


_DAYS = {Interval.D1: 1, Interval.W1: 7, Interval.M1: 31}


def longer(a: Interval, b: Interval) -> bool:
    """``a``'s bars are longer than ``b``'s (a month as 31 days; the enum is not ordered by length:
    90m > 1h)."""

    def seconds(iv: Interval) -> int:
        return iv.seconds if iv.is_intraday else _DAYS[iv] * SECONDS_PER_DAY

    return seconds(a) > seconds(b)


def check_higher(spec: IndicatorSpec, interval: Interval, chart: Interval) -> None:
    """Refuse ``spec`` on ``interval`` over ``chart``'s bars unless it can take another interval
    and ``interval`` is one of ``HIGHER_INTERVALS``, longer than the chart's."""
    if not spec.higher_interval:
        raise InvalidParamsError(f"{spec.name} cannot be computed on another interval")
    if interval not in HIGHER_INTERVALS:
        raise InvalidParamsError(
            f"{spec.name} on {interval}: another interval is one of {', '.join(HIGHER_INTERVALS)}"
        )
    if not longer(interval, chart):
        allowed = ", ".join(iv for iv in HIGHER_INTERVALS if longer(iv, chart)) or "none"
        raise InvalidParamsError(
            f"{spec.name} on {interval}: another interval must be longer than the chart's"
            f" {chart} ({allowed})"
        )


@dataclass(frozen=True, slots=True)
class ParamSpec:
    """One input of an indicator, as shown in its settings panel."""

    name: str
    type: ParamType
    default: ParamValue
    label: str
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: tuple[str, ...] = ()
    option_labels: tuple[str, ...] = ()
    #: Name of the bool / enum param that switches this one on (it applies only while that
    #: param is true or not "none"); the UI greys it out and leaves it out of the legend.
    requires: str | None = None


@dataclass(frozen=True, slots=True)
class OutputSpec:
    """One plotted series of an indicator."""

    name: str
    label: str
    plot: PlotStyle
    color: str
    line_width: int = 2
    style: Mapping[str, str] = field(default_factory=dict[str, str])
    #: As ``ParamSpec.requires``: the line exists only while that param switches it on.
    requires: str | None = None
    #: Rules (strategies, the screener, watchers, expressions) may read it. False for a line
    #: drawn to the LEFT of its bar (Ichimoku's lagging span): where it is drawn, it shows a
    #: price the bar under it did not know yet.
    readable: bool = True


def length_lookback(params: Params) -> int:
    """``max(25 * n, 250)`` for the longest ``*length*`` parameter (n = 0 if there is none)."""
    lengths = [
        int(value)
        for name, value in params.items()
        if "length" in name and isinstance(value, int | float) and not isinstance(value, bool)
    ]
    return max(LOOKBACK_PER_LENGTH * max(lengths, default=0), MIN_LOOKBACK)


def no_shift(_params: Params) -> int:
    return 0


def no_offsets(_params: Params) -> Mapping[str, int]:
    return {}


#: An MA type that weights by volume (``app.indicators.ma``), in any enum parameter.
VOLUME_MA = "vwma"


def reads_volume_ma(params: Params) -> bool:
    """A parameter picks the volume-weighted average (an indicator's own type, a smoothing)."""
    return VOLUME_MA in params.values()


@dataclass(frozen=True, slots=True)
class IndicatorSpec:
    """Registry entry: metadata for the UI plus the pure compute function."""

    id: str
    version: int
    name: str
    short_name: str
    category: Category
    overlay: bool
    inputs: tuple[Input, ...]
    params: tuple[ParamSpec, ...]
    outputs: tuple[OutputSpec, ...]
    #: First bar index where the **last** output to start has a value (for composites, the
    #: slowest line; a faster output can start earlier).
    warmup: CountFn
    compute: ComputeFn
    learn_slug: str
    description: str = ""
    levels: tuple[float, ...] = ()
    #: Shade the band between these two levels (low, high) in the indicator's pane, e.g. RSI 30-70.
    level_fill: tuple[float, float] | None = None
    lookback: CountFn = length_lookback
    #: Plot offset in bars (``core.shift``) the outputs are moved right by; 0 if none.
    shift: CountFn = no_shift
    #: Bars the chart draws the outputs to the LEFT of their bar (presentation only: values stay
    #: causal, e.g. a pivot confirmed R bars later is drawn on its pivot bar).
    display_shift: CountFn = no_shift
    #: Bars each named output is DRAWN from its bar, RIGHT (> 0) or LEFT (< 0); presentation only,
    #: values stay causal (Ichimoku's leading spans ahead, its lagging span back, ADR 0177).
    offsets: Callable[[Params], Mapping[str, int]] = no_offsets
    #: Reads the bars' volume with these parameters: on a symbol without volume its values are
    #: NaN, or 0 for a sum of signed volume (OBV, Klinger), and the chart says why (ADR 0177).
    needs_volume: Callable[[Params], bool] = reads_volume_ma
    #: Values only on intraday bars (session-anchored, e.g. VWAP); all NaN on daily and longer.
    intraday_only: bool = False
    #: Anchored to the regular open: on extended-hours bars it runs without the pre-market ones,
    #: which get NaN (``app.api.indicators.run_on_regular_hours``).
    regular_session: bool = False
    #: Parameters taken from the chart's symbol (the calendar's exchange); see ``bind_symbol``.
    for_symbol: Callable[[dict[str, ParamValue], SymbolInfo], dict[str, ParamValue]] | None = None
    #: Builds the compute function over the symbol's daily bars, for an indicator that reads
    #: days on every interval (``espp_price``'s RSU line); the compute endpoint passes them.
    #: Without them, ``compute`` reads the chart's own bars (by day: the backtester's and the
    #: alerts' way, which differs on weekly and longer bars).
    with_daily: Callable[[BarFrame], ComputeFn] | None = None
    #: Whether these parameters read the daily bars at all (else the endpoint does not load them).
    needs_daily: Callable[[Params], bool] = lambda _p: True
    #: The other symbols whose bars, on the same interval, the bound parameters read (QB1: the
    #: market and the sector's ETF, ADR 0142); the caller loads them and passes them to ``run``.
    peers: Callable[[Params], tuple[str, ...]] = lambda _p: ()
    #: Builds the compute function over those bars. Without them ``compute`` runs, and gives
    #: NaN: an indicator never makes up another symbol's bars.
    with_peers: Callable[[PeerFrames], ComputeFn] | None = None
    #: Can be computed on a longer interval and shown on the chart's bars (LP8, ADR 0160); False
    #: for one anchored to a session or a time, reading data attached to a bar, reading days
    #: or earlier periods already (``prev_hlc``), or drawn to the left of its bar.
    higher_interval: bool = True

    def total_lookback(self, params: Params) -> int:
        """History needed before the first requested bar: ``lookback`` plus the plot shift.

        A plot shift of k bars moves the value of bar t - k onto bar t, so k more bars are needed
        for the first shown value to be warmed up.
        """
        return self.lookback(params) + self.shift(params)

    def rule_outputs(self) -> list[str]:
        """The outputs a rule may read (``OutputSpec.readable``)."""
        return [o.name for o in self.outputs if o.readable]

    def defaults(self) -> dict[str, ParamValue]:
        return {p.name: p.default for p in self.params}

    def run(
        self,
        frame: BarFrame,
        params: Mapping[str, object] | None = None,
        daily: BarFrame | None = None,
        peers: PeerFrames | None = None,
        interval: Interval | None = None,
    ) -> dict[str, FloatArray]:
        """Validate ``params`` (defaults fill the gaps) and compute every output (on the symbol's
        ``daily`` bars too, and the ``peers``' bars, for an indicator that reads them). Given the
        bars' ``interval``, daily or longer, an indicator that reads ``peers`` runs on the bars
        all of them have (``on_common_bars``, QB-D11); without it, on the chart's bar times."""
        if peers and self.with_peers is not None and interval and not interval.is_intraday:
            return on_common_bars(self, frame, params, peers, interval)
        resolved = resolve_params(self, params or {})
        compute = self.compute
        if daily is not None and self.with_daily is not None:
            compute = self.with_daily(daily)
        elif peers is not None and self.with_peers is not None:
            compute = self.with_peers(peers)
        outputs = compute(frame, resolved)
        missing = {o.name for o in self.outputs} - outputs.keys()
        if missing:  # pragma: no cover - guarded by the registry tests
            raise RuntimeError(f"{self.id} did not compute {sorted(missing)}")
        return outputs


def bar_keys(time: IntArray, interval: Interval) -> IntArray:
    """The period of each bar, daily or longer: its date in its exchange (the bar's UTC date, as
    the providers store it), its ISO week (Monday first) or its month (QB-D11)."""
    return time // SECONDS_PER_DAY if interval is Interval.D1 else period_keys(time, interval)


def common_bars(
    time: IntArray, others: Sequence[IntArray], interval: Interval
) -> tuple[IntArray, list[IntArray]]:
    """Indices into ``time`` and into each of ``others`` (ascending, one bar a period) of the
    periods all of them have, in order."""
    keys = bar_keys(time, interval)
    other_keys = [bar_keys(t, interval) for t in others]
    shared: IntArray = reduce(np.intersect1d, other_keys, keys)
    return np.searchsorted(keys, shared), [np.searchsorted(k, shared) for k in other_keys]


def on_common_bars(
    spec: IndicatorSpec,
    frame: BarFrame,
    params: Mapping[str, object] | None,
    peers: PeerFrames,
    interval: Interval,
) -> dict[str, FloatArray]:
    r"""QB-D11: ``spec`` on the bars of the periods (``bar_keys``) the chart and every peer have,
    each peer's bar given the chart's bar time, then back on the chart's bars, NaN on the others
    (never carried). A crypto against SPY reads only SPY's trading days, its return from one of
    them to the next (:math:`\ln P_{\text{Mon}} / P_{\text{Fri}}`); TA35 against SPY the days
    both trade, each at its own close. When every chart bar's period is in every peer this is
    ``spec.run`` on the chart's bars, value for value. A value reads only the bars up to its own.
    """
    index, at = common_bars(frame.time, [p.time for p in peers.values()], interval)
    if len(index) == 0:  # no period in common: no value
        return spec.run(frame, params)
    part = frame.take(index)
    moved = {
        name: replace(p.take(i), time=part.time)
        for (name, p), i in zip(peers.items(), at, strict=True)
    }
    out: dict[str, FloatArray] = {}
    for name, values in spec.run(part, params, peers=moved).items():
        out[name] = np.full(len(frame), np.nan)
        out[name][index] = values
    return out


def _check_number(spec: ParamSpec, number: float) -> None:
    try:
        value = float(number)
    except OverflowError:  # an int past the float's range (10**400)
        value = math.inf
    if not math.isfinite(value):
        raise InvalidParamsError(f"'{spec.name}' must be a finite number")
    if spec.min is not None and value < spec.min:
        raise InvalidParamsError(
            f"'{spec.name}' must be >= {_exact(spec.min)}, got {_exact(value)}"
        )
    if spec.max is not None and value > spec.max:
        raise InvalidParamsError(
            f"'{spec.name}' must be <= {_exact(spec.max)}, got {_exact(value)}"
        )


def _exact(number: float) -> str:
    """A limit or a value in a refusal as given, grouped: rounded to the screen's 2 decimals, a
    value just past a limit would read as the limit itself (LP11)."""
    return f"{number:,.0f}" if float(number).is_integer() else f"{number:,}"


def _coerce(spec: ParamSpec, value: object) -> ParamValue:
    """``value`` converted to the parameter's type, or ``InvalidParamsError``."""
    match spec.type:
        case "int" | "time":
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise InvalidParamsError(f"'{spec.name}' must be an integer")
            if isinstance(value, float) and not value.is_integer():
                raise InvalidParamsError(f"'{spec.name}' must be an integer, got {value:g}")
            _check_number(spec, value)
            return int(value)
        case "float":
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise InvalidParamsError(f"'{spec.name}' must be a number")
            _check_number(spec, value)
            return float(value)
        case "bool":
            if not isinstance(value, bool):
                raise InvalidParamsError(f"'{spec.name}' must be true or false")
            return value
        case "enum" | "source":
            if not isinstance(value, str) or value not in spec.options:
                choices = ", ".join(spec.options)
                raise InvalidParamsError(f"'{spec.name}' must be one of: {choices}")
            return value
        case "text":
            if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
                raise InvalidParamsError(
                    f"'{spec.name}' must be a text of 1 to {MAX_TEXT} characters"
                )
            return value


def bind_symbol(
    spec: IndicatorSpec, params: dict[str, ParamValue], info: SymbolInfo | None
) -> dict[str, ParamValue]:
    """``params`` with what the indicator takes from the symbol (unchanged without either)."""
    return params if spec.for_symbol is None or info is None else spec.for_symbol(params, info)


def load_peers(
    spec: IndicatorSpec, params: Params, load: Callable[[str], BarFrame]
) -> dict[str, BarFrame] | None:
    """The bars of the symbols the bound ``params`` read (``IndicatorSpec.peers``), by ``load``;
    one that cannot be loaded is left out (the indicator is then NaN). None: it reads none."""
    names = spec.peers(params)
    if not names:
        return None
    out: dict[str, BarFrame] = {}
    for name in names:
        try:
            out[name] = load(name)
        except ChartLabError:  # not in the universe, or no bars: no value, nothing made up
            continue
    return out


def resolve_params(spec: IndicatorSpec, raw: Mapping[str, object]) -> dict[str, ParamValue]:
    """Defaults overlaid with ``raw``; unknown names and out-of-range values are rejected."""
    return resolve_values(spec.id, spec.params, raw)


def resolve_values(
    owner: str, params: Sequence[ParamSpec], raw: Mapping[str, object]
) -> dict[str, ParamValue]:
    """``resolve_params`` for any list of parameters (``owner`` names them in errors)."""
    known = {p.name: p for p in params}
    unknown = sorted(set(raw) - known.keys())
    if unknown:
        raise InvalidParamsError(f"Unknown parameter(s) for {owner}: {', '.join(unknown)}")
    return {name: _coerce(p, raw[name]) if name in raw else p.default for name, p in known.items()}
