r"""A portfolio of one strategy's runs on several symbols, on one capital (P4 B5, ADR 0048).

Each symbol's run (its *sleeve*, from the same capital :math:`C`) is traded as a sub-account: when
the sleeve, flat at the close before, trades on a bar, the portfolio allocates to it

.. math::
    A = \min\left(w \, E_{t^-},\ \text{cash}\right)

of its equity at the last close :math:`E_{t^-}` (never more than the cash: no leverage); the
allocation then follows the sleeve's equity, :math:`A \, S_t / S_{e-1}`, through its trades
(costs, reversals and all), and goes back to cash at the first close the sleeve is flat again.
Idle cash earns nothing; nothing trades between entries. The weight is

* **equal**: :math:`w = 1/N`;
* **risk parity**: :math:`w = \tau / (N \, \sigma)`, the target volatility a year :math:`\tau`
  shared equally by the :math:`N` symbols (full correlation assumed: conservative), with the
  sleeve's volatility forecast a year :math:`\sigma` at the close before the entry (HAR, B3);
  no forecast yet, no allocation.

An entry is sized before the bar's exits return their cash (an exit's price may come later in the
bar): cash freed on a bar funds the next bar's entries. An episode the portfolio cannot take (no
cash, no forecast) is skipped whole and counted. The
symbols' bars are put on one grid of times (the union); a symbol without a bar at a time holds its
last mark. Shortcut: a commission a fill or a unit scales with the allocation, as everything else in
the sleeve does; exact only for a commission in % (the default).

The benchmark is buy-and-hold of the same symbols, :math:`C/N` each from its first bar traded
(cash before), at the same costs.

**Bars of several lengths (AG0, ADR 0086).** A sleeve whose ``opens`` are given has its bars on
the grid at their closes (``times``): an entry is booked when its bar closes, sized on the equity
at the last close at or before its bar opened (a longer bar's entry does not read the shorter
bars' closes within it); the cash is the account's when its bar closes (the order of booking:
an exit within a longer bar may fund its entry).

**Scale (AG0, ADR 0086).** An allocation holds :math:`A / S_{e-1}` of its sleeve: each of the
sleeve's fills, its units included, is the portfolio's at that scale (``Combined.scale``, at each of
the sleeve's bars; 0 where it has no allocation).

**Attribution (E4, ADR 0069).** Each mark changes an allocation's value; the sum of a sleeve's
changes is what it added to the capital, :math:`P_i`. Cash only moves between the account and the
allocations, so at every close

.. math::
    E_t - C = \sum_i P_{i,t}

and a group of sleeves (a sector) added the sum of its sleeves' :math:`P_i`: the groups' parts add
up to the whole portfolio's result, whatever the grouping.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray, IntArray

from .engine import BoolArray, Trade


@dataclass(frozen=True, slots=True, eq=False)
class Sleeve:
    """One symbol's run: its bars' times and its equity at each close, from its first bar traded,
    and its trades (indexes into those bars). An agent's (AG0): ``opens``, when each bar opens,
    its ``times`` being when it closes; ``sold``, its equity were what it holds at its last close
    sold there (its ``equity`` marks it), at which the account sells it at the end."""

    times: IntArray
    equity: FloatArray
    trades: Sequence[Trade]
    opens: IntArray | None = None
    sold: float | None = None

    def positions(self) -> tuple[BoolArray, BoolArray]:
        """(held at the close, touched during the bar) for each bar."""
        n = len(self.times)
        held, active = np.zeros(n, dtype=np.bool_), np.zeros(n, dtype=np.bool_)
        for t in self.trades:
            held[t.entry_index : t.exit_index] = True  # open at the close until its exit's bar
            active[t.entry_index : t.exit_index + 1] = True
        return held, active


#: The weight of sleeve ``i`` entering on its bar ``k`` (None: it cannot be sized).
Weight = Callable[[int, int], float | None]


@dataclass(frozen=True, slots=True)
class Combined:
    times: IntArray
    equity: FloatArray  # at each close of the grid
    in_market: BoolArray  # an allocation open at the close
    trades: list[Trade]  # one an allocation, its indexes on the grid
    skipped: IntArray  # by sleeve: episodes not taken (no cash or no size)
    taken: IntArray  # by sleeve: allocations made
    added: FloatArray  # by sleeve: what its allocations added; sums to equity[-1] - capital
    scale: list[FloatArray]  # by sleeve, at each of its bars: its allocation's A / S_{e-1}, or 0


@dataclass(slots=True)
class _Open:
    amount: float
    base: float  # the sleeve's equity before the entry
    value: float  # at the last mark
    at: int  # the grid index of the entry
    first: Trade


def combine(sleeves: Sequence[Sleeve], capital: float, weight: Weight) -> Combined:  # noqa: PLR0915 - one pass, its state in one place
    """The sleeves on one capital (module docstring)."""
    grid = np.unique(np.concatenate([s.times for s in sleeves]))
    where = [np.searchsorted(grid, s.times) for s in sleeves]  # each bar's grid index
    states = [s.positions() for s in sleeves]
    by_entry = [{t.entry_index: t for t in s.trades} for s in sleeves]
    by_exit = [{t.exit_index: t for t in s.trades} for s in sleeves]
    on_grid: list[list[tuple[int, int]]] = [[] for _ in grid]  # (sleeve, bar) at each grid time
    for i, w in enumerate(where):
        for k, g in enumerate(w):
            on_grid[int(g)].append((i, k))

    cash, last = capital, capital
    alloc: list[_Open | None] = [None] * len(sleeves)
    equity = np.empty(len(grid))
    in_market = np.zeros(len(grid), dtype=np.bool_)
    trades: list[Trade] = []
    skipped = np.zeros(len(sleeves), dtype=np.int64)
    taken = np.zeros(len(sleeves), dtype=np.int64)
    added = np.zeros(len(sleeves))
    scale = [np.zeros(len(s.times)) for s in sleeves]

    def mark(i: int, a: _Open, value: float) -> None:
        added[i] += value - a.value
        a.value = value

    def hand_back(i: int, g: int, end: Trade) -> None:
        """Allocation ``i`` back to cash at grid index ``g``, its last fill ``end``'s."""
        nonlocal cash
        a = alloc[i]
        assert a is not None  # noqa: S101 - callers check
        cash += a.value
        trades.append(
            Trade(
                side=a.first.side,
                entry_index=a.at,
                entry_price=a.first.entry_price,
                exit_index=g,
                exit_price=end.exit_price,
                reason=end.reason,
                bars=g - a.at + 1,
                pnl=a.value - a.amount,
                ret=a.value / a.amount - 1,
                r_multiple=None,
                mae=0.0,
                mfe=0.0,
            )
        )
        alloc[i] = None

    def sized_on(i: int, k: int, g: int) -> float:
        """The equity at the last close before sleeve ``i``'s bar ``k`` opens."""
        opens = sleeves[i].opens
        if opens is None:
            return last
        before = min(int(np.searchsorted(grid, int(opens[k]), side="right")) - 1, g - 1)
        return float(equity[before]) if before >= 0 else capital

    for g, here in enumerate(on_grid):
        for i, k in here:  # entries first, sized on the last close's equity
            held, active = states[i]
            if alloc[i] is not None or not active[k] or (k > 0 and held[k - 1]):
                continue
            base = float(sleeves[i].equity[k - 1]) if k > 0 else capital
            w = weight(i, k)
            if w is None or not w > 0 or not cash > 0 or not base > 0:
                skipped[i] += 1
                continue
            amount = min(w * sized_on(i, k, g), cash)
            cash -= amount
            taken[i] += 1
            alloc[i] = _Open(amount, base, amount, g, by_entry[i].get(k) or sleeves[i].trades[0])
        for i, k in here:  # then each close's mark; a flat sleeve hands its allocation back
            a = alloc[i]
            if a is None:
                continue
            mark(i, a, a.amount * float(sleeves[i].equity[k]) / a.base)
            scale[i][k] = a.amount / a.base
            if not states[i][0][k]:
                hand_back(i, g, by_exit[i].get(k, a.first))
        open_ = [a for a in alloc if a is not None]
        last = cash + sum(a.value for a in open_)
        equity[g] = last
        in_market[g] = bool(open_)
    for i, s in enumerate(sleeves):  # an agent's: what is still open is sold at the end
        a = alloc[i]
        if a is not None and s.sold is not None:
            mark(i, a, a.amount * s.sold / a.base)
            hand_back(i, len(grid) - 1, s.trades[-1])
    open_ = [a for a in alloc if a is not None]
    equity[-1], in_market[-1] = cash + sum(a.value for a in open_), bool(open_)
    return Combined(grid, equity, in_market, trades, skipped, taken, added, scale)


def held_equally(
    sleeves: Sequence[tuple[IntArray, FloatArray]], capital: float, grid: IntArray | None = None
) -> FloatArray:
    """Buy-and-hold of each symbol (its times and equity from ``capital``) with 1/N of the capital,
    on ``grid`` (the union of their times unless given): cash before a symbol's first bar, its
    last value where it has no bar."""
    if grid is None:
        grid = np.unique(np.concatenate([t for t, _ in sleeves]))
    total = np.zeros(len(grid))
    for times, equity in sleeves:
        at = np.searchsorted(times, grid, side="right") - 1  # the last bar at or before
        total += np.where(at >= 0, equity[np.maximum(at, 0)], capital)
    return total / len(sleeves)
