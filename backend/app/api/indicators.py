"""``GET /api/indicators`` (registry) and ``POST /api/indicators/compute``."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from contextlib import nullcontext
from datetime import date
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.analysis.response import OutputResponse, filter_response
from app.analysis.transforms import Transform
from app.api.deps import get_bar_service
from app.backtest.market import close_times
from app.backtest.signals import IndicatorSource, align_context
from app.data.bar_service import PRE_MARKET_S, BarService, BarsResult
from app.errors import ChartLabError
from app.indicators import core
from app.indicators.catalog import CATALOG, get_spec
from app.indicators.registry import (
    CATEGORY_LABELS,
    Category,
    IndicatorSpec,
    Input,
    Params,
    ParamType,
    PlotStyle,
    bar_keys,
    bind_symbol,
    check_higher,
    load_peers,
    resolve_params,
)
from app.models.bars import BarFrame, FloatArray, IntArray, Interval, ts_to_iso_dates
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["indicators"])

ParamValue = bool | int | float | str


class ParamInfo(BaseModel):
    name: str
    type: ParamType
    default: ParamValue
    label: str
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: list[str] = Field(default_factory=list[str])
    option_labels: list[str] = Field(
        default_factory=list[str],
        description="Display names of `options` (same order); empty = the ids",
    )
    requires: str | None = Field(
        default=None,
        description='Bool/enum param that switches this one on (true or not "none")',
    )


class OutputInfo(BaseModel):
    name: str
    label: str
    plot: PlotStyle
    color: str = Field(description="Default colour (#RRGGBB)")
    line_width: int
    style: dict[str, str] = Field(default_factory=dict[str, str])
    requires: str | None = Field(
        default=None,
        description='Bool/enum param that switches this line on (true or not "none")',
    )
    readable: bool = Field(
        default=True,
        description="Rules may read it (false: drawn left of its bar, Ichimoku's lagging span)",
    )


class IndicatorInfo(BaseModel):
    id: str = Field(description="Stable id, used in layouts and tests")
    version: int = Field(description="Bumped when the output semantics change")
    name: str
    short_name: str
    category: Category
    category_label: str = Field(description="The category's name in the UI")
    overlay: bool = Field(description="True: drawn on the price pane; false: own pane")
    inputs: list[Input]
    params: list[ParamInfo]
    outputs: list[OutputInfo]
    levels: list[float]
    level_fill: list[float] | None = Field(
        default=None, description="[low, high]: shade the band between two levels, or null"
    )
    learn_slug: str = Field(description="docs/indicators/<learn_slug>.md")
    description: str
    intraday_only: bool = Field(
        default=False, description="Values only on intraday bars (sessions): empty on daily+"
    )
    higher_interval: bool = Field(
        default=True,
        description="Can be computed on a longer interval and shown on the chart's bars (LP8)",
    )


def _info(spec: IndicatorSpec) -> IndicatorInfo:
    return IndicatorInfo(
        id=spec.id,
        version=spec.version,
        name=spec.name,
        short_name=spec.short_name,
        category=spec.category,
        category_label=CATEGORY_LABELS[spec.category],
        overlay=spec.overlay,
        inputs=list(spec.inputs),
        params=[
            ParamInfo(
                name=p.name,
                type=p.type,
                default=p.default,
                label=p.label,
                min=p.min,
                max=p.max,
                step=p.step,
                options=list(p.options),
                option_labels=list(p.option_labels),
                requires=p.requires,
            )
            for p in spec.params
        ],
        outputs=[
            OutputInfo(
                name=o.name,
                label=o.label,
                plot=o.plot,
                color=o.color,
                line_width=o.line_width,
                style=dict(o.style),
                requires=o.requires,
                readable=o.readable,
            )
            for o in spec.outputs
        ],
        levels=list(spec.levels),
        level_fill=None if spec.level_fill is None else list(spec.level_fill),
        learn_slug=spec.learn_slug,
        description=spec.description,
        intraday_only=spec.intraday_only,
        higher_interval=spec.higher_interval,
    )


@router.get("/indicators", response_model=list[IndicatorInfo])
def list_indicators() -> list[IndicatorInfo]:
    """Every registered indicator with its inputs and outputs (the UI is generated from this)."""
    return [_info(spec) for spec in CATALOG.values()]


class ComputeRequest(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    interval: Interval = Interval.D1
    id: Annotated[str, Field(min_length=1, max_length=40, description="Indicator id")]
    params: dict[str, ParamValue] = Field(
        default_factory=dict[str, ParamValue], description="Missing parameters use defaults"
    )
    start: Annotated[
        int | None,
        Field(ge=0, description="First bar to return: UTC epoch seconds of its start, inclusive"),
    ] = None
    end: Annotated[
        int | None,
        Field(ge=0, description="Last bar to return: UTC epoch seconds of its start, inclusive"),
    ] = None
    until: date | None = Field(default=None, description="Replay cursor: no bar after it")
    adjusted: bool = True
    transform: Transform = Transform.NONE
    extended: bool = Field(
        default=False,
        description="On the extended-hours bars (US stocks and ETFs, 1m to 30m), like the chart",
    )
    indicator_interval: Interval | None = Field(
        default=None,
        description=(
            "LP8: compute on this longer interval's bars (1h, 4h, 1D, 1W or 1M) and give each bar"
            " of `interval` the value of the last of them closed by then (a day, week or month"
            " from the next one's first bar); null: on `interval`'s own bars"
        ),
    )


class ComputeResponse(BaseModel):
    id: str
    version: int
    params: dict[str, ParamValue] = Field(description="Parameters used (defaults filled in)")
    time: list[str | int] = Field(
        description="Bar times, as in /api/bars ('YYYY-MM-DD' or UTC epoch seconds)"
    )
    outputs: dict[str, list[float | None]] = Field(
        description="One value per bar in `time`; null during warm-up"
    )
    warmup: int = Field(
        description=(
            "Bars without a value at the start of the full history, for the output that starts "
            "last (a composite's faster outputs can start earlier); with `indicator_interval`,"
            " bars of that interval"
        )
    )
    lookback: int = Field(
        description=(
            "Extra history bars the indicator asks for before `start` (fewer are loaded when the"
            " history is shorter; 1000000000 = the whole history, e.g. OBV); with"
            " `indicator_interval`, 0: its whole history of that interval is read"
        )
    )
    display_shift: int = Field(
        description=(
            "Bars the chart draws the outputs to the LEFT of their bar (presentation only: values"
            " stay causal, e.g. a pivot confirmed R bars later is drawn on its pivot bar)"
        )
    )
    offsets: dict[str, int] = Field(
        default_factory=dict[str, int],
        description=(
            "Bars the chart draws a named output from its bar: right (> 0, past the last bar too)"
            " or left (< 0); presentation only (Ichimoku's spans, ADR 0177)"
        ),
    )
    note: str | None = Field(
        default=None,
        description="Why the values are empty although nothing failed (no volume, no benchmark)",
    )
    benchmark_note: str | None = Field(
        default=None,
        description=(
            "Why nothing is drawn against the benchmark there is. Apart from `note`: it can pass "
            "(bars that did not load), so an alert on the indicator still makes sense"
        ),
    )


def volume_note(spec: IndicatorSpec, params: Params, symbol: SymbolInfo) -> str | None:
    """Why ``spec`` has no values on ``symbol``: it reads volume and the symbol has none."""
    if symbol.has_volume or not spec.needs_volume(params):
        return None
    return f"No volume on {symbol.display}: {spec.short_name} reads volume"


def no_benchmark_note(spec: IndicatorSpec, params: Params, symbol: SymbolInfo) -> str | None:
    """Why ``spec``, bound to ``symbol``, has nothing to compare with: "auto" found no benchmark."""
    if spec.with_peers is None or spec.peers(params):
        return None
    label = next(p.label for p in spec.params if p.name == "benchmark")
    return f"No automatic {label[0].lower()}{label[1:]} for {symbol.display}: choose one"


#: The other symbols' bars an indicator read, or why one could not be.
PeersRead = dict[str, BarFrame | ChartLabError]


def _keeping(load: Callable[[str], BarFrame], read: PeersRead) -> Callable[[str], BarFrame]:
    """``load``, keeping in ``read`` what it returned or raised."""

    def keep(symbol: str) -> BarFrame:
        try:
            read[symbol] = frame = load(symbol)
        except ChartLabError as exc:
            read[symbol] = exc
            raise
        return frame

    return keep


def benchmark_note(
    spec: IndicatorSpec,
    params: Params,
    frame: BarFrame,
    interval: Interval,
    read: PeersRead,
    outputs: Mapping[str, FloatArray],
    *,
    since: int,
    extended: bool = False,
) -> str | None:
    """Why ``spec`` drew nothing against its benchmark: its bars could not be read, or too few of
    them are on ``frame``'s (none on the drawn ones, from ``since``). None beside a value."""
    if not read or any(np.isfinite(y).any() for y in outputs.values()):
        return None
    param = next(p for p in spec.params if p.name == "benchmark")
    # As the settings write them: "SPX · S&P 500 Index" is ^GSPC.
    labels = dict(zip(param.options, param.option_labels, strict=True))
    names = {n: labels.get(n, n).split(" · ")[0] for n in read}

    def keys(time: IntArray) -> IntArray:
        return time if interval.is_intraday else bar_keys(time, interval)

    shared = np.ones(len(frame), dtype=np.bool_)
    for name, got in read.items():
        if isinstance(got, ChartLabError):  # no source has them, or one failed: not told apart
            hours = " extended-hours" if extended else ""
            return f"{interval}{hours} bars of {names[name]} could not be loaded"
        shared &= np.isin(keys(frame.time), keys(got.time))
    usable, in_a_row = np.count_nonzero(shared), ""
    if interval.is_intraday:  # daily and longer windows pass over the others (QB-D11)
        gaps = np.flatnonzero(~shared)
        usable, in_a_row = np.diff(gaps, prepend=-1, append=len(frame)).max() - 1, " in a row"
    if usable <= spec.warmup(params) < len(frame) or (
        since < len(frame) and not shared[since:].any()
    ):
        return f"Too few bars{in_a_row} shared with {', '.join(names.values())}"
    return None  # empty for a reason of its own: a new symbol, an s-score with no reversion


def _values(y: FloatArray) -> list[float | None]:
    return [float(v) if np.isfinite(v) else None for v in y.tolist()]


def run_on_regular_hours(
    spec: IndicatorSpec,
    frame: BarFrame,
    params: Mapping[str, object],
    hours: list[tuple[int, int]],
) -> dict[str, FloatArray]:
    """``spec`` on the bars after each regular open (``hours``: (open, close) per session) and
    NaN on the pre-market ones, the 5.5 hours before an open."""
    opens = np.array([o for o, _ in hours], dtype=np.int64)
    i = np.searchsorted(opens, frame.time, side="right")  # the next open
    ahead = opens[np.minimum(i, len(opens) - 1)] - frame.time
    keep = (i == len(opens)) | (ahead > PRE_MARKET_S)
    out = {o.name: core.nan_like(frame.close) for o in spec.outputs}
    for name, values in spec.run(frame.take(keep), params).items():
        out[name][keep] = values
    return out


@router.post("/indicators/compute", response_model=ComputeResponse)
def compute_indicator(
    request: ComputeRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
) -> ComputeResponse:
    """Indicator values for the bars in ``[start, end]``.

    ``lookback`` extra bars before ``start`` (per spec, at least ``max(25 n, 250)``, plus the plot
    offset) are loaded so the first returned values are warmed up exactly as in a full-history
    computation (ARCHITECTURE section 3.2).
    """
    spec = get_spec(request.id)
    params = resolve_params(spec, request.params)
    higher = request.indicator_interval
    if higher is not None:
        check_higher(spec, higher, request.interval)
    result = service.get_bars(
        request.symbol,
        request.interval,
        adjusted=request.adjusted,
        until=request.until,
        limit=1_000_000_000,
        before=None if request.end is None else request.end + 1,
        transform=request.transform,
        seconds=True,
        extended=request.extended,
        positive=False,  # indicators on a spread at or below zero too (LP7)
    )
    frame = result.frame
    first = 0 if request.start is None else int(np.searchsorted(frame.time, request.start))
    if higher is not None:
        return _on_higher(request, spec, params, result, first, higher, service)
    lookback = spec.total_lookback(params)
    # The response keeps the parameters as asked ("auto"); the computation takes the symbol's.
    bound = bind_symbol(spec, params, result.symbol)
    # On the bars the peers share (QB-D11) the window is longer than as many of the chart's: all.
    lo = 0 if spec.peers(bound) and not request.interval.is_intraday else max(first - lookback, 0)
    part = frame.take(slice(lo, None))
    daily = None
    if spec.with_daily is not None and spec.needs_daily(bound) and request.interval != Interval.D1:
        daily = service.get_bars(
            request.symbol,
            Interval.D1,
            adjusted=request.adjusted,
            until=request.until,
            limit=1_000_000_000,
            transform=request.transform,
            seconds=True,
            positive=False,
        ).frame
    read: PeersRead = {}
    peers = load_peers(
        spec,
        bound,
        _keeping(
            lambda symbol: (
                service.get_bars(
                    symbol,
                    request.interval,
                    adjusted=request.adjusted,
                    until=request.until,
                    limit=1_000_000_000,
                    before=None if request.end is None else request.end + 1,
                    transform=request.transform,
                    seconds=True,
                    extended=request.extended,
                    positive=False,
                ).frame
            ),
            read,
        ),
    )
    # A spread at or below zero (LP7): a log or a ratio of its prices is NaN there, not a warning.
    quiet = np.errstate(all="ignore") if bool(np.any(part.close <= 0)) else nullcontext()
    with quiet:
        if spec.regular_session and result.regular_hours:  # extended hours
            outputs = run_on_regular_hours(spec, part, bound, result.regular_hours)
        else:
            outputs = spec.run(part, bound, daily, peers, request.interval)
    outputs = {name: y[first - lo :] for name, y in outputs.items()}
    shown = frame.take(slice(first, None))
    times: list[str] | list[int] = (
        [int(t) for t in shown.time]
        if request.interval.is_intraday
        else ts_to_iso_dates(shown.time)
    )
    return ComputeResponse(
        id=spec.id,
        version=spec.version,
        params=params,
        time=list(times),
        outputs={name: _values(y) for name, y in outputs.items()},
        warmup=spec.warmup(params),
        lookback=lookback,
        display_shift=spec.display_shift(params),
        offsets=dict(spec.offsets(params)),
        note=volume_note(spec, bound, result.symbol)
        or no_benchmark_note(spec, bound, result.symbol),
        benchmark_note=benchmark_note(
            spec,
            params,
            part,
            request.interval,
            read,
            outputs,
            since=first - lo,
            extended=request.extended,
        ),
    )


def now() -> float:
    """The server's clock (a test moves it)."""
    return time.time()


def _on_higher(
    request: ComputeRequest,
    spec: IndicatorSpec,
    params: dict[str, ParamValue],
    result: BarsResult,
    first: int,
    higher: Interval,
    service: BarService,
) -> ComputeResponse:
    """``spec`` on ``higher``'s bars, mapped onto the chart's bars from ``first`` by the
    strategies' rule (``align_context``): one implementation, one mapping (LP8, ADR 0160).

    A higher bar that has not closed by now (the live day's 4h block) is left out, so the chart's
    newest bar keeps the last closed one; a replay's cut needs nothing more, as no chart bar reads
    a higher bar that closed after it. A marker is kept on the first chart bar of its higher bar
    only (drawn once, not on every hour of its day)."""

    def bars(symbol: str, interval: Interval) -> BarsResult:
        return service.get_bars(
            symbol,
            interval,
            adjusted=request.adjusted,
            until=request.until,
            limit=1_000_000_000,
            before=None if request.end is None else request.end + 1,
            transform=request.transform,
            positive=False,
        )

    own = bars(request.symbol, higher)
    upper = own.frame.take(close_times(own.frame.time, higher, own.symbol) <= now())
    shown = result.frame.take(slice(first, None))
    read: PeersRead = {}
    peer = _keeping(lambda symbol: bars(symbol, higher).frame, read)
    source = IndicatorSource(
        shown,
        request.interval,
        lambda _: upper,
        (higher,),
        result.symbol,
        lambda symbol, _: peer(symbol),
    )
    quiet = np.errstate(all="ignore") if bool(np.any(upper.close <= 0)) else nullcontext()
    with quiet:
        outputs = source(spec.id, higher, params)
    # Its bars up to the last one a drawn bar reads, and the first one.
    index = align_context(shown, request.interval, upper, higher)
    known = upper.take(slice(0, int(index.max(initial=-1)) + 1))
    since = max(int(index.min(initial=len(known))), 0)
    markers = [o.name for o in spec.outputs if o.plot == "markers"]
    if markers:
        # From the bar before the window too: a window that starts mid-session is no new bar.
        lead = result.frame.take(slice(max(first - 1, 0), None))
        index = align_context(lead, request.interval, upper, higher)
        repeat = index[1:] == index[:-1]
        if first == 0:
            repeat = np.concatenate(([False], repeat))
        for name in markers:
            outputs[name] = np.where(repeat, np.nan, outputs[name])
    times: list[str] | list[int] = (
        [int(t) for t in shown.time]
        if request.interval.is_intraday
        else ts_to_iso_dates(shown.time)
    )
    return ComputeResponse(
        id=spec.id,
        version=spec.version,
        params=params,
        time=list(times),
        outputs={name: _values(y) for name, y in outputs.items()},
        warmup=spec.warmup(params),
        lookback=0,
        display_shift=0,
        note=volume_note(spec, params, result.symbol)
        or no_benchmark_note(spec, bind_symbol(spec, params, result.symbol), result.symbol),
        benchmark_note=benchmark_note(spec, params, known, higher, read, outputs, since=since),
    )


class ResponseRequest(BaseModel):
    id: Annotated[str, Field(min_length=1, max_length=40, description="Indicator id")]
    params: dict[str, ParamValue] = Field(
        default_factory=dict[str, ParamValue], description="Missing parameters use defaults"
    )


class FrequencyInfo(BaseModel):
    period: list[float] = Field(description="Cycle length in bars (log-spaced, 2 to 200)")
    magnitude_db: list[float] = Field(description="20 log10 |H|, floored at -120 dB")
    group_delay: list[float | None] = Field(description="Bars; null where |H| = 0")


class OutputResponseInfo(BaseModel):
    name: str
    label: str
    linear: bool
    reason: str | None = Field(description="Why there is no impulse/frequency response")
    step: list[float] = Field(description="Unit step response from the step bar on")
    ramp_lag: float | None = Field(
        description="Bars behind a straight line once settled; null for a band-pass output"
    )
    impulse: list[float] | None = Field(description="h_k from k = 0 (until it dies out)")
    dc_gain: float | None
    lag: float | None = Field(description="Centre of mass of h_k (bars)")
    nrf: float | None = Field(description="Noise reduction factor, sum of h_k^2")
    frequency: FrequencyInfo | None
    truncated: bool = Field(description="The impulse tail was cut before it died out")


class ResponseInfo(BaseModel):
    id: str
    version: int
    params: dict[str, ParamValue] = Field(description="Parameters used (defaults filled in)")
    outputs: list[OutputResponseInfo]


def _response_info(r: OutputResponse) -> OutputResponseInfo:
    f = r.frequency
    return OutputResponseInfo(
        name=r.name,
        label=r.label,
        linear=r.linear,
        reason=r.reason,
        step=r.step.tolist(),
        ramp_lag=r.ramp_lag,
        impulse=None if r.impulse is None else r.impulse.tolist(),
        dc_gain=r.dc_gain,
        lag=r.lag,
        nrf=r.nrf,
        frequency=None
        if f is None
        else FrequencyInfo(
            period=f.period.tolist(),
            magnitude_db=f.magnitude_db.tolist(),
            group_delay=_values(f.group_delay),
        ),
        truncated=r.truncated,
    )


@router.post("/indicators/response", response_model=ResponseInfo)
def indicator_response(request: ResponseRequest) -> ResponseInfo:
    """The filter view of an indicator: its measured impulse, step, ramp and frequency response
    for these parameters, from the real implementation on synthetic bars (no market data)."""
    spec = get_spec(request.id)
    params = resolve_params(spec, request.params)
    return ResponseInfo(
        id=spec.id,
        version=spec.version,
        params=params,
        outputs=[_response_info(r) for r in filter_response(spec, params)],
    )
