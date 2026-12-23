"""Watchers that run a state machine (LK14, ADR 0240), in the alerts' service on the e2e
universe's bars: whatever the checks' rhythm they fire what the whole history's one walk rings,
through a split, a restart and a gap; their board row, their follow-ups' exit, and what a rule and
the row's other views refuse."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.analysis.expr_eval import Context
from app.analysis.machine import Settled, Track, compiled, run
from app.analysis.machine_watch import rings, told
from app.data.alerts import Alert, AlertService
from app.data.bar_service import BarsResult
from app.models.bars import BarFrame, Interval, ts_to_iso_dates
from app.models.machines import StateMachine
from tests.api.test_board_api import _rows  # pyright: ignore[reportPrivateUsage]
from tests.api.test_watchers import (
    DAY,
    Revealed,
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)

__all__ = ["clock", "service"]  # the watchers' fixtures

MACHINE: dict[str, Any] = {
    "start": [{"when": "close > lag(highest(high, 5), 1)", "to": "Breakout"}],
    "states": [
        {"name": "Breakout", "limit": 12, "ring": True,
         "remember": [{"name": "level", "expr": "lag(highest(high, 5), 1)"}],
         "moves": [{"when": "low <= @level", "to": "Pullback"}]},
        {"name": "Pullback", "limit": 8,
         "moves": [{"when": "close > lag(@high_since, 1)", "to": "Continuation"}]},
        {"name": "Continuation", "limit": 6, "ring": True},
    ],
    "cancel": "close < @level * 0.97",
}  # fmt: skip
#: Its two states go to each other: it is in Idle only before its first step.
REVERSAL: dict[str, Any] = {
    "start": [{"when": "close > lag(highest(high, 5), 1)", "to": "Long"}],
    "states": [
        {"name": "Long", "limit": 100, "ring": True,
         "moves": [{"when": "close < lag(lowest(low, 5), 1)", "to": "Short"}]},
        {"name": "Short", "limit": 100, "ring": True,
         "moves": [{"when": "close > lag(highest(high, 5), 1)", "to": "Long"}]},
    ],
}  # fmt: skip
#: As REVERSAL, but each state reads a price from its own start: a tail does not tell it.
STOP: dict[str, Any] = {
    "start": [{"when": "close > lag(highest(high, 5), 1)", "to": "Long"}],
    "states": [
        {"name": "Long", "limit": 250, "ring": True,
         "remember": [{"name": "stop", "expr": "close * 0.85"}],
         "moves": [{"when": "close < @stop", "to": "Short"}]},
        {"name": "Short", "limit": 250, "ring": True,
         "remember": [{"name": "stop", "expr": "close * 1.15"}],
         "moves": [{"when": "close > @stop", "to": "Long"}]},
    ],
}  # fmt: skip
#: Always ready to start: which bar it began on is not known from any bars.
ALWAYS: dict[str, Any] = {
    "start": [{"when": "true", "to": "A"}], "states": [{"name": "A", "limit": 3, "ring": True}],
}  # fmt: skip


def _body(machine: dict[str, Any] = MACHINE, **rule: Any) -> dict[str, Any]:
    more = {k: rule.pop(k) for k in ("trigger", "follow_up") if k in rule}
    return {
        "symbol": "AAPL",
        "title": "Continuation",
        "trigger": "every",
        "rule": {"kind": "watcher", "filters": {"groups": []}, "machine": machine, **rule},
        **more,
    }


def _watch(client: TestClient, machine: dict[str, Any] = MACHINE, **rule: Any) -> dict[str, Any]:
    made = client.post("/api/alerts", json=_body(machine, **rule))
    assert made.status_code == 201, made.text
    return made.json()


def _whole(result: BarsResult, machine: dict[str, Any] = MACHINE) -> tuple[Any, Track]:
    m = compiled(StateMachine.model_validate(machine), Interval.D1)
    return m, run(m, Context(result.frame, lambda i, p: {}), found=Settled(0, 0, {}))


def _day(result: BarsResult, k: int) -> str:
    return ts_to_iso_dates(result.frame.time[k : k + 1])[0]


def test_every_ringing_state_of_the_whole_history_fires_once(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    m, track = _whole(result)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 200)
    _watch(e2e_client)
    assert _check(service) == []  # its first check takes the state: history never fires
    done, fired = n - 200, 0
    for step in np.resize([1, 1, 4, 2, 9, 1, 3], 60):
        upto = min(done + int(step), n - 1)
        clock[0] = _after_close(result, upto)
        got = _check(service)
        want = [k for k in rings(m, track, done + 1) if track.steps[k].at <= upto]
        assert len(got) == min(len(want), 1)
        if want:
            newest = track.steps[want[-1]]
            assert got[0].bar == _day(result, newest.at)
            assert got[0].earlier == len(want) - 1
            assert got[0].title == f"Continuation: {told(m, track, want[-1], 2)}"
            fired += 1
        if upto > done:
            (row,) = _rows(e2e_client)
            assert row["machine"]["state"] == m.states[track.states[upto]].name
            assert (row["state"] == "fired") == bool(want)
            state = service.snapshot().alerts[0].states["AAPL"]  # a restart reads it back
            assert (
                state
                == Alert.model_validate_json(service.snapshot().alerts[0].model_dump_json()).states[
                    "AAPL"
                ]
            )
        done = upto
    assert fired > 10


def test_states_that_go_to_each_other_ring(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """It is never in Idle again: the watcher keeps a state it entered."""
    result = _daily(e2e_client)
    m, track = _whole(result, REVERSAL)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 260)
    _watch(e2e_client, REVERSAL)
    assert _check(service) == []
    fired: list[str] = []
    for upto in range(n - 259, n):
        clock[0] = _after_close(result, upto)
        fired += [f.bar for f in _check(service)]
        state = service.snapshot().alerts[0].states["AAPL"]
        assert state.since is None
        assert state.entered is not None
        (row,) = _rows(e2e_client)
        assert row["machine"]["state"] == m.states[track.states[upto]].name
    assert fired == [_day(result, track.steps[k].at) for k in rings(m, track, n - 259)]
    assert len(fired) > 10


def test_a_split_rescales_what_is_remembered(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _daily(e2e_client)
    m, track = _whole(result)
    k = next(k for k in rings(m, track, 400) if track.steps[k - 1].at < track.steps[k].at - 1)
    at = track.steps[k].at
    clock[0] = _after_close(result, at - 1)
    _watch(e2e_client)
    _check(service)
    real = Revealed.get_bars

    def halved(self: Revealed, *args: Any, **kw: Any) -> Any:
        got = real(self, *args, **kw)
        f: BarFrame = got.frame
        prices = {p: getattr(f, p) / 2 for p in ("open", "high", "low", "close", "adj_close")}
        return replace(got, frame=replace(f, **prices))

    monkeypatch.setattr(Revealed, "get_bars", halved)
    clock[0] = _after_close(result, at)
    (fired,) = _check(service)
    step = track.steps[k]
    assert fired.bar == _day(result, at)
    halves = track._replace(
        steps=[*track.steps[:k], step._replace(kept={n: v / 2 for n, v in step.kept.items()})]
    )
    assert fired.title == f"Continuation: {told(m, halves, k, 2)}"


def test_without_a_new_bar_a_machine_is_not_read_again(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """On the bar that moved it its rows are not counted (LK16), which is no reason to read them."""
    result = _daily(e2e_client)
    _, track = _whole(result)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 200)
    _watch(e2e_client)
    _check(service)
    clock[0] = _after_close(result, next(s.at for s in track.steps if s.at > n - 200 and s.state))
    _check(service)
    (row,) = _rows(e2e_client)
    assert row["conditions"] != []
    assert row["groups"] == []
    needs = service._needs_row  # pyright: ignore[reportPrivateUsage]
    assert not needs(service.snapshot().alerts[0].id, "AAPL")


def test_a_gap_longer_than_the_bars_read_takes_the_state_without_firing(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    m, track = _whole(result)
    clock[0] = _after_close(result, 30)
    _watch(e2e_client)
    _check(service)
    n = len(result.frame)
    assert n > 1500
    clock[0] = _after_close(result, n - 1)
    assert _check(service) == []
    assert "missed more bars than a check reads" in (service.snapshot().alerts[0].note or "")
    (row,) = _rows(e2e_client)
    assert row["machine"]["state"] == m.states[track.states[-1]].name


def test_a_new_or_resumed_symbol_takes_its_state_from_the_whole_history(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """What the check's own bars do not tell, the history does once (LK16): the machine rings as
    its lane says it does, and a pause does not lose the state."""
    result = _daily(e2e_client)
    m: Any = compiled(StateMachine.model_validate(STOP), Interval.D1)
    ctx = Context(result.frame, lambda i, p: {})
    track, n = run(m, ctx), len(result.frame)
    assert run(m, replace(ctx, frame=result.frame.take(slice(n - 2000, None)))).states[-1] == -1
    clock[0] = _after_close(result, n - 200)
    alert = _watch(e2e_client, STOP)
    assert _check(service) == []  # its state is history's, which never fires
    fired: list[str] = []
    for upto in range(n - 199, n):
        clock[0] = _after_close(result, upto)
        fired += [f.bar for f in _check(service)]
        (row,) = _rows(e2e_client)
        assert row["machine"]["state"] == m.states[track.states[upto]].name
        if upto == n - 100:
            for paused in (True, False):
                body = {"paused": paused}
                changed = e2e_client.put(f"/api/board/{alert['id']}/AAPL", json=body)
                assert changed.status_code == 200, changed.text
            assert _check(service) == []
    assert fired == [_day(result, track.steps[k].at) for k in rings(m, track, n - 199)]
    assert fired


def test_a_machine_saved_as_not_known_asks_the_history_after_a_restart(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A watcher of before LK16: it is known from the next bar on, and that bar may fire."""
    result = _daily(e2e_client)
    m: Any = compiled(StateMachine.model_validate(STOP), Interval.D1)
    track, n = run(m, Context(result.frame, lambda i, p: {})), len(result.frame)
    ring = next(track.steps[k].at for k in rings(m, track, n - 199))
    asked = service._asked  # pyright: ignore[reportPrivateUsage]
    with monkeypatch.context() as old:
        old.setattr("app.data.alerts.HISTORY_BARS", 1000)
        clock[0] = _after_close(result, ring - 1)
        _watch(e2e_client, STOP)
        assert _check(service) == []
        assert _rows(e2e_client)[0]["machine"]["state"] is None
    asked.clear()  # a restart
    clock[0] = _after_close(result, ring)
    assert [f.bar for f in _check(service)] == [_day(result, ring)]
    assert _rows(e2e_client)[0]["machine"]["state"] == m.states[track.states[ring]].name
    assert "missed more bars" not in (service.snapshot().alerts[0].note or "")


def test_a_gap_is_told_and_does_not_fire_when_the_history_tells_the_state(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    m: Any = compiled(StateMachine.model_validate(STOP), Interval.D1)
    track, n = run(m, Context(result.frame, lambda i, p: {})), len(result.frame)
    clock[0] = _after_close(result, n - 2200)
    _watch(e2e_client, STOP)
    assert _check(service) == []
    clock[0] = _after_close(result, n - 1)
    assert _check(service) == []
    assert "missed more bars than a check reads" in (service.snapshot().alerts[0].note or "")
    (row,) = _rows(e2e_client)
    assert row["machine"]["state"] == m.states[track.states[-1]].name


def test_a_state_that_the_bars_do_not_tell_is_not_known_and_never_fires(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 20)
    _watch(e2e_client, ALWAYS)
    for upto in range(n - 20, n - 10):
        clock[0] = _after_close(result, upto)
        assert _check(service) == []
    (row,) = _rows(e2e_client)
    assert row["machine"]["state"] is None
    assert row["conditions"] == []
    assert row["state"] == "not_met"


def test_a_follow_up_exits_when_the_machine_leaves_its_ringing_state(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    _, track = _whole(result)
    handed: list[Any] = []
    follow = cast(Any, service)._follow

    def exits(_alert: str, _symbol: str, times: Any, flags: Any, _known: int) -> None:
        handed.append((times, flags))

    follow.exits = exits
    clock[0] = _after_close(result, len(result.frame) - 1)
    _watch(e2e_client, follow_up={"exit": "rule_false"})
    _check(service)
    ((times, flags),) = handed
    whole = track.states[-len(times) :]
    known = slice(len(times) // 2, None)
    np.testing.assert_array_equal(flags["long"][known], np.isin(whole, [0, 2])[known])


def test_the_exits_seen_before_a_state_that_was_kept_stay(service: AlertService) -> None:
    """A check that goes on from the state it kept knows nothing of the bars before it."""
    follow = cast(Any, service)._follow
    times = np.arange(6)
    follow.exits("a", "AAPL", times, {"long": np.array([0, 1, 0, 1, 0, 0], dtype=bool)})
    later = {"long": np.array([0, 0, 0, 0, 1, 1], dtype=bool)}
    follow.exits("a", "AAPL", times + 1, later, 3)
    at, flags = follow._flags[("a", "AAPL")]
    assert at[flags["long"]].tolist() == [1, 3, 5, 6]
    assert later["long"].tolist() == [False] * 4 + [True] * 2
    follow.exits("a", "AAPL", times + 1, later)
    assert follow._flags[("a", "AAPL")][1] is later


@pytest.mark.parametrize(
    ("rule", "why"),
    [
        ({"hold_bars": 2}, "its own states say when it fires"),
        ({"cooldown": 2}, "its own states say when it fires"),
        ({"trigger": "rearm"}, "a state machine fires on every entering"),
        ({"strategy": {"name": "x"}}, "one of them"),
        ({"filters": {"groups": [{"rows": [{"left": {"expr": "close > 1"}}]}]}}, "one of them"),
        ({"machine": {**MACHINE, "cancel": "close <"}}, "machine: col 8: Cancel: "),
        ({"machine": {**MACHINE, "cancel": "hour > 10"}}, "Cancel: hour has no value on 1D bars"),
    ],
)
def test_a_rule_it_refuses(e2e_client: TestClient, rule: dict[str, Any], why: str) -> None:
    got = e2e_client.post("/api/alerts", json=_body(rule.pop("machine", MACHINE), **rule))
    assert got.status_code == 422
    assert why in got.text


def test_its_rule_is_no_plane_and_no_gates(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    clock[0] = _after_close(_daily(e2e_client), 100) + DAY
    alert = _watch(e2e_client)
    of = {"kind": "watcher", "alert_id": alert["id"]}
    for path in ("plane", "schematic"):
        got = e2e_client.post(f"/api/{path}", json={"of": of, "symbol": "AAPL"})
        assert got.status_code == 422, got.text
        assert "states, not rows" in got.text, path
