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
constraint; which are held is ``likeliest``'s), so the scenario loses exactly :math:`L`.

**SPY alone, the dollar alone:** the move at which RM5's own shock, the other factor staying where
it is, loses :math:`L`: the smallest one from -99% to +100%, found by steps of 0.5% and then
bisection; None: no such move does.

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

FLOOR, CLOSE = -0.99, 1e-7
#: The moves from -99% to +100% between which a crossing is looked for.
MOVES = 400
#: How far below -1 is rounding.
NEAR = 1e-9
#: Turns of the active set, a column: it takes one or two.
TURNS = 10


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


def likeliest(w: FloatArray, mu: FloatArray, cov: FloatArray, loss: float) -> FloatArray | None:
    """The scenario of least distance that loses ``loss``, nothing below -1 (module docstring), by
    Lawson and Hanson's active set (1974): what would lose the most below -1 is held at it, and one
    whose push ``y`` would turn to hold it down no longer is. None: nothing that moves as they did
    loses it (what would have to fall never moved)."""
    b = np.vstack([w, np.eye(len(w))])
    gain = cov @ b.T
    q, short = b @ gain, np.array([-loss, *[-1.0] * len(w)]) - b @ mu
    y, on = np.zeros(len(b)), np.arange(len(b)) == 0  # the loss, then each at -1
    for _ in range(TURNS * len(b)):
        while True:
            to = np.zeros(len(b))
            to[on] = np.linalg.lstsq(q[np.ix_(on, on)], short[on], rcond=None)[0]
            turned = on & (to <= 0)
            turned[0] = False
            if not turned.any():
                break
            share = np.full(len(b), np.inf)
            share[turned] = y[turned] / (y[turned] - to[turned])
            first = int(np.argmin(share))
            y += share[first] * (to - y)
            y[first], on[first] = 0.0, False
        y = to
        x = mu + gain @ y
        x[on[1:]] = -1.0
        worst = int(np.argmin(x))
        if x[worst] >= -1 - NEAR:
            x = np.maximum(x, -1.0)
            return x if abs(w @ x + loss) < CLOSE else None
        on[worst + 1] = True
    return None


def _alone(p: stress.Portfolio, loss: float, months: float, *, dollar: bool) -> float | None:
    """By ``stress.shock``'s formula (a test compares them), at every move at once: a holding's own
    return is a line in the move, no lower than -1."""
    assert p.spy is not None  # noqa: S101 - as in reverse
    f = np.column_stack([stress.month(p.spy), stress.month(p.dollar)])
    known = np.isfinite(f).all(axis=1)
    lines: list[tuple[float, float, float, float]] = []
    for c in p.columns:
        still = moved = 0.0
        if not c.cash:
            own = stress.month(c.growth)
            rows = known & np.isfinite(own)
            if rows.sum() < stress.MIN_ROWS:
                continue
            still, moved = (
                stress.expected(own[rows], f[rows], at, months)
                for at in ((0.0, 0.0), (0.0, 1.0) if dollar else (1.0, 0.0))
            )
        lines.append((c.value, c.k * dollar, still, moved - still))
    v, k, still, slope = np.array(lines).T
    covered = p.riskless + v.sum()

    def beyond(s: FloatArray) -> np.ndarray:
        own = np.maximum(still + np.multiply.outer(s, slope), -1.0)
        return ((1 + own) * (1 + np.multiply.outer(s, k)) - 1) @ v / covered < -loss

    if beyond(np.zeros(1))[0]:  # the drift alone loses more: no move is needed
        return 0.0
    # Both ways and not the two ends alone: a holding that falls as the dollar rises can lose the
    # loss at a small move and more than it at both ends.
    moves = np.linspace(FLOOR, 1.0, MOVES)
    lost = beyond(moves)
    found: list[float] = []
    for i in np.flatnonzero(lost[1:] != lost[:-1]):
        lo, hi = moves[i], moves[i + 1]
        while hi - lo > CLOSE:
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if beyond(np.array([mid]))[0] == lost[i] else (lo, mid)
        found.append(float(hi))
    return min(found, key=abs, default=None)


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
    if x is None:
        return "Nothing that moves as your holdings did loses this much"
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
