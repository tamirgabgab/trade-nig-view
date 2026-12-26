"""The breakeven map (TY9, ADR 0208): the pair's difference over a grid of the apartments'
yearly appreciation :math:`a` and the market's yearly return :math:`m`, each a constant rate
(``Change(appreciation=a, market_return=m)``: every apartment's value grows at :math:`a`, every
account holds one asset growing at :math:`m`, C's and D's too), and on each row of :math:`m` the
:math:`a^*` at which the pair ends equal, by the breakevens' search (``study.leads``): usually one,
the map's line; a row that has several (an objective that is not the end value) lists them all.

Today's point is the plan as typed: the yearly growth of the pair's first apartment's value from
its purchase to its sale, and the yearly return over that span of the mix that holds the pair's
money (``fan.mix_return``: dividends in, before fees and tax).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from app.planner import fan, study
from app.planner.data import Macro
from app.planner.deposits import day_number
from app.planner.market import PlanError
from app.planner.scenario import PairResult, SideResult
from app.planner.scenario_data import Change, ScenarioSpec, difference, held_mixes, run
from app.planner.study import YEAR_DAYS

#: The grid: appreciation from -2 % to 10 %, the market's return from -2 % to 14 %, by a point.
APPRECIATIONS = tuple(round(k / 100, 2) for k in range(-2, 11))
MARKET_RETURNS = tuple(round(k / 100, 2) for k in range(-2, 15))

Value = Callable[[PairResult, SideResult], float]


@dataclass(frozen=True, slots=True)
class Cell:
    """x minus y at one point: the end value, the real end value and the objective (None: the
    end value is what the map compares)."""

    nominal: float
    real: float
    objective: float | None


@dataclass(frozen=True, slots=True)
class BreakevenMap:
    #: A row per market return, a column per appreciation (None: the plan cannot run there).
    cells: list[list[Cell | None]]
    #: Per row, every appreciation at which x and y end equal.
    solutions: list[list[float]]

    @property
    def line(self) -> list[float | None]:
        """The rows' only solutions (None: a row has none, or several)."""
        return [row[0] if len(row) == 1 else None for row in self.solutions]


def cell(spec: ScenarioSpec, macro: Macro, change: Change, value: Value | None) -> Cell | None:
    try:
        result = run(spec, macro, change)
    except PlanError:
        return None
    x, y = result.x, result.y
    return Cell(
        nominal=x.wealth - y.wealth,
        real=x.wealth_real - y.wealth_real,
        objective=None if value is None else value(result, x) - value(result, y),
    )


def breakeven_map(
    spec: ScenarioSpec,
    macro: Macro,
    value: Value | None,
    grid: Sequence[float],
    tolerance: float,
    tick: Callable[[float], None],
) -> BreakevenMap:
    """The map, ``tick`` given the share done before each row. The rows' solutions are searched on
    the ``grid``'s points and the map's own, whose cells are not run twice."""
    cells: list[list[Cell | None]] = []
    solutions: list[list[float]] = []
    for row, market in enumerate(MARKET_RETURNS):
        tick(row / len(MARKET_RETURNS))
        ran = {
            a: cell(spec, macro, Change(appreciation=a, market_return=market), value)
            for a in APPRECIATIONS
        }
        cells.append(list(ran.values()))
        known = {
            a: c.nominal if c.objective is None else c.objective
            for a, c in ran.items()
            if c is not None
        }

        def gap(a: float, market: float = market) -> float:
            return difference(spec, macro, Change(appreciation=a, market_return=market), value)

        found = study.leads(gap, sorted({*grid, *APPRECIATIONS}), tolerance, known)
        solutions.append(study.crossings(found))
    return BreakevenMap(cells=cells, solutions=solutions)


def today(spec: ScenarioSpec, result: PairResult) -> tuple[float, float] | None:
    """Today's point (see the module docstring); None without an apartment in the pair or a mix
    on its span."""
    home = next((s.home for s in (result.x, result.y) if s.home is not None), None)
    mixes = held_mixes(spec, spec.pair)
    if home is None or not mixes:
        return None
    first, last = day_number(home.dates[0]), day_number(home.dates[-1])
    grown = float(home.value[-1] / home.value[0]) ** (YEAR_DAYS / (last - first)) - 1
    market = fan.mix_return(mixes[0].assets, first, last)
    return None if market is None or not np.isfinite(grown) else (grown, market)
