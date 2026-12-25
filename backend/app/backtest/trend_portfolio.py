r"""One capital split between assets by their trend, rebalanced on a rhythm (BT2, ADR 0261).

**The grid.** Daily bars of :math:`N` symbols on the days every symbol that has started trades
(``assets_of``), so each fill is on a real bar of its symbol.

**The decision**, at the close of the last trading day of each period of the rhythm (a day, a week,
two weeks, a month, a quarter), for each asset with ``READY`` daily returns behind it (more when a
trend time is longer), from the closes :math:`C` up to that day:

.. math::
    s_i = \frac{1}{|L|} \sum_{\ell \in L}
          \mathbf 1\!\left[\frac{C_{i,t}}{C_{i,t-\ell}} > \frac{G_t}{G_{t-\ell}}\right], \qquad
    b_i = \frac{1/\sigma_i}{\sum_j 1/\sigma_j}, \qquad w_i = b_i \, s_i

:math:`L` the trend times in trading days, :math:`G` what idle cash grew (BT1, ``cash.growth``; 1
without interest) and :math:`\sigma_i` the deviation of its last ``VOL`` daily returns. The rest,
:math:`1 - \sum_i w_i`, is cash at that interest. No cap and no smallest trade (the user's answer).

**The fills**, at the next bar's open :math:`O`. With the worth before them
:math:`V = c + \sum_i u_i O_i`, the worth after them :math:`V'` solves

.. math:: V' = V - \beta \sum_i (w_i V' - u_i O_i)^+ - \varsigma \sum_i (u_i O_i - w_i V')^+

:math:`\beta = (1 + s)(1 + k) - 1` and :math:`\varsigma = 1 - (1 - s)(1 - k)` the cost of a buy and
of a sale at the commission :math:`k` and the slippage :math:`s`, as the engine charges them; then
:math:`u_i = w_i V' / O_i`. Units are fractions, as on the shared account (``portfolio``). The
last bar sells everything at its close: an account is worth what it would be sold for.

**A rebalance that only sells** (a paused paper account's, BT4) moves each holding to the smaller
of its share and what it is: the moves of the equation above, each at most 0, and the cash is
what is left of :math:`V'` beside the holdings.

**The start.** The first decision is at the first close at which half the symbols (two at least)
are ready: scoring, the account and holding all start from it.

**Three ways to choose** the times and the rhythm (a ``Point``), walked forward like the boards'
families (``leaderboard.windows``):

* ``fixed``: 1, 3, 6 and 12 months, once a month, in every window.
* ``search``: the point of the grid with the best in-sample Sharpe in each window. The account is
  one: it moves to the new point at the window's first open and pays for it.
* ``average``: every point at once. Over all the sets of one to :math:`k` times, the mean of
  :math:`s_i` is by symmetry the mean over the times themselves, so it is one account a rhythm with
  every time in it, each from an equal part of the capital, left alone after.

A point's in-sample Sharpe is read on its part of one run over all the history before the holdout.
Holding is the same symbols in equal parts, each bought when it is ready (``held_equally``).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

import numpy as np

from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.models.calc import Calc
from app.models.symbols import SymbolInfo

from .account import TAX, AgainstHolding, annual, taxed
from .cash import YEAR_SECONDS, growth, since
from .engine import BoolArray, Settings
from .metrics import TINY, compute, excess_returns, span_years
from .portfolio import held_equally
from .runs import hold

#: Daily returns an asset needs behind it before it can be held: a year.
READY = 252
#: Daily returns of the deviation that shares the capital: three months.
VOL = 63
#: No bar for this long: the asset stopped trading.
ENDED = 10 * SECONDS_PER_DAY
#: Relative change of :math:`V'` at which its solution has settled.
SETTLED = 1e-13

Rhythm = Literal["day", "week", "two_weeks", "month", "quarter"]
#: Trading days in a period of each rhythm: how far another start may move it.
RHYTHM_DAYS: dict[Rhythm, int] = {"day": 1, "week": 5, "two_weeks": 10, "month": 21, "quarter": 63}
Way = Literal["fixed", "search", "average"]


@dataclass(frozen=True, slots=True)
class Point:
    """What a decision reads: the trend times (trading days) and the rhythm."""

    times: tuple[int, ...]
    rhythm: Rhythm


FIXED = Point((21, 63, 126, 252), "month")


def points_of(times: Sequence[int], together: int, rhythms: Sequence[Rhythm]) -> list[Point]:
    """Every set of one to ``together`` of ``times`` on every rhythm."""
    return [
        Point(chosen, r)
        for r in rhythms
        for n in range(1, min(together, len(times)) + 1)
        for chosen in combinations(sorted(times), n)
    ]


@dataclass(frozen=True, slots=True, eq=False)
class Assets:
    """Daily bars of the symbols on one grid of days: NaN before a symbol's first bar."""

    infos: tuple[SymbolInfo, ...]
    times: IntArray
    open: FloatArray  # (days, symbols)
    close: FloatArray
    frames: tuple[BarFrame, ...]  # each symbol's own bars on the grid's days
    last: IntArray | None = None  # the last day each may be held for (an account's; None: any)

    @property
    def first(self) -> IntArray:
        """The grid's day each symbol starts on."""
        return np.argmax(np.isfinite(self.close), axis=0)


def assets_of(listed: Sequence[tuple[SymbolInfo, BarFrame]]) -> Assets:
    """The symbols' bars on the days every symbol that has started trades."""
    days = np.unique(np.concatenate([f.time for _, f in listed]))
    for _, f in listed:
        if len(f):  # none before a holdout: its column stays NaN, never ready
            days = days[(days < f.time[0]) | np.isin(days, f.time)]
    opens, closes = (np.full((len(days), len(listed)), np.nan) for _ in range(2))
    frames: list[BarFrame] = []
    for i, (_, f) in enumerate(listed):
        frame = f.take(np.flatnonzero(np.isin(f.time, days)))
        at = np.searchsorted(days, frame.time)
        opens[at, i], closes[at, i] = frame.open, frame.close
        frames.append(frame)
    return Assets(tuple(info for info, _ in listed), days, opens, closes, tuple(frames))


def periods(times: IntArray, rhythm: Rhythm) -> IntArray:
    """The number of each day's period (weeks from Monday; every second week from 1970's)."""
    days = times // SECONDS_PER_DAY
    if rhythm == "day":
        return days
    if rhythm in ("week", "two_weeks"):
        return (days + 3) // 7 // (1 if rhythm == "week" else 2)
    months = times.astype("datetime64[s]").astype("datetime64[M]").astype(np.int64)
    return months // (1 if rhythm == "month" else 3)


def decision_days(times: IntArray, rhythm: Rhythm, later: int = 0) -> IntArray:
    """The last trading day of each period, ``later`` days after it (the last bar decides nothing:
    its next open is not there)."""
    ends = np.flatnonzero(np.diff(periods(times, rhythm)) != 0) + later
    return ends[ends < len(times) - 1]


class Trend:
    """The scores and the base shares of ``a`` at every close (module docstring); a symbol is held
    once it has the bars of the longest of ``times`` and of ``wait``."""

    def __init__(
        self, a: Assets, calc: Calc, times: Sequence[int], vol: int = VOL, wait: int = 0
    ) -> None:
        c = a.close
        grown = growth(a.times, int(a.times[0]), calc)
        cash = np.ones(len(a.times)) if grown is None else grown
        self.times = tuple(sorted(set(times)))
        self.above = np.zeros((len(self.times), *c.shape), dtype=np.bool_)
        for k, n in enumerate(self.times):
            with np.errstate(invalid="ignore"):  # NaN before a symbol's bars: no trend
                self.above[k, n:] = c[n:] / c[:-n] > (cash[n:] / cash[:-n])[:, None]
        r = np.full(c.shape, np.nan)
        r[1:] = c[1:] / c[:-1] - 1
        back = max(READY, vol, wait, *self.times)
        self.ready = np.arange(len(c))[:, None] >= a.first + back
        sigma = _deviation(r, vol)
        self.ready &= sigma > TINY
        if a.last is not None:
            self.ready &= np.arange(len(c))[:, None] <= a.last
        inverse = np.where(self.ready, 1 / np.where(self.ready, sigma, 1.0), 0.0)
        total = inverse.sum(axis=1, keepdims=True)
        self.base = np.divide(inverse, total, out=np.zeros_like(inverse), where=total > 0)

    def scores(self, day: int, sets: FloatArray) -> FloatArray:
        """(sets, symbols): ``sets`` (sets, times) weighs the times of each set, 1 in all."""
        return sets @ self.above[:, day, :]

    def weigh(self, chosen: Sequence[Sequence[int]]) -> FloatArray:
        """Each set's equal weights on this trend's times."""
        rows = [[(n in s) / len(set(s)) for n in self.times] for s in chosen]
        return np.array(rows, dtype=np.float64)


def _deviation(r: FloatArray, n: int) -> FloatArray:
    """The population deviation of the last ``n`` rows (a constant factor drops out of the
    shares); NaN while one is missing."""
    out = np.full(r.shape, np.nan)
    if len(r) >= n:
        out[n - 1 :] = np.lib.stride_tricks.sliding_window_view(r, n, axis=0).std(axis=-1)
    return out


def start_of(ready: BoolArray) -> int:
    """The first close at which half the symbols (two at least) are ready; ``len``: never."""
    enough = ready.sum(axis=1) >= max(2, math.ceil(ready.shape[1] / 2))
    return int(np.argmax(enough)) if enough.any() else len(ready)


@dataclass(frozen=True, slots=True, eq=False)
class Rebalance:
    """The accounts' trades at one open: units (accounts, symbols) before and after."""

    day: int  # the bar whose close decided
    at: int  # the bar whose open filled
    before: FloatArray
    after: FloatArray
    worth: FloatArray  # each account's at that open, before the costs


@dataclass(frozen=True, slots=True, eq=False)
class Account:
    """Accounts side by side (the last axis) over bars ``start`` to the last one."""

    start: int
    times: IntArray
    equity: FloatArray  # (bars, accounts)
    held: FloatArray  # the share of the equity in the assets at each close
    realised: FloatArray  # what each bar's sales gained over their average cost, and interest
    traded: FloatArray  # what each bar bought and sold, over the equity
    idle: FloatArray | None  # the growth of idle cash
    units: FloatArray  # (accounts, symbols) held at the last close, before its sale
    basis: FloatArray  # what each unit of them cost on average, fees included
    rebalances: tuple[Rebalance, ...] = ()  # with ``book``


def fees(settings: Settings) -> tuple[float, float]:
    """:math:`\\beta` and :math:`\\varsigma` (module docstring): what a buy and a sale cost."""
    return (
        (1 + settings.slippage) * (1 + settings.cost) - 1,
        1 - (1 - settings.slippage) * (1 - settings.cost),
    )


def follow(
    a: Assets,
    start: int,
    end: int,
    days: IntArray,
    target: Callable[[int], FloatArray],
    settings: Settings,
    capital: float,
    late: int = 0,
    sells_only: Callable[[int], bool] = lambda _: False,
    book: bool = False,
) -> Account:
    """The accounts that hold ``target(day)`` (accounts, symbols) from the open after each of the
    decision ``days`` (``late`` bars after it), over the bars ``start`` to ``end``. The last day
    before ``start`` always decides: the account opens with it. ``sells_only(day)``: that decision
    buys nothing (module docstring); ``book``: keep each rebalance's units."""
    opens, closes = (np.where(np.isfinite(x), x, 0.0) for x in (a.open, a.close))
    first = np.array([start - 1])
    chosen = np.concatenate((first, days[(days >= start) & (days + 1 + late < end)]))
    fills = np.concatenate((first + 1, chosen[1:] + 1 + late))
    origin = since(a.times, start)
    grown = growth(a.times[start:end], origin, settings.calc)
    cash_at = np.concatenate(([1.0], np.ones(end - start) if grown is None else grown))
    buy, sell = fees(settings)
    wanted = target(start - 1)
    units, basis = np.zeros(wanted.shape), np.zeros(wanted.shape)
    n = wanted.shape[0]
    cash = np.full(n, capital)
    equity, held, realised, traded = (np.zeros((end - start, n)) for _ in range(4))
    rebalances: list[Rebalance] = []
    for k, (day, at) in enumerate(zip(chosen.tolist(), fills.tolist(), strict=True)):
        price = opens[at]
        now = units * price
        worth = cash + now.sum(axis=1)
        weights = wanted if k == 0 else target(day)
        most = 0.0 if sells_only(day) else np.inf
        after = worth
        for _ in range(100):
            moved = np.minimum(weights * after[:, None] - now, most)
            fee = buy * np.maximum(moved, 0).sum(axis=1) + sell * np.maximum(-moved, 0).sum(axis=1)
            before, after = after, worth - fee
            if np.all(np.abs(after - before) <= SETTLED * worth):
                break
        moved = np.minimum(weights * after[:, None] - now, most)
        i = at - start
        each = np.divide(moved, price, out=np.zeros_like(moved), where=price > 0)
        sold, bought = np.maximum(-each, 0), np.maximum(each, 0)
        realised[i] += (sold * (price * (1 - sell) - basis)).sum(axis=1)
        total = units - sold + bought
        paid = basis * (units - sold) + bought * price * (1 + buy)
        basis = np.divide(paid, total, out=np.zeros_like(paid), where=total > 0)
        traded[i] = np.abs(moved).sum(axis=1) / worth
        if book:
            rebalances.append(Rebalance(day, at, units, total, worth))
        units = total
        cash = (
            after * np.maximum(1 - weights.sum(axis=1), 0.0)
            if most
            else after - (now + moved).sum(axis=1)
        )
        until = int(fills[k + 1]) - start if k + 1 < len(fills) else end - start
        rows = cash_at[i + 1 : until + 1, None] / cash_at[i]
        money = cash * rows
        realised[i:until] += np.diff(np.concatenate((cash[None, :], money)), axis=0)
        inside = closes[start + i : start + until] @ units.T
        equity[i:until] = money + inside
        held[i:until] = inside / equity[i:until]
        cash = money[-1]
    price = closes[end - 1]
    equity[-1] -= sell * (units @ price)
    realised[-1] += (units * (price * (1 - sell) - basis)).sum(axis=1)
    return Account(
        start,
        a.times[start:end],
        equity,
        held,
        realised,
        traded,
        grown,
        units,
        basis,
        tuple(rebalances),
    )


def together(parts: Sequence[Account]) -> Account:
    """Separate accounts read as one (the average's: one a rhythm)."""
    equity = sum((p.equity for p in parts), np.zeros_like(parts[0].equity))
    share = [p.equity / equity for p in parts]
    units = sum((p.units for p in parts), np.zeros_like(parts[0].units))
    paid = sum((p.units * p.basis for p in parts), np.zeros_like(units))
    return Account(
        parts[0].start,
        parts[0].times,
        equity,
        sum((p.held * s for p, s in zip(parts, share, strict=True)), np.zeros_like(equity)),
        sum((p.realised for p in parts), np.zeros_like(equity)),
        sum((p.traded * s for p, s in zip(parts, share, strict=True)), np.zeros_like(equity)),
        parts[0].idle,
        units,
        np.divide(paid, units, out=np.zeros_like(paid), where=units > 0),
    )


@dataclass(frozen=True, slots=True)
class Tweak:
    """What a passport's test changes (BT3): every trend time and the deviation's window scaled,
    the fills later, and the decision days later by a part of their period."""

    times: float = 1.0
    vol: float = 1.0
    late: int = 0
    shift: float = 0.0


PLAIN = Tweak()


def scaled(n: int, by: float) -> int:
    return max(2, round(n * by))


def shifted(rhythm: Rhythm, by: float) -> int:
    """Trading days in the part ``by`` of the rhythm's period (a whole one moves nothing)."""
    return round(by * RHYTHM_DAYS[rhythm]) % RHYTHM_DAYS[rhythm]


def rhythms_of(menu: Sequence[Point]) -> list[Rhythm]:
    used = {p.rhythm for p in menu}
    return [r for r in RHYTHM_DAYS if r in used]


def held_points(way: Way, chosen: Sequence[Point], menu: Sequence[Point]) -> list[list[Point]]:
    """The points the way trades side by side: for the average, one a rhythm with every time."""
    if way != "average":
        return [list(chosen)]
    times = tuple(sorted({n for p in menu for n in p.times}))
    return [[Point(times, r)] * len(chosen) for r in rhythms_of(menu)]


def walked(
    a: Assets,
    way: Way,
    chosen: Sequence[Point],
    menu: Sequence[Point],
    starts: Sequence[int],
    end: int,
    settings: Settings,
    tweak: Tweak = PLAIN,
) -> Account:
    """The account of ``way`` that trades ``chosen[k]`` from bar ``starts[k]`` (a window's first)
    to the next window's, the last one to ``end``."""
    lines = held_points(way, chosen, menu)
    # A search waits for its menu's longest time, as it did in-sample: the longest one it chose
    # would tell an early window what a later one chose (ADR 0271).
    longest = max(n for p in menu for n in p.times) if way == "search" else 0
    parts: list[Account] = []
    for line in lines:
        moved = [Point(tuple(scaled(n, tweak.times) for n in p.times), p.rhythm) for p in line]
        trend = Trend(
            a,
            settings.calc,
            sorted({n for p in moved for n in p.times}),
            scaled(VOL, tweak.vol),
            scaled(longest, tweak.times),
        )
        weights = trend.weigh([p.times for p in moved])
        days: list[IntArray] = []
        for k, p in enumerate(moved):
            until = starts[k + 1] - 1 if k + 1 < len(starts) else end
            own = decision_days(a.times, p.rhythm, shifted(p.rhythm, tweak.shift))
            days.append(own[(own >= starts[k] - 1) & (own < until)])
            if k and p != moved[k - 1]:  # the new numbers take over at the window's first open
                days.append(np.array([starts[k] - 1]))
        every = np.unique(np.concatenate(days))

        def target(day: int, trend: Trend = trend, weights: FloatArray = weights) -> FloatArray:
            k = int(np.searchsorted(starts, day + 1, side="right")) - 1
            return trend.scores(day, weights[[k]]) * trend.base[day]

        capital = settings.capital / len(lines)
        parts.append(follow(a, starts[0], end, every, target, settings, capital, tweak.late))
    return together(parts)


def in_sample(
    a: Assets,
    menu: Sequence[Point],
    start: int,
    end: int,
    spans: Sequence[tuple[int, int]],
    settings: Settings,
    tick: Callable[[], object] = lambda: None,
) -> FloatArray:
    """(points, spans): the annual Sharpe of each point of ``menu`` on each in-sample span of bars,
    read on its one run from ``start`` to ``end`` (0: it did not vary)."""
    trend = Trend(a, settings.calc, sorted({n for p in menu for n in p.times}))
    out = np.zeros((len(menu), len(spans)))
    for rhythm in rhythms_of(menu):
        rows = [i for i, p in enumerate(menu) if p.rhythm == rhythm]
        weights = trend.weigh([menu[i].times for i in rows])
        run = follow(
            a,
            start,
            end,
            decision_days(a.times, rhythm),
            lambda day, w=weights: trend.scores(day, w) * trend.base[day],
            settings,
            settings.capital,
        )
        for j, i in enumerate(rows):
            x = excess_returns(run.equity[:, j], settings.capital, run.idle)
            for s, (b, e) in enumerate(spans):
                part = x[b - start : e - start]
                sd = float(np.std(part, ddof=1)) if len(part) > 1 else 0.0
                per_year = per_year_of(a.times[b:e])
                out[i, s] = float(np.mean(part)) / sd * math.sqrt(per_year) if sd > TINY else 0.0
        tick()
    return out


def per_year_of(times: IntArray) -> float:
    years = float(times[-1] - times[0]) / YEAR_SECONDS
    return (len(times) - 1) / years if years > 0 else math.nan


def holding(a: Assets, account: Account, ready: BoolArray, settings: Settings) -> FloatArray:
    """The equity over ``account``'s bars of holding its symbols in equal parts, each from the
    first open after it was ready (module docstring), at the same costs and interest."""
    start, end = account.start, account.start + len(account.times)
    shares: list[tuple[IntArray, FloatArray]] = []
    for i, info in enumerate(a.infos):
        was = ready[:end, i]
        begin = max(start, int(np.argmax(was)) + 1) if was.any() else end
        if end - begin < 2:  # noqa: PLR2004 - never held: its part stays cash
            shares.append((account.times, _cash(account, settings.capital)))
            continue
        frame = a.frames[i]
        lag = len(a.times) - len(frame)  # the grid's days before its first bar
        equity, _ = hold(frame.take(slice(0, end - lag)), begin - lag, settings, info)
        shares.append((a.times[begin:end], equity))
    return held_equally(shares, settings.capital, account.times, account.idle)


def against_holding(account: Account, held: FloatArray, capital: float) -> AgainstHolding:
    """``account`` beside ``held`` (``holding``)."""
    years = float(account.times[-1] - account.times[0]) / YEAR_SECONDS
    per_year = per_year_of(account.times)
    mine, idle = account.equity[:, 0], account.idle
    always = np.ones(len(held), dtype=np.bool_)
    gain, span = float(held[-1]) - capital, span_years(years, len(held))
    return AgainstHolding(
        strategy=compute(mine, [], account.held[:, 0] > 0, years, per_year, capital, idle=idle),
        buy_and_hold=compute(held, [], always, years, per_year, capital, idle=idle),
        after_tax=annual(taxed(account.times, mine, account.realised[:, 0]) / capital, span),
        hold_after_tax=annual((float(held[-1]) - TAX * max(gain, 0.0)) / capital, span),
    )


def _cash(account: Account, capital: float) -> FloatArray:
    return capital * (np.ones(len(account.times)) if account.idle is None else account.idle)
