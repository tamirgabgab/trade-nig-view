r"""A trend portfolio's paper account run to a cursor (BT4, ADR 0264).

It is ``backtest.trend_portfolio``'s account (``follow``) from its first session, on the bars
closed by the cursor, each of its lines (``TrendPlan.lines``) on an equal part of the capital.

**The decisions** are the closes of the last trading day of each period. The walk reads those from
the days it has; here the next session comes from the exchange's calendar, so a month's last day is
known at its own close and its orders are ready before the next open. The first decision is the last
close before the first session: the opening purchases are known before that session opens.

**A pause** (``runner``'s: the closes after a ``pause`` row's cursor, to its ``resume``'s) makes
each rebalance decided in it sell only; what was decided before it fills as decided.

**An asset that stops trading** (``ENDED`` with no bar while the others trade and a provider
answers for it, ADR 0271) keeps its last price; it is worth nothing in the next decision, which
sells it at that price, and the others share its part. It stays out, also if its bars come back: a
run on other days than the journal's would be another account. One the universe no longer knows is
read from what is stored.

**Events.** Each asset a decision moves is an ``order`` row (``buy`` or ``sell``), known at that
close, and a ``fill`` row at the next open, known when that bar closed. The lines are netted into
one row an asset. A row's ``from_pct`` and ``to_pct`` are the asset's shares of the whole account:
an order's at its close, a fill's at its open. An order's units are an estimate at its close.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal

import numpy as np

from app.api.strategies import HISTORY_LIMIT
from app.backtest import trend_portfolio as tp
from app.backtest.engine import BoolArray, Settings
from app.backtest.market import close_times
from app.backtest.portfolio import Combined
from app.backtest.runs import TooFewBarsError
from app.data.adjust import dividend_adjust
from app.data.bar_service import BarService, BarsResult
from app.data.sessions import session_days
from app.data.trading_calendar import hours_of, nyse_hours
from app.errors import SymbolNotFoundError
from app.models.bars import ENDED, SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

from .definition import AgentDefinition, TrendLine, TrendPlan
from .journal import JournalRow

EPOCH = date(1970, 1, 1)
#: Sessions of the calendar read ahead for the next rebalance: over a quarter.
AHEAD = 140
#: A move under this part of the account is none (the arithmetic's own noise).
NOTHING = 1e-9


@dataclass(frozen=True, slots=True)
class Leg:
    """An asset of the account at its last close."""

    info: SymbolInfo
    units: float
    basis: float  # what a unit cost on average, fees included
    since: int | None  # the bar it was bought at, from nothing; None: not held
    price: float
    share: float  # of the account, 0 to 1
    target: float | None  # the share decided at the last close; None: nothing was decided
    move: float  # units to buy (or sell, negative) at the next open, at the last close's price
    ended: date | None  # its last bar's day, once it stopped trading


@dataclass(frozen=True, slots=True)
class TrendState:
    plan: TrendPlan
    legs: list[Leg]
    decided: date  # the last decision's close
    next: date  # the next decision's, after the last close
    worth: float  # the account at its last close, before the sale its equity ends with


@dataclass(frozen=True, slots=True, eq=False)
class TrendRun:
    account: Combined
    held: FloatArray  # its assets bought and held in equal parts
    opened: IntArray  # the bars traded
    events: list[JournalRow]
    state: TrendState


def session_of(info: SymbolInfo, cursor: int) -> date:
    """The session of the cursor's moment: the last a bar closed by it can belong to."""
    day = session_days(np.array([cursor - 1]), info.timezone, info.session_start_minutes)[0]
    return EPOCH + timedelta(days=int(day))


def last_close(info: SymbolInfo, cursor: int) -> int:
    """The newest daily close by ``cursor``, whether or not its bar is there (``close_times``: a
    short day's is read at the usual hour)."""
    days = nyse_hours()[0]
    at = int(np.searchsorted(days, cursor // SECONDS_PER_DAY, side="right"))
    closes = close_times(days[max(at - 5, 0) : at] * SECONDS_PER_DAY, Interval.D1, info)
    return int(closes[closes <= cursor][-1])


def infos_of(service: BarService, symbols: Sequence[str]) -> tuple[list[SymbolInfo], set[str]]:
    """The assets, and those among them the universe no longer knows: read as the others are, whose
    money and calendar they share."""
    known: dict[str, SymbolInfo] = {}
    lost: SymbolNotFoundError | None = None
    for s in symbols:
        try:
            known[s] = service.resolve(s)
        except SymbolNotFoundError as e:
            lost = e
    if lost is not None and not known:
        raise lost
    like = next(iter(known.values()))
    gone = {s for s in symbols if s not in known}
    known |= {s: like.model_copy(update={"symbol": s, "display": s, "name": s}) for s in gone}
    return [known[s] for s in symbols], gone


def stored(service: BarService, info: SymbolInfo) -> BarsResult:
    """The daily bars the cache holds of an asset the universe no longer knows."""
    held = service.cached(info, Interval.D1)
    if held is None:
        raise SymbolNotFoundError(f"Unknown symbol '{info.symbol}', and none of its bars is stored")
    frame = dividend_adjust(held.frame)
    return BarsResult(info, Interval.D1, True, frame, False, held.source, stale=True)


def answered(service: BarService, info: SymbolInfo, gone: set[str]) -> float:
    """When a provider last answered for an asset's daily bars: a download that failed since says
    nothing about it. One the universe no longer knows is asked for no more."""
    held = None if info.symbol in gone else service.coverage(info, Interval.D1)
    return float("inf") if held is None else held.fetched_at


def _ended(
    listed: Sequence[tuple[SymbolInfo, BarFrame]], first: int, asked: Sequence[float]
) -> dict[int, int]:
    """The last bar of each asset (by its place) that stopped trading: the first gap over
    ``ENDED`` in its bars, or to the others' newest as far as it was ``answered``, that ends
    after the day ``first``."""
    newest = max((int(f.time[-1]) for _, f in listed if len(f)), default=0)
    out: dict[int, int] = {}
    for i, (_, f) in enumerate(listed):
        after = np.append(f.time[1:], int(min(newest, asked[i])))[: len(f)]
        gaps = np.flatnonzero((after - f.time > ENDED) & (after >= first * SECONDS_PER_DAY))
        if len(gaps):
            out[i] = int(gaps[0])
    return out


def _assets(
    listed: list[tuple[SymbolInfo, BarFrame]], first: int, asked: Sequence[float]
) -> tuple[tp.Assets, dict[int, date]]:
    """The assets on the days they share, and the last day of each one that stopped trading: its
    last price from there on."""
    ended = _ended(listed, first, asked)
    if not ended:
        return tp.assets_of(listed), {}
    days = np.unique(np.concatenate([f.time for _, f in listed]))
    ends: dict[int, int] = {}  # each one's last bar
    for i, at in ended.items():
        info, frame = listed[i]
        ends[i] = int(frame.time[at])
        more = days[days > ends[i]]
        flat = np.full(len(more), frame.close[at])
        rest = BarFrame.from_columns(more, flat, flat, flat, flat)
        listed[i] = info, BarFrame.concat([frame.take(slice(0, at + 1)), rest])
    a = tp.assets_of(listed)
    until = [ends.get(i, int(a.times[-1])) for i in range(len(listed))]
    last = np.searchsorted(a.times, np.array(until, dtype=np.int64), side="right") - 1
    return replace(a, last=last), {
        i: EPOCH + timedelta(days=t // SECONDS_PER_DAY) for i, t in ends.items()
    }


def run_trend(
    definition: AgentDefinition,
    cursor: int,
    live: bool,
    service: BarService,
    paused: Sequence[tuple[int, int]],
) -> TrendRun:
    """The account to ``cursor`` (module docstring); ``live``: with the newest bars."""
    plan = definition.trend
    assert plan is not None  # noqa: S101 - the caller's choice of this run
    infos, gone = infos_of(service, plan.symbols)
    results = [
        stored(service, info)
        if info.symbol in gone
        else service.get_bars(
            info.symbol,
            Interval.D1,
            until=None if live else session_of(info, cursor),
            limit=HISTORY_LIMIT,
        )
        for info in infos
    ]
    listed: list[tuple[SymbolInfo, BarFrame]] = []
    for r in results:
        n = np.searchsorted(close_times(r.frame.time, Interval.D1, r.symbol), cursor, side="right")
        listed.append((r.symbol, r.frame.take(slice(0, int(n)))))
    first = (definition.start - EPOCH).days
    a, ended = _assets(listed, first, [answered(service, i, gone) for i in infos])
    n = len(a.times)
    if n == 0:
        raise TooFewBarsError("None of its assets has a bar yet")
    days, _, _ = hours_of(a.infos[0])
    last = int(a.times[-1]) // SECONDS_PER_DAY
    ahead = days[np.searchsorted(days, last, side="right") :][:AHEAD] * SECONDS_PER_DAY
    start = int(np.searchsorted(a.times // SECONDS_PER_DAY, first))
    if start == n and int(ahead[0]) != first * SECONDS_PER_DAY:
        raise TooFewBarsError("Its first decision is at the last close before it starts")
    costs = definition.settings
    settings = Settings(
        capital=costs.capital,
        cost=costs.cost_pct / 100,
        slippage=costs.slippage_bps / 10_000,
        calc=costs.calc,
    )
    closes = close_times(a.times, Interval.D1, a.infos[0])
    stopped = np.zeros(n, dtype=np.bool_)
    for p, r in paused:
        stopped |= (closes > p) & (closes <= r)
    grid = np.append(a.times, ahead[0])
    lines = [_line(a, x, start, grid, settings, len(plan.lines), stopped) for x in plan.lines]
    rows = {r.symbol.symbol: (r.source, r.provisional_from) for r in results}
    book = _Book(a, start, closes, settings, lines, plan, rows, ended)
    decided = max(day for x in lines for day in x.decided)
    state = TrendState(
        plan=plan,
        legs=book.legs(),
        decided=EPOCH + timedelta(days=int(a.times[decided]) // SECONDS_PER_DAY),
        next=EPOCH
        + timedelta(
            days=min(
                int(ahead[tp.decision_days(ahead, x.rhythm)[0]]) // SECONDS_PER_DAY
                for x in plan.lines
            )
        ),
        worth=book.worth(n - 1),
    )
    if start == n:  # decided, and not opened yet: the capital, at the deciding close
        one = np.full(1, settings.capital)
        times, opened = closes[-1:], a.times[-1:]
        return TrendRun(_account(times, one, one * 0, None), one, opened, book.events(), state)
    ran = tp.together([x.run for x in lines if x.run is not None])
    account = _account(closes[start:], ran.equity[:, 0], ran.held[:, 0], ran.idle)
    ready = tp.Trend(a, settings.calc, tp.FIXED.times).ready
    held = tp.holding(a, ran, ready, settings)
    return TrendRun(account, held, a.times[start:], book.events(), state)


@dataclass(frozen=True, slots=True, eq=False)
class _Line:
    """One of the plan's lines: its run (None: not opened yet) and what each decision wants."""

    capital: float
    run: tp.Account | None
    target: Callable[[int], FloatArray]  # the shares decided at a bar's close
    stopped: BoolArray  # the closes that only sell
    decided: list[int]  # the bars that decided, the last bar with them
    units: FloatArray  # (bars from the start, assets) held after each open
    worth: FloatArray  # at each of those closes, nothing sold


def _line(
    a: tp.Assets,
    x: TrendLine,
    start: int,
    grid: IntArray,
    settings: Settings,
    parts: int,
    stopped: BoolArray,
) -> _Line:
    trend = tp.Trend(a, settings.calc, x.times)
    weights = trend.weigh([x.times])
    ends = tp.decision_days(grid, x.rhythm)
    capital, n = settings.capital / parts, len(a.times)

    def target(day: int) -> FloatArray:
        return (trend.scores(day, weights) * trend.base[day])[0]

    decided = [start - 1, *(d for d in ends.tolist() if d >= start)]
    if start == n:
        none = np.zeros((0, len(a.infos)))
        return _Line(capital, None, target, stopped, decided, none, np.zeros(0))
    run = tp.follow(
        a,
        start,
        n,
        ends,
        lambda day: target(day)[None, :],
        settings,
        capital,
        sells_only=lambda day: bool(stopped[day]),
        book=True,
    )
    units = np.zeros((n - start, len(a.infos)))
    for r in run.rebalances:
        units[r.at - start :] = r.after[0]
    worth = run.equity[:, 0].copy()
    worth[-1] += tp.fees(settings)[1] * float(units[-1] @ _known(a.close[-1]))
    return _Line(capital, run, target, stopped, decided, units, worth)


def _known(prices: FloatArray) -> FloatArray:
    """0 for an asset before its first bar: none of it is held."""
    return np.where(np.isfinite(prices), prices, 0.0)


def _account(
    times: IntArray, equity: FloatArray, held: FloatArray, idle: FloatArray | None
) -> Combined:
    """The account as every reader of a run reads one; it has no sleeves."""
    none = np.zeros(0)
    return Combined(
        times=times,
        equity=equity,
        in_market=held > 0,
        trades=[],
        skipped=none.astype(np.int64),
        taken=none.astype(np.int64),
        added=none,
        scale=[],
        gates=[],
        stops=[],
        values=none,
        interest=np.zeros(len(times)),
        idle=idle,
    )


@dataclass(frozen=True, slots=True, eq=False)
class _Book:
    """The lines read as one account: its shares, its events and its assets now."""

    a: tp.Assets
    start: int
    closes: IntArray
    settings: Settings
    lines: list[_Line]
    plan: TrendPlan
    rows: Mapping[str, tuple[str, int | None]]  # each asset's source and first provisional bar
    ended: Mapping[int, date]  # the last day of each asset that stopped trading, by its place

    def units(self, line: _Line, day: int) -> FloatArray:
        """Held at a bar's close (before the start: nothing)."""
        return line.units[day - self.start] if day >= self.start else np.zeros(len(self.a.infos))

    def worth(self, day: int) -> float:
        return sum(self._worth(x, day) for x in self.lines)

    def _worth(self, line: _Line, day: int) -> float:
        return float(line.worth[day - self.start]) if day >= self.start else line.capital

    def at_close(self, day: int) -> tuple[FloatArray, FloatArray]:
        """Each asset's share of the account at a deciding close, held and decided."""
        price, all_of_it = _known(self.a.close[day]), self.worth(day)
        now, then = np.zeros(len(price)), np.zeros(len(price))
        for x in self.lines:
            value = self.units(x, day) * price
            wanted = value
            if day in x.decided:
                wanted = x.target(day) * self._worth(x, day)
                if x.stopped[day]:
                    wanted = np.minimum(wanted, value)
            now, then = now + value, then + wanted
        now, then = now / all_of_it, then / all_of_it
        return now, np.where(np.abs(then - now) < NOTHING, now, then)

    def at_open(self, at: int) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Each asset's share of the account at an open, before and after its fills, and the
        units they moved."""
        price, before = _known(self.a.open[at]), _known(self.a.close[at - 1])
        n = len(price)
        now, then, moved, worth, fees = np.zeros(n), np.zeros(n), np.zeros(n), 0.0, 0.0
        buy, sell = tp.fees(self.settings)
        for x in self.lines:
            had, has = self.units(x, at - 1), self.units(x, at)
            each = has - had
            now, then, moved = now + had * price, then + has * price, moved + each
            worth += self._worth(x, at - 1) + float(had @ (price - before))
            fees += float((np.where(each > 0, buy, sell) * np.abs(each)) @ price)
        moved = np.where(np.abs(moved * price) < NOTHING * worth, 0.0, moved)
        return now / worth, then / (worth - fees), moved

    def events(self) -> list[JournalRow]:
        """The rows in the order they became known (module docstring)."""
        out: list[JournalRow] = []
        for day in sorted({d for x in self.lines for d in x.decided}):
            now, then = self.at_close(day)
            price = _known(self.a.close[day])
            units = np.divide(
                (then - now) * self.worth(day), price, out=np.zeros_like(price), where=price > 0
            )
            out += self._rows("order", day, now, then, units)
            at = day + 1
            if at < len(self.closes):
                now, then, moved = self.at_open(at)
                out += self._rows("fill", at, now, then, moved)
        return sorted(out, key=lambda r: r.known_at or 0)  # stable: a day's fills, then its orders

    def _rows(
        self,
        kind: Literal["order", "fill"],
        bar: int,
        now: FloatArray,
        then: FloatArray,
        units: FloatArray,
    ) -> list[JournalRow]:
        out: list[JournalRow] = []
        time = int(self.a.times[bar])
        until = (self.plan.until - EPOCH).days
        for i, info in enumerate(self.a.infos):
            if units[i] == 0:
                continue
            source, provisional = self.rows[info.symbol]
            buys = units[i] > 0
            slip = self.settings.slippage * (1 if buys else -1)
            fill = kind == "fill"
            out.append(
                JournalRow(
                    kind=kind,
                    known_at=int(self.closes[bar]),
                    bar_time=time,
                    strategy=self.plan.name,
                    symbol=info.symbol,
                    interval=Interval.D1.value,
                    source=source,
                    provisional=provisional is not None and time >= provisional,
                    in_sample=time // SECONDS_PER_DAY <= until,
                    action="buy" if buys else "sell",
                    side=1,
                    reason="rebalance",
                    units=abs(float(units[i])),
                    price=float(self.a.open[bar, i]) * (1 + slip) if fill else None,
                    at="open" if fill else None,
                    detail={"from_pct": 100 * float(now[i]), "to_pct": 100 * float(then[i])},
                )
            )
        return out

    def legs(self) -> list[Leg]:
        last = len(self.closes) - 1
        price = _known(self.a.close[last])
        now, then = self.at_close(last)
        decided = any(last in x.decided for x in self.lines)
        units = sum((self.units(x, last) for x in self.lines), np.zeros(len(price)))
        units = np.where(np.abs(units * price) < NOTHING * self.worth(last), 0.0, units)
        paid = sum(
            (x.run.units[0] * x.run.basis[0] for x in self.lines if x.run is not None),
            np.zeros(len(price)),
        )
        held = sum((x.units for x in self.lines), np.zeros_like(self.lines[0].units)) > 0
        move = (then - now) * self.worth(last)
        out: list[Leg] = []
        for i, info in enumerate(self.a.infos):
            gone = np.flatnonzero(~held[:, i])  # the bars it was not held after their open
            since = self.start + (int(gone[-1]) + 1 if len(gone) else 0)
            out.append(
                Leg(
                    info=info,
                    units=float(units[i]),
                    basis=float(paid[i] / units[i]) if units[i] > 0 else 0.0,
                    since=int(self.a.times[since]) if units[i] > 0 else None,
                    price=float(price[i]),
                    share=float(now[i]),
                    target=float(then[i]) if decided else None,
                    move=float(move[i] / price[i]) if price[i] > 0 else 0.0,
                    ended=self.ended.get(i),
                )
            )
        return out
