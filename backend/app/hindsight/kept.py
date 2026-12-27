r"""A range the whole account is kept in (MX4, ADR 0283): on every switch day each stock's share is
brought between its least and its most. On a buying day between two of them nothing is sold, and
what is in hand is split inside the range.

**What makes it hard.** A share is of the account, so what one shekel may do depends on where all
the others are, and the route's recursion does not hold. With :math:`x_a(i, j)` the shekels put in
stock :math:`a` on day :math:`i` and sold on :math:`j`, and :math:`g_a(i, d)` what one of them is
worth on day :math:`d`, the account on a switch day is :math:`V_a(d) = \sum_{i \le d < j} x_a(i, j)
g_a(i, d)`, and the range says :math:`V(d) = T(d)\,w` for some :math:`w` in the box :math:`W_d`; on
another buying day it says so of what is put in, :math:`V_a(d) = \sum_j x_a(d, j)`.

**Prices.** A price :math:`\pi_a(d)`, any number, on each share lets the recursion back in: a plan
in the range gives nothing up when every shekel of :math:`V_a(d)` is paid

.. math:: \max_{w \in W_d} w \cdot \pi(d) - \pi_a(d)

since these payments add up to no less than nothing. So the best route with them, by the recursion
of ``route``, is a **bound** whatever the prices are, and the lowest one is the linear programme's
own answer (weak and strong duality). The prices go down the slope of the bound, which is
:math:`T(d) w^* - V(d)`, by Adam's steps; for a slope to follow, the maximum of the recursion is
smoothed to a :math:`p`-norm, sharper from step to step. The bound itself is by the maximum.

They start from the prices that are right when everything is sold on every decision: with no tax and
no costs those are the answer.

**The plan.** The shares the smoothed routes hold, averaged over the last steps and brought inside
the range, are a real plan, and so are the best shares for each stretch by itself, the ones the
first prices choose. The better of the two is improved: a part of one day's share is moved to
another stock while that leaves more (``mix.leaves``), a day at a time. The answer is between the
plan and the bound.

A loss counts in the bound as in ``table``: given back whole on the best day there is. The bound
leaves out the conversion fee.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

import numpy as np

from app.hindsight.mix import World, leaves
from app.hindsight.spec import CASH
from app.models.bars import FloatArray, IntArray

#: The most and the least steps of the prices, the legs read in all of them, and the lots the plan's
#: moves read: about 10 seconds each.
STEPS, FEWEST, LEGS, LOTS = 300, 40, 130_000_000, 300_000_000
#: The first step, as a share of what a shekel is worth; the sharpness of the first and last norms.
STEP, SHARP = 0.01, (1000.0, 10_000.0)
#: The part of the steps whose routes make the plan.
LAST = 0.4
#: The parts of a day's share moved at a time.
PARTS = (1.0, 0.2, 0.05, 0.01)
#: Less than this of a share is nothing.
NONE = 1e-9


class Kept(NamedTuple):
    #: ``[day of trade, asset]``: the shares the account is brought to, cash last.
    shares: FloatArray
    left: float
    bound: float


class _Box(NamedTuple):
    """The least and the most share of each asset on each decision, cash last."""

    least: FloatArray
    most: FloatArray

    @classmethod
    def of(cls, w: World, days: IntArray, least: FloatArray, most: FloatArray, *,
           invested: bool) -> _Box:  # fmt: skip
        trades = w.trades[:CASH, days].T
        low, high = np.where(trades, least, 0.0), np.where(trades, most, 0.0)
        rest = 1.0 - np.minimum(high.sum(axis=1), 1.0) if invested else np.ones(len(days))
        return cls(np.column_stack([low, np.zeros(len(days))]), np.column_stack([high, rest]))

    def best(self, prices: FloatArray) -> FloatArray:
        """The shares with the highest price on each day."""
        out, rows = self.least.copy(), np.arange(len(prices))
        left = 1.0 - out.sum(axis=1)
        for a in np.argsort(-prices, axis=1).T:
            more = np.minimum(self.most[rows, a] - self.least[rows, a], left)
            out[rows, a] += more
            left = left - more
        return out

    def nearest(self, shares: FloatArray) -> FloatArray:
        """``shares`` moved by one sum a day, cut to the box, that makes them the whole."""
        low, high = np.full((len(shares), 1), -2.0), np.full((len(shares), 1), 2.0)
        for _ in range(60):
            by = (low + high) / 2.0
            over = np.clip(shares + by, self.least, self.most).sum(axis=1, keepdims=True) > 1.0
            low, high = np.where(over, low, by), np.where(over, by, high)
        return np.clip(shares + low, self.least, self.most)


class _Legs(NamedTuple):
    """``[asset, i, j]``: what a shekel put in on one day of trade and sold on another leaves, the
    taxable loss of it, and ``[decision, asset, i]`` what of it the range is of."""

    net: FloatArray
    loss: FloatArray
    worth: FloatArray

    @classmethod
    def of(cls, w: World, days: IntArray) -> _Legs:
        value = w.grown.transpose(1, 2, 0)
        result = value * w.taxed.transpose(1, 2, 0)
        sell = np.where(np.arange(len(value)) < len(value) - 1, w.brings / w.enters, 1.0)
        sales = w.switches | w.stops
        cash = np.arange(len(value)) == len(value) - 1
        # A stock is not held past its last bar; cash waits for any later day.
        gone = np.cumsum(w.stops, axis=1) - w.stops > 0
        can = (value > 0.0) & (w.buys[:, None] | w.switches[:, None] | cash[:, None, None])
        can &= w.trades[:, :, None] & (sales & ~gone | cash[:, None])[:, None, :]
        worth = w.grown[days].copy()
        for k, d in enumerate(days.tolist()):
            if w.switches[d]:  # what is held, the day's purchases too
                worth[k, :, d] = np.where(w.trades[:, d], 1.0 / (w.costs * w.enters), 0.0)
            else:
                worth[k] = 0.0
                worth[k, :, d] = w.trades[:, d]
        net = value * sell[:, None, None] - w.tax * np.maximum(result, 0.0)
        return cls(np.where(can, net, 0.0), np.where(can, np.maximum(-result, 0.0), 0.0), worth)


def solve_kept(
    w: World, least: FloatArray, most: FloatArray, *, invested: bool, credit: float, later: float,
    tick: Callable[[float], None],
) -> Kept:  # fmt: skip
    """The best shares found for each decision, each between its ``least`` and its ``most``, and
    what no plan can pass; ``credit`` and ``later`` as in ``Table``."""
    days = np.flatnonzero(w.buys | w.switches)
    box = _Box.of(w, days, least, most, invested=invested)
    legs = _Legs.of(w, days)
    first, sizes = _first_prices(w, legs, days, box)
    held, bound = _priced(
        w, legs, days, box, first, sizes, credit, later, lambda done: tick(0.5 * done)
    )
    starts = np.stack([box.nearest(held), box.best(first)])
    start = starts[int(np.argmax(leaves(w, _spread(w, days, starts), "range")))]
    path, left = _improved(w, days, box, start, lambda done: tick(0.5 + 0.5 * done))
    return Kept(_spread(w, days, path), left, max(bound, left))


def _spread(w: World, days: IntArray, path: FloatArray) -> FloatArray:
    """The shares of each day of trade: of the last decision."""
    return path[..., np.maximum(np.searchsorted(days, np.arange(len(w.days)), "right") - 1, 0), :]


# ---------------------------------------------------------------- the prices


def _priced(
    w: World, legs: _Legs, days: IntArray, box: _Box, prices: FloatArray, sizes: FloatArray,
    credit: float, later: float, tick: Callable[[float], None],
) -> tuple[FloatArray, float]:  # fmt: skip
    """The shares of each decision by the routes of the last prices, and the lowest bound."""
    n = len(w.days)
    # The payments over the decisions from i until before j are a difference of running sums.
    since = np.searchsorted(days, np.arange(n), "left")
    worth = legs.worth.transpose(1, 2, 0)
    drift, spread = np.zeros_like(prices), np.zeros_like(prices)
    shares, bound = np.zeros_like(prices), np.inf
    steps = int(np.clip(LEGS / legs.net.size, FEWEST, STEPS))
    for k in range(steps):
        best = box.best(prices * sizes)
        paid = (best * prices * sizes).sum(axis=1, keepdims=True) - prices * sizes
        sums = np.cumsum(worth * paid.T[:, None, :], axis=2)
        sums = np.concatenate([np.zeros((*sums.shape[:2], 1)), sums], axis=2)
        extra = sums[:, :, since] - np.take_along_axis(sums, since[None, :, None], axis=2)
        bound = min(bound, float(w.came @ _route(w, legs, extra, None, credit, later)[0]))
        sharp = SHARP[0] * (SHARP[1] / SHARP[0]) ** (k / max(steps - 1, 1))
        flows = _route(w, legs, extra, sharp, credit, later)[1]
        held = _held_on(legs, days, flows)
        whole = held.sum(axis=1, keepdims=True)
        now = np.divide(held, whole, out=best.copy(), where=whole > 0.0)
        if k >= (1.0 - LAST) * steps:
            shares += now
        slope = best - now
        drift, spread = 0.9 * drift + 0.1 * slope, 0.99 * spread + 0.01 * slope**2
        length = np.sqrt(spread / (1.0 - 0.99 ** (k + 1))) + 1e-3
        prices = prices - STEP * (1.0 - k / steps) * drift / (1.0 - 0.9 ** (k + 1)) / length
        tick((k + 1) / steps)
    return shares / shares.sum(axis=1, keepdims=True), bound


def _first_prices(
    w: World, legs: _Legs, days: IntArray, box: _Box
) -> tuple[FloatArray, FloatArray]:
    """The prices that are right when everything is sold on every switch day: what each asset leaves
    until the next one; over what a shekel is then worth, which is returned beside them."""
    switches = np.append(np.flatnonzero(w.switches), len(w.days) - 1)
    after = switches[np.searchsorted(switches[:-1], days, "right")]
    until = np.stack([legs.net[:, i, j] for i, j in zip(days, after, strict=True)])
    until = np.where(until > 0.0, until, legs.net[CASH, days, after][:, None])
    grows = (box.best(until) * until).sum(axis=1)
    sizes = np.ones(len(w.days))
    for k in range(len(days) - 1, -1, -1):
        sizes[days[k]] = grows[k] * sizes[after[k]]
    return until / grows[:, None], sizes[days, None]


def _route(
    w: World, legs: _Legs, extra: FloatArray, sharp: float | None, credit: float, later: float
) -> tuple[FloatArray, FloatArray]:
    """What a shekel on each day of trade is worth when a leg also brings ``extra``; and, with the
    maximum smoothed by the norm ``sharp``, the shekels that go through each leg."""
    n = len(w.days)
    worth, best = np.ones(n), 1.0  # and the most a shekel is worth on any later day
    refund = np.ones(n)
    parts = np.zeros_like(legs.net) if sharp is not None else legs.net
    for i in range(n - 2, -1, -1):
        net, loss = legs.net[:, i, i + 1 :], legs.loss[:, i, i + 1 :]
        value = net * worth[i + 1 :] + credit * loss * refund[i + 1 :] + extra[:, i, i + 1 :]
        value = np.where(net > 0.0, np.maximum(value, 0.0), 0.0)
        top = max(float(value.max()), NONE)
        worth[i] = top
        if sharp is not None:
            part = (value / top) ** (sharp - 1.0)
            whole = float((part * value).sum()) / top
            worth[i] = top * whole ** (1.0 / sharp)
            parts[:, i, i + 1 :] = part * whole ** (1.0 / sharp - 1.0)
        refund[i] = max(worth[i], later * best)
        best = max(best, float(worth[i]))
    if sharp is None:
        return worth, parts
    money = w.came.copy()
    brings = legs.net + credit * legs.loss
    for i in range(n - 1):
        parts[:, i] *= money[i]
        money += (parts[:, i] * brings[:, i]).sum(axis=0)
    return worth, parts


def _held_on(legs: _Legs, days: IntArray, flows: FloatArray) -> FloatArray:
    """What the range is of, by asset, on each decision."""
    #: ``[asset, i, j]``: what was put in on i and is sold on j or later.
    after = np.cumsum(flows[:, :, ::-1], axis=2)[:, :, ::-1]
    return np.stack(
        [(after[:, : d + 1, d + 1] * legs.worth[k, :, : d + 1]).sum(axis=1)
         for k, d in enumerate(days.tolist())]
    )  # fmt: skip


# ---------------------------------------------------------------- the plan


def _improved(
    w: World, days: IntArray, box: _Box, path: FloatArray, tick: Callable[[float], None]
) -> tuple[FloatArray, float]:
    """``path`` with a part of one day's share moved to another while that leaves more."""
    left, read = float(leaves(w, _spread(w, days, path)[None], "range")[0]), 0
    quiet = 0  # the days since the last move that left more
    d = 0
    while quiet < len(days) and read < LOTS:
        moved = _moves(path, d, box)
        if len(moved):
            read += len(moved) * int((moved > 0.0).any(axis=1).sum(axis=1).max()) * len(w.days) ** 2
            found = leaves(w, _spread(w, days, moved), "range")
            top = int(np.argmax(found))
            if found[top] > left * (1.0 + 1e-9):
                path, left, quiet = moved[top], float(found[top]), -1
        # The same day again after a move that left more.
        d, quiet = d if quiet < 0 else (d + 1) % len(days), quiet + 1
        tick(min(read / LOTS, 1.0))
    return path, left


def _moves(path: FloatArray, d: int, box: _Box) -> FloatArray:
    """Every path with a part of one share of decision ``d`` moved to another asset."""
    give = path[d] - box.least[d]
    take = box.most[d] - path[d]
    out: list[FloatArray] = []
    for a in np.flatnonzero(give > NONE).tolist():
        for b in np.flatnonzero(take > NONE).tolist():
            room = float(min(give[a], take[b]))
            for by in {min(part, room) for part in PARTS} if a != b else ():
                new = path.copy()
                new[d, a], new[d, b] = new[d, a] - by, new[d, b] + by
                out.append(new)
    return np.array(out)
