"""Live prices (A3): the stream's protocol, the feed's threads, what a subscriber sees.

No socket is opened: ``tests.fake_stream`` scripts the frames the probe recorded on the user's
machine (``scripts/alpaca_stream_probe.py``).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np
import pytest

from app.data import live
from app.data.live import LiveFeed, Minute, Status, Tick
from app.data.providers import alpaca_stream
from app.data.providers.alpaca_stream import StreamError, Trade, login, price_trade
from app.data.providers.base import ProviderError
from tests.fake_stream import AUTHENTICATED, WELCOME, Wire, Wires, open_wire, trade

KEY, SECRET = "PKTESTKEYID", "testsecretvalue"


def utc(stamp: str) -> float:
    return int(np.datetime64(stamp, "ms").astype(np.int64)) / 1000


TEN = utc("2026-11-24T15:00:00")  # 10:00 in New York, a Tuesday session (14:30-21:00 UTC)


def wait_until(done: Callable[[], bool]) -> None:
    for _ in range(500):
        if done():
            return
        threading.Event().wait(0.01)
    raise AssertionError("timed out")


def no_snapshots(symbols: Sequence[str]) -> Mapping[str, Mapping[str, Any]]:
    raise AssertionError(f"no snapshot expected, asked for {symbols}")


def feed_on(
    *wires: Wire | BaseException, now: float = TEN, **kwargs: Any
) -> tuple[LiveFeed, Wires]:
    connect = Wires(*wires)
    kwargs.setdefault("latest_trades", no_snapshots)
    return LiveFeed(KEY, SECRET, connect=connect, clock=lambda: now, **kwargs), connect


def ticks(feed: LiveFeed, *symbols: str) -> dict[str, Tick]:
    return {t.symbol: t for t in feed.since(0, symbols)[1]}


def status(feed: LiveFeed) -> Status:
    return feed.since(0, ())[2]


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(live, "FIRST_RETRY_S", 0.01)
    monkeypatch.setattr(live, "HELD_RETRY_S", 0.01)
    monkeypatch.setattr(live, "POLL_S", 0.01)


# ---------------------------------------------------------------- the protocol


@pytest.mark.parametrize(
    ("tape", "conditions", "sets_price"),
    [
        ("C", ["@"], True),  # a regular sale on Nasdaq's tape
        ("A", [" "], True),  # and on the NYSE's
        ("C", ["@", "F"], True),  # an intermarket sweep
        ("C", ["@", "I"], False),  # an odd lot never moves the price
        ("C", ["@", "T"], True),  # extended hours
        ("C", [" "], False),  # a code the rules have not seen on this tape
        ("C", [], True),
    ],
)
def test_a_trade_sets_the_price_only_if_every_condition_allows_it(
    tape: str, conditions: list[str], sets_price: bool
) -> None:
    row = {"t": "2026-11-24T15:00:01.500000001Z", "p": 190.5, "c": conditions, "z": tape}
    assert price_trade("AAPL", row) == (Trade("AAPL", TEN + 1.5, 190.5) if sets_price else None)


def test_a_trade_without_a_time_or_a_price_is_left_out() -> None:
    assert price_trade("AAPL", {"p": 190.5, "c": ["@"], "z": "C"}) is None
    assert price_trade("AAPL", {"t": "2026-11-24T15:00:01Z", "p": 0, "c": ["@"], "z": "C"}) is None


def test_login_sends_the_keys_once_and_a_refusal_names_its_code_not_the_keys() -> None:
    wire = open_wire()
    login(wire, KEY, SECRET)
    assert wire.sent == [{"action": "auth", "key": KEY, "secret": SECRET}]

    refused = Wire(WELCOME, [{"T": "error", "code": 402, "msg": "auth failed"}])
    with pytest.raises(StreamError) as caught:
        login(refused, KEY, SECRET)
    assert caught.value.code == alpaca_stream.AUTH_FAILED
    assert KEY not in str(caught.value)
    assert SECRET not in str(caught.value)


def test_the_websocket_library_never_logs_frames() -> None:
    # It prints every frame at DEBUG, the auth frame with its keys included.
    logging.getLogger().setLevel(logging.DEBUG)
    try:
        assert not alpaca_stream.WS_LOGGER.isEnabledFor(logging.DEBUG)
    finally:
        logging.getLogger().setLevel(logging.WARNING)


# ---------------------------------------------------------------- the feed


def test_a_subscriber_gets_each_symbols_last_price_setting_trade() -> None:
    wire = open_wire()
    feed, connect = feed_on(wire)
    woken = threading.Event()
    with feed.subscribe(["AAPL", "BRK-B"], woken.set):
        wait_until(lambda: len(wire.sent) == 2)
        assert wire.sent[1] == {"action": "subscribe", "trades": ["AAPL", "BRK.B"]}
        wire.push(
            [
                trade("AAPL", "2026-11-24T15:00:01Z", 190.0),
                trade("AAPL", "2026-11-24T15:00:02Z", 191.0),
                trade("AAPL", "2026-11-24T15:00:03Z", 150.0, "@", "I"),  # an odd lot
                trade("BRK.B", "2026-11-24T15:00:02.5Z", 480.0, " ", tape="A"),
                trade("MSFT", "2026-11-24T15:00:02Z", 400.0),  # not asked for
            ]
        )
        wait_until(lambda: len(ticks(feed, "AAPL", "BRK-B", "MSFT")) == 2)
        assert ticks(feed, "AAPL", "BRK-B", "MSFT") == {
            "AAPL": Tick("AAPL", TEN + 2, 191.0, True, "2026-11-24"),
            "BRK-B": Tick("BRK-B", TEN + 2.5, 480.0, True, "2026-11-24"),  # the universe's spelling
        }
        assert status(feed) == Status("live", "", ("AAPL", "BRK-B"), ())
        assert woken.is_set()
        seq = feed.since(0, ["AAPL"])[0]
        assert feed.since(seq, ["AAPL", "BRK-B"])[1] == []  # nothing new since
    assert connect.opened == 1
    feed.stop()


def test_trades_build_their_minutes_by_their_own_time_not_the_clock() -> None:
    wire = open_wire()
    feed, _ = feed_on(wire, now=TEN + 300)  # this machine's clock is elsewhere
    with feed.subscribe(["AAPL"], lambda: None):
        wire.push(
            [
                trade("AAPL", "2026-11-24T15:00:59.9Z", 190.0),
                trade("AAPL", "2026-11-24T15:01:00Z", 191.0),
                trade("AAPL", "2026-11-24T15:01:30Z", 193.0),
                trade("AAPL", "2026-11-24T15:01:40Z", 189.0),
                trade("AAPL", "2026-11-24T15:01:50Z", 192.0),
            ]
        )
        wait_until(lambda: len(feed.minutes("AAPL")) == 2)
        assert feed.minutes("AAPL") == [
            Minute(int(TEN), 190.0, 190.0, 190.0, 190.0, TEN + 300, regular=True),
            Minute(int(TEN) + 60, 191.0, 193.0, 189.0, 192.0, TEN + 300, regular=True),
        ]
        # After the close; the minutes of seven hours ago are SIP's by now and are dropped.
        wire.push([trade("AAPL", "2026-11-24T22:00:00Z", 195.0, "@", "T")])
        wait_until(lambda: len(feed.minutes("AAPL")) == 1)
    late = int(utc("2026-11-24T22:00:00"))
    assert feed.minutes("AAPL") == [Minute(late, 195.0, 195.0, 195.0, 195.0, TEN + 300, False)]
    assert not ticks(feed, "AAPL")["AAPL"].regular
    feed.stop()


def test_symbols_past_the_cap_are_read_from_the_snapshot_of_the_open_session() -> None:
    names = [f"S{i}" for i in range(alpaca_stream.CAP + 2)]
    asked: list[list[str]] = []

    def latest(symbols: Sequence[str]) -> Mapping[str, Mapping[str, Any]]:
        asked.append(list(symbols))
        return {
            "S30": {"t": "2026-11-24T14:59:00Z", "p": 55.0, "c": ["@"], "z": "C"},
            "S31": {"t": "2026-11-23T20:59:00Z", "p": 66.0, "c": ["@"], "z": "C"},  # yesterday's
        }

    wire = open_wire()
    feed, _ = feed_on(wire, latest_trades=latest)
    with feed.subscribe(names, lambda: None):
        wait_until(lambda: bool(ticks(feed, *names)))
        assert ticks(feed, *names) == {"S30": Tick("S30", TEN - 60, 55.0, True, "2026-11-24")}
        assert asked[0] == ["S30", "S31"]
        wait_until(lambda: len(wire.sent) == 2)
        assert len(wire.sent[1]["trades"]) == alpaca_stream.CAP
        wait_until(lambda: status(feed).state == "live")
        assert status(feed).polled == ("S30", "S31")
    feed.stop()
    assert feed.minutes("S30") == []  # a snapshot is one trade, not a minute's


def test_no_snapshot_is_read_while_the_market_is_closed() -> None:
    names = [f"S{i}" for i in range(alpaca_stream.CAP + 1)]
    feed, _ = feed_on(open_wire(), now=utc("2026-11-24T23:00:00"))  # no_snapshots would raise
    with feed.subscribe(names, lambda: None):
        wait_until(lambda: status(feed).state == "live")
        threading.Event().wait(0.05)
    feed.stop()


def test_a_failing_snapshot_is_logged_once_and_tried_again(
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls: list[int] = []

    def latest(symbols: Sequence[str]) -> Mapping[str, Mapping[str, Any]]:
        calls.append(1)
        raise ProviderError("HTTP 500")

    names = [f"S{i}" for i in range(alpaca_stream.CAP + 1)]
    feed, _ = feed_on(open_wire(), latest_trades=latest)
    with caplog.at_level(logging.WARNING), feed.subscribe(names, lambda: None):
        wait_until(lambda: len(calls) >= 3)
    feed.stop()
    assert [r.message for r in caplog.records].count(
        "The watchlist's snapshot failed: HTTP 500"
    ) == 1


def no_trades(symbols: Sequence[str]) -> Mapping[str, Mapping[str, Any]]:
    return {}


def test_a_background_subscribers_symbols_stream_after_every_pages() -> None:
    alerts = [f"S{i}" for i in range(alpaca_stream.CAP)]
    feed, _ = feed_on(open_wire(), latest_trades=no_trades)
    with (
        feed.subscribe(alerts, lambda: None, background=True),
        feed.subscribe(["PAGE"], lambda: None),
    ):
        wait_until(lambda: status(feed).polled == ("S29",))
        assert "PAGE" in status(feed).streamed
    feed.stop()


def test_the_stream_follows_what_the_subscribers_watch() -> None:
    wire = open_wire()
    feed, _ = feed_on(wire)
    with feed.subscribe(["AAPL"], lambda: None):
        wait_until(lambda: len(wire.sent) == 2)
        with feed.subscribe(["AAPL", "NVDA"], lambda: None):  # a second page
            wait_until(lambda: len(wire.sent) == 3)
            assert wire.sent[2] == {"action": "subscribe", "trades": ["NVDA"]}
        wait_until(lambda: len(wire.sent) == 4)
        assert wire.sent[3] == {"action": "unsubscribe", "trades": ["NVDA"]}
        assert status(feed).streamed == ("AAPL",)
    feed.stop()


def test_the_connection_outlives_a_reload_and_closes_when_nobody_returns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first, second = open_wire(), open_wire()
    feed, connect = feed_on(first, second)
    with feed.subscribe(["AAPL"], lambda: None):
        wait_until(lambda: len(first.sent) == 2)
    with feed.subscribe(["AAPL"], lambda: None):  # the page came back
        wait_until(lambda: first.sent[-1] == {"action": "subscribe", "trades": ["AAPL"]})
    assert connect.opened == 1
    assert not first.closed.is_set()

    monkeypatch.setattr(live, "LINGER_S", 0.0)
    wait_until(first.closed.is_set)
    with feed.subscribe(["AAPL"], lambda: None):  # much later: a new connection
        wait_until(lambda: len(second.sent) == 2)
    assert connect.opened == 2
    feed.stop()


def test_another_holder_of_the_stream_is_named_and_the_feed_tries_again() -> None:
    held = Wire(WELCOME, [{"T": "error", "code": 406, "msg": "connection limit exceeded"}])
    feed, connect = feed_on(held, held_again := Wire(WELCOME, AUTHENTICATED))
    seen: list[Status] = []
    with feed.subscribe(["AAPL"], lambda: seen.append(status(feed))):
        wait_until(lambda: status(feed).state == "live")
    feed.stop()
    assert connect.opened == 2
    assert held_again.sent[1] == {"action": "subscribe", "trades": ["AAPL"]}
    errors = [s for s in seen if s.state == "error"]
    assert errors
    assert "Another program holds" in errors[0].detail


def test_a_refusal_that_quotes_a_key_is_scrubbed_before_it_is_shown_or_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    echo = Wire(WELCOME, [{"T": "error", "code": 400, "msg": f"bad frame: {KEY} {SECRET}"}])
    feed, _ = feed_on(echo, open_wire())
    seen: list[Status] = []
    with (
        caplog.at_level(logging.DEBUG),
        feed.subscribe(["AAPL"], lambda: seen.append(status(feed))),
    ):
        wait_until(lambda: status(feed).state == "live")
    feed.stop()
    shown = " ".join(s.detail for s in seen) + " ".join(r.getMessage() for r in caplog.records)
    assert "bad frame: *** ***" in shown
    assert KEY not in shown
    assert SECRET not in shown


def test_a_wrong_key_ends_the_stream() -> None:
    feed, connect = feed_on(Wire(WELCOME, [{"T": "error", "code": 402, "msg": "auth failed"}]))
    with feed.subscribe(["AAPL"], lambda: None):
        wait_until(lambda: status(feed).state == "error")
        threading.Event().wait(0.05)
        assert status(feed) == Status("error", "Alpaca rejected the keys (check them in .env)")
    assert connect.opened == 1  # not tried again
    feed.stop()


def test_a_dropped_connection_is_opened_again_and_no_key_reaches_a_status_or_a_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    dropped = open_wire()
    dropped.push([trade("AAPL", "2026-11-24T15:00:01Z", 190.0)])
    dropped.push(OSError(f"reset by peer ({KEY}, {SECRET})"))
    again = open_wire()
    again.push([trade("AAPL", "2026-11-24T15:00:05Z", 191.0)])
    feed, connect = feed_on(dropped, again)
    seen: list[Status] = []
    with (
        caplog.at_level(logging.DEBUG),
        feed.subscribe(["AAPL"], lambda: seen.append(status(feed))),
    ):
        wait_until(
            lambda: (
                ticks(feed, "AAPL").get("AAPL", None)
                == Tick("AAPL", TEN + 5, 191.0, True, "2026-11-24")
            )
        )
    feed.stop()
    assert connect.opened == 2
    assert dropped.closed.is_set()
    waiting = [s for s in seen if s.state == "connecting"]
    assert waiting
    assert waiting[0].detail == "OSError: reset by peer (***, ***)"
    logged = " ".join(r.getMessage() for r in caplog.records) + " ".join(s.detail for s in seen)
    assert KEY not in logged
    assert SECRET not in logged


def test_a_symbol_past_the_plans_limit_does_not_drop_the_connection() -> None:
    wire = open_wire()
    wire.push([{"T": "error", "code": 405, "msg": "symbol limit exceeded"}])
    wire.push([trade("AAPL", "2026-11-24T15:00:01Z", 190.0)])
    feed, connect = feed_on(wire)
    with feed.subscribe(["AAPL"], lambda: None):
        wait_until(lambda: bool(ticks(feed, "AAPL")))
        wait_until(lambda: "refused some symbols" in status(feed).detail)  # and says so
        assert status(feed).state == "live"
    feed.stop()
    assert connect.opened == 1


def test_nothing_is_opened_before_the_first_subscriber_and_stop_ends_the_threads() -> None:
    wire = open_wire()
    feed, connect = feed_on(wire)
    assert connect.opened == 0
    assert status(feed) == Status("connecting")
    with feed.subscribe(["AAPL"], lambda: None):
        wait_until(lambda: status(feed).state == "live")
        feed.stop()
        assert wire.closed.is_set()
        assert not [t for t in threading.enumerate() if t.name.startswith("live-")]


def test_the_boards_symbols_stream_after_the_alerts_even_when_it_subscribed_first() -> None:
    board = [f"B{i}" for i in range(alpaca_stream.CAP)]
    feed, _ = feed_on(open_wire(), latest_trades=no_trades)
    with (
        feed.subscribe(board, lambda: None, background=2),  # the live board (NT6)
        feed.subscribe(["ALERT"], lambda: None, background=True),  # the alerts, re-subscribed
    ):
        wait_until(lambda: status(feed).polled == ("B29",))
        assert "ALERT" in status(feed).streamed
    feed.stop()
