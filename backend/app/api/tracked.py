"""``/api/planner/tracked`` - a withdrawal plan against reality (TY10, ADR 0211).

Track saves a Simulate request as it ran (Settings' worlds, seed and inflation filled in) with its
fan, the percentiles of the balance after each month's sale over its worlds, and the share of them
that lasted. The user then puts down the actual balance month by month, typed or read from the
real portfolio's value on the month's date, and the plan is run again from today: the actual
months read back from the balances (``app.planner.tracking``), the plan's own worlds made again
from its seed and joined to them. One account only: no apartment, no plan from the Market tab
(two phases are another request), and no target decided every month (its balances do not tell
the market). The tracked plans are the user's own numbers, in ``app.db`` only: no Claude tool
reads them (``tests/unit/test_broker_safety.py``).
"""

from __future__ import annotations

import datetime as dt
from http import HTTPStatus
from typing import Annotated, Any, Literal, cast

import numpy as np
import numpy.typing as npt
from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import BaseModel, Field

from app.api.deps import (
    get_bar_service,
    get_macro_service,
    get_memory,
    get_planner_settings,
    get_universe,
)
from app.api.planner import InvalidPlanError, filled
from app.api.withdraw import plan_of
from app.api.withdraw_study import WithdrawSimulateRequest, simulated
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.errors import ChartLabError
from app.macro.service import MacroService
from app.models.bars import IntArray
from app.models.layouts import DocumentName
from app.models.settings import Planner
from app.planner import tracking
from app.planner.data import MacroMemo
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.inflation import historical_cpi
from app.planner.market import PlanError, TaxBase
from app.planner.notes import Assumption, Noted
from app.planner.withdraw import Grid, Rule, run_many
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["planner"])

Source = Literal["typed", "portfolio"]
Month = Annotated[int, Path(ge=1, le=1200, description="The plan's month, 1..T")]
#: The bands the chart draws from the saved percentiles.
BANDS = (5, 25, 50, 75, 95)
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No tracked plan with this name (problem+json)"}
}
_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere, or the name is taken (problem+json)"}
}


class TrackedNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "tracked_not_found"


def get_tracked(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.tracked_plans)


Store = Annotated[DocumentStore, Depends(get_tracked)]


class TrackRequest(BaseModel):
    plan: WithdrawSimulateRequest = Field(description="Simulate's request, as Withdraw sends it")


class BalanceIn(BaseModel):
    revision: int = Field(ge=1, description="Revision the client last read")
    balance: float = Field(ge=0, le=1e12, description="After the month's withdrawal, ₪")
    source: Source = "typed"


class TrackedEntry(BaseModel):
    month: int
    day: dt.date
    balance: float
    source: Source
    percentile: float = Field(description="Where it falls on the saved fan's month, 0 to 100")


class TrackedBands(BaseModel):
    """The saved fan's percentiles on each month date, nominal ₪."""

    p5: list[float]
    p25: list[float]
    p50: list[float]
    p75: list[float]
    p95: list[float]


class TrackedSummary(BaseModel):
    name: str
    revision: int
    saved_at: dt.datetime
    start: dt.date
    months: int
    entries: int


class TrackedList(BaseModel):
    plans: list[TrackedSummary] = Field(description="Newest first")


class TrackedPlan(TrackedSummary):
    plan: WithdrawSimulateRequest = Field(description="The request as it ran, filled in")
    survival: float = Field(description="The share of its worlds that lasted, at the save")
    days: list[dt.date] = Field(description="The month dates 0..T")
    bands: TrackedBands
    balances: list[TrackedEntry]


class RuleNow(BaseModel):
    """What the plan's rule says after the last month put down."""

    net: float = Field(description="What it paid that month, ₪")
    due: float = Field(description="What a rule of an amount owed it, ₪ (0 for a share)")
    rate: float | None = Field(description="Guardrails: the yearly rate now (a fraction)")
    rails: list[float] | None = Field(description="Guardrails: the lower and upper rails")
    decides: dt.date | None = Field(description="The next date it decides; null: none")


class FromToday(Noted):
    month: int = Field(description="The last month put down (0: none yet)")
    day: dt.date
    percentile: float | None = Field(description="Its balance on the saved fan; null: none")
    survival_then: float
    survival_now: float = Field(description="The share of the worlds lasting from today")
    months_left: int
    rule: RuleNow | None


def _linked(grid: Grid, base: TaxBase) -> npt.NDArray[np.bool_]:
    """Which assets' cost level follows the CPI in the plan's own worlds, and so the actual CPI.
    Where the CPI is flat in every world (an assumed 0 %) a flat level could be either: the tax
    base says (the real base, or the law's for a shekel asset)."""
    cpi = (grid.cpi / grid.cpi[:, :1])[:, :, None]
    follows = np.isclose(grid.level / grid.level[:, :1], cpi).all(axis=(0, 1))
    return follows & (not np.allclose(cpi, 1.0) or base in (TaxBase.REAL, TaxBase.LAW))


def _lasting(depleted: IntArray) -> float:
    """The share of the worlds with no short month to the end."""
    return np.count_nonzero(depleted == 0) / len(depleted)


def _balances(document: Document) -> dict[str, dict[str, Any]]:
    """The months put down (``"month"``: the balance and its source)."""
    return cast("dict[str, dict[str, Any]]", document["balances"])


def _load(store: DocumentStore, name: str) -> tuple[int, Document, WithdrawSimulateRequest]:
    found = store.get(name)
    if found is None:
        raise TrackedNotFoundError(f"No tracked plan named {name!r}")
    revision, document, _ = found
    return revision, document, WithdrawSimulateRequest.model_validate(document["plan"])


def _summary(name: str, revision: int, document: Document) -> TrackedSummary:
    plan = cast("dict[str, Any]", document["plan"])
    return TrackedSummary(
        name=name,
        revision=revision,
        saved_at=dt.datetime.fromisoformat(str(document["saved_at"])),
        start=dt.date.fromisoformat(str(plan["start"])),
        months=int(plan["months"]),
        entries=len(_balances(document)),
    )


def _tracked(name: str, revision: int, document: Document) -> TrackedPlan:
    summary = _summary(name, revision, document)
    fan = np.asarray(document["fan"], dtype=np.float64)
    balances = _balances(document)
    entries = [
        TrackedEntry(
            month=month,
            day=add_months(summary.start, month),
            balance=float(entry["balance"]),
            source=entry["source"],
            percentile=tracking.percentile(float(entry["balance"]), fan[month]),
        )
        for month, entry in sorted((int(m), e) for m, e in balances.items())
    ]
    return TrackedPlan(
        **summary.model_dump(),
        plan=WithdrawSimulateRequest.model_validate(document["plan"]),
        survival=cast("float", document["survival"]),
        days=[add_months(summary.start, k) for k in range(summary.months + 1)],
        bands=TrackedBands(**{f"p{b}": fan[:, b].tolist() for b in BANDS}),
        balances=entries,
    )


def _trackable(body: WithdrawSimulateRequest) -> None:
    if body.plan is not None:
        raise InvalidPlanError(
            "A plan from the Market tab cannot be tracked: give the account a capital of its own"
        )
    if body.home is not None:
        raise InvalidPlanError("A plan with an apartment cannot be tracked: one account only")
    if body.rule.kind is Rule.TARGET and body.rule.monthly:
        raise InvalidPlanError(
            "A target decided every month cannot be tracked: its balances do not tell what the "
            "market did (decide once a year)"
        )


@router.get("/planner/tracked", response_model=TrackedList)
def list_tracked(store: Store) -> TrackedList:
    """Every tracked plan, the newest saved first (a balance put down does not move it), without
    its fan."""
    plans = [_summary(n, r, d) for n, r, _, d in store.list()]
    return TrackedList(plans=sorted(plans, key=lambda p: p.saved_at, reverse=True))


@router.post(
    "/planner/tracked/{name}",
    response_model=TrackedPlan,
    status_code=HTTPStatus.CREATED,
    responses=_CONFLICT,
)
def track(
    name: DocumentName,
    body: TrackRequest,
    store: Store,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    memory: Annotated[float, Depends(get_memory)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> TrackedPlan:
    """Simulate the plan and save it with its fan; a name taken is a 409."""
    request = filled(body.plan, planner)
    _trackable(request)
    try:
        made = simulated(request, service, MacroMemo(macro), universe, memory)
        plan = plan_of(made.body, made.account, made.weights, made.body.cost_share_pct / 100)
        many = run_many(plan, made.grid, made.home)
    except PlanError as exc:
        raise InvalidPlanError(str(exc)) from exc
    document: Document = {
        "schema_version": 1,
        "saved_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "plan": request.model_dump(mode="json"),
        # Whole shekels keep a 50-year plan's 101 percentiles a month near 400 kB.
        "fan": cast("list[list[float]]", np.round(tracking.fan(many.balance)).tolist()),
        "survival": _lasting(many.depleted),
        "balances": {},
    }
    revision, _ = store.put(name, 0, document)
    return _tracked(name, revision, document)


@router.get("/planner/tracked/{name}", response_model=TrackedPlan, responses=_NOT_FOUND)
def get_tracked_plan(name: DocumentName, store: Store) -> TrackedPlan:
    revision, document, _ = _load(store, name)
    return _tracked(name, revision, document)


@router.delete(
    "/planner/tracked/{name}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_tracked(
    name: DocumentName,
    revision: Annotated[int, Query(ge=1, description="Revision the client last read")],
    store: Store,
) -> None:
    store.delete(name, revision)


@router.put(
    "/planner/tracked/{name}/balances/{month}",
    response_model=TrackedPlan,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def put_balance(name: DocumentName, month: Month, body: BalanceIn, store: Store) -> TrackedPlan:
    """Put down a month's balance (replacing what it had); a stale ``revision`` is a 409."""
    _, document, request = _load(store, name)
    if month > request.months:
        raise InvalidPlanError(f"The plan has {request.months} months")
    balances = {**_balances(document), str(month): {"balance": body.balance, "source": body.source}}
    updated: Document = {**document, "balances": balances}
    revision, _ = store.put(name, body.revision, updated)
    return _tracked(name, revision, updated)


@router.delete(
    "/planner/tracked/{name}/balances/{month}",
    response_model=TrackedPlan,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_balance(
    name: DocumentName,
    month: Month,
    revision: Annotated[int, Query(ge=1, description="Revision the client last read")],
    store: Store,
) -> TrackedPlan:
    _, document, _ = _load(store, name)
    balances = {m: e for m, e in _balances(document).items() if m != str(month)}
    updated: Document = {**document, "balances": balances}
    revision, _ = store.put(name, revision, updated)
    return _tracked(name, revision, updated)


@router.post("/planner/tracked/{name}/today", response_model=FromToday, responses=_NOT_FOUND)
def from_today(
    name: DocumentName,
    store: Store,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    memory: Annotated[float, Depends(get_memory)],
) -> FromToday:
    """The plan again from the last month put down: its percentile on the saved fan, the share
    of its worlds lasting from there, and what its rule says now."""
    _, document, request = _load(store, name)
    memo = MacroMemo(macro)
    balances = {int(m): float(e["balance"]) for m, e in _balances(document).items()}
    days = np.array([day_number(add_months(request.start, k)) for k in range(request.months + 1)])
    try:
        made = simulated(request, service, memo, universe, memory)
        plan = plan_of(made.body, made.account, made.weights, made.body.cost_share_pct / 100)
        published = historical_cpi(memo.get("cpi").data)
        linked = _linked(made.grid, made.account.taxes.base)
        law = made.account.taxes.base is TaxBase.LAW
        actual = tracking.actual(plan, published.at(days), linked, balances, law=law)
        again = tracking.from_today(plan, actual, made.grid)
    except PlanError as exc:
        raise InvalidPlanError(str(exc)) from exc
    m = actual.month
    fan = np.asarray(document["fan"], dtype=np.float64)
    said = tracking.now(plan, actual)
    last = EPOCH + dt.timedelta(days=int(published.days[-1]))
    warnings = [
        *made.warnings,
        Assumption(
            "The plan's rule is assumed kept: what a balance does not explain is put down to the "
            "market, and the rule's memory is rebuilt from the balances month by month"
        ),
        Assumption(
            "Between two balances every asset grew by the same amount each month (the mix kept "
            "its weights), with no dividend reinvested; a month left empty grows evenly"
        ),
        Assumption(
            "The worlds are made again from the plan's seed with today's data: their history and "
            "fitted market may have moved since the save; the saved fan has not"
        ),
    ]
    if m > 0 and add_months(request.start, m) > last:
        warnings.append(f"The CPI is published to {last:%B %Y}: the months after it hold it there")
    if not linked.all() and made.account.taxes.base in (TaxBase.CURRENCY, TaxBase.LAW):
        warnings.append(
            Assumption("A cost linked to the exchange rate assumes the rate unchanged since then")
        )
    return FromToday(
        month=m,
        day=add_months(request.start, m),
        percentile=tracking.percentile(balances[m], fan[m]) if m > 0 else None,
        survival_then=cast("float", document["survival"]),
        survival_now=_lasting(again.depleted),
        months_left=request.months - m,
        rule=None
        if said is None
        else RuleNow(
            net=said.net,
            due=said.due,
            rate=said.rate,
            rails=None if said.rails is None else list(said.rails),
            decides=None if said.decides is None else add_months(request.start, said.decides),
        ),
        warnings=warnings,
    )
