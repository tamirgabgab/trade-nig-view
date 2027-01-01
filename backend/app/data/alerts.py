"""Alerts (G8, ADR 0082): a price crossing a level, or one rule condition on a chart's indicators at
a bar's close, checked by one background thread while the app runs.

* **Price**: the symbol's latest price: for a US stock or ETF the live feed streams (A3), its last
  regular-session trade only (none yet, or out of hours: the alert waits; a delayed 1m close
  against live trades would cross for nothing); else the close of its newest 1m bar, read at each
  price check (Settings, 15 s by default; the provider refreshes it at most once a minute). The
  alert keeps the side of the level its last price was on (``above``: at or over it); a price on
  the other side is a crossing. Live prices are sampled once a second at most (at each price check
  without new trades). Shortcut: a
  move across the level and back between two samples is missed, as is one while the app is closed
  (a price on the other side at the start fires once); upgrade to the minute bars' highs and lows
  if that matters.
* **Indicator**: one condition of the rule editor (``app.analysis.conditions``) on the alert's
  interval and the chart's series (adjusted, transform, extended hours), on closed bars only
  (``last_closed``): the alert keeps the time of the last closed bar it checked, so each bar is
  checked once, and the bars that closed while the app was closed are checked at the start (they
  fire once, with their count).
* A new or resumed alert first takes its state (the side, the last bar) without firing: history
  never fires.
* ``once``: the alert pauses after it fires. ``every``: a price alert fires on each crossing (at
  most one a minute), an indicator alert on each closed bar the condition holds on. ``rearm``
  (a price alert, DT7): it fires on a crossing, then waits until the price is back across the
  level by ``rearm_pct`` % before a crossing fires again (a price hovering on it rings once).

**The plan and the clock** (DT7, ADR 0127):

* **Time**: a time of day on the exchange's clock, on its trading days (a coin's: every UTC day).
  On an early close, ``before_close`` keeps the distance to the regular close of a time after the
  early close (15:55 rings at 12:55); without it such a time rings at the close.
* **Opening bell**: ``after_min`` minutes after a NYSE session's open (US stocks and ETFs).
  A time or a bell missed while the app was closed rings when it starts, ``late``, with its own
  time (``due``), on the same day only; one whose time had passed when it was armed is silent
  that day (history never fires).
* **% move**: the price ``pct`` % up, down or either way from the last daily close before today
  (unadjusted), at most once a day.
* **ORB**: DT6's trigger (``app.analysis.orb_scan``) on the symbol's closed 5m bars of the day
  (undated: the session not closed yet, today's or the next); a trigger that closed before the
  alert was armed does not fire it.
* **Correlation break** (QB5, ADR 0149): a watchlist's stocks against the relationships lab's
  stored run (``app.api.relations_run``): a stock fires when it newly breaks (its correlation with
  its sector ETF below its own conformal range, past BH over the watchlist's stocks), once per
  run; it fires again only after a run finds it back inside. The first run it sees arms it.
  Its ``symbol`` is ``*``: the alert is the watchlist's, each firing names its stock.
* **A date** (``date``, the exchange's): the alert is watched on that day only. After it the
  alert is paused and marked ``expired``, and it is deleted Settings' days later (7).
* **Alert my plan**: a plan's stop, target and flat-by time as three dated alerts in one go,
  refused whole when the three do not fit under ``MAX_ALERTS``.

**A drawing** (LP5, ADR 0154): the price against a drawing's line as the chart draws it
(``app.analysis.drawing_line``: straight in bar index on the alert's interval, in price or in log
price), or a rectangle's zone (``inside`` / ``outside``). The alert reads the drawing at each check:
moving it moves the level and arms the alert afresh (a move is not a crossing; the line's slope
carrying it through a still price is). The live price as a price alert's, against the line at the
bar of now (``bar_of``); or ``close``: each closed bar's close against the line at that bar. A
deleted drawing pauses the alert with ``GONE``, and its return (Undo) resumes it (``follow``, called
when the drawings are saved). Past the end of a trend line, a channel's edge or a rectangle the
alert is paused and ``expired``; before its first anchor it waits.

The alerts, their state and the last firings Settings keeps (200 by default) are one document in
``app.db``. Every field added since G8 has a default, so a document written before reads as it was.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
import uuid
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from contextlib import ExitStack, suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock_time
from http import HTTPStatus
from pathlib import Path
from typing import Literal, Protocol, Self, cast, get_args
from zoneinfo import ZoneInfo

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.analysis import board as board_view
from app.analysis import drawing_line, machine_watch, orb_scan, session_clock
from app.analysis.conditions import Condition, evaluate
from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import BARS_SINCE, MAX_WINDOW, Compiled, Values
from app.analysis.machine import Machine, compiled
from app.analysis.pre_trade import REGULAR_CLOSE, session_window, trading_day
from app.analysis.screen import FIELDS, expressions
from app.analysis.session_clock import parse_time
from app.analysis.transforms import Transform
from app.analysis.watch import (
    FALSE,
    MAX_TAIL,
    TRUE,
    UNBOUNDED,
    UNDECIDED,
    RuleInputs,
    WatchState,
    WatchTrigger,
    bars_short,
    describe,
    holding,
    rule_inputs,
    rule_params,
    step,
    tail_bars,
    verdicts,
    yearly,
)
from app.backtest.market import close_times, last_closed
from app.backtest.python_loader import (
    MODULE,
    PythonModule,
    PythonStrategies,
    PythonStrategyError,
    StrategyLookaheadError,
    prefix_cuts,
    python_signals,
    signals_once,
)
from app.backtest.signals import IndicatorSource, Signals, rule_outputs
from app.backtest.strategy import StrategyIndicator, check_operand
from app.data.adjust import dividend_adjust
from app.data.bar_service import EXTENDED_INTERVALS, BarService, BarsResult
from app.data.board import BoardService, WatchRow, key_of, next_close
from app.data.day_move import previous_close
from app.data.live import Live, live_priced
from app.data.trading_calendar import TIMEZONES, calendar_for, nyse_hours, utc_days
from app.display import fmt, plural
from app.errors import ChartLabError, PairNotPositiveError
from app.indicators.catalog import get_spec
from app.indicators.expr import computed
from app.indicators.registry import (
    InvalidParamsError,
    check_higher,
    longer,
    resolve_params,
    resolve_values,
)
from app.models.bars import HIGHER_INTERVALS, BarFrame, Interval, ts_to_iso_dates
from app.models.drawings import Drawing
from app.models.follow_ups import FollowUpPlan, FollowUpSettings, ResearchLink
from app.models.layouts import DocumentName, omit_null
from app.models.machines import MachineStands, StateMachine
from app.models.screens import ScreenFilters, ScreenIndicator
from app.models.settings import HHMM, AlertKind, AlertSettings, CheckSettings, Notifications
from app.models.symbols import SymbolInfo
from app.pulse import Pulse
from app.storage.documents import DocumentStore

logger = logging.getLogger(__name__)

# The timings, the log's size and the days kept are Settings' (DEF8, ``AlertSettings``), read at
# each step; these are system limits.
GAP_S = 1.0  # at most a check a second, however fast trades come
MAX_ALERTS = 100
DOCUMENT = "state"
OPS = ("crosses_above", "crosses_below", "gt", "lt")
LATE_S = 60.0  # a time alert ringing this long after its time is marked late
CLOCK_S = 15.0  # the clock's alerts (time, bell) are checked at least this often
NY = ZoneInfo(TIMEZONES["nyse"])
WATCHLIST = "*"  # a break alert's symbol: it watches a watchlist
GONE = "Its drawing was deleted: it resumes if the drawing comes back"
LINE_BARS_S = 15.0  # a drawing's bars are read again at most this often
MIN_COVERED = 0.95  # the nightly research check waits for this share of the members' new bar
LINE_LEAD = timedelta(days=7)  # a drawing's bars start this long before its first anchor
LINE_BARS_MAX = 1_000_000  # from the first anchor on, whatever the interval
WATCH_BUDGET_S = 5.0  # a check spends at most this on watchers; the rest goes next turn
RUN_BUDGET_S = WATCH_BUDGET_S  # one strategy file's run on one symbol (NT3): over it, paused
CATCH_UP_BARS = 500  # a watcher reads this many bars past its tail to catch up after a gap
#: The bars read once for a state machine whose state its tail does not tell: every daily bar.
# shortcut: a year of 5m bars, to be raised when a machine on short bars stays not known.
HISTORY_BARS = 20_000

Side = Literal["above", "below", "inside", "outside"]
Direction = Literal["crossing", "crossing_up", "crossing_down"]
Zoning = Literal["entering", "exiting", "entering_or_exiting"]
Trigger = Literal["once", "every", "rearm"]
ISO_DAY = r"^\d{4}-\d{2}-\d{2}$"


class AlertNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "alert_not_found"


class TooManyAlertsError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "too_many_alerts"


class AlertRuleError(ChartLabError):
    """A rule the symbol cannot have (a bell on a coin, a time on a calendar not modelled)."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "alert_rule_unavailable"


class PriceRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["price"]
    direction: Direction = "crossing"
    level: float = Field(gt=0, allow_inf_nan=False)


class IndicatorRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["indicator"]
    interval: Interval
    adjusted: bool = True
    transform: Transform = Transform.NONE
    extended: bool = False
    indicators: list[StrategyIndicator] = Field(
        default_factory=list[StrategyIndicator], max_length=2
    )
    condition: Condition

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.interval.is_seconds:
            raise ValueError(
                f"interval: {self.interval} bars are the chart's only; pick 1m or longer"
            )
        if self.condition.op not in OPS:
            raise ValueError(f"condition: {self.condition.op} is not one of {', '.join(OPS)}")
        outputs: list[list[str]] = []
        for i, ind in enumerate(self.indicators):
            try:
                spec = get_spec(ind.id)
                resolve_params(spec, ind.params)
                if ind.interval is not None:  # a longer interval's (LP8)
                    check_higher(spec, ind.interval, self.interval)
            except ChartLabError as e:
                raise ValueError(f"indicators[{i}]: {e.detail}") from None
            outputs.append(spec.rule_outputs())
        check_operand(self.condition.left, outputs, "condition.left")
        check_operand(self.condition.right, outputs, "condition.right")
        return self


class TimeRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["time"]
    at: str = Field(pattern=HHMM, description="On the exchange's clock (a coin's: UTC), HH:MM")
    before_close: bool = Field(
        default=False, description="On an early close, keep the time's distance to the close"
    )


class BellRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["bell"]
    after_min: int = Field(default=0, ge=0, le=120, description="Minutes after the open")


class MoveRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["move"]
    pct: float = Field(gt=0, le=100, description="The move from yesterday's close, in %")
    direction: Literal["up", "down", "either"] = "either"


class OrbRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["orb"]
    minutes: int = Field(default=15, ge=5, le=390)
    side: Literal["long", "short"] = "long"
    volume_x: float | None = Field(default=None, gt=0, le=100)
    window_end: str = Field(default="15:30", pattern=HHMM, description="DT5's entry window's end")


class BreakRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["break"]
    watchlist: str = Field(min_length=1, max_length=80)


class DrawingRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["drawing"]
    drawing_id: str = Field(min_length=1, max_length=64)
    edge: Literal["upper", "lower"] | None = Field(default=None, description="A channel's edge")
    direction: Direction | Zoning = Field(
        default="crossing", description="A line's crossing, or a rectangle's entering or exiting"
    )
    interval: Interval = Field(description="The chart's: its bars place the line (bar index)")
    extended: bool = Field(default=False, description="The chart's extended hours")
    log: bool = Field(default=False, description="Made on a log chart: straight in log price")
    close: bool = Field(default=False, description="At bar close: the closed bars' closes only")
    seen: str | None = Field(
        default=None, description="Kept by the server: the drawing's anchors it armed on"
    )

    @model_validator(mode="after")
    def _minutes(self) -> Self:
        if self.interval.is_seconds:
            raise ValueError(
                f"interval: {self.interval} bars are the chart's only; pick 1m or longer"
            )
        return self


class WatchScope(BaseModel):
    """A watcher's symbols: a watchlist by name, the trading universe, the research universe
    (nightly, on daily bars), or (neither) the alert's own symbol."""

    model_config = ConfigDict(extra="forbid")

    watchlist: DocumentName | None = None
    universe: Literal["trading", "research"] | None = None

    @model_validator(mode="after")
    def _one(self) -> Self:
        if self.watchlist is not None and self.universe is not None:
            raise ValueError("give at most one of {watchlist} or {universe}")
        return self

    @property
    def single(self) -> bool:
        return self.watchlist is None and self.universe is None

    @property
    def research(self) -> bool:
        return self.universe == "research"


def _watchable(ind: ScreenIndicator, interval: Interval) -> set[str]:
    """``ind``'s outputs, refused when a watcher on ``interval`` cannot read it honestly."""
    spec = get_spec(ind.id)
    if spec.id in UNBOUNDED:
        raise AlertRuleError(
            f"{spec.name} reads the whole history: a watcher cannot read it on a tail"
        )
    if spec.intraday_only and not interval.is_intraday:
        raise AlertRuleError(f"{spec.name} has values on intraday bars only")
    params = resolve_params(spec, ind.params)
    if spec.display_shift(params) > 0:
        raise AlertRuleError(
            f"{spec.name} is confirmed bars later: it has no value on the last bar"
        )
    if ind.interval is not None:
        check_higher(spec, ind.interval, interval)
    return set(spec.rule_outputs())


def readable(filters: ScreenFilters, interval: Interval) -> None:
    """Refuse (ValueError) what a watcher on ``interval`` bars cannot read honestly: its
    indicators (``_watchable``), a daily field on intraday bars, an output an indicator lacks and
    an expression that does not compile. NT5's studies are checked by it too, so whatever is
    studied can be watched."""
    daily = interval == Interval.D1
    names: list[set[str]] = []
    for i, ind in enumerate(filters.indicators):
        try:
            names.append(_watchable(ind, interval))
        except ChartLabError as e:
            raise ValueError(f"filters.indicators[{i}]: {e.detail}") from None
    for group in filters.groups:
        for row in group.rows:
            for side in row.sides:
                if side.field is not None and not daily and side.field != "price":
                    label = FIELDS[side.field].label
                    raise ValueError(
                        f"filters: {label} is a daily field: on {interval} bars use "
                        "indicators, the price and values"
                    )
                if side.indicator is not None and side.output not in names[side.indicator]:
                    raise ValueError(f"filters: no output {side.output!r}")
    try:
        expressions(filters, interval)
    except ExpressionError as e:
        raise ValueError(f"filters: {e.detail}") from None


@dataclass(frozen=True, slots=True)
class ResearchFeed:
    """The research universe for the nightly watchers (NT2), wired in ``app.main``."""

    loaded: Callable[[], bool]  # Load was pressed (Sectors > Universe)
    members: Callable[[date], list[SymbolInfo]]  # the members on a session, minus the missing
    daily: Callable[[SymbolInfo, int], BarFrame | None]  # its newest daily bars, cached only
    info: Callable[[str], SymbolInfo | None] = lambda _: None  # a member by symbol (NT4)


class WatchStrategy(BaseModel):
    """A Python strategy a watcher fires on (NT3): its entry signal on a closed bar."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=MODULE, description="Its file in strategies/, without .py")
    params: dict[str, bool | int | float] = Field(
        default_factory=dict[str, bool | int | float], description="Missing ones: its defaults"
    )
    side: Literal["long", "short", "both"] = Field(
        default="long", description="The entry it fires on: long, short or both"
    )


class StrategyFaultError(Exception):
    """A strategy watcher's file failed, read the future or ran too long: the watcher pauses with
    the reason as its note."""


class WatcherRule(BaseModel):
    """A watcher (NT2, ADR 0165): LP9's groups on the closed bars of ``interval`` of each symbol
    of ``scope``, firing on the edge (``app.analysis.watch``)."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["watcher"]
    filters: ScreenFilters
    interval: Interval = Interval.D1
    adjusted: bool = True
    extended: bool = Field(default=False, description="Extended hours (1m to 30m)")
    scope: WatchScope = Field(default_factory=WatchScope)
    hold_bars: int = Field(
        default=1,
        ge=1,
        le=MAX_WINDOW,
        description="It fires once the rule was true on so many bars in a row (LK7); 1: on the "
        "first",
        exclude_if=lambda v: v == 1,
    )
    rearm_bars: int = Field(default=3, ge=1, le=50, description="rearm: false bars in a row")
    cooldown: int = Field(
        default=0, ge=0, le=500, description="No firing on so many bars after one"
    )
    strategy: WatchStrategy | None = Field(
        default=None,
        description="A Python strategy's entry instead of rows (NT3; the filters then empty)",
        exclude_if=omit_null,
    )
    machine: StateMachine | None = Field(
        default=None,
        description="A state machine instead of rows (LK14): it fires on entering a state marked "
        "to ring",
        exclude_if=omit_null,
    )

    @model_validator(mode="after")
    def _readable(self) -> Self:
        if self.interval.is_seconds:
            raise ValueError(
                f"interval: {self.interval} bars are the chart's only; pick 1m or longer"
            )
        rows = bool(self.filters.groups or self.filters.indicators)
        if rows + (self.strategy is not None) + (self.machine is not None) > 1:
            raise ValueError(
                "filters: a watcher reads its rows, a strategy or a state machine: one of them"
            )
        if self.strategy is not None and self.hold_bars > 1:
            raise ValueError("hold_bars: a strategy's entry is one bar's signal: it is not held")
        if self.machine is not None and (self.hold_bars > 1 or self.cooldown):
            raise ValueError(
                "machine: its own states say when it fires: it is not held and has no cooldown"
            )
        if not self.filters.groups and self.strategy is None and self.machine is None:
            raise ValueError("filters: a watcher needs at least one row")
        daily = self.interval == Interval.D1
        if self.scope.research and (
            not daily or self.extended or any(i.interval for i in self.filters.indicators)
        ):
            raise ValueError(
                "scope: the research universe is watched once a night on its daily bars: 1D, "
                "the indicators on daily bars too"
            )
        if self.extended and self.interval not in EXTENDED_INTERVALS:
            raise ValueError("extended: extended hours are on 1m to 30m bars")
        readable(self.filters, self.interval)
        if self.machine is not None:
            try:
                compiled(self.machine, self.interval)
            except ExpressionError as e:
                raise ValueError(f"machine: {e.detail}") from None
        return self

    def lookback(self) -> int:
        """The rule's longest look-back on its own bars (warm-up plus ``ago``, a field's bars, an
        expression's look-back)."""
        if self.machine is not None:
            m = compiled(self.machine, self.interval)
            return max(m.lookback, yearly(self.interval, m.indicators))
        agos = [0]
        longest = 0
        band = 0  # the bars a row with `until` looks back over
        exprs = expressions(self.filters, self.interval)
        for group in self.filters.groups:
            for row in group.rows:
                if row.until is not None:
                    band = BARS_SINCE - 1
                for side in row.sides:
                    agos.append(side.ago)
                    if side.field is not None:
                        longest = max(longest, FIELDS[side.field].bars)
                    if side.expr is not None:
                        longest = max(longest, exprs[side.expr].lookback - 1)
        read = {i for x in exprs.values() for i in x.indicators}
        for ind in self.filters.indicators:
            if ind.interval is None:
                spec = get_spec(ind.id)
                params = resolve_params(spec, ind.params)
                longest = max(longest, spec.warmup(params) + 1)
                read.update(computed(spec.id, params))
        return max(longest, yearly(self.interval, read)) + max(agos) + band + self.hold_bars


@dataclass(frozen=True, slots=True)
class BreakCheck:
    """A watchlist's breaks in the stored run: its time, each broken stock in words, the stocks
    back inside their range and the watchlist's stocks now (None: not known)."""

    stamp: int
    broken: dict[str, str]
    inside: frozenset[str] = frozenset()
    members: frozenset[str] | None = None


Rule = (
    PriceRule
    | IndicatorRule
    | TimeRule
    | BellRule
    | MoveRule
    | OrbRule
    | BreakRule
    | DrawingRule
    | WatcherRule
)


def priced(rule: Rule) -> bool:
    """Checked on the price (live trades, or 1m closes every price check)."""
    return isinstance(rule, PriceRule | MoveRule) or (
        isinstance(rule, DrawingRule) and not rule.close
    )


def exit_filters(plan: FollowUpPlan) -> ScreenFilters | None:
    """A follow-up's exit expression as one row (``exit: expression``)."""
    if plan.exit != "expression" or not plan.exit_expr:
        return None
    rows = [{"left": {"expr": plan.exit_expr}}]
    return ScreenFilters.model_validate({"groups": [{"op": "and", "rows": rows}]})


#: A follow-up plan's side and its exit condition: the expression as a row and compiled (none:
#: when the rule no longer holds).
Exits = tuple[str, ScreenFilters | None, Mapping[str, Compiled]]


class FollowHooks(Protocol):
    """The follow-ups (NT4, ``app.data.follow_ups``) as the alerts' thread drives them."""

    def fired(
        self,
        rang: Sequence[tuple[Fired, Alert]],
        sides: Mapping[tuple[str, str], tuple[str, ...]] | None = None,
    ) -> None: ...

    def exits(
        self,
        alert_id: str,
        symbol: str,
        times: npt.NDArray[np.int64],
        flags: Mapping[str, npt.NDArray[np.bool_]],
        known: int = 0,
    ) -> None: ...

    def step(
        self, now: float, deadline: float, bars: bool, muted: Collection[tuple[str, str]] = ()
    ) -> bool: ...

    def has_live(self) -> bool: ...

    def delete_alert(self, alert_id: str) -> None: ...


class AlertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=20)
    title: str = Field(min_length=1, max_length=160, description="The alert in words")
    trigger: Trigger = "once"
    active: bool = True
    rule: Rule = Field(discriminator="kind")
    date: str | None = Field(
        default=None, pattern=ISO_DAY, description="Watched on this exchange date only"
    )
    rearm_pct: float = Field(
        default=0.2, ge=0, le=20, description="rearm: how far back across the level, in %"
    )
    telegram: bool | None = Field(
        default=None, description="Ring Telegram (null: its kind's, Settings > Notifications)"
    )
    plan: bool = Field(default=False, description="One of Alert my plan's three (its channels)")
    follow_up: FollowUpPlan | None = Field(
        default=None,
        description="The shadow trade per firing (NT4; null: a watcher follows Settings' plan, "
        "a price or indicator alert none)",
        exclude_if=omit_null,
    )
    research: ResearchLink | None = Field(
        default=None,
        description="The study a watcher came from (NT5's Watch this)",
        exclude_if=omit_null,
    )
    paused_symbols: list[str] = Field(
        default_factory=list[str],
        description="Watcher: symbols paused on the live board (NT6; left out while empty)",
        exclude_if=lambda v: not v,
    )
    muted_symbols: list[str] = Field(
        default_factory=list[str],
        description="Watcher: symbols whose firings skip Telegram (NT6; left out while empty)",
        exclude_if=lambda v: not v,
    )

    @model_validator(mode="after")
    def _research(self) -> Self:
        link, plan = self.research, self.follow_up
        if link is None:
            return self
        if not isinstance(self.rule, WatcherRule):
            raise ValueError("research: a study is linked to a watcher only")
        plain = plan is not None and plan.on and not plan.by_days and plan.exit == "none"
        if (
            plan is None
            or not plain
            or plan.stop is not None
            or plan.target is not None
            or (plan.side, plan.horizon) != (link.side, link.horizon)
        ):
            raise ValueError(
                "research: the follow-up must trade as the study did: its side and horizon in "
                "bars, no stop, target or exit condition"
            )
        return self

    @model_validator(mode="after")
    def _follow_up(self) -> Self:
        plan, rule = self.follow_up, self.rule
        if plan is None:
            return self
        if not isinstance(rule, WatcherRule | PriceRule | IndicatorRule):
            raise ValueError("follow_up: a follow-up is for watchers, price and indicator alerts")
        rows = isinstance(rule, WatcherRule) and rule.strategy is None
        if plan.exit != "none" and not rows:
            raise ValueError(
                "follow_up.exit: an exit condition needs a watcher with rows or a state machine "
                "(a strategy exits on its own exit rules)"
            )
        found = exit_filters(plan)
        if found is not None:
            assert isinstance(rule, WatcherRule)  # noqa: S101 - rows only (above)
            try:
                expressions(found, rule.interval)
            except ExpressionError as e:
                raise ValueError(f"follow_up.exit_expr: {e.detail}") from None
        return self

    @model_validator(mode="after")
    def _rearm_on_price(self) -> Self:
        if isinstance(self.rule, WatcherRule):
            if self.trigger == "once":
                raise ValueError("trigger: a watcher fires on each edge: rearm or every")
            if self.rule.machine is not None and self.trigger != "every":
                raise ValueError("trigger: a state machine fires on every entering: every")
            if self.date is not None:
                raise ValueError("date: a watcher is not dated")
        elif self.trigger == "rearm" and not isinstance(self.rule, PriceRule | DrawingRule):
            raise ValueError("trigger: rearm is for price and drawing alerts")
        if isinstance(self.rule, OrbRule) and self.trigger != "once":
            raise ValueError("trigger: an ORB triggers once a day")
        if isinstance(self.rule, BreakRule) and self.date is not None:
            raise ValueError("date: a correlation break alert is not dated")
        return self


class Alert(AlertIn):
    id: str
    created_at: float
    fired: int = Field(default=0, description="Times it fired")
    fired_at: float | None = None
    side: Side | None = Field(
        default=None, description="Price: the level's side of the last price (null: none yet)"
    )
    checked: int | None = Field(
        default=None,
        description="Indicator: the last closed bar checked; % move: when it first read a price "
        "(UTC epoch seconds)",
    )
    armed_at: float | None = Field(
        default=None, description="When it was armed last (null: when it was created)"
    )
    day: str | None = Field(
        default=None,
        description="Time, bell, % move, ORB: the exchange date it last rang or was done",
    )
    disarmed: bool = Field(default=False, description="rearm: fired, waiting for the price back")
    expired: bool = Field(default=False, description="Dated: its day has passed")
    note: str | None = Field(default=None, description="Why it is silent today, if it is")
    broken: list[str] = Field(
        default_factory=list[str], description="Break: the stocks broken in the last run it saw"
    )
    states: dict[str, WatchState] = Field(
        default_factory=dict[str, WatchState],
        description="Watcher: each symbol's state (left out while empty)",
        exclude_if=lambda v: not v,
    )


class Fired(BaseModel):
    seq: int
    alert_id: str
    symbol: str
    title: str
    time: float = Field(description="When it fired (UTC epoch seconds)")
    price: float | None = Field(
        default=None, description="The price that crossed, or the bar's close (null: a time)"
    )
    bar: str | int | None = Field(
        default=None, description="Indicator: the bar, as /api/bars gives times"
    )
    earlier: int = Field(
        default=0, description="Indicator: bars before it that met the condition while unchecked"
    )
    due: float | None = Field(default=None, description="Time, bell: the instant it was due")
    late: bool = Field(default=False, description="It rang after the app was closed at its time")
    kind: AlertKind | None = Field(
        default=None, description="Its alert's kind (``plan``: Alert my plan's), for its channels"
    )


class Alerts(BaseModel):
    alerts: list[Alert] = Field(default_factory=list[Alert], description="Newest first")
    log: list[Fired] = Field(default_factory=list[Fired], description="Newest first")
    seq: int = Field(default=0, description="The newest firing's seq (0: none yet)")
    polled: list[str] = Field(
        default_factory=list[str],
        description="Alerts' symbols past the stream's 30: their price is read every 15 s",
    )


def plan_of(alert: Alert, defaults: FollowUpSettings) -> FollowUpPlan | None:
    """The plan of ``alert``'s shadow trades: its own, else a watcher's Settings default; None
    when off (a price or indicator alert has none unless it was given one)."""
    plan = alert.follow_up
    if plan is None and isinstance(alert.rule, WatcherRule):
        plan = defaults.plan
    return plan if plan is not None and plan.on else None


class PlanAlertsIn(BaseModel):
    """Alert my plan (DT7): the drawing's stop and target and its flat-by time."""

    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=20)
    side: Literal["long", "short"]
    stop: float = Field(gt=0, allow_inf_nan=False)
    target: float = Field(gt=0, allow_inf_nan=False)
    entry_time: float = Field(
        allow_inf_nan=False, description="The drawing's entry point (UTC s): the plan's day"
    )
    flat_by: Literal["close", "time"] = "close"
    flat_by_time: str = Field(default="15:55", pattern=HHMM)
    lead_min: int = Field(default=5, ge=0, le=120, description="The flat-by alert rings so early")
    stop_text: str = Field(default="", max_length=40, description="The stop as the screen shows it")
    target_text: str = Field(default="", max_length=40)

    @model_validator(mode="after")
    def _sides(self) -> Self:
        if (self.target > self.stop) != (self.side == "long"):
            raise ValueError("a long's target is above its stop, a short's below")
        return self


class AlertBatchIn(BaseModel):
    """One alert each for several symbols (WV3): all or none."""

    model_config = ConfigDict(extra="forbid")

    alerts: list[AlertIn] = Field(min_length=1, max_length=MAX_ALERTS)


class AlertBatch(BaseModel):
    alerts: list[Alert]


class PlanAlerts(BaseModel):
    alerts: list[Alert]
    day: str = Field(description="The exchange date the three are watched on")
    notes: list[str] = Field(description="What is already true (silent today)")


def turn_s(knobs: AlertSettings) -> float:
    """The thread's longest wait between checks: the shorter of the price and indicator checks,
    and never longer than the clock's, so a time alert rings within ``CLOCK_S`` of its time."""
    return min(knobs.price_check_s, knobs.indicator_check_s, CLOCK_S)


def side_of(price: float, level: float) -> Side:
    return "above" if price >= level else "below"


def crossed(direction: Direction, before: Side | None, after: Side) -> bool:
    """Whether a price moving from ``before`` the level to ``after`` it is the crossing asked."""
    if before is None or before == after:
        return False
    return direction == "crossing" or (direction == "crossing_up") == (after == "above")


#: A board row resumed (NT6): its state was dropped, so it is taken afresh.
RESUMED = "Resumed: takes its state at the next check"


class AlertService:
    """The alerts and their checking thread (module docstring); thread-safe."""

    def __init__(
        self,
        store: DocumentStore,
        bars: BarService,
        live: Live | None,
        *,
        clock: Callable[[], float] = time.time,
        settings: Callable[[], AlertSettings] = AlertSettings,
        breaks: Callable[[str], BreakCheck | None] = lambda _: None,
        drawings: Callable[[str], Sequence[Drawing]] = lambda _: (),
        notify: Callable[[Sequence[tuple[Fired, Alert]]], None] = lambda _: None,
        notifications: Callable[[], Notifications] = Notifications,
        scope: Callable[[WatchScope], list[str]] = lambda _: [],
        sector: Callable[[str], int] = lambda _: 0,
        sectors: Sequence[str] = ("No sector",),
        research: ResearchFeed | None = None,
        zone: Callable[[], ZoneInfo] = lambda: ZoneInfo("UTC"),
        strategies: PythonStrategies | None = None,
        follow: FollowHooks | None = None,
        board: BoardService | None = None,
    ) -> None:
        self._store, self._bars, self._live, self._clock = store, bars, live, clock
        self._settings, self._breaks, self._drawings = settings, breaks, drawings
        self._notify, self._notifications = notify, notifications
        self._scope, self._sector, self._sectors = scope, sector, tuple(sectors)
        self._research, self._zone = research, zone
        self._strategies = strategies  # the strategy watchers' files (NT3)
        self._follow = follow  # the follow-ups (NT4)
        self._board = board  # the live board (NT6)
        self._board_rows: list[WatchRow] = []  # a check's rows, written once at its end
        self._board_gone: list[str] = []
        self._view: dict[str, object] = {}  # what the last _watch_one read, for its board row
        self._atr: dict[tuple[object, ...], float] = {}  # a check's ATR 14, per bars read and bar
        self._ring: dict[str, bool] = {}  # a check's watchers' Telegram switch
        self._sides: dict[tuple[str, str], tuple[str, ...]] = {}  # a check's strategy sides
        self._checked_files: dict[Path, int] = {}  # a file's mtime its lookahead check passed at
        self._asked: set[tuple[str, str]] = set()  # machines that asked the whole history
        self._members: dict[str, SymbolInfo] = {}  # the research members of the nightly check
        self._started = clock()  # a watcher's bar that closed before this is late
        self._turn: dict[tuple[str, Interval, bool, bool, int], BarsResult] = {}
        self._deadline = float("inf")  # the watchers' budget in this check (monotonic)
        self._more = False  # a watcher ran out of budget: watchers are due next turn
        self._cursor: dict[str, int] = {}  # where such a watcher goes on, by alert id
        self._line_bars: dict[tuple[str, Interval, bool, date], tuple[float, BarFrame]] = {}
        self._lock = threading.Lock()
        held = store.get(DOCUMENT)
        self._revision, stored = (0, {}) if held is None else held[:2]
        items = stored.get("alerts")
        state = Alerts.model_validate({**stored, "alerts": []})
        self._log, self._seq = state.log, state.seq
        self._alerts: dict[str, Alert] = {}
        for item in items if isinstance(items, list) else []:  # pyright: ignore[reportUnknownVariableType]
            try:
                alert = Alert.model_validate(item)
            except ValidationError as e:  # an indicator or a limit a later version dropped
                logger.warning("Dropped a stored alert that is no longer valid: %s", e)
                continue
            self._alerts[alert.id] = alert
        self._wake, self._stop = threading.Event(), threading.Event()
        self._thread: threading.Thread | None = None
        self.pulse = Pulse()
        self._subscription = ExitStack()
        self._watched: tuple[str, ...] = ()
        self._indicators_at = self._polled_at = 0.0
        self._references: dict[tuple[str, str], float] = {}
        with self._lock:
            self._expire(clock(), self._knobs().expired_days)
        if any(a.active for a in self._alerts.values()) or self._live_follow_ups():
            self._start()

    def _live_follow_ups(self) -> bool:
        """Open follow-ups play on with every alert paused (NT4)."""
        try:
            return self._follow is not None and self._follow.has_live()
        except Exception:
            logger.exception("The follow-ups could not be read")
            return False

    # ------------------------------------------------------------------ the API's side

    def snapshot(self) -> Alerts:
        polled = [] if self._live is None else self._live.polled()
        with self._lock:
            alerts = sorted(self._alerts.values(), key=lambda a: -a.created_at)
            mine = {a.symbol for a in alerts if a.active and priced(a.rule)}
            return Alerts(
                alerts=alerts,
                log=list(self._log),
                seq=self._seq,
                polled=[s for s in polled if s in mine],
            )

    def create(self, body: AlertIn) -> Alert:
        return self._create([self._new(body)])[0]

    def create_batch(self, body: AlertBatchIn) -> AlertBatch:
        """Several alerts at once (WV3), all or none: a refusal names its symbol."""
        new: list[Alert] = []
        for alert in body.alerts:
            try:
                new.append(self._new(alert))
            except ChartLabError as e:
                raise AlertRuleError(f"{alert.symbol}: {e}") from e
        return AlertBatch(alerts=self._create(new))

    def check(self, body: AlertIn) -> None:
        """``create``'s checks of ``body`` against its symbol and bars, storing nothing (a chat
        proposal's card, XY10)."""
        self._new(body)

    def create_plan(self, body: PlanAlertsIn) -> PlanAlerts:
        """Alert my plan (module docstring): three dated alerts, all or none."""
        info = self._bars.resolve(body.symbol)
        if not session_clock.supported(info):
            raise AlertRuleError("Alert my plan needs the NYSE's or a coin's sessions")
        mine = body.flat_by_time if body.flat_by == "time" else None
        opens, closes, flats = session_clock.hours(info, mine)
        now = self._clock()
        i = int(np.searchsorted(closes, max(body.entry_time, now), side="right"))
        if i >= len(opens):
            raise AlertRuleError("The plan's day is past the exchange calendar")
        day = trading_day(info, float(opens[i]))
        zone = _zone(info)
        due = datetime.fromtimestamp(float(flats[i]) - body.lead_min * 60, zone)
        long = body.side == "long"
        stop = body.stop_text or fmt(body.stop, "price", decimals=info.decimals)
        target = body.target_text or fmt(body.target, "price", decimals=info.decimals)
        rules: list[tuple[str, Rule]] = [
            (
                f"{info.display} stop {stop}",
                PriceRule(
                    kind="price", direction="crossing_down" if long else "crossing_up",
                    level=body.stop,
                ),
            ),
            (
                f"{info.display} target {target}",
                PriceRule(
                    kind="price", direction="crossing_up" if long else "crossing_down",
                    level=body.target,
                ),
            ),
            (
                f"{info.display} flat by {due:%H:%M}",
                TimeRule(kind="time", at=f"{due:%H:%M}"),
            ),
        ]  # fmt: skip
        made = self._create(
            [
                self._new(
                    AlertIn(
                        symbol=info.symbol,
                        title=title,
                        rule=rule,
                        date=day,
                        plan=True,
                    )
                )
                for title, rule in rules
            ]
        )
        return PlanAlerts(alerts=made, day=day, notes=[a.note for a in made if a.note])

    def _check_scope(self, scope: WatchScope) -> None:
        """Refuse a watcher's scope with no symbols (an unknown watchlist raises)."""
        if scope.research:
            if self._research is None or not self._research.loaded():
                raise AlertRuleError("Load the research universe first (Sectors > Universe > Load)")
        elif not self._scope(scope):
            raise AlertRuleError("The watcher's watchlist has no symbols")

    def _new_listed(self, body: AlertIn) -> Alert:
        """A watchlist's alert, or a watcher's over a scope: its symbols checked now (an unknown
        watchlist is refused), the alert stored as ``*``."""
        if isinstance(body.rule, BreakRule):
            self._breaks(body.rule.watchlist)
        elif isinstance(body.rule, WatcherRule):
            self._check_scope(body.rule.scope)
            if body.rule.strategy is not None:
                listed = [] if body.rule.scope.research else self._scope(body.rule.scope)
                self.check_strategy(body.rule, listed[0] if listed else None)
        now = self._clock()
        return Alert.model_validate(
            {
                **body.model_dump(),
                "symbol": WATCHLIST,
                "id": uuid.uuid4().hex,
                "created_at": now,
                "armed_at": now,
            }
        )

    def _check_move(self, info: SymbolInfo) -> None:
        """Refuse a move alert from a close at or below zero; no bars yet: the checks wait."""
        try:
            self._reference(info, trading_day(info, self._clock()))
        except PairNotPositiveError:
            raise
        except (ChartLabError, ValueError):
            pass

    def _new(self, body: AlertIn) -> Alert:
        """``body`` checked against its symbol, as a new alert (not stored yet)."""
        rule = body.rule
        if isinstance(rule, BreakRule) or (isinstance(rule, WatcherRule) and not rule.scope.single):
            return self._new_listed(body)
        info = self._bars.resolve(body.symbol)
        cal = calendar_for(info)
        ended = False
        if isinstance(rule, IndicatorRule):  # bars it never has: refused now, not ignored later
            for interval in {rule.interval, *(i.interval for i in rule.indicators if i.interval)}:
                self._rule_bars(info.symbol, rule, limit=1, interval=interval)
        elif isinstance(rule, WatcherRule):  # not through the check's cache: another thread's
            self._bars.get_bars(
                info.symbol,
                rule.interval,
                adjusted=rule.adjusted,
                extended=rule.extended,
                limit=1,
                positive=False,
            )
            if rule.strategy is not None:
                self.check_strategy(rule, info.symbol)
        elif isinstance(rule, DrawingRule):  # an ended line is refused, or put back expired (Undo)
            ended = self._check_drawing(info, rule, body.trigger, active=body.active)
        elif isinstance(rule, MoveRule):  # from a close at or below zero: refused now (LP11)
            self._check_move(info)
        elif isinstance(rule, TimeRule) and cal not in ("nyse", "always"):
            raise AlertRuleError("A time alert needs the NYSE's or a coin's clock")
        elif isinstance(rule, BellRule | OrbRule) and (
            cal != "nyse" or info.type not in ("stock", "etf")
        ):
            raise AlertRuleError("The opening bell and the ORB are for US stocks and ETFs")
        now, kept = self._clock(), self._knobs().expired_days
        day = body.date
        if day is not None and date.fromisoformat(
            self._today(info.symbol, now)
        ) - date.fromisoformat(day) > timedelta(days=kept):
            raise AlertRuleError(f"{day} is over {kept} days past: the alert would be gone")
        if isinstance(rule, OrbRule) and day is None:  # once, on the session not closed yet
            _, opens, closes = nyse_hours()
            i = int(np.searchsorted(closes, now, side="right"))
            if i >= len(opens):
                raise AlertRuleError("No NYSE session left in the calendar")
            day = trading_day(info, float(opens[i]))
        return Alert.model_validate(
            {
                **body.model_dump(),
                "symbol": info.symbol,
                "expired": ended,
                "date": day,
                "id": uuid.uuid4().hex,
                "created_at": now,
                "armed_at": now,
            }
        )

    def _create(self, alerts: list[Alert]) -> list[Alert]:
        """Store ``alerts`` all together (refused whole over ``MAX_ALERTS``), then arm them."""
        with self._lock:
            held = len(self._alerts)
            if held + len(alerts) > MAX_ALERTS:
                expired = sum(a.expired for a in self._alerts.values())
                more = held + len(alerts) - MAX_ALERTS
                raise TooManyAlertsError(
                    f"At most {MAX_ALERTS} alerts ({held} set): delete {more} first"
                    + (f", or the {expired} expired ones" if expired else "")
                )
            self._capped(self._alerts.values(), alerts)
            for alert in alerts:
                self._alerts[alert.id] = alert
            self._expire(self._clock(), self._knobs().expired_days)  # a date already past
            self._save()
            if any(a.active for a in alerts):
                self._start()
        # an undone delete of a paused alert stays as it was
        return [self._arm(a) if a.active else a for a in alerts]

    def update(self, alert_id: str, body: AlertIn) -> Alert:
        """Change an active price alert in place (QW3: its line dragged on the chart, or its form):
        its id, its firings and their follow-ups stay, and it takes its state afresh, so the change
        itself never fires. One that fired or was paused meanwhile is not armed again by it."""
        new = self._new(body)
        with self._lock:
            old = self._get(alert_id)
            if (
                not isinstance(old.rule, PriceRule)
                or not isinstance(new.rule, PriceRule)
                or new.symbol != old.symbol
            ):
                raise AlertRuleError("Only a price alert is changed, on its own symbol")
            if old.plan:
                raise AlertRuleError("A trade plan's alert keeps the plan's level")
            if not old.active:
                raise AlertRuleError("It fired or was paused: resume it in the Alerts tab first")
            kept = {k: getattr(old, k) for k in ("id", "created_at", "fired", "fired_at", "plan")}
            # With no price now (after hours) the last one's side holds for a level further from it,
            # so a gap at the next open still fires.
            if not old.disarmed and (
                (old.side == "below" and new.rule.level >= old.rule.level)
                or (old.side == "above" and new.rule.level <= old.rule.level)
            ):
                kept["side"] = old.side
            new = new.model_copy(update=kept)
            self._alerts[alert_id] = new
            self._expire(self._clock(), self._knobs().expired_days)  # a date already past
            self._save()
            if new.active:
                self._start()
        return self._arm(new) if new.active else new

    def set_active(self, alert_id: str, active: bool) -> Alert:
        """Pause or resume an alert; resumed, it takes its state afresh (nothing from the pause
        fires)."""
        with self._lock:
            alert = self._get(alert_id)
            if alert.active == active:
                return alert
            if active:
                others = [a for a in self._alerts.values() if a.id != alert_id]
                self._capped(others, [alert.model_copy(update={"active": True})])
            update = {
                "active": active,
                "side": None,
                "checked": None,
                "disarmed": False,
                "broken": list[str](),
                "states": dict[str, WatchState](),
            }
            alert = alert.model_copy(update={**update, "armed_at": self._clock(), "note": None})
            self._alerts[alert_id] = alert
            self._save()
            if not active:
                self._drop_board(alert_id)
                return alert
            self._start()
        return self._arm(alert)

    def set_symbol(
        self, alert_id: str, symbol: str, *, paused: bool | None, muted: bool | None
    ) -> Alert:
        """Pause or mute one symbol of a watcher (NT6's board). Muted, its firings and their
        follow-ups' lines skip Telegram only (NT8); resumed, it takes its state afresh (nothing
        from the pause fires)."""
        with self._lock:
            alert = self._get(alert_id)
            if not isinstance(alert.rule, WatcherRule):
                raise AlertRuleError("Only a watcher's symbols are paused or muted one by one")
            known = {*alert.states, *alert.paused_symbols, *alert.muted_symbols}
            if symbol not in known and (
                self._board is None or self._board.row(key_of(alert_id, symbol)) is None
            ):
                raise AlertRuleError(f"{alert.title} does not watch {symbol}")
            update: dict[str, object] = {}
            for field, on in (("paused_symbols", paused), ("muted_symbols", muted)):
                held: list[str] = getattr(alert, field)
                if on is None or (symbol in held) == on:
                    continue
                update[field] = [*held, symbol] if on else [s for s in held if s != symbol]
            if paused is False and "paused_symbols" in update:
                update["states"] = {k: v for k, v in alert.states.items() if k != symbol}
            if not update:
                return alert
            alert = alert.model_copy(update=update)
            self._alerts[alert_id] = alert
            self._save()
        row = None if self._board is None else self._board.row(key_of(alert_id, symbol))
        if row is not None and self._board is not None:
            flags: dict[str, object] = {
                "paused": symbol in alert.paused_symbols,
                "muted": symbol in alert.muted_symbols,
            }
            if paused is True:
                flags["state"] = "paused"
            elif paused is False and row.paused:
                flags |= {"state": "no_data", "reason": RESUMED}
            self._board.apply([row.model_copy(update=flags)])
        return alert

    def delete(self, alert_id: str) -> None:
        with self._lock:
            self._get(alert_id)
            del self._alerts[alert_id]
            self._save()
        self._unfollow([alert_id])
        self._drop_board(alert_id)

    def _drop_board(self, alert_id: str) -> None:
        if self._board is not None:
            try:
                self._board.drop(alert_id)
            except Exception:
                logger.exception("Dropping watcher %s's board rows failed", alert_id)

    def _unfollow(self, alert_ids: list[str]) -> None:
        """A deleted alert's follow-ups go with it."""
        for alert_id in alert_ids if self._follow is not None else []:
            try:
                self._follow.delete_alert(alert_id)  # pyright: ignore[reportOptionalMemberAccess]
            except Exception:
                logger.exception("Deleting alert %s's follow-ups failed", alert_id)

    def delete_expired(self) -> int:
        with self._lock:
            gone = [k for k, a in self._alerts.items() if a.expired]
            for k in gone:
                del self._alerts[k]
            if gone:
                self._save()
        self._unfollow(gone)
        return len(gone)

    def clear_log(self) -> None:
        with self._lock:
            self._log.clear()
            self._save()

    def stop(self, timeout: float = 5.0) -> None:
        """Stop the thread, then close the store."""
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout)
        self._subscription.close()
        self._store.close()

    # ------------------------------------------------------------------ checking

    def _arm(self, alert: Alert) -> Alert:
        """Take a new or resumed alert's state now (a crossing from here on fires); a watcher
        takes its symbols' states at its first check, replaying the bars closed by now without
        firing (a whole universe is not read in the request)."""
        if isinstance(alert.rule, WatcherRule):
            with self._lock:  # on the next wake, not at the watchers' next turn (its board row)
                self._more = True
            self._wake.set()
            return alert
        self._tell(self._apply(alert, self._clock(), arming=True))
        with self._lock:
            return self._alerts.get(alert.id, alert)

    def _start(self) -> None:
        """The checking thread, from the first active alert on (call with the lock held)."""
        if self._thread is None and not self._stop.is_set():
            self._thread = threading.Thread(target=self._run, daemon=True, name="alerts")
            self._thread.start()

    def _knobs(self) -> AlertSettings:
        """Settings' timings and log; the app's if they cannot be read now (a locked app.db must
        not end the thread)."""
        try:
            return self._settings()
        except Exception:
            logger.exception("The alerts could not read Settings")
            return AlertSettings()

    def _run(self) -> None:
        self.pulse.begin()
        while not self._stop.is_set():
            try:
                self._check()
            except Exception as exc:  # the thread outlives anything (a bug, a locked app.db)
                logger.exception("Checking the alerts failed")
                self.pulse.end(exc)
            else:
                self.pulse.end()
            self._wake.wait(turn_s(self._knobs()))
            self._wake.clear()
            self._stop.wait(GAP_S)

    def _check(self) -> None:
        now, knobs = self._clock(), self._knobs()
        with self._lock:
            self._expire(now, knobs.expired_days)
            alerts = [a for a in self._alerts.values() if a.active]
            more, self._more = self._more, False  # a watcher saved meanwhile is in ``alerts``
        self._watch(sorted({a.symbol for a in alerts if priced(a.rule)}))
        indicators = now - self._indicators_at >= knobs.indicator_check_s
        if indicators:
            self._indicators_at = now
        polled = now - self._polled_at >= knobs.price_check_s
        if polled:
            self._polled_at = now
        watchers = indicators or more
        self._turn.clear()  # each (symbol, interval) is read once a check, for every watcher
        self._atr.clear()
        self._ring.clear()
        self._deadline = time.monotonic() + WATCH_BUDGET_S
        rang: list[tuple[Fired, Alert]] = []
        for alert in alerts:
            if priced(alert.rule):
                # live trades on each wake; a 1m close (a read of its whole cache) every price check
                due = polled or alert.symbol in self._watched
            elif isinstance(alert.rule, WatcherRule):
                due = watchers
            elif isinstance(alert.rule, IndicatorRule | OrbRule | BreakRule | DrawingRule):
                due = indicators
            else:  # the clock: every turn
                due = True
            if due:
                rang += self._apply(alert, now, knobs)
        self._turn.clear()
        sides, self._sides = self._sides, {}
        self._tell(rang, sides, now, watchers)
        self._flush_board(watchers)

    def _flush_board(self, watchers: bool) -> None:
        """Write a check's board rows (NT6), never failing the check. A watchers' turn also
        removes the rows of a watcher no longer active (paused by a fault, past its date)."""
        rows, gone = self._board_rows, self._board_gone
        self._board_rows, self._board_gone = [], []
        if self._board is None or not (watchers or rows or gone):
            return
        try:
            with self._lock:  # deleted, paused or changed while the check ran
                live = {k: a for k, a in self._alerts.items() if a.active}
            gone += [k for k in self._board.keys(None) if k.split("|", 1)[0] not in live]
            rows = [
                r.model_copy(update={"muted": r.symbol in live[r.alert_id].muted_symbols})
                for r in rows
                if r.alert_id in live and r.paused == (r.symbol in live[r.alert_id].paused_symbols)
            ]
            self._board.apply(rows, gone)
        except Exception:
            logger.exception("Writing the live board failed")

    def _tell(
        self,
        rang: list[tuple[Fired, Alert]],
        sides: Mapping[tuple[str, str], tuple[str, ...]] | None = None,
        now: float | None = None,
        watchers: bool = False,
    ) -> None:
        """Hand a check's firings to the notifications (NT1) and the follow-ups (NT4), each
        apart, never failing the check. A check (``now``) plays the follow-ups first, within the
        budget (a second at least): a trade ending on the bar that fired again is closed before
        the firing looks for an open one."""
        if rang:
            try:
                self._notify(rang)
            except Exception:
                logger.exception("Handing the alerts' firings to the notifications failed")
        if self._follow is None:
            return
        if now is not None:
            deadline = max(self._deadline, time.monotonic() + 1.0)
            try:
                with self._lock:
                    muted = {(a.id, s) for a in self._alerts.values() for s in a.muted_symbols}
                if not self._follow.step(now, deadline, watchers, muted):
                    self._more = True
            except Exception:
                logger.exception("Playing the follow-ups failed")
        if rang:
            try:
                self._follow.fired(rang, sides)
            except Exception:
                logger.exception("Handing the alerts' firings to the follow-ups failed")

    def _expire(self, now: float, days: int) -> None:
        """Pause the dated alerts whose day has passed, delete them ``days`` later (call with the
        lock held)."""
        changed = False
        for key, alert in list(self._alerts.items()):
            if alert.date is None:
                continue
            today = self._today(alert.symbol, now)
            if today <= alert.date:
                continue
            if date.fromisoformat(today) - date.fromisoformat(alert.date) > timedelta(days=days):
                del self._alerts[key]
            elif alert.active or not alert.expired:  # a resumed one too
                self._alerts[key] = alert.model_copy(update={"active": False, "expired": True})
            else:
                continue
            changed = True
        if changed:
            self._save()

    def _today(self, symbol: str, now: float) -> str:
        """The exchange's date of ``now`` for ``symbol`` (New York's for one gone)."""
        try:
            return trading_day(self._bars.resolve(symbol), now)
        except ChartLabError:
            return datetime.fromtimestamp(now, NY).date().isoformat()

    def _watch(self, symbols: list[str]) -> None:
        """Keep the live feed streaming the US price alerts' symbols, each trade waking the
        thread; behind every page's symbols under the stream's cap."""
        if self._live is None:
            return
        streamed = tuple(s for s in symbols if self._streamed(s))
        if streamed == self._watched:
            return
        self._subscription.close()
        self._subscription = ExitStack()
        if streamed:
            self._subscription.enter_context(
                self._live.subscribe(streamed, self._wake.set, background=True)
            )
        self._watched = streamed

    def _streamed(self, symbol: str) -> bool:
        try:
            return live_priced(self._bars.resolve(symbol))
        except ChartLabError:  # gone from the universe (a deleted synthetic symbol)
            return False

    def _apply(
        self, alert: Alert, now: float, knobs: AlertSettings | None = None, *, arming: bool = False
    ) -> list[tuple[Fired, Alert]]:
        """Check ``alert`` and store what changed, unless it changed meanwhile (paused, resumed,
        deleted); its firings as logged, with the alert. A dated alert before its day only follows
        the price (a price alert). ``knobs``: Settings read once a check (read here when none)."""
        knobs = knobs or self._knobs()
        try:
            early = alert.date is not None and self._today(alert.symbol, now) < alert.date
            rule = alert.rule
            fired: Fired | list[Fired] | None
            if isinstance(rule, PriceRule):
                new, fired = self._price_step(alert, rule, now, knobs.cooldown_s, arming)
                if early and fired is not None:  # before its day: the side only
                    new, fired = alert.model_copy(update={"side": new.side}), None
            elif early:
                return []
            elif isinstance(rule, DrawingRule):
                new, fired = self._drawing_step(alert, rule, now, knobs.cooldown_s)
            else:
                new, fired = self._step(alert, rule, now, arming)
        except (ChartLabError, ValueError) as e:  # no bars for now: the next check tries again
            logger.debug("Alert %s not checked: %s", alert.id, e)
            return []
        except Exception:  # a bug in one alert's check never stops the others
            logger.exception("Checking alert %s failed", alert.id)
            return []
        if new is alert:
            return []
        kind = "plan" if alert.plan else alert.rule.kind
        logged: list[tuple[Fired, Alert]] = []
        with self._lock:
            if self._alerts.get(alert.id) is not alert:
                return []
            self._alerts[alert.id] = new
            for one in fired if isinstance(fired, list) else [fired] if fired else []:
                self._seq += 1
                logged.append((one.model_copy(update={"seq": self._seq, "kind": kind}), new))
                self._log.insert(0, logged[-1][0])
            del self._log[knobs.history_size :]
            self._save()
        return logged

    def _price_step(
        self, alert: Alert, rule: PriceRule, now: float, cooldown_s: float, arming: bool = False
    ) -> tuple[Alert, Fired | None]:
        price = self._price(alert.symbol)
        if price is None:
            return alert, None
        side = side_of(price, rule.level)
        if alert.disarmed:
            return _rearmed(alert, rule.level, price), None
        if side == alert.side and not arming:
            return alert, None
        new = alert.model_copy(update={"side": side, "note": None})
        if arming:  # its state only: nothing fires by being armed
            if rule.direction != "crossing" and crossed(rule.direction, _other(side), side):
                note = f"Already {side} the level: it rings on its next crossing"
                new = new.model_copy(update={"note": note})
            return new, None
        # A firing from before it was armed again (resumed, moved) holds nothing back.
        cooling = alert.fired_at is not None and (
            alert.fired_at >= (alert.armed_at or 0) and now - alert.fired_at < cooldown_s
        )
        if not crossed(rule.direction, alert.side, side) or cooling:
            return new, None
        return self._fired(new, now), self._firing(alert, now, price)

    def _step(
        self, alert: Alert, rule: Rule, now: float, arming: bool
    ) -> tuple[Alert, Fired | list[Fired] | None]:
        """Every rule's check but the price's."""
        if isinstance(rule, IndicatorRule):
            return self._indicator_step(alert, rule, now)
        if isinstance(rule, MoveRule):
            return self._move_step(alert, rule, now, arming)
        if isinstance(rule, OrbRule):
            return self._orb_step(alert, rule, now)
        if isinstance(rule, BreakRule):
            return self._break_step(alert, rule, now)
        if isinstance(rule, WatcherRule):
            return self._watcher_step(alert, rule, now)
        if isinstance(rule, PriceRule | DrawingRule):
            raise TypeError("A price or drawing rule is checked in _apply")
        return self._clock_step(alert, rule, now)

    def _break_step(self, alert: Alert, rule: BreakRule, now: float) -> tuple[Alert, list[Fired]]:
        try:
            found = self._breaks(rule.watchlist)
        except ChartLabError as e:  # its watchlist was deleted or renamed
            return (
                alert if alert.note == str(e) else alert.model_copy(update={"note": str(e)})
            ), []
        if found is None or found.stamp == alert.checked:
            return alert, []
        # A stock stays remembered until a run finds it back inside (not merely short of the
        # FDR), or it leaves the watchlist.
        remembered = set(alert.broken) - found.inside
        if found.members is not None:
            remembered &= found.members
        remembered |= set(found.broken)
        new = alert.model_copy(
            update={"checked": found.stamp, "broken": sorted(remembered), "note": None}
        )
        fresh = [] if alert.checked is None else sorted(set(found.broken) - set(alert.broken))
        if not fresh:  # the first run it sees arms it; history never fires
            return new, []
        fired = [
            self._firing(alert, now, None).model_copy(
                update={"symbol": s, "title": f"{alert.title}: {s} {found.broken[s]}"}
            )
            for s in fresh
        ]
        return self._fired(new, now), fired

    def _move_step(
        self, alert: Alert, rule: MoveRule, now: float, arming: bool
    ) -> tuple[Alert, Fired | None]:
        info = self._bars.resolve(alert.symbol)
        day = trading_day(info, now)
        if alert.day == day:
            return alert, None
        price = self._price(alert.symbol)
        if price is None:
            return alert, None
        try:
            reference = self._reference(info, day)
        except PairNotPositiveError as e:  # a spread fallen to zero later: said, tried again
            note = f"Not checked: {e}"
            return (alert if alert.note == note else alert.model_copy(update={"note": note})), None
        if alert.checked is None:  # its first price: armed now, whenever it was created (DT16)
            arming, alert = True, alert.model_copy(update={"checked": int(now)})
        change = (price / reference - 1) * 100
        hit = {"up": change >= rule.pct, "down": change <= -rule.pct}.get(
            rule.direction, abs(change) >= rule.pct
        )
        if not hit:
            return (alert.model_copy(update={"note": None}) if alert.note else alert), None
        if arming:  # already moved: silent today
            note = f"Already {fmt(change, 'percent', signed=True)} today: from the next trading day"
            return alert.model_copy(update={"day": day, "note": note}), None
        new = self._fired(alert.model_copy(update={"day": day, "note": None}), now)
        return new, self._firing(alert, now, price)

    def _reference(self, info: SymbolInfo, day: str) -> float:
        """Yesterday's close of ``day`` (``day_move.previous_close``), cached a day."""
        key = (info.symbol, day)
        if key not in self._references:
            daily = self._bars.get_bars(
                info.symbol, Interval.D1, adjusted=False, limit=10, positive=False
            ).frame  # a spread below zero days before still moves from a positive close (LP11)
            found = previous_close(daily, day)
            if found is None:
                raise ValueError(f"No daily close of {info.symbol} before {day}")
            if found <= 0:
                on = max(
                    t
                    for t, d in zip(daily.time, ts_to_iso_dates(daily.time), strict=True)
                    if d < day
                )
                raise PairNotPositiveError(
                    f"{info.display}'s close of"
                    f" {datetime.fromtimestamp(int(on), UTC).strftime('%d/%m/%Y')} is at or below"
                    " zero: a % move from it means nothing"
                )
            self._references[key] = found
        return self._references[key]

    def _orb_step(self, alert: Alert, rule: OrbRule, now: float) -> tuple[Alert, Fired | None]:
        info = self._bars.resolve(alert.symbol)
        session = _session_of(info, now)
        if session is None or alert.day == session[0]:
            return alert, None
        day, opens, closes = session
        if now < opens:
            return alert, None
        window = CheckSettings(window_start="09:30", window_end=rule.window_end)
        frame = self._bars.get_bars(
            info.symbol, Interval.MIN5, adjusted=False, limit=2 * orb_scan.BARS_A_DAY
        ).frame
        closed = frame.take(
            slice(0, int(np.searchsorted(frame.time + orb_scan.STEP, now, side="right")))
        )
        state = orb_scan.orb_state(
            closed,
            opens=opens,
            window_end=session_window(opens, closes, window)[1],
            now=now,
            minutes=rule.minutes,
            side=rule.side,
            volume_x=rule.volume_x,
        )
        if state.trigger_time is None or state.trigger_price is None:
            return alert, None
        if state.trigger_time + orb_scan.STEP <= (alert.armed_at or alert.created_at):
            note = "Already triggered before it was set: silent today"
            return alert.model_copy(update={"day": day, "note": note}), None
        new = self._fired(alert.model_copy(update={"day": day}), now)
        fired = self._firing(alert, now, state.trigger_price)
        return new, fired.model_copy(update={"bar": state.trigger_time})

    def _clock_step(
        self, alert: Alert, rule: TimeRule | BellRule, now: float
    ) -> tuple[Alert, Fired | None]:
        info = self._bars.resolve(alert.symbol)
        session = _session_of(info, now)
        if session is None or alert.day == session[0]:  # a holiday, a weekend, or done today
            return alert, None
        day, opens, closes = session
        due = _due(rule, info, day, opens, closes)
        if now < due:
            return (alert.model_copy(update={"note": None}) if alert.note else alert), None
        if (alert.armed_at or alert.created_at) >= due:  # history never fires
            note = "Its time had passed today: from the next trading day"
            return alert.model_copy(update={"day": day, "note": note}), None
        new = self._fired(alert.model_copy(update={"day": day, "note": None}), now)
        fired = self._firing(alert, now, None)
        return new, fired.model_copy(update={"due": due, "late": now - due > LATE_S})

    def _indicator_step(
        self, alert: Alert, rule: IndicatorRule, now: float
    ) -> tuple[Alert, Fired | None]:
        result = self._rule_bars(alert.symbol, rule)
        frame = result.frame
        at = last_closed(frame.time, rule.interval, result.symbol, datetime.fromtimestamp(now, UTC))
        if at < 0 or (alert.checked is not None and int(frame.time[at]) <= alert.checked):
            return alert, None
        closed = frame.take(slice(0, at + 1))
        new = alert.model_copy(update={"checked": int(closed.time[-1])})
        if alert.checked is None:
            return new, None

        def longer(interval: Interval) -> BarFrame:  # an indicator's own (LP8): closed bars, its
            # whole history as the chart reads it (a cumulative one, OBV, would differ on less)
            frame = self._rule_bars(alert.symbol, rule, 1_000_000_000, interval).frame
            return frame.take(close_times(frame.time, interval, result.symbol) <= now)

        source = IndicatorSource(
            closed,
            rule.interval,
            longer,
            [ind.interval for ind in rule.indicators if ind.interval is not None],
            result.symbol,
            lambda other, iv: self._rule_bars(other, rule, interval=iv).frame,  # benchmarks
        )
        signal = evaluate([rule.condition], closed, rule_outputs(rule.indicators, source))
        hits = np.flatnonzero(signal & (closed.time > alert.checked))
        if not len(hits):
            return new, None
        k = int(hits[-1])
        times = closed.time[k : k + 1]
        bar = int(times[0]) if rule.interval.is_intraday else ts_to_iso_dates(times)[0]
        fired = self._firing(alert, now, float(closed.close[k]))
        return self._fired(new, now), fired.model_copy(
            update={"bar": bar, "earlier": len(hits) - 1}
        )

    # ------------------------------------------------------------------ watchers (NT2)

    def _symbols(self, alert: Alert, rule: WatcherRule) -> list[str]:
        return [alert.symbol] if rule.scope.single else self._scope(rule.scope)

    def _nightly(self, alert: Alert, now: float) -> tuple[list[str] | None, list[str]]:
        """The research members to check now (None: not now) and the notes. Once after each NYSE
        session, from Settings' ``research_at`` (Dates' zone) after its close, once 95% of the
        loaded members have its bar; a member still without it is left out and counted."""
        feed = self._research
        if feed is None or not feed.loaded():
            return None, ["Waits for the research universe: Load it in Sectors > Universe"]
        days, _, closes = nyse_hours()
        i = int(np.searchsorted(closes, now, side="right")) - 1
        if i < 0:
            return None, []
        hour, minute = map(int, self._notifications().research_at.split(":"))
        closed = datetime.fromtimestamp(float(closes[i]), self._zone())
        at = closed.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if at <= closed:
            at += timedelta(days=1)  # wall-clock days: right across a DST change
        if now < at.timestamp() or (alert.checked is not None and alert.checked >= at.timestamp()):
            return None, [] if alert.note is None else [alert.note]
        session = int(days[i])
        day = date(1970, 1, 1) + timedelta(days=session)
        fresh: list[str] = []
        stale = 0
        self._members = {info.symbol: info for info in feed.members(day)}  # their states are kept
        for info in self._members.values():
            frame = feed.daily(info, 1)
            if frame is None or len(frame) == 0:
                continue  # no bars yet: not counted
            if int(frame.time[-1]) // 86_400 >= session:
                fresh.append(info.symbol)
            else:
                stale += 1
        have = len(fresh) + stale
        if have == 0 or len(fresh) < MIN_COVERED * have:
            return None, [
                f"Waits for the research members' bars of {day.isoformat()}: "
                f"{fmt(len(fresh), 'count')} of {fmt(have, 'count')} in"
            ]
        notes = [f"{fmt(stale, 'count')} members without the bar of {day.isoformat()}: left out"]
        return fresh, notes if stale else []

    def _pairs(self, alerts: Iterable[Alert]) -> int:
        """The active watchers' watcher x symbol pairs (the research universe's not counted)."""
        pairs = 0
        for a in alerts:
            if a.active and isinstance(a.rule, WatcherRule) and not a.rule.scope.research:
                with suppress(ChartLabError):  # its watchlist was deleted: it watches nothing
                    pairs += len(self._symbols(a, a.rule))
        return pairs

    def _capped(self, held: Iterable[Alert], more: Sequence[Alert]) -> None:
        """Refuse ``more`` (added or resumed) when its watchers take the pairs over Settings' cap;
        a cap lowered under the pairs held refuses new pairs only (call with the lock held)."""
        cap = self._notifications().watcher_cap
        added = self._pairs(more)
        pairs = self._pairs(held) + added
        if added and pairs > cap:
            raise TooManyAlertsError(
                f"{fmt(pairs, 'count')} watcher x symbol pairs, over the cap of "
                f"{fmt(cap, 'count')}: narrow a scope or raise the cap in Settings > Notifications"
            )

    def _read(self, symbol: str, rule: WatcherRule, interval: Interval, limit: int) -> BarsResult:
        """A symbol's newest ``limit`` bars, read once a check for every watcher."""
        extended = (  # a scope's crypto or TASE symbol has none
            rule.extended
            and interval == rule.interval
            and self._bars.has_extended_hours(self._bars.resolve(symbol))
        )
        key = (symbol, interval, rule.adjusted, extended, limit)
        member = self._members.get(symbol) if rule.scope.research else None
        if member is not None:
            key = (f"research:{symbol}", *key[1:])
        if member is not None and key not in self._turn:
            self._turn[key] = self._member_bars(member, rule, limit)
        if key not in self._turn:
            self._turn[key] = self._bars.get_bars(
                symbol,
                interval,
                adjusted=rule.adjusted,
                extended=extended,
                limit=limit,
                positive=False,
            )
        return self._turn[key]

    def _member_bars(self, member: SymbolInfo, rule: WatcherRule, limit: int) -> BarsResult:
        """A research member's own daily bars, kept apart from the chart's."""
        frame = (self._research.daily(member, limit) if self._research else None) or (
            BarFrame.empty()
        )
        return BarsResult(
            symbol=member,
            interval=Interval.D1,
            adjusted=rule.adjusted,
            frame=dividend_adjust(frame) if rule.adjusted else frame,
            has_more_before=False,
            source="cache",
            stale=False,
        )

    def research_bars(self, symbol: str, rule: WatcherRule, limit: int) -> BarsResult | None:
        """The bars a research watcher's check reads ``symbol`` on (None: another watcher, or not a
        member: the chart's), for the Logic analyzer (LK9)."""
        if not rule.scope.research or self._research is None:
            return None
        member = self._research.info(symbol)
        return None if member is None else self._member_bars(member, rule, limit)

    def _picked(
        self, alert: Alert, rule: WatcherRule, now: float
    ) -> tuple[list[str] | None, list[str]]:
        """The symbols a watcher checks now (None: not now, research only) and the notes: the
        research members once a night, else its scope, cut at Settings' cap."""
        if rule.scope.research:
            return self._nightly(alert, now)
        try:
            symbols = self._symbols(alert, rule)
        except ChartLabError as e:  # its watchlist was deleted
            return [], [e.detail]
        cap = self._notifications().watcher_cap
        if len(symbols) <= cap:
            return symbols, []
        return symbols[:cap], [
            f"Checks the first {fmt(cap, 'count')} of {fmt(len(symbols), 'count')} symbols "
            "(Settings > Notifications' cap)"
        ]

    def _watcher_step(  # noqa: PLR0912, PLR0915 - the turn's loop and its notes
        self, alert: Alert, rule: WatcherRule, now: float
    ) -> tuple[Alert, list[Fired]]:
        """Each symbol's closed bars since it was checked (``app.analysis.watch``), within the
        check's budget; one firing a symbol at most (its newest edge, with the earlier ones
        counted)."""
        picked, notes = self._picked(alert, rule, now)
        if picked is None:
            note = "; ".join(notes) or None
            return (alert if note == alert.note else alert.model_copy(update={"note": note})), []
        symbols = picked
        # Bars closed by the time it was armed take the state; after it, they fire.
        cutoff = (alert.armed_at or alert.created_at) if alert.checked is None else now
        states = dict(alert.states)
        fired: list[Fired] = []
        whole, missing, gaps = True, 0, 0
        start = self._cursor.pop(alert.id, 0)  # out of budget last turn: on from there
        for i, symbol in enumerate(symbols[start:], start):
            if time.monotonic() > self._deadline:
                whole, self._cursor[alert.id] = False, i
                break
            if symbol in alert.paused_symbols:  # paused on the board (NT6): not checked
                self._board_paused(alert, rule, symbol)
                continue
            self._view = {}
            try:
                one = self._watch_one(alert, rule, symbol, states.get(symbol), cutoff, now)
            # the user's file failed: this watcher pauses, the others go on
            except StrategyFaultError as e:
                return alert.model_copy(update={"active": False, "note": f"{e}: paused"}), []
            except (ChartLabError, ValueError) as e:  # no bars for now: the next check tries
                logger.debug("Watcher %s: %s not checked: %s", alert.id, symbol, e)
                missing += 1
                self._board_row(alert, rule, symbol, None, None, now, getattr(e, "detail", str(e)))
                continue
            if one is None:
                continue
            state, firing, gap = one
            states[symbol] = state
            self._board_row(alert, rule, symbol, state, firing, now)
            gaps += gap
            if firing is not None:
                fired.append(firing)
        if whole:
            # a symbol that left the scope forgets its state
            kept = set(self._members) if rule.scope.research else set(symbols)
            states = {k: v for k, v in states.items() if k in kept}
            if self._board is not None:
                gone = (k for k in self._board.keys(alert.id) if k.split("|", 1)[1] not in kept)
                self._board_gone += gone
        else:
            self._more = True
        if missing:
            notes.append(f"{plural(missing, 'symbol')} without bars now")
        if gaps:
            notes.append(
                f"{plural(gaps, 'symbol')} missed more bars than a check reads: their state "
                "was taken without firing"
            )
        update: dict[str, object] = {"states": states, "note": "; ".join(notes) or None}
        if whole:
            update["checked"] = int(now)
        if fired:
            update |= {"fired": alert.fired + len(fired), "fired_at": now}
        new = alert.model_copy(update=update)
        return (alert, []) if new == alert else (new, fired)

    # ------------------------------------------------------------ the live board (NT6)

    def _needs_row(self, alert_id: str, symbol: str) -> bool:
        """Whether a check without a new bar still writes the row: none held, a failed read's, or
        one stored before LK8 (its conditions without their groups; a machine's may have none)."""
        if self._board is None:
            return False
        row = self._board.row(key_of(alert_id, symbol))
        old = row is not None and row.conditions != [] and row.groups == [] and row.machine is None
        return row is None or row.state == "no_data" or old

    def _rings(self, alert: Alert) -> bool:
        """Whether the watcher rings Telegram (its own switch, else its kind's), once a check."""
        if alert.telegram is not None:
            return alert.telegram
        if "watcher" not in self._ring:
            channels = self._notifications().channels
            self._ring["watcher"] = channels["watcher"].telegram if "watcher" in channels else True
        return self._ring["watcher"]

    def _next_check(self, rule: WatcherRule, info: SymbolInfo, bar: int) -> float | None:
        """When the symbol's next bar closes (the research universe's: its night's check)."""
        try:
            ends = next_close(info, rule.interval, bar)
        except (ChartLabError, ValueError, IndexError):
            return None
        if ends is None or not rule.scope.research:
            return ends
        return self._research_due(ends)

    def _research_due(self, close: float) -> float:
        """When the nightly check after the NYSE close ``close`` runs (Settings' research_at)."""
        hour, minute = map(int, self._notifications().research_at.split(":"))
        closed = datetime.fromtimestamp(close, self._zone())
        at = closed.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if at <= closed:
            at += timedelta(days=1)  # wall-clock days: right across a DST change
        return at.timestamp()

    def _board_row(
        self,
        alert: Alert,
        rule: WatcherRule,
        symbol: str,
        state: WatchState | None,
        firing: Fired | None,
        now: float,
        reason: str | None = None,
    ) -> None:
        """Queue one symbol's board row from what its check read (``self._view``)."""
        if self._board is None:
            return
        view = self._view
        info = cast(SymbolInfo | None, view.get("info"))
        stands = cast(board_view.BoardRule, view.get("rule", board_view.BoardRule()))
        status, rearm = board_view.state_of(
            None if reason is not None else state,
            fired=firing is not None,
            trigger=alert.trigger,
            rearm_bars=rule.rearm_bars,
        )
        bar = cast(int | None, view.get("bar"))
        # A row read again on the bar it fired on (``_needs_row``) still says so.
        before = self._board.row(key_of(alert.id, symbol))
        if (
            status != "no_data"
            and before is not None
            and (before.state, before.bar) == ("fired", bar)
        ):
            status = "fired"
        closed_at = next_at = None
        if info is not None and bar is not None:
            times = np.array([bar], dtype=np.int64)
            closed_at = float(close_times(times, rule.interval, info)[0])
            next_at = self._next_check(rule, info, bar)
        self._board_rows.append(
            WatchRow(
                key=key_of(alert.id, symbol),
                alert_id=alert.id,
                title=alert.title,
                symbol=symbol,
                interval=rule.interval,
                research=rule.scope.research,
                strategy=rule.strategy is not None,
                machine=cast(MachineStands | None, view.get("machine")),
                state=status,
                rearm_in=rearm,
                hold_in=None
                if state is None or state.met
                else cast(int | None, view.get("hold_in")),
                cool=0 if state is None else state.cool,
                warming=bool(view.get("warming", False)),
                **dict(stands),
                bar=bar,
                closed_at=closed_at,
                close=cast(float | None, view.get("close")),
                decimals=None if info is None else info.decimals,
                checked_at=now,
                next_check=next_at,
                reason=reason,
                muted=symbol in alert.muted_symbols,
                telegram=self._rings(alert),
            )
        )

    def _board_paused(self, alert: Alert, rule: WatcherRule, symbol: str) -> None:
        """A paused symbol's row: its last one, marked paused."""
        if self._board is None:
            return
        held = self._board.row(key_of(alert.id, symbol))
        if held is None:
            held = WatchRow(
                key=key_of(alert.id, symbol), alert_id=alert.id, title=alert.title,
                symbol=symbol, interval=rule.interval, research=rule.scope.research,
                strategy=rule.strategy is not None, state="paused", telegram=self._rings(alert),
            )  # fmt: skip
        update = {"paused": True, "state": "paused", "muted": symbol in alert.muted_symbols}
        self._board_rows.append(held.model_copy(update=update))

    def _sector_of(self, info: SymbolInfo) -> int:
        """The ``sector`` field's index: a research member's own, else the trading universe's."""
        if info.symbol in self._members and info.sector in self._sectors:
            return self._sectors.index(info.sector)
        return self._sector(info.symbol)

    def _watch_one(  # noqa: PLR0911, PLR0915 - the rows' check, then its follow-ups' exits
        self,
        alert: Alert,
        rule: WatcherRule,
        symbol: str,
        state: WatchState | None,
        cutoff: float,
        now: float,
        gap: bool | None = None,
    ) -> tuple[WatchState, Fired | None, bool] | None:
        """One symbol: its new state, its firing and whether a gap was longer than the bars read
        (None: no new closed bar). ``gap`` is given when it is read once more, on
        :data:`HISTORY_BARS`: a state machine that the bars of a check do not tell."""
        history = gap is not None
        module = None if rule.strategy is None else self._module(rule.strategy)
        plan = self._exit_plan(alert)
        found = None if plan is None else exit_filters(plan)
        try:
            exit_exprs = {} if found is None else expressions(found, rule.interval)
        except ExpressionError as e:  # Settings' plan is not read on this interval: no exit
            logger.warning("Watcher %s: its follow-ups' exit is not read: %s", alert.id, e.detail)
            plan = found = None
            exit_exprs = {}
        reads = [max(x.lookback, yearly(rule.interval, x.indicators)) for x in exit_exprs.values()]
        back = max([rule.lookback(), *reads])
        # a strategy's own look-back (SPEC["lookback"]), else NT2's cap
        tail = tail_bars(back) if module is None else module.lookback or MAX_TAIL
        machine = None if rule.machine is None else compiled(rule.machine, rule.interval)
        if machine is not None:
            tail = HISTORY_BARS if history else max(tail, machine_watch.tail(machine))
        result = self._read(symbol, rule, rule.interval, tail + CATCH_UP_BARS)
        info = result.symbol
        at = last_closed(result.frame.time, rule.interval, info, datetime.fromtimestamp(now, UTC))
        fresh = at >= 0 and (state is None or int(result.frame.time[at]) > state.checked)
        # no new bar: computed once more only for a board row not held yet (NT6), never fired
        if not fresh and (at < 0 or state is None or not self._needs_row(alert.id, symbol)):
            return None
        closed = result.frame.take(slice(0, at + 1))
        times = closed.time
        self._view = {"info": info, "bar": int(times[-1]), "close": float(closed.close[-1])}
        gap = gap or (not history and state is not None and state.checked < int(times[0]))
        trigger = cast(WatchTrigger, alert.trigger)  # never once (AlertIn's validator)

        def first_new(start: WatchState | None) -> int:
            """The first bar that may fire: after the last one checked; for a new state, after
            ``cutoff``; none after a gap."""
            if gap:
                return len(times)
            if start is not None:
                return int(np.searchsorted(times, start.checked, side="right"))
            ends = close_times(times, rule.interval, info)
            return int(np.searchsorted(ends, cutoff, side="right"))

        def advance(
            v: npt.NDArray[np.int8], start: WatchState | None
        ) -> tuple[WatchState, list[int]]:
            """The state machine over the new bars; a new state (or one back from a gap) is
            history's, which never fires. The indices into ``times`` that fire."""

            held = holding(v, rule.hold_bars)
            k0 = first_new(start)

            def run(part: slice, at: WatchState, fire: bool) -> tuple[WatchState, list[int]]:
                return step(
                    v[part],
                    at,
                    hold=held[part],
                    trigger=trigger,
                    rearm_bars=rule.rearm_bars,
                    cooldown=rule.cooldown,
                    fire=fire,
                )

            if start is None or gap:
                start, _ = run(slice(0, k0), WatchState(checked=0), False)
            new, fires = run(slice(k0, None), start, True)
            return new.model_copy(update={"checked": int(times[-1])}), [k0 + k for k in fires]

        if not fresh and module is not None:
            assert state is not None  # noqa: S101 - fresh otherwise
            return state, None, False
        if module is not None:
            assert rule.strategy is not None  # noqa: S101 - module is its file
            return self._strategy_one(
                alert, rule.strategy, module, closed, info, state, advance, now
            )
        specs, params = rule_params(rule.filters)

        def context(interval: Interval) -> BarFrame:  # an indicator's own, longer interval
            own = list(zip(specs, params, strict=True))
            read = {i for s, p in own for i in computed(s.id, p)}
            n = tail_bars(max(yearly(interval, read), *(s.warmup(p) + 1 for s, p in own)))
            frame = self._read(info.symbol, rule, interval, n).frame
            return frame.take(close_times(frame.time, interval, info) <= now)

        source = IndicatorSource(
            closed,
            rule.interval,
            context,
            [ind.interval for ind in rule.filters.indicators if ind.interval is not None],
            info,
            lambda other, iv: self._read(other, rule, iv, tail).frame,  # benchmarks
        )
        with np.errstate(all="ignore"):
            closes = close_times(closed.time, rule.interval, info)
            inputs = rule_inputs(
                rule.filters, closed, rule.interval, info, source, closes, now,
                self._sector_of(info),
            )  # fmt: skip
            exits = None if plan is None else (plan.side, found, exit_exprs)
            if machine is not None:
                whole = len(result.frame) < tail + CATCH_UP_BARS
                track = machine_watch.walk(machine, inputs.ctx, state, whole=whole)
                if fresh and not (whole or history) and track.states[-1] == machine_watch.UNKNOWN:
                    key = (alert.id, symbol)  # new here, back from a gap, or saved as not known
                    if state is None or gap or key not in self._asked:
                        self._asked.add(key)
                        return self._watch_one(alert, rule, symbol, state, cutoff, now, gap)
                return self._machine_one(
                    alert, machine, track, inputs, info, state, exits,
                    first_new(state) if fresh else None, gap, now,
                )  # fmt: skip
            held: list[npt.NDArray[np.int8]] = []
            v = verdicts(rule.filters.groups, closed, inputs.outputs, held)
            if self._board is not None:  # the live board's row (NT6), never failing the watcher
                try:
                    stands = board_view.read_rule(
                        rule.filters, inputs, closed, rule.interval, held,
                        atr=lambda: self._atr14(rule, closed, info),
                        decimals=info.decimals, sectors=self._sectors,
                    )  # fmt: skip
                    self._view |= {
                        "rule": stands,
                        "warming": int(v[-1]) == UNDECIDED,
                        "hold_in": bars_short(v, rule.hold_bars),
                    }
                except Exception:
                    logger.exception("Watcher %s: %s's board row failed", alert.id, symbol)
            if not fresh:
                assert state is not None  # noqa: S101 - fresh otherwise
                return state, None, False
            self._rule_exits(alert, info, inputs, exits, lambda: v == FALSE)
        state, fires = advance(v, state)
        if not fires:
            return state, None, gap
        k = fires[-1]
        values = describe(
            rule.filters,
            specs,
            params,
            closed,
            inputs.outputs,
            k,
            decimals=info.decimals,
            sectors=self._sectors,
            expressions=inputs.exprs,
        )
        fired = self._watch_fired(alert, rule, closed, info, k, len(fires), values, now)
        return state, fired, gap

    def _machine_one(
        self,
        alert: Alert,
        machine: Machine,
        track: machine_watch.Track,
        inputs: RuleInputs,
        info: SymbolInfo,
        state: WatchState | None,
        exits: Exits | None,
        first: int | None,
        gap: bool,
        now: float,
    ) -> tuple[WatchState, Fired | None, bool]:
        """A state machine's check (LK14): ``first`` is the first bar that may fire (None: no new
        bar, read again for the board); ``gap``: more bars were missed than a check reads."""
        rule, closed = cast(WatcherRule, alert.rule), inputs.ctx.frame
        if self._board is not None:  # never failing the watcher
            try:
                stands, moves = machine_watch.stands(
                    machine, inputs.ctx, track, rule.interval,
                    atr=lambda: self._atr14(rule, closed, info), decimals=info.decimals,
                )  # fmt: skip
                self._view |= {"rule": moves, "machine": stands}
            except Exception:
                logger.exception("Watcher %s: %s's board row failed", alert.id, info.symbol)
        if first is None:
            assert state is not None  # noqa: S101 - fresh otherwise
            return state, None, False
        self._rule_exits(
            alert, info, inputs, exits, lambda: machine_watch.left_ringing(machine, track),
            known=int(np.count_nonzero(track.states == machine_watch.UNKNOWN)),
        )  # fmt: skip
        state = machine_watch.kept(machine, track, closed)
        rung = machine_watch.rings(machine, track, first)
        if not rung:
            return state, None, gap
        values = machine_watch.told(machine, track, rung[-1], info.decimals)
        at = track.steps[rung[-1]].at
        return state, self._watch_fired(alert, rule, closed, info, at, len(rung), values, now), gap

    def _atr14(self, rule: WatcherRule, closed: BarFrame, info: SymbolInfo) -> float:
        """ATR 14 at the last bar, once a check for every watcher of the symbol, on its own tail
        (twenty lengths: the seed forgotten, as NT2's tail)."""
        key = (
            info.symbol, rule.interval, rule.adjusted, rule.extended,
            rule.scope.research, int(closed.time[-1]),
        )  # fmt: skip
        if key not in self._atr:
            spec = get_spec("atr")
            params = dict(resolve_params(spec, {}))
            part = closed.take(slice(-tail_bars(spec.warmup(params) + 1), None))
            self._atr[key] = float(spec.run(part, params)["atr"][-1])
        return self._atr[key]

    def _rule_exits(
        self,
        alert: Alert,
        info: SymbolInfo,
        inputs: RuleInputs,
        exits: Exits | None,
        over: Callable[[], npt.NDArray[np.bool_]],
        known: int = 0,
    ) -> None:
        """A watcher's follow-ups' exit condition (NT4), never failing the watcher: their plan's
        expression, else ``over`` (the rule no longer holds; from bar ``known`` on)."""
        if exits is None:
            return
        side, found, exprs = exits
        try:
            if found is None:
                flags = over()
            else:
                *outputs, fields = inputs.outputs
                out = [*outputs, Values(fields, exprs, inputs.ctx)]
                flags, known = verdicts(found.groups, inputs.ctx.frame, out) == TRUE, 0
            self._exits(alert.id, info.symbol, inputs.ctx.frame.time, {side: flags}, known)
        except Exception:
            logger.exception("Watcher %s: its follow-ups' exit failed", alert.id)

    def _exit_plan(self, alert: Alert) -> FollowUpPlan | None:
        """A rows watcher's follow-up plan when it has an exit condition (NT4)."""
        if self._follow is None:
            return None
        plan = plan_of(alert, self._notifications().follow_up)
        return plan if plan is not None and plan.exit != "none" else None

    def _exits(
        self,
        alert_id: str,
        symbol: str,
        times: npt.NDArray[np.int64],
        flags: Mapping[str, npt.NDArray[np.bool_]],
        known: int = 0,
    ) -> None:
        """Hand a watcher's exit condition to the follow-ups, never failing the watcher."""
        if self._follow is not None:
            try:
                self._follow.exits(alert_id, symbol, times, flags, known)
            except Exception:
                logger.exception("Handing watcher %s's exits to the follow-ups failed", alert_id)

    def _watch_fired(
        self,
        alert: Alert,
        rule: WatcherRule,
        closed: BarFrame,
        info: SymbolInfo,
        k: int,
        count: int,
        values: str,
        now: float,
    ) -> Fired:
        """A watcher's firing on bar ``k`` (``count`` edges since the last check)."""
        times = closed.time
        bar = int(times[k]) if rule.interval.is_intraday else ts_to_iso_dates(times[k : k + 1])[0]
        ends_k = int(close_times(times[k : k + 1], rule.interval, info)[0])
        return self._firing(alert, now, float(closed.close[k])).model_copy(
            update={
                "symbol": info.symbol,
                "title": f"{alert.title}: {values}",
                "bar": bar,
                "earlier": count - 1,
                "late": ends_k < self._started,
            }
        )

    # ------------------------------------------------------------ a Python strategy (NT3)

    def _module(self, strategy: WatchStrategy) -> PythonModule:
        """The watcher's strategy file (a ``StrategyFaultError`` when it cannot be read)."""
        if self._strategies is None:
            raise StrategyFaultError("Python strategies are not available here")
        try:
            return self._strategies.load(strategy.name)
        except ChartLabError as e:
            raise StrategyFaultError(e.detail) from None

    def _strategy_signals(
        self, strategy: WatchStrategy, module: PythonModule, source: IndicatorSource
    ) -> Signals:
        """Its signals on ``source``'s bars; the lookahead check again when the file changed
        since it last passed. A fault in the file, or a run over ``RUN_BUDGET_S``, is a
        ``StrategyFaultError``."""
        mtime = module.path.stat().st_mtime_ns
        once = self._checked_files.get(module.path) == mtime
        n = len(source.frame)
        # the lookahead check runs it again on each prefix: one run's worth of bars each time
        runs = 1.0 if once or n == 0 else 1 + sum(prefix_cuts(n)) / n
        began = time.monotonic()
        try:
            if once:
                signals = signals_once(module, strategy.params, source)
            else:
                signals = python_signals(module, strategy.params, source)
                self._checked_files[module.path] = mtime
        except (PythonStrategyError, StrategyLookaheadError, InvalidParamsError) as e:
            raise StrategyFaultError(e.detail) from None
        took = (time.monotonic() - began) / runs
        if took > RUN_BUDGET_S:
            raise StrategyFaultError(
                f"strategies/{module.name}.py took {fmt(took, 'number')} s on one symbol, more "
                f"than the {fmt(RUN_BUDGET_S, 'number')} s a check allows"
            )
        return signals

    @staticmethod
    def _strategy_source(
        rule: WatcherRule, frame: BarFrame, info: SymbolInfo, read: Callable[[Interval], BarFrame]
    ) -> IndicatorSource:
        """A strategy file's bars, and ``read``'s bars of a longer interval it reads
        (``ind("sma", interval="1W", ...)``, as in the backtester); none for the research
        universe, whose members have daily bars only."""
        allowed = [] if rule.scope.research else [
            iv for iv in HIGHER_INTERVALS if longer(iv, rule.interval)
        ]  # fmt: skip
        return IndicatorSource(frame, rule.interval, read, allowed, info)

    def _strategy_one(
        self,
        alert: Alert,
        strategy: WatchStrategy,
        module: PythonModule,
        closed: BarFrame,
        info: SymbolInfo,
        state: WatchState | None,
        advance: Callable[[npt.NDArray[np.int8], WatchState | None], tuple[WatchState, list[int]]],
        now: float,
    ) -> tuple[WatchState, Fired | None, bool]:
        rule = cast(WatcherRule, alert.rule)

        def read(interval: Interval) -> BarFrame:  # a longer interval's closed bars
            bars = self._read(info.symbol, rule, interval, MAX_TAIL).frame
            return bars.take(close_times(bars.time, interval, info) <= now)

        source = self._strategy_source(rule, closed, info, read)
        signals = self._strategy_signals(strategy, module, source)
        sides = ("long", "short") if strategy.side == "both" else (strategy.side,)
        short = state if strategy.side != "both" or state is None else state.short
        held = {"long": state, "short": short}
        new: dict[str, WatchState] = {}
        fired: dict[str, list[int]] = {}
        for side in sides:
            entry = signals.long_entry if side == "long" else signals.short_entry
            new[side], fired[side] = advance(entry.astype(np.int8), held[side])
        exits = {"long": signals.long_exit, "short": signals.short_exit}
        if plan_of(alert, self._notifications().follow_up) is not None:
            self._exits(alert.id, info.symbol, closed.time, {s: exits[s] for s in sides})
        first = new[sides[0]]
        if strategy.side == "both":
            first = first.model_copy(update={"short": new["short"]})
        gap = state is not None and state.checked < int(closed.time[0])
        newest = max((f[-1] for f in fired.values() if f), default=None)
        if newest is None:
            return first, None, gap
        lines = [f"{s} entry rule met" for s in sides if fired[s] and fired[s][-1] == newest]
        self._sides[(alert.id, info.symbol)] = tuple(
            s for s in sides if fired[s] and fired[s][-1] == newest
        )
        count = len({k for f in fired.values() for k in f})  # bars, not sides
        message = "\n".join(lines)  # both sides on one bar: two lines of one message
        return first, self._watch_fired(alert, rule, closed, info, newest, count, message, now), gap

    def check_strategy(self, rule: WatcherRule, symbol: str | None) -> None:
        """At save: the file loads, its parameters are its own, and (given a symbol to read) no
        signal changes when later bars arrive. An ``AlertRuleError`` says why not."""
        assert rule.strategy is not None  # noqa: S101 - called for a strategy watcher
        try:
            module = self._module(rule.strategy)
            if symbol is None:
                resolve_values(module.name, module.params, rule.strategy.params)
                return

            # read here, not through the check's cache: this is the request's thread
            def bars(interval: Interval, limit: int = MAX_TAIL) -> BarFrame:
                return self._bars.get_bars(
                    symbol,
                    interval,
                    adjusted=rule.adjusted,
                    extended=extended and interval == rule.interval,
                    limit=limit,
                    positive=False,
                ).frame

            try:
                info = self._bars.resolve(symbol)
                extended = rule.extended and self._bars.has_extended_hours(info)  # as _read
                frame = bars(rule.interval, module.lookback or MAX_TAIL)
            except ChartLabError:  # no bars to check it on now: the first check does
                resolve_values(module.name, module.params, rule.strategy.params)
                return
            source = self._strategy_source(rule, frame, info, bars)
            self._checked_files.pop(module.path, None)  # check it now, whatever ran before
            self._strategy_signals(rule.strategy, module, source)
        except (StrategyFaultError, InvalidParamsError) as e:
            raise AlertRuleError(
                str(e) if isinstance(e, StrategyFaultError) else e.detail
            ) from None

    def follow(self, symbol: str) -> None:
        """``symbol``'s drawings were saved: check its drawing alerts now (a move arms them
        afresh, a deletion pauses them, a drawing back, or an expired line moved, resumes them)."""
        with self._lock:
            mine = [
                a
                for a in self._alerts.values()
                if a.symbol == symbol and isinstance(a.rule, DrawingRule)
            ]
        if not mine:
            return
        present = {d.id: d for d in self._drawings(symbol)}
        for alert in mine:
            rule = cast(DrawingRule, alert.rule)
            drawing = present.get(rule.drawing_id)
            if alert.active:
                self._tell(self._apply(alert, self._clock()))
            # Paused by the server (a note says why; a user's pause has none): resumed when its
            # drawing is back, or moved (out of an end, or of a shape it could not follow).
            elif (
                drawing is not None
                and alert.note is not None
                and (alert.note == GONE or _digest(drawing) != rule.seen)
            ):
                with self._lock:
                    if self._alerts.get(alert.id) is not alert:
                        continue
                    self._alerts[alert.id] = alert.model_copy(update={"expired": False})
                with suppress(AlertNotFoundError):  # deleted meanwhile
                    self.set_active(alert.id, True)

    def _drawing(self, symbol: str, drawing_id: str) -> Drawing | None:
        return next((d for d in self._drawings(symbol) if d.id == drawing_id), None)

    def _line_frame(self, info: SymbolInfo, rule: DrawingRule, drawing: Drawing) -> BarFrame:
        """The bars that place a drawing's line (the chart's interval and hours), from a week
        before its first anchor, so the window never slides past an anchor (its index would
        move); read again at most every ``LINE_BARS_S`` (a live alert is checked up to once a
        second), and held no longer."""
        first = min(p.time for p in drawing.points)
        start = datetime.fromtimestamp(first, UTC).date() - LINE_LEAD
        key, now = (info.symbol, rule.interval, rule.extended, start), self._clock()
        held = self._line_bars.get(key)
        if held is None or not 0 <= now - held[0] < LINE_BARS_S:
            frame = self._bars.get_bars(
                info.symbol,
                rule.interval,
                adjusted=False,
                extended=rule.extended,
                start=start,
                limit=LINE_BARS_MAX,
                positive=False,
            ).frame
            held = (now, frame)
            # Only bars read within LINE_BARS_S stay: a moved anchor's or a gone drawing's go.
            fresh = {k: v for k, v in self._line_bars.items() if 0 <= now - v[0] < LINE_BARS_S}
            self._line_bars = {**fresh, key: held}
        return held[1]

    def _shape(
        self, drawing: Drawing, frame: BarFrame, rule: DrawingRule
    ) -> drawing_line.Line | drawing_line.Zone:
        points = [(p.time, p.price) for p in drawing.points]
        return drawing_line.shape(
            drawing.type, points, frame.time.astype(np.float64), log=rule.log, edge=rule.edge
        )

    def _check_drawing(
        self, info: SymbolInfo, rule: DrawingRule, trigger: Trigger, *, active: bool
    ) -> bool:
        """A new drawing alert's rule against its drawing (refused now, not ignored later);
        whether its line has ended (refused for an active alert, kept for a paused one put back)."""
        drawing = self._drawing(info.symbol, rule.drawing_id)
        if drawing is None:
            raise AlertRuleError(f"No drawing {rule.drawing_id} on {info.display}: save it first")
        channel, zone = drawing.type == "parallel_channel", drawing.type == "rectangle"
        if channel != (rule.edge is not None):
            raise AlertRuleError(
                "Pick the channel's upper or lower edge" if channel else "Only a channel has edges"
            )
        if zone != (rule.direction in ZONING):
            raise AlertRuleError(
                "A rectangle rings on Entering, Exiting or either"
                if zone
                else "A line rings on its crossing (up, down or either)"
            )
        if zone and trigger == "rearm":
            raise AlertRuleError("A rectangle rings once or every time: rearm is for lines")
        frame = self._line_frame(info, rule, drawing)
        try:
            line = self._shape(drawing, frame, rule)
        except drawing_line.ShapeError as e:
            raise AlertRuleError(str(e)) from None
        times = frame.time.astype(np.float64)
        ended = line.status(drawing_line.bar_of(times, self._clock(), rule.interval)) == "ended"
        if ended and active:
            day = _day(info, rule, _span_time(drawing, last=True))
            raise AlertRuleError(f"The {_label(drawing)} ended on {day}: move its end or use a ray")
        return ended

    def _drawing_step(  # noqa: PLR0911, PLR0912 - read, then one outcome a branch
        self, alert: Alert, rule: DrawingRule, now: float, cooldown_s: float
    ) -> tuple[Alert, Fired | None]:
        """A drawing alert's check (module docstring)."""
        try:
            info = self._bars.resolve(alert.symbol)
            drawing = self._drawing(info.symbol, rule.drawing_id)
            if drawing is None:
                return _paused(alert, GONE), None
            seen = _digest(drawing)
            armed = rule.model_copy(update={"seen": seen})
            frame = self._line_frame(info, rule, drawing)
            try:
                line = self._shape(drawing, frame, rule)
            except drawing_line.ShapeError as e:  # moved into a line it cannot follow
                return _paused(alert.model_copy(update={"rule": armed}), str(e)), None
            stamp: int | None = None
            bar: str | int | None = None
            if rule.close:
                k = last_closed(frame.time, rule.interval, info, datetime.fromtimestamp(now, UTC))
                if k < 0:
                    return alert, None
                stamp, price = int(frame.time[k]), float(frame.close[k])
                if seen == rule.seen and alert.checked is not None and stamp <= alert.checked:
                    return alert, None
                x = float(k)
                bar = (
                    stamp
                    if rule.interval.is_intraday
                    else ts_to_iso_dates(frame.time[k : k + 1])[0]
                )
            else:
                found = self._price(info.symbol)
                if found is None:
                    return alert, None
                price = found
                x = float(drawing_line.bar_of(frame.time.astype(np.float64), now, rule.interval))
        except ChartLabError as e:  # no bars, or a symbol gone: said, and tried again next check
            note = f"Not checked: {e}"
            return (alert if alert.note == note else alert.model_copy(update={"note": note})), None
        status = line.status(x)
        if status == "ended":
            note = (
                f"The {_label(drawing)} ended on {_day(info, rule, _span_time(drawing, last=True))}"
            )
            update = {"active": False, "expired": True, "side": None, "note": note, "rule": armed}
            return alert.model_copy(update=update), None
        if status == "before":
            note = f"Starts on {_day(info, rule, _span_time(drawing, last=False))}"
            if alert.note == note and alert.side is None and rule.seen == seen:
                return alert, None
            return alert.model_copy(update={"side": None, "note": note, "rule": armed}), None
        level: float | None = None
        if isinstance(line, drawing_line.Zone):
            side: Side = "inside" if line.inside(price) else "outside"
        else:
            level = float(line.price(x))
            side = side_of(price, level)
        tick = {} if stamp is None else {"checked": stamp}
        if seen != rule.seen or alert.side is None:  # armed afresh: history and moves never fire
            update = {"side": side, "note": None, "disarmed": False, "rule": armed, **tick}
            return alert.model_copy(update=update), None
        if alert.disarmed and level is not None:
            return _rearmed(alert, level, price).model_copy(update=tick), None
        if side == alert.side:
            return (alert.model_copy(update=tick) if tick else alert), None
        new = alert.model_copy(update={"side": side, "note": None, **tick})
        cooling = stamp is None and alert.fired_at is not None and now - alert.fired_at < cooldown_s
        if cooling or not _crossed(rule.direction, alert.side, side):
            return new, None
        fired = self._firing(alert, now, price).model_copy(update={"bar": bar})
        return self._fired(new, now), fired

    def _price(self, symbol: str) -> float | None:
        """The latest price (module docstring); None when there is none (extended hours)."""
        info = self._bars.resolve(symbol)
        if self._live is not None and live_priced(info):  # its live prices only (module docstring)
            ticks = self._live.since(0, [info.symbol])[1]
            return ticks[0].price if ticks and ticks[0].regular else None
        try:
            frame = self._bars.get_bars(
                info.symbol, Interval.MIN1, adjusted=False, limit=1, positive=False
            ).frame
        except ChartLabError:  # no minute bars (a synthetic symbol): the last daily close
            return self._bars.quote(info.symbol).last
        return float(frame.close[-1]) if len(frame) else None

    def _rule_bars(
        self,
        symbol: str,
        rule: IndicatorRule,
        limit: int = 5000,
        interval: Interval | None = None,
    ) -> BarsResult:
        """The rule's series on its interval, or on ``interval`` (a longer one's bars: regular
        hours, as only 1m to 30m have extended ones)."""
        return self._bars.get_bars(
            symbol,
            interval or rule.interval,
            adjusted=rule.adjusted,
            transform=rule.transform,
            extended=rule.extended and interval in (None, rule.interval),
            limit=limit,
            positive=False,  # an alert on a spread at or below zero too (LP7)
        )

    @staticmethod
    def _fired(alert: Alert, now: float) -> Alert:
        return alert.model_copy(
            update={
                "fired": alert.fired + 1,
                "fired_at": now,
                "active": alert.trigger != "once",
                "disarmed": alert.trigger == "rearm",
            }
        )

    @staticmethod
    def _firing(alert: Alert, now: float, price: float | None) -> Fired:
        return Fired(
            seq=0, alert_id=alert.id, symbol=alert.symbol, title=alert.title, time=now, price=price
        )

    def _get(self, alert_id: str) -> Alert:
        """The alert (call with the lock held)."""
        alert = self._alerts.get(alert_id)
        if alert is None:
            raise AlertNotFoundError(f"No alert {alert_id!r}: deleted meanwhile?")
        return alert

    def _save(self) -> None:
        """Store every alert and the log (call with the lock held)."""
        state = Alerts(alerts=list(self._alerts.values()), log=self._log, seq=self._seq)
        self._revision = self._store.put(DOCUMENT, self._revision, state.model_dump(mode="json"))[0]


ZONING: tuple[str, ...] = get_args(Zoning)


def _crossed(direction: Direction | Zoning, before: Side | None, after: Side) -> bool:
    """A line's crossing (``crossed``), or a rectangle's entering or exiting."""
    if direction in ZONING:
        return before not in (None, after) and (
            direction == "entering_or_exiting" or (direction == "entering") == (after == "inside")
        )
    return crossed(cast(Direction, direction), before, after)


def _digest(drawing: Drawing) -> str:
    """The drawing's anchors in a few characters: a change is a move."""
    text = repr([(p.time, p.price) for p in drawing.points])
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _label(drawing: Drawing) -> str:
    return drawing.type.replace("_", " ")


def _span_time(drawing: Drawing, *, last: bool) -> int:
    """The anchor time a line starts at (``last``: ends at)."""
    if drawing.type in ("ray", "horizontal_ray"):
        return drawing.points[0].time
    two = [p.time for p in drawing.points[:2]]
    return max(two) if last else min(two)


def _day(info: SymbolInfo, rule: DrawingRule, at: int) -> str:
    """An anchor's day, DD/MM/YYYY: a daily bar's date (UTC), an intraday bar's on the exchange."""
    zone = _zone(info) if rule.interval.is_intraday else UTC
    return datetime.fromtimestamp(at, zone).strftime("%d/%m/%Y")


def _paused(alert: Alert, note: str) -> Alert:
    if not alert.active and alert.note == note:
        return alert
    update = {"active": False, "side": None, "disarmed": False, "note": note}
    return alert.model_copy(update=update)


def _other(side: Side) -> Side:
    return "below" if side == "above" else "above"


def _zone(info: SymbolInfo) -> ZoneInfo:
    cal = calendar_for(info)
    return ZoneInfo("UTC" if cal == "always" else TIMEZONES.get(cal, TIMEZONES["nyse"]))


def _session_of(info: SymbolInfo, now: float) -> tuple[str, int, int] | None:
    """(the exchange's date, open, close) of the session on ``now``'s exchange date (before its
    open too); None on a day without one (a weekend, a holiday). The NYSE's, or a coin's UTC day."""
    _, opens, closes = utc_days() if info.never_closes else nyse_hours()
    today = trading_day(info, now)
    i = int(np.searchsorted(opens, now, side="right"))
    for k in (i, i - 1):
        if 0 <= k < len(opens) and trading_day(info, float(opens[k])) == today:
            return today, int(opens[k]), int(closes[k])
    return None


def _due(rule: TimeRule | BellRule, info: SymbolInfo, day: str, opens: int, closes: int) -> float:
    """The instant (UTC s) a time or bell alert rings on the session of ``day`` (module
    docstring: an early close moves a time)."""
    if isinstance(rule, BellRule):
        return opens + rule.after_min * 60
    zone = _zone(info)
    on = date.fromisoformat(day)
    at = datetime.combine(on, clock_time(*parse_time(rule.at)), zone).timestamp()
    if info.never_closes:
        return at
    regular = datetime.combine(on, REGULAR_CLOSE, zone).timestamp()
    if closes >= regular:
        return at
    if rule.before_close and at > closes:
        return closes - (regular - at)
    return closes if closes < at <= regular else at


def _rearmed(alert: Alert, level: float, price: float) -> Alert:
    """A fired ``rearm`` alert, armed again once the price is back across the level by
    ``rearm_pct`` % (on the side it crossed from)."""
    up = alert.side == "above"  # the side it fired on
    # |level|: the band stays on the side it fired from for a line at or below zero (a spread's).
    back = level - abs(level) * alert.rearm_pct / 100 * (1 if up else -1)
    if (price <= back) if up else (price >= back):
        return alert.model_copy(update={"disarmed": False, "side": side_of(price, level)})
    return alert
