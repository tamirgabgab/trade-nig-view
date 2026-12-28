"""``/api/planner/hindsight/fund`` - a hindsight plan with its money in a study fund first (MX9, ADR
0288, ``app.hindsight.fund``): up to the fund's yearly ceiling, with nothing taxed inside, and the
rest in the account; beside the same deposits in the account alone. In the background as a job."""

from __future__ import annotations

import datetime as dt
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.hindsight import (
    ActionOut,
    HindsightRequest,
    HindsightSide,
    actions_of,
    ready,
    refusals,
    side,
)
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.planner import VehicleIn, VehiclesIn, ceiling_index, filled, vehicle_of
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.hindsight.fund import funded
from app.hindsight.line import drawn
from app.hindsight.replay import replay
from app.hindsight.search import search
from app.macro.service import MacroService
from app.models.settings import Planner
from app.planner.data import Macro
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.vehicles import LOCK_YEARS, Kind, ceilings

router = APIRouter(tags=["planner"])


class FundRequest(HindsightRequest):
    fund: VehicleIn = VehiclesIn().study_fund


class FundLine(BaseModel):
    dates: list[dt.date]
    account: list[float] = Field(description="Net, with all of it in the account")
    both: list[float] = Field(description="Net, with the fund first")


class FundResponse(BaseModel):
    account: HindsightSide = Field(description="All of the money in the account: the plan itself")
    both: HindsightSide = Field(description="The fund and the account beside it, together")
    fund: HindsightSide
    rest: HindsightSide | None = Field(description="Above the ceilings; null: nothing is")
    exempt_from: dt.date = Field(description="Six years after the fund's first deposit")
    locked: bool = Field(description="The plan ends before that day")
    line: FundLine
    actions: list[ActionOut] = Field(description="In the fund")


def run_fund(
    body: FundRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> FundResponse:
    with refusals():
        got = ready(body, service, macro, universe, lambda done: tick(0.1 * done))
        plan, cpi, names = got.plan, got.cpi, [a.symbol for a in got.plan.assets]
        first, end = day_number(got.first), day_number(plan.end)
        index = ceiling_index(body.inflation, cpi, first, end, macro)
        vehicle = vehicle_of(Kind.STUDY_FUND, body.fund)
        room = ceilings(vehicle, index, sorted({d.day.year for d in plan.deposits}))
        best = search(plan, cpi, lambda done: tick(0.1 + 0.3 * done))
        own = replay(plan, best.orders, cpi, targets=best.targets)
        there = funded(plan, cpi, vehicle, room, lambda done: tick(0.4 + 0.6 * done))
    both = there.both
    at = np.union1d(drawn(own, ()), drawn(both, ()))
    exempt = add_months(min(d.day for d in there.plan.deposits), 12 * LOCK_YEARS)
    return FundResponse(
        account=side(own, cpi, names),
        both=side(both, cpi, names),
        fund=side(there.fund, cpi, names),
        rest=None if there.rest is None else side(there.rest, cpi, names),
        exempt_from=exempt,
        locked=exempt > plan.end,
        line=FundLine(
            dates=[EPOCH + dt.timedelta(days=int(d)) for d in own.days[at]],
            account=own.net[at].tolist(),
            both=both.net[at].tolist(),
        ),
        actions=actions_of(there.fund, there.plan, there.route),
    )


@router.post("/planner/hindsight/fund", response_model=FundResponse)
def hindsight_fund(
    body: FundRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> FundResponse:
    """A hindsight plan with a study fund, beside the account alone."""
    return run_fund(filled(body, planner), service, macro, universe, no_tick)


@router.post("/planner/hindsight/fund/job", response_model=JobOut)
def hindsight_fund_job(
    body: FundRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The same in the background (``/planner/jobs``)."""
    asked = filled(body, planner)
    return job_out(
        jobs.start("hindsight-fund", lambda tick: run_fund(asked, service, macro, universe, tick))
    )


@router.get("/planner/hindsight/fund/jobs/{job_id}", response_model=FundResponse)
def hindsight_fund_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> FundResponse:
    """A background answer, or its error as the endpoint would give it."""
    return jobs.result(job_id, FundResponse)
