"""Alerts on drawings (LP5, ADR 0154): a price crossing a drawing's line as the chart draws it,
on the live price or at a bar's close; the alert reads the drawing at each check (a move moves the
level), pauses when the drawing is gone and comes back with it, and expires past a line's end."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.data.alerts import (
    GONE,
    Alert,
    AlertIn,
    AlertNotFoundError,
    AlertRuleError,
    AlertService,
    _rearmed,  # pyright: ignore[reportPrivateUsage]
)
from app.data.bar_service import BarService
from app.data.live import LiveFeed
from app.models.drawings import Drawing
from app.storage.documents import DocumentStore

from .factories import bars
from .test_alerts import WEEK, Bars, Clock, check, ny, store

__all__ = ["store"]

MON, TUE, WED, THU = 16, 17, 18, 19


def at(d: int) -> int:
    """A bar's open (UTC midnight of its day), as an anchor."""
    return int(ny(d, 0) - 5 * 3600)


def drawing(kind: str, *points: tuple[int, float], did: str = "d1") -> Drawing:
    return Drawing.model_validate(
        {"id": did, "type": kind, "points": [{"time": t, "price": p} for t, p in points]}
    )


class Board:
    """The drawings the alerts read (a stand-in for the drawings repository)."""

    def __init__(self, *items: Drawing) -> None:
        self.items = list(items)

    def __call__(self, symbol: str) -> list[Drawing]:
        return self.items if symbol == "AAA" else []


def service(store: DocumentStore, data: Bars, clock: Clock, board: Board) -> AlertService:
    alerts = AlertService(
        store, cast("BarService", data), cast("LiveFeed | None", None), clock=clock, drawings=board
    )
    alerts._start = lambda: None  # pyright: ignore[reportPrivateUsage]  # the test checks itself
    return alerts


def turn(alerts: AlertService) -> None:
    """One turn of the thread with the price and the indicator checks both due."""
    alerts._polled_at = alerts._indicators_at = 0  # pyright: ignore[reportPrivateUsage]
    check(alerts)


def rule(**kw: Any) -> AlertIn:
    body: dict[str, Any] = {"kind": "drawing", "drawing_id": "d1", "interval": "1D"}
    trigger = kw.pop("trigger", "once")
    return AlertIn.model_validate(
        {"symbol": "AAA", "title": "line", "trigger": trigger, "rule": {**body, **kw}}
    )


def test_a_horizontal_line_rings_once_on_its_crossing(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    alerts = service(store, data, clock, Board(drawing("horizontal_line", (at(MON), 100.5))))
    made = alerts.create(rule(direction="crossing_up"))
    assert made.side == "below"
    data.price = 100.4
    turn(alerts)
    assert alerts.snapshot().log == []
    data.price = 101.0
    turn(alerts)
    state = alerts.snapshot()
    assert [f.price for f in state.log] == [101.0]
    assert not state.alerts[0].active  # once


def test_a_falling_line_crosses_a_still_price_by_its_slope(store: DocumentStore) -> None:
    data, clock = Bars(price=98.0), Clock(ny(WED, 11))
    board = Board(drawing("ray", (at(MON), 110.0), (at(TUE), 105.0)))  # 100 on Wed, 95 on Thu
    alerts = service(store, data, clock, board)
    assert alerts.create(rule(direction="crossing_up")).side == "below"
    clock.now = ny(THU, 11)  # Thursday's bar is not cached yet: one bar on
    turn(alerts)
    assert [f.price for f in alerts.snapshot().log] == [98.0]


def test_crossing_down_every_and_rearm(store: DocumentStore) -> None:
    data, clock = Bars(price=101.0), Clock(ny(WED, 11))
    alerts = service(store, data, clock, Board(drawing("horizontal_ray", (at(MON), 100.0))))
    alerts.create(rule(direction="crossing_down", trigger="rearm"))
    data.price = 99.9
    turn(alerts)
    one = alerts.snapshot().alerts[0]
    assert (one.fired, one.active, one.disarmed) == (1, True, True)
    data.price = 100.1  # back over the line, not by 0.2 %
    turn(alerts)
    data.price = 99.0
    turn(alerts)
    assert alerts.snapshot().alerts[0].fired == 1
    data.price = 100.3  # back by 0.3 %: armed again
    turn(alerts)
    assert not alerts.snapshot().alerts[0].disarmed
    clock.now += 120  # past the cooldown
    data.price = 99.0
    turn(alerts)
    assert alerts.snapshot().alerts[0].fired == 2


def test_every_rings_on_each_crossing_after_the_cooldown(store: DocumentStore) -> None:
    data, clock = Bars(price=99.0), Clock(ny(WED, 11))
    alerts = service(store, data, clock, Board(drawing("horizontal_line", (at(MON), 100.0))))
    alerts.create(rule(trigger="every"))
    for k, p in enumerate([101.0, 99.0, 101.0]):
        clock.now += 120 * (k + 1)
        data.price = p
        turn(alerts)
    assert len(alerts.snapshot().log) == 3


def test_at_bar_close_waits_for_the_close(store: DocumentStore) -> None:
    data = Bars(price=106.0, daily=bars(WEEK, [100.0, 100.0, 106.0]))
    clock = Clock(ny(WED, 15))
    alerts = service(store, data, clock, Board(drawing("horizontal_line", (at(MON), 103.0))))
    made = alerts.create(rule(close=True))
    assert made.side == "below"  # Tuesday's close: Wednesday's bar is open
    turn(alerts)
    assert alerts.snapshot().log == []  # the live price is over the line: not a close
    clock.now = ny(WED, 16, 5)
    turn(alerts)
    log = alerts.snapshot().log
    assert [(f.price, f.bar) for f in log] == [(106.0, "2026-11-18")]


def test_moving_the_drawing_moves_the_level_and_arms_it_afresh(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    board = Board(drawing("horizontal_line", (at(MON), 103.0)))
    alerts = service(store, data, clock, board)
    alerts.create(rule())
    board.items = [drawing("horizontal_line", (at(MON), 99.0))]  # dragged under the price
    alerts.follow("AAA")
    state = alerts.snapshot()
    assert state.log == []  # a move is not a crossing
    assert state.alerts[0].side == "above"
    data.price = 98.5
    turn(alerts)
    assert [f.price for f in alerts.snapshot().log] == [98.5]


def test_a_deleted_drawing_pauses_its_alert_and_its_undo_resumes_it(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    line = drawing("horizontal_line", (at(MON), 103.0))
    board = Board(line)
    alerts = service(store, data, clock, board)
    made = alerts.create(rule())
    board.items = []
    turn(alerts)  # the thread finds it gone, as follow() does
    gone = alerts.snapshot().alerts[0]
    assert (gone.active, gone.note) == (False, GONE)
    assert alerts.set_active(made.id, True).note == GONE  # still gone: paused again
    board.items = [line]  # Undo
    alerts.follow("AAA")
    back = alerts.snapshot().alerts[0]
    assert (back.active, back.note, back.side) == (True, None, "below")


def test_a_paused_alert_stays_paused_when_its_drawing_comes_back(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    board = Board(drawing("horizontal_line", (at(MON), 103.0)))
    alerts = service(store, data, clock, board)
    made = alerts.set_active(alerts.create(rule()).id, False)
    alerts.follow("AAA")
    assert not alerts.snapshot().alerts[0].active
    assert made.note is None


def test_a_trend_line_expires_past_its_end(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(TUE, 11))
    board = Board(drawing("trend_line", (at(MON), 90.0), (at(TUE), 95.0)))
    alerts = service(store, data, clock, board)
    alerts.create(rule())
    clock.now = ny(WED, 11)
    turn(alerts)
    done = alerts.snapshot().alerts[0]
    assert (done.active, done.expired) == (False, True)
    assert done.note == "The trend line ended on 17/11/2026"
    clock.now = ny(WED, 12)
    with pytest.raises(AlertRuleError, match="ended"):
        alerts.create(rule())


def test_a_line_waits_for_its_first_anchor(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(TUE, 11))
    board = Board(drawing("ray", (at(WED), 90.0), (at(THU), 95.0)))
    alerts = service(store, data, clock, board)
    made = alerts.create(rule())
    assert (made.active, made.side, made.note) == (True, None, "Starts on 18/11/2026")


def test_a_rectangle_rings_on_entering(store: DocumentStore) -> None:
    data, clock = Bars(price=98.0), Clock(ny(WED, 11))
    board = Board(drawing("rectangle", (at(MON), 99.0), (at(THU), 101.0)))
    alerts = service(store, data, clock, board)
    assert alerts.create(rule(direction="entering")).side == "outside"
    data.price = 100.0
    turn(alerts)
    assert [f.price for f in alerts.snapshot().log] == [100.0]


def test_a_channel_edge(store: DocumentStore) -> None:
    data, clock = Bars(price=104.0), Clock(ny(TUE, 11))
    points = ((at(MON), 100.0), (at(WED), 110.0), (at(TUE), 95.0))  # lower edge: 95 on Tuesday
    alerts = service(store, data, clock, Board(drawing("parallel_channel", *points)))
    alerts.create(rule(edge="lower", direction="crossing_down"))
    data.price = 94.0
    turn(alerts)
    assert len(alerts.snapshot().log) == 1


@pytest.mark.parametrize(
    ("kind", "points", "extra", "says"),
    [
        ("parallel_channel", 3, {}, "edge"),
        ("rectangle", 2, {"direction": "crossing"}, "Entering"),
        ("rectangle", 2, {"direction": "entering", "trigger": "rearm"}, "rearm"),
        ("trend_line", 2, {"direction": "entering"}, "crossing"),
        ("horizontal_line", 1, {"edge": "upper"}, "channel"),
        ("text", 1, {}, "cannot have an alert"),
    ],
)
def test_rules_a_drawing_cannot_have(
    store: DocumentStore, kind: str, points: int, extra: dict[str, Any], says: str
) -> None:
    anchors = [(at(MON), 99.0), (at(WED), 101.0), (at(TUE), 98.0)][:points]
    d = drawing(kind, *anchors) if kind != "text" else drawing("text", anchors[0])
    alerts = service(store, Bars(), Clock(ny(TUE, 11)), Board(d))
    with pytest.raises(AlertRuleError, match=says):
        alerts.create(rule(**extra))


def test_an_unknown_drawing_and_a_seconds_chart_are_refused(store: DocumentStore) -> None:
    alerts = service(store, Bars(), Clock(ny(TUE, 11)), Board())
    with pytest.raises(AlertRuleError, match="save it first"):
        alerts.create(rule())
    with pytest.raises(ValidationError, match="1m or longer"):
        rule(interval="5s")


def test_the_drawing_state_survives_a_restart(store: DocumentStore, tmp_path: Path) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    board = Board(drawing("horizontal_line", (at(MON), 103.0)))
    alerts = service(store, data, clock, board)
    alerts.create(rule(log=True))
    again = service(
        DocumentStore(tmp_path / "app.db", "alerts", AlertNotFoundError), data, clock, board
    )
    assert again.snapshot().alerts[0].rule == alerts.snapshot().alerts[0].rule


def test_a_line_dragged_through_a_shape_it_cannot_follow_resumes_when_fixed(
    store: DocumentStore,
) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    good = drawing("ray", (at(MON), 90.0), (at(TUE), 95.0))
    board = Board(good)
    alerts = service(store, data, clock, board)
    alerts.create(rule())
    board.items = [drawing("ray", (at(TUE), 95.0), (at(MON), 90.0))]  # mid-drag, backwards
    alerts.follow("AAA")
    stuck = alerts.snapshot().alerts[0]
    assert (stuck.active, stuck.note) == (
        False,
        "The ray points into the past: it never reaches a new bar",
    )
    board.items = [good]  # the drag ends where it started
    alerts.follow("AAA")
    assert alerts.snapshot().alerts[0].active


def test_the_line_is_placed_on_bars_back_to_its_first_anchor(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    board = Board(drawing("trend_line", (at(TUE), 90.0), (at(MON - 10), 80.0)))
    alerts = service(store, data, clock, board)
    with pytest.raises(AlertRuleError):  # ended: still the bars were read from its first anchor
        alerts.create(rule())
    asked = data.asked[-1]
    assert asked["start"] <= datetime.fromtimestamp(at(MON - 10), UTC).date()  # a fixed window


def test_an_ended_alert_put_back_paused_is_kept_expired(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    alerts = service(
        store, data, clock, Board(drawing("trend_line", (at(MON), 90.0), (at(TUE), 95.0)))
    )
    body = rule().model_copy(update={"active": False})  # an Undo of its deletion
    back = alerts.create(body)
    assert (back.active, back.expired) == (False, True)


def test_follow_survives_an_alert_deleted_meanwhile(store: DocumentStore) -> None:
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    line = drawing("horizontal_line", (at(MON), 103.0))
    board = Board(line)
    alerts = service(store, data, clock, board)
    made = alerts.create(rule())
    board.items = []
    alerts.follow("AAA")
    real = alerts.set_active

    def gone(alert_id: str, active: bool) -> Any:
        alerts.delete(made.id)
        return real(alert_id, active)

    alerts.set_active = gone
    board.items = [line]
    alerts.follow("AAA")  # no error: the alert went between the two reads
    assert alerts.snapshot().alerts == []


def test_the_line_bars_of_a_moved_first_anchor_are_let_go(store: DocumentStore) -> None:
    # LP11: each first anchor's bars stayed held for good; a backend running for days grew.
    data, clock = Bars(price=100.0), Clock(ny(WED, 11))
    board = Board(drawing("horizontal_line", (at(MON), 103.0)))
    alerts = service(store, data, clock, board)
    alerts.create(rule())
    for day in (MON - 3, MON - 2, MON - 1):
        board.items = [drawing("horizontal_line", (at(day), 103.0))]  # its first anchor dragged
        clock.now += 60
        alerts.follow("AAA")
    held = alerts._line_bars  # pyright: ignore[reportPrivateUsage]
    assert len(held) == 1


@pytest.mark.parametrize(
    ("level", "price", "armed"), [(-5.0, -4.999, False), (-5.0, -5.04, False), (-5.0, -5.06, True)]
)
def test_rearm_keeps_its_band_on_a_line_below_zero(level: float, price: float, armed: bool) -> None:
    # LP11: level * (1 - pct) turned the band over below zero (a spread's line), so a price still
    # on the side it fired on armed the alert again at once.
    fired = Alert.model_validate(
        {
            "id": "a",
            "symbol": "AAA",
            "title": "line",
            "trigger": "rearm",
            "rearm_pct": 1.0,
            "rule": {"kind": "drawing", "drawing_id": "d1", "interval": "1D"},
            "side": "above",
            "disarmed": True,
            "created_at": 0.0,
        }
    )
    again = _rearmed(fired, level, price)  # fired upwards: back is 1% of |level| under it, -5.05
    assert again.disarmed is not armed
