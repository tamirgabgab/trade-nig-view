"""``POST /api/plane`` - the phase plane (LK10, ADR 0227): two numbers against each other on a
symbol's last bars, and the region where the rule is true (``app.analysis.plane``).

A watcher's rule and an Expression indicator's are read as the Logic analyzer reads them
(``app.api.lanes``: a watcher on its own bars, an expression on the chart's), and their axes are two
of the numbers they compare. A **pair** is any two numbers of the expression language on the
chart's bars, with a true/false text of its own for the region or none.

The plane stands at the last closed bar. In a replay it stands at the last one closed when the
replay's bar closes (``at``, of any interval: a daily watcher on an hourly replay knows the day
before), and that is the clock of the rule's ``Age (days)`` too. Its points are the ``bars`` up to
it, read off the whole history. Read only.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.analysis import plane
from app.analysis.expr import MAX_LENGTH, ExpressionError
from app.analysis.lanes import states_of, values_of
from app.api import lanes
from app.api.deps import get_alerts, get_bar_service, get_universe
from app.api.lanes import ChartBars, ExpressionLanes, WatcherLanes
from app.api.screens import SECTORS, sector_index
from app.api.strategies import bar_times
from app.backtest.market import close_times
from app.data.alerts import AlertService
from app.data.bar_service import BarService, BarsResult
from app.data.universe import Universe
from app.display import Kind
from app.errors import ChartLabError
from app.indicators import expr
from app.models.bars import Interval
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["plane"])


class PlaneError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "no_plane"


class Pair(ChartBars):
    """Two numbers of the expression language, on the chart's bars."""

    kind: Literal["pair"]
    x: str = Field(min_length=1, max_length=MAX_LENGTH)
    y: str = Field(min_length=1, max_length=MAX_LENGTH)
    condition: str | None = Field(
        default=None, min_length=1, max_length=MAX_LENGTH, description="True in the region"
    )


class ReplayBar(BaseModel):
    """The chart's bar a replay stands at."""

    model_config = ConfigDict(extra="forbid")

    time: int = Field(ge=0, description="UTC epoch seconds of its start")
    interval: Interval


class PlaneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=20)
    of: Annotated[WatcherLanes | ExpressionLanes | Pair, Field(discriminator="kind")]
    x: int = Field(default=0, ge=0, description="The number across, by its place in `quantities`")
    y: int = Field(default=1, ge=0, description="The number up")
    bars: int = Field(default=250, ge=2, le=1000)
    at: ReplayBar | None = Field(
        default=None, description="Nothing after this bar's close is read (missing: up to now)"
    )


class PlaneAxis(BaseModel):
    label: str
    kind: Kind
    values: list[float | None] = Field(description="On each bar (null: not defined yet)")
    lo: float
    hi: float
    lines: list[float] = Field(description="The thresholds the conditions compare it with")


class PlaneHeld(BaseModel):
    label: str
    met: bool | None = Field(description="Its verdict on the last bar (null: undecided)")
    blocks: bool = Field(description="Nothing is shaded, and its other verdict alone would do it")


class PlaneFixed(BaseModel):
    label: str
    value: float
    kind: Kind


class PlaneResponse(BaseModel):
    symbol: str
    interval: Interval = Field(description="The bars read (a watcher's own)")
    adjusted: bool
    extended: bool
    time: list[str | int] = Field(description="The bars, as /api/bars gives their times")
    quantities: list[str] = Field(description="The numbers the rule compares")
    x: PlaneAxis
    y: PlaneAxis
    met: str = Field(description="The rule on each bar: 1, 0 or - (undecided, or no rule)")
    region: list[plane.Rect] | None = Field(
        description="Where the rule is true, as [x0, x1, y0, y1] (null: no rule)"
    )
    held: list[PlaneHeld] = Field(description="Conditions kept as they are on the last bar")
    fixed: list[PlaneFixed] = Field(description="Numbers kept as they are on the last bar")


@router.post(
    "/plane",
    response_model=PlaneResponse,
    responses={404: {"description": "No such alert or symbol (problem+json)"}},
)
def phase_plane(
    body: PlaneRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    alerts: Annotated[AlertService, Depends(get_alerts)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> PlaneResponse:
    """Two of a rule's numbers against each other, and where it is true (module docstring)."""
    now = lanes.now()

    def clock(info: SymbolInfo) -> float:
        if body.at is None:
            return now
        close = close_times(np.array([body.at.time]), body.at.interval, info)[0]
        return min(now, float(close))  # a replay may stand on the bar still forming

    def window(result: BarsResult) -> slice:
        closes = close_times(result.frame.time, result.interval, result.symbol)
        at = int(np.searchsorted(closes, clock(result.symbol), side="right")) - 1
        if at < 1:
            raise PlaneError("Two closed bars at least are needed")
        return slice(max(at + 1 - body.bars, 0), at + 1)

    of = body.of
    if isinstance(of, Pair):
        for text, want in ((of.x, "number"), (of.y, "number"), (of.condition, "bool")):
            if text is not None and expr.compiled(text).kind != want:
                named = "true/false condition" if want == "bool" else want
                raise ExpressionError(1, f"`{text}` is not a {named}")
        result, ctx = lanes.chart_bars(of, of.x, body.symbol, service)
        shown = window(result)
        rule = plane.pair(of.x, of.y, of.condition, ctx, Interval.MIN1, shown)
        x, y = rule.quantities
    else:
        read = (
            lanes.read_expression(of, body.symbol, service)
            if isinstance(of, ExpressionLanes)
            else lanes.read_watcher(
                of, body.symbol, service, alerts, sector_index(universe), now, clock
            )
        )
        result = read.result
        shown = window(result)
        rule = plane.read(
            read.filters, read.inputs, result.frame, read.compiled_for, shown, sectors=SECTORS
        )
        if not rule.quantities:
            raise PlaneError("This rule compares no numbers that the plane can put on an axis")
        # An edited rule may have fewer numbers than when these were picked: then its first two.
        picked = (body.x, body.y) if max(body.x, body.y) < len(rule.quantities) else (0, 1)
        x, y = (rule.quantities[k] for k in picked)
    if x.key == y.key:
        raise PlaneError("Pick two different numbers: both axes show the same one")
    found = plane.region(rule, x, y)

    def axis(q: plane.Quantity, a: plane.Axis) -> PlaneAxis:
        return PlaneAxis(
            label=q.label, kind=q.kind, values=values_of(q.values), lo=a.lo, hi=a.hi, lines=a.lines
        )

    return PlaneResponse(
        symbol=result.symbol.symbol,
        interval=result.interval,
        adjusted=result.adjusted,
        extended=result.regular_hours is not None,
        time=list(bar_times(result.frame.time[shown], result.interval)),
        quantities=[q.label for q in rule.quantities],
        x=axis(x, found.x),
        y=axis(y, found.y),
        met=states_of(rule.met),
        region=None if rule.tree is None else found.rects,
        held=[
            PlaneHeld(label=h.label, met=None if np.isnan(h.met) else h.met == 1, blocks=b)
            for h, b in found.held
        ],
        fixed=[PlaneFixed(label=t, value=v, kind=k) for t, (v, k) in found.fixed.items()],
    )
