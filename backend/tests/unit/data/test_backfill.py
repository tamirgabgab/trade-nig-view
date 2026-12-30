"""The backfill queue (E1, ADR 0066) on fake providers: its order, resume after a restart,
back-off, the paused provider, the lock between processes and what the readers get. No thread:
``step`` runs one job."""

from __future__ import annotations

import random
from collections.abc import Generator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.data import backfill
from app.data.auction_service import AuctionService
from app.data.backfill import (
    BYTES_PER_BAR,
    MAX_FAILS,
    PAUSED_WAIT_S,
    BackfillQueue,
    FileLock,
    Job,
    NotBackfillableError,
    minute_bars,
)
from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.corporate_actions import CorporateActions
from app.data.flow_service import FlowService
from app.data.news_service import NewsService
from app.data.providers.alpaca import HISTORY_START, serves
from app.data.providers.base import ProviderError
from app.data.ratelimit import CircuitBreaker
from app.data.universe import Universe
from app.errors import ChartLabError
from app.models.bars import BarFrame, Interval, date_to_ts, ts_to_date
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore
from tests.unit.data.factories import bars
from tests.unit.data.test_bar_service import FakeProvider
from tests.unit.data.test_bar_service_alpaca import session
from tests.unit.data.test_corporate_actions import Sources

TODAY = date(2026, 1, 16)  # a Friday
NOW = date_to_ts(TODAY) + 23 * 3600.0
US1 = SymbolInfo(
    symbol="US1", display="US1", name="One", type="stock", group="Stocks", exchange="NASDAQ"
)
US2 = SymbolInfo(
    symbol="US2", display="US2", name="Two", type="etf", group="ETFs", exchange="NYSE Arca"
)
IDX = SymbolInfo(
    symbol="^IDX", display="IDX", name="Index", type="index", group="Indices", exchange="SNP"
)
DAILY = bars([TODAY - timedelta(days=d) for d in (3, 2, 1, 0)], [10.0, 11.0, 12.0, 13.0])
D1, H1, M5, M1 = Interval.D1, Interval.H1, Interval.MIN5, Interval.MIN1


class FakeAlpaca(FakeProvider):
    """Intraday bars of US stocks and ETFs only, as Alpaca."""

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return serves(symbol) and super().supports_intraday(symbol, base)


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> float:
        return self.now


class World:
    """A cache and a store on disk, the two providers, and queues built on them (a second
    queue is the app after a restart)."""

    def __init__(self, tmp_path: Path) -> None:
        self.path = tmp_path
        self.clock = Clock()
        self.yahoo = FakeProvider("yahoo", DAILY)
        minutes = BarFrame.concat([session(TODAY - timedelta(days=d)) for d in (2, 1, 0)])
        self.alpaca = FakeAlpaca(
            "alpaca",
            BarFrame.empty(),
            only=set(),
            hourly=minutes,
            minutes={M5: minutes, M1: minutes},
        )
        self.background = 0
        self.done: list[Job] = []
        self.sources = Sources()

    @contextmanager
    def _background(self) -> Generator[None]:
        self.background += 1
        yield

    def queue(
        self,
        *,
        alpaca: bool = True,
        actions: bool = False,
        always: bool = False,
        lock: FileLock | None = None,
        flow: FlowService | None = None,
        auctions: AuctionService | None = None,
        news: NewsService | None = None,
    ) -> BackfillQueue:
        providers = [self.yahoo, *([self.alpaca] if alpaca else [])]
        self.service = BarService(
            Universe([US1, IDX, US2]),
            BarCache(self.path / "bars.db"),
            providers,
            clock=self.clock,
            today=lambda: TODAY,
            retry_sleep=lambda _s: None,
        )

        def on_job(job: Job, error: str | None) -> None:
            if error is None:
                self.done.append(job)

        return BackfillQueue(
            self.service,
            Universe([US1, IDX, US2]),
            DocumentStore(self.path / "app.db", "backfill", ChartLabError),
            lock or FileLock(self.path / "backfill.lock"),
            actions=CorporateActions(self.sources.alpaca, self.sources.yahoo, today=lambda: TODAY)
            if actions
            else None,
            flow=flow,
            auctions=auctions,
            news=news,
            background=self._background,
            always=always,
            clock=self.clock,
            today=lambda: TODAY,
            rng=random.Random(7),
            on_job=on_job,
        )


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def drain(queue: BackfillQueue, limit: int = 500) -> float | None:
    """Step until the queue waits or has nothing left; the last delay."""
    for _ in range(limit):
        delay = queue.step()
        if delay != 0:
            return delay
    raise AssertionError("the queue never ran dry")


def test_the_status_counts_the_symbols_that_failed_since_one_was_read(world: World) -> None:
    queue = world.queue()
    fail_twice(world, queue)
    status = queue.status()
    assert (status.failing, status.failing_since) == (2, NOW)
    assert status.last_error == status.rows[1].error
    # One symbol's own failure, then another that is read.
    world = World(world.path / "one")
    queue = world.queue()
    world.yahoo.fail = ProviderError("boom")
    queue.step()
    assert queue.status().failing == 1
    world.yahoo.fail = None
    world.clock.now += 11
    queue.step()
    status = queue.status()
    assert (status.failing, status.failing_since, status.current_since) == (0, None, None)


def test_symbols_the_providers_have_nothing_of_are_no_fault_of_the_queue(world: World) -> None:
    """DH9: three delisted symbols made History "not working" with nothing else to download."""
    queue = world.queue(alpaca=False)
    world.yahoo.history = BarFrame.empty()
    for _ in range(3):
        world.clock.now += queue.step() or 0.0
    status = queue.status()
    assert sum(r.error is not None for r in status.rows) >= 2
    assert (status.failing, status.last_error) == (0, None)


@pytest.mark.parametrize(
    ("error", "own"),
    [
        ("no news came", True),
        ("No 1d data for OLD: yahoo: returned no data", True),
        ("Serving cached data; refresh failed: No 1d data for OLD: yahoo: returned no data", True),
        ("No 1d data for OLD: yahoo: returned no data; alpaca: timed out", False),
        ("No 1d data for OLD: alpaca: paused after repeated failures", False),
        ("Read timed out", False),
    ],
)
def test_an_error_is_the_symbols_own_when_every_provider_answered(error: str, own: bool) -> None:
    assert backfill._answered(error) is own  # pyright: ignore[reportPrivateUsage]


# ---------------------------------------------------------------- the order


def test_daily_bars_of_every_symbol_come_first_and_alone_until_start(world: World) -> None:
    queue = world.queue()
    assert drain(queue) is None
    assert world.done == [Job("daily", "US1"), Job("daily", "^IDX"), Job("daily", "US2")]
    assert world.alpaca.minute_calls == []
    assert world.alpaca.hourly_calls == []
    assert not queue.status().running


def test_a_symbol_asked_goes_ahead_the_latest_asked_first(world: World) -> None:
    queue = world.queue()
    queue.request("US2")
    queue.request("^IDX")
    queue.request("NOPE")  # not in the universe: ignored
    drain(queue)
    assert world.done == [Job("daily", "^IDX"), Job("daily", "US2"), Job("daily", "US1")]


def test_after_start_the_newest_window_of_each_series_then_older_chunks_shallowest_first(
    world: World,
) -> None:
    queue = world.queue()
    queue.start()
    assert drain(queue) is None
    intraday = [j for j in world.done if j.kind != "daily"]
    # 1h for every US symbol, then 5m; 1m of none (not marked); the index has no intraday.
    assert intraday[:4] == [
        Job("refresh", "US1", H1),
        Job("refresh", "US2", H1),
        Job("refresh", "US1", M5),
        Job("refresh", "US2", M5),
    ]
    older = intraday[4:]
    assert {j.kind for j in older} == {"extend"}
    assert {j.base for j in older} == {M5}  # 1h's first download already starts in 2016
    # The shallowest series goes next, so the two symbols take turns.
    assert [j.symbol for j in older[:6]] == ["US1", "US2", "US1", "US2", "US1", "US2"]
    for info in (US1, US2):
        coverage = world.service.coverage(info, M5)
        assert coverage is not None
        assert ts_to_date(coverage.start_ts) == HISTORY_START
    status = queue.status()
    assert status.done_days == status.total_days > 0
    assert [r.state for r in status.rows] == ["done", "done", "done"]
    assert world.background == len(intraday)  # every Alpaca job is a background call


def test_a_series_yahoo_filled_first_is_replaced_by_alpacas_not_counted_as_done(
    world: World,
) -> None:
    """Yahoo ahead of Alpaca in DATA_PROVIDERS, and Yahoo serves intraday bars too (as the real
    one does): a series' first download is Yahoo's short window, which cannot go back to 2016."""
    minutes = BarFrame.concat([session(TODAY - timedelta(days=d)) for d in (2, 1, 0)])
    world.yahoo.hourly = minutes
    world.yahoo.minutes = {M5: minutes}
    queue = world.queue()
    queue.start()
    assert drain(queue) is None
    for info in (US1, US2):
        for base in (H1, M5):
            coverage = world.service.coverage(info, base)
            assert coverage is not None
            assert (coverage.source, ts_to_date(coverage.start_ts)) == ("alpaca", HISTORY_START)
    assert [r.state for r in queue.status().rows] == ["done", "done", "done"]
    # The index is not Alpaca's: its Yahoo series is left alone (and is not the queue's).
    assert world.service.coverage(IDX, H1) is None

    # With Alpaca failing the job is an error that names the order, and is tried again.
    again = World(world.path / "second")
    again.yahoo.hourly = minutes
    again.alpaca.fail = ProviderError("down")
    stuck = again.queue()
    stuck.start()
    drain(stuck)
    row = stuck.status().rows[0]
    assert row.state == "error"
    assert row.error is not None
    assert "put alpaca before it in DATA_PROVIDERS" in row.error
    assert Job("refresh", "US1", H1) not in again.done


def test_1m_only_for_the_symbols_marked(world: World) -> None:
    queue = world.queue()
    queue.mark("US2", True)
    queue.start()
    drain(queue)
    minute = {j.symbol for j in world.done if j.base is M1}
    assert minute == {"US2"}
    rows = {r.info.symbol: r for r in queue.status().rows}
    assert rows["US2"].marked
    assert rows["US2"].minute_bytes == 0
    assert not rows["US1"].marked
    assert rows["^IDX"].minute_bytes is None  # no provider has its 1m bars back to 2016
    assert rows["^IDX"].intraday == {}


def test_marking_a_symbol_without_1m_history_is_refused(world: World) -> None:
    queue = world.queue()
    with pytest.raises(NotBackfillableError, match=r"\^IDX"):
        queue.mark("^IDX", True)
    with pytest.raises(NotBackfillableError):
        world.queue(alpaca=False).mark("US1", True)


def test_marks_are_one_symbol_a_call_so_two_changes_both_hold(world: World) -> None:
    queue, script = world.queue(), world.queue()  # the app and scripts/backfill
    queue.mark("US1", True)
    script.mark("US2", True)
    queue.mark("US1", False)
    assert [r.info.symbol for r in queue.status().rows if r.marked] == ["US2"]
    queue.mark("US1", False)  # unmarking twice is nothing


def test_the_1m_estimate_counts_the_sessions_left(world: World) -> None:
    # 2026-01-12 to 2026-01-16 is five sessions.
    assert minute_bars(US1, date(2026, 1, 12), TODAY) == 5 * 390
    assert minute_bars(US1, date(2026, 1, 17), date(2026, 1, 18)) == 0  # a weekend
    row = world.queue().status().rows[0]
    left = minute_bars(US1, HISTORY_START, TODAY) * BYTES_PER_BAR
    assert row.minute_bytes == left
    assert 80e6 < left < 110e6  # the plan's "about 100 MB" for ten years


def test_a_coins_1m_estimate_counts_1440_minutes_a_day_from_2021() -> None:
    coin = SymbolInfo(
        symbol="BTC-USD", display="BTC", name="Bitcoin", type="crypto", group="Crypto",
        exchange="CCC",
    )  # fmt: skip
    assert minute_bars(coin, date(2026, 1, 17), date(2026, 1, 18)) == 2 * 1440  # a weekend too
    # Alpaca has no crypto before 2021-01-01: those days count nothing.
    assert minute_bars(coin, HISTORY_START, date(2021, 1, 2)) == 2 * 1440
    assert minute_bars(coin, date(2021, 1, 3), date(2021, 1, 2)) == 0


def test_without_alpaca_there_is_no_intraday_backfill(world: World) -> None:
    queue = world.queue(alpaca=False)
    queue.start()
    assert drain(queue) is None
    assert not queue.available
    assert {j.kind for j in world.done} == {"daily"}


# ---------------------------------------------------------------- resume


def test_a_restart_continues_where_the_last_chunk_ended(world: World) -> None:
    first = world.queue()
    first.start()
    for _ in range(9):  # three dailies, four newest windows, two older chunks
        first.step()
    reached = world.service.coverage(US1, M5)
    assert reached is not None
    assert HISTORY_START < ts_to_date(reached.start_ts) < TODAY - timedelta(days=365)
    first.stop()

    world.done.clear()
    world.alpaca.minute_calls.clear()
    second = world.queue()  # the app, started again: "running" was stored
    assert second.status().running
    drain(second)
    extends = [c for c in world.alpaca.minute_calls if c[2] < TODAY - timedelta(days=30)]
    # The first older chunk asked after the restart ends the day before what was reached.
    assert max(c[2] for c in extends) < ts_to_date(reached.start_ts)
    after = world.service.coverage(US1, M5)
    assert after is not None
    assert ts_to_date(after.start_ts) == HISTORY_START


def test_pause_is_kept_across_a_restart(world: World) -> None:
    first = world.queue()
    first.start()
    first.pause()
    first.stop()
    second = world.queue()
    assert not second.status().running
    drain(second)
    assert {j.kind for j in world.done} == {"daily"}


# ---------------------------------------------------------------- failures


def test_a_failed_job_backs_off_and_the_error_is_kept(world: World) -> None:
    queue = world.queue()
    world.yahoo.fail = ProviderError("boom")
    delay = queue.step()
    assert delay is not None
    assert 5.0 <= delay <= 10.0  # w/2 + U(0, w/2) with w = 10 s
    row = queue.status().rows[0]
    assert (row.state, row.error_series) == ("error", "1D")
    assert row.error is not None
    assert "boom" in row.error
    calls = len(world.yahoo.calls)

    # Something asked during the wait does not end it (a quotes poll comes every few seconds).
    queue.request("US2")
    world.clock.now += 1
    assert queue.step() == pytest.approx(delay - 1)
    assert len(world.yahoo.calls) == calls

    # After it the next job runs (the failed one waits its own minute), and the queue's wait
    # doubles with every failure in a row.
    world.clock.now += delay
    second = queue.step()
    assert second is not None
    assert 10.0 <= second <= 20.0
    assert world.yahoo.calls[calls][0] == "US2"

    # The error survives a restart; a success clears it.
    queue.stop()
    world.yahoo.fail = None
    world.clock.now += 3600
    again = world.queue()
    assert again.status().rows[0].error is not None
    drain(again)
    assert [r.error for r in again.status().rows] == [None, None, None]


def test_a_job_is_not_retried_before_its_own_wait(world: World) -> None:
    queue = world.queue()
    world.yahoo.fail = ProviderError("boom")
    queue.step()  # US1 fails: its retry is a minute away
    world.yahoo.fail = None
    world.clock.now += 11  # past the queue's own wait
    assert queue.step() == 0  # ^IDX
    assert queue.step() == 0  # US2
    wait = queue.step()
    assert wait is not None
    assert 0 < wait <= 60
    world.clock.now += 61
    assert queue.step() == 0
    assert world.done[-1] == Job("daily", "US1")


def fail_twice(world: World, queue: BackfillQueue) -> None:
    """Two failures in a row: Yahoo's breaker opens (its ten minutes are real time)."""
    world.yahoo.fail = ProviderError("boom")
    for _ in range(2):
        delay = queue.step()
        assert delay is not None
        world.clock.now += delay


def test_the_queue_asks_nothing_of_a_paused_provider(world: World) -> None:
    queue = world.queue()
    fail_twice(world, queue)
    calls = len(world.yahoo.calls)
    for _ in range(5):  # it looks again every half minute at most, and asks nothing
        delay = queue.step()
        assert delay is not None
        assert 0 < delay <= PAUSED_WAIT_S
        world.clock.now += delay
    assert len(world.yahoo.calls) == calls
    # A symbol with nothing cached says why, instead of "loading" for those ten minutes.
    quote = world.service.quotes(["US2"], queue.daily)[0]
    assert not quote.pending
    assert quote.error is not None
    assert "paused" in quote.error


def test_a_paused_provider_does_not_hold_back_the_others(world: World) -> None:
    queue = world.queue()
    queue.start()
    fail_twice(world, queue)  # Yahoo is paused; Alpaca works
    assert drain(queue) == PAUSED_WAIT_S
    assert {j.kind for j in world.done} == {"refresh", "extend"}
    coverage = world.service.coverage(US1, M5)
    assert coverage is not None
    assert ts_to_date(coverage.start_ts) == HISTORY_START


def test_an_error_of_a_series_no_longer_wanted_is_not_shown(world: World) -> None:
    queue = world.queue()
    queue.mark("US1", True)
    store = DocumentStore(world.path / "app.db", "backfill", ChartLabError)
    revision, document, _ = store.get("state") or (0, {}, "")
    store.put("state", revision, {**document, "errors": {"US1": {"series": "1m", "text": "x"}}})
    store.close()
    assert queue.status().rows[0].error == "x"
    queue.mark("US1", False)  # its 1m bars are not wanted: no job will ever clear the error
    row = queue.status().rows[0]
    assert (row.error, row.state) == (None, "idle")


def test_an_unexpected_error_does_not_stop_the_queue(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    queue = world.queue()

    def broken(_info: SymbolInfo) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(world.service, "daily", broken)
    delay = queue.step()
    assert delay
    assert queue.status().rows[0].error == "disk full"
    monkeypatch.undo()
    world.clock.now += delay
    assert queue.step() == 0  # the next symbol


def test_the_script_gives_a_job_up_so_the_run_ends(world: World) -> None:
    queue = world.queue(always=True)
    # The breakers on the test's clock, so their ten minutes pass with it.
    world.service._breakers = {  # pyright: ignore[reportPrivateUsage]
        p: CircuitBreaker(clock=world.clock) for p in world.service.provider_ids
    }
    world.alpaca.fail = ProviderError("no")
    delays: list[float | None] = []
    for _ in range(400):
        delay = queue.step()
        delays.append(delay)
        if delay is None:
            break
        world.clock.now += max(delay, PAUSED_WAIT_S) + 3600
    assert delays[-1] is None
    assert len(world.alpaca.hourly_calls) == 2 * MAX_FAILS  # each symbol's 1h, five tries


# ---------------------------------------------------------------- one queue at a time


def test_the_lock_is_one_process_at_a_time_and_dies_with_its_holder(tmp_path: Path) -> None:
    mine, theirs = FileLock(tmp_path / "x.lock"), FileLock(tmp_path / "x.lock")
    assert mine.acquire()
    assert mine.acquire()  # again by the holder
    assert not theirs.acquire()
    mine.release()
    assert theirs.acquire()
    theirs.release()


def test_a_queue_waits_while_another_process_downloads(world: World) -> None:
    other = FileLock(world.path / "backfill.lock")
    assert other.acquire()
    queue = world.queue()
    queue.start()
    assert drain(queue) == PAUSED_WAIT_S
    assert queue.status().blocked
    assert {j.kind for j in world.done} == {"daily"}  # daily bars need no lock
    other.release()
    assert drain(queue) is None
    assert not queue.status().blocked
    assert other.acquire()  # released once nothing is left to download
    other.release()


def test_pause_releases_the_lock_even_while_other_jobs_remain(world: World) -> None:
    queue = world.queue()
    queue.start()
    for _ in range(5):
        queue.step()
    other = FileLock(world.path / "backfill.lock")
    assert not other.acquire()
    queue.pause()
    world.clock.now += 1000  # the daily bars are due again: a job that needs no lock
    queue.request("US1")
    assert queue.step() == 0
    assert world.done[-1] == Job("daily", "US1")
    assert other.acquire()  # released at once, not only when nothing is left
    other.release()


# ---------------------------------------------------------------- readers


def test_the_daily_reader_never_downloads(world: World) -> None:
    queue = world.queue()
    assert queue.daily(US1) is None
    assert world.yahoo.calls == []
    queue.step()  # the queue downloads it: asked symbols first
    assert world.done == [Job("daily", "US1")]
    fresh = queue.daily(US1)
    assert fresh is not None
    assert (len(fresh.frame), fresh.stale) == (4, False)

    # Past its refresh interval it is served as it is and asked again; stale only once the
    # refresh has failed. Its quote is pending meanwhile, so the page asks again soon.
    world.clock.now += 1000
    world.yahoo.fail = ProviderError("down")
    old = queue.daily(US1)
    assert old is not None
    assert not old.stale
    quote = world.service.quotes(["US1"], queue.daily)[0]
    assert (quote.last, quote.pending, quote.stale) == (13.0, True, False)
    calls = len(world.yahoo.calls)
    queue.step()
    assert len(world.yahoo.calls) > calls
    failed = queue.daily(US1)
    assert failed is not None
    assert failed.stale
    quote = world.service.quotes(["US1"], queue.daily)[0]
    assert (quote.last, quote.pending, quote.stale) == (13.0, False, True)


def test_quotes_read_through_the_queue_are_pending_until_downloaded(world: World) -> None:
    queue = world.queue()
    quotes = world.service.quotes(["US1", "^IDX"], queue.daily)
    assert [q.pending for q in quotes] == [True, True]
    assert world.yahoo.calls == []
    drain(queue)
    quotes = world.service.quotes(["US1", "^IDX"], queue.daily)
    assert [(q.pending, q.last) for q in quotes] == [(False, 13.0), (False, 13.0)]


def test_a_failed_first_download_is_an_error_not_pending_for_ever(world: World) -> None:
    queue = world.queue()
    world.yahoo.fail = ProviderError("no such ticker")
    assert world.service.quotes(["US1"], queue.daily)[0].pending
    queue.step()
    quote = world.service.quotes(["US1"], queue.daily)[0]
    assert not quote.pending
    assert quote.error is not None
    assert "no such ticker" in quote.error


def test_the_corporate_actions_of_every_us_symbol_are_checked_once_a_day(world: World) -> None:
    queue = world.queue(actions=True)
    assert [s.checked for s in queue.actions_summary()] == [None, None]  # the index is not listed
    drain(queue)
    assert [j for j in world.done if j.kind == "actions"] == [
        Job("actions", "US1"),
        Job("actions", "US2"),
    ]
    summary = queue.actions_summary()
    assert [(s.info.symbol, s.checked, s.error) for s in summary] == [
        ("US1", TODAY, None),
        ("US2", TODAY, None),
    ]
    assert summary[0].dividends + summary[0].splits > 0
    calls = len(world.sources.calls)

    queue.stop()
    again = world.queue(actions=True)  # a restart on the same day: the stored check is read
    drain(again)
    assert len(world.sources.calls) == calls
    assert again.actions_summary()[0].checked == TODAY


def test_a_failed_check_is_stored_with_its_reason(world: World) -> None:
    queue = world.queue(actions=True)
    world.sources.fail = True
    drain(queue)
    summary = queue.actions_summary()
    assert summary[0].checked is None
    assert summary[0].error is not None
    assert "down" in summary[0].error


# ---------------------------------------------------------------- the worker thread


def test_a_job_names_its_series() -> None:
    assert Job("extend", "US1", M5).series == "5m"
    assert Job("actions", "US1").series == "actions"  # not "1D": a check, no download


def test_the_thread_outlives_a_step_that_fails(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    queue = world.queue()
    step, failed = queue.step, [False]

    def flaky() -> float | None:
        if not failed[0]:
            failed[0] = True
            raise OSError("app.db is locked")
        return step()

    monkeypatch.setattr(queue, "step", flaky)
    queue.open()
    for _ in range(200):
        if failed[0]:
            break
        backfill.time.sleep(0.01)
    assert queue.live  # it did not die
    everything = {"US1", "US2", "^IDX"}
    for _ in range(200):
        # Which symbols, not how many jobs: on a slow machine the clock moved here makes a
        # daily series due again, and it is rightly downloaded twice.
        if {j.symbol for j in world.done} == everything:
            break
        world.clock.now += PAUSED_WAIT_S + 1  # the wait after the failure is over
        queue.request("US1")  # wakes it
        backfill.time.sleep(0.01)
    queue.stop(5)
    assert not queue.live
    assert {j.symbol for j in world.done} == everything


def test_the_thread_downloads_what_is_asked_and_stops(world: World) -> None:
    queue = world.queue()
    queue.open()
    assert queue.live
    for _ in range(200):
        if len(world.done) == 3:
            break
        backfill.time.sleep(0.01)
    queue.stop(5)
    assert sorted(j.symbol for j in world.done) == ["US1", "US2", "^IDX"]
