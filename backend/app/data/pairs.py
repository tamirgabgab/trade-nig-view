"""Pair symbols (LP7, ADR 0158): two market symbols as one series, a ratio or a spread.

The legs are joined on time (an inner join: a bar missing in one leg is missing in the pair, never
filled). With :math:`f(x, y) = x / y` (``ratio``) or :math:`x - y` (``spread``):

.. math::

    O_t = f(O^A_t, O^B_t), \\quad C_t = f(C^A_t, C^B_t), \\quad
    H_t = \\max(O_t, C_t), \\quad L_t = \\min(O_t, C_t)

A pair has no true range inside the bar (the legs' highs need not happen at the same moment), so
the high and low span only the open and the close. ``adj_close`` is :math:`f` of the legs'
``adj_close``. No volume.

A leg in shekels paired with one in dollars is first put in dollars (:func:`in_dollars`): each bar
divided by the last shekels-per-dollar rate published *before* its day, so no bar sees a rate
that was not yet known (the Bank of Israel publishes in the afternoon, Yahoo's close comes after
both exchanges close). A bar with no earlier rate is left out.

Each bar of the pair uses only the legs' bars at its own time and rates before its day: no
lookahead.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.models.bars import BarFrame, FloatArray, IntArray

Op = Literal["ratio", "spread"]


@dataclass(frozen=True, slots=True)
class Rate:
    """Shekels per dollar by day (day numbers since 1970-01-01, ascending)."""

    days: IntArray
    values: FloatArray

    def before(self, days: IntArray) -> FloatArray:
        """The last rate published strictly before each day (NaN when there is none)."""
        index = np.searchsorted(self.days, days, side="left") - 1
        if len(self.values) == 0:  # no rate read yet: every bar is left out
            return np.full(len(index), np.nan)
        return np.where(index >= 0, self.values[np.maximum(index, 0)], np.nan)


def in_dollars(frame: BarFrame, days: IntArray, rate: Rate) -> BarFrame:
    """``frame`` (shekels) in dollars: each bar divided by :meth:`Rate.before` its day ``days``;
    the bars with no earlier rate left out."""
    r = rate.before(days)
    keep = np.isfinite(r)
    frame, r = frame.take(keep), r[keep]
    return BarFrame(
        time=frame.time,
        open=frame.open / r,
        high=frame.high / r,
        low=frame.low / r,
        close=frame.close / r,
        adj_close=frame.adj_close / r,
        volume=frame.volume,
        session=frame.session,
    )


def _f(op: Op, x: FloatArray, y: FloatArray) -> FloatArray:
    return x / y if op == "ratio" else x - y


def pair_bars(a: BarFrame, b: BarFrame, op: Op) -> BarFrame:
    """The pair of ``a`` and ``b`` on the times both have (``a``'s sessions kept)."""
    _, ia, ib = np.intersect1d(a.time, b.time, assume_unique=True, return_indices=True)
    a, b = a.take(ia), b.take(ib)
    opens, closes = _f(op, a.open, b.open), _f(op, a.close, b.close)
    return BarFrame(
        time=a.time,
        open=opens,
        high=np.maximum(opens, closes),
        low=np.minimum(opens, closes),
        close=closes,
        adj_close=_f(op, a.adj_close, b.adj_close),
        volume=np.zeros(len(a), dtype=np.float64),
        session=a.session,
    )
