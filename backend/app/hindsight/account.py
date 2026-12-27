r"""At most so many switches, each of the whole account (MX4, ADR 0283).

The account is in one stock at a time, or in cash. New money joins it on the buying days. A
**stretch** is a stock :math:`a` from a purchase on :math:`b` to a sale of everything on :math:`j`;
each sale of the account is a switch, whatever it goes to, but for the last one, at the end. With
:math:`P_i` what arrives on buying day :math:`i`, :math:`P_i(b)` what it is on :math:`b` when it
goes on waiting in cash, and :math:`W_k(j)` the most in hand after the :math:`k`-th sale, on
:math:`j`,

.. math::
    Y_k(b) &= \max_{j \le b} \Big(M_0(j, b) W_k(j) + \sum_{j \le i \le b} P_i(b)\Big) \\
    W_{k+1}(j) &= \max_{a, b < j} \Big(M_a(b, j) Y_k(b) + \sum_{b < i < j} M_a(i, j) P_i\Big)

More in hand never leaves less, so the most is all that has to be kept, and the search is exact:
(date, switches used) and nothing else. The purchases of a stretch are all sold on one day, where a
loss of one takes the tax off the gain of another at once: :math:`W` counts that too, and still
only grows with :math:`Y`.

**The bound.** What the day's own gains do not use of a loss comes back later, and a later shekel
may be worth more than an early one, as the account it joins may fall. Backwards, a plan from a sale
on :math:`i` on turns :math:`W` into :math:`\alpha W + \beta`, and a shekel that comes at any later
time into at most :math:`p`. A stretch before it makes of a shekel bought on :math:`i`

.. math:: m_i = M_a(i, j)\, \alpha + \tau^* L_a(i, j) \max(\alpha, \rho p)

The triples no other triple passes in all three are kept; when they are many, neighbours are joined
at the larger of each, which only raises the bound. It takes about a second for every ten million
legs, so past ``WORK`` of them the bound is that of the plan with no such limit (``route.find``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from app.hindsight.spec import CASH
from app.hindsight.split import gathered
from app.hindsight.table import Choices, Part, Table
from app.models.bars import FloatArray

#: The most triples of a node kept for the bound.
MOST = 64
#: The most legs read for the bound, in all its passes.
WORK = 20_000_000


@dataclass(frozen=True, slots=True)
class Stretch:
    """The account in ``asset``, bought on node ``since`` and all sold on ``until``."""

    asset: int
    since: int
    until: int


@dataclass(frozen=True, slots=True)
class _Money:
    """What arrives, and what it makes until each date."""

    put: FloatArray
    #: ``[node, node]``: cash from one node to a purchase date or the end, 1 on the day itself.
    wait: FloatArray
    #: ``[node, node]``: what arrives from one to the other, both in, waiting in cash.
    idle: FloatArray

    @classmethod
    def of(cls, t: Table, money: FloatArray) -> _Money:
        kept, idle = t.cash.copy(), gathered(t, money)
        inside = [*t.buys.tolist(), len(kept) - 1]
        kept[inside, inside] = 1.0
        return cls(np.diagonal(idle), kept, idle)


def solve_switches(t: Table, money: FloatArray, most: int) -> tuple[float, list[Stretch]]:
    """The most ``money`` leaves with at most ``most`` switches, and its stretches."""
    n, end = len(t.cash), len(t.cash) - 1
    m = _Money.of(t, money)
    put = m.put[t.buys]
    pay = np.where(t.foreign, t.keep, 1.0)[:, None, None]
    # What the later purchases of a stretch bring, by its first one.
    after = [_after(pay * put[:, None] * x) for x in (t.net, t.tax, t.loss)]
    # In hand after a sale on each node, in shekels and in dollars; the start is a sale of nothing.
    home, abroad = np.full(n, -np.inf), np.full(n, -np.inf)
    home[0] = 0.0
    came: list[tuple[list[tuple[int, int, int]], ...]] = []
    best, back = -np.inf, (0, 0, False, CASH, 0)
    for k in range(most + 1):
        # Out of the market until the end.
        for held, dollars in ((home, False), (abroad, True)):
            left = (t.keep if dollars else 1.0) * held * m.wait[:, end] + m.idle[:, end]
            i = int(np.argmax(left))
            if left[i] > best * (1.0 + 1e-12):
                best, back = float(left[i]), (k, i, dollars, CASH, 0)
        enter, whence = _enter(t, m, home, abroad)
        value = _sold(t, enter, after)
        sold = [np.full(n, -np.inf), np.full(n, -np.inf)]
        steps: tuple[list[tuple[int, int, int]], ...] = ([(0, 0, 0)] * n, [(0, 0, 0)] * n)
        for c in (0, 1):
            mine = np.flatnonzero(t.foreign == bool(c))
            if not len(mine):
                continue
            flat = value[mine].reshape(-1, len(t.sells))
            top = flat.argmax(axis=0)
            for s, j in enumerate(t.sells.tolist()):
                a, b = divmod(int(top[s]), len(t.buys))
                sold[c][j] = flat[top[s], s]
                steps[c][j] = (int(mine[a]), b, int(whence[c][b]))
        for c in (0, 1):
            final = (t.keep if c else 1.0) * sold[c][end] + m.put[end]
            if final > best * (1.0 + 1e-12):
                best, back = float(final), (k, end, bool(c), steps[c][end][0], 1)
            sold[c][end] = -np.inf
        came.append(steps)
        home, abroad = sold
    return best, _stretches(t, came, back)


def _after(x: FloatArray) -> FloatArray:
    """``[stock, b, j]``: the sum over the purchase dates after the b-th."""
    out = np.zeros_like(x)
    out[:, :-1] = np.cumsum(x[:, ::-1], axis=1)[:, ::-1][:, 1:]
    return out


def _enter(
    t: Table, m: _Money, home: FloatArray, abroad: FloatArray
) -> tuple[tuple[FloatArray, FloatArray], tuple[list[int], list[int]]]:
    """:math:`Y`, for a stock in shekels and for one in dollars (in dollars' worth), and the sale
    each came from: a node, with ``n`` added when it left dollars."""
    n = len(t.cash)
    buys = t.buys
    before = np.arange(n)[:, None] <= buys
    shekels = np.concatenate([home, t.keep * abroad])
    kept, idle = np.tile(m.wait[:, buys], (2, 1)), np.tile(m.idle[:, buys], (2, 1))
    on_day = buys[:, None] == np.arange(n)
    kept = np.where(np.tile(on_day.T, (2, 1)), 1.0, kept)
    with np.errstate(invalid="ignore"):
        ways = np.where(np.tile(before, (2, 1)), shekels[:, None] * kept + idle, -np.inf)
    ways = np.where(np.isnan(ways), -np.inf, ways)
    first = ways.argmax(axis=0)
    into = ways[first, np.arange(len(buys))]
    in_dollars, from_dollars = t.keep * into, first.copy()
    straight = abroad[buys] + t.keep * m.put[buys]
    better = straight > in_dollars
    return (
        (into, np.where(better, straight, in_dollars)),
        (first.tolist(), np.where(better, n + buys, from_dollars).tolist()),
    )


def _sold(t: Table, enter: tuple[FloatArray, FloatArray], after: list[FloatArray]) -> FloatArray:
    """``[stock, b, j]``: what a stretch leaves in hand."""
    first = np.where(t.foreign[:, None], enter[1], enter[0])[:, :, None]
    can = (t.net > 0.0) & np.isfinite(first)
    first = np.where(np.isfinite(first), first, 0.0)
    net, tax, loss = (first * x + y for x, y in zip((t.net, t.tax, t.loss), after, strict=True))
    return np.where(can, net + np.minimum(t.offset * loss, tax), -np.inf)


def _stretches(
    t: Table,
    came: list[tuple[list[tuple[int, int, int]], ...]],
    back: tuple[int, int, bool, int, int],
) -> list[Stretch]:
    n = len(t.cash)
    k, node, dollars, _, held = back
    out: list[Stretch] = []
    if not held:  # the last stretch is cash
        k -= 1
    while k >= 0:
        asset, b, whence = came[k][int(dollars)][node]
        out.append(Stretch(asset, int(t.buys[b]), node))
        node, dollars, k = whence % n, whence >= n, k - 1
    return out[::-1]


def choices_of(t: Table, stretches: list[Stretch]) -> Choices:
    """The same as what each node does."""
    n = len(t.cash)
    out = Choices.blank(n, t.keep)
    entries = [x.since for x in stretches]
    buys = set(t.buys.tolist())
    for i in range(n - 1):
        inside = next((x for x in stretches if x.since <= i < x.until), None)
        if inside is None:
            into = next((b for b in entries if b > i), n - 1)
            part: Part = (CASH, into, 1.0)
        elif i in buys:
            part = (inside.asset, inside.until, 1.0)
        else:  # a deposit waits for a buying day, of this stretch or of the next
            later = [b for b in t.buys.tolist() if i < b]
            into = later[0] if later else n - 1
            if into >= inside.until:
                into = next((b for b in entries if b >= inside.until), n - 1)
            part = (CASH, into, 1.0)
        out.of_shekels[i] = [part]
        if part[0] != CASH and i in entries:
            out.of_dollars[i] = [part]
    return out


# ---------------------------------------------------------------- the bound


def bound_switches(
    t: Table, money: FloatArray, most: int, tick: Callable[[float], None] = lambda _: None
) -> float | None:
    """What no plan with at most ``most`` switches can pass, with or without a conversion fee; None:
    too much to find."""
    if t.net.size * (most + 1) > WORK:
        return None
    t = replace(t, keep=1.0)
    end = len(t.cash) - 1
    m = _Money.of(t, money)
    put = m.put[t.buys][:, None]
    lost = t.credit * t.loss
    rest, rest_lost = _after(put * t.net), _after(put * lost)
    peak, peak_lost = _peak(t.net), _peak(lost)
    can = t.net > 0.0
    sale = [int(j) for j in t.sells if j != end]
    buys: list[int] = t.buys.tolist()
    #: The triples after a sale on each date, the end last, with so many switches left.
    held = {end: np.array([[1.0, float(m.put[end]), 1.0]])}
    for k in range(most + 1):
        tick(k / (most + 1))
        dates = [j for j in (*sale, end) if j in held]
        triples = np.concatenate([held[j] for j in dates])
        s = np.repeat(np.searchsorted(t.sells, dates), [len(held[j]) for j in dates])
        alpha, beta, late = triples.T
        refund = np.maximum(alpha, t.later * late)
        entry: list[FloatArray] = []
        for b in range(len(buys)):
            use = can[:, b][:, s]
            first = (t.net[:, b][:, s] * alpha + lost[:, b][:, s] * refund)[use]
            more = (rest[:, b][:, s] * alpha + rest_lost[:, b][:, s] * refund + beta)[use]
            high = (peak[:, b][:, s] * alpha + peak_lost[:, b][:, s] * refund)[use]
            high = np.maximum(np.maximum(high, first), np.broadcast_to(late, use.shape)[use])
            entry.append(_front(np.stack([first, more, high], axis=1)))
        after = {end: held[end]}
        for i in [0, *sale] if k < most else [0]:
            ways = [np.array([[m.wait[i, end], m.idle[i, end], max(m.wait[i, end], 1.0)]])]
            for b, node in enumerate(buys):
                if node >= i and len(entry[b]):
                    a, more, high = entry[b].T
                    a_kept = (1.0 if node == i else m.wait[i, node]) * a
                    ways.append(
                        np.stack(
                            [a_kept, m.idle[i, node] * a + more, np.maximum(a_kept, high)], axis=1
                        )
                    )
            after[i] = _front(np.concatenate(ways))
        held = after
    return float(held[0][:, 1].max())


def _peak(x: FloatArray) -> FloatArray:
    """``[stock, b, j]``: the most over the purchase dates after the b-th."""
    out = np.zeros_like(x)
    out[:, :-1] = np.maximum.accumulate(x[:, ::-1], axis=1)[:, ::-1][:, 1:]
    return out


def _front(x: FloatArray) -> FloatArray:
    """The rows that no other row passes in all three; joined at the larger of each when many."""
    x = x[np.lexsort((-x[:, 2], -x[:, 1], -x[:, 0]))]
    kept: list[FloatArray] = []
    while len(x):
        # Down the first number: a row with the most yet of the second or of the third is passed by
        # none before it, and the others are passed by one of these or wait for another round.
        most = np.maximum.accumulate(x[:, 1:], axis=0)
        new = np.ones(len(x), dtype=bool)
        new[1:] = (x[1:, 1:] > most[:-1]).any(axis=1)
        top, x = x[new], x[~new]
        kept.append(top)
        under = ((top[None] >= x[:, None]).all(axis=2)).any(axis=1)
        x = x[~under]
    out = np.concatenate(kept) if kept else np.zeros((0, 3))
    if len(out) <= MOST:
        return out
    out = out[np.argsort(-out[:, 0])]
    return np.array([part.max(axis=0) for part in np.array_split(out, MOST)])
