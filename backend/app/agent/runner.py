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

**A pause** (a live account's, AG2): the closes after a ``pause`` row's cursor, to its ``resume``'s,
open nothing. Their entries are dropped, and an entry against the position held closes it instead
of reversing; the exits (stop, target, trailing, the exit signal) go on. An order decided before
the pause fills or ends as decided, except a priced entry order still resting at the pause's first
close: that close cancels it (the side's exit signal, as the engine reads one). Resume enters again
from the next close. A live account's bars a year (the borrow's, a volatility's) are those of the
year before its start: the engine's own estimate, over the bars traded, would move every past
bar's borrow with each new bar, and a fill's units with it.

**The first bars (AG9, ADR 0330).** Each series a sleeve reads (its decision bars, a longer
interval's, another symbol's) starts at the bar its agent's first run read first (``firsts``),
whatever came since: by count, the newest 250,000 would leave the first bars traded behind one day,
and older bars downloaded later would move every indicator's start. Daily bars come whole.

**Weights and limits (AG4, ADR 0094).** The account weighs its sleeves by the definition's
``weighting`` (``definition``; risk parity's :math:`\sigma` the sleeve's HAR forecast a year at the
close before the entry, none yet: no allocation; ERC and HRP from the covariance of the
symbols' daily closes, a day's its last bar's, before the entry's day: ``by_covariance``) and
gates their entries by its ``limits`` (``portfolio.combine``): each entry a limit cut is a
``block`` row (``blocked`` or ``trimmed``, its reason, the dollars asked and given), each daily
loss stop a ``block`` row ``stop``.
**The kill switch:** the first close :math:`c^*` at which the account's equity (in dollars) is
:math:`D` below its peak (``portfolio.drawdown``), on final bars (a provisional bar may be revised:
a kill is for good), is a ``kill`` row; from it each sleeve enters
nothing and holds nothing (its exit signals at every close from :math:`c^*`): flat at its next
open, for good. Found once, the sleeves run again from it; journaled, the kill is given
(``killed``), as a pause is.

**A trend portfolio's account** (BT4, ``trend``) has no sleeves: it is one account moved between its
assets, run by its own module and read as any other's.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime

import numpy as np

from app.analysis.covariance import last_per
from app.api.backtest import BacktestSettings, engine_settings
from app.api.strategies import signals_of, source_of
from app.backtest.cash import since
from app.backtest.engine import AT_CLOSE, AT_OPEN, ENGINE_VERSION, BoolArray, Run, Settings
from app.backtest.market import YEAR_SECONDS, close_times, first_bar, open_times
from app.backtest.metrics import Metrics, compute
from app.backtest.portfolio import (
    Combined,
    Gates,
    Limits,
    Sleeve,
    Weight,
    by_covariance,
    combine,
    drawdown,
    held_equally,
)
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import TooFewBarsError, Traded, hold, trade
from app.backtest.signals import IndicatorSource, Signals, bar_days
from app.backtest.sizing import har_volatility
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadCurve, SpreadProfiles
from app.data.trading_calendar import calendar_for, nyse_hours
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

from .definition import AgentDefinition, AgentStrategy, Frozen, Spreads
from .journal import ENGINE, JournalRow
from .trend import TrendState, run_trend, session_of

AT = {AT_OPEN: "open", AT_CLOSE: "close"}  # else inside

#: A pause: the cursors of its ``pause`` and ``resume`` rows (one not resumed: to the end of time).
Span = tuple[int, int]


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
    adjusted: bool = False  # its prices carry the dividends (AG3: a quote is scaled as they are)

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
        return Sleeve(
            self.closes[s:],
            equity,
            trades,
            opens=opens,
            sold=float(r.equity[-1]),
            since=since(self.closes, s),
        )

    def volatility(self) -> FloatArray:
        """The HAR volatility forecast a year at each close (NaN before the first fit)."""
        market = self.traded.market
        return (
            market.vol
            if market.vol is not None
            else har_volatility(self.frame, market.bars_per_year)
        )


@dataclass(frozen=True, slots=True, eq=False)
class AgentRun:
    cursor: int
    sleeves: list[SleeveRun]
    account: Combined  # its last equity: sold at the cursor
    metrics: Metrics
    held: FloatArray  # the sleeves' symbols bought and held in equal weight, on the account's grid
    held_metrics: Metrics
    events: list[JournalRow]
    capital: float  # the dollars it started with
    limits: Limits | None  # AG4's
    killed: int | None  # the kill switch's close (AG4)
    data_until: date  # the latest of its strategies': in-sample to it (``Frozen``)
    firsts: dict[str, int]  # each series' first bar, by "SYMBOL interval"
    versions: dict[str, int]  # of what computed it: the engine, and each indicator it read
    trend: TrendState | None = None  # a trend portfolio's (BT4): it has no sleeves


def run_sleeve(
    frozen: Frozen,
    symbol: str,
    interval: Interval | None,
    account: tuple[date, BacktestSettings],
    cursor: int,
    live: bool,
    deps: tuple[BarService, PythonStrategies, SpreadProfiles],
    paused: Sequence[Span] | None = None,
    killed: int | None = None,
    spreads: Mapping[str, SpreadCurve | None] | None = None,
    firsts: dict[str, int] | None = None,
) -> SleeveRun | None:
    """``frozen`` on ``symbol`` to ``cursor`` (``live``: now, with the newest bars, provisional
    ones too), for an ``account``: its first session traded, its capital and costs; ``paused``:
    a live account's pauses (AG2; not None: its bars a year are the year's before its start);
    ``killed``: the kill switch's close (AG4: nothing held from it); ``spreads``: the agent's
    frozen spread curves (AG8; None: the tables' now); ``firsts``: its series' first bars, those
    it reads first added (None: the newest bars, by count)."""
    service, files, profiles = deps
    first, costs = account
    profile = PROFILES[frozen.strategy.profile]
    until = None if live else session_of(service.resolve(symbol), cursor)
    bars, source = source_of(symbol, profile, interval, until, service, firsts=firsts)
    info, iv = bars.symbol, source.interval
    closes = close_times(bars.frame.time, iv, info)
    n = int(np.searchsorted(closes, cursor, side="right"))
    frame = bars.frame.take(slice(0, n))
    start = first_bar(frame, iv, first)
    if start >= n:
        return None
    indicators = source.prefix(n)
    signals = signals_of(frozen.strategy, indicators, files)
    settings = engine_settings(costs, profile, profiles, service, spreads)
    blocked = np.zeros(n, dtype=np.bool_)
    for p, r in paused or ():
        blocked |= (closes[:n] > p) & (closes[:n] <= r)
    flat = closes[:n] >= (killed if killed is not None else np.iinfo(np.int64).max)
    blocked |= flat
    per_year = None if paused is None else _year_before(frame, start)

    def run(s: Signals) -> Traded:
        return trade(
            frame,
            iv,
            profile,
            info,
            s,
            frozen.strategy,
            settings,
            start,
            decide_last=True,
            bars_per_year=per_year,
        )

    traded = _paused(run, signals, blocked, flat) if blocked.any() else run(signals)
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
        bars.adjusted,
    )


def _year_before(frame: BarFrame, start: int) -> float | None:
    """The bars a year in the year before ``start`` (fewer bars: over what there is)."""
    at = int(frame.time[start])
    lo = int(np.searchsorted(frame.time, at - YEAR_SECONDS))
    years = (at - int(frame.time[lo])) / YEAR_SECONDS
    return (start - lo) / years if start - lo > 1 and years > 0 else None


def _paused(
    run: Callable[[Signals], Traded], signals: Signals, blocked: BoolArray, flat: BoolArray
) -> Traded:
    """``signals`` traded with no entry at a ``blocked`` close and every exit at a ``flat`` one
    (module docstring): one run more for each pause that starts with a priced entry order
    resting."""
    s = replace(
        signals,
        long_entry=signals.long_entry & ~blocked,
        short_entry=signals.short_entry & ~blocked,
        long_exit=signals.long_exit | (blocked & signals.short_entry) | flat,
        short_exit=signals.short_exit | (blocked & signals.long_entry) | flat,
    )
    traded = run(s)
    for t in np.flatnonzero(blocked & ~np.concatenate(([False], blocked[:-1]))):
        side = _resting(traded.result, int(t))
        if side:  # its exit signal at the pause's first close cancels it
            name = "long_exit" if side == 1 else "short_exit"
            flags = getattr(s, name).copy()
            flags[t] = True
            s = replace(s, **{name: flags})
            traded = run(s)
    return traded


def _resting(result: Run, t: int) -> int:
    """The side of the priced entry order resting after bar ``t``'s fills (0: none): the last
    entry ordered before ``t`` was priced, and nothing ended it or filled from it by ``t``."""
    placed = [o for o in result.orders if o.index < t and o.action in ("open", "reverse")]
    if not placed or placed[-1].price is None:
        return 0
    o = placed[-1]
    ended = any(o.index < x.index <= t for x in result.orders if x.action in ("cancel", "expire"))
    filled = any(o.index < e.index <= t and e.opening for e in result.executions)
    return 0 if ended or filled else o.side


def run_agent(
    definition: AgentDefinition,
    frozen: list[Frozen],
    cursor: int,
    live: bool,
    service: BarService,
    files: PythonStrategies,
    profiles: SpreadProfiles,
    paused: Sequence[Span] | None = None,
    killed: int | None = None,
    spreads: Spreads = None,
    firsts: Mapping[str, int] | None = None,
) -> AgentRun:
    """The agent to ``cursor`` (module docstring); ``frozen``: its strategies, in the
    definition's order; ``paused``: a live account's pauses (``run_sleeve``); ``killed``: its
    journaled kill switch (none: found here, when its limits have one); ``spreads``: its frozen
    spread curves (``definition``; None: an agent started before AG8 reads the tables now);
    ``firsts``: its series' first bars as its runs before read them (none yet: this one's, in
    the result)."""
    if definition.trend is not None:
        ran = run_trend(definition, cursor, live, service, paused or ())
        return AgentRun(
            cursor,
            [],
            ran.account,
            *_measured(definition, ran.account, ran.held, ran.opened),
            ran.events,
            definition.settings.capital,
            None,
            None,
            definition.trend.until,
            {},
            {ENGINE: ENGINE_VERSION},
            ran.state,
        )
    deps = (service, files, profiles)
    read = dict(firsts or {})
    curves = (
        None
        if spreads is None
        else {k: None if v is None else v.curve() for k, v in spreads.items()}
    )
    if killed is not None and killed > cursor:  # a later kill: not known at this cursor
        killed = None
    first = definition.start, definition.settings
    owners = [s for s in definition.strategies for _ in s.symbols]

    def sleeves_to(killed: int | None) -> tuple[list[AgentStrategy], list[SleeveRun]]:
        runs = [
            run_sleeve(
                f, symbol, s.interval, first, cursor, live, deps, paused, killed, curves, read
            )
            for s, f in zip(definition.strategies, frozen, strict=True)
            for symbol in s.symbols
        ]
        kept = [(s, r) for s, r in zip(owners, runs, strict=True) if r is not None]
        return [s for s, _ in kept], [r for _, r in kept]

    n = len(owners)
    strategies, sleeves = sleeves_to(killed)
    if not sleeves:
        raise TooFewBarsError("The agent has no closed bar by then: run it to a later time")
    capital = definition.settings.capital
    limits = definition.limits
    gates = (
        None if limits is None else Gates(limits, [r.info.symbol for r in sleeves], nyse_hours()[1])
    )
    weight = _weight(definition, strategies, sleeves, n)
    calc = definition.settings.calc
    account = combine([r.sleeve() for r in sleeves], capital, weight, gates, calc)
    kill = None if limits is None else limits.kill_drawdown_pct
    if killed is None and kill is not None:
        # On final bars only: a kill is for good, and a provisional bar may be revised.
        provisional = [
            int(r.closes[t])
            for r in sleeves
            if r.provisional_from is not None
            and (t := int(np.searchsorted(r.frame.time, r.provisional_from))) < len(r.closes)
        ]
        final = account.times < min(provisional, default=np.iinfo(np.int64).max)
        hit = np.flatnonzero((drawdown(account.equity, capital) <= -kill / 100) & final)
        if len(hit):  # flat from its close: the sleeves again (it fires once)
            killed = int(account.times[hit[0]])
            strategies, sleeves = sleeves_to(killed)
            account = combine([r.sleeve() for r in sleeves], capital, weight, gates, calc)
    held = held_equally(
        [(r.closes[r.start :], hold(r.frame, r.start, r.settings, r.info)[0]) for r in sleeves],
        capital,
        account.times,
        account.idle,
    )
    opened = np.concatenate([r.frame.time[r.start :] for r in sleeves])
    events = _events(sleeves, account, killed, capital)
    until = max(f.data_until for f in frozen)
    return AgentRun(
        cursor,
        sleeves,
        account,
        *_measured(definition, account, held, opened),
        events,
        capital,
        limits,
        killed,
        until,
        read,
        _versions(sleeves),
    )


def _versions(sleeves: list[SleeveRun]) -> dict[str, int]:
    used = {i for r in sleeves for i in r.indicators.used}
    if any(r.frozen.strategy.reads_atr() for r in sleeves):  # the engine's own read
        used.add("atr")
    return {ENGINE: ENGINE_VERSION} | {i: get_spec(i).version for i in sorted(used)}


def _measured(
    definition: AgentDefinition, account: Combined, held: FloatArray, opened: IntArray
) -> tuple[Metrics, FloatArray, Metrics]:
    """The account's metrics, its buy-and-hold (``held``) and that one's; ``opened``: the bars
    traded. The years run from the first of them to the last: as a watchlist's portfolio's."""
    capital, idle = definition.settings.capital, account.idle
    years = float(opened.max() - opened.min()) / YEAR_SECONDS
    per_year = (len(account.times) - 1) / years if years > 0 else float("nan")
    always = np.ones(len(held), dtype=np.bool_)
    return (
        compute(
            account.equity, account.trades, account.in_market, years, per_year, capital, idle=idle
        ),
        held,
        compute(held, [], always, years, per_year, capital, idle=idle),
    )


def _weight(
    definition: AgentDefinition, strategies: list[AgentStrategy], sleeves: list[SleeveRun], n: int
) -> Weight:
    """Each sleeve's weight at an entry, of ``n`` sleeves (those without a bar yet included)."""
    if definition.weighting == "fixed":
        shares = [(s.weight or 0) / 100 / len(s.symbols) for s in strategies]
        return lambda i, _k: shares[i]
    if definition.weighting == "risk_parity":
        vols = [r.volatility() for r in sleeves]
        target = definition.target_volatility_pct / 100

        def parity(i: int, k: int) -> float | None:
            at = sleeves[i].start + k - 1  # the close before the entry
            sigma = float(vols[i][at]) if at >= 0 else float("nan")
            return target / (n * sigma) if sigma > 0 else None

        return parity
    if definition.weighting in ("erc", "hrp", "capped"):
        days = [r.frame.time // SECONDS_PER_DAY for r in sleeves]
        last = [last_per(d) for d in days]  # a day's close: its last bar's
        return by_covariance(
            definition.weighting,
            [r.info.symbol for r in sleeves],
            [(d[j], r.frame.adj_close[j]) for r, d, j in zip(sleeves, days, last, strict=True)],
            [d[r.start :] for r, d in zip(sleeves, days, strict=True)],
            len(sleeves) / n,
            weekly=len({calendar_for(r.info) for r in sleeves}) > 1,
        )
    return lambda _i, _k: 1 / n


def _events(
    sleeves: list[SleeveRun], account: Combined, killed: int | None, capital: float
) -> list[JournalRow]:
    """Each sleeve's orders, fills and blocks, and the account's stops and kill, as journal rows
    in the order they became known (at one close: the sleeves' rows first)."""
    keyed = [kr for i, r in enumerate(sleeves) for kr in _sleeve_events(i, r, account)]
    after = len(sleeves)
    for g, change in account.stops:
        stop = JournalRow(
            kind="block",
            known_at=int(account.times[g]),
            action="stop",
            reason="daily_loss",
            detail={"change_pct": 100 * change},
        )
        keyed.append(((int(account.times[g]), after, 0, 0, 0), stop))
    if killed is not None:
        g = min(int(np.searchsorted(account.times, killed)), len(account.times) - 1)
        down = float(drawdown(account.equity, capital)[g])
        kill = JournalRow(kind="kill", known_at=killed, detail={"drawdown_pct": 100 * down})
        keyed.append(((killed, after, 1, 0, 0), kill))
    return [row for _, row in sorted(keyed, key=lambda kr: kr[0])]


def _sleeve_events(
    i: int, r: SleeveRun, account: Combined
) -> list[tuple[tuple[int, int, int, int, int], JournalRow]]:
    """Sleeve ``i``'s rows, each with its place: when known, then the sleeve, its bar, a bar's
    blocks, then its fills, then its close's order."""
    scale = account.scale[i]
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
    for j, gate in enumerate(x for x in account.gates if x.sleeve == i):
        t = r.start + gate.bar
        block = row(
            t,
            kind="block",
            action="trimmed" if gate.given > 0 else "blocked",
            reason=gate.reason,
            detail={"asked": gate.asked, "given": gate.given},
        )
        out.append(((int(r.closes[t]), i, t, 0, j - len(account.gates)), block))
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
