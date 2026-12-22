r"""Reverse stress: the likeliest way today's real portfolio loses a chosen part of itself (RM6,
ADR 0236).

**The likeliest scenario.** Over a month, three or twelve, the holdings' shekel returns, SPY's in
dollars and the dollar's in shekels are taken as jointly Normal, with the moments of RM5's
overlapping months (``app.ledger.stress``) times the length. Among all that lose :math:`L` of the
portfolio the likeliest has the least distance
:math:`(x - \mu)^\top \Sigma^{-1} (x - \mu)`, and it is

.. math:: x^* = \mu - \frac{w^\top\mu + L}{w^\top\Sigma w}\,\Sigma w,

SPY and the dollar in it with a weight of 0. Its distance, :math:`(w^\top\mu + L)/\sigma_p`
deviations, gives the chance of losing :math:`L` or more, :math:`\Phi(-\cdot)`. What would lose
more than all of it is held at -1 and the rest solved again under that constraint
(:math:`x = \mu + \Sigma B^\top (B \Sigma B^\top)^{-1} (b - B\mu)`, a row of :math:`B` a
constraint), so the scenario loses exactly :math:`L`.

**SPY alone, the dollar alone:** the move at which RM5's own shock, the other factor staying where
it is, loses :math:`L`; found by bisection from -99% to +100%; None: no such move does.

**What happened:** today's shekels held through every period of that length since 2000, or since the
paths measure the portfolio (``stress.since``): the share of the starts that lost :math:`L` or more,
how many such periods do not overlap (each counted from the first start after the one before it
ended), and the worst.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from statistics import NormalDist

import numpy as np

from app.ledger import stress
from app.ledger.performance import EMPTY, FloatArray

FLOOR, CEILING, CLOSE = -0.99, 1.0, 1e-7


@dataclass(frozen=True, slots=True)
class Move:
    """What SPY (in dollars) and the dollar (in shekels) do."""

    spy: float
    dollar: float


@dataclass(frozen=True, slots=True)
class Happened:
    since: date
    starts: int
    share: float
    times: int
    worst: float
    worst_end: date


@dataclass(frozen=True, slots=True)
class Reverse:
    #: The shekels measured, the loss (a fraction of them) and the months it was read from.
    covered: float
    loss: float
    months: int
    chance: float
    deviations: float
    likeliest: Move
    lines: list[stress.Line]
    #: SPY's move with the dollar at 0, and the dollar's with SPY at 0.
    spy_alone: float | None
    dollar_alone: float | None
    happened: Happened | None


def likeliest(w: FloatArray, mu: FloatArray, cov: FloatArray, loss: float) -> FloatArray:
    """The scenario of least distance that loses ``loss``, nothing below -1 (module docstring)."""
    fixed: list[int] = []
    while True:
        b = np.vstack([w, np.eye(len(w))[fixed]])
        goal = np.array([-loss, *[-1.0] * len(fixed)])
        gain = cov @ b.T
        x = mu + gain @ np.linalg.lstsq(b @ gain, goal - b @ mu, rcond=None)[0]
        x[fixed] = -1.0
        worst = int(np.argmin(x))
        if x[worst] >= -1:
            return x
        fixed.append(worst)


def _alone(p: stress.Portfolio, loss: float, months: float, *, dollar: bool) -> float | None:
    def at(s: float) -> stress.Shocked | None:
        typed = (None, s) if dollar else (s, None)
        return stress.shock(p, *typed, together=False, months=months)

    lo, hi = FLOOR, CEILING
    low, high = at(lo), at(hi)
    if low is None or high is None or (low.change + loss) * (high.change + loss) > 0:
        return None
    falls = low.change + loss < 0
    while hi - lo > CLOSE:
        mid = (lo + hi) / 2
        got = at(mid)
        assert got is not None  # noqa: S101 - as at the ends
        if (got.change + loss < 0) == falls:
            lo = mid
        else:
            hi = mid
    return hi


def happened(p: stress.Portfolio, loss: float, days: int) -> Happened | None:
    if (since := stress.since(p)) is None:
        return None
    first = int(np.searchsorted(p.grid, since.toordinal()))
    n = len(p.grid) - first - days
    if n <= 0:
        return None
    start, end = np.full(n, p.riskless), np.full(n, p.riskless)
    for c in p.columns:
        factor = c.growth if c.k == 0 else c.growth * (1 + c.k * (p.dollar - 1))
        level = np.cumprod(np.where(np.isfinite(factor), factor, 1.0))[first:]
        known = np.arange(first, first + n) >= c.start
        start += c.value * known
        end += np.where(known, c.value * level[days:] / level[:-days], 0.0)
    if (start <= EMPTY).any():
        return None
    change = end / start - 1
    lost = np.flatnonzero(change <= -loss)
    times, free = 0, 0
    for i in lost:
        if i >= free:
            times, free = times + 1, int(i) + days
    worst = int(np.argmin(change))
    return Happened(
        since=since,
        starts=n,
        share=len(lost) / n,
        times=times,
        worst=float(change[worst]),
        worst_end=date.fromordinal(int(p.grid[first + worst + days])),
    )


def reverse(p: stress.Portfolio, loss: float, days: int, *, shekels: bool = False) -> Reverse | str:
    """Losing ``loss`` (a fraction of what is measured, or ``shekels``) over ``days`` weekdays; or
    why it is not computed."""
    if p.spy is None:
        return "No history of SPY"
    dollar = stress.month(p.dollar)
    kept: list[tuple[stress.Column, FloatArray]] = []
    for c in p.columns:
        month = (1 + stress.month(c.growth)) * (1 + c.k * dollar) - 1
        if np.isfinite(month).sum() >= stress.MIN_ROWS:
            kept.append((c, month))
    made = np.column_stack([*(m for _, m in kept), stress.month(p.spy), dollar])
    made = made[np.isfinite(made).all(axis=1)]
    v = np.array([*(c.value for c, _ in kept), 0.0, 0.0])
    covered = float(p.riskless + v.sum())
    if len(made) < stress.MIN_ROWS or covered <= EMPTY or not kept:
        return "Too little history of SPY, the dollar or your holdings"
    lost = loss / covered if shekels else loss
    w = v / covered
    if lost >= w[w > 0].sum():
        return "More than everything that can fall is worth"
    months = days / stress.MONTH
    mu, cov = months * made.mean(axis=0), months * np.cov(made, rowvar=False, bias=True)
    variance = float(w @ cov @ w)
    if variance <= 0:
        return "Nothing moved in its history"
    x = likeliest(w, mu, cov, lost)
    deviations = float(w @ mu + lost) / math.sqrt(variance)
    return Reverse(
        covered=covered,
        loss=lost,
        months=len(made),
        chance=NormalDist().cdf(-deviations),
        deviations=deviations,
        likeliest=Move(float(x[-2]), float(x[-1])),
        lines=stress.merged(_lines(kept, x)),
        spy_alone=_alone(p, lost, months, dollar=False),
        dollar_alone=_alone(p, lost, months, dollar=True),
        happened=happened(p, lost, days),
    )


def _lines(kept: Sequence[tuple[stress.Column, FloatArray]], x: FloatArray) -> list[stress.Line]:
    return [stress.Line(c.name, c.value, float(x[j])) for j, (c, _) in enumerate(kept)]
