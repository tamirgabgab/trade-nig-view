"""POST /planner/market/goal: what reaches a goal in a Market plan (CR3, ADR 0278)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.planner import (
    InvalidPlanError,
    MarketRequest,
    accumulate,
    boi_rates,
    fees_of,
    filled,
    rule_of,
    run_plan,
    schedule,
    taxes_of,
    with_equity,
)
from app.api.scenario import MARKET_RETURN, SHEKELS, TOLERANCE
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.models.settings import Planner
from app.planner import study
from app.planner.deposit_rules import Ruled, ruled
from app.planner.deposits import EPOCH, Deposit, Recurring, day_number
from app.planner.goal import first_reached, multiples
from app.planner.market import MarketResult, PlanError, TaxTiming, run_market
from app.planner.scenario_data import growing_asset

router = APIRouter(tags=["planner"])


class GoalRequest(MarketRequest):
    goal: float = Field(
        gt=0, description="Net, after the costs and the tax, in shekels of the first deposit's day"
    )


class GoalRange(BaseModel):
    low: float
    high: float
    reached: bool = Field(description="The goal is reached all along it (or is not)")


class GoalSolved(BaseModel):
    solutions: list[float] = Field(description="Where the goal starts or stops being reached")
    ranges: list[GoalRange]


class GoalAmounts(GoalSolved):
    """One kind of the deposits multiplied, the other as typed: the solutions are multiples."""

    typed: list[float] = Field(description="The amounts multiplied (one-off with none: the goal)")
    added: bool = Field(description="No one-off sum is typed: one on the first day")


class GoalResponse(BaseModel):
    nominal: float = Field(description="The goal in shekels of the end")
    net: float = Field(description="The plan as typed, in the goal's shekels")
    recurring: GoalAmounts | None = Field(description="Null: the plan has none")
    one_off: GoalAmounts
    rate: GoalSolved | None = Field(
        description="One constant yearly return of the whole mix, in shekels; null: buy the dip, "
        "which waits for the mix's own falls"
    )
    reached: dt.date | None = Field(
        description="The first day a sale would give the goal, by month dates and then by days"
    )


def _solved(found: list[study.Lead]) -> GoalSolved:
    return GoalSolved(
        solutions=study.crossings(found),
        ranges=[GoalRange(low=r.low, high=r.high, reached=r.leader >= 0) for r in found],
    )


@router.post("/planner/market/goal", response_model=GoalResponse)
def market_goal(
    body: GoalRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> GoalResponse:
    """The deposits, the constant return and the day at which a Market plan reaches a net goal."""
    body = filled(body, planner)
    try:
        return _goal(body, service, macro, universe)
    except PlanError as exc:
        raise InvalidPlanError.at_field(exc) from exc


def _goal(
    body: GoalRequest, service: BarService, macro: MacroService, universe: Universe
) -> GoalResponse:
    whole, _ = with_equity(body, service, macro, universe, [])
    ran = accumulate(whole, service, macro, universe)
    one_off, recurring = schedule(whole)
    # The Equity tab's sales are what they are: only the typed sums are multiplied.
    own, fixed = one_off[: len(body.deposits)], one_off[len(body.deposits) :]
    rule, goal, cpi = rule_of(whole), body.goal, ran.cpi
    mix = [a.data for a in ran.assets]
    start = EPOCH + dt.timedelta(days=ran.first)

    def real(net: float, end: dt.date) -> float:
        return net * float(cpi.at(ran.first) / cpi.at(day_number(end)))

    def net(plan: Ruled, result: MarketResult, end: dt.date) -> float:
        cash = 0.0 if plan.dipped is None else plan.dipped.cash
        return real(result.net_value + cash, end)

    def sold(one: list[Deposit], more: list[Recurring], end: dt.date) -> float:
        if not one and not more:
            return 0.0
        plan = ruled(
            rule, one, more, cpi, end, mix, lambda: boi_rates(cpi, macro), glide_to=body.end
        )
        until = whole.model_copy(update={"end": end})
        return net(plan, run_plan(until, service, ran.assets, plan, plan.deposits, cpi), end)

    def scaled(at: Callable[[float], float], typed: list[float], *, added: bool) -> GoalAmounts:
        found = _solved(multiples(at, goal, SHEKELS / max(typed)))
        return GoalAmounts(**found.model_dump(), typed=typed, added=added)

    def recurring_at(times: float) -> float:
        more = [replace(r, amount=r.amount * times) for r in recurring] if times else []
        return sold(one_off, more, body.end)

    lump = own or [Deposit(start, goal)]

    def one_off_at(times: float) -> float:
        one = [replace(d, amount=d.amount * times) for d in lump] if times else []
        return sold([*one, *fixed], recurring, body.end)

    def rate() -> GoalSolved | None:
        if rule.kind == "dip":
            return None
        plan = ruled(
            replace(rule, glide=None), one_off, recurring, cpi, body.end, [],
            lambda: boi_rates(cpi, macro),
        )  # fmt: skip

        def over(r: float) -> float:
            result = run_market(
                [growing_asset(r, ran.first, ran.last)], plan.deposits, body.end,
                fees=fees_of(whole), taxes=taxes_of(whole), cpi=cpi, averaging=plan.averaging,
            )  # fmt: skip
            return net(plan, result, body.end) - goal

        return _solved(study.leads(over, MARKET_RETURN, tolerance=TOLERANCE))

    # A sale on a month date gives no more than the account before the month's fee; with the tax by
    # year also the year's tax and refunds, which that sale settles otherwise: a quarter more covers
    # them. So a month whose account is short of the goal is not run. Not where the tax may be
    # negative, or a deposit rule keeps money outside the account.
    taxes = taxes_of(whole)
    bounded = not taxes.shield and rule.kind == "as_typed"
    room = 1.25 if taxes.timing is TaxTiming.YEARLY else 1.0
    path = dict(zip(ran.result.path_days, ran.result.path_value, strict=True))

    def reaches(end: dt.date) -> bool:
        account = path.get(day_number(end)) if bounded else None
        if account is not None:
            fees = fees_of(whole)
            before = (account + fees.monthly) / (1.0 - fees.management) ** (1.0 / 12.0)
            if real(before * room, end) < goal - study.EQUAL:
                return False
        try:
            return sold(one_off, recurring, end) >= goal - study.EQUAL
        except PlanError:  # no deposit before it, or no bar since the only one
            return False

    months = [EPOCH + dt.timedelta(days=d) for d in ran.result.path_days]
    return GoalResponse(
        nominal=goal / real(1.0, body.end),
        net=net(ran.ruled, ran.result, body.end),
        recurring=scaled(recurring_at, [r.amount for r in recurring], added=False)
        if recurring
        else None,
        one_off=scaled(one_off_at, [d.amount for d in lump], added=not own),
        rate=rate(),
        reached=first_reached(reaches, start, months, body.end),
    )
