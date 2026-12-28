r"""The same plan over other periods (MX6, ADR 0285).

**The map:** the plan started a whole number of years earlier or later, for a whole number of years.
**Every start:** the plan's own length, started on every month there are prices for. In both the
deposits move with the start and are cut at the end, in the same shekels.

**Periods that overlap are not independent.** Two starts a month apart share all but a month: the
number of separate periods is about ``study.effective_samples``, far below the number of starts.

A period needs a stock that trades on its first day; ``Period.trading`` says how many of them do, as
a start with fewer has less to choose from.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil

import numpy as np

from app.hindsight.compare import heavy
from app.hindsight.replay import Replay, replay
from app.hindsight.search import search
from app.hindsight.spec import Plan
from app.hindsight.split import even_split
from app.hindsight.summary import yearly
from app.planner.deposits import EPOCH, add_months, day_number, months_between
from app.planner.inflation import CpiPath
from app.planner.market import PlanError

Tick = Callable[[float], None]
#: The plan moved by so many months until a day, or a ``PlanError``.
At = Callable[[int, date], tuple[Plan, CpiPath]]
#: Lengths of the map, in years, and of a plan whose search is long.
LENGTHS = (1, 2, 3, 4, 5, 7, 10, 15, 20)
FEW_LENGTHS = (1, 3, 5, 10)
#: The most starts of the map, and of every start.
MOST_YEARS = 20
MOST_STARTS = 120
FEW_STARTS = 12


@dataclass(frozen=True, slots=True)
class Span:
    #: Months the plan is moved by, and how long it is (None: its own length).
    shift: int
    years: int | None
    start: date
    end: date


@dataclass(frozen=True, slots=True)
class Left:
    """What a way left, and the yearly return it is the same as."""

    final: float
    yearly: float | None
    yearly_real: float | None


@dataclass(frozen=True, slots=True)
class Period:
    span: Span
    #: The stocks that trade on the first day.
    trading: int
    route: Left
    even: Left


def _starts(plan: Plan, since: int) -> tuple[date, int]:
    """The plan's first day, and the least months it may be moved by: to the first day with a price,
    a rate for every stock that needs one and an index (``since``)."""
    first = min(d.day for d in plan.deposits)
    opens = max(since, min(int(a.days[0]) for a in plan.assets))
    for a in plan.assets:
        rated = np.isfinite(a.fx)
        if not rated.all() and rated.any():
            opens = max(opens, int(a.days[rated.argmax()]))
    low = -months_between(EPOCH + timedelta(days=opens), first)
    low += day_number(add_months(first, low)) < opens
    return first, low


def _slow(plan: Plan) -> bool:
    """Whether a search takes seconds, so that fewer are run."""
    return heavy(plan) or plan.limits.apart > 0


def map_spans(plan: Plan, known: date, since: int = 0) -> list[Span]:
    """Every start a whole number of years from the plan's own, and every length that ends by
    ``known``."""
    (first, low), few = _starts(plan, since), _slow(plan)
    last = months_between(first, known) - 12
    shifts = [s for s in range(low, last + 1) if s % 12 == 0]
    # The newest ones, the plan's own among them.
    newest = max(len(shifts) - MOST_YEARS, 0)
    begin = min(newest, shifts.index(0)) if 0 in shifts else newest
    shifts = shifts[begin : begin + MOST_YEARS]
    if few:  # every second one
        shifts = [s for s in shifts if s % 24 == 0]
    return [
        Span(s, years, add_months(first, s), end)
        for s in shifts
        for years in (FEW_LENGTHS if few else LENGTHS)
        if (end := add_months(first, s + 12 * years)) <= known
    ]


def start_spans(plan: Plan, known: date, since: int = 0) -> list[Span]:
    """The plan's own length from every month, or every few of them when that is too many; the
    plan's own start is always one."""
    first, low = _starts(plan, since)
    every = range(low, months_between(plan.end, known) + 1)
    step = max(1, ceil(len(every) / (FEW_STARTS if _slow(plan) else MOST_STARTS)))
    return [
        Span(s, None, add_months(first, s), add_months(plan.end, s)) for s in every if s % step == 0
    ]


def _left(done: Replay, cpi: CpiPath) -> Left:
    return Left(done.final, yearly(done, done.final), yearly(done, done.final, cpi))


def run(at: At, spans: Sequence[Span], tick: Tick) -> tuple[list[Period], list[tuple[Span, str]]]:
    """Each period that can run, its best route and its equal split; and why each other cannot."""
    out: list[Period] = []
    left_out: list[tuple[Span, str]] = []
    for k, span in enumerate(spans):
        tick(k / len(spans))
        try:
            plan, cpi = at(span.shift, span.end)
            best = search(plan, cpi, lambda done, k=k: tick((k + done) / len(spans)))
            route = replay(plan, best.orders, cpi, targets=best.targets, daily=False)
            even = replay(plan, even_split(plan), cpi, daily=False)
        except PlanError as exc:
            left_out.append((span, str(exc)))
            continue
        start = day_number(span.start)
        trading = sum(a.days[0] <= start <= a.days[-1] for a in plan.assets)
        out.append(Period(span, trading, _left(route, cpi), _left(even, cpi)))
    return out, left_out
