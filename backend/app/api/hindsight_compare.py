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
from app.hindsight.timing import Rate, in_shekels
from app.macro.service import MacroService
from app.models.settings import Planner
from app.planner.data import Macro, cpi_path, rate_on
from app.planner.deposits import EPOCH, day_number
from app.planner.market import PlanError

router = APIRouter(tags=["planner"])

Of = Literal["ladder", "often", "costs", "schedules", "timing"]


class CompareRequest(HindsightRequest):
    of: Of = Field(
        description="What was known in advance, a rung at a time; every rhythm and month; the plan "
        "without each of its inputs; its sum put in once and at every rhythm; or its deposits "
        "on their best days"
    )


class CompareRow(BaseModel):
    key: str = Field(
        description="The rung (`equal`, `one_stock`, `each_deposit`, `switches`), the months "
        "between two decisions or deposits (`0`: once), the input left out (`plan`: none), or "
        "when the money comes: `yours`, `on_the_day` (your days, bought on them), `each_best` "
        "(each on its best day until the next), `one_best` (all of it on one day)"
    )
    month: int | None = Field(description="The calendar month decisions fall in; null: none")
    switches: bool = Field(description="Stocks may be switched")
    changed: bool = Field(description="Something else is bought or sold than in the plan itself")
    days: list[dt.date] = Field(
        default_factory=list[dt.date], description="Of its deposits, when they are what changed"
    )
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
        elif body.of == "schedules":
            rows = compare.schedules(plan, cpi, part)
        else:
            rows = compare.timing(plan, cpi, part, rate_of(body, got))
    return CompareResponse(
        of=body.of, rows=[row_of(r, got, days=body.of == "timing") for r in rows]
    )


def rate_of(body: HindsightRequest, got: Ready) -> Rate:
    """A deposit in dollars is worth its own day's rate, wherever it is moved to."""
    fx = got.fx
    if body.deposit_currency == "ILS" or not body.use_fx or fx is None:
        return in_shekels
    return fx.on


def row_of(row: compare.Row, got: Ready, *, days: bool) -> CompareRow:
    done = row.done
    put = done.days[done.deposits > 0.0] if days else done.days[:0]
    return CompareRow(
        key=row.key, month=row.month, switches=row.switches, changed=row.changed,
        days=[EPOCH + dt.timedelta(days=int(d)) for d in put],
        side=side(done, got.cpi, [a.symbol for a in got.plan.assets]),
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
