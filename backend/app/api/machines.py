"""``/api/machine`` - a watcher's state machine on a symbol (LK15, ADR 0242): the state after
each bar's close, what moved it there and what it remembers, on a window of bars, and how often each
state and each of its rows was reached over the history (``app.analysis.machine_history``).

The machine is a saved watcher's or a **draft**'s, the rule of a watcher that is being written. It
is read as the watcher's check reads it (``app.api.lanes``: its own interval, adjustment and hours),
on closed bars alone and at most the newest ``machine_history.MAX_BARS``: a machine has no state on
the bar still forming. In a bar replay nothing after the replay's bar is counted. Read only.

**What followed** (``/api/machine/followed``) is NT5's Event study (``app.api.event_research``) with
the entries of each state but Idle as its occurrences, on the chart's symbol or on every symbol the
watcher checks: in at the next bar's open, out at the close of each of Settings' horizons, net of
the study's costs, against every bar an entry could follow whose state is known. Each symbol's bars
and run are the ones of the reading above, so its entries are the same. It is a job
(``/api/planner/jobs/{id}`` has its progress and Stop); each state and horizon is recorded once
among the set's trials, with the Event study's own.
"""

from __future__ import annotations

from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.analysis import machine_history
from app.analysis.event_research import SymbolInput
from app.analysis.machine import UNKNOWN, Machine, Step, Track, compiled
from app.api import lanes
from app.api.deps import get_alerts, get_bar_service
from app.api.event_research import EventResearch, Studies
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out
from app.api.lanes import ChartBar, DraftRule, WatcherLanes
from app.api.schematic import window_of
from app.api.strategies import bar_times
from app.data.alerts import AlertService, WatchScope
from app.data.bar_service import BarService, BarsResult
from app.models.bars import Interval
from app.models.event_research import HorizonStats, Side, StudySet
from app.models.machines import Coverage, Remembered
from app.models.screens import LeftOut

router = APIRouter(tags=["machine"])

JOB_KIND = "machine"


class _OfMachine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=20)
    of: Annotated[WatcherLanes | DraftRule, Field(discriminator="kind")]
    replay: ChartBar | None = Field(
        default=None, description="A bar replay's bar: nothing after its close is counted"
    )


class MachineRequest(_OfMachine):
    to: ChartBar | None = Field(default=None, description="The last bar (missing: the newest)")
    start: int | None = Field(
        default=None, ge=0, description="The first bar: UTC epoch seconds (missing: the last alone)"
    )


class FollowedRequest(_OfMachine):
    every: bool = Field(
        default=False, description="On every symbol the watcher checks, not on `symbol` alone"
    )
    side: Side = "long"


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


class StateFollowed(BaseModel):
    """What followed the entries of one state."""

    name: str
    horizons: list[HorizonStats]


class MachineFollowed(BaseModel):
    coverage: Coverage = Field(description="Of all the symbols studied together")
    states: list[StateFollowed] = Field(description="Every state but Idle")
    side: Side
    minimum: int = Field(description="The fewest cases that are answered (Settings)")
    costs: str = Field(description="The costs in words")
    set_size: int = Field(description="Symbols asked")
    studied: int = Field(description="Symbols counted")
    left_out: list[LeftOut]
    survivorship: str
    fdr_q: float
    family: int = Field(description="The p-values FDR was taken over")
    tried: int = Field(description="Conditions tried on this set so far (the Event study's too)")


def step_of(m: Machine, s: Step, first: int) -> MachineStep:
    names = m.states[s.state].names
    return MachineStep(
        at=s.at - first, state=s.state, cause=s.cause,
        remembered=[
            Remembered(name=k, value=v if np.isfinite(v) else None, price=names[k])
            for k, v in s.kept.items()
        ],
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
    count = machine_history.Count(m)
    count.add(track, result.frame.time[:upto])
    shown = machine_history.steps_in(track, window)
    before = max(shown.start - 1, 0)
    return MachineResponse(
        interval=result.interval,
        adjusted=result.adjusted,
        extended=result.regular_hours is not None,
        time=list(bar_times(result.frame.time[window], result.interval)),
        states=machine_history.lane(m, track, window).states,
        steps=[step_of(m, s, window.start) for s in track.steps[before : shown.stop]],
        coverage=count.coverage(result.interval),
    )


def set_of(scope: WatchScope, symbol: str) -> StudySet:
    """Every symbol a watcher of ``scope`` checks, as the Event study names a set."""
    if scope.watchlist is not None:
        return StudySet(kind="watchlist", watchlist=scope.watchlist)
    if scope.universe is not None:
        return StudySet(kind="research" if scope.research else "universe")
    return StudySet(kind="symbols", symbols=[symbol])


def followed(
    body: FollowedRequest,
    studies: EventResearch,
    service: BarService,
    alerts: AlertService,
    tick: Tick,
) -> MachineFollowed:
    """What followed each state's entries (module docstring)."""
    clock, rule = lanes.now(), lanes.rule_of(body.of, alerts)
    if rule.machine is None:
        raise lanes.LanesError("Only a state machine has states")
    if body.replay is not None:
        clock = body.replay.closed_by(service.resolve(body.symbol), clock)
    draft = DraftRule(kind="draft", rule=rule)
    tracks: dict[str, Track] = {}

    def read(symbol: str) -> BarsResult:
        got = lanes.read_machine(draft, symbol, service, alerts, clock)
        tracks[got.result.symbol.symbol] = got.track
        return got.result

    one = StudySet(kind="symbols", symbols=[body.symbol])
    which = set_of(rule.scope, body.symbol) if body.every else one
    left: list[LeftOut] = []
    reads, size, survivorship = studies.read_set(which, rule.interval, left, tick, read)
    cfg = studies.config(body.side)
    costs = studies.costs(reads, rule.interval, cfg)
    m = compiled(rule.machine, rule.interval)
    count, inputs = machine_history.Count(m), list[SymbolInput]()
    for r in reads:
        track = tracks[r.info.symbol]
        count.add(track, r.frame.time, r.member)
        known = r.enterable(rule.interval) & (track.states != UNKNOWN)
        entered = machine_history.entered(m, track)
        inputs.append(SymbolInput(r.info.symbol, r.frame, entered, known, costs[r.info.symbol]))
    found = studies.study(inputs, cfg, left, tick)
    states = [
        StateFollowed(name=s.name, horizons=v.horizons)
        for s, v in zip(m.states[1:], found.variants, strict=True)
    ]
    asked = rule.model_dump(mode="json", include={"interval", "adjusted", "extended", "machine"})
    return MachineFollowed(
        coverage=count.coverage(rule.interval),
        states=states,
        side=cfg.side,
        minimum=cfg.minimum,
        costs=studies.costs_text(),
        set_size=size,
        studied=len(inputs),
        left_out=left,
        survivorship=survivorship,
        fdr_q=cfg.fdr_q,
        family=found.family,
        tried=studies.tried(
            which, {**asked, "side": body.side}, cfg.horizons, {s.name: s.horizons for s in states}
        ),
    )


@router.post("/machine/followed", response_model=JobOut, status_code=202)
def start_followed(
    body: FollowedRequest,
    studies: Studies,
    service: Annotated[BarService, Depends(get_bar_service)],
    alerts: Annotated[AlertService, Depends(get_alerts)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """Start measuring what followed each state (a job; module docstring)."""
    return job_out(
        jobs.start(JOB_KIND, lambda tick: followed(body, studies, service, alerts, tick))
    )


@router.get("/machine/followed/jobs/{job_id}", response_model=MachineFollowed)
def followed_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> MachineFollowed:
    """What followed, once its job has ended."""
    return jobs.result(job_id, MachineFollowed)
