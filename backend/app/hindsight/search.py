"""The search a plan's limits call for (MX4, ADR 0283).

Each limit has the strongest method that holds it: ``route.find`` with none of them, and ``split``,
``account``, ``subset``, ``free``, ``kept`` and ``mix`` for the others. Every answer is a ``Route``
the replay carries out, with the sum no plan under the same limits can pass where one is known.

Two limits may ask of the same money two different things, or need a search that no method here
holds: ``CLASHES`` says which pairs those are and what to change, and nothing is dropped silently.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
from math import ceil, floor

import numpy as np

from app.hindsight.account import bound_switches, choices_of, solve_switches
from app.hindsight.dates import nodes
from app.hindsight.free import TRIES, regular, solve_free, solve_held
from app.hindsight.kept import solve_kept
from app.hindsight.mix import best_shares, held_to, leaves, world
from app.hindsight.route import Route, find
from app.hindsight.spec import Limit, Limits, Plan, Rhythm
from app.hindsight.split import solve_split, solve_standing
from app.hindsight.subset import solve_subset
from app.hindsight.table import Choices, Table, follow, table
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import PlanError

Tick = Callable[[float], None]
#: More stocks than this are a whole index: no weights are searched or kept for so many.
MANY_STOCKS = 60
#: A percent this close to a whole one is it.
NEAR = 1e-6


@dataclass(frozen=True, slots=True)
class Clash:
    """Two limits that do not go together, and why."""

    one: Limit
    other: Limit
    why: str


_WHOLE = "A switch moves the whole account"
_APART = "The best days are searched with all the money in one stock"
_SHARES = "The weights already say where the money is"
#: Every pair that is refused.
CLASHES = (
    Clash("switches", "range", f"{_WHOLE}, so the money cannot be split"),
    Clash("switches", "kept", f"{_WHOLE}, so the money cannot be split"),
    Clash("switches", "shares", f"{_WHOLE}, so the money cannot be split"),
    Clash("switches", "stocks", "The number of switches already limits the stocks"),
    Clash("switches", "standing", f"{_WHOLE}, and a standing order adds to one stock"),
    Clash("switches", "apart", "The days already limit the switches"),
    Clash("switches", "invested", f"{_WHOLE}, and one of them may be to cash"),
    Clash("switches", "holding", f"{_WHOLE}, whenever each part of it was bought"),
    Clash("stocks", "kept", "A range of the whole account is not searched by groups of stocks"),
    Clash("stocks", "shares", _SHARES),
    Clash("stocks", "least", "A stock that must be in every purchase is one of the few"),
    Clash("stocks", "invested", "A few stocks are chosen by what each leaves, cash beside them"),
    Clash("stocks", "standing", "A standing order is searched over all the stocks"),
    Clash("stocks", "apart", "The best days are searched over all the stocks"),
    Clash("standing", "range", "A standing order buys one stock"),
    Clash("standing", "kept", "A standing order buys one stock"),
    Clash("standing", "shares", "A standing order buys one stock"),
    Clash("standing", "apart", "A standing order buys on every deposit's day"),
    Clash("standing", "invested", "A standing order may wait in cash"),
    Clash("apart", "range", _APART),
    Clash("apart", "kept", _APART),
    Clash("apart", "shares", _APART),
    Clash("apart", "invested", "The money waits in cash for the best days"),
    Clash("apart", "holding", "A stock is held from one day of trade to another"),
    Clash("shares", "invested", _SHARES),
    Clash("shares", "holding", "The weights say when a stock is sold"),
    Clash("kept", "holding", "The range says when a stock is sold"),
)


def limits_on(plan: Plan) -> set[Limit]:
    """The limits a plan has, by kind."""
    x = plan.limits
    on: dict[Limit, bool] = {
        "switches": x.switches is not None,
        "stocks": x.stocks > 0,
        "standing": x.standing,
        "apart": x.apart > 0,
        "invested": x.invested,
        "holding": plan.least_months > 0 or plan.most_months > 0,
        "range": x.split == "range" and x.keep != "always",
        "kept": x.split == "range" and x.keep == "always",
        "least": x.split == "range" and any(x.least),
        "shares": x.split in ("fixed", "best"),
    }
    return {name for name, there in on.items() if there}


def check(plan: Plan) -> None:
    """Refuse limits that clash, and shares that cannot be."""
    x, on = plan.limits, limits_on(plan)
    for clash in CLASHES:
        if {clash.one, clash.other} <= on:
            raise PlanError(f"{clash.why}: change one of the two limits")
    if x.split == "one":
        return
    if x.split == "range" and x.keep == "band":
        raise PlanError("A range is a band already: keep it always, or by each purchase")
    count = len(plan.assets)
    if count > MANY_STOCKS:
        raise PlanError(
            f"Weights are for at most {MANY_STOCKS} stocks: put all the money in the best stock"
        )
    if len(x.least) != count or (x.split != "fixed" and len(x.most) != count):
        raise PlanError("Every stock needs its weight")
    if any(not 0.0 <= v <= 1.0 for v in (*x.least, *x.most)):
        raise PlanError("A weight is between 0% and 100%")
    if sum(x.least) > 1.0 + 1e-9:
        raise PlanError("The weights are more than 100% together")
    if x.split != "fixed" and any(a > b for a, b in zip(x.least, x.most, strict=True)):
        raise PlanError("A stock's least weight is above its most")


def search(plan: Plan, cpi: CpiPath, tick: Tick) -> Route:
    """The route that leaves the most under every limit of ``plan``."""
    check(plan)
    x = plan.limits
    if x.split in ("fixed", "best"):
        return _shares(plan, cpi, tick)
    if x.split == "range" and x.keep == "always":
        return _kept(plan, cpi, tick)
    if x.apart:
        return _apart(plan, cpi, tick)
    if x.standing:
        return _standing(plan, cpi)
    return _by_purchase(plan, cpi, tick) if x.any else find(plan, cpi)


def _by_purchase(plan: Plan, cpi: CpiPath, tick: Tick) -> Route:
    """At most so many switches; or each purchase inside a range, with no cash, or among a few
    stocks."""
    x, count, at = plan.limits, len(plan.assets), nodes(plan)
    t = table(plan, at, cpi)
    if x.switches is not None:
        most = min(x.switches, len(t.sells) - 1)  # a switch a day at most
        _, stretches = solve_switches(t, at.money, most)
        bound = bound_switches(t, at.money, most, tick)
        if bound is None:
            bound = find(replace(plan, limits=Limits()), cpi, at).bound
        return follow(t, plan, at, choices_of(t, stretches), bound)
    least, most = np.zeros(count), np.ones(count)
    if x.split == "range":
        least, most = np.array(x.least), np.array(x.most)
    # The bound pays no conversion fee.
    free, bound = replace(t, keep=1.0), None
    group = [*range(count)]
    if 0 < x.stocks < count:
        group, bound = solve_subset(t, at.money, x.stocks, most, tick)
        if bound is not None and t.keep < 1.0:
            bound = solve_subset(free, at.money, x.stocks, most, tick)[1]
    if bound is None:
        high = solve_split(free, least, most, invested=x.invested, refunds=True)
        bound = float(at.money @ high.shekels)
    chosen = np.zeros(count)
    chosen[group] = most[group]
    return follow(t, plan, at, solve_split(t, least, chosen, invested=x.invested), bound)


def _standing(plan: Plan, cpi: CpiPath) -> Route:
    """What arrives between two buying days buys what the last of them chose for it."""
    decided = nodes(plan)
    at = nodes(replace(plan, buy=replace(plan.buy, deposits=True)))
    days = decided.days[decided.buys]
    ends = {*days.tolist(), int(at.days[-1])}
    if not {*at.days[at.sells[at.free]].tolist()} <= ends:
        raise PlanError(
            "With a standing order a stock is sold on a buying day: let it switch no more often "
            "than it buys, and from the same month"
        )
    # A holding from a decision is measured from its date, not from that of a deposit on that day.
    named = dict(zip(days.tolist(), decided.buys_for.tolist(), strict=True))
    since = [
        named.get(d, x)
        for d, x in zip(at.days[at.buys].tolist(), at.buys_for.tolist(), strict=True)
    ]
    at = replace(at, buys_for=np.array(since, dtype=np.int64))
    t = table(plan, at, cpi)
    on = np.isin(at.days[at.buys], days)
    choices = solve_standing(t, on, at.money)
    free = replace(t, keep=1.0)
    if at.free.all():
        high = solve_standing(free, on, at.money, refunds=True)
    else:  # what a stock that stops trading leaves is in no period's choice: every day by itself
        none, whole = np.zeros(len(plan.assets)), np.ones(len(plan.assets))
        high = solve_split(free, none, whole, refunds=True)
    return follow(t, plan, at, choices, float(at.money @ high.shekels))


class Monthly:
    """A plan whose days of trade are among the first trading days of the months, and its own first
    day; the months between two of them are counted by the month."""

    def __init__(self, plan: Plan, cpi: CpiPath) -> None:
        monthly = Rhythm(1, 1)
        self.never = plan.switch.every == 0 and not plan.switch.deposits
        switch = Rhythm(0) if self.never else monthly
        self.plan = replace(plan, limits=Limits(), buy=monthly, switch=switch)
        self.cpi = cpi
        at = nodes(self.plan)
        named = [EPOCH + timedelta(days=int(d)) for d in at.buys_for]
        firsts = np.array([day_number(d.replace(day=1)) for d in named], dtype=np.int64)
        self.at = replace(at, buys_for=firsts)
        self.table = table(self.plan, self.at, cpi)
        after = [day_number(add_months(d.replace(day=1), plan.limits.apart)) for d in named]
        #: ``[i, j]``: purchase date j may follow date i.
        self.far = firsts >= np.array(after)[:, None]
        # Sold whatever the days are: at the end, and a stock on its last bar.
        days = at.days[at.sells]
        lasts = [int(a.days[-1]) for a in plan.assets]
        self.always = np.isin(days, lasts) | (days == at.days[-1])

    def on(self, rows: list[int]) -> Table:
        """With some of the purchase dates alone."""
        t = self.table
        buys = np.zeros(len(t.buys), dtype=bool)
        buys[rows] = True
        return t.only(buys=buys, sells=self.always | np.isin(t.sells, t.buys[rows]))

    def solved(self, rows: list[int]) -> tuple[Table, Choices]:
        t, count = self.on(rows), len(self.plan.assets)
        return t, solve_split(t, np.zeros(count), np.ones(count))

    def route(self, rows: list[int], bound: float | None) -> Route:
        t, choices = self.solved(rows)
        return follow(t, self.plan, self.at, choices, bound)


def calendar(plan: Plan, cpi: CpiPath) -> Route:
    """The best route with a trade on every ``apart``-th month from the first deposit's."""
    monthly = Monthly(plan, cpi)
    return monthly.route(regular(monthly.far, 0), None)


def _apart(plan: Plan, cpi: CpiPath, tick: Tick) -> Route:
    """The best days of trade."""
    monthly = Monthly(plan, cpi)
    money, tried = monthly.at.money, 0

    def left(rows: list[int]) -> float:
        nonlocal tried
        tried += 1
        tick(min(tried / TRIES, 1.0))
        return float(money @ monthly.solved(rows)[1].shekels)

    if monthly.never and (monthly.table.sells[:-1] <= monthly.table.buys[0]).all():
        best, bound = solve_held(monthly.table, money, monthly.far)
        return monthly.route(best.rows, bound)
    # In the bound each shekel is on its own days.
    least = 0 if monthly.never else plan.limits.apart
    high = find(replace(monthly.plan, least_months=least), cpi, monthly.at)
    return monthly.route(solve_free(monthly.far, left).rows, high.bound)


def _kept(plan: Plan, cpi: CpiPath, tick: Tick) -> Route:
    """A range the whole account is kept in."""
    at, x = nodes(plan), plan.limits
    w, t = world(plan, at, cpi), table(plan, at, cpi)
    kept = solve_kept(
        w, np.array(x.least), np.array(x.most), invested=x.invested, credit=t.credit,
        later=t.later, tick=tick,
    )  # fmt: skip
    orders, targets = held_to(w, plan, kept.shares, "range")
    return Route(_deposited(plan), kept.left, kept.bound, [], orders, True, targets)


def _shares(plan: Plan, cpi: CpiPath, tick: Tick) -> Route:
    """The same shares all along: given, or the best found."""
    at, x = nodes(plan), plan.limits
    w = world(plan, at, cpi)
    if x.split == "fixed":
        shares = np.array([*x.least, 1.0 - sum(x.least)])
        left = float(leaves(w, shares[None, None], x.keep, x.band)[0])
    else:
        # Whole percents inside the range.
        least = np.array([*(ceil(100 * v - NEAR) for v in x.least), 0], dtype=np.int64)
        most = np.array([*(floor(100 * v + NEAR) for v in x.most), 100], dtype=np.int64)
        if least.sum() > 100 or (least > most).any():  # noqa: PLR2004 - the whole
            raise PlanError("The best weights are in whole percents, and none fit these ranges")
        found, left = best_shares(w, least, most, x.keep, x.band, tick)
        shares = found / 100.0
    orders, targets = held_to(w, plan, shares[None], x.keep, x.band)
    weights = tuple(shares.tolist())
    return Route(_deposited(plan), left, None, [], orders, True, targets, weights)


def _deposited(plan: Plan) -> float:
    return sum(d.amount for d in plan.deposits)
