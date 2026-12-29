r"""The real portfolio's falls from its peak (DH0, ADR 0290).

On :math:`G`, 1 grown by the time-weighted return, so that a withdrawal is no fall and a deposit no
recovery. A fall is a drawdown period of the backtest's (``app.backtest.drawdowns``: from the last
day at the peak, through the first lowest one, to the first day back at it), read on every calendar
day. A weekend repeats its Friday, so a peak is dated by the last weekday that had it.

Beside each fall, what the benchmark did from the same peak's day to the same trough's:
:math:`B_{trough} / B_{peak} - 1`. A fall from the first day is measured from the
money put in, before that day's move, so the benchmark's is from the day before.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from app.backtest import drawdowns
from app.ledger.performance import FloatArray

#: Decimals of the growth: the last bit of a product is no fall.
_PLACES = 12


@dataclass(frozen=True, slots=True)
class Fall:
    start: date
    trough: date
    #: The first day back at the peak; None: not yet.
    recovery: date | None
    depth: float
    #: Calendar days.
    days_down: int
    days_to_recover: int | None
    #: To the recovery, or to the last day.
    days: int
    #: The benchmark's return from ``start`` to ``trough``; None: no price on one of them.
    benchmark: float | None


def falls(
    days: Sequence[date],
    growth: FloatArray,
    bench: FloatArray | None,
    before: float = math.nan,
) -> tuple[list[Fall], float]:
    """The deepest falls, deepest first, and how far below its peak the last day is (0: at it);
    ``before`` is the benchmark on the day before the first (NaN: not known)."""
    if not len(days):
        return [], 0.0
    grown = np.round(growth, _PLACES)
    out: list[Fall] = []
    for p in drawdowns.deepest(drawdowns.periods(grown, 1.0)):
        # A point is after its day; the first one, the money before any day, is the first day's.
        a, b = max(p.start - 1, 0), p.trough - 1
        while a > 0 and days[a].weekday() >= 5 and grown[a - 1] == grown[a]:  # noqa: PLR2004
            a -= 1
        c = None if p.recovery is None else p.recovery - 1
        moved = math.nan
        if bench is not None:
            moved = float(bench[b] / (before if p.start == 0 else bench[a]) - 1.0)
        out.append(
            Fall(
                start=days[a],
                trough=days[b],
                recovery=None if c is None else days[c],
                depth=p.depth,
                days_down=(days[b] - days[a]).days,
                days_to_recover=None if c is None else (days[c] - days[b]).days,
                days=(days[-1 if c is None else c] - days[a]).days,
                benchmark=moved if math.isfinite(moved) else None,
            )
        )
    peak = max(1.0, float(grown.max()))
    return out, float(grown[-1]) / peak - 1.0
