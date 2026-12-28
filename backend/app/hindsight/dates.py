"""The dates of a hindsight search (MX1, ADR 0279): when one may buy, and when one may sell.

A decision falls on the first day at or after the one asked on which **every stock that trades
around then has a bar**, so a mix of New York and Tel Aviv decides when both are open. A stock
trades from its first bar to its last. The **nodes** are every day something can happen: a deposit
(it goes into cash on its own day, a weekend too), a decision, the last bar of a stock that stops
trading inside the plan, and the end.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import numpy.typing as npt

from app.hindsight.spec import Plan, Rhythm
from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.market import MAX_STALE_DAYS, AssetData, PlanError


@dataclass(frozen=True, slots=True)
class Nodes:
    """Day numbers, increasing, and the positions among them of the dates one may act on."""

    days: IntArray
    #: What is deposited on each, after the deposit fee.
    money: FloatArray
    buys: IntArray
    #: Where a stock may be sold: the decisions, the last bars, the end (always the last).
    sells: IntArray
    #: Which of ``sells`` are decisions or the end; the others sell only a stock that stops there.
    free: npt.NDArray[np.bool_]
    #: The days the calendar named, which ``buys`` and ``sells`` wait for a trading day from: a
    #: holding is measured between them, so a year from January to January is twelve months.
    buys_for: IntArray
    sells_for: IntArray


def asked(rhythm: Rhythm, first: date, end: date) -> list[date]:
    """The calendar dates a rhythm names after ``first`` and before ``end``."""
    if rhythm.every == 0:
        return []
    start = first
    if rhythm.month is not None:
        start = date(first.year, rhythm.month, 1)
        if start < first:
            start = add_months(start, 12)
        back = (start.year - first.year) * 12 + start.month - first.month
        start = add_months(start, -(back // rhythm.every) * rhythm.every)
    out: list[date] = []
    k = 0
    while (day := add_months(start, k * rhythm.every)) < end:
        if day > first:
            out.append(day)
        k += 1
    return out


def open_days(assets: Sequence[AssetData]) -> IntArray:
    """The days on which every stock between its first bar and its last has one."""
    days, bars = np.unique(np.concatenate([a.days for a in assets]), return_counts=True)
    firsts = np.sort([int(a.days[0]) for a in assets])
    lasts = np.sort([int(a.days[-1]) for a in assets])
    trading = np.searchsorted(firsts, days, "right") - np.searchsorted(lasts, days, "left")
    return days[bars == trading]


def nodes(plan: Plan) -> Nodes:
    """Every node of a plan, checked."""
    if not plan.assets or not plan.deposits:
        raise PlanError("A plan needs at least one asset and one deposit")
    if any(d.amount <= 0 for d in plan.deposits):
        raise PlanError("Every deposit must be positive", "deposits")
    paid = np.array([day_number(d.day) for d in plan.deposits], dtype=np.int64)
    own = [day_number(d) for d in plan.own_days] or paid.tolist()
    first, end = int(paid.min()), day_number(plan.end)
    if end <= paid.max():
        raise PlanError("The end date must be after the last deposit", "sell")
    known = open_days(plan.assets)
    if end - known[-1] > MAX_STALE_DAYS:
        last = EPOCH + timedelta(days=int(known[-1]))
        raise PlanError(f"No stock has data after {last}: end the plan by then", "sell", last)

    def decisions(rhythm: Rhythm, also: Sequence[int] = ()) -> dict[int, int]:
        """Each trading day decided on (the end for one that falls on it or after), and the last
        date named that falls there. ``also``: the days with every deposit, beside the plan's."""
        start = EPOCH + timedelta(days=min(own))
        named = {first, *(day_number(d) for d in asked(rhythm, start, plan.end))}
        if rhythm.deposits:
            named.update(own, also)
        named = {d for d in named if d >= first}
        waits = [*known.tolist(), end]
        return {
            min(waits[k], end): d
            for d in sorted(named)
            for k in [int(np.searchsorted(known, d, "left"))]
        }

    # Money that comes on another day may buy on it; it is no reason to sell.
    buys, switches = decisions(plan.buy, paid.tolist()), decisions(plan.switch)
    buys.pop(end, None)
    # A stock that stops trading inside the plan is sold on its last bar.
    lasts = [int(a.days[-1]) for a in plan.assets]
    stops = {d: d for d in lasts if first < d < end - MAX_STALE_DAYS}
    sells = dict(sorted({**stops, end: end, **switches}.items()))
    days = np.unique([*paid.tolist(), *buys, *sells])
    money = np.zeros(len(days))
    amounts = np.array([d.amount for d in plan.deposits]) * (1.0 - plan.fees.deposit)
    np.add.at(money, np.searchsorted(days, paid), amounts)
    return Nodes(
        days=days,
        money=money,
        buys=np.searchsorted(days, np.array([*buys], dtype=np.int64)),
        sells=np.searchsorted(days, np.array([*sells], dtype=np.int64)),
        free=np.array([d == end or d in switches for d in sells]),
        buys_for=np.array([*buys.values()], dtype=np.int64),
        sells_for=np.array([*sells.values()], dtype=np.int64),
    )
