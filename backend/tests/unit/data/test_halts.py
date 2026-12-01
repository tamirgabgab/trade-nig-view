"""Trading halts (E8, ADR 0076): what a status message says, where a bar meets a halt (by hand and
against the golden model), the store, and the recorder on a scripted connection.

No socket is opened: ``tests.fake_stream`` scripts the frames (the status fields Alpaca documents;
``scripts/alpaca_auctions_probe.py`` records real ones on the user's machine)."""

from __future__ import annotations

import logging
import math
import random
import threading
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.data import halt_feed
from app.data.auctions import DayAuction
from app.data.cache.auction_cache import AuctionCache
from app.data.cache.halt_cache import HaltCache
from app.data.halt_feed import HaltFeed
from app.data.halts import AFTER, BEFORE, FROZEN, HELD_CLOSE, Change, Halt, change, place
from app.data.providers.base import ProviderError
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from tests.fake_stream import AUTHENTICATED, WELCOME, Wire, Wires, open_wire
from tests.golden.auction_models import utc
from tests.golden.halt_models import golden_halts

NAN = math.nan
KEY, SECRET = "PKTESTKEYID", "testsecretvalue"
AAPL = SymbolInfo(
    symbol="AAPL", display="AAPL", name="Apple", type="stock", group="Stocks", exchange="NASDAQ"
)
BRKB = SymbolInfo(
    symbol="BRK-B", display="BRK.B", name="Berkshire", type="stock", group="Stocks", exchange="NYSE"
)


def status(symbol: str, stamp: str, code: str, reason: str = "", text: str = "") -> dict[str, Any]:
    """A status message as Alpaca documents it."""
    return {"T": "s", "S": symbol, "sc": code, "sm": "", "rc": reason, "rm": text, "t": stamp}


# --- what a status message says -----------------------------------------------------------------


AT = "2026-11-24T15:03:27Z"
PAUSE, VOLATILITY, NEWS = "LULD Trading Pause", "Volatility Trading Pause", "Halt News Pending"


@pytest.mark.parametrize(
    ("message", "halted", "kind", "reason"),
    [
        (status("A", AT, "2", "M", PAUSE), True, "luld", PAUSE),  # the NYSE's tapes
        (status("A", AT, "P", "LUDP", VOLATILITY), True, "luld", VOLATILITY),  # Nasdaq's
        (status("A", AT, "H", "LUDS"), True, "luld", "LUDS"),  # no text: the code
        (status("A", AT, "H", "T1", NEWS), True, "halt", NEWS),
        (status("A", AT, "2", "P", "News Pending"), True, "halt", "News Pending"),
        (status("A", AT, "T"), False, "", ""),
        (status("A", AT, "3"), False, "", ""),
    ],
)
def test_a_halt_or_a_resumption_is_read_with_its_kind_and_reason(
    message: dict[str, Any], halted: bool, kind: str, reason: str
) -> None:
    c = change(message)
    assert c == Change("A", c.time if c else 0.0, halted, kind, reason)


@pytest.mark.parametrize(
    "message",
    [
        status("A", "2026-11-24T15:03:27Z", "Q"),  # quotes resume; trading is still halted
        status("A", "2026-11-24T15:03:27Z", "7"),  # an imbalance
        status("A", "2026-11-24T15:03:27Z", "5"),  # a price indication
        {"T": "t", "S": "A", "sc": "2", "t": "2026-11-24T15:03:27Z"},  # not a status
        {"T": "s", "S": "A", "sc": "2"},  # no time
        status("A", "yesterday", "2"),
    ],
)
def test_anything_else_changes_nothing(message: dict[str, Any]) -> None:
    assert change(message) is None


def test_a_halt_is_at_the_sips_time_to_the_nanosecond() -> None:
    c = change(status("A", "2026-11-24T15:03:27.123456789Z", "H"))
    assert c is not None
    assert c.time == pytest.approx(utc(2026, 11, 24, 15, 3) + 27.123456789, abs=1e-6)


# --- where a bar meets a halt --------------------------------------------------------------------

TUE = date(2026, 11, 24)  # a regular session: 14:30 to 21:00 UTC
OPEN, CLOSE = utc(2026, 11, 24, 14, 30), utc(2026, 11, 24, 21, 0)


def frame_at(times: Sequence[int]) -> BarFrame:
    flat = np.full(len(times), 10.0)
    return BarFrame.from_columns(np.asarray(times, dtype=np.int64), flat, flat, flat, flat)


def bars(interval: Interval, first: int, last: int) -> BarFrame:
    return frame_at(range(first, last, interval.seconds))


def row(out: np.ndarray, t: int) -> tuple[float, float, float, float]:
    a, b, c, d = out[t].tolist()
    return a, b, c, d


def test_a_halt_inside_a_bar_is_a_gap_from_its_last_price_to_its_first_after() -> None:
    frame = bars(Interval.MIN15, OPEN, OPEN + 4 * 900)  # 14:30, 14:45, 15:00, 15:15
    pause = Halt(OPEN + 1000.0, OPEN + 1300.0, "luld", "", 100.0, 90.0)  # 14:46:40 to 14:51:40
    out = place(frame, Interval.MIN15, [pause])
    assert row(out, 1)[FROZEN : HELD_CLOSE + 1] == (0.0, 0.0)
    assert (out[1, BEFORE], out[1, AFTER]) == (100.0, 90.0)
    assert np.isnan(out[[0, 2, 3]][:, [BEFORE, AFTER]]).all()
    assert not out[:, [FROZEN, HELD_CLOSE]].any()


def test_a_bar_wholly_in_a_halt_is_frozen_and_the_bar_it_ends_in_was_closed_halted() -> None:
    frame = bars(Interval.MIN5, OPEN, OPEN + 6 * 300)
    halt = Halt(OPEN + 400.0, OPEN + 1000.0, "halt", "News pending")  # 14:36:40 to 14:46:40
    out = place(frame, Interval.MIN5, [halt])
    # 14:35 closes halted; 14:40 lies wholly in it; 14:45 opens in it (its open is the first
    # trade after it: nothing to mark).
    assert out[:, FROZEN].tolist() == [0, 0, 1, 0, 0, 0]
    assert out[:, HELD_CLOSE].tolist() == [0, 1, 1, 0, 0, 0]
    assert np.isnan(out[:, BEFORE]).all()  # no halt begins and ends inside one bar


def test_a_halt_without_its_resumption_ends_with_its_session() -> None:
    frame = bars(Interval.H1, OPEN, CLOSE + 3600)  # 14:30 ... 20:30, then 21:00 after hours
    out = place(frame, Interval.H1, [Halt(OPEN + 5400.0, NAN, "halt", "")])  # 16:00, never resumed
    assert out[:, FROZEN].tolist() == [0, 0, 1, 1, 1, 1, 1, 0]
    assert out[:, HELD_CLOSE].tolist() == [0, 1, 1, 1, 1, 1, 1, 0]


def test_a_daily_bar_keeps_its_days_first_gap_and_a_days_halt_from_the_open_freezes_it() -> None:
    days = [date_to_ts(TUE + timedelta(days=i)) for i in range(3)]  # Tue, Wed, Thu (Thanksgiving)
    first = Halt(OPEN + 3600.0, OPEN + 3900.0, "luld", "", 100.0, 95.0)
    second = Halt(OPEN + 7200.0, OPEN + 7500.0, "luld", "", 96.0, 101.0)
    wednesday = Halt(OPEN + SECONDS_PER_DAY - 60.0, NAN, "halt", "")  # from before its open
    out = place(frame_at(days), Interval.D1, [first, second, wednesday])
    assert row(out, 0) == (0.0, 0.0, 100.0, 95.0)  # the first of two (shortcut: one a bar)
    assert row(out, 1)[:2] == (1.0, 1.0)
    assert row(out, 2)[:2] == (0.0, 0.0)  # Thanksgiving: no session, no span


def test_no_halt_no_frame_nothing() -> None:
    assert place(bars(Interval.MIN5, OPEN, OPEN + 600), Interval.MIN5, []).shape == (2, 4)
    assert place(BarFrame.empty(), Interval.D1, [Halt(OPEN, NAN, "halt", "")]).shape == (0, 4)


def sessions(first: date, last: date) -> list[tuple[int, int, int]]:
    days, opens, closes = nyse_hours()
    lo, hi = ((d - date(1970, 1, 1)).days for d in (first, last))
    keep = (days >= lo) & (days <= hi)
    return list(zip(days[keep].tolist(), opens[keep].tolist(), closes[keep].tolist(), strict=True))


def random_halts(rng: random.Random, first: int, last: int, k: int) -> list[Halt]:
    found: list[Halt] = []
    for _ in range(k):
        start = rng.uniform(first, last)
        end = NAN if rng.random() < 0.15 else start + rng.choice([300, 600, 3600, 20_000])
        found.append(Halt(start, end, "halt", "", rng.uniform(90, 110), rng.uniform(90, 110)))
    return sorted(found, key=lambda h: h.start)


def as_rows(halts: Sequence[Halt]) -> list[tuple[float, float, float, float]]:
    return [(h.start, h.end, h.before, h.after) for h in halts]


# 2026-11-23 to 2026-12-04: Thanksgiving (Thursday 26th) closed, Friday 27th a half day (13:00).
WEEKS = (date(2026, 11, 23), date(2026, 12, 4))


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize(
    "interval",
    [Interval.MIN1, Interval.MIN5, Interval.MIN30, Interval.MIN90, Interval.H1, Interval.H4],
)
def test_intraday_bars_match_the_golden_model(interval: Interval, seed: int) -> None:
    first, last = utc(2026, 11, 23, 9, 0), utc(2026, 12, 5, 1, 0)
    times = list(range(first - interval.seconds * 3, last, interval.seconds))
    halts = random_halts(random.Random(seed), first, last, 40)
    out = place(frame_at(times), interval, halts)
    want = golden_halts(times, "intraday", sessions(*WEEKS), as_rows(halts), interval.seconds)
    np.testing.assert_array_equal(out, np.array(want))


@pytest.mark.parametrize("interval", [Interval.D1, Interval.W1, Interval.M1])
def test_daily_and_longer_bars_match_the_golden_model(interval: Interval) -> None:
    first, last = date(2025, 12, 1), date(2026, 3, 31)  # Christmas, New Year, MLK, Presidents' Day
    times = [date_to_ts(first + timedelta(days=i)) for i in range((last - first).days + 1)]
    halts = random_halts(random.Random(7), times[0], times[-1], 60)
    halts.append(Halt(utc(2026, 1, 6, 13, 0), utc(2026, 1, 8, 15, 0), "halt", "", 50, 60))  # days
    halts.sort(key=lambda h: h.start)
    out = place(frame_at(times), interval, halts)
    month = timedelta(days=40)
    want = golden_halts(
        times, interval.value, sessions(first - month, last + month), as_rows(halts)
    )
    np.testing.assert_array_equal(out, np.array(want))


# --- the store ------------------------------------------------------------------------------------


def unpriced(h: Halt) -> tuple[float, float, str, str]:
    """A halt without its prices (NaN equals nothing, itself included)."""
    return h.start, h.end, h.kind, h.reason


@pytest.fixture
def cache(tmp_path: Path) -> HaltCache:
    return HaltCache(tmp_path / "bars.db")


def test_a_halt_is_begun_extended_ended_and_priced(cache: HaltCache) -> None:
    cache.begin("AAPL", 100.0, "luld", "LULD pause")
    cache.begin("AAPL", 400.0, "halt", "Regulatory")  # extended: one halt, the newer reason
    cache.resume("AAPL", 900.0)
    cache.resume("AAPL", 950.0)  # no halt open: nothing
    cache.begin("MSFT", 500.0, "halt", "News pending")
    assert [unpriced(h) for h in cache.read("AAPL", 0, 2000)] == [
        (100.0, 900.0, "halt", "Regulatory")
    ]
    assert cache.unpriced(899.0) == []
    assert cache.unpriced(900.0) == [("AAPL", 100.0, 900.0)]  # MSFT has not ended
    cache.price("AAPL", 100.0, 101.5, NAN)
    assert cache.unpriced(1e12) == []
    (h,) = cache.read("AAPL", 0, 2000)
    assert (h.before, math.isnan(h.after)) == (101.5, True)


def test_a_halt_left_open_days_ago_is_neither_extended_nor_ended_by_a_new_one(
    cache: HaltCache,
) -> None:
    monday = 1000.0
    cache.begin("AAPL", monday, "halt", "News pending")  # the app closed before it resumed
    friday = monday + 4 * SECONDS_PER_DAY
    cache.begin("AAPL", friday, "luld", "LULD pause")
    cache.resume("AAPL", friday + 300)
    old, new = cache.read("AAPL", 0, 1e12)
    assert (old.start, math.isnan(old.end), old.kind) == (monday, True, "halt")
    assert (new.start, new.end, new.kind) == (friday, friday + 300, "luld")


def test_a_read_takes_the_halts_that_reach_into_the_span_an_open_one_for_a_day(
    cache: HaltCache,
) -> None:
    cache.begin("AAPL", 1000.0, "halt", "")
    cache.resume("AAPL", 2000.0)
    cache.begin("AAPL", 5000.0, "halt", "")  # still open
    assert [h.start for h in cache.read("AAPL", 2000.0, 4000.0)] == [1000.0]
    assert [h.start for h in cache.read("AAPL", 2001.0, 4000.0)] == []
    assert [h.start for h in cache.read("AAPL", 5000.0 + SECONDS_PER_DAY, 1e12)] == [5000.0]
    assert cache.read("AAPL", 5001.0 + SECONDS_PER_DAY, 1e12) == []


def test_the_prices_are_read_at_the_split_factor_the_auctions_store_for_their_day(
    tmp_path: Path,
) -> None:
    path = tmp_path / "bars.db"
    halts = HaltCache(path)
    at = float(utc(2026, 11, 24, 15, 0))
    halts.begin("AAPL", at, "luld", "")
    halts.resume("AAPL", at + 300)
    halts.price("AAPL", at, 200.0, 180.0)
    day = int(at) // SECONDS_PER_DAY
    AuctionCache(path).store("AAPL", day, day, [DayAuction(day, NAN, NAN, NAN, NAN)], [2.0])
    (h,) = halts.read("AAPL", at, at)
    assert (h.before, h.after) == (100.0, 90.0)


def test_the_recent_halts_are_the_open_ones_begun_since_and_the_ones_ended_since(
    cache: HaltCache,
) -> None:
    for symbol, start, end in [("OLD", 10.0, None), ("NEW", 500.0, None), ("ENDED", 100.0, 800.0),
                               ("LONG_AGO", 50.0, 120.0)]:  # fmt: skip
        cache.begin(symbol, start, "halt", "")
        if end is not None:
            cache.resume(symbol, end)
    assert [s for s, _ in cache.recent(400.0, 700.0)] == ["ENDED", "NEW"]


def test_attach_puts_the_halts_on_the_bars_and_leaves_a_frame_without_one_alone(
    cache: HaltCache,
) -> None:
    frame = bars(Interval.MIN15, OPEN, OPEN + 4 * 900)
    assert cache.attach(AAPL, Interval.MIN15, frame) is frame
    cache.begin("AAPL", OPEN + 1000.0, "luld", "")
    cache.resume("AAPL", OPEN + 1300.0)
    cache.price("AAPL", OPEN + 1000.0, 100.0, 90.0)
    got = cache.attach(AAPL, Interval.MIN15, frame).halt
    assert got is not None
    assert (got[1, BEFORE], got[1, AFTER]) == (100.0, 90.0)
    assert got.shape == (4, 4)
    assert frame.take(slice(1, 3)).halt is None
    assert cache.attach(AAPL, Interval.MIN15, BarFrame.empty()).halt is None


def test_the_prices_around_a_halt_on_dividend_adjusted_bars_take_its_days_factor(
    cache: HaltCache,
) -> None:
    cache.begin("AAPL", OPEN + 1000.0, "luld", "")
    cache.resume("AAPL", OPEN + 1300.0)
    cache.price("AAPL", OPEN + 1000.0, 100.0, 90.0)
    frame = bars(Interval.MIN15, OPEN, OPEN + 4 * 900)
    days: list[int] = []

    def dividends(d: IntArray) -> FloatArray:
        days.extend(d.tolist())
        return np.full(len(d), 0.5)

    got = cache.attach(AAPL, Interval.MIN15, frame, dividends).halt
    assert got is not None
    assert (got[1, BEFORE], got[1, AFTER], days) == (50.0, 45.0, [OPEN // SECONDS_PER_DAY])


def test_the_column_follows_the_bars_through_take_and_concat(cache: HaltCache) -> None:
    cache.begin("AAPL", OPEN + 1000.0, "luld", "")
    cache.resume("AAPL", OPEN + 1300.0)
    frame = cache.attach(AAPL, Interval.MIN15, bars(Interval.MIN15, OPEN, OPEN + 4 * 900))
    assert frame.halt is not None
    np.testing.assert_array_equal(frame.take(slice(1, 3)).halt, frame.halt[1:3])
    joined = BarFrame.concat([frame.take(slice(0, 2)), frame.take(slice(2, 4))])
    np.testing.assert_array_equal(joined.halt, frame.halt)
    assert BarFrame.concat([frame, bars(Interval.MIN15, CLOSE, CLOSE + 900)]).halt is None


# --- the recorder ---------------------------------------------------------------------------------


class FakePrices:
    def __init__(self, fail: bool = False) -> None:
        self.asked: list[tuple[str, float, float]] = []
        self.fail = fail

    def halt_prices(self, symbol: SymbolInfo, start: float, end: float) -> tuple[float, float]:
        self.asked.append((symbol.symbol, start, end))
        if self.fail:
            raise ProviderError("Alpaca answered 500")
        return 100.0, 90.0


def wait_until(done: Callable[[], bool]) -> None:
    for _ in range(500):
        if done():
            return
        threading.Event().wait(0.01)
    raise AssertionError("timed out")


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(halt_feed, "FIRST_RETRY_S", 0.01)
    monkeypatch.setattr(halt_feed, "HELD_RETRY_S", 0.01)


def recorder(
    cache: HaltCache,
    *wires: Wire | BaseException,
    prices: FakePrices | None = None,
    now: float = 0.0,
) -> tuple[HaltFeed, Wires]:
    connect = Wires(*wires)
    feed = HaltFeed(KEY, SECRET, cache, [AAPL, BRKB], prices, connect=connect, clock=lambda: now)
    feed.start()
    return feed, connect


def test_the_recorder_subscribes_the_statuses_and_records_the_universes_halts(
    cache: HaltCache,
) -> None:
    wire = open_wire()
    wire.push([status("BRK.B", "2026-11-24T15:03:27Z", "2", "M", "LULD Trading Pause"),
               status("TSLA", "2026-11-24T15:03:28Z", "H", "T1")])  # fmt: skip
    wire.push([status("BRK.B", "2026-11-24T15:08:27Z", "3")])
    feed, _ = recorder(cache, wire)
    try:
        wait_until(lambda: bool(cache.read("BRK-B", 0, 1e12)) and not math.isnan(
            cache.read("BRK-B", 0, 1e12)[0].end))  # fmt: skip
    finally:
        feed.stop()
    assert {"action": "subscribe", "statuses": ["AAPL", "BRK.B"]} in wire.sent
    start = utc(2026, 11, 24, 15, 3) + 27.0
    want = (start, start + 300, "luld", "LULD Trading Pause")
    assert [unpriced(h) for h in cache.read("BRK-B", 0, 1e12)] == [want]
    assert cache.read("TSLA", 0, 1e12) == []  # not in the universe
    assert feed.status == ("live", "")


def test_a_plan_that_refuses_the_list_gets_every_symbols_statuses(cache: HaltCache) -> None:
    wire = open_wire()
    wire.push([{"T": "error", "code": 405, "msg": "symbol limit exceeded"}])
    wire.push([status("AAPL", "2026-11-24T15:03:27Z", "H", "T1", "Halt News Pending")])
    feed, _ = recorder(cache, wire)
    try:
        wait_until(lambda: bool(cache.read("AAPL", 0, 1e12)))
    finally:
        feed.stop()
    assert {"action": "subscribe", "statuses": ["*"]} in wire.sent


def test_a_halt_is_priced_once_it_ended_the_sip_delay_ago(cache: HaltCache) -> None:
    cache.begin("AAPL", 1000.0, "luld", "")
    cache.resume("AAPL", 1300.0)
    cache.begin("BRK-B", 1000.0, "halt", "")
    cache.resume("BRK-B", 5000.0)  # not the delay ago yet
    prices = FakePrices()
    feed, _ = recorder(cache, open_wire(), prices=prices, now=1300.0 + 16 * 60)
    try:
        wait_until(lambda: bool(prices.asked))
    finally:
        feed.stop()
    assert prices.asked == [("AAPL", 1000.0, 1300.0)]
    (h,) = cache.read("AAPL", 0, 1e12)
    assert (h.before, h.after) == (100.0, 90.0)


def test_a_failing_price_is_logged_once_and_asked_again_later(
    cache: HaltCache, caplog: pytest.LogCaptureFixture
) -> None:
    cache.begin("AAPL", 1000.0, "luld", "")
    cache.resume("AAPL", 1300.0)
    prices = FakePrices(fail=True)
    feed, _ = recorder(cache, open_wire(), prices=prices, now=10_000.0)
    try:
        wait_until(lambda: bool(prices.asked))
    finally:
        feed.stop()
    assert cache.unpriced(1e12) == [("AAPL", 1000.0, 1300.0)]
    assert [r.message for r in caplog.records].count(
        "The prices around AAPL's halt failed: Alpaca answered 500"
    ) == 1


def test_a_wrong_key_ends_the_recorder_and_says_so(cache: HaltCache) -> None:
    feed, connect = recorder(
        cache, Wire(WELCOME, [{"T": "error", "code": 402, "msg": "auth failed"}])
    )
    wait_until(lambda: feed.status[0] == "error")
    feed.stop()
    assert feed.status == ("error", "Alpaca rejected the keys (check them in .env)")
    assert connect.opened == 1


def test_another_holder_is_named_and_a_dropped_connection_is_opened_again_without_the_keys(
    cache: HaltCache, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    held = Wire(WELCOME, [{"T": "error", "code": 406, "msg": "connection limit exceeded"}])
    dropped = Wire(WELCOME, AUTHENTICATED, ConnectionResetError(f"reset by {KEY} {SECRET}"))
    feed, connect = recorder(cache, held, dropped, open_wire())
    try:
        wait_until(lambda: connect.opened == 3 and feed.status == ("live", ""))
    finally:
        feed.stop()
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "Another program holds Alpaca's status stream" in text
    assert "reset by *** ***" in text
    assert KEY not in text
    assert SECRET not in text
    sent = [m for w in (held, dropped) for m in w.sent]
    assert all(m.get("action") == "auth" for m in sent if KEY in str(m))
