"""``POST /api/lanes`` - the Logic analyzer (LK9, ADR 0221): a watcher's rule, or an Expression
indicator's, as 0/1 lanes over the chart's bars with its firings (``app.analysis.lanes``).

* **A watcher** is read as its check reads it: on its own interval, adjustment and hours, whatever
  the chart shows, on any symbol (a research watcher's member on the member's own bars); the log's
  firings of this watcher on this symbol are marked.
* **An expression** is read as its line is drawn: on the chart's own bars (Heikin Ashi too), with
  the indicator's calendar and time zone. It has no log: a mark is a bar where it becomes true.

The verdicts and the firings run over the whole history, so nothing in the window depends on where
it starts; the answer holds the bars of ``[start, end]``. The bar still forming has lanes and no
mark: a watcher judges closed bars only. Read only: nothing is stored and nothing fires.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Annotated, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.analysis.expr import MAX_LENGTH
from app.analysis.expr_eval import Context, Values
from app.analysis.lanes import Firing, Lane, LaneMark, lanes_of, marks_of, shown
from app.analysis.transforms import Transform
from app.analysis.watch import RuleInputs, WatchTrigger, rule_inputs
from app.api.deps import get_alerts, get_bar_service, get_universe
from app.api.screens import SECTORS, sector_index
from app.api.strategies import bar_times
from app.backtest.market import close_times, last_closed
from app.backtest.signals import IndicatorSource
from app.data.alerts import AlertNotFoundError, AlertService, WatcherRule
from app.data.bar_service import BarService, BarsResult
from app.data.universe import Universe
from app.display import plural
from app.errors import ChartLabError
from app.indicators import expr
from app.indicators.registry import bind_symbol, resolve_params
from app.models.bars import BarFrame, Interval
from app.models.screens import FilterGroup, FilterRow, ScreenFilters, ScreenOperand
from app.models.settings import MAX_BUSES, BusId, BusLanes
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["lanes"])

EVERYTHING = 1_000_000_000


class LanesError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "no_lanes"


class WatcherLanes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["watcher"]
    alert_id: str = Field(min_length=1, max_length=64)


class ChartBars(BaseModel):
    """The chart's bars, and the clock an expression on them reads."""

    model_config = ConfigDict(extra="forbid")

    calendar: str = Field(default="auto", max_length=20)
    zone: str = Field(default="auto", max_length=20)
    interval: Interval = Interval.D1
    adjusted: bool = True
    extended: bool = False
    transform: Transform = Transform.NONE


class ChartBar(BaseModel):
    """A bar of the chart: a replay's own, or the one a reading ends at."""

    model_config = ConfigDict(extra="forbid")

    time: int = Field(ge=0, description="UTC epoch seconds of its start")
    interval: Interval

    def closed_by(self, info: SymbolInfo, clock: float) -> float:
        """When it closed, or ``clock`` while it is still forming."""
        return min(clock, float(close_times(np.array([self.time]), self.interval, info)[0]))


class ExpressionLanes(ChartBars):
    """An Expression indicator, on the chart's bars."""

    kind: Literal["expression"]
    text: str = Field(min_length=1, max_length=MAX_LENGTH)


class LanesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=20)
    of: Annotated[WatcherLanes | ExpressionLanes, Field(discriminator="kind")]
    start: int = Field(ge=0, description="First bar: UTC epoch seconds of its start, inclusive")
    end: int = Field(ge=0, description="Last bar, inclusive")
    toggled: list[int] = Field(
        default_factory=list[int],
        max_length=500,
        description="The lanes turned from how they start (a group open, an expression folded)",
    )
    skip: int = Field(
        default=0, ge=0, le=500, description="Open lanes passed over after the rule's (the next 11)"
    )
    buses: dict[BusId, BusLanes] = Field(
        default_factory=dict[BusId, BusLanes],
        max_length=MAX_BUSES,
        description="The lanes read as one value, by the bus's number (one the rule lacks is not "
        "read)",
    )


class LanesResponse(BaseModel):
    time: list[str | int] = Field(description="The bars, as /api/bars gives their times")
    closed: int = Field(description="How many of them have closed (the newest may be forming)")
    adjusted: bool = Field(description="Read on dividend-adjusted prices")
    extended: bool = Field(description="Read on the extended hours' bars too")
    lanes: list[Lane] = Field(description="The rule, then what is open under it, at most 12")
    more: int = Field(description="Open lanes after these")
    marks: list[LaneMark]


def now() -> float:
    """The server's clock (a test moves it)."""
    return time.time()


@dataclass(frozen=True, slots=True)
class RuleRead:
    """A rule and what it reads on a symbol's whole history."""

    filters: ScreenFilters
    inputs: RuleInputs
    result: BarsResult
    compiled_for: Interval  # the interval its expressions are compiled for
    firing: Firing
    logged: dict[int, str]  # the watcher's log on this symbol, by bar


@router.post(
    "/lanes",
    response_model=LanesResponse,
    responses={404: {"description": "No such alert or symbol (problem+json)"}},
)
def rule_lanes(
    body: LanesRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    alerts: Annotated[AlertService, Depends(get_alerts)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> LanesResponse:
    """A rule's lanes and firings on ``[start, end]`` (module docstring)."""
    clock = now()
    read = (
        read_expression(body.of, body.symbol, service)
        if isinstance(body.of, ExpressionLanes)
        else read_watcher(body.of, body.symbol, service, alerts, sector_index(universe), clock)
    )
    frame, info, interval = read.result.frame, read.result.symbol, read.result.interval
    first = int(np.searchsorted(frame.time, body.start))
    window = slice(first, int(np.searchsorted(frame.time, body.end, side="right")))
    result = read.result
    if window.start >= window.stop:
        return LanesResponse(
            time=[], closed=0, adjusted=result.adjusted, extended=result.regular_hours is not None,
            lanes=[], more=0, marks=[],
        )  # fmt: skip
    items, v = lanes_of(
        read.filters, read.inputs, frame, read.compiled_for, window,
        decimals=info.decimals, sectors=SECTORS,
    )  # fmt: skip
    several = len(read.filters.groups) > 1
    lanes, more = shown(items, body.toggled, several, body.skip, body.buses)
    at = last_closed(frame.time, interval, info, datetime.fromtimestamp(clock, UTC))
    closed = min(at + 1, window.stop)
    return LanesResponse(
        time=list(bar_times(frame.time[window], interval)),
        closed=max(closed - first, 0),
        adjusted=result.adjusted,
        extended=result.regular_hours is not None,
        lanes=lanes,
        more=more,
        marks=marks_of(
            v[:closed], read.firing, first, read.logged, watcher=body.of.kind == "watcher"
        ),
    )


def chart_bars(
    of: ChartBars, text: str, symbol: str, service: BarService
) -> tuple[BarsResult, Context]:
    """The chart's bars, and what the expression ``text`` reads on them as the indicator does."""
    result = service.get_bars(
        symbol, of.interval, adjusted=of.adjusted, limit=EVERYTHING, transform=of.transform,
        seconds=True, extended=of.extended, positive=False,
    )  # fmt: skip
    given = {"expression": text, "calendar": of.calendar, "zone": of.zone}
    params = bind_symbol(expr.SPEC, resolve_params(expr.SPEC, given), result.symbol)
    return result, expr.context(result.frame, params)


def read_expression(of: ExpressionLanes, symbol: str, service: BarService) -> RuleRead:
    """A true/false expression on the chart's bars, read as the indicator reads it."""
    compiled = expr.compiled(of.text)
    if compiled.kind != "bool":
        raise LanesError("This expression is a number: compare it (e.g. > 0) to make it a rule")
    result, ctx = chart_bars(of, of.text, symbol, service)
    exprs = {of.text: compiled}
    row = FilterRow(left=ScreenOperand(expr=of.text))
    return RuleRead(
        ScreenFilters(groups=[FilterGroup(rows=[row])]),
        RuleInputs([], [], [Values({}, exprs, ctx)], exprs, ctx),
        result, Interval.MIN1, Firing(), {},
    )  # fmt: skip


def read_watcher(
    of: WatcherLanes,
    symbol: str,
    service: BarService,
    alerts: AlertService,
    sector_of: Callable[[str], int],
    clock: float,
    aged_at: Callable[[SymbolInfo], float] | None = None,
) -> RuleRead:
    """A watcher's rule on ``symbol``, read on its own bars as its check reads them (``aged_at``:
    the time a bar's age is counted to, when it is not ``clock``)."""
    held = alerts.snapshot()
    alert = next((a for a in held.alerts if a.id == of.alert_id), None)
    if alert is None:
        raise AlertNotFoundError("This watcher was deleted")
    rule = alert.rule
    if not isinstance(rule, WatcherRule):
        raise LanesError("Only a watcher has lanes: this alert has no rows")
    if rule.strategy is not None:
        raise LanesError("A Python strategy has no rows to open")
    if rule.machine is not None:
        raise LanesError("A state machine has states, not rows: the Watch board shows where it is")

    def bars(name: str, interval: Interval) -> BarsResult:
        own = alerts.research_bars(name, rule, EVERYTHING)
        if own is not None:
            return own
        extended = interval == rule.interval and rule.extended
        return service.get_bars(
            name, interval, adjusted=rule.adjusted, limit=EVERYTHING, positive=False,
            extended=extended and service.has_extended_hours(service.resolve(name)),
        )  # fmt: skip

    def context(interval: Interval) -> BarFrame:  # an indicator's own, longer interval
        own = bars(symbol, interval)
        return own.frame.take(close_times(own.frame.time, interval, own.symbol) <= clock)

    member = alerts.research_bars(symbol, rule, EVERYTHING)
    result = member or bars(symbol, rule.interval)
    frame, info = result.frame, result.symbol
    if len(frame) == 0:
        raise LanesError("No bars of this symbol are loaded yet")
    own_sector = member is not None and info.sector in SECTORS  # as its check reads it
    sector = SECTORS.index(info.sector) if own_sector else sector_of(info.symbol)
    source = IndicatorSource(
        frame, rule.interval, context,
        [i.interval for i in rule.filters.indicators if i.interval is not None],
        info, lambda name, interval: bars(name, interval).frame,
    )  # fmt: skip
    closes = close_times(frame.time, rule.interval, info)
    aged = clock if aged_at is None else aged_at(info)
    inputs = rule_inputs(rule.filters, frame, rule.interval, info, source, closes, aged, sector)
    trigger = cast(WatchTrigger, alert.trigger)  # never once (AlertIn's validator)
    mine = [f for f in held.log if f.alert_id == alert.id and f.symbol == info.symbol]
    place = {t: i for i, t in enumerate(bar_times(frame.time, rule.interval))} if mine else {}
    logged = {
        place[f.bar]: "Fired"
        + (f"; {plural(f.earlier, 'earlier bar')} met it unchecked" if f.earlier else "")
        for f in mine
        if f.bar in place
    }
    return RuleRead(
        rule.filters, inputs, result, rule.interval,
        Firing(trigger, rule.hold_bars, rule.rearm_bars, rule.cooldown), logged,
    )  # fmt: skip
