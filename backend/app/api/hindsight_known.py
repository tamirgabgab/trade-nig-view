"""``/api/planner/hindsight/known`` - what a hindsight plan's days would have left somebody who did
not know the future (MX7, ADR 0286, ``app.hindsight.known`` and ``app.hindsight.repeat``): the last
period's winner and its loser, an equal split and the S&P 500, among random routes; and whether a
winner goes on winning. ``/lists`` is what the tab's stocks may be picked from: today's S&P 500 and
Nasdaq-100, and whole ETFs."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.hindsight import (
    HindsightRequest,
    Ready,
    index_plan,
    ready,
    refusals,
)
from app.api.hindsight_periods import SumOut
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.planner import filled
from app.api.research_universe import Research
from app.data.bar_service import BarService
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.hindsight import known, repeat
from app.hindsight.replay import Replay
from app.hindsight.spec import CASH
from app.hindsight.summary import yearly
from app.macro.service import MacroService
from app.models.bars import FloatArray
from app.models.settings import Planner
from app.models.symbols import SymbolInfo
from app.planner.data import Macro
from app.planner.deposits import EPOCH
from app.planner.inflation import CpiPath
from app.planner.market import PlanError

router = APIRouter(tags=["planner"])

#: Bars of the random routes' histogram, on a log axis: they multiply, they do not add.
BARS = 40
SHARES = (0.05, 0.25, 0.5, 0.75, 0.95)


class KnownRequest(HindsightRequest):
    lookback_months: int = Field(
        default=12, ge=1, le=60, description="How far back a rule looks, until the day before"
    )
    may_wait: bool = Field(
        default=True, description="The rules may hold cash (when nothing rose), random routes too"
    )


class KnownWayOut(BaseModel):
    key: Literal["winner", "loser", "even", "index"]
    left: SumOut
    of_ceiling: float = Field(description="Its final sum as a share of the ceiling's")
    measured: float = Field(
        description="Its final sum as the random routes' are: each sale taxed by itself, no flat "
        "fee, parts of a share"
    )
    beats: float = Field(description="The share of the random routes that left less")


class PickOut(BaseModel):
    """What each rule bought on a decision; null: cash."""

    date: dt.date
    early: bool = Field(description="No stock had prices all along the look-back yet")
    winner: str | None
    winner_change: float | None = Field(description="Over the look-back, in shekels")
    loser: str | None
    loser_change: float | None


class RoutesOut(BaseModel):
    count: int
    every: bool = Field(description="All the routes there are, not a sample of them")
    low: float
    high: float
    quantiles: list[float] = Field(description="The 5, 25, 50, 75 and 95 percent points")
    edges: list[float] = Field(description="Of the bars, one more than `counts`")
    counts: list[int]


class NextOut(BaseModel):
    symbol: str
    before: float = Field(description="Its change in the first period, in shekels")
    after: float
    place: int = Field(description="In the second period: 1 is the best")


class PairOut(BaseModel):
    first: dt.date
    middle: dt.date
    last: dt.date
    stocks: int
    winner: NextOut
    loser: NextOut


class LuckOut(BaseModel):
    firsts: int = Field(description="Times it was first in the next period")
    firsts_expected: float = Field(description="What chance alone would have it")
    firsts_chance: float = Field(description="The chance of so many or more")
    place: float = Field(description="Its mean place: 0 the best, 1 the worst, chance 0.5")
    place_chance: float = Field(description="The chance of places so good or better")


class RepeatOut(BaseModel):
    pairs: list[PairOut]
    winner: LuckOut
    loser: LuckOut


class KnownResponse(BaseModel):
    ceiling: SumOut = Field(description="The best route on the same days, with no limits")
    ceiling_measured: float = Field(description="As a way's `measured`")
    ways: list[KnownWayOut]
    picks: list[PickOut]
    routes: RoutesOut
    repeat: RepeatOut | None = Field(description="Null: no two periods with two stocks in both")
    warnings: list[str]


class PickListedOut(BaseModel):
    symbol: str
    name: str
    kind: str = Field(description="Its sector, or the group of a fund with none")


class PickListOut(BaseModel):
    name: str
    as_of: dt.date | None = Field(description="The day of an index's list; null: the app's own")
    members: list[PickListedOut]


def run_known(
    body: KnownRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> KnownResponse:
    with refusals():
        got = ready(body, service, macro, universe, lambda done: tick(0.2 * done))
        plan, cpi = got.plan, got.cpi
        found = known.find_ways(
            plan, cpi, body.lookback_months, cash=body.may_wait,
            tick=lambda done: tick(0.2 + 0.7 * done),
        )  # fmt: skip
        warnings: list[str] = []
        ways = {"winner": found.winner, "loser": found.loser, "even": found.even}
        alone = index_plan(plan, body, service, universe, got.fx, warnings)
        if alone is not None:
            try:
                ways["index"] = known.even_way(alone, cpi)
            except PlanError as exc:
                warnings.append(f"Nothing in the S&P 500 beside it: {exc}")
        pairs = repeat.pairs(plan.assets, plan.end, body.lookback_months)
        tick(1.0)
    top = found.ceiling.done.final
    return KnownResponse(
        ceiling=_sum(found.ceiling.done, cpi),
        ceiling_measured=found.ceiling.measured,
        ways=[
            KnownWayOut.model_validate(
                {
                    "key": key,
                    "left": _sum(way.done, cpi),
                    "of_ceiling": way.done.final / top if top > 0.0 else 0.0,
                    "measured": way.measured,
                    "beats": known.below(found.routes, way.measured),
                }
            )
            for key, way in ways.items()
        ],
        picks=_picks(found, got),
        routes=_routes(found.routes, every=found.every),
        repeat=_repeat(pairs, [a.symbol for a in plan.assets]) if pairs else None,
        warnings=warnings,
    )


def _sum(done: Replay, cpi: CpiPath) -> SumOut:
    return SumOut(
        final=done.final,
        yearly=yearly(done, done.final),
        yearly_real=yearly(done, done.final, cpi),
    )


def _picks(found: known.Found, got: Ready) -> list[PickOut]:
    def name(asset: int) -> str | None:
        return None if asset == CASH else got.plan.assets[asset].symbol

    return [
        PickOut(
            date=EPOCH + dt.timedelta(days=w.day), early=w.early,
            winner=name(w.asset), winner_change=w.change,
            loser=name(x.asset), loser_change=x.change,
        )
        for w, x in zip(found.winners, found.losers, strict=True)
    ]  # fmt: skip


def _routes(left: FloatArray, *, every: bool) -> RoutesOut:
    low, high = float(left.min()), float(left.max())
    ladder = np.geomspace if low > 0.0 else np.linspace
    edges = ladder(low, high, BARS + 1) if high > low else np.array([low, high])
    edges[0], edges[-1] = low, high  # not a rounding away from them
    return RoutesOut(
        count=len(left),
        every=every,
        low=low,
        high=high,
        quantiles=[float(x) for x in np.quantile(left, SHARES)],
        edges=[float(x) for x in edges],
        counts=[int(x) for x in np.histogram(left, edges)[0]] if high > low else [len(left)],
    )


def _repeat(pairs: list[repeat.Pair], names: list[str]) -> RepeatOut:
    def out(x: repeat.Next) -> NextOut:
        return NextOut(symbol=names[x.asset], before=x.before, after=x.after, place=x.place)

    def luck(places: list[int]) -> LuckOut:
        x = repeat.luck(places, [p.count for p in pairs])
        return LuckOut(
            firsts=x.firsts, firsts_expected=x.firsts_expected, firsts_chance=x.firsts_chance,
            place=x.place, place_chance=x.place_chance,
        )  # fmt: skip

    return RepeatOut(
        pairs=[
            PairOut(
                first=p.first, middle=p.middle, last=p.last, stocks=p.count,
                winner=out(p.winner), loser=out(p.loser),
            )
            for p in pairs
        ],
        winner=luck([p.winner.place for p in pairs]),
        loser=luck([p.loser.place for p in pairs]),
    )  # fmt: skip


@router.post("/planner/hindsight/known", response_model=KnownResponse)
def hindsight_known(
    body: KnownRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> KnownResponse:
    """What the plan's days would have left somebody who did not know the future."""
    return run_known(filled(body, planner), service, macro, universe, no_tick)


@router.post("/planner/hindsight/known/job", response_model=JobOut)
def hindsight_known_job(
    body: KnownRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The same in the background (``/planner/jobs``)."""
    asked = filled(body, planner)
    return job_out(
        jobs.start("hindsight-known", lambda tick: run_known(asked, service, macro, universe, tick))
    )


@router.get("/planner/hindsight/known/jobs/{job_id}", response_model=KnownResponse)
def hindsight_known_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> KnownResponse:
    """A background answer, or its error as the endpoint would give it."""
    return jobs.result(job_id, KnownResponse)


@router.get("/planner/hindsight/lists")
def hindsight_lists(
    research: Research, universe: Annotated[Universe, Depends(get_universe)]
) -> list[PickListOut]:
    """What the plan's stocks may be picked from. An index's list is today's: picking from it is
    knowing who is still in it."""

    def out(name: str, members: list[SymbolInfo], as_of: dt.date | None = None) -> PickListOut:
        return PickListOut(
            name=name,
            as_of=as_of,
            members=[
                PickListedOut(symbol=s.symbol, name=s.name, kind=s.sector or s.group)
                for s in members
            ],
        )

    funds = [s for s in universe.symbols if s.type == "etf"]
    lists = [
        out("S&P 500", research.today(), research.as_of),
        out("Nasdaq-100", [*research.nasdaq], research.nasdaq_as_of),
        out("ETFs in New York", [s for s in funds if calendar_for(s) == "nyse"]),
        out("Funds in Tel Aviv", [s for s in funds if calendar_for(s) != "nyse"]),
    ]
    return [x for x in lists if x.members]
