"""The plan against reality (TY10, ADR 0211): a withdrawal plan saved with its fan, the actual
balance month by month, and the plan again from today.

**The fan.** The percentiles :math:`0, 1, \\dots, 100` of the balance after each month's sale over
the plan's worlds (``np.percentile``, linear between the worlds), in nominal shekels: a balance
typed is compared with the same month's percentiles.

**A balance's percentile.** On month :math:`m`'s percentiles :math:`q_0 \\le \\dots \\le q_{100}`,
a value :math:`x` reads :math:`p + (x - q_p) / (q_{p+1} - q_p)` between the two it falls in; a run
of equal percentiles reads as its middle (many worlds empty at 0 are their middle rank), and a
value outside them as 0 or 100.

**The actual months.** Only balances are typed, and the plan's rule is assumed kept: what a balance
does not explain is put down to the market. Between two entries (the first day's capital, then
each month typed) every asset grew by the same factor :math:`g` a month, and the rule ran as it
would: :math:`g` is the growth whose months bring the balance typed, found by a search over
:data:`CANDIDATES` growths a round, from a fall of 80 % to a rise of 400 % a month, narrowed
:data:`ROUNDS` times to the bracket where the balance minus the one typed changes sign (to about
:math:`10^{-14}`). When several brackets do (a guardrail cut that a smaller fall would not have
made), the one nearest no growth is taken; when none does (money added or taken off the plan, or a
balance after the account was empty), the month is refused. The CPI is the actual one, held at its
last publication after it; a cost linked to the CPI (the real base) follows it, any other cost
level is held (a currency base: the rate is assumed unchanged). The dividends are not known: none
are reinvested. The state of the loop after the last month typed (``app.planner.withdraw.State``)
carries the rule's memory: a guardrail's amount, a target's, VPW's, the loss carried.

**From today.** Each world's months after the last one typed follow the actual months: its unit,
cost level and CPI are scaled to go on from the actual ones (a dividend's cost a unit, in the cost
level's units, by the unit's scale over the level's), and the plan resumes from the actual state in
every world. A world succeeds from today when no month after it is short.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from app.models.bars import FloatArray
from app.planner.market import PlanError
from app.planner.withdraw import Grid, Many, Plan, Rule, State, resume_many

#: The fan's percentiles.
LEVELS = np.arange(101.0)
#: The search for a month's growth: candidates a round, rounds, and the log bounds (a month).
CANDIDATES = 64
ROUNDS = 8
LOW, HIGH = math.log(0.2), math.log(5.0)


def fan(balance: FloatArray) -> FloatArray:
    """The percentiles of ``balance`` ``(N, T + 1)`` on each month date: ``(T + 1, 101)``."""
    return np.percentile(balance, LEVELS, axis=0).T


def percentile(value: float, quantiles: FloatArray) -> float:
    """Where ``value`` falls on one month's percentiles (see the module docstring)."""
    low = int(np.searchsorted(quantiles, value, side="left"))
    high = int(np.searchsorted(quantiles, value, side="right"))
    if high > low:
        return float(LEVELS[low] + LEVELS[high - 1]) / 2.0
    if low == 0:
        return 0.0
    if low == len(quantiles):
        return 100.0
    below, above = quantiles[low - 1], quantiles[low]
    return float(LEVELS[low - 1] + (value - below) / (above - below))


@dataclass(frozen=True, slots=True, eq=False)
class Actual:
    """The actual months (see the module docstring): one realization on the plan's :math:`T + 1`
    dates, read up to ``month``, the plan run on it to there, and the state after it (None:
    nothing typed yet, the plan starts afresh)."""

    grid: Grid
    many: Many | None
    state: State | None
    month: int


def actual(
    plan: Plan,
    cpi: FloatArray,
    linked: npt.NDArray[np.bool_],
    balances: Mapping[int, float],
    *,
    law: bool = False,
) -> Actual:
    """The actual months from the balances typed (month ``1..T`` to the balance after its sale),
    the actual CPI on the month dates ``0..T`` and which assets' cost follows it; ``law``: the
    plan's tax has the law's caps."""
    months, assets = len(cpi) - 1, len(linked)
    if plan.rule is Rule.TARGET and plan.monthly:
        raise PlanError(
            "A target decided every month keeps the balance at its aim whatever the market did: "
            "its months cannot be read back from the balances (decide once a year)"
        )
    entries = sorted(balances.items())
    for month, balance in entries:
        if not 1 <= month <= months or not (math.isfinite(balance) and balance >= 0.0):
            raise PlanError(f"A balance must be 0 or more, on a month from 1 to {months}")
    unit = np.ones((1, months + 1, assets))
    level = np.where(linked, (cpi / cpi[0])[:, None], 1.0)[None]
    none = np.zeros_like(unit)
    grid = Grid(unit, none, level, cpi[None], none if law else None)
    state: State | None = None
    before = 0
    for month, balance in entries:
        steps = np.arange(1, month - before + 1)[:, None]
        low, high = LOW, HIGH
        growth = np.empty(CANDIDATES)
        miss = np.empty(CANDIDATES)
        pick = 0
        for _ in range(ROUNDS):
            growth = np.exp(np.linspace(low, high, CANDIDATES))
            tried = np.repeat(unit, CANDIDATES, axis=0)
            tried[:, before + 1 : month + 1] = unit[0, before] * growth[:, None, None] ** steps
            shape = (CANDIDATES, *unit.shape[1:])
            grown = Grid(
                tried,
                np.broadcast_to(grid.reinvested, shape),
                np.broadcast_to(level, shape),
                np.broadcast_to(grid.cpi, (CANDIDATES, months + 1)),
                np.broadcast_to(none, shape) if law else None,
            )
            miss = resume_many(plan, grown, state, month)[0].balance[:, month] - balance
            signs = np.sign(miss)
            brackets = np.flatnonzero(signs[:-1] * signs[1:] <= 0.0)
            if len(brackets) == 0:
                raise PlanError(
                    f"The balance of month {month} cannot come from the market under the plan's "
                    "rule: was money added or taken off the plan?"
                )
            # Nearest no growth: the smallest move that explains the balance.
            pick = int(brackets[np.argmin(np.abs(np.log(growth[brackets] * growth[brackets + 1])))])
            low, high = math.log(growth[pick]), math.log(growth[pick + 1])
        best = pick if abs(miss[pick]) <= abs(miss[pick + 1]) else pick + 1
        unit[0, before + 1 : month + 1] = unit[0, before] * growth[best] ** steps
        state = resume_many(plan, grid, state, month)[1]
        before = month
    if not entries:
        return Actual(grid, None, None, 0)
    # The actual months in one run from the first day, the state after them with it.
    return Actual(grid, *resume_many(plan, grid, None, before), before)


def splice(head: Grid, tail: Grid, month: int) -> Grid:
    """``head``'s months ``0..month`` (one realization) followed by each world's of ``tail``
    (``(N, T + 1, assets)``) after it, scaled to go on from the head's (see the module
    docstring)."""
    unit = head.unit[:, month] / tail.unit[:, month]
    level = head.level[:, month] / tail.level[:, month]
    cpi = head.cpi[:, month] / tail.cpi[:, month]
    out = Grid(
        tail.unit * unit[:, None],
        tail.reinvested * (unit / level)[:, None],
        tail.level * level[:, None],
        tail.cpi * cpi[:, None],
        None if tail.plain is None else tail.plain * unit[:, None],
    )
    for joined, first in zip(
        (out.unit, out.reinvested, out.level, out.cpi, out.plain),
        (head.unit, head.reinvested, head.level, head.cpi, head.plain),
        strict=True,
    ):
        if joined is not None and first is not None:
            joined[:, : month + 1] = first[:, : month + 1]
        elif joined is not first:
            raise ValueError("The actual months and the worlds must both be by the law, or neither")
    return out


def from_today(plan: Plan, actual: Actual, worlds: Grid) -> Many:
    """The plan on from the actual months in each of ``worlds`` (the plan's own, regenerated)."""
    return resume_many(plan, splice(actual.grid, worlds, actual.month), actual.state)[0]


@dataclass(frozen=True, slots=True)
class Now:
    """What the plan's rule says after the last month typed (TY1 and TY2)."""

    month: int
    #: What the rule paid that month, and what a rule of an amount owed it (nominal shekels).
    net: float
    due: float
    #: Guardrails: the yearly rate now, :math:`12 R n / B`, and its rails.
    rate: float | None
    rails: tuple[float, float] | None
    #: The next month the rule decides (a guardrail, a yearly target, VPW's recount); None: it
    #: decides every month, never, or no decision is left.
    decides: int | None


def now(plan: Plan, actual: Actual) -> Now | None:
    """The rule's signal from the actual state (None: nothing typed yet)."""
    if actual.many is None or actual.state is None:
        return None
    m, cpi = actual.month, actual.grid.cpi[0]
    months = len(cpi) - 1
    balance = float(actual.state.balance[0])
    rate = rails = decides = None
    if plan.rule is Rule.GUARDRAILS:
        index = cpi[m] / cpi[0] if plan.indexed else 1.0
        lift = 1.0 if plan.needs is None else (1.0 + plan.needs.extra) ** (m / 12.0)
        real = float(actual.state.real[0])
        rate = 12.0 * real * index * lift / balance if balance > 0 else math.inf
        rails = (plan.rate * (1.0 - plan.rail), plan.rate * (1.0 + plan.rail))
    if plan.rule in (Rule.GUARDRAILS, Rule.VPW) or (plan.rule is Rule.TARGET and not plan.monthly):
        upcoming = m + 1 + (13 - (m + 1) % 12) % 12
        decides = upcoming if upcoming <= months else None
    return Now(m, float(actual.many.net[0, m]), float(actual.many.due[0, m]), rate, rails, decides)
