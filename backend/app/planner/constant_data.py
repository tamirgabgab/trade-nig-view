"""A comparison's pair turned into the constant-rate model's :class:`~app.planner.constant.Case`,
its inputs as axes that can be moved one by one, and the curve and the breakevens along one of them
(CR2, ADR 0277).

**The start is the plan.** A rate that is a path becomes its average yearly rate over the plan:

* the market: the yearly return in shekels of the market option's mix, dividends in
  (``app.planner.fan.mix_return``), of which the dividend yield is the weighted mean of its assets'
  own; the CPI's and the apartment's value: the yearly rate between their first and last day;
* a track's rate: its average over the months held, weighted by the balance it ran on, so a
  constant one is itself; the loan's rate is the tracks' average weighted by their amounts, and a
  move of it moves every track alike;
* the dividend tax: what a dividend of the mix lost, the tax withheld abroad where it is more.

**What a move changes.** The equity stays in shekels when the price moves, up to the price; the
loan is the rest, split between the tracks as in the plan. A fee or a tax moves both options'
accounts: the value shown is the market option's, and the other's moves by the same factor, up to
the end of the axis. The purchase tax is the plan's bracket table until it is moved, and then one
rate on the whole price.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import date

import numpy as np

from app.planner import fan, study
from app.planner.constant import Case, Refinance, Terms
from app.planner.constant import run as run_case
from app.planner.data import InflationSpec, Macro
from app.planner.deposits import Deposit, add_months, day_number, expand
from app.planner.home import Bracket, HomePlan, HomeResult, RentMode, bracket_tax
from app.planner.home_data import HomeSpec
from app.planner.inflation import assumed_cpi
from app.planner.market import DAYS_PER_YEAR, AssetData, PlanError, TaxBase, TaxTiming
from app.planner.mortgage import RateKind, Schedule, Track
from app.planner.scenario import Account
from app.planner.scenario_data import (
    Change,
    OptionSpec,
    ScenarioSpec,
    difference,
    growing_asset,
    held_mixes,
    run,
)

#: Points of the curve along an axis.
POINTS = 41
#: A sale further than this is not offered, unless the plan's own is.
LONGEST = 360


@dataclass(frozen=True, slots=True)
class Axis:
    """One input: its range and step (a fraction, shekels or months), and the plan's value."""

    id: str
    low: float
    high: float
    step: float
    plan: float

    @property
    def whole(self) -> bool:
        return self.id in ("months", "refinance_month")


@dataclass(frozen=True, slots=True)
class Basis:
    """The pair as the plan has it, every path at its average rate."""

    home: HomeSpec
    #: The apartment's option and the market's, each with the mix its money is held in.
    beside: OptionSpec
    against: OptionSpec
    beside_terms: Terms
    against_terms: Terms
    #: The pair's first option is the apartment's.
    first: bool
    #: The apartment's end value less the market's as the pair itself ran, on the plan's paths.
    own: float
    #: The axes the plan has, by id.
    axes: dict[str, Axis]


@dataclass(frozen=True, slots=True)
class Moves:
    """What the card asks: the axes moved, as asked, and the parts that are on."""

    values: Mapping[str, float] = field(default_factory=dict[str, float])
    #: What the gains tax is charged on; None: each account's own.
    base: TaxBase | None = None
    refinance: bool = False
    surtax: bool = False


@dataclass(frozen=True, slots=True)
class Picked:
    """What the card shows: the plan's axes and those of the parts it adds, and the ones moved."""

    axes: dict[str, Axis]
    #: The moved axes alone, each inside its range.
    moved: dict[str, float]
    base: TaxBase | None

    def __getitem__(self, name: str) -> float:
        """An axis's value: the one it was moved to, or the plan's."""
        return self.moved.get(name, self.axes[name].plan)


def pick(basis: Basis, moves: Moves) -> Picked:
    """The card's inputs: the moved axes are held inside their ranges (one the plan does not have
    is left out), and the refinancing and the surtax bring axes of their own."""
    axes, values = dict(basis.axes), moves.values

    def add(name: str, low: float, high: float, step: float, start: float) -> None:
        axes[name] = Axis(name, low, high, step, start)

    def of(name: str) -> float:
        axis = axes[name]
        return min(max(values.get(name, axis.plan), axis.low), axis.high)

    # Another price has its own tax by the table, and an equity up to it.
    price, months = of("price"), round(of("months"))
    axes["purchase_tax"] = _purchase_tax(price, basis.home.plan)
    if "equity" in axes:
        equity = axes["equity"]
        axes["equity"] = replace(equity, high=price, plan=min(equity.plan, price))
    if moves.refinance and "loan_rate" in axes and months > 1:
        rate, middle = axes["loan_rate"], round(axes["months"].plan) // 24 * 12
        add("refinance_month", 1, months - 1, 1, min(max(middle, 1), months - 1))
        add("refinance_rate", 0.0, rate.high, rate.step, max(rate.plan - 0.01, 0.0))
        add("refinance_cost", 0.0, 0.05, 0.001, 0.005)
    if moves.surtax:
        add("income", 0.0, 2_000_000.0, 10_000.0, 0.0)
    return Picked(axes, {name: of(name) for name in values if name in axes}, moves.base)


def _asset_dividend(asset: AssetData, first: int, end: int) -> float:
    """The yearly dividend yield of an asset over the plan (what its prices pay and an assumed
    one)."""
    i = int(np.searchsorted(asset.days, first, side="left"))
    j = int(np.searchsorted(asset.days, end, side="right")) - 1
    if j <= i:
        return asset.dividend_yield
    years = float(asset.days[j] - asset.days[i]) / DAYS_PER_YEAR
    paid = float(asset.factor[j] / asset.factor[i]) ** (1.0 / years)
    return max(paid * (1.0 + asset.dividend_yield) - 1.0, 0.0)


def _dividends(account: Account, first: int, end: int) -> tuple[float, float]:
    """The mix's dividend yield, and the share of a dividend that is lost to tax."""
    total = sum(a.weight for a in account.assets)
    paid = [a.weight / total * _asset_dividend(a, first, end) for a in account.assets]
    lost = [max(account.taxes.dividend, a.withheld) for a in account.assets]
    whole = sum(paid)
    if whole <= 0.0:
        return 0.0, account.taxes.dividend
    return whole, sum(p * t for p, t in zip(paid, lost, strict=True)) / whole


def _held_rate(track: Schedule, months: int) -> float:
    """A track's average yearly rate over the months held, by the balance each ran on."""
    owed = (track.balance + track.principal)[:months]
    rates = track.rate[:months]
    return float(rates @ owed / owed.sum()) if owed.sum() > 0 else float(rates.mean())


def _around(axis: str, low: float, high: float, step: float, plan: float) -> Axis:
    """An axis whose range holds the plan's value too, off its edge (no rate reaches -100%)."""
    room = (high - low) / 10
    if plan < low:
        low = max(math.floor((plan - room) / step) * step, -0.99)
    if plan > high:
        high = math.ceil((plan + room) / step) * step
    return Axis(axis, low, high, step, plan)


def _purchase_tax(price: float, plan: HomePlan) -> Axis:
    """The purchase tax as one rate on the price, starting from what the plan's table takes."""
    paid = bracket_tax(price, plan.purchase_tax) / price
    return _around("purchase_tax", 0.0, 0.12, 0.001, paid)


def _axes(home: HomeSpec, terms: Terms, rates: Mapping[str, float]) -> dict[str, Axis]:
    """Every axis the plan has, in the order they are shown."""
    plan, fees, taxes = home.plan, terms.fees, terms.taxes
    owed = plan.price - plan.equity > 0.0 and len(plan.tracks) > 0
    rented = plan.rent_mode is not RentMode.NONE
    # Its range holds the market's return too: an apartment that grows like it can be asked.
    like = _around("appreciation", -0.05, 0.10, 0.001, rates["market"])
    rows: list[tuple[bool, str, float, float, float, float]] = [
        (True, "market", -0.05, 0.15, 0.001, rates["market"]),
        (True, "dividend", 0.0, 0.06, 0.001, rates["dividend"]),
        (True, "appreciation", like.low, like.high, 0.001, rates["appreciation"]),
        (owed, "loan_rate", 0.0, 0.10, 0.0005, rates["loan_rate"]),
        (True, "inflation", 0.0, 0.10, 0.001, rates["inflation"]),
        (rented and home.rent_growth == "fixed", "rent_growth", -0.02, 0.10, 0.001,
         home.rent_growth_rate),
        (True, "price", plan.price / 2, plan.price * 2, 10_000.0, plan.price),
        (owed, "equity", 0.0, plan.price, 10_000.0, plan.equity),
        (True, "months", min(12, plan.months), LONGEST, 1, plan.months),
        (rented, "rent", 0.0, max(plan.rent * 3, 10_000.0), 100.0, plan.rent),
        (plan.rent_mode is RentMode.RENT_OUT, "vacancy", 0.0, 0.5, 0.01, plan.vacancy),
        (True, "maintenance", 0.0, 0.03, 0.0005, plan.maintenance),
        (True, "selling", 0.0, 0.10, 0.001, plan.selling),
        (True, "gains_tax", 0.0, 0.5, 0.01, taxes.gains),
        (True, "dividend_tax", 0.0, 0.5, 0.01, rates["dividend_tax"]),
        (not plan.betterment.brackets, "betterment_tax", 0.0, 0.5, 0.01, plan.betterment.rate),
        (True, "deposit_fee", 0.0, 0.06, 0.0005, fees.deposit),
        (True, "management_fee", 0.0, 0.02, 0.0001, fees.management),
        (True, "monthly_fee", 0.0, 200.0, 1.0, fees.monthly),
        (True, "buy_fee", 0.0, 0.02, 0.0001, fees.buy),
        (True, "sell_fee", 0.0, 0.02, 0.0001, fees.sell),
    ]  # fmt: skip
    axes = {name: _around(name, *numbers) for has, name, *numbers in rows if has}
    return {**axes, "purchase_tax": _purchase_tax(plan.price, plan)}


def basis(spec: ScenarioSpec, macro: Macro) -> Basis:
    """The pair's start (see the module docstring); refused without exactly one apartment."""
    pair = spec.chosen
    if sum(o.home is not None for o in pair) != 1:
        raise PlanError("Constant rates need one apartment in the pair, against the market")
    held = [held_mixes(spec, [k]) for k in spec.pair]
    if not all(held):
        raise PlanError("Constant rates need an option with an asset mix: the market's return")
    x, y = (replace(o, account=mix[0]) for o, mix in zip(pair, held, strict=True))
    result = run(ScenarioSpec(x, y, spec.end, spec.inflation), macro)
    first = x.home is not None
    (beside, against), side = ((x, y), result.x) if first else ((y, x), result.y)
    assert beside.home and beside.account and against.account and side.home  # noqa: S101, PT018
    home, owned = side.home, beside.home
    start, end = int(result.days[0]), day_number(result.end)
    market = fan.mix_return(against.account.assets, start, end)
    if market is None:
        raise PlanError("The mix has no price on the plan's first day")
    dividend, lost = _dividends(against.account, start, end)
    plan = replace(owned.plan, tracks=_fixed(owned, home))
    loan = sum(t.amount for t in plan.tracks)
    rates = {
        "market": market,
        "dividend": dividend,
        "dividend_tax": lost,
        "inflation": fan.inflation_rate(result),
        "appreciation": float(home.value[-1] / home.value[0]) ** (12.0 / plan.months) - 1.0,
        "loan_rate": sum(t.amount * t.rate for t in plan.tracks) / loan if loan else 0.0,
    }

    def terms(account: Account) -> Terms:
        """The account's own, its tax at the end and on the dividends as they were."""
        _, taken = _dividends(account, start, end)
        ended = replace(account.taxes, dividend=taken, timing=TaxTiming.END, rebalance=False)
        return Terms(account.fees, ended)

    home_spec = replace(owned, plan=plan)
    mine = terms(against.account)
    return Basis(
        home=home_spec,
        beside=beside,
        against=against,
        beside_terms=terms(beside.account),
        against_terms=mine,
        first=first,
        own=(result.x.wealth - result.y.wealth) * (1 if first else -1),
        axes=_axes(home_spec, mine, rates),
    )


def _fixed(spec: HomeSpec, home: HomeResult) -> tuple[Track, ...]:
    """Every track at its average rate over the months held."""
    return tuple(
        replace(t, kind=RateKind.FIXED, rate=_held_rate(s, spec.plan.months))
        for t, s in zip(spec.plan.tracks, home.schedules, strict=True)
    )


def _month_of(start: date, day: date) -> int:
    """The month date nearest to ``day``, counted from ``start``."""
    k = (day.year - start.year) * 12 + day.month - start.month
    return min((k, k - 1, k + 1), key=lambda m: abs((add_months(start, m) - day).days))


Months = dict[int, float]


def _own(option: OptionSpec, inflation: float) -> list[Deposit]:
    """An option's own deposits, the linked ones at a constant inflation."""
    days = [day_number(d.day) for d in expand(option.one_off, option.recurring)]
    if not days:
        return []
    cpi = assumed_cpi(min(days), max(days), mu=inflation)
    return expand(option.one_off, option.recurring, cpi)


def _deposits(basis: Basis, inflation: float) -> tuple[Months, Months, Months]:
    """Each option's own deposits by month, and those of days that are not month dates (the
    larger of the two on each day): see ``Case.other_days``."""
    start = basis.home.plan.start
    by_day: list[dict[date, float]] = []
    for option in (basis.beside, basis.against):
        found: dict[date, float] = {}
        for d in _own(option, inflation):
            found[d.day] = found.get(d.day, 0.0) + d.amount
        by_day.append(found)
    on: tuple[Months, Months] = ({}, {})
    other: Months = {}
    for day in sorted({*by_day[0], *by_day[1]}):
        month = _month_of(start, day)
        if add_months(start, month) == day:
            for months, found in zip(on, by_day, strict=True):
                months[month] = months.get(month, 0.0) + found.get(day, 0.0)
        else:
            most = max(found.get(day, 0.0) for found in by_day)
            other[month] = other.get(month, 0.0) + most
    return on[0], on[1], other


def case(basis: Basis, picked: Picked) -> Case:
    """The model's case at the card's inputs."""
    axes, moved = picked.axes, picked.moved
    spec, plan = basis.home, basis.home.plan

    def of(name: str, otherwise: float = 0.0) -> float:
        return picked[name] if name in axes else otherwise

    price = picked["price"]
    equity = min(of("equity", price), price)
    borrowed = sum(t.amount for t in plan.tracks)
    scale = (price - equity) / borrowed if borrowed else 0.0
    shift = picked["loan_rate"] - axes["loan_rate"].plan if "loan_rate" in axes else 0.0
    home = replace(
        plan,
        price=price,
        equity=equity,
        months=round(picked["months"]),
        tracks=tuple(
            replace(t, amount=t.amount * scale, rate=max(t.rate + shift, 0.0)) for t in plan.tracks
        ),
        purchase_tax=(Bracket(None, moved["purchase_tax"]),)
        if "purchase_tax" in moved
        else plan.purchase_tax,
        rent=of("rent"),
        vacancy=of("vacancy"),
        maintenance=picked["maintenance"],
        selling=picked["selling"],
        betterment=replace(plan.betterment, rate=of("betterment_tax", plan.betterment.rate)),
    )
    inflation, appreciation = picked["inflation"], picked["appreciation"]
    own, against, other = _deposits(basis, inflation)
    refinance = None
    if "refinance_month" in axes:
        refinance = Refinance(
            round(picked["refinance_month"]),
            picked["refinance_rate"] - picked["loan_rate"],
            picked["refinance_cost"],
        )
    return Case(
        home=home,
        appreciation=appreciation,
        inflation=inflation,
        rent_growth={
            "cpi": inflation,
            "value": appreciation,
            "fixed": of("rent_growth"),
        }[spec.rent_growth],
        market=picked["market"],
        dividend=picked["dividend"],
        beside=_terms(basis.beside_terms, picked),
        against=_terms(basis.against_terms, picked),
        beside_deposits=own,
        against_deposits=against,
        other_days=other,
        refinance=refinance,
        income=picked["income"] if "income" in axes else None,
    )


#: The axes that set a field of both accounts' ``Fees``, and of their ``Taxes``.
FEE_AXES = {
    "deposit_fee": "deposit",
    "management_fee": "management",
    "monthly_fee": "monthly",
    "buy_fee": "buy",
    "sell_fee": "sell",
}
TAX_AXES = {"gains_tax": "gains", "dividend_tax": "dividend"}


def _terms(own: Terms, picked: Picked) -> Terms:
    """An option's account terms with the fees and the taxes that were moved. The axis shows the
    market option's; another account's own value moves by the same factor (by the same amount from
    zero) up to the axis's end, so an account like it stays like it and zero is zero for both."""

    def to(name: str, mine: float) -> float:
        axis, value = picked.axes[name], picked[name]
        if name in picked.moved and value == 0.0:
            return 0.0
        there = mine * value / axis.plan if axis.plan > 0.0 else mine + value
        return min(there, max(mine, axis.high))

    fees, taxes = own.fees, own.taxes
    return Terms(
        replace(fees, **{f: to(axis, getattr(fees, f)) for axis, f in FEE_AXES.items()}),
        replace(
            replace(taxes, **{f: to(axis, getattr(taxes, f)) for axis, f in TAX_AXES.items()}),
            base=picked.base or taxes.base,
        ),
    )


def engine_difference(basis: Basis, of: Case, macro: Macro) -> float:
    """The apartment's end value less the market's on Compare's own engine, at the case's rates
    (without its refinancing and surtax, which the engine does not have): what counting days
    instead of equal months changes."""
    end = add_months(of.home.start, of.home.months)
    beside, against = (
        [d for d in _own(option, of.inflation) if d.day < end]
        for option in (basis.beside, basis.against)
    )
    first = min([of.home.start, *(d.day for d in (*beside, *against))])
    price = (1.0 + of.market) / (1.0 + of.dividend) - 1.0
    asset = growing_asset(price, day_number(first), day_number(end))
    asset = replace(asset, dividend_yield=of.dividend)

    def account(terms: Terms) -> Account:
        return Account([asset], terms.fees, terms.taxes)

    home = replace(
        basis.home,
        plan=of.home,
        value_mode="assumed",
        value_mean=of.appreciation,
        value_sd=0.0,
        value_seed=None,
        rates_mode="assumed",
        rent_growth_rate=of.rent_growth,
    )
    spec = ScenarioSpec(
        OptionSpec(home, account(of.beside), beside),
        OptionSpec(None, account(of.against), against),
        end,
        InflationSpec(mode="assumed", mean=of.inflation),
    )
    return difference(spec, macro, Change())


@dataclass(frozen=True, slots=True)
class Curve:
    """The apartment less the market along one axis, and who leads on each stretch of it (1: the
    apartment). On a whole-month axis a stretch starts on its first month."""

    points: list[tuple[float, float]]
    leads: list[study.Lead]


def curve(basis: Basis, moves: Moves, name: str) -> Curve:
    """The answer along one axis, every other input as asked: each point is what the card shows
    when the axis is moved there."""
    picked = pick(basis, moves)
    axis = picked.axes[name]

    def at(value: float) -> float:
        v = math.floor(value + 0.5) if axis.whole else value
        # The value now is not a move of it: another account's own fee stays.
        now = v == picked[name]
        there = picked if now else pick(basis, replace(moves, values={**moves.values, name: v}))
        return run_case(case(basis, there)).difference

    grid = np.linspace(axis.low, axis.high, POINTS)
    points = sorted({*(np.round(grid) if axis.whole else grid).tolist(), picked[name]})
    values = {v: at(v) for v in points}
    tolerance = 0.01 if axis.whole else 1e-7 * (axis.high - axis.low)
    found = study.leads(at, points, tolerance, values)
    if axis.whole:  # the edge is between two months: the stretch starts on the later one
        found = [replace(s, low=math.ceil(s.low), high=math.ceil(s.high)) for s in found]
    return Curve(points=list(values.items()), leads=found)
