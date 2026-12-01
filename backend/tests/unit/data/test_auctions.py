"""The official auctions (E7, ADR 0077): the listing exchange's price of a day, where each bar
meets a session's auction, what a bar carries, the cache, and the service that downloads them.
Hand vectors and the golden models of ``tests.golden.auction_models``; fakes, no network."""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.data.auction_service import FIRST_DAY, AuctionService
from app.data.auctions import (
    DayAuction,
    ends,
    has_auctions,
    official,
    parse_day,
    place,
)
from app.data.backfill import Depth, FileLock
from app.data.cache.auction_cache import AuctionCache
from app.data.providers.alpaca import SIP_DELAY_S
from app.data.providers.base import ProviderError
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from tests.golden.auction_models import golden_ends, golden_official, utc
from tests.unit.data.test_backfill import Clock, World, drain

NAN = math.nan
AAPL = SymbolInfo(
    symbol="AAPL", display="AAPL", name="Apple", type="stock", group="Stocks", exchange="NASDAQ"
)
SPY = SymbolInfo(
    symbol="SPY", display="SPY", name="S&P 500", type="etf", group="ETFs", exchange="NYSE Arca"
)
IDX = SymbolInfo(
    symbol="^GSPC", display="SPX", name="Index", type="index", group="Indices", exchange="SNP"
)
TASE = SymbolInfo(
    symbol="TEVA.TA", display="TEVA", name="Teva", type="stock", group="TA", exchange="TASE"
)


def day(d: date) -> int:
    return (d - date(1970, 1, 1)).days


# --- the official price -------------------------------------------------------------------------

# A day's opening auction as Alpaca lists it: the listing exchange (Q) and others, each with its
# condition: Q the official price, O the auction print.
OPEN_ENTRIES: list[dict[str, Any]] = [
    {"x": "P", "p": 101.0, "s": 500, "c": ["O"]},  # another venue's auction: never ours
    {"x": "Q", "p": 100.5, "s": 9000, "c": ["O"]},  # the print
    {"x": "Q", "p": 100.4, "s": 0, "c": ["Q"]},  # the official price
    {"x": "Z", "p": 100.6, "s": 300, "c": "O"},  # a condition as a lone string
]


@pytest.mark.parametrize(
    ("entries", "venue", "expected"),
    [
        (OPEN_ENTRIES, "Q", (100.4, 9000.0)),  # official price, the print's size
        (OPEN_ENTRIES[:2], "Q", (100.5, 9000.0)),  # no official price: the print's
        (OPEN_ENTRIES, "Z", (100.6, 300.0)),  # a lone-string condition
        (OPEN_ENTRIES, "N", (NAN, NAN)),  # nothing at the venue
        ([{"x": "Q", "p": 100.4, "c": ["Q"]}], "Q", (100.4, NAN)),  # a price without a print
        ([{"x": "Q", "p": 0.0, "s": 10, "c": ["O"]}], "Q", (NAN, 10.0)),  # a zero price is none
        (
            [{"x": "Q", "p": 1.0, "s": 5, "c": ["O"]}, {"x": "Q", "p": 2.0, "s": 7, "c": ["O"]}],
            "Q",
            (2.0, 7.0),
        ),  # the last of two prints
    ],
)
def test_the_official_price_is_the_listing_exchanges(
    entries: list[dict[str, Any]], venue: str, expected: tuple[float, float]
) -> None:
    got = official(entries, venue, "Q", "O")
    np.testing.assert_array_equal(got, expected)
    np.testing.assert_array_equal(got, golden_official(entries, venue, "Q", "O"))


def test_a_day_reads_its_opening_and_closing_auction() -> None:
    row = {
        "d": "2026-01-16",
        "o": OPEN_ENTRIES,
        "c": [
            {"x": "Q", "p": 102.0, "s": 20000, "c": ["6"]},
            {"x": "Q", "p": 102.1, "s": 0, "c": ["M"]},
            {"x": "N", "p": 99.0, "s": 1, "c": ["M"]},
        ],
    }
    assert parse_day(row, "Q") == DayAuction(day(date(2026, 1, 16)), 100.4, 9000.0, 102.1, 20000.0)
    empty = parse_day({"d": "2026-01-16", "o": None}, "Q")
    assert all(math.isnan(v) for v in (empty.open_price, empty.close_size))


def test_a_day_at_todays_shares_after_a_two_for_one_split() -> None:
    a = DayAuction(5, 100.0, 10.0, 102.0, 20.0)
    assert a.scaled(2.0) == DayAuction(5, 50.0, 20.0, 51.0, 40.0)


@pytest.mark.parametrize(
    ("info", "has"),
    [
        (AAPL, True),
        (SPY, True),
        (IDX, False),  # an index has no auction of its own
        (TASE, False),
        (
            SymbolInfo(symbol="X", display="X", name="X", type="stock", group="S", exchange="OTC"),
            False,
        ),
    ],
)
def test_only_us_stocks_and_etfs_on_a_known_exchange_have_auctions(
    info: SymbolInfo, has: bool
) -> None:
    assert has_auctions(info) is has


# --- where a bar meets an auction ---------------------------------------------------------------


def sessions(first: date, last: date) -> list[tuple[int, int, int]]:
    days, opens, closes = nyse_hours()
    keep = (days >= day(first)) & (days <= day(last))
    return list(zip(days[keep].tolist(), opens[keep].tolist(), closes[keep].tolist(), strict=True))


def frame_at(times: Sequence[int]) -> BarFrame:
    flat = np.full(len(times), 10.0)
    return BarFrame.from_columns(np.asarray(times, dtype=np.int64), flat, flat, flat, flat)


# 2026-11-23 to 2026-12-04: Thanksgiving (Thursday 26th) closed, Friday 27th a half day (13:00).
WEEKS = (date(2026, 11, 23), date(2026, 12, 4))


@pytest.mark.parametrize(
    "interval",
    [Interval.MIN1, Interval.MIN5, Interval.MIN30, Interval.MIN90, Interval.H1, Interval.H4],
)
def test_an_intraday_bar_meets_an_auction_at_its_sessions_open_or_close(
    interval: Interval,
) -> None:
    # Every bar of the two weeks, extended hours included (4:00 to 20:00 New York, 9:00 to 1:00
    # UTC), aligned at the half hour as the providers' bars are.
    start = utc(2026, 11, 23, 9, 0) - interval.seconds * 10
    times = range(start, utc(2026, 12, 5, 1, 30), interval.seconds)
    opens, closes = ends(frame_at(times), interval)
    want = golden_ends(list(times), "intraday", sessions(*WEEKS), interval.seconds)
    assert list(zip(opens.tolist(), closes.tolist(), strict=True)) == want


def test_the_half_days_last_bar_closes_at_its_early_close() -> None:
    friday = day(date(2026, 11, 27))
    times = [utc(2026, 11, 27, 14, 30), utc(2026, 11, 27, 17, 30), utc(2026, 11, 27, 20, 30)]
    opens, closes = ends(frame_at(times), Interval.H1)
    assert opens.tolist() == [friday, -1, -1]
    assert closes.tolist() == [-1, friday, -1]  # 17:30-18:30 holds 13:00 New York; 20:30 is after
    thanksgiving = ends(frame_at([utc(2026, 11, 26, 14, 30)]), Interval.H1)
    assert [a.tolist() for a in thanksgiving] == [[-1], [-1]]


@pytest.mark.parametrize("interval", [Interval.D1, Interval.W1, Interval.M1])
def test_a_daily_or_longer_bar_opens_at_its_first_session_and_closes_at_its_last(
    interval: Interval,
) -> None:
    first, last = date(2025, 12, 1), date(2026, 3, 31)  # Christmas, New Year, MLK, Presidents' Day
    days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    times = [date_to_ts(d) for d in days]
    opens, closes = ends(frame_at(times), interval)
    month = timedelta(days=40)
    want = golden_ends(times, interval.value, sessions(first - month, last + month))
    assert list(zip(opens.tolist(), closes.tolist(), strict=True)) == want


def test_a_week_starting_on_a_holiday_opens_on_its_tuesday() -> None:
    mlk = date_to_ts(date(2026, 1, 19))  # Monday, Martin Luther King Jr. Day
    opens, closes = ends(frame_at([mlk]), Interval.W1)
    assert (opens[0], closes[0]) == (day(date(2026, 1, 20)), day(date(2026, 1, 23)))


def test_no_bars_meet_nothing() -> None:
    assert [a.tolist() for a in ends(BarFrame.empty(), Interval.D1)] == [[], []]


# --- what a bar carries -------------------------------------------------------------------------

MON, TUE, WED = (day(date(2026, 1, d)) for d in (12, 13, 14))
STORED = [
    DayAuction(MON, 100.0, 1000.0, 101.0, 3000.0),
    DayAuction(WED, 102.0, NAN, 103.0, 4000.0),  # Tuesday not stored; Wednesday's open size missing
]


def test_daily_bars_carry_their_days_prices_and_sizes() -> None:
    frame = frame_at([d * SECONDS_PER_DAY for d in (MON, TUE, WED)])
    np.testing.assert_array_equal(
        place(frame, Interval.D1, STORED),
        [[100.0, 1000.0, 101.0, 3000.0], [NAN] * 4, [102.0, NAN, 103.0, 4000.0]],
    )


def test_a_week_carries_its_first_open_and_last_close_without_sizes() -> None:
    frame = frame_at([MON * SECONDS_PER_DAY])
    np.testing.assert_array_equal(place(frame, Interval.W1, STORED), [[100.0, NAN, NAN, NAN]])
    # Its Friday not stored: no close; a later week stored nowhere: nothing.


def test_an_hour_bar_carries_the_open_at_the_open_and_the_close_at_the_close() -> None:
    times = [utc(2026, 1, 12, 14, 30), utc(2026, 1, 12, 16, 30), utc(2026, 1, 12, 20, 30)]
    out = place(frame_at(times), Interval.H1, STORED)
    np.testing.assert_array_equal(out, [[100.0, NAN, NAN, NAN], [NAN] * 4, [NAN, NAN, 101.0, NAN]])


def test_nothing_stored_carries_nan() -> None:
    out = place(frame_at([MON * SECONDS_PER_DAY]), Interval.D1, [])
    assert out.shape == (1, 4)
    assert np.isnan(out).all()


# --- the cache ----------------------------------------------------------------------------------


def values(days: list[DayAuction]) -> list[list[float]]:
    return [[a.day, a.open_price, a.open_size, a.close_price, a.close_size] for a in days]


def test_the_cache_keeps_days_with_their_nan_and_grows_one_span(tmp_path: Path) -> None:
    cache = AuctionCache(tmp_path / "bars.db")
    cache.store("AAPL", MON, WED, STORED, [1.0, 1.0])
    np.testing.assert_array_equal(
        values(cache.read("AAPL", MON, WED)),
        [[MON, 100.0, 1000.0, 101.0, 3000.0], [WED, 102.0, NAN, 103.0, 4000.0]],
    )
    assert cache.read("AAPL", TUE, TUE) == []
    cache.store("AAPL", MON - 10, MON - 1, [], [])  # an older span adjoining it, with no days
    assert cache.spans() == {"AAPL": (MON - 10, WED)}
    assert cache.oldest() == {"AAPL": MON}
    assert cache.factors("AAPL") == {MON: 1.0, WED: 1.0}


def test_a_rescale_brings_a_day_to_todays_shares(tmp_path: Path) -> None:
    cache = AuctionCache(tmp_path / "bars.db")
    cache.store("AAPL", MON, MON, STORED[:1], [1.0])
    cache.rescale("AAPL", MON, 4.0, 4.0)  # a four-for-one split since
    (a,) = cache.read("AAPL", MON, MON)
    assert (a.open_price, a.open_size, a.close_price, a.close_size) == (
        25.0,
        4000.0,
        25.25,
        12000.0,
    )
    assert cache.factors("AAPL") == {MON: 4.0}


# --- the service --------------------------------------------------------------------------------

NOW = date_to_ts(date(2026, 1, 16)) + 23 * 3600.0  # Friday evening: its close is in
LAST = day(date(2026, 1, 16))


class FakeAuctions:
    """Every NYSE session of the span asked, open at 100 and close at 101 (sizes 1000, 3000)
    at the day's shares: before ``split_day``, the shares are halved by a 2:1 split since."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int, int]] = []
        self.split_day: int | None = None

    def auctions(self, symbol: SymbolInfo, start: date, end: date) -> list[DayAuction]:
        self.calls.append((symbol.symbol, day(start), day(end)))
        days = nyse_hours()[0]
        held = days[(days >= day(start)) & (days <= day(end))]
        return [DayAuction(d, 100.0, 1000.0, 101.0, 3000.0) for d in held.tolist()]

    def day_factors(self, symbol: SymbolInfo, days: np.ndarray) -> np.ndarray:
        split = self.split_day
        return np.where((split is not None) & (days < (split or 0)), 2.0, 1.0)


@pytest.fixture
def source() -> FakeAuctions:
    return FakeAuctions()


def make(
    tmp_path: Path, source: FakeAuctions | None, clock: Callable[[], float] | None = None
) -> AuctionService:
    providers = [] if source is None else [source]
    return AuctionService(
        providers, AuctionCache(tmp_path / "bars.db"), clock=clock or (lambda: NOW)
    )


def test_the_newest_year_comes_first_then_a_year_back_a_step_to_2016(
    tmp_path: Path, source: FakeAuctions
) -> None:
    service = make(tmp_path, source)
    assert service.last_day() == LAST
    while service.step(AAPL):
        pass
    spans = [(a, b) for _, a, b in source.calls]
    assert spans[0] == (LAST - 365, LAST)
    for (a, _), (c, d) in itertools.pairwise(spans):
        assert d == a - 1  # each the year before the last
        assert d - c <= 365
    assert spans[-1][0] == FIRST_DAY
    assert service.pending("AAPL") is None
    first, oldest, complete = service.depths()["AAPL"]
    assert (first, oldest, complete) == (date(2016, 1, 1), date(2016, 1, 4), True)


def test_each_new_session_is_asked_once_its_close_is_in(
    tmp_path: Path, source: FakeAuctions
) -> None:
    clock = Clock()
    service = make(tmp_path, source, clock)
    while service.step(AAPL):
        pass
    tuesday = day(date(2026, 1, 20))  # Monday the 19th is a holiday
    clock.now = date_to_ts(date(2026, 1, 20)) + 21 * 3600  # its close, not the delay after it
    assert service.pending("AAPL") is None
    clock.now += 16 * 60
    assert service.pending("AAPL") == (LAST + 1, tuesday)
    assert service.step(AAPL)
    assert service.depths()["AAPL"][2]


def test_an_unoffered_symbol_or_no_provider_downloads_nothing(
    tmp_path: Path, source: FakeAuctions
) -> None:
    assert not make(tmp_path, source).step(IDX)
    assert not make(tmp_path / "none", None).offered(AAPL)
    assert not make(tmp_path / "none", None).step(AAPL)
    assert source.calls == []


def test_a_split_before_the_download_is_stored_at_todays_shares(
    tmp_path: Path, source: FakeAuctions
) -> None:
    source.split_day = LAST
    service = make(tmp_path, source)
    service.step(AAPL)
    (before,) = AuctionCache(tmp_path / "bars.db").read("AAPL", LAST - 1, LAST - 1)
    (after,) = AuctionCache(tmp_path / "bars.db").read("AAPL", LAST, LAST)
    assert (before.open_price, before.open_size) == (50.0, 2000.0)
    assert (after.open_price, after.open_size) == (100.0, 1000.0)


def test_a_split_since_the_download_rescales_what_is_stored_once_a_run(
    tmp_path: Path, source: FakeAuctions
) -> None:
    clock = Clock()
    make(tmp_path, source, clock).step(AAPL)  # the newest year, no split
    source.split_day = LAST  # a split takes effect on the last day: every day before it halves
    clock.now = date_to_ts(date(2026, 1, 20)) + 22 * 3600
    service = make(tmp_path, source, clock)  # the app after a restart
    service.step(AAPL)
    cache = AuctionCache(tmp_path / "bars.db")
    (before,) = cache.read("AAPL", LAST - 1, LAST - 1)
    (after,) = cache.read("AAPL", LAST, LAST)
    assert (before.close_price, before.close_size) == (50.5, 6000.0)
    assert (after.close_price, after.close_size) == (101.0, 3000.0)
    source.split_day = LAST - 1  # read again only on the next run
    service.step(AAPL)
    assert cache.read("AAPL", LAST - 1, LAST - 1) == [before]


def test_bars_read_their_stored_auctions_and_nan_elsewhere(
    tmp_path: Path, source: FakeAuctions
) -> None:
    service = make(tmp_path, source)
    unstored = frame_at([LAST * SECONDS_PER_DAY])
    assert service.attach(AAPL, Interval.D1, unstored).auction is None  # nothing asked yet
    service.step(AAPL)
    frame = frame_at([(LAST - 400) * SECONDS_PER_DAY, LAST * SECONDS_PER_DAY])
    out = service.attach(AAPL, Interval.D1, frame).auction
    assert out is not None
    np.testing.assert_array_equal(out, [[NAN] * 4, [100.0, 1000.0, 101.0, 3000.0]])
    months = frame_at([day(date(2025, 12, 1)) * SECONDS_PER_DAY, LAST * SECONDS_PER_DAY])
    out = service.attach(AAPL, Interval.M1, months).auction
    assert out is not None
    # December's first and last session; January's last (the 30th) is still to come.
    np.testing.assert_array_equal(out, [[100.0, NAN, 101.0, NAN], [100.0, NAN, NAN, NAN]])
    assert service.attach(AAPL, Interval.D1, BarFrame.empty()).auction is None


def test_the_prices_of_dividend_adjusted_bars_take_their_days_factor_the_sizes_do_not(
    tmp_path: Path, source: FakeAuctions
) -> None:
    service = make(tmp_path, source)
    service.step(AAPL)
    asked: list[list[int]] = []

    def dividends(days: IntArray) -> FloatArray:
        asked.append(days.tolist())
        return np.full(len(days), 0.5)

    out = service.attach(AAPL, Interval.D1, frame_at([LAST * SECONDS_PER_DAY]), dividends).auction
    assert out is not None
    np.testing.assert_array_equal(out, [[50.0, 1000.0, 50.5, 3000.0]])
    assert asked == [[LAST]]


# --- the backfill queue -------------------------------------------------------------------------


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def auction_jobs(world: World) -> list[str]:
    return [job.symbol for job in world.done if job.kind == "auctions"]


def test_every_us_symbols_auctions_come_after_the_daily_bars_without_a_start(
    world: World, source: FakeAuctions
) -> None:
    auctions = make(world.path, source, world.clock)
    queue = world.queue(auctions=auctions)
    assert drain(queue) is not None  # the app waits for the next session's auctions
    assert [j.kind for j in world.done[:3]] == ["daily"] * 3
    jobs = auction_jobs(world)
    assert set(jobs) == {"US1", "US2"}  # never the index
    assert jobs == sorted(jobs, key=["US1", "US2"].index)  # a symbol's years, one after another
    rows = {r.info.symbol: r for r in queue.status().rows}
    assert rows["US1"].auctions == Depth(date(2016, 1, 1), date(2016, 1, 4), "alpaca", True)
    assert rows["^IDX"].auctions is None
    assert FileLock(world.path / "backfill.lock").acquire()  # released once nothing is left


def test_the_queue_wakes_for_the_next_sessions_auctions_and_the_script_ends(
    world: World, source: FakeAuctions
) -> None:
    auctions = make(world.path, source, world.clock)
    delay = drain(world.queue(auctions=auctions), limit=5000)
    tuesday_ready = date_to_ts(date(2026, 1, 20)) + 21 * 3600 + SIP_DELAY_S
    assert delay == pytest.approx(tuesday_ready - NOW)
    world.clock.now = tuesday_ready
    world.done.clear()
    assert drain(world.queue(auctions=auctions)) is not None
    assert auction_jobs(world) == ["US1", "US2"]  # Tuesday's, one job each
    script = world.queue(auctions=auctions, always=True)
    assert drain(script) is None


def test_a_failed_auctions_job_backs_off_with_its_error(
    world: World, source: FakeAuctions, monkeypatch: pytest.MonkeyPatch
) -> None:
    auctions = make(world.path, source, world.clock)

    def down(_symbol: SymbolInfo, _start: date, _end: date) -> list[DayAuction]:
        raise ProviderError("alpaca is down")

    monkeypatch.setattr(source, "auctions", down)
    queue = world.queue(auctions=auctions)
    for _ in range(4):  # the daily bars, then the first auctions job
        queue.step()
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.error, row.error_series, row.auctions) == ("alpaca is down", "auctions", None)
    delay = queue.step()
    assert delay is not None
    assert delay > 0
