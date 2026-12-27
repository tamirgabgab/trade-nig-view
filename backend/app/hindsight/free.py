r"""Trading on the best days, at least so many months apart (MX4, ADR 0283).

A day of trade is the first trading day of any month, or the plan's first; the months between two
are counted by the month, so a plan that starts in the middle of one may trade ``N`` months later,
on the first. Money waits in cash for
the next one, so **which** days there are ties every deposit to the others.

**Never sold.** What waits goes into the one stock that leaves the most from that day to the end,
:math:`e_i`. With :math:`C_i` the deposits up to day :math:`i`, in cash until it,

.. math:: V_i = \max_{p:\, p + N \le i} V_p + (C_i - C_p)\, e_i

is exact: the days before :math:`p` no longer matter. A stock that stops trading is sold on the way,
so with one the days are searched as below.

**Bought and sold.** For given days the route's recursion is exact, so the search is for the days:
every regular calendar is tried, and the best is moved a day at a time, one date or all from it on,
while that leaves more. The plan is real; the bound lets each shekel choose its own days, with each
holding at least :math:`N` months long, as it is between any two days of trade.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import pairwise
from typing import NamedTuple

import numpy as np

from app.hindsight.route import EQUAL
from app.hindsight.split import gathered
from app.hindsight.table import BoolArray, Table
from app.models.bars import FloatArray

#: The most calendars tried.
TRIES = 1500


class Days(NamedTuple):
    """Rows of ``Table.buys`` that are days of trade, and what they leave."""

    rows: list[int]
    left: float


def solve_held(t: Table, money: FloatArray, far: BoolArray) -> tuple[Days, float]:
    """The best purchase days when nothing is sold before the end, and the bound. ``far[i, j]``:
    purchase date j may follow date i."""
    pay = np.where(t.foreign, t.keep**2, 1.0)[:, None]
    own = (pay * t.net[:, :, -1]).max(axis=0)
    high = (t.net[:, :, -1] + t.credit * t.loss[:, :, -1]).max(axis=0)
    return Days(*_days(t, money, far, own)), _days(t, money, far, high)[1]


def _days(
    t: Table, money: FloatArray, far: BoolArray, worth: FloatArray
) -> tuple[list[int], float]:
    n, end = len(t.cash), len(t.cash) - 1
    idle = gathered(t, money)
    best = np.full(len(t.buys), -np.inf)
    before = [-1] * len(t.buys)
    for k, node in enumerate(t.buys.tolist()):
        ok = np.flatnonzero(far[:k, k]).tolist()
        ways = [idle[0, node] * worth[k]]
        ways += [best[p] + idle[int(t.buys[p]) + 1, node] * worth[k] for p in ok]
        top = int(np.argmax(ways))
        best[k], before[k] = ways[top], ok[top - 1] if top else -1
    after = [float(best[k] + idle[int(b) + 1, end]) for k, b in enumerate(t.buys)]
    top = int(np.argmax(after))
    waited = float(idle[0, end])
    if waited >= after[top] * (1.0 - EQUAL) or n < 2:  # noqa: PLR2004 - a plan has a start and an end
        return [], waited
    rows: list[int] = []
    k = top
    while k >= 0:
        rows.append(k)
        k = before[k]
    return rows[::-1], after[top]


def regular(far: BoolArray, start: int) -> list[int]:
    """The calendar that trades on ``start`` and then as soon as it may."""
    rows = [start]
    for k in range(start + 1, len(far)):
        if far[rows[-1], k]:
            rows.append(k)
    return rows


def solve_free(far: BoolArray, left: Callable[[list[int]], float]) -> Days:
    """Good days of trade, by what the route leaves on them (``left``, of the rows)."""
    count = len(far)

    seen: dict[tuple[int, ...], float] = {}

    def value(rows: list[int]) -> float:
        key = tuple(rows)
        if key not in seen:
            seen[key] = left(rows)
        return seen[key]

    first = np.flatnonzero(far[0])
    starts = [regular(far, k) for k in range(int(first[0]) if len(first) else count)]
    best = max(starts, key=value)
    while len(seen) < TRIES:
        moves = [x for x in _moves(best, count) if _apart(x, far)]
        top = max(moves, key=value, default=best)
        if value(top) <= value(best) * (1.0 + 1e-9):
            break
        best = top
    return Days(best, value(best))


def _moves(rows: list[int], count: int) -> list[list[int]]:
    """Each date a day earlier or later, alone or with all the ones after it; one less, one more."""
    out: list[list[int]] = []
    for k in range(len(rows)):
        for by in (-2, -1, 1, 2):
            out.append([*rows[:k], rows[k] + by, *rows[k + 1 :]])
            out.append([*rows[:k], *(x + by for x in rows[k:])])
        out.append([*rows[:k], *rows[k + 1 :]])
    out += [sorted([*rows, k]) for k in range(count) if k not in rows]
    return [[x for x in y if 0 <= x < count] for y in out]


def _apart(rows: list[int], far: BoolArray) -> bool:
    return bool(rows) and all(bool(far[a, b]) for a, b in pairwise(rows))
