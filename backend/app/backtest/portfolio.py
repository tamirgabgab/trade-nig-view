r"""A portfolio of one strategy's runs on several symbols, on one capital (P4 B5, ADR 0048).

Each symbol's run (its *sleeve*, from the same capital :math:`C`) is traded as a sub-account: when
the sleeve, flat at the close before, trades on a bar, the portfolio allocates to it

.. math::
    A = \min\left(w \, E_{t^-},\ \text{cash}\right)

of its equity at the last close :math:`E_{t^-}` (never more than the cash: no leverage); the
allocation then follows the sleeve's equity, :math:`A \, S_t / S_{e-1}`, through its trades
(costs, reversals and all), and goes back to cash at the first close the sleeve is flat again.
Idle cash earns the run's interest (BT1, ADR 0259: the time since the grid's last close, at each
close, on the cash its entries left; ``app.backtest.cash``) or nothing; nothing trades between
entries. The weight is

* **equal**: :math:`w = 1/N`;
* **risk parity**: :math:`w = \tau / (N \, \sigma)`, the target volatility a year :math:`\tau`
  shared equally by the :math:`N` symbols (full correlation assumed: conservative), with the
  sleeve's volatility forecast a year :math:`\sigma` at the close before the entry (HAR, B3);
  no forecast yet, no allocation;
* **ERC** and **HRP** (QB2a, ADR 0143): the symbol's share of ``erc_weights`` or ``hrp_weights``
  of the Ledoit-Wolf covariance of the symbols' daily returns (on adjusted closes; weekly ones
  when their calendars differ) over the year before the entry's day (``by_covariance``), split
  equally between the sleeves on that symbol. The shares add up to 1 as equal weight's do; under
  ``MIN_RETURNS`` common returns (a fifth of them weekly, and more than :math:`N + 2`), or with
  a symbol that did not move, no allocation;
* **capped** (QB2b, ADR 0145): the same with the long-only minimum variance under the fixed cap
  ``AGENT_CAP`` (``app.analysis.constrained.capped``).

**Equal risk contribution** (Maillard, Roncalli and Teiletche 2010): the weights whose risk
contributions :math:`w_i (\Sigma w)_i` are all :math:`\sigma_p^2 / N`. With :math:`b_i = 1/N`,
the :math:`y > 0` minimising :math:`\tfrac12 y^\top\Sigma y - \sum_i b_i \ln y_i` has
:math:`\Sigma y = b / y`, so :math:`y_i (\Sigma y)_i = b_i`, and :math:`w = y / \mathbf 1^\top y`
(Spinu 2013). Solved by Newton's method on that convex function (gradient
:math:`\Sigma y - b/y`, Hessian :math:`\Sigma + \operatorname{diag}(b / y^2)`), each step halved
until :math:`y` stays positive and the function falls.

**Hierarchical risk parity** (Lopez de Prado 2016): the correlation distance
:math:`d_{ij} = \sqrt{(1 - \rho_{ij})/2}`, the distance between its columns
:math:`\tilde d_{ij} = \lVert d_{\cdot i} - d_{\cdot j}\rVert_2`, single-linkage clusters on
:math:`\tilde d` (a tie, within ``TIE`` of the least, goes to the pair whose names sort first,
and a merged cluster lists first the one whose first name sorts first: the result does not
depend on the order of the symbols), the leaves in the dendrogram's order, then recursive
bisection: each list split in halves, the halves' variances :math:`V_k = u_k^\top\Sigma_k u_k`
under their inverse-variance weights :math:`u_k`, the first half scaled by
:math:`1 - V_1/(V_1+V_2)` and the second by the rest.

An entry is sized before the bar's exits return their cash (an exit's price may come later in the
bar): cash freed on a bar funds the next bar's entries. An episode the portfolio cannot take (no
cash, no forecast) is skipped whole and counted. The
symbols' bars are put on one grid of times (the union); a symbol without a bar at a time holds its
last mark. Shortcut: a commission a fill or a unit scales with the allocation, as everything else in
the sleeve does; exact only for a commission in % (the default).

The benchmark is buy-and-hold of the same symbols, :math:`C/N` each from its first bar traded
(cash before, which earns the same interest), at the same costs.

**Bars of several lengths (AG0, ADR 0086).** A sleeve whose ``opens`` are given has its bars on
the grid at their closes (``times``): an entry is booked when its bar closes, sized on the equity
at the last close at or before its bar opened (a longer bar's entry does not read the shorter
bars' closes within it); the cash is the account's when its bar closes (the order of booking:
an exit within a longer bar may fund its entry).

**Scale (AG0, ADR 0086).** An allocation holds :math:`A / S_{e-1}` of its sleeve: each of the
sleeve's fills, its units included, is the portfolio's at that scale (``Combined.scale``, at each of
the sleeve's bars; 0 where it has no allocation).

**Limits (AG4, ADR 0094).** An account with limits (``Gates``) admits a bar's entries through
``admit``: the number of symbols held, a symbol's share of the equity (trimmed to it), and the
exposure, whose room the bar's entries share pro rata (no exposure limit: the cash, first come
first served); a cut is a ``Gate`` (``given`` 0: blocked; an entry the cash left at 0 is skipped).
A **daily loss** stop: once the equity at a close is down :math:`L` since the last close before the
session opened, no entry whose bar opens later in that session is taken. Without limits the entries
are taken as above, first come first served, exactly as before AG4.

**Attribution (E4, ADR 0069).** Each mark changes an allocation's value; the sum of a sleeve's
changes is what it added to the capital, :math:`P_i`. Cash only moves between the account and the
allocations and earns its interest :math:`I_t`, so at every close

.. math::
    E_t - C = I_t + \sum_i P_{i,t}

and a group of sleeves (a sector) added the sum of its sleeves' :math:`P_i`: the groups' parts and
the interest add up to the whole portfolio's result, whatever the grouping.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.models.bars import FloatArray, IntArray
from app.models.calc import DEFAULT_CALC, Calc

from .cash import earned, growth
from .engine import BoolArray, Trade


@dataclass(frozen=True, slots=True, eq=False)
class Sleeve:
    """One symbol's run: its bars' times and its equity at each close, from its first bar traded,
    and its trades (indexes into those bars). An agent's (AG0): ``opens``, when each bar opens,
    its ``times`` being when it closes; ``sold``, its equity were what it holds at its last close
    sold there (its ``equity`` marks it), at which the account sells it at the end. ``since``: the
    time of the bar before its first one (BT1), from which its idle cash earns."""

    times: IntArray
    equity: FloatArray
    trades: Sequence[Trade]
    opens: IntArray | None = None
    sold: float | None = None
    since: int | None = None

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

#: The limit that cut an entry.
Reason = Literal["daily_loss", "max_positions", "max_symbol", "max_exposure"]


class Limits(BaseModel):
    """An account's risk limits (AG4, ADR 0094), each null: off. They hold the money the account
    gives its sleeves (the allocations), not what a position's units are worth."""

    max_exposure_pct: float | None = Field(
        default=None, gt=0, le=100, description="The allocations at most this % of the equity"
    )
    max_symbol_pct: float | None = Field(
        default=None,
        gt=0,
        le=100,
        description="A symbol's allocations at most this % of the equity",
    )
    max_positions: int | None = Field(default=None, ge=1, le=50, description="Symbols held at once")
    daily_loss_pct: float | None = Field(
        default=None,
        gt=0,
        le=100,
        description="Down this % since the last session's close: no new entry for the session",
    )
    kill_drawdown_pct: float | None = Field(
        default=None,
        gt=0,
        le=100,
        description="This % below its peak: flat at the next open, stopped for good",
    )


@dataclass(frozen=True, slots=True)
class Gates:
    limits: Limits
    symbols: Sequence[str]  # each sleeve's
    sessions: IntArray  # each session's open, ascending: the daily loss's sessions


@dataclass(frozen=True, slots=True)
class Gate:
    """An entry a limit cut: sleeve ``sleeve``'s bar ``bar`` asked ``asked``, got ``given``."""

    sleeve: int
    bar: int
    reason: Reason
    asked: float
    given: float


def admit(
    asked: Sequence[float],
    symbols: Sequence[str],
    held: Mapping[str, float],
    equity: float,
    cash: float,
    limits: Limits,
) -> list[tuple[float, Reason | None]]:
    r"""What the limits leave each of a bar's entries (in order, ``asked`` on ``symbols``) and the
    limit that cut it (None: as asked); ``held``: each symbol's allocations open, at their marks.

    1. ``max_positions`` :math:`m`: a symbol not held, once :math:`m` are (with the entries
       before it), is blocked.
    2. ``max_symbol_pct`` :math:`p`: a symbol's allocations, the entries before it included, at
       most :math:`p E`.
    3. ``max_exposure_pct`` :math:`x`: the entries share the room :math:`\text{cash} - (1-x) E`
       pro rata; off: the cash, first come first served, as without limits (no leverage).
    """
    out: list[tuple[float, Reason | None]] = [(a, None) for a in asked]
    names = {s for s, v in held.items() if v > 0}
    used = dict(held)
    for j, s in enumerate(symbols):
        amount = asked[j]
        if limits.max_positions is not None and s not in names:
            if len(names) >= limits.max_positions:
                out[j] = 0.0, "max_positions"
                continue
            names.add(s)
        if limits.max_symbol_pct is not None:
            room = limits.max_symbol_pct / 100 * equity - used.get(s, 0.0)
            if amount > room:
                amount = max(room, 0.0)
                out[j] = amount, "max_symbol"
        used[s] = used.get(s, 0.0) + amount
    if limits.max_exposure_pct is None:
        left = cash
        for j, (a, why) in enumerate(out):
            out[j] = min(a, max(left, 0.0)), why
            left -= out[j][0]
        return out
    room = cash - (1 - limits.max_exposure_pct / 100) * equity
    total = sum(a for a, _ in out)
    if total > max(room, 0.0):
        f = max(room, 0.0) / total
        out = [(a * f, why or ("max_exposure" if a > 0 else None)) for a, why in out]
    return out


def drawdown(equity: FloatArray, capital: float) -> FloatArray:
    r""":math:`E_t / \max(C, E_0, \dots, E_t) - 1` at each close (0 or below)."""
    return equity / np.maximum.accumulate(np.maximum(equity, capital)) - 1


def day_start(times: IntArray, equity: FloatArray, capital: float, opened: int) -> float:
    """The equity at the last close at or before ``opened`` (a session's open): the day's start."""
    j = int(np.searchsorted(times, opened, side="right")) - 1
    return float(equity[j]) if j >= 0 else capital


@dataclass(frozen=True, slots=True)
class Combined:
    times: IntArray
    equity: FloatArray  # at each close of the grid
    in_market: BoolArray  # an allocation open at the close
    trades: list[Trade]  # one an allocation, its indexes on the grid
    skipped: IntArray  # by sleeve: episodes not taken (no cash or no size)
    taken: IntArray  # by sleeve: allocations made
    added: FloatArray  # by sleeve: what its allocations added (the module's identity)
    scale: list[FloatArray]  # by sleeve, at each of its bars: its allocation's A / S_{e-1}, or 0
    gates: list[Gate]  # the entries a limit cut (AG4)
    stops: list[tuple[int, float]]  # each daily loss stop: its grid index, the day's change
    values: FloatArray  # by sleeve: its allocation at the last close, before the sale (0: none)
    interest: FloatArray  # at each close, what the account's own idle cash earned there (BT1)
    idle: FloatArray | None  # the growth of 1 of idle cash at each close; None: it earns nothing


@dataclass(slots=True)
class _Open:
    amount: float
    base: float  # the sleeve's equity before the entry
    value: float  # at the last mark
    at: int  # the grid index of the entry
    first: Trade


def combine(  # noqa: PLR0912, PLR0915 - one pass, its state in one place
    sleeves: Sequence[Sleeve],
    capital: float,
    weight: Weight,
    gates: Gates | None = None,
    calc: Calc = DEFAULT_CALC,
) -> Combined:
    """The sleeves on one capital (module docstring); ``gates``: an account's limits (AG4);
    ``calc``: the interest of its idle cash (BT1)."""
    grid = np.unique(np.concatenate([s.times for s in sleeves]))
    origin = min(int(s.times[0]) if s.since is None else s.since for s in sleeves)
    grown = growth(grid, origin, calc)
    rates = None if grown is None else earned(grown)
    where = [np.searchsorted(grid, s.times) for s in sleeves]  # each bar's grid index
    states = [s.positions() for s in sleeves]
    by_entry = [{t.entry_index: t for t in s.trades} for s in sleeves]
    by_exit = [{t.exit_index: t for t in s.trades} for s in sleeves]
    on_grid: list[list[tuple[int, int]]] = [[] for _ in grid]  # (sleeve, bar) at each grid time
    for i, w in enumerate(where):
        for k, g in enumerate(w):
            on_grid[int(g)].append((i, k))

    cash, last = capital, capital
    interest = np.zeros(len(grid))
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

    def session(moment: int, side: Literal["left", "right"]) -> int:
        assert gates is not None  # noqa: S101 - with limits only
        return int(np.searchsorted(gates.sessions, moment, side=side)) - 1

    def enter(g: int, here: list[tuple[int, int]], limits: Limits) -> None:
        """A bar's entries through the limits (module docstring)."""
        nonlocal cash
        asks: list[tuple[int, int, float, float]] = []  # sleeve, bar, base, amount asked
        for i, k in here:
            held, active = states[i]
            if alloc[i] is not None or not active[k] or (k > 0 and held[k - 1]):
                continue
            base = float(sleeves[i].equity[k - 1]) if k > 0 else capital
            w = weight(i, k)
            if w is None or not w > 0 or not base > 0:
                skipped[i] += 1
                continue
            asked = w * sized_on(i, k, g)
            opens = sleeves[i].opens
            opened = int(grid[g]) if opens is None else int(opens[k])
            if (
                stopped is not None
                and opened >= stopped[1]
                and session(opened, "right") == stopped[0]
            ):
                gated.append(Gate(i, k, "daily_loss", asked, 0.0))
                continue
            asks.append((i, k, base, asked))
        held_by: dict[str, float] = {}
        for i, a in enumerate(alloc):
            if a is not None:
                held_by[symbols[i]] = held_by.get(symbols[i], 0.0) + a.value
        admitted = admit(
            [a for *_, a in asks], [symbols[i] for i, *_ in asks], held_by, last, cash, limits
        )
        for (i, k, base, asked), (amount, why) in zip(asks, admitted, strict=True):
            if why is not None:
                gated.append(Gate(i, k, why, asked, amount))
            if not amount > 0:
                if why is None:  # no cash left: skipped, as without limits
                    skipped[i] += 1
                continue
            cash -= amount
            taken[i] += 1
            alloc[i] = _Open(amount, base, amount, g, by_entry[i].get(k) or sleeves[i].trades[0])

    def stop_day(g: int, loss: float) -> None:
        """A daily loss stop at close ``g``, once a session (module docstring)."""
        nonlocal stopped
        assert gates is not None  # noqa: S101 - with limits only
        day = session(int(grid[g]), "left")
        if day < 0 or (stopped is not None and stopped[0] == day):
            return
        change = last / day_start(grid[:g], equity[:g], capital, int(gates.sessions[day])) - 1
        if change <= -loss / 100:
            stopped = day, int(grid[g])
            stops.append((g, change))

    gated: list[Gate] = []
    stops: list[tuple[int, float]] = []
    stopped: tuple[int, int] | None = None  # a daily loss stop's session and moment
    symbols = () if gates is None else gates.symbols
    for g, here in enumerate(on_grid):
        if gates is not None:
            enter(g, here, gates.limits)
        else:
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
                first = by_entry[i].get(k) or sleeves[i].trades[0]
                alloc[i] = _Open(amount, base, amount, g, first)
        if rates is not None:  # before the allocations handed back: those earned it themselves
            interest[g] = max(cash, 0.0) * float(rates[g])
            cash += float(interest[g])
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
        if gates is not None and gates.limits.daily_loss_pct is not None:
            stop_day(g, gates.limits.daily_loss_pct)
    values = np.array([0.0 if a is None else a.value for a in alloc])
    for i, s in enumerate(sleeves):  # an agent's: what is still open is sold at the end
        a = alloc[i]
        if a is not None and s.sold is not None:
            mark(i, a, a.amount * s.sold / a.base)
            hand_back(i, len(grid) - 1, s.trades[-1])
    open_ = [a for a in alloc if a is not None]
    equity[-1], in_market[-1] = cash + sum(a.value for a in open_), bool(open_)
    return Combined(
        grid,
        equity,
        in_market,
        trades,
        skipped,
        taken,
        added,
        scale,
        gated,
        stops,
        values,
        interest,
        grown,
    )


def held_equally(
    sleeves: Sequence[tuple[IntArray, FloatArray]],
    capital: float,
    grid: IntArray | None = None,
    idle: FloatArray | None = None,
) -> FloatArray:
    """Buy-and-hold of each symbol (its times and equity from ``capital``) with 1/N of the capital,
    on ``grid`` (the union of their times unless given): cash before a symbol's first bar, its
    last value where it has no bar. ``idle``: the growth of idle cash on the grid (BT1), which the
    cash before that bar earns and the symbol starts from, and which it earns once sold at its last
    bar, as the account does."""
    if grid is None:
        grid = np.unique(np.concatenate([t for t, _ in sleeves]))
    grown = np.ones(len(grid)) if idle is None else idle
    total = np.zeros(len(grid))
    for times, equity in sleeves:
        at = np.searchsorted(times, grid, side="right") - 1  # the last bar at or before
        first = int(np.searchsorted(grid, int(times[0])))
        start = float(grown[first - 1]) if first > 0 else 1.0
        end = max(int(np.searchsorted(grid, int(times[-1]), side="right")) - 1, 0)
        since_sold = np.maximum(grown / grown[end], 1.0)
        total += np.where(at >= 0, equity[np.maximum(at, 0)] * start * since_sold, capital * grown)
    return total / len(sleeves)


# ------------------------------------------------- QB2a: ERC and HRP (ADR 0143)

#: Newton's stop: every risk contribution within this of its share.
ERC_TOLERANCE = 1e-12
ERC_STEPS = 100
#: Distances within this share of the least tie (HRP).
TIE = 1e-12
#: Common daily returns a covariance weighting needs at an entry.
MIN_RETURNS = 60


def risk_contributions(cov: FloatArray, w: FloatArray) -> FloatArray:
    r""":math:`w_i (\Sigma w)_i / w^\top\Sigma w`: each one's share of the variance (sums to 1)."""
    m = w * (cov @ w)
    return m / m.sum()


def erc_weights(cov: FloatArray) -> FloatArray:
    """Equal risk contribution (module docstring): weights summing to 1."""
    n = len(cov)
    b = np.full(n, 1 / n)
    y = 1 / np.sqrt(np.diag(cov))
    y /= np.sqrt(y @ cov @ y)  # a start of y' S y = 1, as at the solution

    def f(v: FloatArray) -> float:
        return float(v @ cov @ v / 2 - b @ np.log(v))

    for _ in range(ERC_STEPS):
        grad = cov @ y - b / y
        if np.max(np.abs(y * (cov @ y) - b)) < ERC_TOLERANCE:
            break
        step = np.linalg.solve(cov + np.diag(b / (y * y)), grad)
        t, now, nxt = 1.0, f(y), y
        slack = 8 * np.finfo(np.float64).eps * max(1.0, abs(now))  # f's own rounding
        while t > 1e-12:  # noqa: PLR2004 - halved until positive and not rising
            nxt = y - t * step
            if (nxt > 0).all() and f(nxt) <= now + slack:
                break
            t /= 2
        else:
            break  # no step lowers f: y is as close as it gets
        y = nxt
    return y / y.sum()


def _single_linkage(dist: FloatArray, names: Sequence[str]) -> list[int]:
    """The leaves' order in the single-linkage dendrogram (module docstring: ties by name)."""
    n = len(dist)
    clusters: list[list[int] | None] = [[i] for i in range(n)]
    first = list(names)  # each cluster's first name: its key in ties and in a merge's order
    d = dist.astype(np.float64, copy=True)
    np.fill_diagonal(d, np.inf)
    for _ in range(n - 1):
        least = d.min()
        tied = np.argwhere(d <= least + TIE * abs(least))
        a, b = min(
            ((int(i), int(j)) for i, j in tied if i < j),
            key=lambda p: tuple(sorted((first[p[0]], first[p[1]]))),
        )
        if first[b] < first[a]:
            a, b = b, a
        ca, cb = clusters[a], clusters[b]
        assert ca is not None  # noqa: S101 - live clusters only
        assert cb is not None  # noqa: S101
        clusters[a], clusters[b] = ca + cb, None
        d[a] = d[:, a] = np.minimum(d[a], d[b])
        d[a, a] = np.inf
        d[b] = d[:, b] = np.inf
    return next(c for c in clusters if c is not None)


def _cluster_variance(cov: FloatArray, members: list[int]) -> float:
    sub = cov[np.ix_(members, members)]
    u = 1 / np.diag(sub)
    u /= u.sum()
    return float(u @ sub @ u)


def hrp_weights(cov: FloatArray, names: Sequence[str]) -> FloatArray:
    """Hierarchical risk parity (module docstring): weights summing to 1, by ``names``' order."""
    sd = np.sqrt(np.diag(cov))
    d = np.sqrt(np.clip((1 - cov / np.outer(sd, sd)) / 2, 0, None))
    np.fill_diagonal(d, 0.0)  # the root of a rounding, 1e-8, would break ties (ADR 0333)
    gap = d[:, :, None] - d[:, None, :]
    order = _single_linkage(np.sqrt(np.einsum("kij,kij->ij", gap, gap)), names)
    w = np.ones(len(cov))
    parts = [order]
    while parts:
        parts = [h for p in parts if len(p) > 1 for h in (p[: len(p) // 2], p[len(p) // 2 :])]
        for one, two in zip(parts[::2], parts[1::2], strict=True):
            v1, v2 = _cluster_variance(cov, one), _cluster_variance(cov, two)
            alpha = 1 - v1 / (v1 + v2)
            w[one] *= alpha
            w[two] *= 1 - alpha
    return w


Spread = Literal["erc", "hrp", "capped"]
#: The agents' long-only minimum variance's cap on each symbol (QB2b, ADR 0145): a constant, so a
#: saved account's numbers never move with Settings > Quant (raised to 1/N, as there).
AGENT_CAP = 0.25


def by_covariance(
    spread: Spread,
    symbols: Sequence[str],
    closes: Sequence[tuple[IntArray, FloatArray]],
    entries: Sequence[IntArray],
    share: float = 1.0,
    weekly: bool = False,
) -> Weight:
    """The weight of sleeve ``i`` entering on its bar ``k`` (module docstring): ``symbols`` and
    ``closes`` (epoch days and adjusted closes, a bar a day) by sleeve, ``entries`` each sleeve's
    bars' epoch days; ``share`` of the equity in all (the sleeves that run of all those asked);
    ``weekly`` returns (and a fifth of the window and the least count) when the symbols trade on
    different calendars, whose daily correlation reads low."""
    from app.analysis import constrained, covariance  # noqa: PLC0415 - analysis imports the backtest

    names = sorted(set(symbols))
    first = {s: symbols.index(s) for s in names}
    days, prices = covariance.grid(
        [closes[first[s]][0] for s in names],
        [closes[first[s]][1] for s in names],
        "weekly" if weekly else "daily",
    )
    returns = covariance.simple_returns(prices)
    step = covariance.DAYS_A_WEEK if weekly else 1
    window, least = covariance.WINDOW // step, max(MIN_RETURNS // step, len(names) + 3)
    count = {s: symbols.count(s) for s in names}
    cache: dict[int, FloatArray | None] = {}

    def at(day: int) -> FloatArray | None:
        if day not in cache:
            # Returns to the close before ``day`` (before its week on the weekly grid).
            key = (day + 3) // 7 if weekly else day  # covariance.week_of
            end = int(np.searchsorted(days, key)) - 1
            r = returns[max(end - window, 0) : max(end, 0)]
            r = r[np.isfinite(r).all(axis=1)]
            if len(r) < least or not (r.std(axis=0) > 0).all():  # a flat symbol: no allocation
                cache[day] = None
            else:
                cov = covariance.ledoit_wolf(r)[0]
                cache[day] = (
                    erc_weights(cov)
                    if spread == "erc"
                    else hrp_weights(cov, names)
                    if spread == "hrp"
                    else constrained.capped(cov, cap=AGENT_CAP).w
                )
        return cache[day]

    def weight(i: int, k: int) -> float | None:
        w = at(int(entries[i][k]))
        if w is None:
            return None
        s = symbols[i]
        return share * float(w[names.index(s)]) / count[s]

    return weight
