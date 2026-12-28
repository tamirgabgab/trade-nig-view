r"""Does a winner go on winning? (MX7, ADR 0286)

The history is cut into periods of :math:`L` months, back from the plan's end, with no overlap. In
each pair of neighbours the stocks that have prices all along both are ranked by what they made in
the first, in shekels with dividends, and the place of its winner and of its loser in the second is
read: 1 is the best of :math:`n`. No cost and no tax: it is about the stocks, not about a way to
trade them.

**Against chance.** If the first period said nothing about the second, a place would be any of
:math:`1 .. n_p` alike, in each pair by itself. So the number of times the winner is first again is
a sum of independent draws of :math:`1/n_p`, and the sum of its places a sum of uniform ones: both
are added up exactly, and the chance of a result at least as good is read off (``at_least``,
``at_most``). Few pairs say little whatever they show, so their number stands beside it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from app.hindsight.known import change, returns
from app.models.bars import FloatArray
from app.planner.deposits import add_months, day_number
from app.planner.market import AssetData

#: Of two stocks one is first half of the time whatever happens: fewer say nothing.
LEAST = 2
MOST = 360


@dataclass(frozen=True, slots=True)
class Next:
    """A stock of the first period, and how it did in the second."""

    asset: int
    before: float
    after: float
    #: 1: the best of ``Pair.count``.
    place: int


@dataclass(frozen=True, slots=True)
class Pair:
    first: date
    middle: date
    last: date
    count: int
    winner: Next
    loser: Next


@dataclass(frozen=True, slots=True)
class Luck:
    """The places of one stock a pair, against chance."""

    #: How often it was first in the second period, how often chance alone would have it, and the
    #: chance of so many or more.
    firsts: int
    firsts_expected: float
    firsts_chance: float
    #: The mean place, as a share of the way from the best (0) to the worst (1); chance: a half.
    place: float
    #: The chance of places so good or better.
    place_chance: float


def pairs(assets: Sequence[AssetData], end: date, months: int) -> list[Pair]:
    """Every pair of neighbouring periods, the oldest first."""
    worth = [returns(a) for a in assets]
    out: list[Pair] = []
    for k in range(MOST):
        first, middle, last = (add_months(end, -(k + n) * months) for n in (2, 1, 0))
        days = [day_number(d) for d in (first, middle, last)]
        made: dict[int, tuple[float, float]] = {}
        for a, asset in enumerate(assets):
            before = change(asset, worth[a], days[0], days[1])
            after = change(asset, worth[a], days[1], days[2])
            if before is not None and after is not None:
                made[a] = (before, after)
        if len(made) < LEAST:
            if all(int(a.days[0]) > days[0] for a in assets):
                break
            continue
        winner = max(made, key=lambda a: made[a][0])
        loser = min(made, key=lambda a: made[a][0])
        out.append(Pair(first, middle, last, len(made), _next(winner, made), _next(loser, made)))
    return out[::-1]


def _next(asset: int, made: Mapping[int, tuple[float, float]]) -> Next:
    before, after = made[asset]
    return Next(asset, before, after, 1 + sum(x > after for _, x in made.values()))


def luck(places: Sequence[int], counts: Sequence[int]) -> Luck:
    """``places`` among ``counts`` stocks, against places drawn at random."""
    firsts = sum(p == 1 for p in places)
    first, summed = np.ones(1), np.ones(1)
    for n in counts:
        first = np.convolve(first, [1.0 - 1.0 / n, 1.0 / n])
        summed = np.convolve(summed, np.full(n, 1.0 / n))  # of the places less 1
    worst = sum(n - 1 for n in counts)
    total = sum(places) - len(places)
    return Luck(
        firsts=firsts,
        firsts_expected=sum(1.0 / n for n in counts),
        firsts_chance=_share(first[firsts:]),
        place=total / worst,
        place_chance=_share(summed[: total + 1]),
    )


def _share(parts: FloatArray) -> float:
    return min(float(parts.sum()), 1.0)
