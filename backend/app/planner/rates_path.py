"""A rate and inflation scenario (M3, ADR 0093): one path of the CPI and the Bank of Israel rate
that every reader of either takes, in place of history, the assumed model and the apartments'
own rates.

The path lives on the month dates of its **anchor** :math:`d_k = a + k` months,
:math:`k = 0..K` (the plan's first day, a window's or a world's: the scenario starts again with
each window), like a simulated world's, so a step of the CPI and one of the rate fall on one day.
:math:`d_K` reaches the last day asked for (the longest mortgage track's end).

**Steps.** Levels from a month on: step :math:`i` holds from month :math:`N_i` (:math:`N_0 = 0`)
to the next one, with a Bank of Israel rate :math:`r_i` and a yearly inflation :math:`\\pi_i`:

.. math::
    \\text{CPI}_0 = 100, \\quad \\text{CPI}_{k+1} = \\text{CPI}_k\\,(1 + \\pi_{i(k)})^{1/12},
    \\quad \\text{rate}_k = r_{i(k)}, \\quad i(k) = \\max\\{i : N_i \\le k\\}

**A period of history** moved to the anchor, from month :math:`p` (its 1st):

.. math::
    \\text{CPI}_k = 100\\,I_{p+k} / I_p, \\qquad \\text{rate}_k = i(p + k \\text{ months})

the CBS index of the period's months, and the Bank of Israel rate in effect on each of their
first days: the level as it was, as a simulated world's panel keeps it, so the period's real
rate is kept (at the price of a jump from today's rate in the first month). The CPI is used from
1994 on, as everywhere in the Planner. The period must reach the plan's end (its sale, not the
longest track: a schedule past the sale holds the last values flat, with the usual warning), or
it is refused: nothing is assumed.

**The rates entered follow.** The fixed and variable rates the user types are today's quotes.
With a scenario a fixed or variable track that is not CPI-linked takes its rate plus
:math:`\\text{rate}(d_0') - i_{\\text{now}}`, the scenario's rate on the purchase day minus the
last published one, in every run (a window of history does the same with history's rate). A
first step at today's rate moves nothing. Prime tracks follow the rate by themselves; linked
tracks keep a real rate. Withdraw's mortgage is one that exists already: it does not follow. The
published rate is read only when a track can follow.

**Withdraw on a handed-over plan** anchors the path on the plan's first day, in its one run and
its worlds: the scenario goes on from the Market tab's plan. Its windows start it again.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import pairwise
from typing import TYPE_CHECKING

import numpy as np

from app.models.bars import IntArray
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.inflation import HISTORICAL_FROM, CpiPath
from app.planner.market import PlanError
from app.planner.mortgage import RateKind

if TYPE_CHECKING:
    from app.planner.data import Macro
    from app.planner.home import HomePlan


@dataclass(frozen=True, slots=True)
class Step:
    """From month ``month`` on: the Bank of Israel rate and the yearly inflation (fractions)."""

    month: int
    rate: float
    inflation: float


@dataclass(frozen=True, slots=True)
class RateScenario:
    """Steps, or (``period``) the history from the 1st of that month on."""

    steps: tuple[Step, ...] = ()
    period: date | None = None


def _date(day: int) -> date:
    return EPOCH + timedelta(days=int(day))


def _grid(anchor: int, last: int) -> IntArray:
    """The anchor's month dates from it until one on or after ``last``."""
    first = _date(anchor)
    days = [anchor]
    while days[-1] < last:
        days.append(day_number(add_months(first, len(days))))
    return np.array(days if len(days) > 1 else [anchor, day_number(add_months(first, 1))])


def _steps(steps: tuple[Step, ...], grid: IntArray) -> CpiPath:
    if not steps or steps[0].month != 0:
        raise PlanError("A scenario's first step starts in month 0")
    if any(b.month <= a.month for a, b in pairwise(steps)):
        raise PlanError("A scenario's steps must start in later and later months")
    months = np.arange(len(grid))
    step = np.searchsorted([s.month for s in steps], months, side="right") - 1
    rate = np.array([s.rate for s in steps])[step]
    growth = (1.0 + np.array([s.inflation for s in steps])[step[:-1]]) ** (1.0 / 12.0)
    return CpiPath(grid, 100.0 * np.concatenate(([1.0], np.cumprod(growth))), rate)


def _period(start: date, grid: IntArray, cover: int, macro: Macro) -> CpiPath:
    """The period's CPI and rate on the anchor's month dates, as far as both reach."""
    name = start.strftime("%Y-%m")
    if start.day != 1:
        raise PlanError(f"A period starts on the 1st of a month, not on {start}")
    first = day_number(start)
    if first < HISTORICAL_FROM:
        raise PlanError("The historical CPI is used from 1994 on: start the period later")
    cpi, boi = macro.get("cpi").data, macro.get("boi_rate").data
    if first < int(boi.days[0]):
        raise PlanError(
            f"The Bank of Israel rate starts on {_date(int(boi.days[0]))}: start the period later"
        )
    months = np.array([day_number(add_months(start, k)) for k in range(len(grid))])
    at = np.searchsorted(cpi.days, months)
    known = at < len(cpi.days)
    known[known] = cpi.days[at[known]] == months[known]
    have = int(np.argmin(known)) if not known.all() else len(months)
    need = int(np.searchsorted(grid, cover))
    if have <= need:
        raise PlanError(
            f"The period from {name} covers {max(have - 1, 0)} months, the plan {need}: start "
            "it earlier or shorten the plan"
        )
    levels = cpi.values[at[:have]]
    in_effect = np.searchsorted(boi.days, months[:have], side="right") - 1
    rate = boi.values[in_effect] / 100.0
    return CpiPath(grid[:have], 100.0 * levels / levels[0], rate)


def scenario_path(
    scenario: RateScenario, anchor: int, last: int, cover: int, macro: Macro
) -> CpiPath:
    """The scenario's CPI and Bank of Israel rate from ``anchor`` to ``last``; a period must
    reach ``cover`` (the plan's end). See the module docstring."""
    grid = _grid(anchor, max(last, cover))
    if scenario.period is not None:
        return _period(scenario.period, grid, cover, macro)
    return _steps(scenario.steps, grid)


def today_rate(macro: Macro) -> float:
    """The last published Bank of Israel rate, a fraction: the one today's quotes are on."""
    return float(macro.get("boi_rate").data.values[-1]) / 100.0


def followed(plan: HomePlan, path: CpiPath, macro: Macro) -> HomePlan:
    """The plan with every fixed or variable track that is not CPI-linked moved by the
    scenario's rate on its purchase day minus today's (as it is without a scenario, or with no
    such track: then the published rate is not read)."""
    moves = [t.kind is not RateKind.PRIME and not t.linked for t in plan.tracks]
    if path.rate is None or not any(moves):
        return plan
    move = float(path.rate_at(np.array([day_number(plan.start)]))[0]) - today_rate(macro)
    if not move:
        return plan
    tracks = [
        replace(t, rate=t.rate + move) if m else t for t, m in zip(plan.tracks, moves, strict=True)
    ]
    return replace(plan, tracks=tracks)
