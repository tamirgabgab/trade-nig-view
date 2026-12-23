"""NT2's watchers in the alerts' service (ADR 0165), on the e2e universe's bars revealed up to a
clock the test moves: history never fires, each check fires a symbol's newest edge with the
earlier ones counted, re-arm and every, a restart's missed bar fires once marked late, a
watchlist fires per symbol, a gap longer than the bars read takes the state silently, the cap,
the rules a watcher refuses, and the message's values."""

from __future__ import annotations

import itertools
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis.watch import WatchState, step
from app.backtest.market import close_times
from app.data import alerts as alerts_module
from app.data.alerts import Alert, AlertService
from app.data.bar_service import BarService, BarsResult
from app.models.bars import Interval
from app.models.settings import Notifications

DAY = 86_400
#: Price above its SMA 20: an edge every few weeks on any history.
ABOVE = {
    "indicators": [{"id": "sma", "params": {"length": 20}}],
    "groups": [{"op": "and", "rows": [
        {"left": {"field": "price"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
    ]}],
}  # fmt: skip

#: A bar's age, counted to now (LK16): read on the newest bar alone.
FRESH: dict[str, Any] = {"groups": [{"rows": [
    {"left": {"field": "age_days"}, "op": "lt", "right": {"value": 2}},
]}]}  # fmt: skip


class Revealed:
    """The real bar service, its bars cut to those opened before the clock."""

    def __init__(self, real: BarService, clock: list[float]) -> None:
        self.real, self.clock = real, clock

    def resolve(self, symbol: str) -> Any:
        return self.real.resolve(symbol)

    def get_bars(self, symbol: str, interval: Interval, *, limit: int = 5000, **kw: Any) -> Any:
        full = self.real.get_bars(symbol, interval, limit=10**9, **kw)
        frame = full.frame.take(full.frame.time < self.clock[0])
        return replace(full, frame=frame.take(slice(-limit, None)))


@pytest.fixture
def clock() -> list[float]:
    return [0.0]


@pytest.fixture
def service(
    e2e_client: TestClient, clock: list[float], monkeypatch: pytest.MonkeyPatch
) -> AlertService:
    s = cast(AlertService, cast(FastAPI, e2e_client.app).state.alerts)
    count = itertools.count()
    monkeypatch.setattr(alerts_module.uuid, "uuid4", lambda: uuid.UUID(int=next(count)))
    real = s._bars  # pyright: ignore[reportPrivateUsage]
    s._bars = cast(BarService, Revealed(real, clock))  # pyright: ignore[reportPrivateUsage]
    s._clock = lambda: clock[0]  # pyright: ignore[reportPrivateUsage]
    s._start = lambda: None  # pyright: ignore[reportPrivateUsage]  # the test checks itself
    s._started = 0.0  # pyright: ignore[reportPrivateUsage]  # nothing is late unless a test says
    return s


def _daily(e2e_client: TestClient, symbol: str = "AAPL") -> BarsResult:
    real = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    return real.get_bars(symbol, Interval.D1, limit=10**9)


def _after_close(result: BarsResult, i: int) -> float:
    """An hour after bar ``i`` closed: it is the last closed bar."""
    return float(close_times(result.frame.time[i : i + 1], Interval.D1, result.symbol)[0]) + 3600


def _verdicts(result: BarsResult) -> np.ndarray:
    """Price above SMA 20, computed here on its own (NaN during the warm-up: undecided)."""
    close = result.frame.close
    sma = np.convolve(close, np.ones(20) / 20, mode="full")[: len(close)]
    v = (close > sma).astype(np.int8)
    v[:19] = -1
    return v


def _check(service: AlertService) -> list[Any]:
    before = service.snapshot().seq
    service._check()  # pyright: ignore[reportPrivateUsage]
    return [f for f in service.snapshot().log if f.seq > before]


def _watch(client: TestClient, trigger: str = "every", **rule: Any) -> dict[str, Any]:
    body = {
        "symbol": rule.pop("symbol", "AAPL"),
        "title": "Above SMA 20",
        "trigger": trigger,
        "rule": {"kind": "watcher", "filters": ABOVE, **rule},
    }
    made = client.post("/api/alerts", json=body)
    assert made.status_code == 201, made.text
    return made.json()


@pytest.mark.parametrize("trigger", ["every", "rearm"])
def test_history_never_fires_and_each_check_fires_the_newest_edge(
    e2e_client: TestClient, service: AlertService, clock: list[float], trigger: str
) -> None:
    result = _daily(e2e_client)
    v = _verdicts(result)
    n = len(result.frame)
    i0, i1, i2 = n - 300, n - 200, n - 100
    clock[0] = _after_close(result, i0)
    _watch(e2e_client, trigger)
    assert _check(service) == []  # its first check takes the state: history never fires
    knobs: dict[str, Any] = {"trigger": trigger, "rearm_bars": 3, "cooldown": 0}
    want, _ = step(v[: i0 + 1], WatchState(checked=0), fire=False, **knobs)
    for a, b in ((i0, i1), (i1, i2)):
        clock[0] = _after_close(result, b)
        fired = _check(service)
        want, edges = step(v[a + 1 : b + 1], want, **knobs)
        assert edges, "the window must hold an edge"
        assert len(fired) == 1
        k = a + 1 + edges[-1]
        assert (
            fired[0].bar
            == datetime.fromtimestamp(int(result.frame.time[k]), UTC).date().isoformat()
        )
        assert fired[0].earlier == len(edges) - 1
        assert fired[0].price == pytest.approx(float(result.frame.close[k]))
        assert not fired[0].late
        assert fired[0].kind == "watcher"
    state = service.snapshot().alerts[0].states["AAPL"]
    assert (state.met, state.armed, state.false_run) == (want.met, want.armed, want.false_run)
    assert _check(service) == []  # no new bar: nothing


def test_a_watcher_held_for_bars_fires_on_the_last_of_them_and_the_board_counts_down(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """LK7: ``hold_bars`` 3 fires on the third close above the SMA in a row, not on the first."""
    result = _daily(e2e_client)
    v = _verdicts(result)
    k = next(i for i in range(3000, 5000) if v[i - 1 : i + 4].tolist() == [0, 1, 1, 1, 1])
    clock[0] = _after_close(result, k - 1)
    _watch(e2e_client, hold_bars=3)
    _check(service)
    seen: list[tuple[int, str, int | None]] = []
    for bar in range(k, k + 4):
        clock[0] = _after_close(result, bar)
        fired = _check(service)
        (row,) = e2e_client.get("/api/board").json()["rows"]
        seen.append((len(fired), row["state"], row.get("hold_in")))
    assert seen == [(0, "not_met", 2), (0, "not_met", 1), (1, "fired", None), (0, "met", None)]


def test_a_bar_that_closed_after_it_was_made_fires_at_its_first_check(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    v = _verdicts(result)
    k = next(i for i in range(3000, 4000) if v[i] == 1 and v[i - 1] == 0)
    clock[0] = _after_close(result, k - 1)
    _watch(e2e_client)  # made before bar k closed, checked first after it
    clock[0] = _after_close(result, k)
    fired = _check(service)
    assert [f.earlier for f in fired] == [0]


def test_a_missed_bar_fires_once_marked_late_after_a_restart(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 300)
    _watch(e2e_client)
    _check(service)
    clock[0] = _after_close(result, n - 200)
    service._started = clock[0]  # pyright: ignore[reportPrivateUsage]  # the app started now
    fired = _check(service)
    assert len(fired) == 1
    assert fired[0].late
    assert fired[0].earlier >= 1  # the missed bars' edges counted, one message


def test_a_watchlist_fires_per_symbol_and_the_message_names_the_values(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    saved = e2e_client.put(
        "/api/watchlists/Tech", json={"revision": 0, "sections": [{"title": "T", "symbols":
                                                                   ["AAPL", "MSFT", "NVDA"]}]},
    )  # fmt: skip
    assert saved.status_code == 200, saved.text
    result = _daily(e2e_client)
    n = len(result.frame)
    clock[0] = _after_close(result, n - 600)
    made = _watch(e2e_client, scope={"watchlist": "Tech"})
    assert made["symbol"] == "*"
    _check(service)
    clock[0] = _after_close(result, n - 300)
    fired = _check(service)
    assert sorted(f.symbol for f in fired) == ["AAPL", "MSFT", "NVDA"]
    title = next(f.title for f in fired if f.symbol == "AAPL")
    assert title.startswith("Above SMA 20: Price ")
    assert " > SMA 20 " in title
    listed = e2e_client.get("/api/alerts").json()["alerts"]
    assert set(listed[0]["states"]) == {"AAPL", "MSFT", "NVDA"}


def test_a_gap_longer_than_the_bars_read_takes_the_state_without_firing(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 300)
    _watch(e2e_client)
    _check(service)
    clock[0] = _after_close(result, 300 + 600 + 500 + 10)  # past the tail and the catch-up
    assert _check(service) == []
    alert = service.snapshot().alerts[0]
    assert alert.note is not None
    assert "without firing" in alert.note


def test_the_cap_refuses_a_save_over_it(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    clock[0] = _after_close(_daily(e2e_client), 3000)
    service._notifications = lambda: Notifications(watcher_cap=10)  # pyright: ignore[reportPrivateUsage]
    refused = e2e_client.post(
        "/api/alerts",
        json={"symbol": "AAPL", "title": "All", "trigger": "every",
              "rule": {"kind": "watcher", "filters": ABOVE, "scope": {"universe": "trading"}}},
    )  # fmt: skip
    assert refused.status_code == 422
    assert "over the cap of 10" in refused.json()["detail"]
    assert e2e_client.get("/api/alerts").json()["alerts"] == []


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"trigger": "once"}, "rearm or every"),
        ({"interval": "5m", "filters": {"groups": [{"rows": [
            {"left": {"field": "change_pct"}, "op": "gt", "right": {"value": 1}}]}]}},
         "daily field"),
        ({"filters": {"indicators": [{"id": "obv"}], "groups": [{"rows": [
            {"left": {"indicator": 0, "output": "obv"}, "op": "gt", "right": {"value": 1}}]}]}},
         "whole history"),
        ({"extended": True}, "extended hours are on 1m to 30m bars"),
        ({"filters": {"groups": []}}, "at least one row"),
        ({"filters": FRESH, "hold_bars": 2}, "a rule held for 1 bar"),
        ({"filters": {"groups": [{"rows": [{**FRESH["groups"][0]["rows"][0], "until": 6}]}]}},
         "without `until`"),
    ],
)  # fmt: skip
def test_rules_a_watcher_refuses(
    e2e_client: TestClient, service: AlertService, change: dict[str, Any], says: str
) -> None:
    trigger = change.pop("trigger", "every")
    rule = {"kind": "watcher", "filters": ABOVE, **change}
    refused = e2e_client.post(
        "/api/alerts", json={"symbol": "AAPL", "title": "x", "trigger": trigger, "rule": rule}
    )
    assert refused.status_code == 422
    assert says in refused.text


def test_a_stored_watcher_held_on_a_bars_age_is_not_lost(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """Refused when it is made (LK16), kept when an older version stored it."""
    clock[0] = _after_close(_daily(e2e_client), 3000)
    made = _watch(e2e_client, filters=FRESH)
    old = {**made, "rule": {**made["rule"], "hold_bars": 5}}
    assert Alert.model_validate(old).rule.model_dump()["hold_bars"] == 5


def test_pausing_and_resuming_takes_the_state_afresh(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 3000)
    made = _watch(e2e_client)
    _check(service)
    paused = e2e_client.put(f"/api/alerts/{made['id']}", json={"active": False})
    assert paused.status_code == 200, paused.text
    clock[0] = _after_close(result, 3200)
    resumed = e2e_client.put(f"/api/alerts/{made['id']}", json={"active": True})
    assert resumed.status_code == 200, resumed.text
    assert _check(service) == []  # what happened while paused is history


def test_an_undone_delete_posts_a_watchlist_watcher_back(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    """The panel's Undo posts what it read (``parseAlert``'s body): symbol ``*``, rearm_pct."""
    saved = e2e_client.put(
        "/api/watchlists/Tech", json={"revision": 0, "sections": [{"title": "T", "symbols":
                                                                   ["AAPL", "MSFT"]}]},
    )  # fmt: skip
    assert saved.status_code == 200, saved.text
    clock[0] = _after_close(_daily(e2e_client), 3000)
    made = _watch(e2e_client, trigger="rearm", scope={"watchlist": "Tech"})
    assert e2e_client.delete(f"/api/alerts/{made['id']}").status_code == 204
    body = {k: made[k] for k in ("symbol", "title", "trigger", "active", "rule", "rearm_pct")}
    again = e2e_client.post("/api/alerts", json=body)
    assert again.status_code == 201, again.text
    assert again.json()["rule"]["scope"] == {"watchlist": "Tech", "universe": None}


PRICE = {"symbol": "AAPL", "title": "Above 1,000", "trigger": "once",
         "rule": {"kind": "price", "level": 1000}}  # fmt: skip


def test_a_deleted_watchlist_or_a_lowered_cap_refuses_no_other_alert(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    saved = e2e_client.put(
        "/api/watchlists/Tech", json={"revision": 0, "sections": [{"title": "T", "symbols":
                                                                   ["AAPL", "MSFT", "NVDA"]}]},
    )  # fmt: skip
    assert saved.status_code == 200, saved.text
    clock[0] = _after_close(_daily(e2e_client), 3000)
    made = _watch(e2e_client, scope={"watchlist": "Tech"})
    low = Notifications().model_copy(update={"watcher_cap": 2})  # under Settings' floor, for 3
    service._notifications = lambda: low  # pyright: ignore[reportPrivateUsage]
    price = e2e_client.post("/api/alerts", json=PRICE)
    assert price.status_code == 201, price.text  # 3 pairs held over a cap of 2: new pairs only
    more = {"symbol": "AAPL", "title": "x", "trigger": "every",
            "rule": {"kind": "watcher", "filters": ABOVE}}  # fmt: skip
    assert e2e_client.post("/api/alerts", json=more).status_code == 422  # a new pair is refused
    gone = e2e_client.delete("/api/watchlists/Tech", params={"revision": saved.json()["revision"]})
    assert gone.status_code == 204, gone.text
    assert e2e_client.post("/api/alerts", json=PRICE).status_code == 201
    paused = e2e_client.put(f"/api/alerts/{made['id']}", json={"active": False})
    assert paused.status_code == 200, paused.text
    resumed = e2e_client.put(f"/api/alerts/{made['id']}", json={"active": True})
    assert resumed.status_code == 200, resumed.text  # it watches nothing now
    _check(service)
    held = next(a for a in service.snapshot().alerts if a.id == made["id"])
    assert held.note is not None
    assert "Tech" in held.note
