"""``/api/planner/hindsight/periods`` - a hindsight plan over other periods (MX6, ADR 0285,
``app.hindsight.periods``): a map of start by length, or the plan's own length from every start; and
one of those periods by itself, with its route and when its money had better been put in."""

from __future__ import annotations

import datetime as dt
from itertools import pairwise
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.hindsight import (
    INDEX,
    ActionOut,
    HindsightRequest,
    HindsightSide,
    actions_of,
    index_of,
    plan_on,
    prices,
    refusals,
    side,
)
from app.api.hindsight_compare import CompareRow, rate_of, row_of
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.planner import filled
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.hindsight import compare, periods
from app.hindsight.replay import replay
from app.hindsight.search import search
from app.hindsight.spec import Plan
from app.hindsight.split import even_split
from app.macro.service import MacroService
from app.models.settings import Planner
from app.planner.data import HISTORICAL_FROM, Macro
from app.planner.deposits import add_months, months_between
from app.planner.inflation import CpiPath
from app.planner.market import PlanError
from app.planner.study import effective_samples

router = APIRouter(tags=["planner"])


class PeriodsRequest(HindsightRequest):
    of: Literal["map", "starts"] = Field(
        description="Every start by years and length, or the plan's own length from every month"
    )


class CellRequest(HindsightRequest):
    """One period: the plan moved by ``shift`` months until ``until``."""

    shift: int = Field(ge=-1200, le=1200)
    until: dt.date


class SumOut(BaseModel):
    final: float = Field(description="Shekels, net of every cost and tax")
    yearly: float | None = Field(description="The equivalent yearly return, net")
    yearly_real: float | None = Field(description="The same, after the CPI")


class PeriodOut(BaseModel):
    shift: int = Field(description="Months from the plan's own start")
    years: int | None = Field(description="Null: the plan's own length")
    start: dt.date
    end: dt.date
    trading: int = Field(description="The stocks that trade on its first day")
    route: SumOut
    even: SumOut


class LeftOut(BaseModel):
    shift: int
    years: int | None
    why: str


class PeriodsResponse(BaseModel):
    of: Literal["map", "starts"]
    stocks: int
    periods: list[PeriodOut] = Field(description="Those that could run, by start and then length")
    left_out: list[LeftOut] = Field(description="Those with prices that could not run")
    step: int = Field(description="Months between two starts")
    separate: float | None = Field(
        description="About how many of the starts do not overlap (`starts` alone)"
    )


class CellResponse(BaseModel):
    start: dt.date
    end: dt.date
    route: HindsightSide
    even: HindsightSide
    index: HindsightSide | None
    timing: list[CompareRow] = Field(description="As the comparison `timing` has them")
    actions: list[ActionOut]


def moved(body: HindsightRequest, months: int, end: dt.date) -> HindsightRequest:
    """The same deposits, so many months later (or earlier), until ``end``."""
    return body.model_copy(
        update={
            "deposits": [
                d.model_copy(update={"date": add_months(d.date, months)}) for d in body.deposits
            ],
            "recurring": [
                r.model_copy(update={"start": add_months(r.start, months)}) for r in body.recurring
            ],
            "end": end,
        }
    )


def _period(x: periods.Period) -> PeriodOut:
    return PeriodOut(
        shift=x.span.shift, years=x.span.years, start=x.span.start, end=x.span.end,
        trading=x.trading, route=_sum(x.route), even=_sum(x.even),
    )  # fmt: skip


def _sum(x: periods.Left) -> SumOut:
    return SumOut(final=x.final, yearly=x.yearly, yearly_real=x.yearly_real)


def run_periods(
    body: PeriodsRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> PeriodsResponse:
    with refusals():
        got = prices(body, service, macro, universe, lambda done: tick(0.1 * done))
        own = plan_on(body, got, macro)

        def at(shift: int, end: dt.date) -> tuple[Plan, CpiPath]:
            there = plan_on(moved(body, shift, end), got, macro)
            return there.plan, there.cpi

        chosen = periods.map_spans if body.of == "map" else periods.start_spans
        since = HISTORICAL_FROM if body.inflation.mode == "historical" else 0
        spans = chosen(own.plan, got.known, since)
        found, left_out = periods.run(at, spans, lambda done: tick(0.1 + 0.9 * done))
        if not found:
            why = f": {left_out[0][1]}" if left_out else ""
            raise PlanError(f"No other period of this plan can run{why}")

    term = max(months_between(own.first, own.plan.end), 1)
    span = found[-1].span.shift - found[0].span.shift
    return PeriodsResponse(
        of=body.of,
        stocks=len(own.plan.assets),
        periods=[_period(x) for x in found],
        left_out=[LeftOut(shift=x.shift, years=x.years, why=why) for x, why in left_out],
        step=min((b.shift - a.shift for a, b in pairwise(spans)), default=1)
        if body.of == "starts"
        else 12,
        separate=effective_samples(span, term) if body.of == "starts" else None,
    )


def run_cell(
    body: CellRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> CellResponse:
    with refusals():
        got = prices(body, service, macro, universe, lambda done: tick(0.1 * done))
        there = moved(body, body.shift, body.until)
        own = plan_on(there, got, macro)
        plan, cpi, names = own.plan, own.cpi, [a.symbol for a in own.plan.assets]
        best = search(plan, cpi, lambda done: tick(0.1 + 0.2 * done))
        done = replay(plan, best.orders, cpi, targets=best.targets)
        even = replay(plan, even_split(plan), cpi)
        index = index_of(plan, there, service, universe, cpi, own.fx, [])
        rows = compare.timing(plan, cpi, lambda done: tick(0.4 + 0.6 * done), rate_of(there, own))
    return CellResponse(
        start=own.first,
        end=plan.end,
        route=side(done, cpi, names),
        even=side(even, cpi, names),
        index=None if index is None else side(index, cpi, [INDEX]),
        timing=[row_of(r, own, days=True) for r in rows],
        actions=actions_of(done, plan, best),
    )


@router.post("/planner/hindsight/periods", response_model=PeriodsResponse)
def hindsight_periods(
    body: PeriodsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> PeriodsResponse:
    """A hindsight plan over other periods."""
    return run_periods(filled(body, planner), service, macro, universe, no_tick)


@router.post("/planner/hindsight/periods/job", response_model=JobOut)
def hindsight_periods_job(
    body: PeriodsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The periods in the background (``/planner/jobs``), one of each kind at a time."""
    asked = filled(body, planner)
    return job_out(
        jobs.start(
            f"hindsight-{body.of}", lambda tick: run_periods(asked, service, macro, universe, tick)
        )
    )


@router.get("/planner/hindsight/periods/jobs/{job_id}", response_model=PeriodsResponse)
def hindsight_periods_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> PeriodsResponse:
    """Background periods' result, or their error as the endpoint would give it."""
    return jobs.result(job_id, PeriodsResponse)


@router.post("/planner/hindsight/period", response_model=CellResponse)
def hindsight_period(
    body: CellRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> CellResponse:
    """One of the periods by itself."""
    return run_cell(filled(body, planner), service, macro, universe, no_tick)


@router.post("/planner/hindsight/period/job", response_model=JobOut)
def hindsight_period_job(
    body: CellRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """One period in the background: another one asked for stops it."""
    asked = filled(body, planner)
    return job_out(
        jobs.start("hindsight-period", lambda tick: run_cell(asked, service, macro, universe, tick))
    )


@router.get("/planner/hindsight/period/jobs/{job_id}", response_model=CellResponse)
def hindsight_period_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> CellResponse:
    """A background period's result, or its error as the endpoint would give it."""
    return jobs.result(job_id, CellResponse)
