r"""When to deposit (MX6, ADR 0285): the same sums, each put in on the best day it could have been.

A shekel put in on day :math:`d` that buys on that day is worth at the end

.. math::
    V(d) = \max\big(\max_{a \text{ in shekels},\, j} M_a(d, j) f_j,\;
        (1 - \kappa) \max_{a \text{ in dollars},\, j} M_a(d, j) h_j\big)

with the legs :math:`M` and the values :math:`f, h` of ``route`` on the plan's own dates: after the
first purchase it is the plan's calendar again, counted from the plan's own first day wherever the
deposits go (``Plan.counted_from``). Cash is no reason to wait inside the plan, so the
days differ only because the money **buys on the day it arrives**; a plan whose money waits for a
calendar would leave the most with everything put in on its first day.

A deposit may be put off until the day the next one comes, and the last until the end: money cannot
be put in before there is any. Beside it, all of it on the one best day of the plan. Before its day
the money is outside the plan and earns nothing.

The days are chosen one shekel at a time and with no limits, and the plan is searched and run on
them with its own: a good choice, and no proof that no other days leave more.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

import numpy as np

from app.hindsight.dates import nodes, open_days
from app.hindsight.legs import cash_legs
from app.hindsight.route import markets, solve
from app.hindsight.spec import Limits, Plan
from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH, Deposit, day_number
from app.planner.inflation import CpiPath

#: Shekels for each unit a deposit was typed in, on each of these days.
Rate = Callable[[IntArray], FloatArray]


def in_shekels(days: IntArray) -> FloatArray:
    return np.ones(len(days))


def worth(plan: Plan, cpi: CpiPath, days: IntArray) -> FloatArray:
    """:math:`V` on each of ``days``."""
    # The deposits' own days are about to move: after the purchase only the calendar is left.
    plan = replace(
        plan, limits=Limits(), buy=replace(plan.buy, deposits=False),
        switch=replace(plan.switch, deposits=False),
    )  # fmt: skip
    at, keep = nodes(plan), 1.0 - plan.conversion
    values = solve(
        cash_legs(plan, at, cpi)[0], *markets(plan, at, cpi, 0.0)[0], at.buys, at.sells, keep
    )
    every = np.union1d(at.days, days)
    wide = replace(
        at, days=every, buys=np.searchsorted(every, days), buys_for=days,
        sells=np.searchsorted(every, at.days[at.sells]),
    )  # fmt: skip
    ((home, abroad),) = markets(plan, wide, cpi, 0.0)
    return np.maximum(
        (home.net * values.shekels[at.sells]).max(axis=1),
        keep * (abroad.net * values.dollars[at.sells]).max(axis=1),
    )


def best_days(
    plan: Plan, cpi: CpiPath, rate: Rate = in_shekels
) -> tuple[list[Deposit], list[Deposit]]:
    """The deposits of ``plan``, each on its best day until the next one; and all of them on the one
    best day. The same sum, in what it was typed in."""
    paid = np.array([day_number(d.day) for d in plan.deposits], dtype=np.int64)
    typed = np.array([d.amount for d in plan.deposits]) / rate(paid)
    known, end = open_days(plan.assets), day_number(plan.end)
    known = known[(known >= paid.min()) & (known < end)]
    left = worth(plan, cpi, known) * rate(known)

    def on(k: int, amount: float) -> Deposit:
        day = known[k : k + 1]
        return Deposit(EPOCH + timedelta(days=int(day[0])), amount * float(rate(day)[0]))

    comes = np.append(np.unique(paid), end)
    each: list[Deposit] = []
    for day, amount, own in zip(paid, typed, plan.deposits, strict=True):
        until = comes[np.searchsorted(comes, day, "right")]
        there = np.flatnonzero((known >= day) & (known < until))
        each.append(on(int(there[left[there].argmax()]), float(amount)) if len(there) else own)
    if not len(known):
        return each, each
    return each, [on(int(left.argmax()), float(typed.sum()))]
