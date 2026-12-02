"""``GET /api/live`` (A3): the event stream of one page, and 204 when live prices are off.

The stream itself never ends, so its generator is read directly; ``tests.fake_stream`` stands in
for Alpaca's websocket.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.live import events, watched
from app.data import live
from app.data.live import LiveFeed
from app.data.universe import Universe
from app.models.symbols import SymbolInfo, SymbolType
from tests.fake_stream import Wire, Wires, open_wire, trade

NOW = 1_795_532_400.0  # 2026-11-24 15:00 UTC, inside a session


def feed_on(wire: Wire) -> LiveFeed:
    return LiveFeed("key-id", "secret", lambda _symbols: {}, connect=Wires(wire), clock=lambda: NOW)


def parsed(event: str) -> tuple[str, Any]:
    name, data = event.strip().split("\n")
    return name.removeprefix("event: "), json.loads(data.removeprefix("data: "))


def test_without_alpaca_the_answer_tells_the_browser_not_to_try_again(client: TestClient) -> None:
    response = client.get("/api/live", params={"symbols": "AAPL"})
    assert response.status_code == 204
    assert response.content == b""


def test_a_page_gets_the_status_then_each_symbols_last_trade() -> None:
    wire = open_wire()
    feed = feed_on(wire)

    async def read() -> list[tuple[str, Any]]:
        stream = events(feed, ["AAPL", "NVDA"], flush_s=0.01, heartbeat_s=5)
        got = [parsed(await anext(stream))]
        wire.push(
            [
                trade("AAPL", "2026-11-24T15:00:01Z", 190.0),
                trade("AAPL", "2026-11-24T15:00:02Z", 191.0),  # a burst: one event, the last
                trade("NVDA", "2026-11-24T15:00:02Z", 140.0),
            ]
        )
        while not any(name == "ticks" for name, _ in got):
            got.append(parsed(await anext(stream)))
        await stream.aclose()
        return got

    got = asyncio.run(asyncio.wait_for(read(), 10))
    feed.stop()
    assert got[0][0] == "status"  # first of all, whatever the connection's state
    live_status = {"state": "live", "detail": "", "streamed": ["AAPL", "NVDA"], "polled": []}
    assert ("status", live_status) in got
    assert got[-1] == (
        "ticks",
        [
            {
                "symbol": "AAPL",
                "time": NOW + 2,
                "price": 191.0,
                "regular": True,
                "day": "2026-11-24",
            },
            {
                "symbol": "NVDA",
                "time": NOW + 2,
                "price": 140.0,
                "regular": True,
                "day": "2026-11-24",
            },
        ],
    )


def test_a_quiet_stream_is_kept_alive_and_closing_it_lets_the_symbols_go(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(live, "LINGER_S", 0.0)
    wire = open_wire()
    feed = feed_on(wire)

    async def read() -> list[str]:
        stream = events(feed, ["AAPL"], flush_s=0.01, heartbeat_s=0.05)
        got = [await anext(stream) for _ in range(4)]
        await stream.aclose()
        return got

    got = asyncio.run(asyncio.wait_for(read(), 10))
    assert ": keep-alive\n\n" in got
    assert wire.closed.wait(5)  # nobody watches: the connection is let go
    feed.stop()


def test_only_us_stocks_and_etfs_are_watched_each_once_in_the_order_asked() -> None:
    def symbol(name: str, kind: SymbolType, exchange: str) -> SymbolInfo:
        return SymbolInfo(
            symbol=name,
            display=name.lstrip("^"),
            name=name,
            type=kind,
            group="G",
            exchange=exchange,
        )

    universe = Universe(
        [
            symbol("AAPL", "stock", "NASDAQ"),
            symbol("SPY", "etf", "NYSE"),
            symbol("^GSPC", "index", "NYSE"),
            symbol("TEVA.TA", "stock", "TASE"),
        ]
    )
    assert watched(universe, "SPY, ^GSPC,nope,TEVA.TA,AAPL,,spy") == ["SPY", "AAPL"]
