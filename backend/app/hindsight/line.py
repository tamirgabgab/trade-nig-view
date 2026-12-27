r"""What a replay looks like over time (MX3b, ADR 0282): the days a graph is drawn from, and the net
profit between deposits or by calendar period.

With :math:`W` the net line and :math:`D` what was put in, a stretch between two cuts makes

.. math:: P_k = W_{k+1} - W_k - D_k, \qquad \sum_k P_k = \text{the final sum} - \sum_k D_k

A cut between deposits is just before a deposit; one between periods is at the close of the period's
last day, after whatever was done on it. Inside a period :math:`D_k` is all that was put in during
it. The **real** profit is the same in shekels of the first day: each :math:`W` and each deposit
over the CPI of its own day, so it adds up too.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

import numpy as np

from app.hindsight.replay import Replay
from app.hindsight.spec import CASH
from app.models.bars import FloatArray, IntArray
from app.planner.inflation import CpiPath

#: A longer plan is drawn from the lowest and the highest day of each of this many parts.
PARTS = 1000

#: Less than this share of a stretch, by the money and the days, is not named in it: the day before
#: a year's first trade, the change of whole shares.
BRIEF = 0.01

Cut = Literal["deposits", "month", "quarter", "year"]
MONTHS: dict[Cut, int] = {"month": 1, "quarter": 3, "year": 12}


@dataclass(frozen=True, slots=True)
class Stretch:
    #: Its first and its last day.
    since: int
    until: int
    #: The rows of ``Replay.values`` held in it, the most money for the most days first.
    held: list[int]
    start: float
    put: float
    end: float
    profit: float
    #: Of the start and what was put in; None: there was nothing.
    change: float | None
    real: float
    real_change: float | None


def drawn(done: Replay, rows: Collection[int]) -> IntArray:
    """The columns of ``done`` a graph needs: every day of a short plan; of a long one its falls and
    its tops, the days of the table's ``rows`` and the day before each."""
    n = len(done.days)
    if n <= 2 * PARTS:
        return np.arange(n)
    said = np.array([*rows], dtype=np.int64) - int(done.days[0])
    ends = np.linspace(0, n, PARTS + 1).astype(np.int64).tolist()
    parts = [(a, done.net[a:b]) for a, b in pairwise(ends)]
    low = [a + int(np.argmin(x)) for a, x in parts]
    high = [a + int(np.argmax(x)) for a, x in parts]
    return np.unique(np.concatenate([[0, n - 1], low, high, said, np.maximum(said - 1, 0)]))


def stretches(done: Replay, cpi: CpiPath, by: Cut) -> list[Stretch]:
    """The net profit of each stretch of the plan (the module docstring)."""
    between = by == "deposits"
    if between:
        cuts = np.flatnonzero(done.deposits)
        cuts = cuts[cuts > 0]
        first, last = np.append(0, cuts), np.append(cuts, len(done.days) - 1)
    else:
        month = done.days.astype("datetime64[D]").astype("datetime64[M]").astype(np.int64)
        cuts = np.flatnonzero(np.diff(month // MONTHS[by]))
        first, last = np.append(0, cuts + 1), np.append(cuts, len(done.days) - 1)

    def ends(level: FloatArray | float) -> tuple[FloatArray, FloatArray, FloatArray]:
        """The money at each stretch's start, what was put in during it and its end, over
        ``level``."""
        deposits, net = done.deposits / level, done.net / level
        paid = np.cumsum(deposits)
        worth, put = (done.before / level, paid - deposits) if between else (net, paid)
        line = np.concatenate(([0.0], worth[cuts], net[-1:]))
        return line[:-1], np.diff(np.concatenate(([0.0], put[cuts], paid[-1:]))), line[1:]

    start, put, end = ends(1.0)
    real_start, real_put, real_end = ends(cpi.at(done.days) / float(cpi.at(int(done.days[0]))))
    out: list[Stretch] = []
    for k, (a, b) in enumerate(zip(first.tolist(), last.tolist(), strict=True)):
        # What was held on the day of the next deposit is the next stretch's.
        money = done.values[:, a : b if between else b + 1].sum(axis=1)
        stocks = len(money) - 1
        order = np.argsort(-money, kind="stable")
        most = order[money[order] > BRIEF * money.sum()].tolist()
        base, real_base = float(start[k] + put[k]), float(real_start[k] + real_put[k])
        profit, real = float(end[k]) - base, float(real_end[k]) - real_base
        out.append(
            Stretch(
                int(done.days[a]), int(done.days[b]),
                [CASH if x == stocks else x for x in most],
                float(start[k]), float(put[k]), float(end[k]),
                profit, profit / base if base > 0.0 else None,
                real, real / real_base if real_base > 0.0 else None,
            )
        )  # fmt: skip
    return out
