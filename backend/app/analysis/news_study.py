r"""News event study (E9, ADR 0080): what a symbol did around its unusual news days, against SPY.

The **excess return** of day :math:`t` is the symbol's daily log return minus SPY's on the same
day (the symbol's own when it is SPY), so a day the whole market moved is not taken for news:

.. math:: a_t = \ln\frac{C_t}{C_{t-1}} - \ln\frac{S_t}{S_{t-1}}.

The **events** are the unusual news days (``app.indicators.news.unusual``) whose window
:math:`a_{t-5}, \dots, a_{t+10}` is known; an unusual day at most ``AFTER`` days after the last
counted one is part of its story and is skipped, so no counted event falls in another's days after.
For each offset :math:`k \in [-5, 10]`, over the :math:`n` events:

.. math::
    \bar a_k = \frac1n \sum a_{t+k}, \qquad
    \overline{|a|}_k = \frac1n \sum |a_{t+k}|, \qquad
    \text{CI}_{95} = \bar x \pm 1.96\,\frac{s}{\sqrt n}

(:math:`s` the sample's standard deviation, ``ddof=1``; no interval under two events). The
**other days** are every known day that is not unusual: their mean :math:`\bar a` (the direction)
and :math:`\overline{|a|}` (the size of a move), one number each. The signed mean says whether the
news moved the price one way on average (without sentiment, usually not); the absolute mean says
whether it moved it more than usual.

Caveats: the events of one symbol are few, and the interval ignores the other days' own error and
any overlap of a day's before-window with an earlier event's after-window. A study, not a backtest
and not advice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.analysis.conditions import BoolArray
from app.analysis.events import Z_95
from app.models.bars import FloatArray, IntArray

BEFORE, AFTER = 5, 10
OFFSETS = tuple(range(-BEFORE, AFTER + 1))


@dataclass(frozen=True, slots=True)
class Band:
    """A mean per offset with its 95 % interval (NaN under two events)."""

    mean: FloatArray
    lo: FloatArray
    hi: FloatArray


@dataclass(frozen=True, slots=True)
class NewsStudy:
    events: IntArray  # the counted unusual days (bar indexes)
    signed: Band
    absolute: Band
    other_signed: float  # the mean excess return of the other days
    other_absolute: float  # their mean absolute excess return


def excess(close: FloatArray, bench: FloatArray | None) -> FloatArray:
    """:math:`a_t`; ``NaN`` on the first day and where a close is missing."""
    out = np.full(len(close), np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.diff(np.log(close))
        out[1:] = r if bench is None else r - np.diff(np.log(bench))
    return out


def _band(x: FloatArray) -> Band:
    """Means of the columns of ``x`` (events x offsets) with their intervals."""
    n = len(x)
    if n == 0:
        nan = np.full(x.shape[1], np.nan)
        return Band(nan, nan.copy(), nan.copy())
    mean = x.mean(axis=0)
    se = x.std(axis=0, ddof=1) / math.sqrt(n) if n >= 2 else np.full(x.shape[1], np.nan)  # noqa: PLR2004
    return Band(mean, mean - Z_95 * se, mean + Z_95 * se)


def study(a: FloatArray, unusual: BoolArray) -> NewsStudy:
    """The study of the excess returns ``a`` around the ``unusual`` days."""
    n = len(a)
    offsets = np.asarray(OFFSETS)
    kept: list[int] = []
    for t in np.flatnonzero(unusual).tolist():
        if t - BEFORE < 0 or t + AFTER >= n or (kept and t - kept[-1] <= AFTER):
            continue
        if np.isfinite(a[t + offsets]).all():
            kept.append(t)
    events = np.asarray(kept, dtype=np.int64)
    window = a[events[:, None] + offsets] if len(events) else np.empty((0, len(offsets)))
    other = a[np.isfinite(a) & ~unusual]
    return NewsStudy(
        events=events,
        signed=_band(window),
        absolute=_band(np.abs(window)),
        other_signed=float(other.mean()) if len(other) else math.nan,
        other_absolute=float(np.abs(other).mean()) if len(other) else math.nan,
    )
