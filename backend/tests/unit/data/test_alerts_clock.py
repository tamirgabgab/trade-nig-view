"""Alerts on the clock and the plan (DT7, ADR 0127), on a fake clock: a time of day on trading
days (a weekend, a holiday, an early close), the opening bell, a late ring after a restart, the %
move once a day, re-arm, a dated alert (before, on and after its day), the ORB trigger, Alert my
plan, and a document stored before DT7."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from app.data.alerts import (
    MAX_ALERTS,
    AlertIn,
    AlertNotFoundError,
    AlertRuleError,
    AlertService,
    PlanAlertsIn,
    TooManyAlertsError,
)
from app.data.trading_calendar import nyse_hours
from app.errors import PairNotPositiveError
from app.models.bars import BarFrame, Interval
from app.models.settings import ALERT_COOLDOWN_S as COOLDOWN_S
from app.models.settings import ALERT_POLL_S as POLL_S
from app.storage.documents import DocumentStore

from .factories import bars
from .test_alerts import Bars, Clock, Result, check, ny, price_alert, service

NOV = [date(2026, 11, d) for d in (16, 17, 18, 19)]  # Monday to Thursday


@pytest.fixture
def store(tmp_path: Path) -> DocumentStore:
    return DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError)


def alert(rule: dict[str, Any], **extra: Any) -> AlertIn:
    return AlertIn.model_validate({"symbol": "AAA", "title": "AAA", "rule": rule, **extra})


def rings(alerts: AlertService) -> list[tuple[float | None, bool]]:
    """The log, oldest first: (due, late) of each firing."""
    return [(f.due, f.late) for f in reversed(alerts.snapshot().log)]


def walk(alerts: AlertService, clock: Clock, *times: float) -> None:
    for t in times:
        clock.now = t
        check(alerts)


# --- a time of day --------------------------------------------------------------------------------


def test_a_time_rings_on_trading_days_only(store: DocumentStore) -> None:
    clock = Clock(ny(20, 9))  # Friday
    alerts = service(store, Bars(), clock)
    alerts.create(alert({"kind": "time", "at": "10:00"}, trigger="every"))
    walk(alerts, clock, ny(20, 9, 59))
    assert rings(alerts) == []
    walk(alerts, clock, ny(20, 10, 0) + 10, ny(20, 10, 5))  # rings once in its day
    # Saturday, Sunday and Thanksgiving (the 26th) have no session.
    walk(alerts, clock, ny(21, 10, 1), ny(22, 10, 1), ny(23, 10, 1), ny(26, 10, 1))
    assert rings(alerts) == [(ny(20, 10), False), (ny(23, 10), False)]
    assert alerts.snapshot().alerts[0].active  # every: daily


def test_an_early_close_moves_a_time(store: DocumentStore) -> None:
    clock = Clock(ny(27, 9))  # the Friday after Thanksgiving closes at 13:00
    alerts = service(store, Bars(), clock)
    kept = alerts.create(alert({"kind": "time", "at": "15:55", "before_close": True}))
    at_close = alerts.create(alert({"kind": "time", "at": "15:00"}))
    earlier = alerts.create(alert({"kind": "time", "at": "12:00"}))
    walk(alerts, clock, ny(27, 12, 0), ny(27, 12, 54))
    assert [f.alert_id for f in alerts.snapshot().log] == [earlier.id]
    walk(alerts, clock, ny(27, 12, 55))  # 5 minutes before the close, as 15:55 is
    walk(alerts, clock, ny(27, 13, 0))  # a time after the early close rings at the close
    assert {f.alert_id: f.due for f in alerts.snapshot().log} == {
        earlier.id: ny(27, 12),
        kept.id: ny(27, 12, 55),
        at_close.id: ny(27, 13),
    }


def test_before_the_close_keeps_a_time_before_the_early_close(store: DocumentStore) -> None:
    clock = Clock(ny(27, 9))
    alerts = service(store, Bars(), clock)
    alerts.create(alert({"kind": "time", "at": "10:00", "before_close": True}))
    walk(alerts, clock, ny(27, 9, 30), ny(27, 10, 0) + 5)
    assert rings(alerts) == [(ny(27, 10), False)]  # not 07:00, six hours before 13:00


def test_a_time_already_past_is_silent_today(store: DocumentStore) -> None:
    clock = Clock(ny(20, 11))
    alerts = service(store, Bars(), clock)
    made = alerts.create(alert({"kind": "time", "at": "10:00"}))
    assert made.note == "Its time had passed today: from the next trading day"
    walk(alerts, clock, ny(20, 12))
    assert rings(alerts) == []
    walk(alerts, clock, ny(23, 10, 0) + 5)
    assert rings(alerts) == [(ny(23, 10), False)]
    assert alerts.snapshot().alerts[0].note is None


def test_a_time_missed_while_closed_rings_late_the_same_day_only(
    store: DocumentStore, tmp_path: Path
) -> None:
    clock = Clock(ny(20, 9))
    first = service(store, Bars(), clock)
    first.create(alert({"kind": "time", "at": "10:00"}, trigger="every"))
    first.stop()
    clock.now = ny(20, 11)  # opened again an hour after its time
    second = service(
        DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError), Bars(), clock
    )
    check(second)
    check(second)
    assert rings(second) == [(ny(20, 10), True)]
    second.stop()
    clock.now = ny(24, 11)  # closed over the 23rd: only the 24th's rings
    third = service(DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError), Bars(), clock)
    check(third)
    assert rings(third) == [(ny(20, 10), True), (ny(24, 10), True)]


def test_the_opening_bell(store: DocumentStore) -> None:
    clock = Clock(ny(20, 8))
    alerts = service(store, Bars(), clock)
    alerts.create(alert({"kind": "bell"}))
    alerts.create(alert({"kind": "bell", "after_min": 15}))
    walk(alerts, clock, ny(20, 9, 29), ny(20, 9, 30), ny(20, 9, 45))
    assert rings(alerts) == [(ny(20, 9, 30), False), (ny(20, 9, 45), False)]
    assert not any(a.active for a in alerts.snapshot().alerts)  # once


# --- the % move -----------------------------------------------------------------------------------


def test_a_move_rings_once_a_day_from_yesterdays_close(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0, daily=bars(NOV, [90.0, 95.0, 98.0, 100.0])), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    made = alerts.create(alert({"kind": "move", "pct": 3}, trigger="every"))
    assert made.note is None
    for price in (102.9, 96.9, 103.5, 90.0):  # 96.9 is -3.1%: either way
        data.price = price
        clock.now += POLL_S
        check(alerts)
    assert [f.price for f in alerts.snapshot().log] == [96.9]  # once on the 20th
    data.price = 104.0  # the next trading day: from the 19th's close still (no 20th bar here)
    walk(alerts, clock, ny(23, 10))
    assert [f.price for f in alerts.snapshot().log] == [104.0, 96.9]


def test_a_move_already_made_is_silent_today(store: DocumentStore) -> None:
    data, clock = Bars(price=95.0, daily=bars(NOV, [90.0, 95.0, 98.0, 100.0])), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    made = alerts.create(alert({"kind": "move", "pct": 3, "direction": "down"}))
    assert made.note is not None
    assert made.note.startswith("Already \u22125.00% today")
    walk(alerts, clock, ny(20, 11))
    assert alerts.snapshot().log == []
    data.price = 104.0  # up: not the direction asked
    walk(alerts, clock, ny(23, 10))
    data.price = 96.0
    walk(alerts, clock, ny(23, 11))
    assert [f.price for f in alerts.snapshot().log] == [96.0]


def test_a_move_armed_before_any_price_is_still_silent_if_already_made(
    store: DocumentStore,
) -> None:
    """DT16's review (ADR 0140): with no price yet at its arming, the first price later counted
    as a new move and rang for a move made before the alert existed."""
    data, clock = Bars(price=None, daily=bars(NOV, [90.0, 95.0, 98.0, 100.0])), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    alerts.create(alert({"kind": "move", "pct": 3, "direction": "down"}))
    data.price = 95.0  # -5% at its first price: made before, silent today
    walk(alerts, clock, ny(20, 11))
    assert alerts.snapshot().log == []
    data.price = 96.0
    walk(alerts, clock, ny(23, 11))
    assert [f.price for f in alerts.snapshot().log] == [96.0]


@dataclass
class Spread(Bars):
    """A spread's daily bars, refused as ``BarService`` does where a positive price is needed."""

    def get_bars(self, symbol: str, interval: Interval, **kwargs: Any) -> Result:
        found = super().get_bars(symbol, interval, **kwargs)
        if kwargs.get("positive", True) and bool(np.any(found.frame.close <= 0)):
            raise PairNotPositiveError("AAA has a bar at or below zero")
        return found


def test_a_move_on_a_spread_is_refused_only_from_a_close_at_or_below_zero(
    store: DocumentStore,
) -> None:
    # LP11: the move alert of a spread at zero was saved and never checked, with nothing said;
    # its review: a bar below zero days before is no reason, only yesterday's close is.
    data, clock = Spread(price=3.0, daily=bars(NOV, [-2.0, 1.0, 2.0, 0.0])), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    with pytest.raises(PairNotPositiveError, match="close of 19/11/2026 is at or below zero"):
        alerts.create(alert({"kind": "move", "pct": 3}))
    data.daily = bars(NOV, [-2.0, 1.0, 2.0, 2.0])
    alerts.create(alert({"kind": "move", "pct": 10, "direction": "up"}))
    walk(alerts, clock, ny(20, 11), ny(23, 11))  # armed on the 20th; then 3 from the 19th's 2
    assert [f.price for f in alerts.snapshot().log] == [3.0]


def test_a_move_on_a_spread_fallen_to_zero_is_noted_and_keeps_its_arming(
    store: DocumentStore,
) -> None:
    # LP11 review: the note stamped the first price, so a move made meanwhile rang later.
    days = [date(2026, 11, d) for d in (17, 18, 19, 20, 23)]
    data = Spread(price=None, daily=bars(days[:3], [90.0, 95.0, 98.0]))
    clock = Clock(ny(20, 10))
    alerts = service(store, data, clock)
    alerts.create(alert({"kind": "move", "pct": 3, "direction": "down"}))  # no price yet
    data.daily, data.price = bars(days[:4], [90.0, 95.0, 98.0, -1.0]), 95.0
    walk(alerts, clock, ny(23, 11))  # from the 20th's close
    (held,) = alerts.snapshot().alerts
    assert held.note is not None
    assert held.note.startswith("Not checked: AAA's close of 20/11/2026 is at or below zero")
    assert held.checked is None
    data.daily = bars(days, [90.0, 95.0, 98.0, -1.0, 100.0])  # -5% from the 23rd's: made before
    walk(alerts, clock, ny(24, 11))
    assert alerts.snapshot().log == []
    assert (
        alerts.snapshot().alerts[0].note == "Already \u22125.00% today: from the next trading day"
    )


# --- re-arm ---------------------------------------------------------------------------------------


def test_rearm_waits_for_the_price_back_across_the_level(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    alerts.create(price_alert(105.0, "crossing_up", "rearm").model_copy(update={"rearm_pct": 1.0}))
    for price in (106.0, 104.5, 106.0, 103.9, 106.0):  # 103.95 is 1% under the level
        data.price = price
        clock.now += COOLDOWN_S
        check(alerts)
        if price == 104.5:
            assert alerts.snapshot().alerts[0].disarmed  # hovering: not back far enough
    assert [f.price for f in alerts.snapshot().log] == [106.0, 106.0]
    (a,) = alerts.snapshot().alerts
    assert a.active
    assert a.disarmed


def test_rearm_is_for_price_alerts() -> None:
    with pytest.raises(ValidationError, match="rearm"):
        alert({"kind": "time", "at": "10:00"}, trigger="rearm")
    with pytest.raises(ValidationError, match="ORB"):
        alert({"kind": "orb"}, trigger="every")


# --- a date ---------------------------------------------------------------------------------------


def test_a_dated_alert_before_on_and_after_its_day(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    made = alerts.create(price_alert(105.0).model_copy(update={"date": "2026-11-23"}))
    data.price = 106.0  # the 20th: it follows the price, never fires
    walk(alerts, clock, ny(20, 11))
    assert alerts.snapshot().log == []
    assert alerts.snapshot().alerts[0].side == "above"
    data.price = 104.0
    walk(alerts, clock, ny(23, 10))
    data.price = 106.0
    walk(alerts, clock, ny(23, 10, 5))
    assert [f.alert_id for f in alerts.snapshot().log] == [made.id]


def test_past_its_day_it_expires_then_is_deleted(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    made = alerts.create(price_alert(105.0).model_copy(update={"date": "2026-11-19"}))
    assert made.expired  # a date already past
    assert not made.active
    data.price = 106.0
    walk(alerts, clock, ny(20, 11), ny(26, 10))
    assert alerts.snapshot().log == []
    assert [a.id for a in alerts.snapshot().alerts] == [made.id]  # kept 7 days
    walk(alerts, clock, ny(27, 10))
    assert alerts.snapshot().alerts == []


def test_a_date_over_a_week_past_is_refused(store: DocumentStore) -> None:
    alerts = service(store, Bars(), Clock(ny(20, 10)))
    with pytest.raises(AlertRuleError, match="over 7 days past"):
        alerts.create(price_alert(105.0).model_copy(update={"date": "2026-11-12"}))
    assert alerts.snapshot().alerts == []


def test_an_expired_alert_resumed_is_paused_again(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(20, 10))
    alerts = service(store, data, clock)
    made = alerts.create(price_alert(105.0).model_copy(update={"date": "2026-11-19"}))
    alerts.set_active(made.id, True)  # the API allows it; the tab does not
    data.price = 106.0
    walk(alerts, clock, ny(20, 11))
    assert alerts.snapshot().log == []
    (kept,) = alerts.snapshot().alerts
    assert (kept.active, kept.expired) == (False, True)


def test_delete_expired(store: DocumentStore) -> None:
    alerts = service(store, Bars(), Clock(ny(20, 10)))
    alerts.create(price_alert(105.0).model_copy(update={"date": "2026-11-19"}))
    kept = alerts.create(price_alert(110.0))
    assert alerts.delete_expired() == 1
    assert [a.id for a in alerts.snapshot().alerts] == [kept.id]


# --- the ORB trigger ------------------------------------------------------------------------------


def orb_day() -> BarFrame:
    """AAA's 5m bars of 2026-11-20: a 15-minute range of 9.5-10.5, then a close of 10.8 at 9:50."""
    days, opens, _ = nyse_hours()
    i = int(np.searchsorted(opens, ny(20, 9, 30)))
    closes = [10.0, 10.2, 10.1, 10.3, 10.8, 10.9]
    t = [int(opens[i]) + 300 * k for k in range(len(closes))]
    f = BarFrame.from_columns(t, np.array(closes), np.array(closes) + 0.3, np.array(closes) - 0.5,
                              np.array(closes), volume=np.full(len(t), 100.0))  # fmt: skip
    return f.with_session(np.full(len(f), int(days[i]), dtype=np.int64))


def test_an_orb_alert_rings_on_the_trigger_bar(store: DocumentStore) -> None:
    data, clock = Bars(five=orb_day()), Clock(ny(20, 9, 40))
    alerts = service(store, data, clock)
    made = alerts.create(alert({"kind": "orb"}))
    assert made.date == "2026-11-20"  # today's
    walk(alerts, clock, ny(20, 9, 54))  # the 9:50 bar has not closed
    assert alerts.snapshot().log == []
    walk(alerts, clock, ny(20, 9, 56))
    (fired,) = alerts.snapshot().log
    assert (fired.price, fired.bar) == (10.8, int(ny(20, 9, 50)))
    assert not alerts.snapshot().alerts[0].active


def test_an_orb_already_triggered_is_silent(store: DocumentStore) -> None:
    clock = Clock(ny(20, 10, 30))
    alerts = service(store, Bars(five=orb_day()), clock)
    made = alerts.create(alert({"kind": "orb"}))
    assert made.note == "Already triggered before it was set: silent today"
    walk(alerts, clock, ny(20, 10, 40))
    assert alerts.snapshot().log == []


def test_an_orb_set_on_a_weekend_or_after_the_close_is_the_next_sessions(
    store: DocumentStore,
) -> None:
    clock = Clock(ny(21, 12))  # Saturday
    alerts = service(store, Bars(), clock)
    assert alerts.create(alert({"kind": "orb"})).date == "2026-11-23"
    clock.now = ny(25, 17)  # Wednesday after the close; Thursday is Thanksgiving
    assert alerts.create(alert({"kind": "orb"})).date == "2026-11-27"


# --- Alert my plan --------------------------------------------------------------------------------


def plan(**extra: Any) -> PlanAlertsIn:
    body = {"symbol": "AAA", "side": "long", "stop": 95.0, "target": 110.0,
            "entry_time": ny(20, 10), **extra}  # fmt: skip
    return PlanAlertsIn.model_validate(body)


def test_alert_my_plan_sets_three_dated_alerts(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(20, 10, 5))
    alerts = service(store, data, clock)
    made = alerts.create_plan(plan(stop_text="95.00"))
    assert made.day == "2026-11-20"
    assert made.notes == []
    stop, target, flat = made.alerts
    assert (stop.title, stop.rule.model_dump()) == (
        "AAA stop 95.00",
        {"kind": "price", "direction": "crossing_down", "level": 95.0},
    )
    assert target.title == "AAA target 110.00"
    assert target.rule.model_dump()["direction"] == "crossing_up"
    assert flat.title == "AAA flat by 15:55"
    assert {a.date for a in made.alerts} == {"2026-11-20"}
    data.price = 94.0
    walk(alerts, clock, ny(20, 11), ny(20, 15, 55))
    assert [f.title for f in reversed(alerts.snapshot().log)] == [
        "AAA stop 95.00",
        "AAA flat by 15:55",
    ]


def test_a_plan_of_a_day_gone_is_dated_today_or_the_next_session(store: DocumentStore) -> None:
    clock = Clock(ny(20, 10))
    alerts = service(store, Bars(), clock)
    assert alerts.create_plan(plan(entry_time=ny(18, 10))).day == "2026-11-20"
    clock.now = ny(20, 17)  # after the close: the next session
    made = alerts.create_plan(plan(side="short", stop=110.0, target=95.0, flat_by="time",
                                   flat_by_time="15:00", lead_min=10))  # fmt: skip
    assert made.day == "2026-11-23"
    stop, target, flat = made.alerts
    assert stop.rule.model_dump()["direction"] == "crossing_up"
    assert target.rule.model_dump()["direction"] == "crossing_down"
    assert flat.title == "AAA flat by 14:50"


def test_a_plan_on_an_early_close_and_one_already_beyond(store: DocumentStore) -> None:
    alerts = service(store, Bars(price=94.0), Clock(ny(27, 9)))
    made = alerts.create_plan(plan(entry_time=ny(27, 10)))
    assert made.alerts[2].title == "AAA flat by 12:55"
    assert made.notes == ["Already below the level: it rings on its next crossing"]


def test_a_plan_that_does_not_fit_is_refused_whole(store: DocumentStore) -> None:
    alerts = service(store, Bars(), Clock(ny(20, 10)))
    alerts.create(price_alert(105.0).model_copy(update={"date": "2026-11-19"}))
    for _ in range(MAX_ALERTS - 2):
        alerts.create(price_alert(105.0))
    with pytest.raises(TooManyAlertsError, match="delete 2 first, or the 1 expired ones"):
        alerts.create_plan(plan())
    assert len(alerts.snapshot().alerts) == MAX_ALERTS - 1
    with pytest.raises(ValidationError, match="target is above its stop"):
        plan(stop=120.0)
    with pytest.raises(ValidationError, match="finite"):
        plan(entry_time=float("nan"))
    with pytest.raises(AlertRuleError, match="past the exchange calendar"):
        alerts.create_plan(plan(entry_time=ny(20, 10) + 3 * 365 * 86_400))


# --- a document stored before DT7 -----------------------------------------------------------------


def test_a_document_stored_before_dt7_loads_whole(store: DocumentStore) -> None:
    store.put(
        "state",
        0,
        {
            "alerts": [
                {"id": "a", "symbol": "AAA", "title": "AAA crossing 105", "trigger": "every",
                 "active": True, "rule": {"kind": "price", "direction": "crossing", "level": 105},
                 "created_at": ny(18, 10), "fired": 1, "fired_at": ny(18, 11), "side": "above",
                 "checked": None},
                {"id": "b", "symbol": "AAA", "title": "AAA rule", "trigger": "once",
                 "active": False, "created_at": ny(18, 10), "fired": 0, "fired_at": None,
                 "side": None, "checked": 1_763_000_000,
                 "rule": {"kind": "indicator", "interval": "1D", "indicators": [],
                          "condition": {"left": {"price": "close"}, "op": "gt",
                                        "right": {"value": 1}}}},
            ],
            "log": [{"seq": 1, "alert_id": "a", "symbol": "AAA", "title": "AAA crossing 105",
                     "time": ny(18, 11), "price": 106.0, "bar": None, "earlier": 0}],
            "seq": 1,
        },
    )  # fmt: skip
    alerts = service(store, Bars(price=106.0), Clock(ny(20, 10)))
    state = alerts.snapshot()
    assert sorted(a.id for a in state.alerts) == ["a", "b"]
    assert [(f.seq, f.price, f.late) for f in state.log] == [(1, 106.0, False)]
    a = next(a for a in state.alerts if a.id == "a")
    assert (a.date, a.expired, a.disarmed, a.armed_at) == (None, False, False, None)
