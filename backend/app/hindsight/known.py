r"""Could it have been known? Ways that do not see the future (MX7, ADR 0286).

**The base** is the ladder's last rung (``compare.on_deposits``): the plan's calendar, deposits,
costs and tax, no limits, and money that buys on the day it comes. The most it can leave is the
ceiling, and every way here is a plan under it.

**A way is a pick on each decision**: one stock, or cash. The account moves to it, what is deposited
until the next decision buys it too, and a stock that is picked again is kept and not sold. A plan
that switches decides on its calendar; one that never does decides for each deposit by itself.

**The rules** pick by the return of the look-back, :math:`L` months until the day **before** the
decision, in shekels with dividends: the stock that rose the most, or the least. A decision on the
close of the day it buys at would use a price that was not there yet. A stock that has no prices all
along the look-back is not picked; with none, the money waits. When cash is allowed and no stock
rose, both rules hold it.

**Random routes** pick any stock that trades on the day, and cash when it is allowed, all alike:
every route there is when they are few, else ``ROUTES`` of them from a fixed seed. What one leaves
is the recursion of ``route`` along its own picks: with :math:`c` the next decision that picks
something else and :math:`a` the pick,

.. math:: V_i = M_a(i, c)\, V_c

(two values, in shekels and in dollars just received), and a deposit between two decisions the same
from its own day. Each sale is taxed by itself, as in the search; so for a place among them a way is
measured alike (``plain``), and not by the account's sum, which sets losses off.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import timedelta
from itertools import product
from math import prod

import numpy as np

from app.hindsight.compare import on_deposits, switching
from app.hindsight.dates import Nodes, nodes
from app.hindsight.replay import Replay, replay
from app.hindsight.search import search
from app.hindsight.spec import CASH, Order, Plan
from app.hindsight.split import arrivals, even_split
from app.hindsight.table import BoolArray, Table, table
from app.models.bars import FloatArray, IntArray
from app.models.calc import SEED
from app.planner.capital_gains import LossRules
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import MAX_STALE_DAYS, AssetData, PlanError, growth

Tick = Callable[[float], None]
ROUTES = 10_000


def returns(asset: AssetData) -> FloatArray:
    """What a shekel in the asset has become on each of its bars, dividends reinvested, before any
    cost and tax; a ratio of two of them needs nothing that came later."""
    return growth(asset, 0.0)[0] * asset.close * asset.fx


def change(asset: AssetData, worth: FloatArray, since: int, until: int) -> float | None:
    """The change of ``worth`` (``returns``) from the bar on or before ``since`` to the one on or
    before ``until``; None: no price, or no rate, for one of them."""
    i, j = np.searchsorted(asset.days, [since, until], "right") - 1
    if i < 0 or until - asset.days[j] > MAX_STALE_DAYS:
        return None
    ratio = float(worth[j] / worth[i])
    return ratio - 1.0 if np.isfinite(ratio) else None


@dataclass(frozen=True, slots=True)
class Known:
    """The base, seen from its decisions."""

    plan: Plan
    at: Nodes
    legs: Table
    #: Which purchase dates are decisions, and each one's day.
    decides: BoolArray
    days: IntArray
    #: Whether a decision moves what is held.
    switches: bool
    #: What the deposits bring to each purchase date, and what comes too late for any.
    came: FloatArray
    late: float

    @classmethod
    def of(cls, plan: Plan, cpi: CpiPath) -> Known:
        base = on_deposits(plan)
        at = nodes(base)
        if not len(at.buys):
            raise PlanError(
                "Every deposit comes on the plan's last day: end the plan later", "sell"
            )
        legs, moves = table(base, at, cpi), switching(base)
        decides = np.isin(at.buys, at.sells[at.free]) if moves else np.ones(len(at.buys), bool)
        decides[0] = True
        came = arrivals(legs, at.money)
        days = at.days[at.buys[decides]]
        return cls(base, at, legs, decides, days, moves, came[at.buys], float(came[-1]))

    def trading(self, day: int) -> list[int]:
        return [k for k, a in enumerate(self.plan.assets) if a.days[0] <= day < a.days[-1]]


# ------------------------------------------------------------ the rules


@dataclass(frozen=True, slots=True)
class Pick:
    """What a rule chose on a decision: a stock or ``CASH``, and the change it chose it by."""

    day: int
    asset: int
    change: float | None
    #: No stock had prices all along the look-back, so the money waited.
    early: bool = False


def picks(known: Known, months: int, *, cash: bool) -> tuple[list[Pick], list[Pick]]:
    """The last look-back's winner, and its loser, on each decision."""
    assets = known.plan.assets
    worth = [returns(a) for a in assets]
    winners: list[Pick] = []
    losers: list[Pick] = []
    for day in known.days.tolist():
        until = day - 1
        since = day_number(add_months(EPOCH + timedelta(days=until), -months))
        rose: dict[int, float] = {
            k: x
            for k in known.trading(day)
            if (x := change(assets[k], worth[k], since, until)) is not None
        }
        if not rose or (cash and max(rose.values()) <= 0.0):
            idle = Pick(day, CASH, None, early=not rose)
            winners.append(idle)
            losers.append(idle)
            continue
        top, low = max(rose, key=rose.__getitem__), min(rose, key=rose.__getitem__)
        winners.append(Pick(day, top, rose[top]))
        losers.append(Pick(day, low, rose[low]))
    return winners, losers


def orders(known: Known, chosen: Sequence[int]) -> list[Order]:
    """What the replay carries out for one pick a decision."""
    at, assets = known.at, known.plan.assets
    end, decided = int(at.days[-1]), known.days.tolist()
    period = np.cumsum(known.decides) - 1
    out: list[Order] = []
    for day, k in zip(at.days[at.buys].tolist(), period.tolist(), strict=True):
        a = int(chosen[k])
        if a == CASH or not assets[a].days[0] <= day < assets[a].days[-1]:
            continue  # what is in hand waits for the next purchase
        until = end
        if known.switches:
            moves = [d for d, b in zip(decided[k:], chosen[k:], strict=True) if b != a]
            until = moves[0] if moves else end
        last = int(assets[a].days[-1])
        if last < min(until, end - MAX_STALE_DAYS):
            until = last
        # The dollars of the stock it replaces are not turned into shekels on the way.
        before = int(chosen[k - 1]) if day == decided[k] and k and known.switches else CASH
        if assets[a].foreign and before not in (a, CASH) and assets[before].foreign:
            out.append(Order(day, a, until, dollars=True))
        out.append(Order(day, a, until))
    return out


# ------------------------------------------------------------ random routes


def every_route(known: Known, *, cash: bool) -> tuple[IntArray, bool]:
    """``[route, decision]``: what each random route picks; and whether they are all there are."""
    may = [known.trading(int(d)) for d in known.days]
    may = [[*x, CASH] if cash or not x else x for x in may]
    if prod(len(x) for x in may) <= ROUTES:
        return np.array([*product(*may)], dtype=np.int64), True
    rng = np.random.default_rng(SEED)
    drawn = [np.array(x)[rng.integers(len(x), size=ROUTES)] for x in may]
    return np.stack(drawn, axis=1).astype(np.int64), False


def leaves(known: Known, chosen: IntArray) -> FloatArray:
    """What each row of ``chosen`` (a pick a decision) leaves, each sale taxed by itself."""
    t, at = known.legs, known.at
    count, many = chosen.shape
    end = len(at.days) - 1
    routes = np.arange(count, dtype=np.int64)
    rows = np.append(np.flatnonzero(known.decides), len(at.buys))
    after = np.append(at.buys[rows[:-1]], end)  # each decision's node, and the end
    column = np.full(end + 2, -1)
    column[at.sells] = np.arange(len(at.sells))
    # The node of a stock's last bar when it stops trading inside the plan, else past the end; and
    # the first decision its money may join.
    last = np.array([int(a.days[-1]) for a in known.plan.assets])
    stops = np.where(last < at.days[-1] - MAX_STALE_DAYS, np.searchsorted(at.days, last), end + 1)
    joins = np.minimum(np.searchsorted(after, stops), many)
    # On the day it is sold money is in hand, and has waited for nothing.
    cash = t.cash + np.eye(end + 1)
    # A shekel in hand, and a shekel's worth of dollars just received, on each decision.
    home, abroad = np.ones((many + 1, count)), np.full((many + 1, count), t.keep)
    total = np.full(count, known.late)
    other = np.full(count, many)  # the next decision that picks something else
    for k in range(many - 1, -1, -1):
        a = chosen[:, k]
        stock = a != CASH
        foreign = stock & t.foreign[a]
        if k + 1 < many:
            other = np.where(chosen[:, k + 1] == a, other, k + 1)
        # Without switches a stock is held to the end, and cash still waits for a pick.
        then = other if known.switches else np.where(stock, many, other)
        until, stop = after[then], np.where(stock, stops[a], end + 1)
        early = stop < until
        back = np.where(foreign, t.keep, 1.0)
        kept = np.where(foreign, abroad[then, routes], home[then, routes])
        if early.any():
            into = np.where(early, joins[a], many)
            waited = cash[np.minimum(stop, end), after[into]] * home[into, routes]
            kept = np.where(early, back * waited, kept)
        sold = column[np.where(early, stop, until)]
        idle = np.where(stock, other, then)
        for r in range(rows[k], rows[k + 1]):
            net = np.where(stock, t.net[a, r, sold], 0.0)
            waiting = cash[at.buys[r], after[idle]] * home[idle, routes]
            value = np.where(net > 0.0, back * net * kept, waiting)
            total += known.came[r] * value
            if r == rows[k]:
                home[k] = value
                abroad[k] = np.where(foreign & (net > 0.0), net * kept, t.keep * value)
    return total


def plain(plan: Plan) -> Plan:
    """The plan as the random routes are measured: with no flat fee, no least commission and no
    surtax, parts of a share, and each sale taxed by itself."""
    return replace(
        plan, fees=replace(plan.fees, monthly=0.0), least_commission=0.0, whole_shares=False,
        surtax=None, taxes=replace(plan.taxes, losses=LossRules(set_off=False)),
    )  # fmt: skip


def below(routes: FloatArray, value: float) -> float:
    """The share of the random routes that left less, but for rounding."""
    return float(np.mean(routes < value * (1.0 - 1e-9)))


# ------------------------------------------------------------ all of it


@dataclass(frozen=True, slots=True)
class Way:
    """A way that knows nothing: its account, and its sum as the random routes are measured."""

    done: Replay
    measured: float


@dataclass(frozen=True, slots=True)
class Found:
    known: Known
    ceiling: Way
    winner: Way
    loser: Way
    even: Way
    #: What the rules picked, a decision each.
    winners: list[Pick]
    losers: list[Pick]
    routes: FloatArray
    #: These are all the routes there are, and not a sample.
    every: bool


def even_way(base: Plan, cpi: CpiPath) -> Way:
    """Every deposit split evenly between the stocks on its day, and held: with one stock, that
    stock alone."""
    split = even_split(base)
    measured = replay(plain(base), split, cpi, daily=False).final
    return Way(replay(base, split, cpi, daily=False), measured)


def find_ways(plan: Plan, cpi: CpiPath, months: int, *, cash: bool, tick: Tick) -> Found:
    known = Known.of(plan, cpi)
    base = known.plan
    best = search(base, cpi, lambda done: tick(0.2 * done))
    top = replay(base, best.orders, cpi, targets=best.targets, daily=False)
    tick(0.3)
    winners, losers = picks(known, months, cash=cash)

    def way(chosen: list[Pick]) -> Way:
        stocks = [x.asset for x in chosen]
        done = replay(base, orders(known, stocks), cpi, daily=False)
        return Way(done, float(leaves(known, np.array([stocks], dtype=np.int64))[0]))

    winner, loser, even = way(winners), way(losers), even_way(base, cpi)
    tick(0.6)
    chosen, every = every_route(known, cash=cash)
    routes = leaves(known, chosen)
    tick(1.0)
    # The search leaves out what losses save: another way under the same calendar is a floor.
    others = winner, loser, even
    ceiling = Way(
        max(top, *(x.done for x in others), key=lambda x: x.final),
        max(best.final, *(x.measured for x in others)),
    )
    return Found(known, ceiling, winner, loser, even, winners, losers, routes, every)
