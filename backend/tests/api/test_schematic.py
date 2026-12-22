"""``POST /api/schematic`` (LK12) on the e2e universe: a watcher's blocks are its lanes bar by bar
and the Watch board's conditions at the last closed one, the answer ends at the bar asked for (on
another interval at the last one known by its close), a draft is drawn without a symbol, and what
cannot be drawn says why."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.schematic import MAX_BARS
from app.data.alerts import AlertService
from tests.api.test_lanes import DEEP, at, clock, lanes, service, watcher
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
)

__all__ = ["at", "clock", "service"]  # its fixtures


def drawn(client: TestClient, of: dict[str, Any], **more: Any) -> dict[str, Any]:
    got = client.post("/api/schematic", json={"symbol": "AAPL", "of": of, **more})
    assert got.status_code == 200, got.text
    return got.json()


def text(of: str, **bars: Any) -> dict[str, Any]:
    return {"kind": "expression", "text": of, **bars}


def seconds(day: str) -> int:
    return int(datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp())


@pytest.mark.usefixtures("at")
def test_a_watchers_blocks_are_its_lanes_and_the_boards_conditions(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    made = None
    seen: set[bool] = set()
    for k in range(3000, 3040, 5):
        clock[0] = _after_close(result, k)
        made = made or _watch(e2e_client, filters=DEEP)
        _check(service)
        (row,) = e2e_client.get("/api/board").json()["rows"]
        got = drawn(e2e_client, watcher(made), start=int(result.frame.time[k - 299]))
        read = lanes(e2e_client, watcher(made), toggled=[5])
        n = len(got["time"])
        assert n == 300
        assert got["time"] == read["time"][-n:]
        assert got["closed"] - n == read["closed"] - len(read["time"])
        assert (got["interval"], got["adjusted"], got["extended"]) == ("1D", True, False)
        blocks, lines = got["blocks"], got["lines"]
        root = blocks[got["root"]]
        assert root["states"] == read["lanes"][0]["states"][-n:]
        assert root["states"][got["closed"] - 1] == ("1" if row["needed"] == 0 else "0")
        # Each condition, a part of an expression too, by its text.
        words = {b["text"]: b for b in blocks}
        for lane, c in zip([x for x in read["lanes"] if x["depth"] > 1], row["conditions"],
                           strict=True):  # fmt: skip
            block = words[c["label"]]
            assert block["states"] == lane["states"][-n:]
            assert block["states"][got["closed"] - 1] == ("1" if c["met"] else "0")
            assert any(
                lines[p["line"]][p["start"] : p["end"]] == c["label"] for p in block["places"]
            )
            seen.add(c["met"])
        assert words["RSI 14 RSI"]["values"][-1] is not None
    assert seen == {True, False}


@pytest.mark.usefixtures("at")
def test_the_answer_ends_at_the_bar_asked_for(e2e_client: TestClient, clock: list[float]) -> None:
    clock[0] = _after_close(_daily(e2e_client), 3000)
    whole = drawn(e2e_client, text("rsi(14) > 50"), start=0)
    day = whole["time"][-40]
    end, start = seconds(day), seconds(whole["time"][-44])
    cut = drawn(
        e2e_client, text("rsi(14) > 50"), start=start, to={"time": end, "interval": "1D"}
    )  # fmt: skip
    assert len(whole["time"]) == MAX_BARS  # the last ones
    assert cut["time"] == whole["time"][-44:-39]
    for a, b in zip(cut["blocks"], whole["blocks"], strict=True):
        assert a.get("states") == (b["states"] and b["states"][-44:-39])
        assert a.get("values") == (b["values"] and b["values"][-44:-39])
    # On an hourly chart the day is known at its last hour's close, not before.
    opened = end + (14 * 60 + 30) * 60
    made = _watch(e2e_client, filters=DEEP)
    for bar, known in ((opened, whole["time"][-41]), (opened + 6 * 3600, day)):
        got = drawn(e2e_client, watcher(made), to={"time": bar, "interval": "1h"})
        assert got["time"] == [known]
    nothing = drawn(e2e_client, text("close"), to={"time": 0, "interval": "1D"})
    assert (nothing["time"], nothing["closed"]) == ([], 0)
    assert nothing["blocks"][0]["values"] == []
    after = drawn(e2e_client, text("close"), start=end, to={"time": start, "interval": "1D"})
    assert after["time"] == []


@pytest.mark.usefixtures("at")
def test_a_watchers_own_held_stands_over_the_rule_the_board_shows(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 3060)
    start = int(result.frame.time[2900])

    def read(text_of: str, **rule: Any) -> tuple[dict[str, Any], int, bool, str]:
        rows = [{"left": {"expr": text_of}}]
        made = _watch(
            e2e_client, filters={"indicators": [], "groups": [{"op": "and", "rows": rows}]}, **rule
        )
        _check(service)
        got = drawn(e2e_client, watcher(made), start=start)
        (row,) = [
            r for r in e2e_client.get("/api/board").json()["rows"] if r["alert_id"] == made["id"]
        ]
        lane = lanes(e2e_client, watcher(made))["lanes"][0]["states"]
        return got, got["root"], row["needed"] == 0, lane

    # "Held for 2 bars" is of the watcher, not of its rule: one wire, from what the board shows.
    got, root, met, lane = read("held(close > open, 3)", hold_bars=2)
    whole = got["blocks"][root]
    assert (whole["op"], len(whole["pins"])) == ("held", 1)
    under = got["blocks"][whole["pins"][0]["block"]]["states"]
    assert under == lane[-len(under) :]
    assert (met, under[-1], whole["states"][-1]) == (True, "1", "0")
    # An expression's own `held` is the rule: its number is a pin too (the demo day tells them so).
    got, root, met, lane = read("held(close > open, 3)")
    whole = got["blocks"][root]
    assert (whole["op"], len(whole["pins"])) == ("held", 2)
    assert whole["states"] == lane[-len(whole["states"]) :]
    assert (met, whole["states"][-1]) == (True, "1")


@pytest.mark.usefixtures("at", "service")
def test_a_replays_clock_is_the_rules(e2e_client: TestClient, clock: list[float]) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, 3060)
    rows = [{"left": {"field": "age_days"}, "op": "lt", "right": {"value": 5}}]
    made = _watch(e2e_client, filters={"indicators": [], "groups": [{"op": "and", "rows": rows}]})

    def last(to: int, **more: Any) -> str:
        bar = {"time": int(result.frame.time[to]), "interval": "1D"}
        got = drawn(e2e_client, watcher(made), to=bar, **more)
        return got["blocks"][got["root"]]["states"]

    replay = {"time": int(result.frame.time[3000]), "interval": "1D"}
    # A bar is as old as it was on the replay's day, also under a crosshair before it.
    assert last(3000, replay=replay) == "1"
    assert last(2950, replay=replay) == "0"
    # With no replay it is as old as it is now, as in the lanes.
    assert (last(3000), last(3060)) == ("0", "1")
    states = lanes(e2e_client, watcher(made))["lanes"][0]["states"]
    assert (states[3000 - 3061], states[-1]) == ("0", "1")


def test_a_symbol_with_no_extended_hours_is_read_without_them(e2e_client: TestClient) -> None:
    got = drawn(e2e_client, text("close", interval="5m", extended=True))
    assert got["extended"] is False
    assert got["blocks"][0]["values"][0] > 0


def test_a_draft_is_drawn_without_a_symbol(e2e_client: TestClient) -> None:
    e2e_client.put("/api/expressions/dip", json={"text": "rsi(14) < 30", "revision": 0})
    got = drawn(e2e_client, text("$dip and close > open"), symbol=None)
    assert (got["time"], got["lines"]) == ([], ["$dip and close > open"])
    assert [b["op"] for b in got["blocks"]] == ["rsi", "<", "$dip", "close", "open", ">", "and"]
    assert all(b["states"] is None and b["values"] is None for b in got["blocks"])
    # A number is drawn too, and with a symbol a draft has its values.
    number = drawn(e2e_client, text("$dip"))
    assert number["blocks"][number["root"]]["states"] in ("0", "1")
    assert drawn(e2e_client, text("rsi(14)"))["blocks"][0]["values"][0] > 0


def test_what_cannot_be_drawn_says_why(e2e_client: TestClient) -> None:
    def refused(of: dict[str, Any], **more: Any) -> tuple[int, str]:
        got = e2e_client.post("/api/schematic", json={"of": of, **more})
        return got.status_code, got.json()["detail"]

    status, why = refused(text("close > nothing"))
    assert status == 422
    assert "col 9" in why
    assert refused(text("$none"))[0] == 422
    assert refused({"kind": "watcher", "alert_id": "gone"}, symbol="AAPL")[0] == 404
    assert refused({"kind": "watcher", "alert_id": "gone"}) == (
        422, "A watcher's rule is read on a symbol",
    )  # fmt: skip
