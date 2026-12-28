r"""A plan's money in a study fund first (MX9, ADR 0288): a calendar year's deposits go into the
fund up to its ceiling, first come first in, and what is above it into the account.

**In the fund** nothing is taxed on the way: a sale, a dividend (but for the tax withheld abroad),
or what cash earns. At the end, six years after its first deposit, what is within the ceiling is
exempt (``vehicles.FACTS``). So a leg is only the ratio of two prices less the commissions, no sale
ties another, and the search's answer in it is exact. The fund takes its own fees in the place of
the account's, and its trades pay the account's commissions.

Money that waits in the fund pays its fee too, whatever it earns: it cannot step out.

Each of the two is searched and run by itself under the plan's own rhythms and limits, and the two
accounts together are the day-by-day sum (:func:`together`). A plan that decides with every deposit
does so in both, whichever of the two a deposit goes to (``Plan.moved``). The account's first
deposit above the ceiling may come later than the plan's first; a millionth of a shekel (``MARK``)
on the plan's first day keeps its days of decision, and a standing order's first choice, the plan's
own.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from app.hindsight.replay import Replay, replay
from app.hindsight.route import Route
from app.hindsight.search import search
from app.hindsight.spec import Plan
from app.planner.deposits import Deposit
from app.planner.inflation import CpiPath
from app.planner.market import PlanError
from app.planner.vehicles import Vehicle, split

Tick = Callable[[float], None]
#: Shekels put into the account on the plan's first day (the module docstring).
MARK = 1e-6


@dataclass(frozen=True, slots=True)
class Funded:
    #: The fund's own plan, its route and its account.
    plan: Plan
    route: Route
    fund: Replay
    #: The account with what is above the ceilings; None: nothing is.
    rest: Replay | None
    both: Replay


def funded(
    plan: Plan, cpi: CpiPath, vehicle: Vehicle, ceilings: dict[int, float], tick: Tick
) -> Funded:
    """``plan`` with a study fund of ``vehicle``'s fees and these yearly ``ceilings``."""
    within, above = split(plan.deposits, ceilings)
    if not within:
        raise PlanError("The fund's ceiling has no room for a deposit")
    inside = replace(
        plan.moved([d for _, d in within]), surtax=None,
        fees=replace(
            plan.fees, deposit=vehicle.deposit_fee, management=vehicle.management, monthly=0.0
        ),
        taxes=replace(plan.taxes, gains=0.0, dividend=0.0),
        cash=replace(plan.cash, deposit=False, managed=True, locked=True),
    )  # fmt: skip
    route = search(inside, cpi, lambda done: tick(0.4 * done))
    fund = replay(inside, route.orders, cpi, targets=route.targets)
    tick(0.5)
    if not above:
        return Funded(inside, route, fund, None, fund)
    mark = Deposit(min(d.day for d in plan.deposits), MARK)
    outside = plan.moved([mark, *(d for _, d in above)])
    other = search(outside, cpi, lambda done: tick(0.5 + 0.4 * done))
    rest = replay(outside, other.orders, cpi, targets=other.targets)
    return Funded(inside, route, fund, rest, together(fund, rest))


def together(one: Replay, other: Replay) -> Replay:
    """Two accounts of the same days, as one."""
    return Replay(
        days=one.days,
        net=one.net + other.net,
        before=one.before + other.before,
        values=one.values + other.values,
        deposits=one.deposits + other.deposits,
        actions=sorted([*one.actions, *other.actions], key=lambda x: x.day),
        steps={name: x + other.steps[name] for name, x in one.steps.items()},
        final=one.final + other.final,
    )
