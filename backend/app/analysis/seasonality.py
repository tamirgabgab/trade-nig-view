r"""Seasonality of a symbol's daily returns (SA1): by month of the year, by day of the week and
at the turn of the month, each cell against the rest, with Holm over every cell.

**The unit is the daily return**, in all three cuts, dated by the bar's exchange day:

.. math::  r_t = \ln(C_t / C_{t-1}) \ \text{(log)} \qquad r_t = C_t / C_{t-1} - 1 \ \text{(simple)}

so a Monday's return spans the previous trading day's close to Monday's (Friday's, or Thursday's
on the Tel Aviv exchange before its Monday-Friday week of 2026-01-05). The first and the last
calendar month of the history are left out: the first may start mid-month and the last is still
running, and the turn of the month needs whole months.

**Cuts.** Month of the year (the months present), day of the week (the weekdays present: a
crypto has seven, a Tel Aviv stock had Sundays) and the turn of the month: its last trading day
and the first ``turn_first`` (:data:`TURN_FIRST`) trading days of the next, against the rest,
counted in the symbol's own trading days.

**Each cell** has :math:`n`, the mean :math:`\bar r`, the share of :math:`r > 0`, and from
:math:`n \ge` ``min_n`` (:data:`MIN_N`; Settings > Quant, DEF13) the 95% interval
:math:`\bar r \pm z_{0.975}\, s/\sqrt n` (sample :math:`s`, :math:`z_{0.975} = 1.959964`) and
Welch's comparison with the other cells of its cut (the null: the same mean as the rest, not
zero, so a stock's drift alone is not seasonality):

.. math::  z = \frac{\bar r_c - \bar r_{\bar c}}{\sqrt{s_c^2/n_c + s_{\bar c}^2/n_{\bar c}}},
           \qquad p = \operatorname{erfc}(|z| / \sqrt 2)

both from the normal law (no Student t without scipy; from :math:`n = 30` its 97.5% quantile is
2.045 against 1.960). The turn of the month is one comparison, shown on its row. The returns are
taken as independent, which daily returns nearly are.

**Holm** (1979) over every comparison of the three cuts, :math:`m` of them: with
:math:`p_{(1)} \le \dots \le p_{(m)}`,

.. math::  \tilde p_{(i)} = \max_{j \le i} \min\bigl(1,\ (m - j + 1)\, p_{(j)}\bigr)

which controls the chance of any false finding at the level read off :math:`\tilde p`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np
import numpy.typing as npt

from app.models.bars import SECONDS_PER_DAY

Kind = Literal["log", "simple"]
MIN_N = 30
TURN_FIRST = 3
Z975 = 1.959963984540054
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True, slots=True)
class Cell:
    label: str
    n: int
    mean: float
    positive: float  # the share of days up, 0..1
    ci: tuple[float, float] | None  # from MIN_N days
    p: float | None  # against the rest of its cut; None below MIN_N on either side
    p_holm: float | None = None


@dataclass(frozen=True, slots=True)
class Seasonality:
    first: int  # the first and last day kept, UTC epoch seconds of the day
    last: int
    months: list[Cell]
    weekdays: list[Cell]
    turn: list[Cell]  # the turn of the month, then the rest


def holm(p: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """Holm's adjusted p-values, in the order given (module docstring)."""
    values = np.asarray(p, dtype=np.float64)
    m = len(values)
    order = np.argsort(values, kind="stable")
    stepped = np.minimum(1.0, (m - np.arange(m)) * values[order])
    out = np.empty(m)
    out[order] = np.maximum.accumulate(stepped)
    return out


def _cell(
    label: str, inside: npt.NDArray[np.float64], rest: npt.NDArray[np.float64], min_n: int
) -> Cell:
    n = len(inside)
    mean = float(inside.mean())
    ci = p = None
    if n >= min_n:
        half = Z975 * float(inside.std(ddof=1)) / math.sqrt(n)
        ci = (mean - half, mean + half)
        if len(rest) >= min_n:
            se = math.sqrt(inside.var(ddof=1) / n + rest.var(ddof=1) / len(rest))
            gap = mean - float(rest.mean())
            # Both sides constant (se == 0): equal, or apart with certainty.
            p = math.erfc(abs(gap / se) / math.sqrt(2)) if se > 0 else float(gap == 0)
    return Cell(label, n, mean, float((inside > 0).mean()), ci, p)


def _cut(
    labels: tuple[str, ...], keys: npt.NDArray[np.int64], r: npt.NDArray[np.float64], min_n: int
) -> list[Cell]:
    return [_cell(labels[k], r[keys == k], r[keys != k], min_n) for k in map(int, np.unique(keys))]


def seasonality(
    time: npt.ArrayLike,
    close: npt.ArrayLike,
    kind: Kind = "log",
    min_n: int = MIN_N,
    turn_first: int = TURN_FIRST,
) -> Seasonality | None:
    """The three cuts of the daily returns (module docstring); None without a whole month.
    The closes must be positive (a spread that crosses zero has no return): ValueError."""
    days = np.asarray(time, dtype=np.int64) // SECONDS_PER_DAY
    c = np.asarray(close, dtype=np.float64)
    if (c <= 0).any():
        raise ValueError("a close at or under zero has no return")
    r = np.log(c[1:] / c[:-1]) if kind == "log" else c[1:] / c[:-1] - 1
    days = days[1:]
    dates = days.astype("datetime64[D]")
    month = dates.astype("datetime64[M]")
    if len(r) == 0:
        return None
    keep = (month > month[0]) & (month < month[-1]) & np.isfinite(r)
    if not keep.any():
        return None
    r, days, month = r[keep], days[keep], month[keep]
    starts = np.r_[True, month[1:] != month[:-1]]
    ends = np.r_[month[1:] != month[:-1], True]
    nth = np.arange(len(r)) - np.maximum.accumulate(np.where(starts, np.arange(len(r)), 0))
    turn = (nth < turn_first) | ends

    months = _cut(MONTHS, (month.astype(np.int64) % 12), r, min_n)
    weekdays = _cut(WEEKDAYS, (days + 3) % 7, r, min_n)  # 1970-01-01 was a Thursday
    # One comparison: shown on the turn's row, the rest's row has no p of its own.
    turns = [
        _cell("Turn of month", r[turn], r[~turn], min_n),
        replace(_cell("Rest of month", r[~turn], r[turn], min_n), p=None),
    ]
    cells = [*months, *weekdays, *turns]
    tested = [i for i, cell in enumerate(cells) if cell.p is not None]
    if tested:
        adjusted = holm([cells[i].p or 0.0 for i in tested])
        for i, q in zip(tested, adjusted, strict=True):
            cells[i] = replace(cells[i], p_holm=float(q))
    a, b = len(months), len(months) + len(weekdays)
    return Seasonality(
        int(days[0]) * SECONDS_PER_DAY,
        int(days[-1]) * SECONDS_PER_DAY,
        cells[:a],
        cells[a:b],
        cells[b:],
    )
