"""``POST /api/plane`` (LK10) on the e2e universe: the axes are the watcher's own numbers on its own
closed bars, its verdict there is the Watch board's, a pair and an expression read the chart's
bars, a replay's cursor ends them, and what has no plane says why."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.data.alerts import AlertService
from tests.api.test_lanes import DEEP, at, clock, service, watcher
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
)

__all__ = ["at", "clock", "service"]  # its fixtures

PAIR = {"kind": "pair", "x": "rsi(14)", "y": "adx(14).adx"}


def plane(client: TestClient, of: dict[str, Any], **more: Any) -> dict[str, Any]:
    got = client.post("/api/plane", json={"symbol": "AAPL", "of": of, **more})
    assert got.status_code == 200, got.text
    return got.json()


def refused(client: TestClient, of: dict[str, Any], **more: Any) -> str:
    got = client.post("/api/plane", json={"symbol": "AAPL", "of": of, **more})
    assert got.status_code == 422, got.text
    return got.json()["detail"]


def shaded(p: dict[str, Any]) -> bool:
    x, y = p["x"]["values"][-1], p["y"]["values"][-1]
    return any(a <= x <= b and c <= y <= d for a, b, c, d in p["region"])


@pytest.mark.usefixtures("at")
def test_a_watchers_plane_stands_at_its_last_closed_bar_and_agrees_with_the_board(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    made = None
    seen: set[bool] = set()
    for k in range(3000, 3060, 5):
        clock[0] = _after_close(result, k)
        made = made or _watch(e2e_client, filters=DEEP)
        _check(service)
        (row,) = e2e_client.get("/api/board").json()["rows"]
        got = plane(e2e_client, watcher(made), bars=60)
        assert len(got["time"]) == len(got["met"]) == len(got["x"]["values"]) == 60
        assert got["time"][-1] == datetime.fromtimestamp(row["bar"], UTC).date().isoformat()
        assert got["quantities"] == [
            "Price vs SMA 20", "RSI 14 RSI", "Price vs sma(10)", "rsi(7)", "Price vs open",
        ]  # fmt: skip
        assert got["quantities"][:2] == [got["x"]["label"], got["y"]["label"]]
        assert (got["x"]["kind"], got["y"]["kind"]) == ("percent", "number")
        assert (got["interval"], got["adjusted"]) == ("1D", True)
        met = row["needed"] == 0
        assert (got["met"][-1] == "1") is met
        assert shaded(got) is met
        seen.add(met)
    assert seen == {True, False}
    assert made is not None
    # The places picked, and those an edited rule has no longer.
    other = plane(e2e_client, watcher(made), x=3, y=4)
    assert (other["x"]["label"], other["y"]["label"]) == ("rsi(7)", "Price vs open")
    gone = plane(e2e_client, watcher(made), x=9, y=2)
    assert (gone["x"]["label"], gone["y"]["label"]) == ("Price vs SMA 20", "Price vs sma(10)")


def test_a_pair_reads_the_charts_bars_with_a_condition_or_none(e2e_client: TestClient) -> None:
    alone = plane(e2e_client, PAIR)
    assert alone["region"] is None
    assert set(alone["met"]) == {"-"}
    assert len(alone["time"]) == 250
    both = plane(e2e_client, {**PAIR, "condition": "rsi(14) < 45 and adx(14) > 20"})
    assert both["x"] == {
        **alone["x"],
        "lines": [45.0],
        "lo": both["x"]["lo"],
        "hi": both["x"]["hi"],
    }
    assert both["region"] == [[both["x"]["lo"], 45.0, 20.0, both["y"]["hi"]]]
    assert "1" in both["met"]
    for k, state in enumerate(both["met"]):
        point = both["x"]["values"][k] < 45 and both["y"]["values"][k] > 20
        assert (state == "1") is point


def test_a_replays_cursor_is_the_last_bar(e2e_client: TestClient) -> None:
    whole = plane(e2e_client, PAIR)
    day = whole["time"][-40]
    end = int(datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp())
    cut = plane(e2e_client, PAIR, at={"time": end, "interval": "1D"}, bars=100)
    assert cut["time"][-1] == day
    assert cut["x"]["values"][-1] == whole["x"]["values"][-40]
    assert "Two closed bars" in refused(e2e_client, PAIR, at={"time": 0, "interval": "1D"})
    # On an hourly replay the day is known at its last hour's close, not before.
    opened = end + (14 * 60 + 30) * 60
    for bar, known in ((opened, whole["time"][-41]), (opened + 6 * 3600, day)):
        got = plane(e2e_client, PAIR, at={"time": bar, "interval": "1h"})
        assert got["time"][-1] == known


def test_an_expression_indicators_rule_and_intraday_bars(e2e_client: TestClient) -> None:
    of = {"kind": "expression", "text": "rsi(14) < 30", "interval": "5m", "adjusted": False}
    got = plane(e2e_client, of)
    assert got["quantities"] == ["rsi(14)", "rsi(14): 5-bar change"]
    assert (got["interval"], got["adjusted"]) == ("5m", False)
    assert isinstance(got["time"][-1], int)


@pytest.mark.parametrize(
    ("of", "says"),
    [
        ({**PAIR, "y": "rsi(14)"}, "two different numbers"),
        ({**PAIR, "y": "close > open"}, "not a number"),
        ({**PAIR, "condition": "rsi(14)"}, "not a true/false condition"),
        ({**PAIR, "x": "rsi("}, "col "),
        ({**PAIR, "x": "$mine"}, "saved expression"),
        ({"kind": "expression", "text": "held(close > 5, 3)"}, "compares no numbers"),
        ({"kind": "expression", "text": "close"}, "is a number"),
    ],
)
def test_what_has_no_plane_says_why(e2e_client: TestClient, of: dict[str, Any], says: str) -> None:
    assert says in refused(e2e_client, of)
