r"""Drawdown periods of an equity curve (XY1).

On the curve from the capital, :math:`C_0 = E_0` (the capital) and :math:`C_k = E_k` after bar
:math:`k`, with its running peak :math:`M_k = \max_{j \le k} C_j`, the drawdown is
:math:`D_k = C_k / M_k - 1` (``metrics``' own). A **period** is a run of points under water
(:math:`D_k < 0`):

* its **start** is the peak before it, the last point at :math:`D = 0`;
* its **trough** the lowest point of the run (the first one, if the lowest repeats);
* its **recovery** the first point back at the peak (:math:`D = 0` again), or none when the run
  reaches the curve's end;
* its **depth** :math:`D` at the trough (below -100% after a ruin: an equity under 0 is a debt,
  kept as it is, ADR 0053).

The deepest period's depth is the run's max drawdown, and the longest run under water its
``max_drawdown_bars``: the same curve, the same peaks. A point's day is its bar's session day (the
capital's, the first bar's); the trading days between two days are the sessions of the symbol's
calendar after the first up to the second, the calendar days their difference.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray, IntArray

#: The periods a table shows.
DEEPEST = 5


@dataclass(frozen=True, slots=True)
class Period:
    """A period, in points of the curve (0: the capital, :math:`k`: after bar :math:`k`)."""

    start: int
    trough: int
    recovery: int | None
    depth: float


def periods(equity: FloatArray, capital: float) -> list[Period]:
    """Every period of the curve, in time order (the module docstring)."""
    curve = np.concatenate(([capital], equity))
    dd = curve / np.maximum.accumulate(curve) - 1.0  # the peak is at least the capital, > 0
    edges = np.diff(np.concatenate(([0], (dd < 0).astype(np.int8), [0])))
    out: list[Period] = []
    for first, stop in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True):
        trough = int(first + np.argmin(dd[first:stop]))  # the first lowest point
        recovery = int(stop) if stop < len(curve) else None
        out.append(Period(int(first) - 1, trough, recovery, float(dd[trough])))
    return out


def deepest(found: list[Period], n: int = DEEPEST) -> list[Period]:
    """The ``n`` deepest periods, deepest first (an equal depth: the earlier one first)."""
    return sorted(found, key=lambda p: (p.depth, p.start))[:n]


def trading_days(sessions: IntArray, first: int, last: int) -> int:
    """The sessions after day ``first`` up to day ``last`` (both days since 1970-01-01)."""
    after = np.searchsorted(sessions, [first, last], side="right")
    return int(after[1] - after[0])
