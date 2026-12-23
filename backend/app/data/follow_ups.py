"""The follow-ups (NT4, ADR 0167): a paper shadow trade per firing, played on the bars after it,
its check-ins and exit sent through NT1's outbox, and each watcher's record.

The alerts' thread drives it (``app.data.alerts``): :meth:`FollowUpService.fired` takes a check's
firings, :meth:`FollowUpService.exits` a watcher's exit condition on its bars, and
:meth:`FollowUpService.step` runs inside the check's budget (NT2's five seconds): the waiting trades
take their entry, every trade is played again from its entry on the closed bars
(``app.analysis.follow_up.play``: a pure function of the frozen entry, levels and costs, so a
restart or a missed check replays to the same result), and the check-ins and exits that fell due
are queued. One trade's failure is its note and never stops the others.

**Bars.** Each trade reads the series it fired on (its interval and extended hours) unadjusted:
split-adjusted, with dividends added as a payout (``follow_up.payouts``); a split after the entry
is the ratio of its bar's open now to the open stored then. A price alert's trade reads 1m bars.
A research watcher's reads the research universe's cached daily bars, as the watcher did.

**Costs.** Frozen at the entry: Settings > Backtests' commission (a coin's own) and slippage, and a
half spread a side: the measured one at the entry's bar where a spread table exists (intraday bars
of a sampled symbol, in the regular hours), else Settings' assumption for its market (US, TASE,
coins). Paper only: nothing here reaches an account or an order.
"""

from __future__ import annotations

import logging
import math
import threading
import time
import uuid
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus

import numpy as np
import numpy.typing as npt

from app.analysis import follow_up as fu
from app.analysis import setup_history as sh
from app.backtest.market import last_closed, open_times, session_hours
from app.backtest.measured import TableSpread
from app.backtest.signals import bar_days
from app.data.alerts import Alert, Fired, IndicatorRule, ResearchFeed, WatcherRule, plan_of
from app.data.bar_service import DIVIDEND_TYPES, BarService
from app.data.live import Live, live_priced
from app.data.spread_profile import SpreadProfiles
from app.data.trading_calendar import calendar_for
from app.display import fmt
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame, IntArray, Interval, date_to_ts
from app.models.follow_ups import (
    Bounds,
    CheckIn,
    FollowUpPlan,
    FollowUpRecord,
    FollowUpSettings,
    ResearchComparison,
    ResearchLink,
    ShadowTrade,
)
from app.models.settings import AppSettings
from app.models.symbols import SymbolInfo
from app.notify.service import clock_text
from app.storage.follow_ups import FollowUps

logger = logging.getLogger(__name__)

ATR_LENGTH = 14
READ_LIMIT = 200_000  # bars from the oldest entry (a 1m trade over months)
SESSION_S = 23_400  # a US session, for how far back the ATR's bars go
PRUNE_S = 3600.0
RANDOM_CAP = 5000  # the random bar's entries a record (strided over the trades' span)
#: Bars a period spans, for the ATR's look-back before the firing bar.
_PERIOD_S = {Interval.D1: SESSION_S, Interval.W1: 5 * SESSION_S, Interval.M1: 22 * SESSION_S}
_SIGNS = {"USD": "$", "ILS": "₪"}

Line = tuple[str, float, str, str]  # the outbox's key, when, text, symbol
Flags = Mapping[str, npt.NDArray[np.bool_]]  # an exit condition by side, on its bars


class FollowUpNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "follow_up_not_found"


@dataclass(frozen=True, slots=True)
class _Read:
    frame: BarFrame  # every bar read, the forming one too
    closed: int  # the last closed bar's index (-1: none)
    info: SymbolInfo


class FollowUpService:
    """The shadow trades (module docstring); thread-safe."""

    def __init__(
        self,
        store: FollowUps,
        bars: BarService,
        *,
        live: Live | None = None,
        settings: Callable[[], AppSettings] = AppSettings,
        spreads: SpreadProfiles | None = None,
        research: ResearchFeed | None = None,
        send: Callable[[Sequence[Line]], None] = lambda _: None,
        kept: Callable[[Sequence[Line]], None] = lambda _: None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._store, self._bars, self._live_feed = store, bars, live
        self._settings, self._spreads, self._research = settings, spreads, research
        self._send, self._kept, self._clock = send, kept, clock
        self._lock = threading.Lock()
        self._live = {t.id: t for t in store.all(live=True)}  # waiting and open trades
        self._flags: dict[tuple[str, str], tuple[npt.NDArray[np.int64], Flags]] = {}
        # each alert's random bar by its closed trades and the hour (a session not yet ended joins)
        self._randoms: dict[str, tuple[tuple[object, ...], npt.NDArray[np.float64]]] = {}
        self._cursor = 0  # where a step out of budget goes on
        self._pruned_at = 0.0

    # ------------------------------------------------------------------ the API's side

    def trades(self) -> list[ShadowTrade]:
        """Every trade, newest first."""
        return self._store.all()[::-1]

    def records(self, links: Mapping[str, ResearchLink] | None = None) -> list[FollowUpRecord]:
        """Each alert's record (``follow_up.record``), its random bar on the bars of its trades'
        span through its newest trade's plan and costs (no exit condition: a random bar has no
        rule to turn false), and against the study in ``links`` (alert id: NT5's Watch this)."""
        s = self._settings()
        f, calc = s.notifications.follow_up, s.calculations
        by_alert: dict[str, list[ShadowTrade]] = {}
        for t in self._store.all():
            by_alert.setdefault(t.alert_id, []).append(t)
        out: list[FollowUpRecord] = []
        for alert_id, trades in by_alert.items():
            done = [t for t in trades if t.state == "closed" and t.net is not None]
            both = [t.stop_x is not None and t.target_x is not None for t in done]
            hits = [
                (1.0 if t.code == "target" else 0.0 if t.code == "stop" else math.nan)
                if b
                else math.nan
                for t, b in zip(done, both, strict=True)
            ]
            holds = np.array([t.hold for t in done if t.hold is not None])
            random = np.empty(0)
            if len(done) >= f.minimum:
                key = (int(self._clock() // 3600), *(t.id for t in done))
                kept = self._randoms.get(alert_id)
                random = kept[1] if kept and kept[0] == key else self._random(done)
                self._randoms[alert_id] = (key, random)
            r = fu.record(
                np.array([t.net for t in done], dtype=np.float64),
                np.array([math.nan if t.r_net is None else t.r_net for t in done]),
                np.array(hits),
                holds,
                random,
                f.minimum,
                calc.draws,
                calc.seed,
            )
            last = trades[-1]
            out.append(
                FollowUpRecord(
                    alert_id=alert_id,
                    title=last.title,
                    kind=last.kind,
                    n=r.n,
                    live=sum(t.state != "closed" for t in trades),
                    fired_while_open=sum(t.fired_while_open for t in trades),
                    too_few=r.too_few,
                    minimum=f.minimum,
                    mean_net=r.mean_net,
                    mean_ci=_bounds(r.mean_ci),
                    win_rate=r.win_rate,
                    win_ci=_bounds(r.win_ci),
                    mean_r=r.mean_r,
                    r_ci=_bounds(r.r_ci),
                    hit_rate=r.hit_rate,
                    hit_ci=_bounds(r.hit_ci),
                    hold=r.hold,
                    random=r.random,
                    random_n=r.random_n,
                )
            )
            link = (links or {}).get(alert_id)
            if link is not None:
                out[-1].research = against(out[-1], link)
        return out

    def _random(self, done: list[ShadowTrade]) -> npt.NDArray[np.float64]:
        """DT1's random bar over each symbol's span of ``done`` (module docstring of
        ``follow_up``), at most ``RANDOM_CAP`` entries in all."""
        groups = _by_series(done)
        now = self._clock()
        out: list[npt.NDArray[np.float64]] = []
        for group in groups.values():
            try:
                read = self._read(group, now)
            except (ChartLabError, ValueError):
                continue
            frame = read.frame.take(slice(0, read.closed + 1))
            times = frame.time
            first = int(np.searchsorted(times, min(t.entry_time or 0 for t in group)))
            last = int(np.searchsorted(times, max(t.exit_time or 0 for t in group)))
            if last <= first:
                continue
            step = max(1, (last - first) * len(groups) // RANDOM_CAP + 1)
            entries = np.arange(max(first, 1), last, step, dtype=np.int64)
            t = group[-1]
            plan = t.plan
            atr = get_spec("atr").run(frame, {"length": ATR_LENGTH})["atr"]
            days = bar_days(frame, t.interval)
            hours = session_hours(read.info) if plan.by_days else None
            sessions = _session_days(hours) if plan.by_days else None
            ups: list[float] = []
            downs: list[float] = []
            ends: list[int] = []
            for e in entries:
                up, down = fu.levels(
                    float(frame.open[e]), t.side, plan.stop, plan.target, float(atr[e - 1])
                )
                end, last_day = fu.horizon_end(days, int(e), plan.horizon, plan.by_days, sessions)
                if last_day is not None and not _ended(int(days[-1]), last_day, hours, now):
                    end = len(frame)  # its last session is ahead: random_bar leaves it out
                ups.append(up)
                downs.append(down)
                ends.append(end)
            out.append(
                fu.random_bar(
                    frame,
                    entries,
                    np.array(ends, dtype=np.int64),
                    np.array(ups),
                    np.array(downs),
                    t.side,
                    _costs(t, len(frame)),
                )
            )
        return np.concatenate(out) if out else np.empty(0)

    def has_live(self) -> bool:
        with self._lock:
            return bool(self._live)

    def trade(self, trade_id: str) -> ShadowTrade:
        with self._lock:
            trade = self._live.get(trade_id) or self._store.get(trade_id)
        if trade is None:
            raise FollowUpNotFoundError(f"No follow-up {trade_id!r}")
        return trade

    def link(self, trade_id: str, decision_id: str) -> ShadowTrade:
        """'I took it' (DT13): the decision opened from this trade's firing."""
        with self._lock:
            trade = self._live.get(trade_id) or self._store.get(trade_id)
            if trade is None:
                raise FollowUpNotFoundError(f"No follow-up {trade_id!r}")
            trade = trade.model_copy(update={"decision_id": decision_id})
            if trade.id in self._live:
                self._live[trade.id] = trade
            self._store.put([trade])
        return trade

    def delete_alert(self, alert_id: str) -> None:
        """A deleted alert's trades go with it (the answers before NT4)."""
        with self._lock:
            self._live = {k: t for k, t in self._live.items() if t.alert_id != alert_id}
            self._flags = {k: v for k, v in self._flags.items() if k[0] != alert_id}
            self._randoms.pop(alert_id, None)
            self._store.delete_alert(alert_id)

    def close(self) -> None:
        self._store.close()

    # ------------------------------------------------------------------ the alerts' side

    def fired(
        self,
        rang: Sequence[tuple[Fired, Alert]],
        sides: Mapping[tuple[str, str], tuple[str, ...]] | None = None,
    ) -> None:
        """A shadow trade for each firing with a plan (``sides``: a both-sides strategy watcher's
        sides that fired, by alert and symbol); a firing while the same trade is live counts on
        it instead."""
        n = self._settings().notifications
        made: list[ShadowTrade] = []
        with self._lock:
            for fired, alert in rang:
                plan = plan_of(alert, n.follow_up)
                if plan is None:
                    continue
                rule = alert.rule
                strategy = rule.strategy if isinstance(rule, WatcherRule) else None
                if strategy is not None and strategy.side == "both":
                    picked = (sides or {}).get((alert.id, fired.symbol), ("long",))
                elif strategy is not None:
                    picked = (strategy.side,)
                else:
                    picked = (plan.side,)
                for side in picked:
                    try:
                        trade = self._new(fired, alert, plan, side, n.follow_up)
                    except Exception as e:  # one firing's trade never stops the others
                        logger.warning("No follow-up for firing %s: %s", fired.seq, e)
                        continue
                    same = next(
                        (
                            t
                            for t in self._live.values()
                            if (t.alert_id, t.symbol, t.side) == (alert.id, trade.symbol, side)
                        ),
                        None,
                    )
                    if same is not None:
                        trade = same.model_copy(
                            update={"fired_while_open": same.fired_while_open + 1}
                        )
                    self._live[trade.id] = trade
                    made.append(trade)
            self._store.put(made)

    def exits(
        self,
        alert_id: str,
        symbol: str,
        times: npt.NDArray[np.int64],
        flags: Flags,
        known: int = 0,
    ) -> None:
        """A watcher's exit condition on its closed bars (all it read, by side): the next step
        exits its trades at the open after the first true bar from their entry on. It is not known
        before bar ``known`` (a state machine's, LK14): what an earlier check gave stays there."""
        key = (alert_id, symbol)
        with self._lock:
            if known and key in self._flags:
                at, old = self._flags[key]
                flags = {s: f.copy() for s, f in flags.items()}
                for s in flags.keys() & old.keys():
                    flags[s][:known] = np.isin(times[:known], at[old[s]])
            self._flags[key] = (times, flags)

    def step(
        self,
        now: float,
        deadline: float,
        bars: bool,
        muted: Collection[tuple[str, str]] = (),
    ) -> bool:
        """The waiting trades' entries, the trades played on their bars (``bars``: the watchers'
        turn) and the check-ins and exits due; within ``deadline`` (monotonic), False when it ran
        out (the next turn goes on). A ``muted`` (alert, symbol) row's lines are marked said but
        not sent (NT6's Mute silences the row's Telegram, NT8); ``kept`` gets every line (UT4's
        notification centre is not muted)."""
        s = self._settings()
        with self._lock:
            held = list(self._live.values())
        done = True
        played: dict[str, ShadowTrade] = {}
        if bars and held:
            done = self._play_all(held, now, deadline, s, played)
        lines: list[Line] = []
        every: list[Line] = []
        for old in held:
            new = played.get(old.id, old)
            if new.state == "waiting" and new.kind == "price" and new.entry is None:
                new = self._tick_entry(new)
            new, said = self._said(old, new, now, s)
            every += said
            if (new.alert_id, new.symbol) not in muted:
                lines += said
            if new != old:
                played[old.id] = new
        self._commit(list(played.values()))
        if lines:
            try:
                self._send(lines)
            except Exception:
                logger.exception("Handing the follow-ups' lines to the notifications failed")
        if every:
            self._kept(every)  # never raises (inbox_feed.keep)
        self._prune(now, s.notifications.follow_up)
        return done

    # ------------------------------------------------------------------ a trade

    def _info(self, symbol: str, research: bool) -> SymbolInfo:
        info = self._research.info(symbol) if research and self._research else None
        return info or self._bars.resolve(symbol)

    def _name(self, symbol: str) -> str:
        """Its short name (SPX for ^GSPC), its ticker outside the universe (FL1, ADR 0245)."""
        try:
            return self._bars.resolve(symbol).display
        except ChartLabError:
            return symbol

    def _new(
        self, fired: Fired, alert: Alert, plan: FollowUpPlan, side: str, f: FollowUpSettings
    ) -> ShadowTrade:
        rule = alert.rule
        research = isinstance(rule, WatcherRule) and rule.scope.research
        info = self._info(fired.symbol, research)
        if isinstance(rule, WatcherRule | IndicatorRule):
            kind = "watcher" if isinstance(rule, WatcherRule) else "indicator"
            interval = rule.interval
            bar = fired.bar
            fired_bar = date_to_ts(date.fromisoformat(bar)) if isinstance(bar, str) else bar
            if fired_bar is None:
                raise ValueError("a closed bar's firing without its bar")
        else:
            kind, interval, fired_bar = "price", Interval.MIN1, None
        hours = session_hours(info)
        opens, closes = (None, None) if hours is None else hours[1:]
        return ShadowTrade(
            id=uuid.uuid4().hex,
            alert_id=alert.id,
            title=alert.title,
            symbol=info.symbol,
            kind=kind,
            interval=interval,
            extended=isinstance(rule, WatcherRule) and rule.extended,
            research=research,
            plan=plan,
            side="short" if side == "short" else "long",
            benchmark=self._benchmark(info, plan, f),
            fired_at=fired.time,
            fired_bar=fired_bar,
            fired_price=fired.price,
            seq=fired.seq,
            check_ins=[
                CheckIn(delay=d, due=fu.due(fired.time, d, opens, closes)) for d in f.check_ins
            ],
        )

    def _benchmark(self, info: SymbolInfo, plan: FollowUpPlan, f: FollowUpSettings) -> str:
        if plan.benchmark:
            return plan.benchmark
        market = market_of(info)
        mine = {"us": f.benchmark_us, "tase": f.benchmark_tase, "coin": f.benchmark_coin}[market]
        return f.benchmark_us if mine == info.symbol and market == "coin" else mine

    def _tick_entry(self, t: ShadowTrade) -> ShadowTrade:
        """A price alert's entry: the first live trade after it fired (Q7 of the answers)."""
        if self._live_feed is None:
            return t
        try:
            info = self._bars.resolve(t.symbol)
        except ChartLabError:
            return t
        if not live_priced(info):
            return t
        ticks = self._live_feed.since(0, [info.symbol])[1]
        # The bars read are regular hours: a trade outside them is no entry (the next bar's is).
        if not ticks or ticks[0].time <= t.fired_at or not (ticks[0].regular or info.always_open):
            return t
        return t.model_copy(update={"entry": ticks[0].price, "entry_at": ticks[0].time})

    # ------------------------------------------------------------------ playing

    def _play_all(
        self,
        held: list[ShadowTrade],
        now: float,
        deadline: float,
        s: AppSettings,
        played: dict[str, ShadowTrade],
    ) -> bool:
        groups = _by_series(held)
        keys = list(groups)
        start = self._cursor % len(keys) if keys else 0
        cache: dict[tuple[str, Interval], BarFrame | None] = {}
        spread = None if self._spreads is None else TableSpread(self._spreads, "quoted")
        for n, key in enumerate(keys[start:] + keys[:start]):
            if time.monotonic() > deadline:
                self._cursor = start + n
                return False
            group = groups[key]
            try:
                read = self._read(group, now)
            except (ChartLabError, ValueError) as e:  # no bars for now: the next turn tries
                for t in group:
                    played[t.id] = t.model_copy(update={"note": f"No bars now: {e}"})
                continue
            for t in group:
                try:
                    played[t.id] = self._play(t, read, now, s, spread, cache)
                except Exception as e:  # one trade's fault is its note
                    logger.exception("Follow-up %s not played", t.id)
                    played[t.id] = t.model_copy(update={"note": f"Not played: {e}"})
        self._cursor = 0
        return True

    def _read(self, group: list[ShadowTrade], now: float) -> _Read:
        t0 = group[0]
        info = self._info(t0.symbol, t0.research)
        oldest = min(
            (t.entry_time if t.entry_time is not None else (t.fired_bar or int(t.fired_at)))
            for t in group
        )
        if t0.research:
            frame = (self._research.daily(info, READ_LIMIT) if self._research else None) or (
                BarFrame.empty()
            )
        else:
            span = t0.interval.seconds if t0.interval.is_intraday else _PERIOD_S.get(t0.interval, 1)
            back = 5 + 2 * math.ceil((ATR_LENGTH + 1) * span / SESSION_S)
            first = datetime.fromtimestamp(oldest, UTC).date() - timedelta(days=back)
            frame = self._bars.get_bars(
                info.symbol,
                t0.interval,
                adjusted=False,
                extended=t0.extended,
                start=first,
                limit=READ_LIMIT,
                positive=False,
            ).frame
        closed = last_closed(frame.time, t0.interval, info, datetime.fromtimestamp(now, UTC))
        return _Read(frame, closed, info)

    def _play(
        self,
        t: ShadowTrade,
        read: _Read,
        now: float,
        s: AppSettings,
        spread: TableSpread | None,
        cache: dict[tuple[str, Interval], BarFrame | None],
    ) -> ShadowTrade:
        frame, info = read.frame, read.info
        times = frame.time
        if t.state == "waiting":
            t = self._enter(t, read, s, spread)
            if t.state == "waiting":
                return t
        assert t.entry_time is not None  # noqa: S101 - entered
        assert t.entry is not None  # noqa: S101
        assert t.entry_open is not None  # noqa: S101
        e = int(np.searchsorted(times, t.entry_time))
        if e >= len(times) or int(times[e]) != t.entry_time:
            return t.model_copy(update={"note": "The entry's bar is no longer in the bars"})
        split = float(frame.open[e]) / t.entry_open
        entry = t.entry * split
        if e > read.closed:  # the entry's bar is still forming: marked at its last price
            return t.model_copy(
                update={"split": split, "exit_price": float(frame.close[-1]), "note": None}
            )
        closed = frame.take(slice(0, read.closed + 1))
        hours = session_hours(info) if t.plan.by_days else None
        days_closed = bar_days(closed, t.interval)
        end, last_day = fu.horizon_end(
            days_closed,
            e,
            t.plan.horizon,
            t.plan.by_days,
            None if not t.plan.by_days else _session_days(hours),
        )
        complete = (
            end < len(closed)
            if last_day is None
            else _ended(int(days_closed[-1]), last_day, hours, now)
        )
        signal = self._signal(t, closed.time, e)
        view = closed
        if signal is not None and signal < end:  # out at the next open, once that bar exists
            if signal + 1 < len(frame):
                view = frame.take(slice(0, signal + 2))
            else:
                signal = None
        up = math.inf if t.target_x is None else t.target_x
        down = -math.inf if t.stop_x is None else t.stop_x
        costs = _costs(t, len(view))
        side = t.side
        r = fu.play(view, e, entry, up, down, end, complete, side, costs, signal)
        days = bar_days(view, t.interval)
        dividend = 0.0
        if info.type in DIVIDEND_TYPES:
            daily = closed if t.research else self._daily(info, cache)
            if daily is not None and len(daily) > 1:
                pays, amounts = fu.payouts(daily)
                dividend = fu.payout(pays, amounts, int(days[e]), int(days[r.exit_bar]))
        r = fu.with_payout(r, dividend / entry, side, down)
        hold = _net(t, entry, r.exit_price, 1) + dividend / entry
        last = min(r.exit_bar, len(closed) - 1)
        bench = self._bench(t, info, int(closed.time[e]), int(closed.time[last]), cache)
        update: dict[str, object] = {
            "split": split,
            "code": r.code,
            "both": r.both,
            "exit_time": int(view.time[r.exit_bar]),
            "exit_price": r.exit_price,
            "last_time": int(closed.time[-1]),
            "gross": r.gross,
            "net": r.net,
            "r_gross": r.r_gross,
            "r_net": r.r_net,
            "best": r.best,
            "worst": r.worst,
            "dividend": dividend,
            "bench_return": bench,
            "hold": hold,
            "signal_time": None if signal is None else int(closed.time[signal]),
            "note": None,
            "state": "open" if r.code == "open" else "closed",
            "closed_at": None if r.code == "open" else now,
        }
        return t.model_copy(update=update)

    def _enter(
        self, t: ShadowTrade, read: _Read, s: AppSettings, spread: TableSpread | None
    ) -> ShadowTrade:
        """The entry (module docstring of ``app.analysis.follow_up``) and what it freezes."""
        frame, info = read.frame, read.info
        times = frame.time
        if t.kind == "price":
            e = -1
            if t.entry is not None and t.entry_at is not None:  # a live trade
                e = int(np.searchsorted(times, t.entry_at, side="right")) - 1
                if e < 0 or t.entry_at >= int(times[e]) + 60:  # its minute is not in the bars
                    if len(times) == 0 or times[-1] <= t.entry_at:
                        return t  # not yet
                    e = -1  # and never will be: the next bar's open, as without a trade
            if e >= 0:
                assert t.entry is not None  # noqa: S101 - above
                assert t.entry_at is not None  # noqa: S101 - above
                entry, at = t.entry, t.entry_at
            else:
                got = fu.entry_of(times, t.fired_at)
                if got is None:
                    return t
                e, entry, at = got, float(frame.open[got]), float(times[got])
            f = e - 1
        else:
            assert t.fired_bar is not None  # noqa: S101 - a closed bar's firing
            got = fu.entry_of(times, t.fired_bar)
            if got is None:
                return t
            e, entry = got, float(frame.open[got])
            at = float(open_times(times[e : e + 1], t.interval, info)[0])
            f = int(np.searchsorted(times, t.fired_bar))
        atr = math.nan
        if f >= 0 and (t.plan.stop or t.plan.target):
            series = get_spec("atr").run(frame.take(slice(0, f + 1)), {"length": ATR_LENGTH})
            atr = float(series["atr"][f])
        up, down = fu.levels(entry, t.side, t.plan.stop, t.plan.target, atr)
        s_ = 1 if t.side == "long" else -1
        f_set = s.notifications.follow_up
        market = market_of(info)
        assumed = assumed_spread_pct(market, f_set)
        measured = None
        if spread is not None and t.interval.is_intraday:
            halves = spread.halves(info, times)
            if halves is not None and halves[0][e] > 0:  # 0 outside the regular hours: not sampled
                measured = float(halves[0][e])
        b = s.backtests
        cost = b.crypto_cost_pct if market == "coin" else b.cost_pct
        return t.model_copy(
            update={
                "state": "open",
                "entry_time": int(times[e]),
                "entry_at": at,
                "entry": entry,
                "entry_open": float(frame.open[e]),
                "target_x": up if math.isfinite(up) else None,
                "stop_x": down if math.isfinite(down) else None,
                "target_price": entry * math.exp(s_ * up) if math.isfinite(up) else None,
                "stop_price": entry * math.exp(s_ * down) if math.isfinite(down) else None,
                "commission": cost / 100,
                "slippage": b.slippage_bps / 10_000,
                "spread": "assumed" if measured is None else "measured",
                "spread_pct": assumed if measured is None else measured * 100,
            }
        )

    def _signal(self, t: ShadowTrade, times: npt.NDArray[np.int64], e: int) -> int | None:
        """The first bar from the entry on whose close met the exit condition (its index)."""
        if t.signal_time is not None:
            i = int(np.searchsorted(times, t.signal_time))
            return i if i < len(times) and int(times[i]) == t.signal_time else None
        with self._lock:
            got = self._flags.get((t.alert_id, t.symbol))
        if got is None:
            return None
        at, flags = got
        mine = flags.get(t.side)
        if mine is None:
            return None
        hit = at[mine & (at >= times[e])]
        if len(hit) == 0:
            return None
        first = int(hit[0])
        i = int(np.searchsorted(times, first))
        return i if i < len(times) and int(times[i]) == first else None

    def _daily(
        self, info: SymbolInfo, cache: dict[tuple[str, Interval], BarFrame | None]
    ) -> BarFrame | None:
        key = (info.symbol, Interval.D1)
        if key not in cache:
            try:
                cache[key] = self._bars.daily(info).frame
            except ChartLabError:
                cache[key] = None
        return cache[key]

    def _bench(
        self,
        t: ShadowTrade,
        info: SymbolInfo,
        start: int,
        end: int,
        cache: dict[tuple[str, Interval], BarFrame | None],
    ) -> float | None:
        """The benchmark's return over the trade's bars: its bar's open at the entry's time to
        its close at the last bar's (dividend-adjusted)."""
        interval = t.interval
        key = (t.benchmark, interval)
        held = cache.get(key)
        # Read again when this trade entered before the bars held start.
        if key not in cache or (held is not None and len(held) and int(held.time[0]) > start):
            try:
                cache[key] = self._bars.get_bars(
                    t.benchmark,
                    interval,
                    start=datetime.fromtimestamp(start, UTC).date() - timedelta(days=1),
                    limit=READ_LIMIT,
                    positive=False,
                ).frame
            except (ChartLabError, ValueError):
                cache[key] = None
        frame = cache[key]
        if frame is None or len(frame) == 0:
            return None
        i = int(np.searchsorted(frame.time, start))
        j = int(np.searchsorted(frame.time, end, side="right")) - 1
        if i >= len(frame) or j < i or int(frame.time[0]) > start:  # none at the entry
            return None
        return float(frame.close[j] / frame.open[i] - 1)

    # ------------------------------------------------------------------ what is said

    def _said(
        self, old: ShadowTrade, t: ShadowTrade, now: float, s: AppSettings
    ) -> tuple[ShadowTrade, list[Line]]:
        """The exit line once a trade closes; else the newest check-in due (one line for those
        due together: a gap's check-ins say the same); a research trade only its exit."""
        if t.state == "closed":
            if old.state == "closed":
                return t, []
            return t, [(f"follow:{t.id}:exit", now, self._text(t, now, s, None), t.symbol)]
        if t.state != "open":
            return t, []  # check-ins wait for the entry
        due = [c for c in t.check_ins if not c.sent and c.due is not None and c.due <= now]
        if not due:
            return t, []
        sent = [c.model_copy(update={"sent": True}) if c in due else c for c in t.check_ins]
        t = t.model_copy(update={"check_ins": sent})
        if t.research:
            return t, []
        price = self._now_price(t)
        delay = due[-1].delay
        text = self._text(t, now, s, price)
        return t, [(f"follow:{t.id}:{delay}", now, text, t.symbol)]

    def _now_price(self, t: ShadowTrade) -> float:
        """The live price when one came after the entry, else the last close read."""
        last = t.exit_price if t.exit_price is not None else (t.entry or 0.0) * t.split
        if self._live_feed is None:
            return last
        try:
            info = self._bars.resolve(t.symbol)
        except ChartLabError:
            return last
        ticks = self._live_feed.since(0, [info.symbol])[1] if live_priced(info) else []
        fresh = ticks and ticks[0].regular and ticks[0].time > (t.entry_at or 0.0)
        return ticks[0].price if fresh else last

    def _text(self, t: ShadowTrade, now: float, s: AppSettings, price: float | None) -> str:
        """A check-in (``price``: now) or the exit, in words; never buy or sell (NT1)."""
        try:
            info = self._info(t.symbol, t.research)
            decimals, currency = info.decimals, info.currency
        except ChartLabError:
            decimals, currency = None, "USD"
        sign = _SIGNS.get(currency, f"{currency} ")
        entry = (t.entry or 0.0) * t.split
        head = (
            f"{self._name(t.symbol)}, {t.title}, fired {clock_text(t.fired_at, s.dates, now)}: "
            f"entry {fmt(entry, 'price', decimals=decimals)}"
        )
        gross, net = t.gross or 0.0, t.net or 0.0
        if price is not None:
            sign_ = 1 if t.side == "long" else -1
            gross = sign_ * (price - entry) / entry if entry else 0.0
            net = (_net(t, entry, price, sign_) if entry else 0.0) + t.dividend / (entry or 1)
            parts = [f"now {fmt(price, 'price', decimals=decimals)}"]
        else:
            how = {
                "target": "at the target",
                "stop": "at the stop" + (" (its bar touched both)" if t.both else ""),
                "neither": "at the horizon's close",
                "exit": "on the exit condition, at the next open",
            }.get(t.code or "", "")
            parts = [f"closed {how} {fmt(t.exit_price, 'price', decimals=decimals)}"]
        moves = (
            f"{fmt(gross, 'fraction', signed=True)} gross, {fmt(net, 'fraction', signed=True)} net"
        )
        if price is None and t.r_net is not None:
            moves += f", {fmt(t.r_net, 'number', signed=True)} R"
        if s.notifications.money:
            moves += f" ({fmt(net * entry, 'money', signed=True, currency=sign)} a unit)"
        parts[0] = f"{parts[0]}, {moves}"
        if t.bench_return is not None:
            parts.append(
                f"{self._name(t.benchmark)} {fmt(t.bench_return, 'fraction', signed=True)} "
                "over the same time"
            )
        if t.best is not None and t.worst is not None:
            best, worst = (
                fmt(t.best, "fraction", signed=True),
                fmt(t.worst, "fraction", signed=True),
            )
            parts.append(f"best {best}, worst {worst}")
        if price is not None:
            levels = [w for w, x in (("stop", t.stop_x), ("target", t.target_x)) if x is not None]
            if levels:
                parts.append(f"{' and '.join(levels)} not hit")
        return f"{head}; " + "; ".join(parts)

    # ------------------------------------------------------------------ storing

    def _commit(self, trades: list[ShadowTrade]) -> None:
        """Store what a step changed, over what changed meanwhile: a deleted alert's trade stays
        gone and an 'I took it' made meanwhile is kept."""
        if not trades:
            return
        with self._lock:
            kept: list[ShadowTrade] = []
            for played in trades:
                held = self._live.get(played.id)
                if held is None:
                    continue
                t = played.model_copy(  # what the API and the firings changed meanwhile
                    update={
                        "decision_id": held.decision_id,
                        "fired_while_open": held.fired_while_open,
                    }
                )
                kept.append(t)
                if t.state == "closed":
                    del self._live[t.id]
                else:
                    self._live[t.id] = t
            self._store.put(kept)

    def _prune(self, now: float, f: FollowUpSettings) -> None:
        if f.keep_days == 0 or now - self._pruned_at < PRUNE_S:
            return
        self._pruned_at = now
        self._store.prune(now - f.keep_days * SECONDS_PER_DAY)


def market_of(info: SymbolInfo) -> str:
    """The cost market of ``info``: coin, tase or us (Settings' commission and assumed spread)."""
    if info.always_open or info.type == "crypto":
        return "coin"
    return "tase" if calendar_for(info) == "tase" else "us"


def assumed_spread_pct(market: str, f: FollowUpSettings) -> float:
    """Settings' half spread a side for ``market`` where none is measured, %."""
    return {"us": f.spread_us_pct, "tase": f.spread_tase_pct}.get(market, f.spread_coin_pct)


def against(record: FollowUpRecord, link: ResearchLink) -> ResearchComparison:
    """The record against its study (NT5): decayed when the record has its minimum and its
    interval of the mean net does not overlap the study's [low, high]."""
    ci = record.mean_ci
    decayed = not record.too_few and ci is not None and (ci.high < link.low or ci.low > link.high)
    return ResearchComparison(**link.model_dump(), decayed=decayed)


def _bounds(i: fu.Interval | None) -> Bounds | None:
    return None if i is None else Bounds(low=i.low, high=i.high)


def _by_series(
    trades: list[ShadowTrade],
) -> dict[tuple[str, Interval, bool, bool], list[ShadowTrade]]:
    """The trades by the series they are played on."""
    groups: dict[tuple[str, Interval, bool, bool], list[ShadowTrade]] = {}
    for t in trades:
        groups.setdefault((t.symbol, t.interval, t.extended, t.research), []).append(t)
    return groups


def _session_days(hours: tuple[IntArray, IntArray, IntArray] | None) -> IntArray:
    """The session day numbers (a coin's: every UTC day)."""
    return np.arange(0, 40_000, dtype=np.int64) if hours is None else hours[0]


def _ended(
    read: int, day: int, hours: tuple[IntArray, IntArray, IntArray] | None, now: float
) -> bool:
    """A horizon in sessions ending on session ``day`` is over: a later day's bar was read
    (``read``: the last closed bar's day), or that day's bars are in and its session closed."""
    if read != day:
        return read > day
    if hours is None:
        return (day + 1) * SECONDS_PER_DAY <= now
    i = int(np.searchsorted(hours[0], day))
    return i < len(hours[0]) and int(hours[2][i]) <= now


def _costs(t: ShadowTrade, n: int) -> sh.Costs:
    """The trade's frozen costs over ``n`` bars: its half spread at every open and close."""
    half = np.full(n, t.spread_pct / 100)
    return sh.Costs(t.commission, t.slippage, half, half)


def _net(t: ShadowTrade, entry: float, price: float, sign: int) -> float:
    """One unit's net return from ``entry`` to ``price`` at the trade's costs (the engine's)."""
    half = np.array([t.spread_pct / 100])
    one = np.array([entry])
    return float(sh.net_r(one, np.array([price]), one, sign, _costs(t, 1), half, half)[0])
