r"""An agent's run to a cursor (AG0, ADR 0086): the engine on each sleeve, ``combine`` on the
account.

A **cursor** is a moment (UTC epoch seconds; a replay's day: the midnight UTC after it, a forward
agent's: now). Each sleeve (a frozen strategy on a symbol) reads its bars as they were known then:
loaded up to the session of the moment (``until``: a corporate action after it is not applied),
cut to the bars closed by the cursor (``close_times``); its signals are computed on those bars
only. The engine trades them from the agent's first session, its last close deciding too
(``decide_last``: the order for the next open), each sleeve by its own strategy's profile.

The **account** is ``portfolio.combine`` at equal weight :math:`1/N` over the definition's
:math:`N` sleeves (always all of them, so that an allocation does not depend on how many have
bars yet), each bar at its close: a sleeve's position still open at the cursor is marked there,
and the account is worth what it would be sold for at the cursor (as ``/backtest``'s last equity).
A fill's units in the account are the sleeve's times its allocation's scale (0: an episode the
account could not take). Nothing here keeps accounts of its own.

**Events.** Each order (``Run.orders``) and fill (``Run.executions``, not the sale at the cursor)
is an ``order`` or ``fill`` row, known when its bar closed; in the order they became known.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta

import numpy as np

from app.api.backtest import BacktestSettings, engine_settings
from app.api.strategies import signals_of, source_of
from app.backtest.engine import AT_CLOSE, AT_OPEN, Settings
from app.backtest.market import YEAR_SECONDS, close_times, first_bar, open_times
from app.backtest.metrics import Metrics, compute
from app.backtest.portfolio import Combined, Sleeve, combine, held_equally
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import TooFewBarsError, Traded, hold, trade
from app.backtest.signals import IndicatorSource, bar_days
from app.data.bar_service import BarService
from app.data.sessions import session_days
from app.data.spread_profile import SpreadProfiles
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

from .definition import AgentDefinition, Frozen
from .journal import JournalRow

AT = {AT_OPEN: "open", AT_CLOSE: "close"}  # else inside


def cursor_of(at: date | int) -> int:
    """A cursor (UTC epoch seconds) from a day (the midnight UTC after it) or a moment."""
    if isinstance(at, int):
        return at
    return int(datetime(at.year, at.month, at.day, tzinfo=UTC).timestamp()) + SECONDS_PER_DAY


@dataclass(frozen=True, slots=True, eq=False)
class SleeveRun:
    """A frozen strategy on a symbol, run to the cursor."""

    frozen: Frozen
    info: SymbolInfo
    interval: Interval
    frame: BarFrame  # the bars closed by the cursor
    closes: IntArray  # when each closed
    start: int  # its first bar traded
    traded: Traded
    settings: Settings
    source: str
    provisional_from: int | None
    indicators: IndicatorSource  # on the same bars: what a recommendation reads beside the run

    def sleeve(self) -> Sleeve:
        """As the account reads it: from its first bar traded, a position still open at the
        cursor held through it and marked there."""
        r, s = self.traded.result, self.start
        trades = [
            replace(t, entry_index=t.entry_index - s, exit_index=t.exit_index - s) for t in r.trades
        ]
        equity = r.equity.copy()
        if r.open_at_end:
            trades[-1] = replace(trades[-1], exit_index=len(equity))
            equity[-1] = r.marked
        opens = open_times(self.frame.time[s:], self.interval, self.info)
        return Sleeve(self.closes[s:], equity, trades, opens=opens, sold=float(r.equity[-1]))


@dataclass(frozen=True, slots=True, eq=False)
class AgentRun:
    cursor: int
    sleeves: list[SleeveRun]
    account: Combined  # its last equity: sold at the cursor
    metrics: Metrics
    held: FloatArray  # the sleeves' symbols bought and held in equal weight, on the account's grid
    held_metrics: Metrics
    events: list[JournalRow]


def _until(info: SymbolInfo, cursor: int) -> date:
    """The session of the cursor's moment: the last a bar closed by it can belong to."""
    day = session_days(np.array([cursor - 1]), info.timezone, info.session_start_minutes)[0]
    return date(1970, 1, 1) + timedelta(days=int(day))


def run_sleeve(
    frozen: Frozen,
    symbol: str,
    interval: Interval | None,
    account: tuple[date, BacktestSettings],
    cursor: int,
    live: bool,
    deps: tuple[BarService, PythonStrategies, SpreadProfiles],
) -> SleeveRun | None:
    """``frozen`` on ``symbol`` to ``cursor`` (``live``: now, with the newest bars, provisional
    ones too), for an ``account``: its first session traded, its capital and costs; None before
    its first bar traded has closed."""
    service, files, profiles = deps
    first, costs = account
    profile = PROFILES[frozen.strategy.profile]
    until = None if live else _until(service.resolve(symbol), cursor)
    bars, source = source_of(symbol, profile, interval, until, service)
    info, iv = bars.symbol, source.interval
    closes = close_times(bars.frame.time, iv, info)
    n = int(np.searchsorted(closes, cursor, side="right"))
    frame = bars.frame.take(slice(0, n))
    start = first_bar(frame, iv, first)
    if start >= n:
        return None
    indicators = source.prefix(n)
    signals = signals_of(frozen.strategy, indicators, files)
    settings = engine_settings(costs, profile, profiles, service)
    traded = trade(
        frame, iv, profile, info, signals, frozen.strategy, settings, start, decide_last=True
    )
    return SleeveRun(
        frozen,
        info,
        iv,
        frame,
        closes[:n],
        start,
        traded,
        settings,
        bars.source,
        bars.provisional_from,
        indicators,
    )


def run_agent(
    definition: AgentDefinition,
    frozen: list[Frozen],
    cursor: int,
    live: bool,
    service: BarService,
    files: PythonStrategies,
    profiles: SpreadProfiles,
) -> AgentRun:
    """The agent to ``cursor`` (module docstring); ``frozen``: its strategies, in the
    definition's order."""
    deps = (service, files, profiles)
    account = definition.start, definition.settings
    runs = [
        run_sleeve(f, symbol, s.interval, account, cursor, live, deps)
        for s, f in zip(definition.strategies, frozen, strict=True)
        for symbol in s.symbols
    ]
    n = len(runs)
    sleeves = [r for r in runs if r is not None]
    if not sleeves:
        raise TooFewBarsError("No bar has closed yet from the agent's start: run it later")
    capital = definition.settings.capital
    account = combine([r.sleeve() for r in sleeves], capital, lambda _i, _k: 1 / n)
    # The years from the first bar opened to the last: as a watchlist's portfolio reads them.
    opened = [r.frame.time[r.start :] for r in sleeves]
    years = float(max(t[-1] for t in opened) - min(t[0] for t in opened)) / YEAR_SECONDS
    per_year = (len(account.times) - 1) / years if years > 0 else float("nan")
    metrics = compute(account.equity, account.trades, account.in_market, years, per_year, capital)
    held = held_equally(
        [(r.closes[r.start :], hold(r.frame, r.start, r.settings, r.info)[0]) for r in sleeves],
        capital,
        account.times,
    )
    held_metrics = compute(held, [], np.ones(len(held), dtype=np.bool_), years, per_year, capital)
    events = _events(sleeves, account)
    return AgentRun(cursor, sleeves, account, metrics, held, held_metrics, events)


def _events(sleeves: list[SleeveRun], account: Combined) -> list[JournalRow]:
    """Each sleeve's orders and fills as journal rows, in the order they became known."""
    keyed = [kr for i, r in enumerate(sleeves) for kr in _sleeve_events(i, r, account.scale[i])]
    return [row for _, row in sorted(keyed, key=lambda kr: kr[0])]


def _sleeve_events(
    i: int, r: SleeveRun, scale: FloatArray
) -> list[tuple[tuple[int, int, int, int, int], JournalRow]]:
    """Sleeve ``i``'s rows, each with its place: when known, then the sleeve, its bar, a bar's
    fills before its close's order."""
    days = bar_days(r.frame, r.interval)
    limit = (r.frozen.data_until - date(1970, 1, 1)).days

    def row(t: int, **fields: object) -> JournalRow:
        bar = int(r.frame.time[t])
        return JournalRow.model_validate(
            {
                "known_at": int(r.closes[t]),
                "bar_time": bar,
                "strategy": r.frozen.name,
                "symbol": r.info.symbol,
                "interval": r.interval.value,
                "source": r.source,
                "provisional": r.provisional_from is not None and bar >= r.provisional_from,
                "in_sample": bool(days[t] <= limit),
                **fields,
            }
        )

    out: list[tuple[tuple[int, int, int, int, int], JournalRow]] = []
    result = r.traded.result
    for j, e in enumerate(result.executions):
        if e.reason == "end":  # the sale at the cursor: the position is still open
            continue
        fill = row(
            e.index,
            kind="fill",
            action="entry" if e.opening else "exit",
            side=e.side,
            reason=e.reason,
            units=e.units * float(scale[e.index - r.start]),
            price=e.price,
            at=AT.get(e.at, "inside"),
        )
        out.append(((int(r.closes[e.index]), i, e.index, 0, j), fill))
    for j, o in enumerate(result.orders):
        priced = None if o.price is None else {"order": o.kind, "limit": o.limit}
        order = row(
            o.index,
            kind="order",
            action=o.action,
            side=o.side,
            reason=o.reason,
            price=o.price,
            detail=priced,
        )
        out.append(((int(r.closes[o.index]), i, o.index, 1, j), order))
    return out
