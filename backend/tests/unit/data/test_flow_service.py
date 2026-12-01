"""The order flow's service, cache and place in the backfill queue (E10): which sessions and
chunks are downloaded and in what order, the tick test's state from one chunk to the next, how a
bar reads its minutes (NaN where not downloaded), and the queue's jobs. Fakes, no network."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from app.data import backfill, flow_service
from app.data.backfill import FileLock, Job, NotBackfillableError
from app.data.cache.flow_cache import FlowCache
from app.data.flow_service import CHUNK_S, FlowService, recent_sessions
from app.data.order_flow import Carry, FlowSums
from app.data.providers.alpaca import SIP_DELAY_S, serves
from app.data.providers.base import ProviderError
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from tests.unit.data.test_backfill import IDX, NOW, US1, US2, World, drain

# 2026-01-16 is a Friday in EST: its session is 14:30 to 21:00 UTC, 78 chunks.
OPEN = date_to_ts(date(2026, 1, 16)) + 14 * 3600 + 30 * 60
CLOSE = OPEN + 6 * 3600 + 30 * 60
BEFORE = OPEN - 86_400  # Thursday's open


class FakeFlow:
    """Each minute: 100 shares bought, 40 sold, 10 unclassified; the state after a chunk names
    the chunk, so the next one's start can be checked."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int, int, Carry]] = []
        self.fail = False
        self.factor = 1.0  # the split factor of every day, as Alpaca's daily bars give it
        self.offers = True

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return self.offers and serves(symbol)

    def day_factors(self, symbol: SymbolInfo, days: np.ndarray) -> np.ndarray:
        return np.full(len(days), self.factor)

    def fetch_flow(
        self, symbol: SymbolInfo, start: int, end: int, carry: Carry
    ) -> tuple[FlowSums, Carry]:
        if self.fail:
            raise ProviderError("alpaca is down")
        self.calls.append((symbol.symbol, start, end, carry))
        minute = np.arange(start, end + 1, 60, dtype=np.int64)
        ones = np.ones(len(minute))
        return FlowSums(minute, 100 * ones, 40 * ones, 10 * ones), Carry(float(start), 1)


@pytest.fixture
def source() -> FakeFlow:
    return FakeFlow()


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def service(tmp_path: Path, source: FakeFlow, now: float = NOW) -> FlowService:
    return FlowService([source], FlowCache(tmp_path / "bars.db"), clock=lambda: now)


def bars(start: int, count: int, step: int) -> BarFrame:
    time = start + step * np.arange(count)
    flat = np.full(count, 10.0)
    return BarFrame.from_columns(time, flat, flat, flat, flat)


# --- which sessions -----------------------------------------------------------------------------


def test_the_recent_sessions_are_the_closed_ones_newest_first() -> None:
    sessions = recent_sessions(NOW)
    assert len(sessions) == flow_service.SESSIONS == 20
    assert sessions[0] == (OPEN, CLOSE)
    assert sessions[1][0] == BEFORE
    assert [o for o, _ in sessions] == sorted((o for o, _ in sessions), reverse=True)
    # The day before Christmas closed early: a half day is 42 chunks.
    half = next(s for s in sessions if s[0] == date_to_ts(date(2025, 12, 24)) + 14 * 3600 + 1800)
    assert (half[1] - half[0]) // CHUNK_S == 42
    # A session counts once SIP serves its close: 16 minutes after it.
    assert recent_sessions(CLOSE + SIP_DELAY_S - 1)[0][0] == BEFORE
    assert recent_sessions(CLOSE + SIP_DELAY_S)[0][0] == OPEN
    days, _, _ = nyse_hours()
    assert len(recent_sessions(float(days[0]) * 86_400)) == 0  # before the calendar: none


# --- the cache ----------------------------------------------------------------------------------


def test_the_cache_keeps_the_minutes_the_chunks_and_the_state(tmp_path: Path) -> None:
    cache = FlowCache(tmp_path / "bars.db")
    minute = np.array([OPEN, OPEN + 60], dtype=np.int64)
    sums = FlowSums(minute, np.array([1.0, 2.0]), np.array([3.0, 4.0]), np.array([5.0, 6.0]))
    cache.store("US1", sums, OPEN, Carry(101.5, -1), 1.0)
    cache.store("US1", FlowSums.empty(), OPEN + CHUNK_S, Carry(), 1.0)  # a chunk without a trade
    assert cache.done("US1", OPEN, CLOSE).tolist() == [OPEN, OPEN + CHUNK_S]
    assert cache.done("US2", OPEN, CLOSE).tolist() == []
    assert cache.carry("US1", OPEN) == Carry(101.5, -1)
    assert cache.carry("US1", OPEN + CHUNK_S) == Carry()
    assert cache.carry("US1", OPEN + 2 * CHUNK_S) is None
    read = cache.read("US1", OPEN, OPEN + 59)
    assert (read.minute.tolist(), read.buy.tolist(), read.other.tolist()) == ([OPEN], [1], [5])
    assert len(cache.read("US2", OPEN, CLOSE).minute) == 0
    # Another cache on the same file (the app after a restart) reads the same.
    assert FlowCache(tmp_path / "bars.db").carry("US1", OPEN) == Carry(101.5, -1)


# --- what is downloaded, in what order ----------------------------------------------------------


def test_a_session_is_downloaded_in_order_from_the_state_of_the_chunk_before(
    tmp_path: Path, source: FakeFlow
) -> None:
    flow = service(tmp_path, source)
    assert flow.offered(US1)
    assert not flow.offered(IDX)
    assert flow.pending("US1") == (OPEN, Carry())  # the newest session, from nothing
    for _ in range(3):
        assert flow.step(US1)
    assert source.calls == [
        ("US1", OPEN, OPEN + 299, Carry()),
        ("US1", OPEN + 300, OPEN + 599, Carry(float(OPEN), 1)),
        ("US1", OPEN + 600, OPEN + 899, Carry(float(OPEN + 300), 1)),
    ]
    assert flow.progress() == ({"US1": 0}, 20)
    for _ in range(75):
        flow.step(US1)
    assert flow.progress() == ({"US1": 1}, 20)
    # The session before starts from nothing again: the tick test does not cross a night.
    assert flow.pending("US1") == (BEFORE, Carry())
    assert flow.pending("US2") == (OPEN, Carry())  # another symbol has its own


def test_nothing_is_left_once_the_recent_sessions_are_stored(
    tmp_path: Path, source: FakeFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(flow_service, "SESSIONS", 2)
    flow = service(tmp_path, source)
    steps = 0
    while flow.step(US1):
        steps += 1
    assert steps == 2 * 78
    assert flow.progress() == ({"US1": 2}, 2)
    assert flow.pending("US1") is None
    assert not flow.step(IDX)  # no provider has its trades: nothing is asked
    assert len(source.calls) == steps
    # The next session, once it has closed, is one more to download.
    monday = service(tmp_path, source, now=NOW + 4 * 86_400)  # Tuesday night: Monday is a holiday
    assert monday.progress() == ({"US1": 1}, 2)
    pending = monday.pending("US1")
    assert pending is not None
    assert pending[0] > CLOSE


# --- how a bar reads it -------------------------------------------------------------------------


def test_bars_read_the_sums_of_their_minutes_and_nan_where_not_downloaded(
    tmp_path: Path, source: FakeFlow
) -> None:
    flow = service(tmp_path, source)
    one = bars(OPEN, 390, 60)
    assert flow.attach(US1, Interval.MIN1, one).flow is None  # nothing stored: as it is
    for _ in range(3):
        flow.step(US1)  # the first 15 minutes
    got = flow.attach(US1, Interval.MIN1, one).flow
    assert got is not None
    assert got[:15].tolist() == [[100, 40, 10]] * 15
    assert np.isnan(got[15:]).all()
    five = flow.attach(US1, Interval.MIN5, bars(OPEN, 78, 300)).flow
    assert five is not None
    assert five[:3].tolist() == [[500, 200, 50]] * 3
    assert np.isnan(five[3:]).all()
    # A 30-minute bar needs six chunks: with three it has no value, not half of one.
    half_hour = flow.attach(US1, Interval.MIN30, bars(OPEN, 13, 1800)).flow
    assert half_hour is not None
    assert np.isnan(half_hour).all()
    assert flow.attach(US2, Interval.MIN5, bars(OPEN, 78, 300)).flow is None  # another symbol


def test_the_last_hour_ends_at_the_close_and_bars_out_of_hours_have_none(
    tmp_path: Path, source: FakeFlow
) -> None:
    flow = service(tmp_path, source)
    for _ in range(78):
        flow.step(US1)
    hours = flow.attach(US1, Interval.H1, bars(OPEN, 7, 3600)).flow
    assert hours is not None
    assert hours[:6].tolist() == [[6000, 2400, 600]] * 6
    assert hours[6].tolist() == [3000, 1200, 300]  # 20:30 to the close at 21:00: half an hour
    # Extended hours: the pre-market and the after-hours bars are in no chunk.
    extended = flow.attach(US1, Interval.MIN5, bars(OPEN - 600, 82, 300)).flow
    assert extended is not None
    assert np.isnan(extended[:2]).all()
    assert np.isnan(extended[80:]).all()
    assert extended[2:80].tolist() == [[500, 200, 50]] * 78
    # Daily bars and bars to the second are left alone.
    day = bars(date_to_ts(date(2026, 1, 16)), 1, 86_400)
    assert flow.attach(US1, Interval.D1, day).flow is None
    assert flow.attach(US1, Interval.SEC5, bars(OPEN, 10, 5)).flow is None
    assert flow.attach(US1, Interval.MIN5, BarFrame.empty()).flow is None
    # The flow goes where the bars go.
    with_flow = flow.attach(US1, Interval.MIN5, bars(OPEN, 78, 300))
    assert with_flow.take(slice(10, 20)).flow is not None
    assert BarFrame.concat([with_flow, with_flow]).flow is not None
    assert BarFrame.concat([with_flow, bars(OPEN, 2, 300)]).flow is None


# --- the queue ----------------------------------------------------------------------------------


def flow_jobs(world: World) -> list[Job]:
    return [j for j in world.done if j.kind == "flow"]


def test_the_order_flow_is_downloaded_for_the_marked_symbols_after_the_bars(
    world: World, source: FakeFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(flow_service, "SESSIONS", 1)
    flow = service(world.path, source)
    queue = world.queue(flow=flow)
    queue.mark_flow("US1", True)
    drain(queue)
    assert flow_jobs(world) == []  # marked, but the intraday backfill is not running
    assert source.calls == []
    queue.start()
    world.done.clear()
    drain(queue, limit=5000)
    jobs = flow_jobs(world)
    assert len(jobs) == 78  # one chunk a job
    assert {j.symbol for j in jobs} == {"US1"}
    assert jobs[0].series == "flow"
    # Every bar job came before the first chunk of order flow.
    first = world.done.index(jobs[0])
    assert all(j.kind != "flow" for j in world.done[:first])
    assert all(j.kind == "flow" for j in world.done[first:])
    assert world.background >= 78  # behind the charts, as the bars' chunks
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.flow_marked, row.flow_done, row.flow_bytes) == (True, 1, 0)


def test_what_a_symbol_has_and_what_the_rest_would_take(world: World, source: FakeFlow) -> None:
    queue = world.queue(flow=service(world.path, source))
    rows = {r.info.symbol: r for r in queue.status().rows}
    assert (rows["US1"].flow_marked, rows["US1"].flow_done) == (False, 0)
    assert rows["US1"].flow_bytes == 20 * 390 * 64  # twenty sessions, a row a minute
    assert (rows["^IDX"].flow_done, rows["^IDX"].flow_bytes) == (None, None)  # not offered
    with pytest.raises(NotBackfillableError, match="trades and quotes of \\^IDX"):
        queue.mark_flow("^IDX", True)
    queue.mark_flow("US1", True)
    queue.mark_flow("US2", True)  # one symbol a call: both hold
    queue.mark_flow("US1", False)
    rows = {r.info.symbol: r for r in world.queue(flow=service(world.path, source)).status().rows}
    assert (rows["US1"].flow_marked, rows["US2"].flow_marked) == (False, True)  # after a restart


def test_without_a_provider_of_trades_no_symbol_can_be_marked(world: World) -> None:
    queue = world.queue()  # no order-flow service at all (the tests of E1)
    with pytest.raises(NotBackfillableError):
        queue.mark_flow("US1", True)
    assert all(r.flow_done is None for r in queue.status().rows)


def test_an_unmarked_symbol_keeps_what_it_has_and_gets_nothing_new(
    world: World, source: FakeFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(flow_service, "SESSIONS", 1)
    flow = service(world.path, source)
    queue = world.queue(flow=flow)
    queue.start()
    drain(queue)
    queue.mark_flow("US1", True)
    for _ in range(4):
        queue.step()
    assert len(source.calls) == 4
    queue.mark_flow("US1", False)
    drain(queue)
    assert len(source.calls) == 4
    got = flow.attach(US1, Interval.MIN5, bars(OPEN, 78, 300)).flow
    assert got is not None
    assert np.isfinite(got[:4]).all()
    assert np.isnan(got[4:]).all()


def test_a_failed_chunk_backs_off_with_its_error_and_holds_the_lock_like_a_bar_job(
    world: World, source: FakeFlow
) -> None:
    queue = world.queue(flow=service(world.path, source))
    queue.start()
    drain(queue)
    queue.mark_flow("US1", True)
    source.fail = True
    delay = queue.step()
    assert delay is not None
    assert delay > 0
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.error, row.error_series, row.state) == ("alpaca is down", "flow", "error")
    assert not FileLock(world.path / "backfill.lock").acquire()  # held, as for a bar job
    source.fail = False
    world.clock.now += 3600
    assert queue.step() == 0
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert row.error is None


# --- the review's findings ----------------------------------------------------------------------


def test_an_error_of_the_order_flow_goes_with_the_mark(world: World, source: FakeFlow) -> None:
    queue = world.queue(flow=service(world.path, source))
    queue.start()
    drain(queue)
    queue.mark_flow("US1", True)
    source.fail = True
    queue.step()
    queue.mark_flow("US1", False)
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.error, row.state) == (None, "done")  # nothing of it is wanted any more


def test_a_marked_symbol_no_longer_served_is_left_alone_not_spun_on(
    world: World, source: FakeFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    flow = service(world.path, source)
    queue = world.queue(flow=flow)
    queue.start()
    drain(queue)
    queue.mark_flow("US1", True)
    source.offers = False  # e.g. its type changed in the universe
    world.done.clear()
    assert drain(queue) != 0
    assert flow_jobs(world) == []
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.flow_marked, row.flow_done) == (True, None)
    # And a job that downloads nothing is a failure with a wait, never a success to repeat.
    source.offers = True

    def nothing(_info: SymbolInfo) -> bool:
        return False

    monkeypatch.setattr(flow, "step", nothing)
    delay = queue.step()
    assert delay is not None
    assert delay > 0
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.error, row.error_series) == ("no chunk of order flow came", "flow")


def test_a_split_since_the_download_rescales_what_is_stored(
    tmp_path: Path, source: FakeFlow
) -> None:
    flow = service(tmp_path, source)
    for _ in range(2):
        flow.step(US1)
    before = flow.attach(US1, Interval.MIN5, bars(OPEN, 3, 300)).flow
    assert before is not None
    assert before[:2].tolist() == [[500, 200, 50]] * 2
    # The next run of the app, after a 10:1 split: Alpaca's daily bars give the day a factor 10.
    source.factor = 10.0
    later = service(tmp_path, source)
    later.step(US1)
    after = later.attach(US1, Interval.MIN5, bars(OPEN, 3, 300)).flow
    assert after is not None
    assert after.tolist() == [[5000, 2000, 500]] * 3  # the two stored chunks, and the new one
    # Checked once a run: the factor is read for the stored days, then only for each new chunk.
    cache = FlowCache(tmp_path / "bars.db")
    assert cache.factors("US1") == {OPEN // 86_400: 10.0}
    later.step(US1)
    assert cache.read("US1", OPEN, OPEN + 59).buy.tolist() == [1000]  # not rescaled twice


def test_a_marked_symbol_is_queued_until_its_order_flow_is_in(
    world: World, source: FakeFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(flow_service, "SESSIONS", 1)
    queue = world.queue(flow=service(world.path, source))
    monkeypatch.setattr(type(queue), "live", property(lambda _self: True))  # as in the app
    queue.start()
    for _ in range(500):
        if all(r.state == "done" for r in queue.status().rows if r.info.symbol == "US1"):
            break
        queue.step()
    queue.mark_flow("US1", True)
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.state, row.flow_done) == ("queued", 0)  # its bars are complete, its flow is not
    drain(queue, limit=5000)
    row = next(r for r in queue.status().rows if r.info.symbol == "US1")
    assert (row.state, row.flow_done) == ("done", 1)


def test_the_queue_wakes_for_the_next_session_of_a_marked_symbol(
    world: World, source: FakeFlow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(flow_service, "SESSIONS", 1)
    flow = service(world.path, source, now=NOW)
    queue = world.queue(flow=flow)
    queue.start()
    assert drain(queue) is None  # no symbol marked: nothing until something is asked
    queue.mark_flow("US1", True)
    delay = drain(queue, limit=5000)
    # Friday's session is in. The next one closes on Tuesday (Monday is a holiday): the queue
    # sleeps until its order flow can be asked for, not for ever.
    tuesday_close = date_to_ts(date(2026, 1, 20)) + 21 * 3600
    assert delay == pytest.approx(tuesday_close + SIP_DELAY_S - NOW)
    assert flow_service.next_session(NOW) == tuesday_close + SIP_DELAY_S
    # The script ends when nothing is left: it does not wait for a session.
    script = world.queue(flow=flow, always=True)
    assert drain(script, limit=5000) is None


def test_the_script_says_what_the_order_flow_takes_before_it_downloads(
    world: World, source: FakeFlow, capsys: pytest.CaptureFixture[str]
) -> None:
    queue = world.queue(flow=service(world.path, source))
    backfill.announce_flow(queue)
    assert capsys.readouterr().out == ""  # nothing marked: nothing to say
    queue.mark_flow("US1", True)
    backfill.announce_flow(queue)
    out = capsys.readouterr().out
    assert "Order flow of US1: 20 sessions to download, about 0.5 MB on disk" in out
    assert "an estimate" in out
    assert source.calls == []  # said before anything is asked of the provider
