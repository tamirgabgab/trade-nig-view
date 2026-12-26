"""``/api/planner/map``: the pair's breakeven map (TY9, ADR 0208), at once or as a job."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.planner import filled
from app.api.scenario import (
    APPRECIATION,
    TOLERANCE,
    ScenarioRequest,
    breakeven_value,
    compare_error,
    compare_objective,
    scenario_spec,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.models.planner import ObjectiveKind
from app.models.settings import Planner
from app.planner import breakeven_map
from app.planner.data import MacroMemo
from app.planner.market import PlanError
from app.planner.notes import Assumption, Noted
from app.planner.scenario_data import run

router = APIRouter(tags=["planner"])


class MapCellOut(BaseModel):
    """x minus y at one point of the grid."""

    nominal: float
    real: float
    objective: float | None = Field(description="Null: the map compares the end value")


class TodayOut(BaseModel):
    appreciation: float
    market_return: float


class BreakevenMapOut(Noted):
    appreciations: list[float] = Field(description="The columns: yearly, as fractions")
    market_returns: list[float] = Field(description="The rows: yearly, as fractions")
    cells: list[list[MapCellOut | None]] = Field(description="Null: the plan cannot run there")
    line: list[float | None] = Field(
        description="Per row, the appreciation at which x and y end equal (null: none in "
        "-20% to 50%, or several: ``solutions``)"
    )
    solutions: list[list[float]] = Field(description="Per row, every such appreciation")
    objective: ObjectiveKind = Field(
        description="What the cells' objective and the line compare: the objective, or the end "
        "value when it is not continuous"
    )
    today: TodayOut | None = Field(description="The plan as typed (null: no mix on its span)")


def _map(
    body: ScenarioRequest,
    service: BarService,
    macro: MacroService,
    universe: Universe,
    tick: Tick = no_tick,
) -> BreakevenMapOut:
    memo = MacroMemo(macro)
    try:
        spec, warnings, _ = scenario_spec(body, service, memo, universe)
        if all(o.home is None for o in spec.chosen):
            raise PlanError("The map needs an apartment in the pair: one axis is its appreciation")
        if all(o.account is None for o in spec.options):
            raise PlanError("The map needs an option with an asset mix: one axis is its return")
        chosen = compare_objective(body.objective, warnings)
        value = breakeven_value(chosen)
        found = breakeven_map.breakeven_map(spec, memo, value, APPRECIATION, TOLERANCE, tick)
        point = breakeven_map.today(spec, run(spec, memo))
    except PlanError as exc:
        raise compare_error(exc) from exc
    warnings.append(
        Assumption(
            "Each point grows every apartment's value and every account at constant rates; "
            "today's point is the plan as typed, whose paths are not constant, so its cell is not "
            "the run's difference"
        )
    )
    if len(spec.options) > len(spec.pair):
        warnings.append(Assumption("Every option takes the point's rates, not only the pair"))
    return BreakevenMapOut(
        appreciations=list(breakeven_map.APPRECIATIONS),
        market_returns=list(breakeven_map.MARKET_RETURNS),
        cells=[
            [
                None
                if c is None
                else MapCellOut(nominal=c.nominal, real=c.real, objective=c.objective)
                for c in row
            ]
            for row in found.cells
        ],
        line=found.line,
        solutions=found.solutions,
        objective=chosen.kind.value if value is not None else "end_value",
        today=None if point is None else TodayOut(appreciation=point[0], market_return=point[1]),
        warnings=list(dict.fromkeys(warnings)),
    )


@router.post("/planner/map", response_model=BreakevenMapOut)
def breakeven_map_now(
    body: ScenarioRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> BreakevenMapOut:
    """The pair's difference over the apartment's appreciation and the market's return, and the
    line where they end equal."""
    return _map(filled(body, planner), service, macro, universe)


@router.post("/planner/map/job", response_model=JobOut)
def breakeven_map_job(
    body: ScenarioRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> JobOut:
    """The map in the background (``/planner/jobs``): its own kind, beside Compare's runs."""
    body = filled(body, planner)
    return job_out(
        jobs.start("compare-map", lambda tick: _map(body, service, macro, universe, tick))
    )


@router.get("/planner/map/jobs/{job_id}", response_model=BreakevenMapOut)
def breakeven_map_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> BreakevenMapOut:
    """A background map's result, or its error as ``/planner/map`` would give it."""
    return jobs.result(job_id, BreakevenMapOut)
