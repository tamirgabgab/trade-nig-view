"""The trading halts through the API (E8): ``/api/halts`` for the badges, and the note of the runs
whose fills a recorded halt moved (backtest, practice, watchlist). Offline: nothing is recorded,
so the test writes the store as the recorder would."""

from __future__ import annotations

import re
import time
from datetime import date
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data.cache.halt_cache import HaltCache
from app.data.halt_feed import DELAY_S
from app.data.trading_calendar import nyse_hours
from tests.api.test_practice import STRATEGY
from tests.api.test_strategies import SMA_CROSS

NOTE = r"(\d+) fills? moved by a trading halt to the first price after it \(none fills during one\)"


def store(api: TestClient) -> HaltCache:
    app = cast("FastAPI", api.app)
    return cast("HaltCache", app.state.halt_cache)


def halt_session(api: TestClient, symbol: str, day: str) -> None:
    """``symbol`` halted from before ``day``'s open to after its close."""
    days, opens, closes = nyse_hours()
    i = int((days == (date.fromisoformat(day) - date(1970, 1, 1)).days).nonzero()[0][0])
    store(api).begin(symbol, float(opens[i]) - 60, "halt", "News pending")
    store(api).resume(symbol, float(closes[i]) + 60)


def is_session(day: str) -> bool:
    return (date.fromisoformat(day) - date(1970, 1, 1)).days in set(nyse_hours()[0].tolist())


def test_the_badges_are_the_halts_still_open_and_the_resumptions_just_come(
    api: TestClient,
) -> None:
    now = time.time()
    cache = store(api)
    cache.begin("AAPL", now - 600, "luld", "LULD Trading Pause")  # halted now
    cache.begin("MSFT", now - DELAY_S - 400, "halt", "News pending")
    cache.resume("MSFT", now - DELAY_S - 60)  # its resumption came a minute ago
    cache.begin("SPY", now - 7200, "halt", "")
    cache.resume("SPY", now - 3600)  # long ago
    cache.begin("QQQ", now - 20 * 3600, "halt", "")  # yesterday's, resumption never recorded
    body = api.get("/api/halts").json()
    assert (body["state"], body["detail"], body["delay_s"]) == ("off", "", DELAY_S)
    got = [(h["symbol"], h["kind"], h["reason"], h["end"] is None) for h in body["halts"]]
    assert got == [
        ("MSFT", "halt", "News pending", False),
        ("AAPL", "luld", "LULD Trading Pause", True),
    ]


def backtest(api: TestClient, **body: Any) -> dict[str, Any]:
    r = api.post("/api/backtest", json={"symbol": "AAPL", "strategy": SMA_CROSS} | body)
    assert r.status_code == 200, r.text
    return r.json()


def test_an_entry_on_a_day_in_a_halt_fills_at_the_next_days_open_and_the_note_says_so(
    api: TestClient,
) -> None:
    plain = backtest(api, start="2024-06-03")
    assert plain["halt_note"] is None
    first = next(t for t in plain["trades"] if is_session(t["entry_time"]))
    halt_session(api, "AAPL", first["entry_time"])
    moved = backtest(api, start="2024-06-03")
    found = re.fullmatch(NOTE, moved["halt_note"] or "")
    assert found is not None, moved["halt_note"]
    bars = api.get("/api/bars", params={"symbol": "AAPL", "interval": "1D", "limit": 20000})
    days = [b["time"] for b in bars.json()["bars"]]
    after = days[days.index(first["entry_time"]) + 1]
    entries = [t["entry_time"] for t in moved["trades"]]
    assert first["entry_time"] not in entries  # nothing filled on the halted day
    assert after in entries  # its order filled at the next bar's open
    assert int(found.group(1)) >= 1


def test_a_practice_order_waits_for_the_halt_and_the_note_says_so(api: TestClient) -> None:
    body = api.get("/api/bars", params={"symbol": "AAPL", "interval": "1D", "limit": 20000})
    times = [b["time"] for b in body.json()["bars"]]
    i = next(i for i in range(5010, 5090) if is_session(times[i + 1]) and is_session(times[i + 2]))
    halt_session(api, "AAPL", times[i + 1])
    r = api.post(
        "/api/practice/run",
        json={
            "symbol": "AAPL",
            "strategy": STRATEGY,
            "start": times[5000],
            "cursor": times[5100],
            "orders": [{"time": times[i], "action": "buy"}],
        },
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["trades"][0]["entry_time"] == times[i + 2]  # not the halted day's open
    assert out["halt_note"] == (
        "1 fill moved by a trading halt to the first price after it (none fills during one)"
    )


@pytest.mark.parametrize("halted", [False, True])
def test_a_watchlist_run_says_of_each_symbol_which_fills_a_halt_moved(
    api: TestClient, halted: bool
) -> None:
    body = {"symbols": ["AAPL"], "strategy": SMA_CROSS, "start": "2024-06-03"}
    if halted:
        trades = backtest(api, start="2024-06-03")["trades"]
        halt_session(
            api, "AAPL", next(t["entry_time"] for t in trades if is_session(t["entry_time"]))
        )
    r = api.post("/api/watchlist/run", json=body)
    assert r.status_code == 200, r.text
    (row,) = r.json()["symbols"]
    assert (row["halt_note"] is not None) is halted
