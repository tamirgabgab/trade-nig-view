r"""What a plan's answer is made of (MX5, ADR 0284): the same plan searched and run again with one
thing changed, a row for each.

**The ladder** adds one thing known in advance at a time: an equal split, the one best stock, the
best stock for each deposit, and switches on the plan's calendar. Every rung buys on each deposit's
own day and has no limits, so that a rung allows whatever the one before it does; a plan that waits
for January could end under an equal split, and would say nothing about what was known. What the
rung before it left is therefore a floor: where the losses the search leaves out make the found
route a little worse, the earlier one is kept. The one stock alone may end under the equal split,
which holds stocks that join later: one stock for all the money is not a split of it.

**How often:** both rhythms at every 24, 12, 6, 3 and 1 months, from every calendar month there is,
with switches and never sold, under the plan's own limits and still
on the deposits' days if it decides on them. The heavy searches (``heavy``) run from
the plan's own month alone, and a plan of the best days has no months: its spacing changes.

**What each input costs:** the plan searched again without it, so the route may change and the
differences do not add up. A cost or a limit only takes: the plan's own route is still allowed
without it, and is a floor too. A standing order is not a limit but other days to buy on, and the
dollar moves both ways: these have no floor. The best days have the calendar beside them already.

**The same sum put in another way:** once, or evenly every 1, 3, 6 or 12 months from the first
deposit until the end.

**When to deposit** (MX6, ADR 0285): the same sums, each on its best day until the next one comes,
and all of them on the one best day (``timing``). Those buy on the day the money arrives, so the
plan that does so on its own days stands between. The days are no proof of the most, so the plan's
own are a floor. The best days of trade leave nothing to a deposit's day: such a plan is alone.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from math import comb
from typing import Literal

from app.hindsight.replay import Replay, replay
from app.hindsight.route import Route
from app.hindsight.search import MANY_STOCKS, search
from app.hindsight.spec import Limits, Plan, Rhythm
from app.hindsight.split import even_split
from app.hindsight.timing import Rate, best_days, in_shekels
from app.planner.capital_gains import LossRules
from app.planner.deposits import Deposit, add_months
from app.planner.inflation import CpiPath

Tick = Callable[[float], None]
#: Months between two decisions, and between two deposits, that are set beside each other.
RHYTHMS = (24, 12, 6, 3, 1)
SCHEDULES = (12, 6, 3, 1)
#: A day's money split otherwise by no more than this is the same split.
SPLIT = 0.005
#: From so many groups of stocks on, picking the best one takes long.
MANY = 1000

Input = Literal[
    "plan", "deposit_fee", "commissions", "management", "monthly", "conversion", "whole_shares",
    "surtax", "taxes", "all_costs", "dollar", "split", "switches", "stocks", "standing", "invested",
    "holding",
]  # fmt: skip


@dataclass(frozen=True, slots=True)
class Row:
    """One run of the plan with something changed."""

    #: What it is: a rung, the months between decisions or deposits (0: once), or an ``Input``.
    key: str
    done: Replay
    #: The calendar month decisions fall in (None: it has none).
    month: int | None = None
    #: Whether stocks may be switched.
    switches: bool = True
    #: Whether something else was bought or sold than in the plan itself.
    changed: bool = False


def _run(plan: Plan, cpi: CpiPath, tick: Tick) -> tuple[Route, Replay]:
    route = search(plan, cpi, tick)
    return route, replay(plan, route.orders, cpi, targets=route.targets)


def _parts(tick: Tick, count: int) -> Iterator[Tick]:
    """A tick for each of ``count`` equal parts of the work; a stop is heard as one starts."""
    for k in range(count):
        tick(k / count)
        yield lambda done, k=k: tick((k + done) / count)


def heavy(plan: Plan) -> bool:
    """Whether a search of ``plan`` takes seconds: it tries plan after plan."""
    x = plan.limits
    kept = x.split == "range" and x.keep == "always"
    groups = x.stocks > 0 and comb(len(plan.assets), x.stocks) > MANY
    return x.split == "best" or kept or groups or len(plan.assets) > MANY_STOCKS


def _free(plan: Plan) -> Plan:
    return replace(plan, limits=Limits(), least_months=0, most_months=0)


def on_deposits(plan: Plan) -> Plan:
    """The plan with no limits, all of its money bought on the day it comes, and its own calendar of
    switches: what the ladder ends with, and what a way that knows nothing is held against."""
    calendar = plan.switch
    if plan.limits.apart and calendar.every:
        calendar = Rhythm(plan.limits.apart, None)
    never = not (calendar.every or calendar.deposits)
    buy = Rhythm(0, None, deposits=True) if never else replace(calendar, deposits=True)
    return replace(_free(plan), buy=buy, switch=Rhythm(0) if never else calendar)


def switching(plan: Plan) -> bool:
    return plan.switch.every > 0 or plan.switch.deposits


def ladder(plan: Plan, cpi: CpiPath, tick: Tick) -> list[Row]:
    top = on_deposits(plan)
    held = replace(top, buy=Rhythm(0, None, deposits=True), switch=Rhythm(0))
    rungs = [
        ("one_stock", replace(held, limits=Limits(stocks=1))),
        ("each_deposit", held),
    ]
    if switching(top):
        rungs.append(("switches", top))
    ticks = _parts(tick, len(rungs) + 1)
    next(ticks)
    rows = [Row("equal", replay(held, even_split(held), cpi))]
    for (key, rung), part in zip(rungs, ticks, strict=True):
        done = _run(rung, cpi, part)[1]
        if key != "one_stock":
            done = max(done, *(x.done for x in rows), key=lambda x: x.final)
        rows.append(Row(key, done))
    return rows


def often(plan: Plan, cpi: CpiPath, tick: Tick) -> list[Row]:
    rows: list[tuple[int, int | None, bool, Plan]] = []
    for switches in (True, False):
        for every in RHYTHMS:
            if plan.limits.apart:
                spaced = replace(plan, limits=replace(plan.limits, apart=every))
                switch = plan.switch if plan.switch.every else Rhythm(12)
                rows.append(
                    (every, None, switches,
                     replace(spaced, switch=switch if switches else Rhythm(0)))
                )  # fmt: skip
                continue
            months = [plan.buy.month] if heavy(plan) else [*range(1, min(every, 12) + 1)]
            for month in months:
                # A plan that also decides on each deposit's day goes on doing so.
                buy = Rhythm(every, month, plan.buy.deposits)
                switch = Rhythm(every, month, plan.switch.deposits) if switches else Rhythm(0)
                rows.append((every, month, switches, replace(plan, buy=buy, switch=switch)))
    return [
        Row(str(every), _run(there, cpi, part)[1], month, switches)
        for (every, month, switches, there), part in zip(rows, _parts(tick, len(rows)), strict=True)
    ]


def _cheaper(plan: Plan) -> list[tuple[Input, Plan]]:
    """The plan without each cost and each limit it has."""
    fees, x = plan.fees, plan.limits
    taxes = replace(plan.taxes, gains=0.0, dividend=0.0, losses=LossRules(set_off=False))
    untaxed = replace(plan, taxes=taxes, cash=replace(plan.cash, deposit=False), surtax=None)
    costs: list[tuple[Input, bool, Plan]] = [
        ("deposit_fee", fees.deposit > 0, replace(plan, fees=replace(fees, deposit=0.0))),
        ("commissions", fees.buy > 0 or fees.sell > 0 or plan.least_commission > 0,
         replace(plan, fees=replace(fees, buy=0.0, sell=0.0), least_commission=0.0)),
        ("management", fees.management > 0, replace(plan, fees=replace(fees, management=0.0))),
        ("monthly", fees.monthly > 0, replace(plan, fees=replace(fees, monthly=0.0))),
        ("conversion", plan.conversion > 0, replace(plan, conversion=0.0)),
        ("whole_shares", plan.whole_shares, replace(plan, whole_shares=False)),
        ("surtax", plan.surtax is not None, replace(plan, surtax=None)),
        ("taxes", plan.taxes.gains > 0 or plan.taxes.dividend > 0, untaxed),
        ("split", x.split != "one", replace(plan, limits=replace(x, split="one"))),
        ("switches", x.switches is not None, replace(plan, limits=replace(x, switches=None))),
        ("stocks", x.stocks > 0, replace(plan, limits=replace(x, stocks=0))),
        ("standing", x.standing, replace(plan, limits=replace(x, standing=False))),
        ("invested", x.invested, replace(plan, limits=replace(x, invested=False))),
        ("holding", plan.least_months > 0 or plan.most_months > 0,
         replace(plan, least_months=0, most_months=0)),
    ]  # fmt: skip
    out: list[tuple[Input, Plan]] = [(name, there) for name, on, there in costs if on]
    money = {"deposit_fee", "commissions", "management", "monthly", "conversion", "whole_shares"}
    if sum(name in money or name == "taxes" for name, _ in out) > 1:
        none = replace(fees, deposit=0.0, buy=0.0, sell=0.0, management=0.0, monthly=0.0)
        bare = replace(untaxed, fees=none, least_commission=0.0, conversion=0.0, whole_shares=False)
        out.append(("all_costs", bare))
    return out


def costs(plan: Plan, cpi: CpiPath, tick: Tick, *, undollared: Plan | None = None) -> list[Row]:
    """The plan itself, then without each input; ``undollared``: without the dollar's moves."""
    others = _cheaper(plan)
    if undollared is not None:
        others.append(("dollar", undollared))
    ticks = _parts(tick, len(others) + 1)
    route, own = _run(plan, cpi, next(ticks))
    rows = [Row("plan", own)]
    for (name, there), part in zip(others, ticks, strict=True):
        found, done = _run(there, cpi, part)
        changed = _changed(found, done, route, own)
        if name not in ("dollar", "standing") and done.final < own.final:
            done, changed = replay(there, route.orders, cpi, targets=route.targets), False
        rows.append(Row(name, done, changed=changed))
    return rows


def _changed(found: Route, done: Replay, route: Route, own: Replay) -> bool:
    """Whether something else was bought, or kept until another day, or in another split."""
    if route.targets or found.targets:
        return _weights(found) != _weights(route)
    (now, room), (then, more) = _split(done), _split(own)
    return any(
        abs(now.get(key, 0.0) - then.get(key, 0.0)) > SPLIT + max(room, more)
        for key in now.keys() | then.keys()
    )


def _weights(route: Route) -> set[tuple[int, int, int]]:
    """The weights held on each day, in whole percents."""
    return {(t.day, a, round(100 * w)) for t in route.targets for a, w in enumerate(t.weights) if w}


def _split(done: Replay) -> tuple[dict[tuple[int, int, int], float], float]:
    """Each stock's part of what a day bought, by the day it is kept until, and by how much whole
    shares may move one: each stock's own by a share, and the day's sum by one a stock."""
    bought = [x for x in done.actions if x.kind == "buy"]
    spent = dict.fromkeys((x.day for x in bought), 0.0)
    parts = {(x.day, x.asset, x.until): 0.0 for x in bought}
    for x in bought:
        spent[x.day] += x.amount
        parts[x.day, x.asset, x.until] += x.amount
    room = 0.0
    if all(x.units == round(x.units) for x in bought):
        many = Counter(x.day for x in bought)
        shares = ((1 + many[x.day]) * x.amount / x.units / spent[x.day] for x in bought)
        room = max(shares, default=0.0)
    return {key: part / spent[key[0]] for key, part in parts.items()}, room


def schedules(plan: Plan, cpi: CpiPath, tick: Tick) -> list[Row]:
    total = sum(d.amount for d in plan.deposits)
    first = min(d.day for d in plan.deposits)
    plans = [(0, [Deposit(first, total)])]
    for every in SCHEDULES:
        days = [first]
        while (day := add_months(first, len(days) * every)) < plan.end:
            days.append(day)
        if len(days) > 1:
            plans.append((every, [Deposit(d, total / len(days)) for d in days]))
    return [
        Row(str(every), _run(replace(plan, deposits=deposits), cpi, part)[1])
        for (every, deposits), part in zip(plans, _parts(tick, len(plans)), strict=True)
    ]


def timing(plan: Plan, cpi: CpiPath, tick: Tick, rate: Rate = in_shekels) -> list[Row]:
    if plan.limits.apart:
        return [Row("yours", _run(plan, cpi, tick)[1])]
    # A standing order buys on every deposit's day already.
    now = plan.limits.standing or plan.buy.deposits
    ready = plan if now else replace(plan, buy=replace(plan.buy, deposits=True))
    each, one = best_days(ready, cpi, rate)
    first = plan.counted_from or min(d.day for d in plan.deposits)
    ticks = _parts(tick, 4)
    rows = [Row("yours", _run(plan, cpi, next(ticks))[1])]
    if not now:
        done = _run(ready, cpi, next(ticks))[1]
        rows.append(Row("on_the_day", max(done, rows[0].done, key=lambda x: x.final)))
    own = rows[-1].done
    for (key, deposits), part in zip([("each_best", each), ("one_best", one)], ticks, strict=False):
        done = _run(replace(ready, deposits=deposits, counted_from=first), cpi, part)[1]
        rows.append(Row(key, max(done, own, key=lambda x: x.final)))
    return rows
