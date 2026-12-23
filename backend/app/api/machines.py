"""``POST /api/machine`` - a watcher's state machine on a symbol (LK15, ADR 0241): the state after
each bar's close, what moved it there and what it remembers, on a window of bars, and how often each
state and each of its rows was reached over the history (``app.analysis.machine_history``).

The machine is a saved watcher's or a **draft**'s, the rule of a watcher that is being written. It
is read as the watcher's check reads it (``app.api.lanes``: its own interval, adjustment and hours),
on closed bars alone and at most the newest ``machine_history.MAX_BARS``: a machine has no state on
the bar still forming. In a bar replay nothing after the replay's bar is counted. Read only.
"""

from __future__ import annotations

from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.analysis import machine_history
from app.analysis.machine import UNKNOWN, Machine, Step, Track
from app.api import lanes
from app.api.deps import get_alerts, get_bar_service
from app.api.lanes import ChartBar, DraftRule, WatcherLanes
from app.api.schematic import window_of
from app.api.strategies import bar_times
from app.data.alerts import AlertService
from app.data.bar_service import BarService, BarsResult
from app.models.bars import Interval
from app.models.machines import Coverage, Remembered

router = APIRouter(tags=["machine"])


class MachineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=20)
    of: Annotated[WatcherLanes | DraftRule, Field(discriminator="kind")]
    to: ChartBar | None = Field(default=None, description="The last bar (missing: the newest)")
    start: int | None = Field(
        default=None, ge=0, description="The first bar: UTC epoch seconds (missing: the last alone)"
    )
    replay: ChartBar | None = Field(
        default=None, description="A bar replay's bar: nothing after its close is counted"
    )


class MachineStep(BaseModel):
    """The machine entered a state."""

    at: int = Field(description="Its bar's place in `time` (below 0: a bar before them)")
    state: int = Field(description="The state's number: 0 is Idle")
    cause: int = Field(
        description="What moved it: the number of a row of the state before, from 0; -1 the "
        "cancel, -2 the time limit, -3 not known (the first step alone)"
    )
    remembered: list[Remembered]


class MachineResponse(BaseModel):
    interval: Interval = Field(description="The bars read (the watcher's own)")
    adjusted: bool = Field(description="Read on dividend-adjusted prices")
    extended: bool = Field(description="Read on the extended hours' bars too")
    time: list[str | int] = Field(description="The window's bars, as /api/bars gives their times")
    states: str = Field(
        description="A character a bar: the number of its state after the close, - not known"
    )
    steps: list[MachineStep] = Field(description="The window's, and the one before them")
    coverage: Coverage


def step_of(m: Machine, s: Step, first: int) -> MachineStep:
    names = m.states[s.state].names
    return MachineStep(
        at=s.at - first, state=s.state, cause=s.cause,
        remembered=[
            Remembered(name=k, value=v if np.isfinite(v) else None, price=names[k])
            for k, v in s.kept.items()
        ],
    )  # fmt: skip


def coverage_of(m: Machine, track: Track, result: BarsResult) -> Coverage:
    """One symbol's counts."""
    n = len(track.states)
    ends = [int(result.frame.time[0]), int(result.frame.time[n - 1])] if n else []
    first, last = bar_times(np.array(ends, dtype=np.int64), result.interval) if n else (None, None)
    tallied = machine_history.tallies(m)
    machine_history.tally(track, tallied)
    return Coverage(
        first=first, last=last, bars=n, unknown=int(np.count_nonzero(track.states == UNKNOWN)),
        states=machine_history.cover(m, tallied),
    )  # fmt: skip


@router.post(
    "/machine",
    response_model=MachineResponse,
    responses={404: {"description": "No such alert or symbol (problem+json)"}},
)
def state_machine(
    body: MachineRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    alerts: Annotated[AlertService, Depends(get_alerts)],
) -> MachineResponse:
    """A state machine's states on a window of bars, and its counts (module docstring)."""
    clock = lanes.now()
    read = lanes.read_machine(body.of, body.symbol, service, alerts, clock)
    m, result = read.machine, read.result
    window = window_of(result, body.start, body.to, clock)
    upto = len(result.frame) if body.replay is None else window_of(
        result, None, body.replay, clock
    ).stop  # fmt: skip
    track = machine_history.cut(read.track, upto)
    window = slice(min(window.start, upto), min(window.stop, upto))
    shown = machine_history.steps_in(track, window)
    before = max(shown.start - 1, 0)
    return MachineResponse(
        interval=result.interval,
        adjusted=result.adjusted,
        extended=result.regular_hours is not None,
        time=list(bar_times(result.frame.time[window], result.interval)),
        states=machine_history.lane(m, track, window).states,
        steps=[step_of(m, s, window.start) for s in track.steps[before : shown.stop]],
        coverage=coverage_of(m, track, result),
    )
