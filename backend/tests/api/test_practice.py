"""``/api/practice`` (B6): orders through the engine (fills at the next open, reversals, a stop per
order, the cursor), the comparison against ``/api/backtest`` over the same bars, sessions kept; and
``/api/backtest``'s replay cursor."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_strategies import SMA_CROSS

STRATEGY = SMA_CROSS | {"sizing": {"kind": "equity", "value": 100}}


def _bars(api: TestClient) -> list[str]:
    body = api.get("/api/bars", params={"symbol": "AAPL", "interval": "1D", "limit": 20000}).json()
    return [b["time"] for b in body["bars"]]


def _practice(api: TestClient, path: str = "run", **body: Any) -> Any:
    r = api.post(f"/api/practice/{path}", json={"symbol": "AAPL", "strategy": STRATEGY} | body)
    assert r.status_code == 200, r.text
    return r.json()


def test_orders_fill_at_the_next_open(api: TestClient) -> None:
    times = _bars(api)
    start, cursor = times[5000], times[5100]
    orders = [
        {"time": times[5010], "action": "buy"},
        {"time": times[5020], "action": "sell"},  # a reversal: out of the long, into a short
        {"time": times[5030], "action": "close"},
        {"time": times[5040], "action": "buy", "stop_pct": 2},
        {"time": times[5100], "action": "sell"},  # on the cursor: nothing to fill at yet
    ]
    body = _practice(api, start=start, cursor=cursor, orders=orders)
    trades = body["trades"]
    assert [(t["side"], t["entry_time"], t["exit_time"]) for t in trades[:2]] == [
        ("long", times[5011], times[5021]),
        ("short", times[5021], times[5031]),
    ]
    assert [t["reason"] for t in trades[:2]] == ["exit", "exit"]
    assert trades[0]["r_multiple"] is None  # no stop
    stopped = trades[2]
    assert stopped["entry_time"] == times[5041]
    assert stopped["r_multiple"] is not None  # its own stop, 2 % from the fill
    if stopped["reason"] == "stop":
        assert stopped["exit_price"] == pytest.approx(stopped["entry_price"] * 0.98)
    else:  # still open at the cursor: closed at its close
        assert (stopped["reason"], stopped["exit_time"], body["open_at_end"]) == (
            "end",
            cursor,
            True,
        )
    assert body["time"] == times[5000:5101]
    assert len(body["equity"]) == body["bars"] == 101
    assert body["you"]["trades"] == len(trades)
    assert body["strategy"] is None  # only when asked


def test_the_comparison_is_the_backtest_over_the_same_bars(api: TestClient) -> None:
    times = _bars(api)
    start, cursor = times[4000], times[4500]
    body = _practice(api, start=start, cursor=cursor, compare=True)
    assert body["you"]["trades"] == 0
    assert body["equity"][-1] == pytest.approx(100_000)  # no order: the cash, untouched
    backtest = api.post(
        "/api/backtest",
        json={"symbol": "AAPL", "strategy": STRATEGY, "start": start, "cursor": cursor},
    ).json()
    assert body["strategy"] == backtest["strategy"]
    assert body["buy_and_hold"] == backtest["buy_and_hold"]
    assert body["strategy_equity"] == pytest.approx(backtest["equity"])


def test_a_replay_cursor_ends_the_backtest_there(api: TestClient) -> None:
    times = _bars(api)

    def run(**extra: Any) -> Any:
        return api.post(
            "/api/backtest", json={"symbol": "AAPL", "strategy": SMA_CROSS} | extra
        ).json()

    cut, until = run(cursor=times[3000]), run(until=times[3000])
    assert cut["time"][-1] == times[3000]
    assert cut["strategy"] == until["strategy"]
    assert cut["trades"] == until["trades"]
    luck = api.post("/api/evaluate/luck", json={"symbol": "AAPL", "strategy": SMA_CROSS}).json()
    assert luck["trials"] == 1  # the replay's partial runs are not trials


def test_sessions_are_kept_listed_and_deleted(api: TestClient) -> None:
    times = _bars(api)
    orders = [{"time": times[6000], "action": "buy"}, {"time": times[6050], "action": "close"}]
    saved = _practice(api, "sessions", start=times[5990], cursor=times[6100], orders=orders)
    session = saved["session"]
    assert session["request"]["compare"] is True
    assert (session["first"], session["last"]) == (times[5990], times[6100])
    assert session["you"]["trades"] == 1
    assert session["strategy"]["trades"] >= 0
    listed = api.get("/api/practice/sessions").json()
    assert [s["id"] for s in listed] == [saved["id"]]
    r = api.delete(f"/api/practice/sessions/{saved['id']}", params={"revision": saved["revision"]})
    assert r.status_code == 204
    assert api.get("/api/practice/sessions").json() == []


def test_a_practice_that_starts_after_its_cursor_is_refused(api: TestClient) -> None:
    times = _bars(api)
    r = api.post(
        "/api/practice/run",
        json={"symbol": "AAPL", "strategy": STRATEGY, "start": times[100], "cursor": times[50]},
    )
    assert r.status_code == 422


def test_what_a_practice_refuses(api: TestClient) -> None:
    times = _bars(api)

    def status(**body: Any) -> int:
        json = {"symbol": "AAPL", "strategy": STRATEGY} | body
        return api.post("/api/practice/run", json=json).status_code

    assert status(start=times[0], cursor=times[0]) == 422  # one bar: nothing to fill at yet
    assert status(start="bad", cursor=times[10]) == 422  # a 422, never a 500
    backwards = [
        {"time": times[20], "action": "buy"},
        {"time": times[15], "action": "close"},  # placed after a jump back: hindsight
    ]
    assert status(start=times[10], cursor=times[30], orders=backwards) == 422
    bad = api.post(
        "/api/backtest", json={"symbol": "AAPL", "strategy": SMA_CROSS, "cursor": "nope"}
    )
    assert bad.status_code == 422


def test_an_entry_without_a_size_is_counted(api: TestClient) -> None:
    times = _bars(api)
    risky = SMA_CROSS | {
        "sizing": {"kind": "risk", "value": 1},
        "exits": {"stop": {"kind": "percent", "value": 5}},
    }

    def run(stop: float | None) -> Any:
        order = {"time": times[5010], "action": "buy", "stop_pct": stop}
        return _practice(api, strategy=risky, start=times[5000], cursor=times[5050], orders=[order])

    bare, stopped = run(None), run(2)
    assert (bare["unsized"], bare["trades"]) == (1, [])  # a fixed risk needs this order's stop
    assert (stopped["unsized"], len(stopped["trades"])) == (0, 1)
