"""The news headlines (E9, ADR 0080): a headline from Alpaca, the bar it counts in, the cache,
the service that downloads and polls them, and the backfill queue's news jobs. Hand vectors and
the golden models of ``tests.golden.news_models``; fakes, no network."""

from __future__ import annotations

import itertools
import math
import threading
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data import news_service
from app.data.backfill import Depth
from app.data.cache.news_cache import NewsCache
from app.data.news import Headline, bar_of, counts, ends, parse
from app.data.news_service import FIRST_S, FRESH_S, OVERLAP_S, YEAR_S, NewsPoller, NewsService
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, IntArray, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from tests.golden.auction_models import utc
from tests.golden.news_models import golden_close, golden_counts
from tests.unit.data.test_backfill import World, drain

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


def day(d: date) -> int:
    return (d - date(1970, 1, 1)).days


def frame_at(times: Sequence[int]) -> BarFrame:
    flat = np.full(len(times), 10.0)
    return BarFrame.from_columns(np.asarray(times, dtype=np.int64), flat, flat, flat, flat)


def ints(values: Sequence[int]) -> IntArray:
    return np.asarray(values, dtype=np.int64)


# --- a headline ---------------------------------------------------------------------------------


def test_a_headline_reads_its_time_and_names_symbols_in_chartlabs_spelling() -> None:
    item = {
        "id": 24843171,
        "headline": "Apple and Berkshire",
        "author": "Benzinga Newsdesk",
        "created_at": "2021-12-31T11:08:42Z",
        "updated_at": "2021-12-31T12:00:00Z",
        "summary": "",
        "content": "",
        "url": "https://www.benzinga.com/news/1",
        "images": [],
        "symbols": ["AAPL", "BRK.B"],
        "source": "benzinga",
    }
    assert parse(item) == Headline(
        24843171,
        utc(2021, 12, 31, 11, 8) + 42,
        "Apple and Berkshire",
        "benzinga",
        "https://www.benzinga.com/news/1",
        ("AAPL", "BRK-B"),
    )
    bare = parse({"id": 1, "created_at": "2021-12-31T11:08:42Z"})
    assert (bare.headline, bare.url, bare.symbols) == ("", "", ())


# --- when a bar closes --------------------------------------------------------------------------


def sessions(first: date, last: date) -> list[tuple[int, int, int]]:
    days, opens, closes = nyse_hours()
    keep = (days >= day(first)) & (days <= day(last))
    return list(zip(days[keep].tolist(), opens[keep].tolist(), closes[keep].tolist(), strict=True))


# 2026-11-23 to 2026-12-04: Thanksgiving (Thursday 26th) closed, Friday 27th a half day (13:00).
WEEKS = (date(2026, 11, 23), date(2026, 12, 4))


@pytest.mark.parametrize("interval", [Interval.MIN1, Interval.MIN5, Interval.H1, Interval.H4])
def test_an_intraday_bar_closes_after_its_length_or_at_its_sessions_close(
    interval: Interval,
) -> None:
    start = utc(2026, 11, 23, 9, 0) - interval.seconds * 10
    times = list(range(start, utc(2026, 12, 5, 1, 30), interval.seconds))
    want = golden_close(times, "intraday", sessions(*WEEKS), interval.seconds)
    assert ends(frame_at(times), interval).tolist() == want


def test_the_half_days_last_hour_closes_at_its_early_close() -> None:
    times = [utc(2026, 11, 27, 17, 30), utc(2026, 11, 27, 20, 30)]
    assert ends(frame_at(times), Interval.H1).tolist() == [
        utc(2026, 11, 27, 18, 0),  # 13:00 New York
        utc(2026, 11, 27, 21, 30),  # after the close: its own length
    ]


@pytest.mark.parametrize("interval", [Interval.D1, Interval.W1, Interval.M1])
def test_a_daily_or_longer_bar_closes_at_its_last_sessions_close(interval: Interval) -> None:
    first, last = date(2025, 12, 1), date(2026, 3, 31)  # Christmas, New Year, MLK, Presidents' Day
    times = [date_to_ts(first + timedelta(days=i)) for i in range((last - first).days + 1)]
    month = timedelta(days=40)
    want = golden_close(times, interval.value, sessions(first - month, last + month))
    assert ends(frame_at(times), interval).tolist() == want


def test_a_holiday_closes_a_day_later_and_no_bars_close_never() -> None:
    christmas = date_to_ts(date(2025, 12, 25))
    assert ends(frame_at([christmas]), Interval.D1).tolist() == [christmas + SECONDS_PER_DAY]
    assert ends(BarFrame.empty(), Interval.D1).tolist() == []


# --- the count of a bar -------------------------------------------------------------------------

# Monday 2026-01-12 to Friday the 16th; each session closes at 21:00 UTC (16:00 New York).
WEEK = [date_to_ts(date(2026, 1, d)) for d in range(12, 17)]
CLOSE = [utc(2026, 1, d, 21) for d in range(12, 17)]
TIMES = [
    utc(2026, 1, 11, 15),  # Sunday: in Monday's bar, the first, which has no window
    utc(2026, 1, 12, 20, 59),  # Monday, before the close
    utc(2026, 1, 12, 21),  # Monday at the close: still Monday's
    utc(2026, 1, 12, 21, 1),  # after the close: Tuesday's
    utc(2026, 1, 13, 14),  # Tuesday
    utc(2026, 1, 15, 21, 30),  # Thursday after the close: Friday's
]
SATURDAY = utc(2026, 1, 17, 12)


@pytest.mark.parametrize(
    ("span", "now", "want"),
    [
        ((0, SATURDAY), SATURDAY, [NAN, 2, 0, 0, 1]),
        # The span begins Tuesday: Tuesday's window began on Monday, before it.
        ((utc(2026, 1, 13), SATURDAY), SATURDAY, [NAN, NAN, 0, 0, 1]),
        # The span ends Thursday noon: Thursday's and Friday's windows are not all asked.
        ((0, utc(2026, 1, 15, 12)), SATURDAY, [NAN, 2, 0, NAN, NAN]),
        # Friday 18:00, the span asked ten minutes ago: Friday's bar counts what came so far.
        ((0, utc(2026, 1, 16, 17, 50)), utc(2026, 1, 16, 18), [NAN, 2, 0, 0, 1]),
        # The same an hour stale: the open bar is unknown.
        ((0, utc(2026, 1, 16, 17)), utc(2026, 1, 16, 18), [NAN, 2, 0, 0, NAN]),
        (None, SATURDAY, [NAN] * 5),  # nothing asked
    ],
)
def test_a_bar_counts_the_headlines_since_the_last_close_where_they_were_asked(
    span: tuple[int, int] | None, now: int, want: list[float]
) -> None:
    close = ends(frame_at(WEEK), Interval.D1)
    assert close.tolist() == CLOSE
    got = counts(close, ints(TIMES), span, now)
    np.testing.assert_array_equal(got, want)
    np.testing.assert_array_equal(got, golden_counts(CLOSE, TIMES, span, now))


def test_one_bar_has_no_count_and_a_bar_without_a_session_none_either() -> None:
    assert np.isnan(counts(ints(CLOSE[:1]), ints(TIMES), (0, SATURDAY), SATURDAY)).all()
    got = counts(ints([-1, *CLOSE[:2]]), ints(TIMES), (0, SATURDAY), SATURDAY)
    np.testing.assert_array_equal(got, [NAN, NAN, 2])  # a week without a session closes never


def test_a_headline_belongs_to_the_bar_it_counts_in() -> None:
    at = bar_of(ints(CLOSE), ints([*TIMES, SATURDAY]))
    assert at.tolist() == [-1, -1, -1, 1, 1, 4, -1]  # the first bar's, and after the last
    # A week without a session (close -1) gets none: its neighbours' stay theirs.
    gap = ints([CLOSE[0], -1, *CLOSE[1:]])
    assert bar_of(gap, ints(TIMES)).tolist() == [-1, -1, -1, 2, 2, 5]


@settings(max_examples=60, deadline=None)
@given(
    st.lists(st.integers(0, 40), min_size=2, max_size=25, unique=True),
    st.lists(st.integers(0, 45 * 24), max_size=60),
    st.integers(0, 45 * 24),
    st.integers(0, 45 * 24),
    st.integers(0, 50 * 24),
)
def test_counts_match_the_golden_model_and_never_look_ahead(
    days: list[int], hours: list[int], a: int, b: int, now_hours: int
) -> None:
    base = date_to_ts(date(2026, 1, 5))
    frame = frame_at(sorted(base + d * SECONDS_PER_DAY for d in days))
    close = ends(frame, Interval.D1)
    times = sorted(base + h * 3600 for h in hours)
    span = (base + min(a, b) * 3600, base + max(a, b) * 3600)
    now = base + now_hours * 3600
    got = counts(close, ints(times), span, now)
    np.testing.assert_array_equal(got, golden_counts(close.tolist(), times, span, now))
    # A bar's count uses nothing after its close: the frame cut after any bar counts the same.
    for k in range(2, len(frame) + 1):
        cut = counts(ends(frame.take(np.arange(k)), Interval.D1), ints(times), span, now)
        np.testing.assert_array_equal(cut, got[:k])


# --- the cache ----------------------------------------------------------------------------------


def headline(i: int, t: int, *symbols: str, text: str = "") -> Headline:
    return Headline(i, t, text or f"news {i}", "benzinga", f"https://x/{i}", symbols)


def test_the_cache_links_a_headline_to_each_symbol_and_grows_one_span(tmp_path: Path) -> None:
    cache = NewsCache(tmp_path / "bars.db")
    cache.store(
        ["AAPL", "SPY"], 100, 200, [headline(1, 150, "AAPL", "SPY"), headline(2, 120, "AAPL")]
    )
    assert cache.times("AAPL", 0, 1000).tolist() == [120, 150]
    assert cache.times("SPY", 0, 1000).tolist() == [150]
    assert cache.times("AAPL", 121, 150).tolist() == [150]  # inclusive
    assert [h.id for h in cache.read("AAPL", 0, 1000)] == [2, 1]  # oldest first
    assert cache.read("SPY", 0, 1000)[0].symbols == ("SPY",)
    cache.store(["AAPL"], 50, 99, [])  # an older span adjoining it, with no headlines
    cache.store(["AAPL"], 190, 300, [headline(1, 150, "AAPL", "SPY", text="updated")])
    assert cache.spans() == {"AAPL": (50, 300), "SPY": (100, 200)}
    assert cache.read("AAPL", 150, 150)[0].headline == "updated"  # a newer download replaces it
    assert len(cache.read("AAPL", 0, 1000)) == 2  # still one link each
    assert cache.oldest() == {"AAPL": 120, "SPY": 150}
    cache.store(["MSFT"], 400, 500, [headline(3, 450, "MSFT", "NVDA")])
    assert cache.times("NVDA", 0, 1000).tolist() == []  # not asked: its span does not hold it
    assert "NVDA" not in cache.spans()


# --- the service --------------------------------------------------------------------------------

NOW = date_to_ts(date(2026, 1, 16)) + 23 * 3600  # Friday evening


class Clock:
    def __init__(self) -> None:
        self.now = float(NOW)

    def __call__(self) -> float:
        return self.now


class FakeNews:
    """A headline naming every symbol asked at the start of each day of the span."""

    def __init__(self) -> None:
        self.calls: list[tuple[tuple[str, ...], int, int]] = []

    def news(self, symbols: Sequence[SymbolInfo], first: int, last: int) -> list[Headline]:
        names = tuple(s.symbol for s in symbols)
        self.calls.append((names, first, last))
        start = -(-first // SECONDS_PER_DAY) * SECONDS_PER_DAY
        return [headline(t, t, *names) for t in range(start, last + 1, SECONDS_PER_DAY)]


@pytest.fixture
def source() -> FakeNews:
    return FakeNews()


def make(tmp_path: Path, source: FakeNews | None, clock: Clock | None = None) -> NewsService:
    return NewsService(
        [] if source is None else [source],
        NewsCache(tmp_path / "bars.db"),
        clock=clock or (lambda: float(NOW)),
    )


def test_the_newest_year_comes_first_then_a_year_back_a_step_to_2015(
    tmp_path: Path, source: FakeNews
) -> None:
    service = make(tmp_path, source)
    while service.step(AAPL):
        pass
    spans = [(a, b) for _, a, b in source.calls]
    assert spans[0] == (NOW - YEAR_S, NOW)
    for (a, _), (c, d) in itertools.pairwise(spans):
        assert d == a - 1  # each the year before the last
        assert d - c == YEAR_S - 1 or c == FIRST_S
    assert spans[-1][0] == FIRST_S == date_to_ts(date(2015, 1, 1))
    assert service.pending("AAPL") is None
    assert service.depths()["AAPL"] == (date(2015, 1, 1), date(2015, 1, 1), True)


def test_a_span_left_behind_is_brought_forward_by_the_queue(
    tmp_path: Path, source: FakeNews
) -> None:
    clock = Clock()
    service = make(tmp_path, source, clock)
    service.step(AAPL)
    clock.now += FRESH_S  # the poll's business still
    assert service.pending("AAPL") == (NOW - 2 * YEAR_S, NOW - YEAR_S - 1)
    clock.now += 1
    assert service.pending("AAPL") == (NOW + 1, NOW + FRESH_S + 1)
    assert not service.depths()["AAPL"][2]


def test_every_symbol_has_its_newest_year_before_any_has_an_older_one(
    tmp_path: Path, source: FakeNews
) -> None:
    service = make(tmp_path, source)
    assert service.due([IDX, AAPL, SPY]) == ["AAPL", "SPY"]  # never the index
    service.step(AAPL)
    assert service.due([AAPL, SPY]) == ["SPY", "AAPL"]  # SPY's newest year before AAPL's older
    service.step(SPY)
    service.step(SPY)
    assert service.due([AAPL, SPY]) == ["AAPL", "SPY"]  # the one reaching back the least first


def test_an_unoffered_symbol_or_no_provider_downloads_nothing(
    tmp_path: Path, source: FakeNews
) -> None:
    assert not make(tmp_path, source).step(IDX)
    none = make(tmp_path / "none", None)
    assert not none.offered(AAPL)
    assert not none.step(AAPL)
    assert none.poll([AAPL]) == 0
    assert none.due([AAPL]) == []
    assert source.calls == []


def test_the_poll_asks_once_for_the_fresh_symbols_since_their_oldest_end(
    tmp_path: Path, source: FakeNews
) -> None:
    clock = Clock()
    service = make(tmp_path, source, clock)
    assert service.poll([AAPL, SPY]) == 0  # nothing downloaded yet: the queue's business
    assert source.calls == []
    service.step(AAPL)
    clock.now += 600
    service.step(SPY)
    source.calls.clear()
    clock.now = NOW + 3600.0
    found = service.poll([AAPL, SPY, IDX])
    assert source.calls == [(("AAPL", "SPY"), NOW - OVERLAP_S, NOW + 3600)]
    assert found == 1  # Saturday's first second, naming both
    assert NewsCache(tmp_path / "bars.db").spans()["AAPL"] == (NOW - YEAR_S, NOW + 3600)
    clock.now += FRESH_S + 1  # left behind: the queue brings them forward, not the poll
    assert service.poll([AAPL, SPY]) == 0
    assert len(source.calls) == 1


def test_bars_read_their_counts_where_the_headlines_were_asked(
    tmp_path: Path, source: FakeNews
) -> None:
    service = make(tmp_path, source)
    week = frame_at(WEEK)
    assert service.attach(AAPL, Interval.D1, week).news is None  # nothing asked yet
    service.step(AAPL)
    out = service.attach(AAPL, Interval.D1, week).news
    assert out is not None
    # Each day's headline at 00:00 UTC counts in that day's bar (Monday's has no window).
    np.testing.assert_array_equal(out, [NAN, 1, 1, 1, 1])
    old = frame_at([date_to_ts(date(2020, 1, 6)), date_to_ts(date(2020, 1, 7))])
    out = service.attach(AAPL, Interval.D1, old).news
    assert out is not None
    assert np.isnan(out).all()  # before the span
    assert service.attach(AAPL, Interval.D1, BarFrame.empty()).news is None
    assert [h.time for h in service.headlines("AAPL", WEEK[1], WEEK[2])] == WEEK[1:3]


def test_the_poller_polls_until_it_is_stopped(
    tmp_path: Path, source: FakeNews, monkeypatch: pytest.MonkeyPatch
) -> None:
    polled = threading.Event()
    service = make(tmp_path, source)

    def poll(symbols: Sequence[SymbolInfo]) -> int:
        polled.set()
        raise RuntimeError("a failed poll is logged and tried again")

    monkeypatch.setattr(news_service, "POLL_S", 0.01)
    monkeypatch.setattr(service, "poll", poll)
    poller = NewsPoller(service, [AAPL])
    poller.start()
    assert polled.wait(5.0)
    poller.stop()
    assert not poller._thread.is_alive()  # pyright: ignore[reportPrivateUsage]


# --- the backfill queue -------------------------------------------------------------------------


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def test_every_us_symbols_news_come_after_the_daily_bars_without_a_start(
    world: World, source: FakeNews
) -> None:
    news = NewsService([source], NewsCache(world.path / "bars.db"), clock=world.clock)
    queue = world.queue(news=news)
    assert drain(queue, limit=5000) is not None  # the app wakes for a span left behind
    assert [j.kind for j in world.done[:3]] == ["daily"] * 3
    jobs = [j.symbol for j in world.done if j.kind == "news"]
    assert set(jobs) == {"US1", "US2"}  # never the index
    assert jobs[:2] == ["US1", "US2"]  # the newest year of each first
    rows = {r.info.symbol: r for r in queue.status().rows}
    oldest = date(2015, 1, 1)
    assert rows["US1"].news == Depth(oldest, oldest, "alpaca", True)
    assert rows["^IDX"].news is None
    assert drain(world.queue(news=news, always=True)) is None  # the script ends
