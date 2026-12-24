"""Alerts (G8): price crossings, closed-bar conditions, one firing each, state across restarts."""

from __future__ import annotations

import re
from collections.abc import Collection, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.analysis.transforms import Transform
from app.data.alerts import (
    Alert,
    AlertIn,
    AlertNotFoundError,
    AlertRuleError,
    AlertService,
    Fired,
    IndicatorRule,
    crossed,
    side_of,
    turn_s,
)
from app.data.bar_service import BarService, Quote
from app.data.live import LiveFeed, Tick
from app.errors import ChartLabError, IntervalUnavailableError
from app.models.bars import BarFrame, Interval
from app.models.settings import ALERT_COOLDOWN_S as COOLDOWN_S
from app.models.settings import ALERT_POLL_S as POLL_S
from app.models.settings import AlertSettings
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

from .factories import bars

INFO = SymbolInfo(
    symbol="AAA",
    display="AAA",
    name="Alpha",
    type="stock",
    group="",
    exchange="NYSE",
    timezone="America/New_York",
)
WEEK = [date(2026, 11, 16), date(2026, 11, 17), date(2026, 11, 18)]  # Monday to Wednesday


def ny(day: int, hour: int, minute: int = 0) -> float:
    """A November 2026 time in New York (EST: UTC-5), as epoch seconds."""
    return datetime(2026, 11, day, hour + 5, minute, tzinfo=UTC).timestamp()


@dataclass
class Result:
    frame: BarFrame
    symbol: SymbolInfo = INFO


@dataclass
class Bars:
    """A stand-in for ``BarService``: one symbol, its last price and its daily bars."""

    price: float | None = 100.0
    daily: BarFrame = field(default_factory=lambda: bars(WEEK, [10.0, 10.0, 10.0]))
    asked: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    broken: bool = False
    five: BarFrame | None = None  # the 5m bars (an ORB alert)
    weekly: BarFrame | None = None  # the 1W bars (an indicator on a longer interval, LP8)

    def resolve(self, symbol: str) -> SymbolInfo:
        if symbol.upper() != INFO.symbol:
            raise ChartLabError(f"unknown {symbol}")
        return INFO

    def get_bars(self, symbol: str, interval: Interval, **kwargs: Any) -> Result:
        if kwargs.get("extended"):
            raise IntervalUnavailableError("Extended hours are for 1m to 30m")
        if interval is Interval.MIN1:
            closes = [] if self.price is None else [self.price]
            return Result(bars([date(2026, 11, 18)][: len(closes)], closes))
        if interval is Interval.MIN5 and self.five is not None:
            return Result(self.five)
        if interval is Interval.W1 and self.weekly is not None:
            self.asked.append({"interval": interval, **kwargs})
            return Result(self.weekly)
        if self.broken:
            raise IndexError("a bug")
        self.asked.append(kwargs)
        return Result(self.daily)

    def quote(self, symbol: str) -> Quote:
        return Quote(symbol=INFO, last=self.price)


@dataclass
class Live:
    """A stand-in for ``LiveFeed``: the symbol's last trade."""

    tick: Tick | None = None
    watched: list[tuple[str, ...]] = field(default_factory=list[tuple[str, ...]])

    @contextmanager
    def subscribe(
        self, symbols: Sequence[str], listener: Any, *, background: bool = False
    ) -> Generator[None]:
        assert background  # the pages' symbols come first
        self.watched.append(tuple(symbols))
        yield

    def since(self, seq: int, symbols: Collection[str]) -> tuple[int, list[Tick], None]:
        return 0, [] if self.tick is None else [self.tick], None

    def polled(self) -> list[str]:
        return []


class Clock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def store(tmp_path: Path) -> DocumentStore:
    return DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError)


class Still(AlertService):
    """No thread: the test checks itself. One started with active alerts would start it as it is
    made, and check beside the test."""

    def _start(self) -> None:
        pass


def service(
    store: DocumentStore, data: Bars, clock: Clock, live: Live | None = None
) -> AlertService:
    return Still(store, cast("BarService", data), cast("LiveFeed | None", live), clock=clock)


def check(alerts: AlertService) -> None:
    alerts._check()  # pyright: ignore[reportPrivateUsage]  # one turn of the thread's loop


def price_alert(level: float, direction: str = "crossing", trigger: str = "once") -> AlertIn:
    return AlertIn.model_validate(
        {
            "symbol": "aaa",
            "title": f"AAA {direction} {level}",
            "trigger": trigger,
            "rule": {"kind": "price", "direction": direction, "level": level},
        }
    )


def rule_alert(condition: dict[str, Any], **extra: Any) -> AlertIn:
    return AlertIn.model_validate(
        {
            "symbol": "AAA",
            "title": "AAA rule",
            "rule": {"kind": "indicator", "interval": "1D", "condition": condition, **extra},
        }
    )


def test_a_crossing_is_a_price_on_the_other_side_of_the_level() -> None:
    assert side_of(105.0, 105.0) == "above"
    assert side_of(104.99, 105.0) == "below"
    assert crossed("crossing", "below", "above")
    assert crossed("crossing", "above", "below")
    assert crossed("crossing_up", "below", "above")
    assert not crossed("crossing_up", "above", "below")
    assert crossed("crossing_down", "above", "below")
    assert not crossed("crossing_down", "below", "above")
    assert not crossed("crossing", None, "above")  # the first price arms, never fires
    assert not crossed("crossing", "above", "above")


def test_a_price_alert_fires_once_on_its_crossing_then_pauses(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alert = alerts.create(price_alert(105.0, "crossing_up"))
    assert alert.symbol == "AAA"
    assert alert.side == "below"
    assert alert.active

    for price in (104.0, 106.0, 104.0, 107.0):
        data.price = price
        clock.now += POLL_S
        check(alerts)
    state = alerts.snapshot()
    assert [(f.seq, f.price, f.alert_id) for f in state.log] == [(1, 106.0, alert.id)]
    assert state.seq == 1
    (done,) = state.alerts
    assert not done.active
    assert done.fired == 1
    assert done.fired_at == ny(18, 10) + 2 * POLL_S


def test_a_direction_ignores_the_other_way(store: DocumentStore) -> None:
    data, clock = Bars(price=110.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alerts.create(price_alert(105.0, "crossing_up"))
    data.price = 100.0
    check(alerts)
    assert alerts.snapshot().log == []


def test_every_fires_on_each_crossing_at_most_once_a_minute(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alerts.create(price_alert(105.0, trigger="every"))
    for price, later in ((106.0, POLL_S), (104.0, POLL_S), (106.0, COOLDOWN_S), (104.0, POLL_S)):
        data.price = price
        clock.now += later
        check(alerts)
    # 106 fires; 104 a poll later is cooling; 106 over a minute after the first fires again; 104 a
    # poll later is cooling.
    assert [f.price for f in alerts.snapshot().log] == [106.0, 106.0]
    assert alerts.snapshot().alerts[0].active


def test_no_price_keeps_the_alert_unarmed(store: DocumentStore) -> None:
    data, clock = Bars(price=None), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alert = alerts.create(price_alert(105.0))
    assert alert.side is None
    data.price = 110.0  # the first price arms it
    check(alerts)
    assert alerts.snapshot().alerts[0].side == "above"
    assert alerts.snapshot().log == []


def test_a_one_minute_close_is_read_every_poll(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alerts.create(price_alert(105.0))
    check(alerts)
    data.price = 110.0
    clock.now += POLL_S - 1
    check(alerts)
    assert alerts.snapshot().log == []
    clock.now += 1
    check(alerts)
    assert [f.price for f in alerts.snapshot().log] == [110.0]


def test_a_streamed_symbol_reads_its_live_trades_only(store: DocumentStore) -> None:
    data, clock, live = Bars(price=100.0), Clock(ny(18, 10)), Live()
    alerts = service(store, data, clock, live)
    alert = alerts.create(price_alert(105.0))
    assert alert.side is None  # no live trade yet: the 1m close is not one
    check(alerts)
    assert live.watched == [("AAA",)]
    live.tick = Tick("AAA", clock.now, 110.0, regular=False, day="2026-01-01")  # after hours
    check(alerts)
    assert alerts.snapshot().alerts[0].side is None
    live.tick = Tick("AAA", clock.now, 104.0, regular=True, day="2026-01-01")
    check(alerts)  # on each wake, not each poll
    assert alerts.snapshot().alerts[0].side == "below"
    live.tick = Tick("AAA", clock.now + 1, 106.0, regular=True, day="2026-01-01")
    clock.now += 1
    check(alerts)
    assert [f.price for f in alerts.snapshot().log] == [106.0]


def test_a_paused_alert_is_restored_paused(store: DocumentStore) -> None:
    alerts = service(store, Bars(price=100.0), Clock(ny(18, 10)))
    alert = alerts.create(price_alert(105.0).model_copy(update={"active": False}))
    assert not alert.active
    assert alert.side is None


def test_a_failing_check_never_stops_the_others(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 17))
    alerts = service(store, data, clock)
    alerts.create(rule_alert({"left": {"price": "close"}, "op": "gt", "right": {"value": 1}}))
    alerts.create(price_alert(105.0))
    data.broken, data.price = True, 110.0
    check(alerts)
    assert [f.price for f in alerts.snapshot().log] == [110.0]


def test_a_stored_alert_no_longer_valid_is_dropped(store: DocumentStore) -> None:
    kept = Alert.model_validate({**price_alert(105.0).model_dump(), "id": "ok", "created_at": 1.0})
    stored = kept.model_dump(mode="json")
    store.put(
        "state", 0, {"alerts": [stored, {**stored, "id": "old", "trigger": "sometimes"}], "seq": 3}
    )
    alerts = service(store, Bars(), Clock(ny(18, 10)))
    assert [a.id for a in alerts.snapshot().alerts] == ["ok"]
    assert alerts.snapshot().seq == 3


def test_resumed_it_arms_afresh(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alert = alerts.create(price_alert(105.0))
    alerts.set_active(alert.id, False)
    data.price = 110.0  # crossed while paused
    check(alerts)
    resumed = alerts.set_active(alert.id, True)
    assert resumed.active
    assert resumed.side == "above"
    check(alerts)
    assert alerts.snapshot().log == []


def test_a_moved_alert_keeps_its_id_and_firings_and_never_fires_by_the_move(
    store: DocumentStore,
) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alert = alerts.create(price_alert(105.0, trigger="every"))
    data.price = 106.0
    check(alerts)  # it fired once: its cooldown is not the new level's
    clock.now += 1
    moved = alerts.update(alert.id, price_alert(110.0, trigger="every"))  # over the price now
    assert (moved.id, moved.created_at, moved.fired, moved.active) == (
        alert.id,
        alert.created_at,
        1,
        True,
    )
    assert (moved.title, moved.side) == ("AAA crossing 110.0", "below")
    clock.now += POLL_S
    check(alerts)
    assert len(alerts.snapshot().log) == 1  # the level crossed the price, not the price the level
    data.price = 111.0
    clock.now += POLL_S
    check(alerts)
    assert [(f.alert_id, f.price) for f in alerts.snapshot().log] == [
        (alert.id, 111.0),
        (alert.id, 106.0),
    ]


def test_a_rearming_alert_moved_while_it_waits_is_armed_at_its_new_level(
    store: DocumentStore,
) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alert = alerts.create(price_alert(105.0, trigger="rearm"))
    data.price = 106.0
    check(alerts)
    assert alerts.snapshot().alerts[0].disarmed
    assert not alerts.update(alert.id, price_alert(120.0, trigger="rearm")).disarmed


def test_an_alert_that_fired_or_was_paused_meanwhile_is_not_armed_by_a_change(
    store: DocumentStore,
) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alert = alerts.create(price_alert(105.0))
    data.price = 106.0
    check(alerts)
    with pytest.raises(AlertRuleError, match="resume it"):
        alerts.update(alert.id, price_alert(110.0))
    (now,) = alerts.snapshot().alerts
    assert (now.title, now.active) == (alert.title, False)


@pytest.mark.parametrize(
    ("level", "side", "rings"),
    [(105.0, "below", True), (107.0, "below", True), (99.0, None, False)],
)
def test_an_alert_changed_after_hours_still_fires_on_a_gap(
    store: DocumentStore, level: float, side: str | None, rings: bool
) -> None:
    data, clock, live = Bars(price=100.0), Clock(ny(18, 10)), Live()
    live.tick = Tick("AAA", clock.now, 100.0, regular=True, day="2026-01-01")
    alerts = service(store, data, clock, live)
    alert = alerts.create(price_alert(105.0))
    live.tick = Tick("AAA", clock.now, 100.0, regular=False, day="2026-01-01")
    # Past the last level toward the price the side is not known: a new alert's state.
    assert alerts.update(alert.id, price_alert(level)).side == side
    live.tick = Tick("AAA", clock.now + 1, 108.0, regular=True, day="2026-01-02")
    clock.now += POLL_S
    check(alerts)
    assert bool(alerts.snapshot().log) is rings


def test_only_a_price_alert_that_no_plan_made_is_changed(
    store: DocumentStore,
) -> None:
    alerts = service(store, Bars(price=100.0), Clock(ny(18, 10)))
    price = alerts.create(price_alert(105.0))
    rule = alerts.create(
        rule_alert({"left": {"price": "close"}, "op": "gt", "right": {"value": 1}})
    )
    plan = alerts.create(price_alert(90.0).model_copy(update={"plan": True}))
    for id_, body in (
        (rule.id, price_alert(1.0)),
        (price.id, AlertIn.model_validate(rule.model_dump(include=set(AlertIn.model_fields)))),
        (plan.id, price_alert(95.0)),
    ):
        with pytest.raises(AlertRuleError):
            alerts.update(id_, body)
    with pytest.raises(AlertNotFoundError):
        alerts.update("gone", price_alert(1.0))
    assert {a.id: a.title for a in alerts.snapshot().alerts} == {
        a.id: a.title for a in (price, rule, plan)
    }


def test_the_state_survives_a_restart_and_a_crossing_meanwhile_fires_once(
    store: DocumentStore, tmp_path: Path
) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    first = service(store, data, clock)
    fired = first.create(price_alert(105.0))
    armed = first.create(price_alert(120.0))
    data.price = 110.0
    check(first)  # the 105 alert fires and pauses
    first.stop()

    data.price = 125.0  # the app was closed while it crossed 120
    again = DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError)
    second = service(again, data, clock)
    check(second)
    check(second)
    state = second.snapshot()
    assert [(f.seq, f.alert_id) for f in state.log] == [(2, armed.id), (1, fired.id)]
    assert not any(a.active for a in state.alerts)


def test_delete_and_clear_log(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = service(store, data, clock)
    alert = alerts.create(price_alert(105.0))
    data.price = 110.0
    check(alerts)
    alerts.clear_log()
    assert alerts.snapshot().log == []
    assert alerts.snapshot().seq == 1
    alerts.delete(alert.id)
    assert alerts.snapshot().alerts == []
    with pytest.raises(AlertNotFoundError):
        alerts.delete(alert.id)
    with pytest.raises(AlertNotFoundError):
        alerts.set_active(alert.id, True)


def test_an_unknown_symbol_is_refused(store: DocumentStore) -> None:
    alerts = service(store, Bars(), Clock(ny(18, 10)))
    with pytest.raises(ChartLabError):
        alerts.create(price_alert(105.0).model_copy(update={"symbol": "ZZZ"}))
    assert alerts.snapshot().alerts == []


def test_an_indicator_alert_reads_closed_bars_only(store: DocumentStore) -> None:
    data, clock = Bars(), Clock(ny(18, 17))  # Wednesday after the close
    alerts = service(store, data, clock)
    alert = alerts.create(
        rule_alert(
            {"left": {"price": "close"}, "op": "crosses_above", "right": {"value": 11}},
            adjusted=False,
            transform="heikin_ashi",
        )
    )
    assert alert.checked == bars(WEEK[-1:], [0.0]).time[0]  # armed on Wednesday: no history
    series = {
        "adjusted": False,
        "transform": Transform.HEIKIN_ASHI,
        "extended": False,
        "positive": False,
    }
    assert data.asked[-1] == {**series, "limit": 5000}  # the chart's series

    data.daily = bars([*WEEK, date(2026, 11, 19)], [10.0, 10.0, 10.0, 12.0])
    clock.now = ny(19, 15, 59)  # Thursday's bar is still forming
    check(alerts)
    assert alerts.snapshot().log == []
    clock.now = ny(19, 16)  # and now it has closed
    check(alerts)
    (fired,) = alerts.snapshot().log
    assert (fired.bar, fired.price, fired.earlier) == ("2026-11-19", 12.0, 0)
    assert not alerts.snapshot().alerts[0].active


def test_an_indicator_alert_checks_each_bar_once(store: DocumentStore) -> None:
    data, clock = Bars(), Clock(ny(18, 17))
    alerts = service(store, data, clock)
    alerts.create(
        rule_alert(
            {"left": {"price": "close"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
            indicators=[{"id": "sma", "params": {"length": 2}}],
        ).model_copy(update={"trigger": "every"})
    )
    # Thursday and Friday closed above their 2-bar SMA while the app was closed.
    data.daily = bars([*WEEK, date(2026, 11, 19), date(2026, 11, 20)], [10, 10, 10, 12, 13])
    clock.now = ny(23, 9)  # the next Monday, before the open
    check(alerts)
    clock.now += 120  # nothing new closed since
    check(alerts)
    (fired,) = alerts.snapshot().log
    assert (fired.bar, fired.price, fired.earlier) == ("2026-11-20", 13.0, 1)
    assert alerts.snapshot().alerts[0].active  # `every` stays on


def test_an_alert_on_a_longer_intervals_indicator_fires_after_its_bar_closes(
    store: DocumentStore,
) -> None:
    """LP8: a daily close above the weekly SMA 1 (the close of the last week closed by then).
    Week 1's bar reaches the daily bars of week 2 only: Thursday's 12 fires nothing (no week has
    closed yet), Monday's 11 does, against week 1's close of 10."""
    week1 = [date(2026, 11, d) for d in (16, 17, 18, 19, 20)]
    monday = date(2026, 11, 23)
    data, clock = Bars(), Clock(ny(18, 17))  # Wednesday after the close
    data.daily = bars(week1[:3], [10.0] * 3)
    data.weekly = bars(week1[:1], [10.0])  # this week so far
    alerts = service(store, data, clock)
    alerts.create(
        rule_alert(
            {"left": {"price": "close"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
            indicators=[{"id": "sma", "params": {"length": 1}, "interval": "1W"}],
        ).model_copy(update={"trigger": "every"})
    )
    for day, closes in ((19, [10.0, 10.0, 10.0, 12.0]), (20, [10.0, 10.0, 10.0, 12.0, 10.0])):
        data.daily = bars(week1[: len(closes)], closes)
        data.weekly = bars(week1[:1], closes[-1:])
        clock.now = ny(day, 17)  # Thursday, then Friday, after the close
        check(alerts)
        assert alerts.snapshot().log == []
    data.daily = bars([*week1, monday], [10.0, 10.0, 10.0, 12.0, 10.0, 11.0])
    data.weekly = bars([week1[0], monday], [10.0, 11.0])
    clock.now = ny(23, 17)  # Monday after the close
    check(alerts)
    (fired,) = alerts.snapshot().log
    assert (fired.bar, fired.price) == ("2026-11-23", 11.0)
    weekly = [a for a in data.asked if a.get("interval") is Interval.W1]
    # The whole weekly history, as the chart reads it; regular hours.
    assert weekly[-1]["limit"] == 1_000_000_000
    assert weekly[-1]["extended"] is False


def test_an_indicator_interval_the_symbol_never_has_is_refused_at_creation(
    store: DocumentStore,
) -> None:
    """LP8: the longer interval's bars are asked for at creation too, not only the alert's."""

    class NoWeeks(Bars):
        def get_bars(self, symbol: str, interval: Interval, **kwargs: Any) -> Result:
            if interval is Interval.W1:
                raise IntervalUnavailableError("no weekly bars")
            return super().get_bars(symbol, interval, **kwargs)

    alerts = service(store, NoWeeks(), Clock(ny(18, 17)))
    rule = {"left": {"price": "close"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}}
    with pytest.raises(IntervalUnavailableError):
        alerts.create(rule_alert(rule, indicators=[{"id": "sma", "interval": "1W"}]))
    assert alerts.snapshot().alerts == []


def test_bars_the_symbol_never_has_are_refused_at_creation(store: DocumentStore) -> None:
    alerts = service(store, Bars(), Clock(ny(18, 17)))
    rule = {"left": {"price": "close"}, "op": "gt", "right": {"value": 1}}
    with pytest.raises(IntervalUnavailableError):
        alerts.create(rule_alert(rule, extended=True))
    assert alerts.snapshot().alerts == []


@pytest.mark.parametrize(
    ("condition", "extra", "message"),
    [
        (
            {"left": {"price": "close"}, "op": "gt", "right": {"value": 1}},
            {"interval": "5s"},
            "pick 1m or longer",
        ),
        ({"left": {"price": "close"}, "op": "eq", "right": {"value": 1}}, {}, "not one of"),
        (
            {"left": {"indicator": 0, "output": "ma"}, "op": "gt", "right": {"value": 1}},
            {},
            "out of range",
        ),
        (
            {"left": {"indicator": 0, "output": "nope"}, "op": "gt", "right": {"value": 1}},
            {"indicators": [{"id": "sma"}]},
            "no output 'nope'",
        ),
        (
            {"left": {"price": "close"}, "op": "gt", "right": {"value": 1}},
            {"indicators": [{"id": "sma", "interval": "1D"}]},
            "must be longer than the chart's 1D",
        ),
        (
            {"left": {"price": "close"}, "op": "gt", "right": {"value": 1}},
            {"indicators": [{"id": "vwap", "interval": "1W"}]},
            "cannot be computed on another interval",
        ),
        (
            {"left": {"price": "close"}, "op": "gt", "right": {"value": 1}},
            {"indicators": [{"id": "sma", "params": {"length": 0}}]},
            "indicators[0]",
        ),
    ],
)
def test_an_indicator_rule_is_checked(
    condition: dict[str, Any], extra: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValidationError, match=re.escape(message)):
        rule_alert(condition, **extra)


def test_the_stored_alert_round_trips() -> None:
    body = rule_alert({"left": {"price": "close"}, "op": "lt", "right": {"value": 5}})
    alert = Alert.model_validate({**body.model_dump(), "id": "x", "created_at": 1.0})
    assert isinstance(alert.rule, IndicatorRule)
    assert Alert.model_validate(alert.model_dump(mode="json")) == alert


# --- Settings > Alerts' timings (DEF8, ADR 0138) ------------------------------------------------


def test_the_cooldown_follows_settings_at_each_step(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    knobs = AlertSettings(cooldown_s=15)
    alerts = AlertService(
        store, cast("BarService", data), None, clock=clock, settings=lambda: knobs
    )
    alerts._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    alerts.create(price_alert(105.0, trigger="every"))
    for price in (106.0, 104.0, 106.0):
        data.price = price
        clock.now += POLL_S
        check(alerts)
    # 15 s of cooldown: each crossing a poll later fires (60 s, before DEF8, would not).
    assert [f.price for f in alerts.snapshot().log] == [106.0, 104.0, 106.0]
    knobs = AlertSettings(cooldown_s=600)  # read again at the next step
    data.price, clock.now = 104.0, clock.now + POLL_S
    check(alerts)
    data.price, clock.now = 106.0, clock.now + 2 * POLL_S
    check(alerts)
    assert len(alerts.snapshot().log) == 3


def test_a_slower_price_check_reads_prices_only_when_due(store: DocumentStore) -> None:
    """The thread wakes every 15 s for the clock; a 60 s price check still reads prices a minute
    apart (review of DEF8)."""
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = AlertService(
        store,
        cast("BarService", data),
        None,
        clock=clock,
        settings=lambda: AlertSettings(price_check_s=60),
    )
    alerts._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    alerts.create(price_alert(105.0))
    check(alerts)
    data.price = 106.0
    clock.now += 15
    check(alerts)
    assert alerts.snapshot().log == []  # not due yet
    clock.now += 45
    check(alerts)
    assert [f.price for f in alerts.snapshot().log] == [106.0]


def test_an_unreadable_settings_keeps_the_thread_on_the_defaults(
    store: DocumentStore, caplog: pytest.LogCaptureFixture
) -> None:
    def broken() -> AlertSettings:
        raise ChartLabError("app.db is locked")

    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    alerts = AlertService(store, cast("BarService", data), None, clock=clock, settings=broken)
    alerts._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    alerts.create(price_alert(105.0, trigger="every"))
    for price, later in ((106.0, POLL_S), (104.0, POLL_S), (106.0, POLL_S)):
        data.price = price
        clock.now += later
        check(alerts)
    assert [f.price for f in alerts.snapshot().log] == [106.0]  # the 60 s default cooldown
    assert "could not read Settings" in caplog.text


def test_the_thread_wakes_for_the_clock_and_the_indicators_whatever_the_price_check() -> None:
    """Review of DEF8: a 60 s price check left a time alert a minute late (marked late) and a
    30 s indicator check unmet."""
    assert turn_s(AlertSettings(price_check_s=60, indicator_check_s=300)) == 15
    assert turn_s(AlertSettings(price_check_s=60, indicator_check_s=30)) == 15
    assert turn_s(AlertSettings(price_check_s=5)) == 5


def test_a_check_reads_settings_once_however_many_alerts(store: DocumentStore) -> None:
    """Review of DEF8: Settings were read once per priced alert, under the lock."""
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    reads: list[int] = []

    def knobs() -> AlertSettings:
        reads.append(1)
        return AlertSettings()

    alerts = AlertService(store, cast("BarService", data), None, clock=clock, settings=knobs)
    alerts._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    for level in (105.0, 110.0, 120.0):
        alerts.create(price_alert(level, trigger="every"))
    data.price, clock.now = 125.0, clock.now + POLL_S
    reads.clear()
    check(alerts)
    assert len(alerts.snapshot().log) == 3
    assert len(reads) == 1


def test_each_check_hands_its_firings_to_the_notifications_and_a_failure_breaks_nothing(
    store: DocumentStore,
) -> None:
    """NT1 (ADR 0162): one call a check with the firings as logged (``seq``, ``kind``) and their
    alerts; a failing handover never stops the alerts."""
    data, clock = Bars(price=100.0), Clock(ny(18, 10))
    handed: list[list[tuple[int, str | None, str, bool | None]]] = []

    def notify(rang: Sequence[tuple[Fired, Alert]]) -> None:
        handed.append([(f.seq, f.kind, a.id, a.telegram) for f, a in rang])
        if len(handed) > 1:
            raise RuntimeError("the outbox is locked")

    alerts = AlertService(store, cast("BarService", data), None, clock=clock, notify=notify)
    alerts._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    up = alerts.create(price_alert(105.0, "crossing_up").model_copy(update={"telegram": False}))
    every = alerts.create(price_alert(103.0, "crossing_up", "every"))
    data.price = 106.0
    clock.now += POLL_S
    check(alerts)
    assert {s for s, _, _, _ in handed[0]} == {1, 2}
    assert {(k, a, t) for _, k, a, t in handed[0]} == {
        ("price", up.id, False),
        ("price", every.id, None),
    }
    data.price, clock.now = 100.0, clock.now + 120
    check(alerts)
    data.price, clock.now = 106.0, clock.now + 120
    check(alerts)  # the handover raises: the firing is logged all the same
    assert alerts.snapshot().seq == 3
    assert [f.kind for f in alerts.snapshot().log] == ["price"] * 3
