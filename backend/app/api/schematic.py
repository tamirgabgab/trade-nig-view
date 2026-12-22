"""``POST /api/schematic`` - the gate schematic (LK12, ADR 0233): a watcher's whole rule, or an
expression, as blocks and wires with each block's value on the bars up to ``to``
(``app.analysis.schematic``).

The rule is read as the Logic analyzer reads it (``app.api.lanes``): a watcher on its own bars, an
expression on the bars it is given. A block's value is therefore its lane's state on the same bar,
the bar still forming included. An expression may be a draft: a number as well as a true/false, with
its saved expressions as ``$name``, and with no symbol it is drawn with no values.

``to`` is a bar of the chart. On bars of the rule's interval the answer ends at that bar; on others
at the last one of the rule's that has closed by its close (a daily rule on an hourly chart knows
the day before). Read only.

A **draft** (LK13, ADR 0236) is an expression being edited in the drawing: its text may have empty
pins, and ``draft`` lists its loose parts. ``POST /api/schematic/edit`` makes one change and answers
the texts after it, or why it cannot be made; ``GET /api/schematic/blocks`` lists what can be added.
Neither keeps anything: what is edited is saved as every other text is, once it is whole.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.analysis import blocks, schematic, schematic_edit
from app.analysis.expr import MAX_LENGTH
from app.analysis.expr_eval import compile_expression
from app.analysis.schematic import Block
from app.api import lanes
from app.api.deps import get_alerts, get_bar_service, get_universe
from app.api.expressions import Store, saved_in
from app.api.lanes import ChartBar, ExpressionLanes, LanesError, WatcherLanes
from app.api.screens import SECTORS, sector_index
from app.api.strategies import bar_times
from app.backtest.market import close_times, last_closed
from app.data.alerts import AlertService
from app.data.bar_service import BarService, BarsResult
from app.data.universe import Universe
from app.models.bars import Interval

router = APIRouter(tags=["schematic"])

#: The most bars an answer holds, its last ones: 512 of a chart of regular hours are up to 1,261
#: with the extended ones.
MAX_BARS = 2000


DraftText = Annotated[str, StringConstraints(min_length=1, max_length=MAX_LENGTH)]


class SchematicRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    of: Annotated[WatcherLanes | ExpressionLanes, Field(discriminator="kind")]
    symbol: str | None = Field(
        default=None, min_length=1, max_length=20, description="Null: an expression's drawing alone"
    )
    to: ChartBar | None = Field(default=None, description="The last bar (missing: the newest)")
    start: int | None = Field(
        default=None, ge=0, description="The first bar: UTC epoch seconds (missing: the last alone)"
    )
    draft: list[DraftText] | None = Field(
        default=None, max_length=schematic_edit.MAX_LOOSE,
        description="An expression being edited: its loose parts (missing: it is not edited)",
    )  # fmt: skip
    replay: ChartBar | None = Field(
        default=None, description="A bar replay's bar: a bar's age is counted to its close, not now"
    )


class SchematicResponse(BaseModel):
    interval: Interval = Field(description="The bars read (a watcher's own)")
    adjusted: bool = Field(description="Read on dividend-adjusted prices")
    extended: bool = Field(description="Read on the extended hours' bars too")
    time: list[str | int] = Field(
        description="The bars of the values, as /api/bars gives their times (empty: no values)"
    )
    closed: int = Field(description="How many of them have closed (the newest may be forming)")
    lines: list[str] = Field(description="The rule's text, a line a row")
    blocks: list[Block] = Field(description="Each after the blocks it reads")
    root: int = Field(description="The block that is the whole rule (a draft's: its Result)")
    loose: list[int] = Field(
        description="A draft's loose parts: the last block of each, in their lines' order"
    )


class SchematicEditRequest(BaseModel):
    """One change of a draft; its blocks are numbered as ``/api/schematic`` draws the texts."""

    model_config = ConfigDict(extra="forbid")

    text: DraftText
    draft: list[DraftText] = Field(default=[], max_length=schematic_edit.MAX_LOOSE)
    edit: schematic_edit.Edit


class SchematicEdited(BaseModel):
    text: str = Field(description="The expression after the change")
    draft: list[str] = Field(description="Its loose parts")
    whole: bool = Field(description="It has no empty pin: it is an expression again")
    block: int | None = Field(description="The block that was added or changed, in the new drawing")


class SchematicBlocks(BaseModel):
    blocks: list[blocks.Template]


def window_of(result: BarsResult, start: int | None, to: ChartBar | None, clock: float) -> slice:
    """The bars from ``start`` up to ``to`` (module docstring)."""
    times, info = result.frame.time, result.symbol
    stop = len(times)
    if to is not None and to.interval == result.interval:
        stop = int(np.searchsorted(times, to.time, side="right"))
    elif to is not None:
        closes = close_times(times, result.interval, info)
        stop = int(np.searchsorted(closes, to.closed_by(info, clock), side="right"))
    first = stop - 1 if start is None else int(np.searchsorted(times, start))
    return slice(max(min(first, stop), stop - MAX_BARS, 0), stop)


@router.post(
    "/schematic",
    response_model=SchematicResponse,
    responses={404: {"description": "No such alert or symbol (problem+json)"}},
)
def gate_schematic(
    body: SchematicRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    alerts: Annotated[AlertService, Depends(get_alerts)],
    universe: Annotated[Universe, Depends(get_universe)],
    store: Store,
) -> SchematicResponse:
    """A rule's blocks and wires, and the blocks' values (module docstring)."""
    of, clock = body.of, lanes.now()
    if isinstance(of, WatcherLanes):
        if body.symbol is None:
            raise LanesError("A watcher's rule is read on a symbol")
        if body.draft is not None:
            raise LanesError("A watcher's rule is edited as a copy")
        replay = body.replay
        read = lanes.read_watcher(
            of, body.symbol, service, alerts, sector_index(universe), clock,
            None if replay is None else lambda info: replay.closed_by(info, clock),
        )  # fmt: skip
        result = read.result
        window = window_of(result, body.start, body.to, clock)
        drawn = schematic.rule(
            read.filters, read.inputs, result.frame, read.compiled_for, window,
            hold_bars=read.firing.hold_bars, decimals=result.symbol.decimals, sectors=SECTORS,
        )  # fmt: skip
    else:
        saved = saved_in(store)
        # The bars need the clock alone, not what the text reads: a draft may not be written out.
        full = "close"
        if body.draft is None:
            full = compile_expression(of.text, Interval.MIN1, saved).text
        result = ctx = None
        window = slice(0)
        if body.symbol is not None:
            if of.extended and not service.has_extended_hours(service.resolve(body.symbol)):
                of = of.model_copy(update={"extended": False})  # as a watcher's check reads it
            result, ctx = lanes.chart_bars(of, full, body.symbol, service)
            window = window_of(result, body.start, body.to, clock)
        drawn = (
            schematic.expression(of.text, saved, Interval.MIN1, ctx, window)
            if body.draft is None
            else schematic.draft([of.text, *body.draft], saved, ctx, window)
        )
    if result is None:
        assert isinstance(of, ExpressionLanes)  # noqa: S101 - a watcher has bars
        return SchematicResponse(
            interval=of.interval, adjusted=of.adjusted, extended=of.extended,
            time=[], closed=0, **drawn._asdict(),
        )  # fmt: skip
    times = result.frame.time
    at = last_closed(times, result.interval, result.symbol, datetime.fromtimestamp(clock, UTC))
    return SchematicResponse(
        interval=result.interval,
        adjusted=result.adjusted,
        extended=result.regular_hours is not None,
        time=list(bar_times(times[window], result.interval)),
        closed=max(min(at + 1, window.stop) - window.start, 0),
        **drawn._asdict(),
    )


@router.post("/schematic/edit", response_model=SchematicEdited)
def edit_schematic(body: SchematicEditRequest, store: Store) -> SchematicEdited:
    """One change of a draft (module docstring)."""
    got = schematic_edit.edited([body.text, *body.draft], body.edit, saved_in(store))
    return SchematicEdited(text=got.texts[0], draft=got.texts[1:], whole=got.whole, block=got.block)


@router.get("/schematic/blocks", response_model=SchematicBlocks)
def schematic_blocks(
    store: Store,
    interval: Annotated[Interval, Query(description="The bars the expression reads")],
) -> SchematicBlocks:
    """Every block that can be added to an expression, and the saved expressions."""
    names = sorted((row[0] for row in store.list()), key=str.casefold)
    return SchematicBlocks(blocks=blocks.templates(interval, names, saved_in(store)))
