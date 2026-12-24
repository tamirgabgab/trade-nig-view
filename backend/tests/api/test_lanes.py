"""``POST /api/lanes`` (LK9) on the e2e universe: a watcher's lanes at the last closed bar are the
Watch board's conditions, its firings the check's own (in the log or not), the forming bar has
lanes and no mark, a window moves nothing, an expression's lane is its indicator's line on the
chart's bars, and what has no lanes says why."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis.watch import WatchState, step
from app.api import lanes as lanes_api
from app.api.deps import get_bar_service
from app.api.screens import SECTORS
from app.data.alerts import AlertService, ResearchFeed
from app.data.bar_service import BarsResult
from app.indicators.core import sma
from tests.api.test_watchers import (
    ABOVE,
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    _verdicts,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)

__all__ = ["clock", "service"]  # its fixtures: the clock the test moves, the revealed bars

END = 4_000_000_000
#: Two groups, a gate inside an expression, a cross and a constant side.
DEEP = {
    "indicators": [{"id": "sma", "params": {"length": 20}}, {"id": "rsi"}],
    "groups": [
        {"op": "or", "rows": [
            {"left": {"field": "price"}, "op": "gt", "right": {"indicator": 0, "output": "ma"}},
            {"left": {"indicator": 1, "output": "rsi"}, "op": "lt", "right": {"value": 45}},
        ]},
        {"op": "at_least", "k": 1, "rows": [
            {"left": {"expr": "at_least(2, close > sma(10), rsi(7) < 50, close > open)"}},
            {"left": {"field": "price"}, "op": "crosses_above",
             "right": {"indicator": 0, "output": "ma"}},
        ]},
    ],
}  # fmt: skip


def lanes(client: TestClient, of: dict[str, Any], **more: Any) -> dict[str, Any]:
    body = {"symbol": "AAPL", "of": of, "start": 0, "end": END, **more}
    got = client.post("/api/lanes", json=body)
    assert got.status_code == 200, got.text
    return got.json()


def watcher(made: dict[str, Any]) -> dict[str, Any]:
    return {"kind": "watcher", "alert_id": made["id"]}


@pytest.fixture
def at(
    e2e_client: TestClient, service: AlertService, clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    """The lanes read the alerts' bars and clock."""
    monkeypatch.setattr(lanes_api, "now", lambda: clock[0])
    app = cast(FastAPI, e2e_client.app)
    app.dependency_overrides[get_bar_service] = lambda: service._bars  # pyright: ignore[reportPrivateUsage]


@pytest.mark.usefixtures("at")
def test_the_lanes_at_the_last_closed_bar_are_the_boards_conditions(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
) -> None:
    result = _daily(e2e_client)
    seen: set[bool] = set()
    made = None
    for k in range(3000, 3040, 5):
        clock[0] = _after_close(result, k)
        made = made or _watch(e2e_client, filters=DEEP)
        _check(service)
        (row,) = e2e_client.get("/api/board").json()["rows"]
        got = lanes(e2e_client, watcher(made), toggled=[5])
        last = got["closed"] - 1
        assert got["time"][last] == datetime.fromtimestamp(row["bar"], UTC).date().isoformat()
        rule, *under = got["lanes"]
        assert rule["states"][last] == ("1" if row["needed"] == 0 else "0")
        heads = [x for x in under if x["depth"] == 1]
        assert [x["label"] for x in heads] == ["any of", "at least 1 of 2"]
        conditions = [x for x in under if x["depth"] > 1]
        assert len(conditions) == len(row["conditions"]) == 7
        for lane, c in zip(conditions, row["conditions"], strict=True):
            assert (lane["label"], lane["depth"] - 2) == (c["label"], c.get("depth", 0))
            assert lane["states"][last] == ("1" if c["met"] else "0")
            assert lane["kind"] == c["kind"]
            for side in ("left", "right"):
                if lane.get(side) is not None and c[side] is not None:
                    assert lane[side][last] == pytest.approx(c[side], rel=1e-9)
            seen.add(c["met"])
    assert seen == {True, False}


@pytest.mark.usefixtures("at")
def test_a_firing_in_the_log_is_full_and_the_earlier_ones_would_have_fired(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
) -> None:
    result = _daily(e2e_client)
    v = _verdicts(result)
    k = next(i for i in range(3000, 3500) if v[i] == 1 and v[i - 1] == 0)
    clock[0] = _after_close(result, k - 1)
    made = _watch(e2e_client)
    _check(service)
    clock[0] = _after_close(result, k)
    assert len(_check(service)) == 1
    got = lanes(e2e_client, watcher(made))
    assert got["closed"] == k + 1
    _, fires = step(v[: k + 1], WatchState(checked=0), trigger="every", rearm_bars=3, cooldown=0)
    # A close equal to its average (18.018 / 20 on bar 377): the last digit's rounding decides, not
    # the same in the rule and in `_verdicts` on every platform, so an edge there is not compared.
    close = result.frame.close[: k + 1]
    tied = np.flatnonzero(np.isclose(close[19:], sma(close, 20)[19:], rtol=1e-12, atol=0)) + 19
    assert 0 < len(tied) < 5
    skipped = {*tied.tolist(), *(tied + 1).tolist()}
    assert k not in skipped
    assert [(m["at"], m["kind"]) for m in got["marks"] if m["at"] not in skipped] == [
        *((i, "would") for i in fires if i != k and i not in skipped), (k, "fired"),
    ]  # fmt: skip
    assert got["marks"][-1]["text"] == "Fired"
    # on another symbol (its bars start later) the rule is computed and the log has nothing of it
    clock[0] = _after_close(result, 6100)
    other = lanes(e2e_client, watcher(made), symbol="MSFT")
    assert {m["kind"] for m in other["marks"]} == {"would"}


@pytest.mark.usefixtures("at")
def test_a_window_moves_nothing_and_a_symbol_without_bars_there_is_empty(
    e2e_client: TestClient,
    service: AlertService,
    clock: list[float],
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 3500)
    made = _watch(e2e_client, "rearm", filters=DEEP, rearm_bars=3, cooldown=4, hold_bars=2)
    whole = lanes(e2e_client, watcher(made), toggled=[5])
    a, b = 3000, 3400
    ends = {"start": int(result.frame.time[a]), "end": int(result.frame.time[b])}
    part = lanes(e2e_client, watcher(made), toggled=[5], **ends)
    assert part["time"] == whole["time"][a : b + 1]
    assert part["closed"] == b - a + 1
    for x, y in zip(whole["lanes"], part["lanes"], strict=True):
        assert x["states"][a : b + 1] == y["states"]
        assert (x.get("left") or [])[a : b + 1] == (y.get("left") or [])
    assert part["marks"] == [{**m, "at": m["at"] - a} for m in whole["marks"] if a <= m["at"] <= b]
    assert {m["kind"] for m in part["marks"]} == {"would", "swallowed"}
    empty = lanes(e2e_client, watcher(made), start=0, end=1)
    assert (empty["time"], empty["lanes"], empty["marks"]) == ([], [], [])


def test_the_forming_bar_has_lanes_and_no_mark(
    e2e_client: TestClient, service: AlertService, clock: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    result = _daily(e2e_client)
    v = _verdicts(result)
    k = len(v) - 1
    clock[0] = _after_close(result, k)
    made = _watch(e2e_client)
    monkeypatch.setattr(lanes_api, "now", lambda: _after_close(result, k) - 5 * 3600)  # still open
    got = lanes(e2e_client, watcher(made))
    assert (len(got["time"]), got["closed"]) == (k + 1, k)
    assert len(got["lanes"][0]["states"]) == k + 1
    assert all(m["at"] < k for m in got["marks"])


def research(service: AlertService, own: BarsResult) -> None:
    """ZTS, not in the trading universe, is a member of the research one with ``own``'s bars."""
    info = own.symbol.model_copy(update={"symbol": "ZTS", "sector": SECTORS[3]})
    service._research = ResearchFeed(  # pyright: ignore[reportPrivateUsage]
        lambda: True, lambda _: [info], lambda _, tail: own.frame.take(slice(-tail, None)),
        {"ZTS": info}.get,
    )  # fmt: skip


@pytest.mark.usefixtures("at")
def test_a_research_watchers_member_is_read_on_its_own_bars_and_sector(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    own = _daily(e2e_client, "MSFT")
    clock[0] = _after_close(own, len(own.frame) - 1)
    research(service, own)
    sector = {"left": {"field": "sector"}, "op": "in", "right": {"values": [3]}}
    filters = {**ABOVE, "groups": [{"rows": [*ABOVE["groups"][0]["rows"], sector]}]}
    made = _watch(e2e_client, symbol="*", filters=filters, scope={"universe": "research"})
    rule, price, member = lanes(e2e_client, watcher(made), symbol="ZTS")["lanes"]
    assert set(member["states"]) == {"1"}
    expected = "".join({1: "1", 0: "0", -1: "-"}[x] for x in _verdicts(own).tolist())
    assert price["states"] == rule["states"] == expected
    # a symbol of the chart that is no member is read on the chart's bars, in its own sector
    assert "1" not in lanes(e2e_client, watcher(made))["lanes"][2]["states"]


def occurrences(client: TestClient, of: dict[str, Any], symbol: str = "AAPL") -> dict[str, Any]:
    got = client.post("/api/occurrences", json={"symbol": symbol, "of": of})
    assert got.status_code == 200, got.text
    return got.json()


def marked(got: dict[str, Any]) -> list[str]:
    """The bars the lanes mark as firings."""
    return [got["time"][m["at"]] for m in got["marks"] if m["kind"] != "swallowed"]


@pytest.mark.usefixtures("at")
def test_a_watchers_occurrences_are_its_lanes_firings_in_the_log_or_not(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    v = _verdicts(result)
    k = next(i for i in range(3000, 3500) if v[i] == 1 and v[i - 1] == 0)
    clock[0] = _after_close(result, k - 1)
    made = _watch(e2e_client, "rearm", filters=ABOVE, rearm_bars=3, cooldown=4, hold_bars=1)
    held = _watch(e2e_client, "rearm", filters=DEEP, rearm_bars=3, cooldown=4, hold_bars=2)
    _check(service)
    clock[0] = _after_close(result, k)
    _check(service)
    for one in (made, held):
        whole = lanes(e2e_client, watcher(one))
        got = occurrences(e2e_client, watcher(one))
        assert got["time"] == marked(whole)
        assert got["bars"] == whole["closed"] == k + 1
    assert any(m["kind"] == "swallowed" for m in lanes(e2e_client, watcher(held))["marks"])


def test_an_expressions_occurrences_are_where_it_becomes_true_on_closed_bars(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    result = _daily(e2e_client)
    before, last = result.frame.close[-2:]
    assert last > before
    of = {"kind": "expression", "text": f"close > {(before + last) / 2}"}
    whole = occurrences(e2e_client, of)
    assert whole["time"] == marked(lanes(e2e_client, of))
    k = len(result.frame) - 1
    newest = datetime.fromtimestamp(int(result.frame.time[k]), UTC).date().isoformat()
    assert (whole["bars"], whole["time"][-1]) == (k + 1, newest)
    # While that bar is still forming it is none of them, and the earlier ones stand.
    monkeypatch.setattr(lanes_api, "now", lambda: _after_close(result, k) - 5 * 3600)
    got = occurrences(e2e_client, of)
    assert (got["bars"], got["time"]) == (k, whole["time"][:-1])


TEXT = "at_least(2, close > sma(10), rsi(7) < 50, close > open)"


@pytest.mark.parametrize("transform", ["none", "heikin_ashi"])
def test_an_expressions_lane_is_its_line_on_the_charts_bars(
    e2e_client: TestClient, transform: str
) -> None:
    line = e2e_client.post("/api/indicators/compute", json={
        "id": "expr", "params": {"expression": TEXT}, "symbol": "AAPL", "interval": "1D",
        "transform": transform, "limit": 400,
    })  # fmt: skip
    assert line.status_code == 200, line.text
    want = line.json()
    first = date.fromisoformat(want["time"][0])
    start = int(datetime(first.year, first.month, first.day, tzinfo=UTC).timestamp())
    got = lanes(e2e_client, {"kind": "expression", "text": TEXT, "transform": transform},
                start=start, toggled=[0])  # fmt: skip
    assert got["time"] == want["time"]
    values = want["outputs"]["value"]
    assert got["lanes"][0]["states"] == "".join("-" if x is None else str(int(x)) for x in values)
    assert [x["depth"] for x in got["lanes"]] == [0, 1, 1, 1]
    states = got["lanes"][0]["states"]
    rises = [k for k in range(1, len(states)) if states[k - 1 : k + 1] == "01"]
    marks = [m["at"] for m in got["marks"] if m["at"] > 0]
    assert marks == [k for k in rises if k < got["closed"]]
    assert {m["text"] for m in got["marks"]} == {"Became true"}


def test_a_buss_bits_are_its_lanes_own_and_change_no_other(e2e_client: TestClient) -> None:
    of = {"kind": "expression", "text": TEXT}
    plain = lanes(e2e_client, of)
    one, two, three = plain["lanes"][1:]
    got = lanes(e2e_client, of, buses={"3": [three["id"], one["id"]], "4": [98, 99]})
    rule, bus, rest = got["lanes"]
    assert (rule, rest, got["marks"]) == (plain["lanes"][0], two, plain["marks"])
    assert (bus["id"], bus["states"], bus["folds"]) == (-3, "", True)
    assert bus["bits"] == [{k: x[k] for k in ("id", "label", "states")} for x in (one, three)]
    alone = {"symbol": "AAPL", "of": of, "start": 0, "end": END, "buses": {"1": [1]}}
    assert e2e_client.post("/api/lanes", json=alone).status_code == 422


def test_what_has_no_lanes_says_why(e2e_client: TestClient, service: AlertService) -> None:
    def refused(of: dict[str, Any], **more: Any) -> tuple[int, str]:
        body = {"symbol": "AAPL", "of": of, "start": 0, "end": END, **more}
        got = e2e_client.post("/api/lanes", json=body)
        found = e2e_client.post("/api/occurrences", json={"symbol": body["symbol"], "of": of})
        assert (found.status_code, found.json()) == (got.status_code, {
            **got.json(), "instance": "/api/occurrences",
        })  # fmt: skip
        return got.status_code, got.json()["detail"]

    status, why = refused({"kind": "expression", "text": "close - open"})
    assert (status, "compare it" in why) == (422, True)
    assert refused({"kind": "expression", "text": "close >"})[0] == 422
    assert refused({"kind": "watcher", "alert_id": "gone"}) == (404, "This watcher was deleted")
    price = e2e_client.post("/api/alerts", json={
        "symbol": "AAPL", "title": "Up", "rule": {"kind": "price", "level": 1e6},
    })  # fmt: skip
    assert price.status_code == 201, price.text
    status, why = refused(watcher(price.json()))
    assert (status, "no rows" in why) == (422, True)
    assert refused(watcher(_watch(e2e_client)), symbol="NOPE")[0] == 404


def test_the_lanes_store_nothing(e2e_client: TestClient, service: AlertService) -> None:
    made = _watch(e2e_client, filters=ABOVE)
    before = service.snapshot()
    lanes(e2e_client, watcher(made))
    occurrences(e2e_client, watcher(made))
    assert service.snapshot() == before
