"""A goal for a market plan, and what reaches it (CR3, ADR 0278).

The goal :math:`G` is a net value: after the costs and the tax of selling everything, in shekels
of the first deposit's day. :math:`N` is the plan's own net value in the same shekels.

**The deposits' amounts.** :math:`N(s)` is the net value when one kind of the typed deposits (the
recurring ones, or the one-off ones) is multiplied by :math:`s` and the other stays. With no flat
monthly fee and one tax at the end, each lot of the multiplied deposits is :math:`s` times itself:
together they sell for :math:`sP` after the commission and count :math:`sg` of taxed gain, beside
:math:`F` and :math:`f` of the deposits that stay:

.. math:: N(s) = F + sP - \\tau \\max(f + sg, 0)

A lot's taxed gain is at most what it sells for, as its cost is not negative (on every tax base:
by the law it is the price less the median of the price and two costs). So :math:`g \\le P`, the
slope is :math:`P` or :math:`P - \\tau g \\ge (1 - \\tau) P > 0`, and :math:`N` rises with one bend
at most, where the plan's whole result changes its sign. With no bend on the way the answer is
closed:

.. math:: s^* = \\frac{G - N(0)}{N(1) - N(0)}

A flat fee, the tax by year (losses set off and carried) and the deposit rules bend it more, so
:math:`s^*` only says where to look: ``multiples`` reads :math:`N` around it and up to where the
goal is reached, and bisects each crossing (``study.leads``). It is exact with no bend too, says
when there is no answer, and lists them all when there is more than one.

**The return.** With every asset replaced by one that grows at a constant :math:`r`, a lot sells
for :math:`P_j(r)`, which rises with :math:`r`, and its cost does not move: the net value rises by
at least :math:`(1 - \\tau) P_j'(r) > 0`. The same grid and bisection find :math:`r`.

**The day.** The net value on a day is not monotone in the day (prices fall, too), so the first
day it reaches the goal is looked for, not bisected (``first_reached``): on every month date in
order, then on every day of the month before the first date that reaches it. A plan that reaches
the goal only between two month dates, and is below it on both, is not seen.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, timedelta
from functools import cache

import numpy as np

from app.planner import study
from app.planner.market import PlanError

#: Where the multiple is read around the closed form's.
AROUND = (0.25, 0.5, 0.9, 1.1, 2.0, 4.0)
#: Then times 4 until the goal is reached, this many times.
FURTHER = 12


def multiples(net: Callable[[float], float], goal: float, tolerance: float) -> list[study.Lead]:
    """Where ``net`` of the deposits' multiple is at least ``goal`` (leader 1) and where it is
    short of it (-1), from 0 up, the edges between them to ``tolerance``."""

    @cache
    def over(s: float) -> float:
        try:
            return net(s) - goal
        except PlanError:
            return np.nan

    none, rise = over(0.0), over(1.0) - over(0.0)
    near = -none / rise if none < 0 < rise else 1.0
    grid = [0.0, *(near * k for k in AROUND)]
    while over(grid[-1]) < 0 and len(grid) <= len(AROUND) + FURTHER:
        grid.append(grid[-1] * 4.0)
    return study.leads(over, grid, tolerance)


def first_reached(
    reaches: Callable[[date], bool], start: date, months: Sequence[date], end: date
) -> date | None:
    """The first day after ``start`` that ``reaches`` the goal, looked for on ``months`` (rising)
    and on ``end``, then day by day since the date before (None: none of them does)."""
    before = start
    for day in [*(m for m in months if start < m < end), end]:
        if reaches(day):
            between = (before + timedelta(days=k) for k in range(1, (day - before).days))
            return next((d for d in between if reaches(d)), day)
        before = day
    return None
