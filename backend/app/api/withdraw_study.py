"""``/api/planner/withdraw/study`` and ``/simulate``: one withdrawal plan over many realizations
(Phase J, J2, ``docs/WITHDRAWAL_PLAN.md``).

* **study**: the plan shifted by whole months, every start the data allows (the Market tab's
  mix over history).
* **simulate**: the plan on simulated worlds (``app.planner.paths``): a block bootstrap of the
  mix's history, or a modelled market.

Both answer with the same report: a row per realization (what is left, what was taken, when the
money ended), the plan at the two tax bounds, the share still paying by year, the income by year
as percentiles, for a fixed rule the sustainable amount, and for a target rule the targets that
last and the injections.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, replace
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
from app.api.planner import (
    InvalidPlanError,
    Used,
    WorldsIn,
    filled,
    inflation_spec,
    official_rate_note,
    used,
)
from app.api.planner_worlds import (
    HISTORY,
    CrisisOut,
    MethodsIn,
    WorldMethod,
    crisis_options,
    methods_spec,
)
from app.api.scenario import EARLIEST_START, month_shifts
from app.api.withdraw import (
    MONTH_DAYS,
    NO_CURRENCY_BASE,
    Account,
    AccountIn,
    WithdrawRequest,
    account_of,
    apartment,
    check,
    handed_over,
    home_cost,
    plan_of,
    since_purchase,
    tax_assumptions,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.display import fmt
from app.macro.service import MacroService
from app.models.bars import FloatArray, IntArray
from app.models.planner import STUDY_WORLDS_MAX, WORLDS_MIN, ObjectiveKind
from app.models.settings import Planner
from app.planner import risk
from app.planner.data import Macro, MacroMemo, cpi_path
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.home_data import dwelling_index
from app.planner.inflation import historical_cpi
from app.planner.market import PlanError, TaxBase
from app.planner.notes import Assumption, Noted
from app.planner.objective import monthly
from app.planner.paths import Panel, WorldSpec, make_world
from app.planner.scenario_data import asset_key, asset_series, estimate_mix, panel_of
from app.planner.study import effective_samples
from app.planner.withdraw import Grid, Home, Many, Rule, run_many, sample
from app.planner.withdraw_study import (
    capital_for,
    capital_matters,
    checkpoints,
    horizon,
    income_fan,
    left,
    stack,
    stack_homes,
    start_worth,
    survival,
    sustainable,
    targets,
)

router = APIRouter(tags=["planner"])

#: The dwelling index an apartment's value follows.
DWELLING = "dwelling"


class ManyRequest(WithdrawRequest):
    sustain_pct: float = Field(
        default=95.0, ge=50, le=100, description="The share of realizations an amount must last in"
    )
    solve_capital: bool = Field(
        default=False,
        description="Look for the smallest capital that lasts in that share (TY3; not from a "
        "Market plan)",
    )


class WithdrawSimulateRequest(ManyRequest, WorldsIn, MethodsIn):
    runs: int | None = Field(
        default=None,
        ge=WORLDS_MIN,
        le=STUDY_WORLDS_MAX,
        description="Simulated worlds; null: Settings'",
    )


class Drawn(BaseModel):
    """Drawn months, not history (M6): of the realizations at a point or a year, or of a
    realization's withdrawal months."""

    drawn_share: float = Field(default=0.0, description="The share that is drawn")
    source: Literal["history", "drawn"] = Field(
        default="history", description="Drawn when any of it is"
    )


class RealizationOut(Drawn):
    start: dt.date | None = Field(description="A window's first day (null for a world)")
    left: float = Field(description="The balance at the end; with an apartment, the liquidation")
    left_real: float = Field(description="In shekels of the first day")
    taken_real: float
    tax: float
    depleted_month: int | None
    lowest_net_real: float
    drawdown: float = Field(description="The deepest fall of the real net worth from its peak")
    home_sold_month: int | None
    objective: float = Field(description="Its value under the objective, real (TY0)")
    injected_real: float = Field(default=0.0, description="Its injections, first-day shekels")
    first_drawn: dt.date | None = Field(
        default=None, description="Its first month drawn, not history (M6; null: all history)"
    )
    switch_value: float | None = Field(
        default=None, description="Two phases: the account's value on the switch day"
    )


class BoundOut(BaseModel):
    """The realizations at one cost share: the share that lasts, and medians."""

    cost_share: float
    lasts: float
    left_real: float
    taken_real: float
    lowest_net_real: float


class CurvePoint(Drawn):
    month: int
    share: float = Field(description="Still paying, at the cost share entered")
    floor: float
    ceiling: float


class FanYear(Drawn):
    year: int
    p5: float
    p25: float
    p50: float
    p75: float
    p95: float


class SustainableOut(BaseModel):
    amount: float = Field(description="The largest monthly amount that lasts in the target share")
    target_pct: float


class TargetsOut(BaseModel):
    """A target rule's targets that last in the share asked (TY1)."""

    smallest: float | None = Field(
        description="Below it the account empties too often (null: no target lasts)"
    )
    largest: float | None = Field(
        description="Above it the injections asked pass the cap too often (null: none: every "
        "larger target lasts)"
    )
    target_pct: float


class CapitalOut(BaseModel):
    """The smallest starting capital that lasts in the share asked (TY3)."""

    amount: float | None = Field(description="Null: none up to a trillion")
    target_pct: float


class InjectionsOut(BaseModel):
    """A target rule's injections over the realizations (TY1), in shekels of the first day."""

    share: float = Field(description="The realizations that inject at least once")
    median: float = Field(description="The median total")
    p95: float = Field(description="The 95th percentile of the total")
    largest: float = Field(description="The largest month's injection in any realization")
    months: float = Field(description="The median number of months injecting")


class EvidenceOut(BaseModel):
    independent: float | None = Field(
        description="About how many separate terms the windows, or the resampled history, hold"
    )
    history_months: int | None = Field(description="The history a bootstrap was cut from")
    term_months: int | None = Field(
        default=None, description="The term counted (null: the withdrawal months)"
    )


class MarketOut(BaseModel):
    mean_pct: float
    sd_pct: float
    estimated: bool = Field(description="From the mix's history, not typed")


class DrawnOut(BaseModel):
    """The months past the data (M6): history until ``splice``, drawn after it."""

    splice: dt.date = Field(description="The last month start every series covers")
    first: dt.date | None = Field(
        description="The plan's first drawn month (null in a study: each start has its own)"
    )
    months_history: int = Field(description="Of the entered plan, from its first day to its end")
    months_drawn: int
    method: Literal["bootstrap", "estimated", "typed"]
    history_from: dt.date | None = Field(description="The history drawn from (null: typed)")
    history_to: dt.date | None
    effective: float | None = Field(description="History months over the plan's months")
    starts_past: int = Field(description="The realizations with a drawn month")
    history_lasts: float | None = Field(
        description="A study: the share lasting over the starts of history alone (null: none)"
    )
    history_count: int
    note: str = Field(description="What the screen says, verbatim")


class VehicleManyOut(BaseModel):
    """One alternative over the realizations (M6): medians, and the share that lasts."""

    kind: Literal["account", "study_fund", "provident_fund"]
    lasts: float
    left_real: float
    taken_real: float
    switch_value: float = Field(description="On the switch day")
    switch_net: float = Field(description="What selling all of it on the switch day would leave")
    sustainable: float | None = Field(description="A fixed rule, when asked for")
    targets: TargetsOut | None = Field(default=None, description="A target rule, when asked for")


class WithdrawManyResponse(Noted):
    method: Literal["windows"] | WorldMethod
    used: Used | None = Field(
        default=None, description="The worlds, seed, block and inflation it ran with (DEF8)"
    )
    months: int
    count: int
    start_worth: float = Field(description="What there was on the first day, as `left` counts it")
    objective: ObjectiveKind = Field(description="The objective each realization is scored by")
    realizations: list[RealizationOut]
    bounds: list[BoundOut] = Field(description="At a cost share of 0, as entered, and of 1")
    survival: list[CurvePoint]
    income: list[FanYear] = Field(description="Each year's mean monthly income, first-day shekels")
    sustainable: SustainableOut | None = Field(description="A fixed rule only")
    targets: TargetsOut | None = Field(default=None, description="A target rule only")
    injections: InjectionsOut | None = Field(default=None, description="A target rule only")
    horizon: int = Field(
        default=0, description="The longest term, in months, the target share pays through (TY3)"
    )
    capital: CapitalOut | None = Field(default=None, description="When asked for (TY3)")
    evidence: EvidenceOut
    market: MarketOut | None = Field(description="The modelled market (null when resampled)")
    before: str | None = Field(default=None, description="Why no window starts earlier")
    after: str | None = None
    switch: dt.date | None = Field(default=None, description="Two phases: the entered switch")
    vehicles: list[VehicleManyOut] = Field(default_factory=list[VehicleManyOut])
    drawn: DrawnOut | None = None
    seconds: float | None = Field(default=None, description="Two phases: the run's time")


def _date(day: int) -> dt.date:
    return EPOCH + dt.timedelta(days=int(day))


def _report(
    body: ManyRequest,
    account: Account,
    weights: list[float],
    grid: Grid,
    home: Home | None,
    *,
    method: Literal["windows"] | WorldMethod,
    starts: list[dt.date] | None,
    evidence: EvidenceOut,
    market: MarketOut | None,
    warnings: list[str],
    before: str | None = None,
    after: str | None = None,
) -> WithdrawManyResponse:
    """Run the batch at the three cost shares and say what the realizations show."""
    shares = (0.0, body.cost_share_pct / 100, 1.0)
    plans = [plan_of(body, account, weights, share) for share in shares]
    floor, entered, ceiling = (run_many(plan, grid, home) for plan in plans)
    count = len(grid.cpi)
    solve = body.solve_capital and capital_matters(plans[1])
    if body.solve_capital and not solve:
        warnings = [
            *warnings,
            "The capital needed is not looked for: under this rule, with no dated need, the "
            "amounts scale with the capital, so one lasts as well as another",
        ]
    return described(
        body,
        entered,
        grid.cpi / grid.cpi[:, :1],
        home,
        method=method,
        starts=starts,
        start_worth=float(
            start_worth(plans[1], home, count, law=account.taxes.base is TaxBase.LAW)[0]
        ),
        bounds=list(zip(shares, (floor, entered, ceiling), strict=True)),
        amount=sustainable(plans[1], grid, home, body.sustain_pct / 100)
        if body.rule.kind is Rule.FIXED
        else None,
        window=targets(plans[1], lambda tried: run_many(tried, grid, home), body.sustain_pct / 100)
        if body.rule.kind is Rule.TARGET
        else None,
        capital=CapitalOut(
            amount=capital_for(
                plans[1], lambda tried: run_many(tried, grid, home), body.sustain_pct / 100
            ),
            target_pct=body.sustain_pct,
        )
        if solve
        else None,
        evidence=evidence,
        market=market,
        warnings=warnings,
        before=before,
        after=after,
    )


def described(
    body: ManyRequest,
    entered: Many,
    prices: FloatArray,
    home: Home | None,
    *,
    method: Literal["windows"] | WorldMethod,
    starts: list[dt.date] | None,
    start_worth: float,
    bounds: list[tuple[float, Many]],
    goal: FloatArray | None = None,
    amount: float | None,
    window: tuple[float | None, float | None] | None = None,
    capital: CapitalOut | None = None,
    evidence: EvidenceOut,
    market: MarketOut | None,
    warnings: list[str],
    before: str | None = None,
    after: str | None = None,
) -> WithdrawManyResponse:
    """What the realizations of a run show (``bounds``: the runs at a cost share of 0, as
    entered and of 1; none when the tax is known lot by lot; ``goal``: each realization's start
    when they differ, else ``start_worth``)."""
    count = len(prices)

    def real(many: Many) -> FloatArray:
        return many.net[:, 1:] / prices[:, 1:]

    def bound(share: float, many: Many) -> BoundOut:
        return BoundOut(
            cost_share=share,
            lasts=float(np.count_nonzero(many.depleted == 0) / count),
            left_real=float(np.median(left(many, home) / prices[:, -1])),
            taken_real=float(np.median(real(many).sum(axis=1))),
            lowest_net_real=float(np.median(real(many).min(axis=1))),
        )

    runs = [many for _, many in bounds] or [entered] * 3
    curves = [survival(many.depleted, body.months) for many in runs]
    what_is_left = left(entered, home)
    income = real(entered)
    worth: FloatArray = (entered.balance + entered.home) / prices
    depleted: IntArray = entered.depleted
    chosen = body.objective.objective()
    start = start_worth if goal is None else goal
    scores = monthly(chosen, worth, what_is_left / prices[:, -1], income, start)
    injected = entered.injected / prices
    total = injected.sum(axis=1)
    return WithdrawManyResponse(
        method=method,
        months=body.months,
        count=count,
        start_worth=start_worth,
        objective=chosen.kind.value,
        realizations=[
            RealizationOut(
                start=None if starts is None else starts[i],
                left=float(what_is_left[i]),
                left_real=float(what_is_left[i] / prices[i, -1]),
                taken_real=float(income[i].sum()),
                tax=float(entered.tax[i].sum()),
                depleted_month=int(depleted[i]) or None,
                lowest_net_real=float(income[i].min()),
                drawdown=risk.max_drawdown(worth[i]),
                home_sold_month=int(entered.home_sold[i]) or None,
                objective=float(scores[i]),
                injected_real=float(total[i]),
            )
            for i in range(count)
        ],
        bounds=[bound(share, many) for share, many in bounds],
        survival=[
            CurvePoint(
                month=month,
                share=float(curves[1][k]),
                floor=float(curves[0][k]),
                ceiling=float(curves[2][k]),
            )
            for k, month in enumerate(checkpoints(body.months))
        ],
        income=[
            FanYear(year=year + 1, p5=row[0], p25=row[1], p50=row[2], p75=row[3], p95=row[4])
            for year, row in enumerate(income_fan(entered.net, prices).tolist())
        ],
        sustainable=None
        if amount is None
        else SustainableOut(amount=amount, target_pct=body.sustain_pct),
        targets=None if window is None else targets_out(window, body.sustain_pct),
        injections=None
        if body.rule.kind is not Rule.TARGET
        else InjectionsOut(
            share=float(np.count_nonzero(total > 0) / count),
            median=float(np.median(total)),
            p95=float(np.percentile(total, 95)),
            largest=float(injected.max()),
            months=float(np.median(np.count_nonzero(injected > 0, axis=1))),
        ),
        horizon=horizon(depleted, body.months, body.sustain_pct / 100),
        capital=capital,
        evidence=evidence,
        market=market,
        before=before,
        after=after,
        warnings=list(dict.fromkeys(warnings)),
    )


def targets_out(window: tuple[float | None, float | None], share_pct: float) -> TargetsOut:
    return TargetsOut(smallest=window[0], largest=window[1], target_pct=share_pct)


def _pooled[R: ManyRequest](
    body: R, service: BarService, macro: Macro, universe: Universe
) -> tuple[R, list[str], int | None]:
    """A request from a Market plan as one capital at the plan's overall cost share: the
    realizations do not carry lots. Also the plan's first day (None: no plan), where a rate and
    inflation scenario starts, as in the single run."""
    if body.plan is None:
        return body, [], None
    if body.solve_capital:
        raise PlanError(
            "The capital is what the Market plan accumulated: there is none to look for"
        )
    held = handed_over(body, body.plan, service, macro, universe)
    value = held.value
    plan = body.plan
    market = AccountIn(
        assets=plan.assets,
        use_fx=plan.use_fx,
        fx_source=plan.fx_source,
        fees=plan.fees,
        taxes=plan.taxes,
    )
    share = min(max(held.cost_share, 0.0), 1.0)
    changed = {"plan": None, "capital": value, "cost_share_pct": 100 * share, "bought": None}
    notes: list[str] = [
        Assumption(
            "Every start and world uses what the plan accumulated "
            f"({fmt(value, 'money', currency='₪')}) as one capital at its overall cost share "
            f"({fmt(share, 'fraction')}), not lot by lot"
        )
    ]
    if held.account.taxes.base is TaxBase.LAW:
        notes.append(
            Assumption(
                "By the law that one cost is what was counted against the gain on the first day, "
                "and the law's caps are on the whole of it from then on"
            )
        )
    if held.carried > 0:
        notes.append(
            f"The plan carries a loss of {fmt(held.carried, 'money', currency='₪')} from its "
            "years of tax: one pooled "
            "capital does not carry it into the starts and the worlds"
        )
    if share != held.cost_share:
        notes.append(
            f"The plan's cost is {fmt(held.cost_share, 'fraction')} of its value: one pooled "
            "capital "
            "cannot carry a loss, so the starts and the worlds tax every gain from the first day"
        )
    return body.model_copy(update={**changed, "market": market}), notes, held.ran.first


def study_report(
    body: ManyRequest, service: BarService, macro: Macro, universe: Universe
) -> WithdrawManyResponse:
    check(body)
    # Each window starts the scenario again on its own first day (ADR 0093).
    body, pooled, _ = _pooled(body, service, macro, universe)
    if body.returns.mode != "mix":
        raise PlanError(
            "Windows of history need the Market tab's mix: on an assumed return every window is "
            "the same"
        )
    account = account_of(body, service, macro, universe, mix=True)
    account = since_purchase(body, account, macro, body.start)
    mix = account.mix or []
    spec = inflation_spec(body.inflation)
    cost, notes = (None, []) if body.home is None else home_cost(body.start, body.home, macro)
    warnings = [*pooled, *account.warnings, *notes, *tax_assumptions(account, capital=not pooled)]
    # A start a month, from the earliest a series could have to today.
    shifts = month_shifts(body.start, EARLIEST_START, dt.datetime.now(dt.UTC).date(), 1)

    def window(shift: int) -> tuple[Grid, Home | None]:
        start = add_months(body.start, shift)
        last = day_number(add_months(start, body.months))
        loan = body.home.loan_months if body.home is not None and body.home.loan > 0 else 0
        horizon = day_number(add_months(start, max(body.months, loan)))
        cpi = cpi_path(spec, day_number(start), horizon, macro, cover=last)
        if (
            spec.scenario is None
            and spec.mode == "historical"
            and last > int(cpi.days[-1]) + MONTH_DAYS
        ):
            raise PlanError(f"The CPI is published until {_date(cpi.days[-1])}: end by then")
        grid = sample(mix, start, body.months, account.taxes, cpi)
        if body.home is None:
            return grid, None
        # The linear rule is off, as in H3a's windows, so the purchase day plays no part.
        home, found = apartment(
            body.home, start, body.months, cpi, macro, cost, None, strict=True, linear=False
        )
        warnings.extend(found)
        return grid, home

    ran: list[tuple[int, Grid, Home | None]] = []
    reasons: dict[int, str] = {}
    for shift in shifts:
        try:
            ran.append((shift, *window(shift)))
        except PlanError as exc:
            reasons[shift] = str(exc)
    if not ran:
        # The reason of the start nearest the one entered says the most.
        nearest = min(reasons, key=abs, default=None)
        why = "the range holds no month" if nearest is None else reasons[nearest]
        raise PlanError(f"No start in history fits the plan: {why}")
    if spec.mode != "historical":
        warnings.append(
            Assumption(
                "The CPI is assumed: every window has the same inflation, not the one its years had"
            )
        )
    if body.home is not None and body.home.growth == "assumed":
        warnings.append(
            Assumption(
                "The apartment's value is assumed: it is the same in every window, so the windows "
                "differ only by the market"
            )
        )
    if cost is not None:
        warnings.append(
            Assumption(
                "The betterment tax's linear rule is off in the windows: it depends on the "
                "calendar date 2014-01-01, and would tax them unevenly"
            )
        )
    # The earliest window may run before the market's shekel rate, where the entered start did not.
    earliest = day_number(add_months(body.start, ran[0][0]))
    warnings.extend(official_rate_note(account.fx, earliest))
    homes = [home for _, _, home in ran if home is not None]
    span = ran[-1][0] - ran[0][0]
    return _report(
        body,
        account,
        [a.weight for a in mix],
        stack([grid for _, grid, _ in ran]),
        stack_homes(homes) if homes else None,
        method="windows",
        starts=[add_months(body.start, shift) for shift, _, _ in ran],
        evidence=EvidenceOut(independent=effective_samples(span, body.months), history_months=None),
        market=None,
        warnings=warnings,
        before=reasons.get(ran[0][0] - 1),
        after=reasons.get(ran[-1][0] + 1),
    )


def model_of(body: WithdrawSimulateRequest, account: Account) -> MarketOut | None:
    """The modelled market of a request: a lognormal, or K2's family as one market (None: the
    mix's history is resampled, two regimes, or K2's family on each asset)."""
    assumed = account.mix is None
    if body.method == "regimes" or not body.one_market(assumed=assumed):
        return None
    mean, sd = body.market_mean_pct, body.market_sd_pct
    if assumed:
        if sd is None:
            raise PlanError("A modelled market on an assumed return needs its volatility")
        return MarketOut(
            mean_pct=body.returns.yearly_pct if mean is None else mean, sd_pct=sd, estimated=False
        )
    if mean is not None and sd is not None:
        return MarketOut(mean_pct=mean, sd_pct=sd, estimated=False)
    if body.method == "families":
        raise PlanError("Give both the market's mean and its volatility, or neither")
    found_mean, found_sd = estimate_mix(account.mix or [])
    return MarketOut(
        mean_pct=100 * found_mean if mean is None else mean,
        sd_pct=100 * found_sd if sd is None else sd,
        estimated=True,
    )


def _worlds(
    body: WithdrawSimulateRequest, account: Account, macro: Macro, anchor: int | None
) -> tuple[MarketOut | None, WorldSpec, list[str]]:
    """The modelled market (a lognormal, or K2's family as one market), what the worlds are made
    of, and what TY6's choices assume."""
    mix = account.mix or []
    if account.mix is None and body.method in HISTORY:
        raise PlanError(
            "A bootstrap cuts its worlds from the mix's history: on an assumed return there is "
            "none (use the modelled market)"
        )
    if account.mix is None and body.method == "regimes":
        raise PlanError(
            "Two regimes type their own means: an assumed return would not be used (use the "
            "modelled market or K2's family, which take it as their mean)"
        )
    _, seed, block = body.worlds()
    model = model_of(body, account)
    one = body.one_market(assumed=account.mix is None)
    spec = inflation_spec(body.inflation)
    indexed_home = body.home is not None and body.home.growth == "index"
    series: dict[str, tuple[IntArray, FloatArray]] = {}
    if body.method in HISTORY:
        for asset in mix:
            series.update(asset_series(asset))
    # A rate and inflation scenario is one path in every world: the CPI is not resampled then.
    path = None
    if spec.scenario is not None:
        loan = body.home.loan_months if body.home is not None and body.home.loan > 0 else 0
        horizon = day_number(add_months(body.start, max(body.months, loan)))
        last = day_number(add_months(body.start, body.months))
        path = cpi_path(spec, day_number(body.start), horizon, macro, anchor=anchor, cover=last)
    elif spec.mode == "historical":
        cpi = historical_cpi(macro.get("cpi").data)
        series["cpi"] = (cpi.days, cpi.values)
    if indexed_home:
        index = dwelling_index(macro, DWELLING)
        series[DWELLING] = (index.days, index.values)
    market = None
    if model is not None and body.method == "monte_carlo":
        market = (model.mean_pct / 100, model.sd_pct / 100)
    worlds = WorldSpec(
        first=day_number(body.start),
        months=body.months,
        seed=seed,
        block=block,
        panel=Panel(*panel_of(series)) if series else None,
        assets={} if one else {asset_key(a): a for a in mix},
        market=market,
        inflation=spec,
        dwellings=(DWELLING,) if indexed_home else (),
        path=path,
    )
    typed = None if model is None or market is not None else (model.mean_pct, model.sd_pct)
    return model, *methods_spec(
        worlds,
        body,
        [mix] if mix else [],
        macro,
        typed,
        assumed_home=body.home is not None and not indexed_home,
    )


@dataclass(frozen=True, slots=True, eq=False)
class Simulated:
    """A Simulate request's worlds as they run: the request (a Market plan pooled into one
    capital), its account and weights, the worlds' grids and apartments, the modelled market, the
    history's months a bootstrap cuts from, and what they assume."""

    body: WithdrawSimulateRequest
    account: Account
    weights: list[float]
    grid: Grid
    home: Home | None
    model: MarketOut | None
    history: int | None
    warnings: list[str]


def simulate_report(
    body: WithdrawSimulateRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
    memory: float,
) -> WithdrawManyResponse:
    made = simulated(body, service, macro, universe, memory)
    history = made.history
    return _report(
        made.body,
        made.account,
        made.weights,
        made.grid,
        made.home,
        method=made.body.method,
        starts=None,
        evidence=EvidenceOut(
            independent=None if history is None else history / made.body.months,
            history_months=history,
        ),
        market=made.model,
        warnings=made.warnings,
    )


def simulated(
    body: WithdrawSimulateRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
    memory: float,
) -> Simulated:
    """The worlds of a Simulate request (``withdraw_simulate``'s, and a tracked plan's, TY10)."""
    check(body)
    body, pooled, anchor = _pooled(body, service, macro, universe)
    assumed = body.returns.mode == "assumed"
    one = body.one_market(assumed=assumed)
    account = account_of(body, service, macro, universe, mix=not assumed)
    account = since_purchase(body, account, macro, body.start, one=one)
    mix = account.mix or []
    runs = body.worlds()[0]
    # The worlds' arrays: about 400 bytes a world-month and 50 more an asset (tracemalloc, V4-2).
    need = runs * (body.months + 1) * (400 + 50 * max(len(mix), 1))
    if need > memory:
        raise PlanError(
            f"{runs:,} worlds of {body.months} months on {max(len(mix), 1)} asset(s) need "
            f"about {need / 1e9:.2g} GB of memory, {memory / 1e9:g} GB at most: fewer worlds, "
            "years or assets"
        )
    model, worlds, found = _worlds(body, account, macro, anchor)
    indexed_home = body.home is not None and body.home.growth == "index"
    cost, notes = (None, []) if body.home is None else home_cost(body.start, body.home, macro)
    warnings = [
        *pooled,
        *account.warnings,
        *notes,
        *tax_assumptions(account, capital=not pooled),
        *found,
    ]
    grids: list[Grid] = []
    homes: list[Home] = []
    for number in range(runs):
        world = make_world(worlds, number)
        assets = (
            [replace(world.assets[asset_key(a)], weight=a.weight) for a in mix]
            if world.market is None
            else [world.market]
        )
        grids.append(sample(assets, body.start, body.months, account.taxes, world.cpi))
        if body.home is not None:
            home, found = apartment(
                body.home,
                body.start,
                body.months,
                world.cpi,
                macro,
                cost,
                body.home.bought,
                value=world.dwellings.get(DWELLING),
            )
            homes.append(home)
            warnings.extend(found)
    if body.home is not None and not indexed_home:
        warnings.append(
            Assumption("The apartment's value is assumed: it is the same in every world")
        )
    resampled = body.method in HISTORY
    if not resampled and account.taxes.base is TaxBase.CURRENCY:
        warnings.append(NO_CURRENCY_BASE.replace("assumed return", "modelled market"))
    history = None if worlds.panel is None or not resampled else len(worlds.panel)
    return Simulated(
        body,
        account,
        [1.0] if one else [a.weight for a in mix],
        stack(grids),
        stack_homes(homes) if homes else None,
        model,
        history,
        warnings,
    )


@router.post("/planner/withdraw/study", response_model=WithdrawManyResponse)
def withdraw_study(
    body: ManyRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> WithdrawManyResponse:
    """A withdrawal plan started on every month history allows."""
    body = filled(body, planner)
    try:
        out = study_report(body, service, MacroMemo(macro), universe)
        return out.model_copy(update={"used": used(body, body.inflation)})
    except PlanError as exc:
        raise InvalidPlanError(str(exc)) from exc


@router.post("/planner/withdraw/simulate", response_model=WithdrawManyResponse)
def withdraw_simulate(
    body: WithdrawSimulateRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    memory: Annotated[float, Depends(get_memory)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> WithdrawManyResponse:
    """A withdrawal plan on simulated worlds."""
    body = filled(body, planner)
    try:
        out = simulate_report(body, service, MacroMemo(macro), universe, memory)
        return out.model_copy(update={"used": used(body, body.inflation)})
    except PlanError as exc:
        raise InvalidPlanError(str(exc)) from exc


@router.post("/planner/withdraw/simulate/crises", response_model=list[CrisisOut])
def withdraw_crises(
    body: WithdrawSimulateRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> list[CrisisOut]:
    """The crises this plan's worlds can play first (TY6), each with why not."""
    body = filled(body, planner).model_copy(update={"stress": None})
    memo = MacroMemo(macro)
    try:
        check(body)
        body, _, anchor = _pooled(body, service, memo, universe)
        assumed = body.returns.mode == "assumed"
        account = account_of(body, service, memo, universe, mix=not assumed)
        _, worlds, _ = _worlds(body, account, memo, anchor)
    except PlanError as exc:
        raise InvalidPlanError(str(exc)) from exc
    return crisis_options(worlds, [account.mix] if account.mix else [], memo)
