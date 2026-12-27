"""``/api/planner/withdraw/retire/study`` and ``/simulate``: the Market tab's deposit years and
the withdrawal years on every realization (M6, ADR 0099; ``app.planner.retire``).

* **study**: the whole plan moved by whole months, from the first start the mix's bars allow to
  the last that starts before the data ends; a start that runs past the data reads drawn months
  after it.
* **simulate**: worlds from the plan's first day. A plan that starts before the data ends and
  runs past it reads history until the splice and drawn months after it; any other plan is drawn
  from its first day, as Withdraw's worlds are.

The drawn months (``app.planner.paths``) are drawn by the request's method (TY6's included, but
no crisis first) from the months every series covers, or by a model with the mean and the
volatility estimated from them or typed; each world, and each
start past the data, draws its own from the seed. Both answer with Withdraw's report on the plain
account, a row per alternative (the account, and each vehicle alone), and what is drawn.
"""

from __future__ import annotations

import datetime as dt
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Annotated, Literal

import numpy as np
import numpy.typing as npt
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
from app.api.planner import (
    STUDY_GAIN,
    InvalidPlanError,
    boi_rates,
    fees_of,
    filled,
    inflation_spec,
    load_mix,
    rule_notes,
    rule_of,
    schedule,
    tax_notes,
    taxes_of,
    used,
    with_equity,
)
from app.api.planner_worlds import HISTORY, WorldMethod, methods_spec
from app.api.scenario import EARLIEST_START, month_shifts
from app.api.withdraw import (
    NO_CURRENCY_BASE,
    Account,
    check,
    plan_of,
    since_purchase,
    tax_assumptions,
)
from app.api.withdraw_study import (
    DrawnOut,
    EvidenceOut,
    MarketOut,
    VehicleManyOut,
    WithdrawManyResponse,
    WithdrawSimulateRequest,
    described,
    model_of,
    targets_out,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.display import fmt
from app.macro.service import MacroService
from app.models.bars import FloatArray, IntArray
from app.models.planner import (
    EARLY_STUDY_TAX_PCT,
    PROVIDENT,
    RETIREMENT_AGE,
    STUDY_WORLDS_MAX,
    WORLDS_MIN,
    Provident,
)
from app.models.settings import Planner
from app.planner.data import Macro, MacroMemo, cpi_path
from app.planner.deposit_rules import DepositRule, ruled
from app.planner.deposits import EPOCH, Deposit, Recurring, add_months, day_number
from app.planner.inflation import HISTORICAL_FROM, CpiPath, historical_cpi, reaching_back
from app.planner.market import AssetData, PlanError, TaxBase
from app.planner.notes import Assumption
from app.planner.paths import Panel, WorldSpec, make_world
from app.planner.retire import Realization, Switched, Terms, handed, phase_one
from app.planner.scenario_data import asset_key, asset_series, panel_of
from app.planner.study import effective_samples
from app.planner.vehicles import CEILING_DAY, Kind, Vehicle, ceilings
from app.planner.withdraw import Many, Plan, Rule, run_parts
from app.planner.withdraw_study import largest, targets

router = APIRouter(tags=["planner"])

#: A run longer than this many seconds says how long it took, and why.
SLOW = 10.0
#: How many amounts the sustainable search usually tries.
SEARCH_TRIES = 16

type BoolArray = npt.NDArray[np.bool_]
#: How a realization reads its months: all history, history then drawn, or all drawn.
type Reading = Literal["history", "spliced", "drawn"]
type Name = Literal["account", "study_fund", "provident_fund"]


class RetireIn(BaseModel):
    birth: dt.date = Field(description="The plan's ages")
    early_pct: float = Field(
        default=EARLY_STUDY_TAX_PCT,
        ge=0,
        lt=100,
        description="A study fund's tax on all it gives before its lock",
    )
    provident: Provident = Field(
        default=PROVIDENT,
        description="A provident fund as a lump sum (25% of its real gain at any age) or as an "
        "annuity (untaxed from 60)",
    )
    retirement_age: int = Field(
        default=RETIREMENT_AGE,
        ge=60,
        le=75,
        description="A study fund is free 3 years in from this age",
    )


class RetireRequest(WithdrawSimulateRequest):
    """A withdrawal plan from the Market tab's plan, both phases on every realization. The
    capital and its cost share are the plain account's on the plan's first day."""

    runs: int | None = Field(
        default=None,
        ge=WORLDS_MIN,
        le=STUDY_WORLDS_MAX,
        description="Simulated worlds; null: Settings > Planner's (Retire's own)",
    )
    retire: RetireIn
    uncertain_mean: bool = Field(
        default=False, description="Each world shifts the mix's mean by its uncertainty"
    )
    vehicles_sustainable: bool = Field(
        default=False, description="Also each vehicle's sustainable amount (a fixed rule; slower)"
    )

    def settings_runs(self, p: Planner) -> int:
        return p.retire_worlds


@dataclass(frozen=True, slots=True)
class _Setup:
    """What every realization of a request shares."""

    body: RetireRequest
    macro: Macro
    mix: list[AssetData]
    terms: Terms
    plan: Plan
    one_off: list[Deposit]
    recurring: list[Recurring]
    #: The Market tab's deposit rule and glide path (TY4).
    rule: DepositRule
    first: dt.date
    switch: dt.date
    #: Months from the first day to the plan's end, rounded up.
    total: int
    panel: Panel
    #: The last month start every series covers: history until it, drawn after it.
    splice: int
    model: MarketOut | None
    cpi_history: CpiPath | None
    #: What every world is made of, its first day, length, assets and splice set by each.
    worlds: WorldSpec
    warnings: list[str]
    #: The capital's index since its purchase in a world of one modelled market.
    risen_one: tuple[float, ...] | None = None


@dataclass(frozen=True, slots=True)
class _Ran:
    """The realizations that ran: how they read their months, their switch handed over, and the
    terms they ran on."""

    readings: list[Reading]
    switched: list[Switched]
    terms: Terms
    plan: Plan


def _months(first: dt.date, last: dt.date) -> int:
    """Whole months from ``first`` to ``last``, rounded up."""
    months = (last.year - first.year) * 12 + last.month - first.month
    return months + 1 if add_months(first, months) < last else months


def _date(day: int) -> dt.date:
    return EPOCH + dt.timedelta(days=int(day))


def _setup(body: RetireRequest, service: BarService, macro: Macro, universe: Universe) -> _Setup:
    check(body)
    market = body.plan
    if market is None:
        raise PlanError("Two phases need the Market tab's plan: its deposits are the first")
    if body.home is not None:
        raise PlanError("A plan with its deposit years cannot hold an apartment: run it without")
    if body.returns.mode != "mix":
        raise PlanError("Two phases run on the Market tab's assets, not an assumed return")
    if market.end != body.start:
        raise PlanError("The withdrawals start on the day the Market tab's plan ends")
    equity_notes: list[str] = []
    market, _ = with_equity(market, service, macro, universe, equity_notes)
    one_off, recurring = schedule(market)
    if not one_off and not recurring:
        raise PlanError("A plan needs at least one deposit")
    first = min([d.day for d in one_off] + [r.start for r in recurring])
    if market.end <= first:
        raise PlanError("The end date must be after the first deposit")
    if body.retire.birth >= first:
        raise PlanError("The birth date must be before the plan's first day")
    loaded, fx, found = load_mix(market, service, macro, universe, day_number(first))
    mix = [a.data for a in loaded]
    fees, taxes = fees_of(market), taxes_of(market)
    account = Account(taxes, fees, mix, [], fx)
    bought = since_purchase(body, account, macro, first)
    model = model_of(body, account)
    spec = inflation_spec(body.inflation)
    series: dict[str, tuple[IntArray, FloatArray]] = {}
    for asset in mix:
        series.update(asset_series(asset))
    cpi_history = None
    if spec.scenario is None and spec.mode == "historical":
        cpi_history = historical_cpi(macro.get("cpi").data)
        series["cpi"] = (cpi_history.days, cpi_history.values)
    panel = Panel(*panel_of(series))
    vehicles = _vehicles(body, first, macro)
    rule = rule_of(market)
    notes = [*found, *equity_notes, *tax_notes(market), *rule_notes(rule), *bought.warnings,
             *tax_assumptions(bought, capital=body.capital > 0), *_notes(body, vehicles),
             *_rule_notes(rule)]  # fmt: skip
    if market.inflation != body.inflation:
        notes.append("Both phases follow this tab's inflation, not the Market tab's")
    if body.method not in HISTORY and taxes.base is TaxBase.CURRENCY:
        notes.append(NO_CURRENCY_BASE.replace("assumed return", "modelled market"))
    worlds, found_methods = _worlds(
        body,
        model,
        WorldSpec(
            first=day_number(first),
            months=0,
            panel=panel,
            inflation=spec,
            cpi_history=cpi_history,
        ),
        mix,
        macro,
    )
    notes.extend(found_methods)
    weights = [a.weight for a in mix]
    retire = body.retire
    return _Setup(
        body=body,
        macro=macro,
        mix=mix,
        terms=Terms(
            fees,
            taxes,
            weights,
            vehicles,
            body.capital,
            body.cost_share_pct / 100,
            bought.risen,
            birth=retire.birth,
            early=retire.early_pct / 100,
            annuity=retire.provident == "annuity",
            retirement_age=retire.retirement_age,
        ),
        plan=plan_of(body, account, weights, 1.0),
        one_off=one_off,
        recurring=recurring,
        rule=rule,
        first=first,
        switch=market.end,
        total=_months(first, add_months(market.end, body.months)),
        panel=panel,
        splice=int(panel.months[-1]),
        model=model,
        cpi_history=cpi_history,
        worlds=worlds,
        warnings=notes,
        risen_one=since_purchase(body, account, macro, first, one=True).risen,
    )


def _worlds(
    body: RetireRequest,
    model: MarketOut | None,
    base: WorldSpec,
    mix: list[AssetData],
    macro: Macro,
) -> tuple[WorldSpec, list[str]]:
    """What every world is made of (``base`` with the request's method), and what TY6's choices
    assume."""
    if body.stress is not None:
        raise PlanError(
            "Two phases play no crisis first: run the withdrawals alone (Withdraw's simulation)"
        )
    if body.uncertain_mean and (
        body.method in ("families", "regimes")
        or body.rescale_mean_pct is not None
        or (model is not None and not model.estimated)
    ):
        raise PlanError("The mean's uncertainty is that of a mean measured on history: not typed")
    _, seed, block = body.worlds()
    lognormal = None
    if model is not None and body.method == "monte_carlo":
        lognormal = (model.mean_pct / 100, model.sd_pct / 100)
    assert base.panel is not None  # noqa: S101 - every series of the plan is in it
    return methods_spec(
        replace(
            base,
            seed=seed,
            block=block,
            market=lognormal,
            uncertainty=len(base.panel) if body.uncertain_mean else None,
        ),
        body,
        [mix],
        macro,
        None if model is None or lognormal is not None else (model.mean_pct, model.sd_pct),
    )


def _vehicles(body: RetireRequest, first: dt.date, macro: Macro) -> list[Vehicle]:
    """The Market plan's vehicles with their ceilings of its first year, by its own index as M5
    reads it; every realization then moves them by its own CPI from its first year."""
    market = body.plan
    assert market is not None  # noqa: S101 - checked by the caller
    if market.vehicles is None:
        return []
    spec = inflation_spec(market.inflation)
    start, given, last = day_number(first), day_number(CEILING_DAY), day_number(market.end)
    january = day_number(dt.date(first.year, 1, 1))
    # The plan's own index (a random path keeps its draws), back to its first 1 January.
    own = cpi_path(spec, start, max(last, given), macro, anchor=start, cover=last)
    known = reaching_back(own, cpi_path(spec, min(january, given), start, macro, anchor=start))
    return [
        replace(v, ceiling=ceilings(v, known, [first.year])[first.year])
        for v in market.vehicles.terms()
    ]


def _notes(body: RetireRequest, vehicles: list[Vehicle]) -> list[str]:
    """What the two phases simplify, said on screen: each once, and short."""
    notes = [
        "Every start or world runs both phases: the deposits, bought at the day's close, then "
        "the withdrawals from the lots they built, each lot taxed on its own cost",
    ]
    if body.capital > 0:
        notes.append(
            "The capital is the plain account's oldest lot; its fees are paid by selling from it"
        )
    if vehicles:
        notes.extend(
            [
                "Each vehicle runs alone beside the plain account, which keeps the capital and a "
                "provident fund's money above its ceiling. The ceilings follow each start's or "
                "world's CPI on every 1 January (the study fund's frozen in 2025-2027, moved "
                "with a window of history)",
                f"A study fund pays {body.retire.early_pct:g}% on all it gives in its first 6 "
                f"years (3 from age {body.retire.retirement_age}), then the tax on its part above "
                "the ceiling. A fund's loss is not carried forward",
                STUDY_GAIN[vehicles[0].nominal],
                "A provident fund is taken as a lump sum: the tax on its real gain at any age"
                if body.retire.provident == "lump_sum"
                else "A provident fund is taken as an annuity: the tax on its real gain until the "
                "month of age 60 and nothing after, without its actuarial factor (the pension is "
                "not modelled). Not confirmed: whether the annuity must be a recognized one",
                "Chosen by the user: the study fund's early rate on all both its parts give, more "
                "than the law, which leaves out your own deposits; the provident fund's gain taken "
                "pro rata",
            ]
        )
    return [Assumption(n) for n in notes]


def _rule_notes(rule: DepositRule) -> list[str]:
    """What the Market tab's deposit rule and glide path do across both phases (TY4)."""
    notes: list[str] = []
    if rule.kind == "dip":
        notes.append(
            "Buy the dip on every realization: the cash left goes in on the last deposit day; it "
            "earns history's Bank of Israel rate on the same dates (its last one after them), or "
            "the rate and inflation scenario's"
        )
    if rule.kind == "value_averaging":
        notes.append("The vehicles get the amounts value averaging decided for the account")
    if rule.glide is not None:
        notes.append(
            "The withdrawals keep the mix's weights: the glide path ends on their first day (a "
            "world of one modelled market holds no glide path)"
        )
    return [Assumption(n) for n in notes]


def _searched(body: RetireRequest, alternative: int) -> bool:
    """The sustainable amount (a fixed rule) or the targets that last (a target rule) are looked
    for: the account's, and the vehicles' only when asked."""
    return body.rule.kind in (Rule.FIXED, Rule.TARGET) and (
        alternative == 0 or body.vehicles_sustainable
    )


def _shares(setup: _Setup) -> tuple[float, float, int]:
    """The progress at the end of the first phase and of the withdrawals, and how many
    alternatives the search runs on. Measured at 500 worlds (M8): the withdrawals take about
    0.2 of the first phase, and each search about 1.2 of it over the alternatives."""
    alternatives = 1 + len(setup.terms.vehicles)
    searches = sum(_searched(setup.body, a) for a in range(alternatives))
    total = 1.2 + 1.2 * searches / alternatives
    return 1 / total, 1.2 / total, searches


def _reading(setup: _Setup, shift: int, *, history: bool) -> Reading:
    """How the plan moved by ``shift`` months reads its months: all history when it ends by the
    splice and ``history`` allows it, history then drawn when it starts before the splice and
    ends after it, else all drawn."""
    start = day_number(add_months(setup.first, shift))
    end = day_number(add_months(add_months(setup.switch, shift), setup.body.months))
    if history and end <= setup.splice:
        return "history"
    return "spliced" if start < setup.splice < end else "drawn"


def _realization(setup: _Setup, shift: int, number: int, reading: Reading) -> Realization:
    """The plan moved by ``shift`` months, on world ``number`` unless it reads history."""
    body, macro = setup.body, setup.macro
    first = add_months(setup.first, shift)
    switch = add_months(setup.switch, shift)
    start, end = day_number(first), day_number(add_months(switch, body.months))
    spec = inflation_spec(body.inflation)
    if reading == "history":
        assets, cpi = setup.mix, cpi_path(spec, start, end, macro, cover=end)
    else:
        if setup.cpi_history is not None and start < HISTORICAL_FROM:
            raise PlanError("The historical CPI is used from 1994 on: start later or assume one")
        one = body.one_market() and reading == "drawn"
        world = make_world(
            replace(
                setup.worlds,
                first=start,
                months=setup.total,
                assets={} if one else {asset_key(a): a for a in setup.mix},
                path=None if spec.scenario is None else cpi_path(spec, start, end, macro),
                splice=setup.splice if reading == "spliced" else None,
            ),
            number,
        )
        cpi = world.cpi
        assets = (
            [world.market]
            if world.market is not None
            else [replace(world.assets[asset_key(a)], weight=a.weight) for a in setup.mix]
        )
    one_off = [replace(d, day=add_months(d.day, shift)) for d in setup.one_off]
    recurring = [replace(r, start=add_months(r.start, shift)) for r in setup.recurring]
    # A world of one modelled market has no weights to glide.
    rule = setup.rule if len(assets) == len(setup.mix) else replace(setup.rule, glide=None)
    plan = ruled(
        rule, one_off, recurring, cpi, switch, assets, lambda: boi_rates(cpi, macro), last_in=True
    )
    # Every realization holds the plan's first-year ceilings in its own first year.
    moved = first.year - setup.first.year
    # Each path's own index (a world keeps its draws), back to 1 January of its first year.
    january = day_number(dt.date(first.year, 1, 1))
    ceiling_cpi = reaching_back(cpi, cpi_path(spec, january, start, macro, anchor=start))
    return Realization(
        assets, plan.deposits, first, switch, cpi, ceiling_cpi, first, moved, plan.averaging,
        plan.glide,
    )  # fmt: skip


def _run(
    setup: _Setup, shifts: list[int], *, history: bool, tick: Tick = no_tick
) -> tuple[_Ran, list[int], dict[int, str]]:
    """The first phase on the plan moved by each shift (world ``k`` for the ``k``-th). Returns
    what ran, the shifts that ran, and why the others could not."""
    upto = _shares(setup)[0]
    readings: list[Reading] = [_reading(setup, shift, history=history) for shift in shifts]
    terms, plan = setup.terms, setup.plan
    # A world drawn whole from a modelled market holds one asset, not the mix.
    if setup.body.one_market() and "drawn" in readings:
        terms = replace(terms, weights=[1.0], risen=setup.risen_one)
        plan = replace(plan, weights=(1.0,))
    ran = _Ran([], [], terms, plan)
    shifted: list[int] = []
    reasons: dict[int, str] = {}
    for number, (shift, reading) in enumerate(zip(shifts, readings, strict=True)):
        # A start that cannot run fails at once: it leaves the count.
        tick(upto * len(shifted) / max(len(shifts) - len(reasons), 1))
        try:
            got = phase_one(terms, _realization(setup, shift, number, reading), setup.body.months)
        except PlanError as exc:
            reasons[shift] = str(exc)
            continue
        ran.readings.append(reading)
        ran.switched.append(got)
        shifted.append(shift)
    return ran, shifted, reasons


def _study(
    body: RetireRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
    tick: Tick = no_tick,
) -> WithdrawManyResponse:
    started = time.perf_counter()
    setup = _setup(body, service, macro, universe)
    # A start a month, from the earliest the mix could have to the last before the data ends.
    shifts = month_shifts(setup.first, EARLIEST_START, _date(setup.splice - 1), 1)
    ran, shifted, reasons = _run(setup, shifts, history=True, tick=tick)
    if not shifted:
        nearest = min(reasons, key=abs, default=None)
        why = "the range holds no month" if nearest is None else reasons[nearest]
        raise PlanError(f"No start in history fits the plan: {why}")
    return _finish(
        setup,
        ran,
        method="windows",
        shifts=shifted,
        evidence=EvidenceOut(
            # The drawn months add no history: the terms are at most what the history holds.
            independent=min(
                effective_samples(shifted[-1] - shifted[0], setup.total),
                len(setup.panel) / setup.total,
            ),
            history_months=None,
            term_months=setup.total,
        ),
        started=started,
        before=reasons.get(shifted[0] - 1),
        after=reasons.get(shifted[-1] + 1)
        or f"A plan that starts after {_date(setup.splice - 1):%m/%Y} has no month of history: "
        "Simulate draws it",
        tick=tick,
    )


def _simulate(
    body: RetireRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
    tick: Tick = no_tick,
    *,
    memory: float,
) -> WithdrawManyResponse:
    started = time.perf_counter()
    setup = _setup(body, service, macro, universe)
    # The withdrawals' arrays of every alternative (the bars of one world at a time).
    alternatives = 1 + len(setup.terms.vehicles)
    runs = body.worlds()[0]
    need = runs * (body.months + 1) * (400 + 50 * len(setup.mix)) * alternatives
    if need > memory:
        raise PlanError(
            f"{runs:,} worlds of {body.months} months need about {need / 1e9:.2g} GB of "
            f"memory, {memory / 1e9:g} GB at most: fewer worlds or years"
        )
    ran, _, reasons = _run(setup, [0] * runs, history=False, tick=tick)
    if reasons:
        raise PlanError(next(iter(reasons.values())))
    history = len(setup.panel) if body.method in HISTORY else None
    return _finish(
        setup,
        ran,
        method=body.method,
        shifts=None,
        evidence=EvidenceOut(
            independent=None if history is None else history / setup.total,
            history_months=history,
            term_months=setup.total,
        ),
        started=started,
        tick=tick,
    )


def _drawn(
    setup: _Setup, ran: _Ran, shifts: list[int] | None, lasting: BoolArray
) -> tuple[BoolArray, DrawnOut | None]:
    """Which withdrawal months of each realization are drawn (``(N, T + 1)``), and the report
    (None when every month is history)."""
    body, splice = setup.body, setup.splice
    readings = np.array(ran.readings)
    moved = [0] * len(readings) if shifts is None else shifts
    dates = np.array(
        [
            [day_number(add_months(setup.switch, shift + k)) for k in range(body.months + 1)]
            for shift in moved
        ],
        dtype=np.int64,
    )
    drawn: BoolArray = (readings == "drawn")[:, None] | (
        (readings == "spliced")[:, None] & (dates > splice)
    )
    past: BoolArray = readings != "history"
    if not past.any():
        return drawn, None
    model = setup.model
    method: Literal["bootstrap", "estimated", "typed"] = (
        "bootstrap"
        if body.method in HISTORY
        else "typed"
        if body.method == "regimes" or (model is not None and not model.estimated)
        else "estimated"
    )
    since, until = _date(int(setup.panel.months[0])), add_months(_date(splice), -1)
    span = f"{since:%m/%Y}–{until:%m/%Y}"  # noqa: RUF001 - the dash of a range
    how = {
        "bootstrap": f"from {span} by "
        + {"stationary": "stationary blocks", "iid": "single months"}.get(
            body.method, "block bootstrap"
        ),
        "estimated": f"by a model estimated from {span}",
        "typed": "by two regimes with the typed values"
        if body.method == "regimes"
        else "by a model with the typed mean and volatility",
    }[method]
    alone: BoolArray = ~past
    history_lasts = None
    if shifts is not None:
        note = (
            f"{int(np.count_nonzero(past))} of {len(past)} starts run past {until:%m/%Y}; their "
            f"later months are drawn {how}."
        )
        if alone.any():
            history_lasts = float(np.count_nonzero(lasting & alone) / np.count_nonzero(alone))
            note += (
                f" Over the {int(np.count_nonzero(alone))} starts of history alone, the money "
                f"lasts in {fmt(history_lasts, 'fraction')}."
            )
    elif ran.readings[0] == "spliced":
        note = (
            f"From {_date(splice):%m/%Y} on, the market is drawn {how}, not history: these months "
            "are assumptions only."
        )
    elif method == "typed":
        note = f"Every month of this plan is drawn {how}."
    else:
        reuse = "the draws reuse" if method == "bootstrap" else "the model is estimated from"
        note = (
            f"Every month of this plan is drawn: {reuse} {round(len(setup.panel) / 12)} years of "
            f"history ({span}) for a {round(setup.total / 12)}-year plan."
        )
    # The entered plan: a study reads history until the splice; a world drawn whole has none.
    entered = "spliced" if shifts is not None else ran.readings[0]
    start = day_number(setup.first)
    months_history = (
        min(_months(setup.first, _date(splice)), setup.total)
        if entered != "drawn" and start < splice
        else 0
    )
    first = None if shifts is not None else _date(splice) if entered == "spliced" else setup.first
    return drawn, DrawnOut(
        splice=_date(splice),
        first=first,
        months_history=months_history,
        months_drawn=setup.total - months_history,
        method=method,
        history_from=None if method == "typed" else since,
        history_to=None if method == "typed" else until,
        effective=len(setup.panel) / setup.total if method == "bootstrap" else None,
        starts_past=int(np.count_nonzero(past)),
        history_lasts=history_lasts,
        history_count=int(np.count_nonzero(alone)),
        note=note,
    )


def _finish(
    setup: _Setup,
    ran: _Ran,
    *,
    method: Literal["windows"] | WorldMethod,
    shifts: list[int] | None,
    evidence: EvidenceOut,
    started: float,
    before: str | None = None,
    after: str | None = None,
    tick: Tick = no_tick,
) -> WithdrawManyResponse:
    """The withdrawals on every realization, and the report."""
    body, plan = setup.body, ran.plan
    retired = handed(
        ran.terms, plan, body.months, ran.switched, entered=(setup.first, setup.switch)
    )
    _, searched, searches = _shares(setup)
    tick(searched)
    grid = retired.parts[0][0].grid
    prices: FloatArray = grid.cpi / grid.cpi[:, :1]
    share = body.sustain_pct / 100

    def search(a: int) -> float | tuple[float | None, float | None] | None:
        if not _searched(body, a):
            return None
        calls = 0

        def run(tried: Plan) -> Many:
            nonlocal calls
            # Each alternative's share of the search, by its usual number of tries.
            tick(searched + (1 - searched) * (a + min(calls / SEARCH_TRIES, 1)) / searches)
            calls += 1
            return run_parts(tried, retired.parts[a])

        return largest(plan, run, share) if plan.rule is Rule.FIXED else targets(plan, run, share)

    found = [search(a) for a in range(len(retired.runs))]
    amounts = [a if isinstance(a, float) else None for a in found]
    windows = [w if isinstance(w, tuple) else None for w in found]
    seconds = time.perf_counter() - started
    count = len(ran.readings)
    warnings = list(setup.warnings)
    if seconds > SLOW:
        what = "worlds" if shifts is None else "starts"
        warnings.append(
            f"This run took {fmt(seconds, 'count')} s: {count} {what} x {len(retired.runs)} "
            "alternatives x "
            "both phases"
        )
    entered = retired.runs[0]
    report = described(
        body,
        entered,
        prices,
        None,
        method=method,
        starts=None if shifts is None else [add_months(body.start, s) for s in shifts],
        start_worth=float(np.median(retired.value[0])),
        bounds=[],
        goal=retired.value[0],
        amount=amounts[0],
        window=windows[0],
        evidence=evidence,
        market=setup.model,
        warnings=warnings,
        before=before,
        after=after,
    )
    drawn, report.drawn = _drawn(setup, ran, shifts, entered.depleted == 0)
    for i, (row, reading) in enumerate(zip(report.realizations, ran.readings, strict=True)):
        row.switch_value = float(retired.value[0, i])
        row.drawn_share = float(np.count_nonzero(drawn[i]) / drawn.shape[1])
        row.source = "drawn" if row.drawn_share > 0 else "history"
        moved = 0 if shifts is None else shifts[i]
        row.first_drawn = (
            None
            if reading == "history"
            else _date(setup.splice)
            if reading == "spliced"
            else add_months(setup.first, moved)
        )
    for point in report.survival:
        point.drawn_share = float(np.count_nonzero(drawn[:, point.month]) / count)
        point.source = "drawn" if point.drawn_share > 0 else "history"
    for year in report.income:
        last = min(12 * year.year, body.months)
        year.drawn_share = float(np.count_nonzero(drawn[:, last]) / count)
        year.source = "drawn" if year.drawn_share > 0 else "history"
    funds: list[Name] = [
        "study_fund" if v.kind is Kind.STUDY_FUND else "provident_fund" for v in ran.terms.vehicles
    ]
    names: list[Name] = ["account", *funds]
    report.vehicles = [
        VehicleManyOut(
            kind=name,
            lasts=float(np.count_nonzero(many.depleted == 0) / count),
            left_real=float(np.median(many.balance[:, -1] / prices[:, -1])),
            taken_real=float(np.median((many.net[:, 1:] / prices[:, 1:]).sum(axis=1))),
            switch_value=float(np.median(retired.value[a])),
            switch_net=float(np.median(retired.net[a])),
            sustainable=amounts[a],
            targets=None if window is None else targets_out(window, body.sustain_pct),
        )
        for a, (name, many, window) in enumerate(zip(names, retired.runs, windows, strict=True))
    ]
    report.switch = setup.switch
    report.seconds = time.perf_counter() - started
    return report


#: A run of both phases: history (``_study``) or simulated worlds (``_simulate``).
Run = Callable[[RetireRequest, BarService, Macro, Universe, Tick], WithdrawManyResponse]


def _checked(
    run: Run,
    body: RetireRequest,
    service: BarService,
    macro: MacroService,
    universe: Universe,
    tick: Tick = no_tick,
) -> WithdrawManyResponse:
    try:
        out = run(body, service, MacroMemo(macro), universe, tick)
        done = used(body, body.inflation)
        if run is _study:  # the starts of history: no world was drawn
            done = done.model_copy(update={"runs": None, "seed": None, "block_months": None})
        return out.model_copy(update={"used": done})
    except PlanError as exc:
        raise InvalidPlanError(str(exc)) from exc


def _simulating(memory: float) -> Run:
    """``_simulate`` under Settings' memory limit."""

    def run(
        body: RetireRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
    ) -> WithdrawManyResponse:
        return _simulate(body, service, macro, universe, tick, memory=memory)

    return run


@router.post("/planner/withdraw/retire/study", response_model=WithdrawManyResponse)
def retire_study(
    body: RetireRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> WithdrawManyResponse:
    """Both phases of a plan started on every month history allows."""
    return _checked(_study, filled(body, planner), service, macro, universe)


@router.post("/planner/withdraw/retire/simulate", response_model=WithdrawManyResponse)
def retire_simulate(
    body: RetireRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    memory: Annotated[float, Depends(get_memory)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> WithdrawManyResponse:
    """Both phases of a plan on simulated worlds."""
    return _checked(_simulating(memory), filled(body, planner), service, macro, universe)


@router.post("/planner/withdraw/retire/{kind}/job", response_model=JobOut)
def retire_job(
    kind: Literal["study", "simulate"],
    body: RetireRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
    memory: Annotated[float, Depends(get_memory)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> JobOut:
    """Run history or Simulate with both phases in the background (``/planner/jobs``)."""
    body = filled(body, planner)
    run = _study if kind == "study" else _simulating(memory)
    return job_out(
        jobs.start("withdraw", lambda tick: _checked(run, body, service, macro, universe, tick))
    )


@router.get("/planner/withdraw/jobs/{job_id}", response_model=WithdrawManyResponse)
def retire_job_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> WithdrawManyResponse:
    """A background run's result, or its error as the endpoint that ran it would give it."""
    return jobs.result(job_id, WithdrawManyResponse)
