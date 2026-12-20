"""The fan and the scatter's colours (TY8, ADR 0207).

The fan is each option's real net worth month by month over many realizations: Simulate's worlds,
or Run history's windows aligned by the month from each one's first day. On month :math:`k` of a
realization starting on day :math:`d_0` the value is read on day
:math:`d_k = \\min(d_0 + k \\text{ months}, d_T)`, the last month being the end day :math:`d_T`.
Months are drawn every :math:`s = \\lceil M / 240 \\rceil` of the :math:`M` whole months, and the
last.

On a month :math:`k < K` the net worth is :func:`app.planner.study.real_path`'s, the last point at
or before :math:`d_k` (before any exit cost or tax); on the last it is the net real end value.

The odds one option leads another follow the objective as if the plan ended on that month, before
the exit costs: the end value is the net worth there; the average is the area under the path up to
:math:`t_k` over :math:`t_k` (the path held flat from its last point to :math:`t_k`); the drawdown
penalty is the net worth there times :math:`\\max(1 - \\pi D_k, 0)`, :math:`D_k` the deepest fall up
to :math:`t_k`. Their last month is the objective itself (``side_objective``). A goal and a slope
have no value on the way, so they follow the net worth, the last month the net end value.

The scatter's colours, per realization: the yearly return in shekels of the first option's mix
that has one (A to D), dividends in (in its prices, and an assumed yield), before fees and tax, its
weights restored at each month start, and the CPI's yearly rate, each from the first day to the
end.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta

import numpy as np

from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.inflation import month_starts
from app.planner.market import AssetData
from app.planner.objective import Kind, Objective
from app.planner.paths import monthly
from app.planner.scenario import PairResult, SideResult
from app.planner.study import YEAR_DAYS, real_path, side_objective

#: At most this many months are drawn, and the last.
POINTS = 240
#: The bands' percentiles.
BANDS = (10, 25, 50, 75, 90)
#: Objectives with a value on the way; the others follow the net worth.
ON_THE_WAY = frozenset({Kind.END_VALUE, Kind.AVERAGE, Kind.DRAWDOWN})


def drawn_months(first: int, end: int) -> list[int]:
    """The months drawn from day ``first`` to day ``end``: every :math:`s`-th whole month from 0,
    and the last (the end day, ``months[-1]``, which counts a part of a month as one)."""
    start, last = EPOCH + timedelta(days=first), EPOCH + timedelta(days=end)
    whole = (last.year - start.year) * 12 + last.month - start.month
    whole -= add_months(start, whole) > last
    step = max(1, math.ceil(whole / POINTS))
    return [*range(0, whole, step), whole + (add_months(start, whole) < last)]


def month_days(result: PairResult, months: Sequence[int]) -> IntArray:
    """The day of each month counted from the realization's first day, capped at its end day; the
    last month is the end day."""
    first, end = EPOCH + timedelta(days=int(result.days[0])), day_number(result.end)
    days = [min(day_number(add_months(first, k)), end) for k in months[:-1]]
    return np.array([*days, end], dtype=np.int64)


def by(chosen: Objective) -> Kind:
    """The objective the odds follow: a goal and a slope follow the end value."""
    return chosen.kind if chosen.kind in ON_THE_WAY else Kind.END_VALUE


def side_months(
    result: PairResult, side: SideResult, days: IntArray, chosen: Objective
) -> tuple[FloatArray, FloatArray]:
    """One option's real net worth on ``days`` and its objective as if the plan ended there."""
    times, worth = real_path(result, side)
    t = (days - int(result.days[0])) / YEAR_DAYS
    at = np.maximum(np.searchsorted(times, t, side="right") - 1, 0)
    held = worth[at]
    kind = by(chosen)
    if kind is Kind.AVERAGE:
        area = np.concatenate([[0.0], np.cumsum((worth[1:] + worth[:-1]) / 2 * np.diff(times))])
        span = np.where(t > 0, t, 1.0)
        value = np.where(t > 0, (area[at] + held * (t - times[at])) / span, held)
    elif kind is Kind.DRAWDOWN:
        path = np.maximum(worth, 0.0)
        peak = np.maximum.accumulate(path)
        falls = np.divide(peak - path, peak, out=np.zeros_like(path), where=peak > 0)
        kept = np.maximum(1.0 - chosen.penalty * np.maximum.accumulate(falls)[at], 0.0)
        value = np.where(held > 0, held * kept, held)
    else:
        value = held.copy()
    net = held.copy()
    net[-1] = side.wealth_real
    value[-1] = side_objective(result, side, chosen) if kind is chosen.kind else side.wealth_real
    return net, value


def realization(
    result: PairResult, months: Sequence[int], chosen: Objective
) -> tuple[FloatArray, FloatArray]:
    """Every option's real net worth and objective on the months, ``(options, months)`` each."""
    days = month_days(result, months)
    pairs = [side_months(result, side, days, chosen) for side in result.options]
    return np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])


@dataclass(frozen=True, slots=True)
class Fan:
    #: ``(len(BANDS), options, months)``.
    bands: FloatArray
    #: :math:`P(s_x > s_y)` on each month, a tie counting half.
    lead: FloatArray
    #: ``(options, months)``: the share of realizations each option scores highest, a tie of
    #: :math:`k` options giving each :math:`1/k`.
    best: FloatArray


def fan(worth: FloatArray, scores: FloatArray, pair: tuple[int, int]) -> Fan:
    """The bands of ``worth`` and the odds on ``scores``, each ``(realizations, options,
    months)``."""
    x, y = scores[:, pair[0]], scores[:, pair[1]]
    top = scores == scores.max(axis=1, keepdims=True)
    return Fan(
        bands=np.percentile(worth, BANDS, axis=0),
        lead=np.where(x > y, 1.0, np.where(x == y, 0.5, 0.0)).mean(axis=0),
        best=(top / top.sum(axis=1, keepdims=True)).mean(axis=0),
    )


def mix_return(mix: Sequence[AssetData], first: int, end: int) -> float | None:
    """The yearly return in shekels of ``mix`` from day ``first`` to day ``end`` (see the module
    docstring); None where an asset has no bar on ``first``."""
    starts = month_starts(first, end)
    points = np.concatenate([[first], starts[(starts > first) & (starts < end)], [end]])
    span = np.diff(points) / YEAR_DAYS
    total = sum(a.weight for a in mix)
    growth = np.zeros(len(span))
    for asset in mix:
        values = asset.close * asset.factor * asset.fx
        known = np.isfinite(values)
        level = monthly(asset.days[known], values[known], points)
        growth += asset.weight / total * level[1:] / level[:-1] * (1 + asset.dividend_yield) ** span
    years = float(span.sum())
    whole = float(np.prod(growth))
    return whole ** (1 / years) - 1 if math.isfinite(whole) and whole > 0 else None


def inflation_rate(result: PairResult) -> float:
    """The CPI's yearly rate from the realization's first day to its end."""
    first, end = int(result.days[0]), day_number(result.end)
    ratio = float(result.cpi.at(end)) / float(result.cpi.at(first))
    return ratio ** (YEAR_DAYS / (end - first)) - 1
