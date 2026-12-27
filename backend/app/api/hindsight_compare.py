"""``/api/planner/hindsight/compare`` - a hindsight plan with one thing changed at a time (MX5, ADR
0284, ``app.hindsight.compare``): what each thing known in advance was worth, how often and in which
month one decides, what each input costs, and the same sum put in another way. A job for each
comparison, started when it is asked for. ``/deposits`` is every deposit of a form before a run."""

from __future__ import annotations

import datetime as dt
from dataclasses import replace
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.hindsight import (
    DepositsIn,
    HindsightRequest,
    HindsightSide,
    Ready,
    deposits_of,
    ready,
    refusals,
    side,
)
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.planner import filled, inflation_spec
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.hindsight import compare
from app.hindsight.spec import Plan
from app.macro.service import MacroService
from app.models.settings import Planner
from app.planner.data import Macro, cpi_path, rate_on
from app.planner.deposits import day_number
from app.planner.market import PlanError

router = APIRouter(tags=["planner"])

Of = Literal["ladder", "often", "costs", "schedules"]


class CompareRequest(HindsightRequest):
    of: Of = Field(
        description="What was known in advance, a rung at a time; every rhythm and month; the plan "
        "without each of its inputs; or its sum put in once and at every rhythm"
    )


class CompareRow(BaseModel):
    key: str = Field(
        description="The rung (`equal`, `one_stock`, `each_deposit`, `switches`), the months "
        "between two decisions or deposits (`0`: once), or the input left out (`plan`: none)"
    )
    month: int | None = Field(description="The calendar month decisions fall in; null: none")
    switches: bool = Field(description="Stocks may be switched")
    changed: bool = Field(description="Something else is bought or sold than in the plan itself")
    side: HindsightSide


class CompareResponse(BaseModel):
    of: Of
    rows: list[CompareRow]


class ScheduleOut(BaseModel):
    """What is put in on each day of a deposit, in the currency typed."""

    dates: list[dt.date]
    amounts: list[float]
    total: float
    end: dt.date


def _undollared(body: HindsightRequest, got: Ready) -> Plan | None:
    """The plan with the dollar at its first day's rate until the end; None: it has none."""
    rate = rate_on(got.fx, day_number(got.first))
    if not body.use_fx or rate is None or not (got.dollars or body.deposit_currency == "USD"):
        return None
    plan = got.plan
    flat = [replace(a, fx=np.full(len(a.days), rate)) if a.foreign else a for a in plan.assets]
    deposits = deposits_of(body.model_copy(update={"use_fx": False}), plan.end, got.cpi, got.fx)
    return replace(plan, assets=flat, deposits=deposits)


def run_compare(
    body: CompareRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> CompareResponse:
    with refusals():
        got = ready(body, service, macro, universe, lambda done: tick(0.1 * done))
        plan, cpi = got.plan, got.cpi

        def part(done: float) -> None:
            tick(0.1 + 0.9 * done)

        if body.of == "ladder":
            rows = compare.ladder(plan, cpi, part)
        elif body.of == "often":
            rows = compare.often(plan, cpi, part)
        elif body.of == "costs":
            rows = compare.costs(plan, cpi, part, undollared=_undollared(body, got))
        else:
            rows = compare.schedules(plan, cpi, part)
    names = [a.symbol for a in plan.assets]
    return CompareResponse(
        of=body.of,
        rows=[
            CompareRow(
                key=r.key, month=r.month, switches=r.switches, changed=r.changed,
                side=side(r.done, cpi, names),
            )
            for r in rows
        ],
    )  # fmt: skip


@router.post("/planner/hindsight/compare", response_model=CompareResponse)
def hindsight_compare(
    body: CompareRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> CompareResponse:
    """One comparison of a hindsight plan."""
    return run_compare(filled(body, planner), service, macro, universe, no_tick)


@router.post("/planner/hindsight/compare/job", response_model=JobOut)
def hindsight_compare_job(
    body: CompareRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The comparison in the background (``/planner/jobs``), one of each kind at a time."""
    asked = filled(body, planner)
    return job_out(
        jobs.start(
            f"hindsight-{body.of}", lambda tick: run_compare(asked, service, macro, universe, tick)
        )
    )


@router.get("/planner/hindsight/compare/jobs/{job_id}", response_model=CompareResponse)
def hindsight_compare_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> CompareResponse:
    """A background comparison's result, or its error as the endpoint would give it."""
    return jobs.result(job_id, CompareResponse)


@router.post("/planner/hindsight/deposits", response_model=ScheduleOut)
def hindsight_deposits(
    body: DepositsIn,
    macro: Annotated[MacroService, Depends(get_macro_service)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> ScheduleOut:
    """Every deposit the form asks for, before a run; until today at the latest, as a run is."""
    asked = filled(body, planner)
    starts = [d.date for d in asked.deposits] + [r.start for r in asked.recurring]
    today = dt.date.today()
    end = min(asked.end or today, today)
    with refusals():
        if not starts:
            raise PlanError("A plan needs at least one deposit")
        if end <= min(starts):
            raise PlanError("The end date must be after the first deposit", "sell")
        days = day_number(min(starts)), day_number(end)
        every = asked.every(end, cpi_path(inflation_spec(asked.inflation), *days, macro))
    on: dict[dt.date, float] = {}
    for d in every:
        if d.day < end:
            on[d.day] = on.get(d.day, 0.0) + d.amount
    return ScheduleOut(dates=[*on], amounts=[*on.values()], total=sum(on.values()), end=end)
