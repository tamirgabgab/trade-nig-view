"""``/api/planner/withdraw/model-risk`` - model risk (TY11, ADR 0212): one withdrawal plan run on
several world methods side by side, so the answer's dependence on the assumption is seen.

Each method's row is exactly the plan's Run history (``windows``) or Simulate with that method
(``withdraw_study.study_report`` / ``simulate_report``, the plan's worlds and seed): its
P(success), the objective's 10th, 50th and 90th percentiles (or the share that met the goal) and
the median left in real terms. A method the plan cannot run on gets its row with the reason. The
Spread row is the largest less the smallest over the rows that ran.
"""

from __future__ import annotations

from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import (
    get_bar_service,
    get_macro_service,
    get_memory,
    get_planner_settings,
    get_universe,
)
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.planner import filled
from app.api.planner_worlds import HISTORY, WorldMethod
from app.api.withdraw_study import (
    WithdrawManyResponse,
    WithdrawSimulateRequest,
    simulate_report,
    study_report,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.models.planner import ObjectiveKind
from app.models.settings import Planner
from app.planner.data import MacroMemo
from app.planner.market import PlanError
from app.planner.notes import Assumption, Noted

router = APIRouter(tags=["planner"])

RiskMethod = Literal["windows"] | WorldMethod
#: The table's methods, in its order (the user's answer before TY11: all seven by default).
METHODS: tuple[RiskMethod, ...] = (
    "windows",
    "bootstrap",
    "stationary",
    "iid",
    "monte_carlo",
    "families",
    "regimes",
)
#: Above it, in P(success)'s spread, the answer depends on the assumption.
DEPENDS = 0.10


class ModelRiskRequest(WithdrawSimulateRequest):
    methods: list[RiskMethod] = Field(
        default_factory=lambda: list(METHODS),
        min_length=1,
        description="The methods in the table (windows: every start of history)",
    )


class ModelRiskRow(BaseModel):
    method: RiskMethod
    planned: bool = Field(description="The method the plan itself runs with")
    count: int = Field(description="The realizations (0: it could not run)")
    lasts: float | None = Field(description="P(success): the share that lasts, as entered")
    p10: float | None = Field(description="The objective's 10th percentile (null for a goal)")
    p50: float | None
    p90: float | None
    met: float | None = Field(description="P(goal): the share that met the goal; else null")
    left_real: float | None = Field(description="The median left at the end, first-day shekels")
    note: str | None = Field(description="What it ran on, when it differs from the form")
    error: str | None = Field(description="Why it could not run (null: it ran)")


class SpreadOut(BaseModel):
    """The largest less the smallest over the rows that ran (null: fewer than two ran)."""

    lasts: float | None
    p50: float | None
    met: float | None
    left_real: float | None


class ModelRiskResponse(Noted):
    objective: ObjectiveKind
    rows: list[ModelRiskRow]
    spread: SpreadOut
    depends: bool = Field(description="P(success) spreads by more than 10 percentage points")
    sentence: str = Field(description="What the screen says under the table, verbatim")


def _body(
    body: ModelRiskRequest, method: RiskMethod
) -> tuple[WithdrawSimulateRequest, str | None, bool]:
    """The plan as it runs on ``method``, what the row says it ran on, and whether the row is in
    the spread."""
    update: dict[str, object] = {"solve_capital": False}
    notes: list[str] = []
    rescaled = body.rescale_mean_pct is not None or body.rescale_vol_pct is not None
    counted = True
    if method == "windows":
        # Every start of history plays neither: its gap to the rest would be theirs, not the method's.
        if body.stress is not None or rescaled:
            notes.append("Plays no crisis first and no rescale: left out of the spread")
            counted = False
    else:
        update["method"] = method
        if rescaled and method not in HISTORY:
            update |= {"rescale_mean_pct": None, "rescale_vol_pct": None}
            notes.append("Not rescaled: the rescale moves history's months, which it does not draw")
    if method == "families" and body.family.distribution == "normal":
        # A normal family is the lognormal again: the table shows a fat tail instead.
        update["family"] = body.family.model_copy(update={"distribution": "student_t"})
        notes.append(
            f"Student-t with {body.family.df:g} degrees of freedom: the form's family is normal"
        )
    plan = WithdrawSimulateRequest.model_validate(
        body.model_copy(update=update).model_dump(exclude={"methods"})
    )
    return plan, "; ".join(notes) or None, counted


def _row(
    method: RiskMethod, planned: bool, out: WithdrawManyResponse, note: str | None
) -> ModelRiskRow:
    scores = np.array([r.objective for r in out.realizations])
    goal = out.objective == "goal"
    p10, p50, p90 = (None, None, None) if goal else np.percentile(scores, (10, 50, 90)).tolist()
    return ModelRiskRow(
        method=method,
        planned=planned,
        count=out.count,
        lasts=out.bounds[1].lasts,
        p10=p10,
        p50=p50,
        p90=p90,
        met=float(np.mean(scores >= 1)) if goal else None,
        left_real=float(np.median([r.left_real for r in out.realizations])),
        note=note,
        error=None,
    )


def spread_of(values: list[float | None]) -> float | None:
    ran = [v for v in values if v is not None]
    return max(ran) - min(ran) if len(ran) > 1 else None


def run_risk(
    body: ModelRiskRequest,
    service: BarService,
    macro: MacroService,
    universe: Universe,
    memory: float,
    tick: Tick = no_tick,
) -> ModelRiskResponse:
    """Each method's row, one after another (``tick``: the share of the methods done)."""
    memo = MacroMemo(macro)
    methods = list(dict.fromkeys(body.methods))
    rows: list[ModelRiskRow] = []
    counted: list[ModelRiskRow] = []
    objective: ObjectiveKind = body.objective.objective().kind.value
    for done, method in enumerate(methods):
        tick(done / len(methods))
        plan, note, in_spread = _body(body, method)
        try:
            out = (
                study_report(plan, service, memo, universe)
                if method == "windows"
                else simulate_report(plan, service, memo, universe, memory)
            )
        except PlanError as exc:
            rows.append(
                ModelRiskRow(
                    method=method,
                    planned=method == body.method,
                    count=0,
                    lasts=None,
                    p10=None,
                    p50=None,
                    p90=None,
                    met=None,
                    left_real=None,
                    note=note,
                    error=str(exc),
                )
            )
            continue
        rows.append(_row(method, method == body.method, out, note))
        if in_spread:
            counted.append(rows[-1])
    tick(1.0)
    spread = SpreadOut(
        lasts=spread_of([r.lasts for r in counted]),
        p50=spread_of([r.p50 for r in counted]),
        met=spread_of([r.met for r in counted]),
        left_real=spread_of([r.left_real for r in counted]),
    )
    depends = spread.lasts is not None and spread.lasts > DEPENDS
    if len(counted) < 2:  # noqa: PLR2004 - a spread needs two rows
        sentence = "Fewer than two methods ran in the spread: there is none to read."
    elif depends:
        sentence = (
            "The answer depends on the assumption: P(success) moves by more than 10 percentage "
            "points from one method to another. Read the plan's own row beside the others."
        )
    else:
        sentence = (
            "The methods agree within 10 percentage points of P(success): the answer does not "
            "hang on one way of drawing the worlds."
        )
    return ModelRiskResponse(
        objective=objective,
        rows=rows,
        spread=spread,
        depends=depends,
        sentence=sentence,
        warnings=[],
        assumptions=[
            Assumption(
                "Each row is the plan's own run on that method, with the plan's worlds and seed: "
                "history starts are every start the data allows, not simulated worlds"
            ),
            Assumption(
                "Two regimes and K2's family use the form's TY6 fields; the methods do not "
                "exhaust the models a market could follow"
            ),
        ],
    )


@router.post("/planner/withdraw/model-risk", response_model=ModelRiskResponse)
def withdraw_model_risk(
    body: ModelRiskRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    memory: Annotated[float, Depends(get_memory)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> ModelRiskResponse:
    """The plan on each method, at once."""
    return run_risk(filled(body, planner), service, macro, universe, memory)


@router.post("/planner/withdraw/model-risk/job", response_model=JobOut)
def withdraw_model_risk_job(
    body: ModelRiskRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    memory: Annotated[float, Depends(get_memory)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> JobOut:
    """The plan on each method in the background (``/planner/jobs``): its progress by method."""
    body = filled(body, planner)
    return job_out(
        jobs.start(
            "withdraw-model-risk",
            lambda tick: run_risk(body, service, macro, universe, memory, tick),
        )
    )


@router.get("/planner/withdraw/model-risk/jobs/{job_id}", response_model=ModelRiskResponse)
def withdraw_model_risk_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> ModelRiskResponse:
    """A background run's result, or its error as ``/planner/withdraw/model-risk`` would give."""
    return jobs.result(job_id, ModelRiskResponse)
