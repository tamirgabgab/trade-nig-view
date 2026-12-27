"""Deposit schedules: one-off deposits and recurring ones, as a sorted list.

A recurring deposit of ``amount`` starts on ``start`` and repeats every ``every_months`` months,
``count`` times, on the start's day of the month (the month's last day when it is shorter), or
every ``every_days`` days (7: weekly). Its amount may change on the way (MX1): the :math:`k`-th is
:math:`a (1 + g)^r + s r` after :math:`r` raises, one a deposit or one a whole year, or the
:math:`k`-th of a typed list, whose last one goes on; one that is not positive is left out. With
``indexed``, the amount is raised once a year by the planner's CPI:
:math:`a_k = a_0 \\cdot \\text{CPI}(d_{12 \\lfloor k'/12 \\rfloor}) / \\text{CPI}(d_0)`, where
:math:`k'` counts months since the start.
"""

from __future__ import annotations

import calendar
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, time, timedelta

from app.planner.inflation import CpiPath

EPOCH = date(1970, 1, 1)


def day_number(day: date) -> int:
    return (day - EPOCH).days


@dataclass(frozen=True, slots=True)
class Deposit:
    day: date
    amount: float
    #: Local time of the purchase when known (else the fill model decides).
    at: time | None = None


@dataclass(frozen=True, slots=True)
class Recurring:
    start: date
    amount: float
    every_months: int = 1
    count: int = 12
    indexed: bool = False
    at: time | None = None
    #: Every this many days, instead of ``every_months``.
    every_days: int | None = None
    #: A raise: a fraction of the amount and a sum, after every deposit, or once a year.
    growth: float = 0.0
    step: float = 0.0
    yearly: bool = False
    #: The amounts one by one, instead of ``amount`` and its raises.
    amounts: tuple[float, ...] = ()


def add_months(day: date, months: int) -> date:
    """``day`` moved by ``months`` calendar months (clamped to the month's last day)."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def months_between(start: date, end: date) -> int:
    """The largest k with ``add_months(start, k) <= end`` (so Jan 31 to Feb 28 is a month)."""
    k = (end.year - start.year) * 12 + end.month - start.month
    return k if k < 1 or add_months(start, k) <= end else k - 1


def expand(
    one_off: Sequence[Deposit], recurring: Sequence[Recurring], cpi: CpiPath | None = None
) -> list[Deposit]:
    """Every deposit, sorted by date (stable: one-off deposits first on equal dates)."""
    out = list(one_off)
    for plan in recurring:
        for k in range(plan.count):
            if plan.every_days is None:
                months = k * plan.every_months
                day = add_months(plan.start, months)
            else:
                day = plan.start + timedelta(days=k * plan.every_days)
                months = months_between(plan.start, day)
            raises = months // 12 if plan.yearly else k
            amount = plan.amount * (1.0 + plan.growth) ** raises + plan.step * raises
            if plan.amounts:
                amount = plan.amounts[min(k, len(plan.amounts) - 1)]
            if amount <= 0:
                continue
            if plan.indexed and cpi is not None:
                anniversary = add_months(plan.start, months - months % 12)
                amount *= float(cpi.at(day_number(anniversary)) / cpi.at(day_number(plan.start)))
            out.append(Deposit(day, amount, plan.at))
    return sorted(out, key=lambda d: d.day)
