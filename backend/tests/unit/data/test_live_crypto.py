"""Live coin prices (E5): the crypto stream's symbols and quotes, and the router that sends each
subscriber's symbols to the feed of their kind. No socket is opened (``tests.fake_stream``)."""

from __future__ import annotations

import threading
from typing import Any

import pytest

from app.data.live import CRYPTO, IEX, PACK, LiveFeed, LiveFeeds, Status, Tick, live_priced
from app.data.providers.alpaca_stream import Trade, crypto_symbol, price_quotes
from app.models.symbols import SymbolInfo
from tests.fake_stream import Wires, open_wire, trade
from tests.unit.data.test_alpaca import AAPL
from tests.unit.data.test_live import KEY, SECRET, TEN, quick, ticks, utc, wait_until

__all__ = ["quick"]  # the fixture that shortens the feed's waits

SATURDAY = utc("2026-11-21T12:00:00")
BTC = SymbolInfo(
    symbol="BTC-USD", display="BTC", name="Bitcoin", type="crypto", group="Crypto",
    exchange="CCC",
)  # fmt: skip


def quote(symbol: str, stamp: str, bid: float, ask: float) -> dict[str, Any]:
    """A quote message as the crypto stream sends it (the fields the probe recorded)."""
    return {"T": "q", "S": symbol, "bp": bid, "bs": 0.1, "ap": ask, "as": 0.2, "t": stamp}


def test_a_coins_stream_name_has_a_slash() -> None:
    assert crypto_symbol("BTC-USD") == "BTC/USD"
    assert CRYPTO.name_of("ETH-USD") == "ETH/USD"


def test_a_coins_price_is_the_midpoint_of_its_two_sided_uncrossed_quotes() -> None:
    frame = [
        quote("BTC/USD", "2026-11-21T12:00:00.25Z", 100.0, 102.0),
        quote("BTC/USD", "2026-11-21T12:00:01Z", 0.0, 102.0),  # one-sided
        quote("BTC/USD", "2026-11-21T12:00:02Z", 103.0, 102.0),  # crossed
        quote("BTC/USD", "2026-11-21T12:00:03Z", 101.0, 101.0),  # locked: a price
        {"T": "q", "S": "BTC/USD", "bp": 100.0, "t": "2026-11-21T12:00:04Z"},  # no ask
        trade("BTC/USD", "2026-11-21T12:00:05Z", 99.0),  # trades are not asked for
    ]
    assert price_quotes(frame) == [
        Trade("BTC/USD", SATURDAY + 0.25, 101.0),
        Trade("BTC/USD", SATURDAY + 3, 101.0),
    ]


def test_a_ticks_day_is_new_yorks_for_a_stock_and_the_utc_date_for_a_coin() -> None:
    late = utc("2026-11-22T02:00:00")  # Saturday 21:00 in New York, Sunday in UTC
    assert IEX.day(late) == "2026-11-21"
    assert CRYPTO.day(late) == "2026-11-22"


def test_live_prices_are_for_us_stocks_and_coins() -> None:
    assert live_priced(AAPL)
    assert live_priced(BTC)
    assert not live_priced(AAPL.model_copy(update={"exchange": "TASE"}))


def coin_feed(*wires: Any) -> tuple[LiveFeed, Wires]:
    connect = Wires(*wires)
    feed = LiveFeed(KEY, SECRET, None, venue=CRYPTO, connect=connect, clock=lambda: SATURDAY)
    return feed, connect


def test_a_coin_subscribes_its_quotes_and_ticks_at_the_midpoint_on_a_saturday() -> None:
    wire = open_wire()
    feed, _ = coin_feed(wire)
    with feed.subscribe(["BTC-USD"], lambda: None):
        wait_until(lambda: len(wire.sent) == 2)
        assert wire.sent[1] == {"action": "subscribe", "quotes": ["BTC/USD"]}
        wire.push([quote("BTC/USD", "2026-11-21T12:00:01Z", 100.0, 101.0)])
        wait_until(lambda: "BTC-USD" in ticks(feed, "BTC-USD"))
        # The universe's spelling, inside a session: a coin's day never closes.
        assert ticks(feed, "BTC-USD")["BTC-USD"] == Tick(
            "BTC-USD", SATURDAY + 1, 100.5, True, "2026-11-21"
        )
        assert [m.close for m in feed.minutes("BTC-USD")] == [100.5]
    feed.stop()


class Feed:
    """A :class:`LiveFeed` stand-in: what it was subscribed to and asked since."""

    def __init__(self, seq: int, tick: Tick, state: str) -> None:
        self.seq, self.tick, self.state = seq, tick, state
        self.subscribed: list[list[str]] = []
        self.asked: list[tuple[int, list[str]]] = []
        self.stopped = False

    def subscribe(self, symbols: list[str], listener: Any, *, background: bool = False) -> Any:
        self.subscribed.append(symbols)
        return threading.Lock()  # a context manager that does nothing here

    def since(self, seq: int, symbols: list[str]) -> tuple[int, list[Tick], Status]:
        self.asked.append((seq, list(symbols)))
        mine = [self.tick] if self.tick.symbol in symbols else []
        return self.seq, mine, Status(self.state, self.state, tuple(symbols), ())

    def minutes(self, symbol: str) -> list[str]:
        return [symbol]

    def stop(self, timeout: float = 5.0) -> None:
        self.stopped = True


@pytest.fixture
def router() -> tuple[LiveFeeds, Feed, Feed]:
    stocks = Feed(7, Tick("AAPL", TEN, 190.0, True, "2026-11-24"), "live")
    coins = Feed(3, Tick("BTC-USD", TEN, 90_000.0, True, "2026-11-24"), "connecting")
    feeds = LiveFeeds(stocks, coins, lambda s: s.endswith("-USD"))  # pyright: ignore[reportArgumentType]
    return feeds, stocks, coins


def test_the_router_sends_each_symbol_to_its_feed(router: tuple[LiveFeeds, Feed, Feed]) -> None:
    feeds, stocks, coins = router
    with feeds.subscribe(["AAPL", "BTC-USD", "MSFT"], lambda: None):
        pass
    assert stocks.subscribed == [["AAPL", "MSFT"]]
    assert coins.subscribed == [["BTC-USD"]]
    with feeds.subscribe(["AAPL"], lambda: None):
        pass
    assert coins.subscribed == [["BTC-USD"]]  # no coin: the crypto stream is not opened
    assert feeds.minutes("BTC-USD") == ["BTC-USD"]
    feeds.stop()
    assert stocks.stopped
    assert coins.stopped


def test_the_routers_sequence_packs_both_and_unpacks_on_the_way_back(
    router: tuple[LiveFeeds, Feed, Feed],
) -> None:
    feeds, stocks, coins = router
    seq, got, status = feeds.since(0, ["AAPL", "BTC-USD"])
    assert seq == 7 * PACK + 3
    assert [t.symbol for t in got] == ["AAPL", "BTC-USD"]
    assert status.state == "connecting"  # the worse of the two
    assert status.streamed == ("AAPL", "BTC-USD")
    feeds.since(seq, ["AAPL", "BTC-USD"])
    assert stocks.asked[-1][0] == 7
    assert coins.asked[-1][0] == 3


def test_the_router_shows_only_the_status_of_the_feeds_a_page_watches(
    router: tuple[LiveFeeds, Feed, Feed],
) -> None:
    feeds, _, _ = router
    assert feeds.since(0, ["AAPL"])[2].state == "live"  # the coins' feed is not shown
    assert feeds.since(0, ["BTC-USD"])[2].state == "connecting"
    assert feeds.since(0, [])[2].state == "live"  # nothing watched: the stocks' feed
