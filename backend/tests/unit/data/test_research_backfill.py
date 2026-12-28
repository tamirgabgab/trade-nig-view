"""The research universe's daily bars (QB4, ADR 0148): ``BarService.research_daily`` (``since``,
no data against a failure, Alpaca's adjusted bars for a past member) and the backfill queue's
research lane (only after Load, after the trading universe, missing members stored and not asked
again until the membership file, the first year or the fallback changes; read once a day; a
member that left before the first year not asked). No thread, no network."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from app.data.backfill import BackfillQueue, FileLock, Job
from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.providers.base import ProviderError
from app.data.research import ResearchUniverse
from app.data.trading_calendar import sessions
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError, NoDataError
from app.models.bars import BarFrame, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

TODAY = date(2026, 1, 16)
SINCE = date(2025, 11, 3)
NOW = date_to_ts(TODAY) + 23 * 3600.0
US1 = SymbolInfo(
    symbol="US1", display="US1", name="One", type="stock", group="Stocks", exchange="NASDAQ"
)


def daily(first: date, last: date) -> BarFrame:
    calendar, _, _ = sessions("nyse")
    days = calendar[
        (calendar >= date_to_ts(first) // 86_400) & (calendar <= date_to_ts(last) // 86_400)
    ]
    close = np.linspace(10.0, 20.0, len(days))
    return BarFrame(
        days * 86_400, close, close + 1, close - 1, close, close, np.full(len(days), 1e6)
    )


@dataclass
class Daily:
    """A daily provider with bars of some symbols only; records what was asked."""

    id: str
    by_symbol: dict[str, BarFrame]
    fail: Exception | None = None
    calls: list[tuple[str, date]] = field(default_factory=list[tuple[str, date]])

    def supports(self, symbol: SymbolInfo) -> bool:
        return True

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return False

    def fetch_intraday(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame:
        raise ProviderError("no intraday bars")

    def fetch_daily(self, symbol: SymbolInfo, start: date, end: date) -> BarFrame:
        self.calls.append((symbol.symbol, start))
        if self.fail is not None:
            raise self.fail
        frame = self.by_symbol.get(symbol.symbol, BarFrame.empty())
        return frame.take((frame.time >= date_to_ts(start)) & (frame.time <= date_to_ts(end)))


class World:
    def __init__(self, tmp_path: Path) -> None:
        self.path = tmp_path
        whole = daily(date(2025, 6, 2), TODAY - timedelta(days=1))
        self.yahoo = Daily(
            "yahoo",
            {
                "US1": whole,
                "NEW": whole,
                "OLD": daily(SINCE, date(2025, 12, 31)),
                "REUSED": daily(date(2026, 1, 2), date(2026, 1, 15)),
            },
        )
        self.alpaca_calls: list[str] = []
        self.done: list[Job] = []
        self.as_of = "2026-01-15"
        self.write()

    def write(self) -> None:
        folder = self.path / "research"
        folder.mkdir(exist_ok=True)
        (folder / "sp500_members.csv").write_text(
            f"# S&P 500 membership since {SINCE}, as of {self.as_of}\nticker,first,last\n"
            "US1,2025-11-03,\nNEW,2025-11-03,\nOLD,2025-11-03,2025-12-31\n"
            "GONE,2025-11-03,2025-12-15\nNONE,2025-11-03,2025-12-01\nREUSED,2025-11-03,2025-12-31\n"
        )
        (folder / "sp500_current.csv").write_text(
            "ticker,name,sector,industry,cik\nUS1,One,Information Technology,Chips,1\n"
            "NEW,New,Energy,Oil,2\n"
        )
        (folder / "renames.csv").write_text("old,new,date\n")

    def fallback(self, info: SymbolInfo, start: date, end: date) -> BarFrame:
        self.alpaca_calls.append(info.symbol)
        return daily(SINCE, date(2025, 12, 15)) if info.symbol == "GONE" else BarFrame.empty()

    def queue(
        self, since: date = SINCE, fallback: bool = True, today: date = TODAY
    ) -> BackfillQueue:
        """The app at a start on ``today``, with Settings > Quant's first day ``since`` and
        Alpaca's keys set or not."""
        now = date_to_ts(today) + 23 * 3600.0
        trading = Universe([US1])
        self.service = BarService(
            trading,
            BarCache(self.path / "bars.db"),
            [self.yahoo],
            clock=lambda: now,
            today=lambda: today,
            retry_sleep=lambda _s: None,
        )
        self.research = ResearchUniverse.load(self.path / "research", trading)

        def on_job(job: Job, error: str | None) -> None:
            if error is None:
                self.done.append(job)

        return BackfillQueue(
            self.service,
            trading,
            DocumentStore(self.path / "app.db", "backfill", ChartLabError),
            FileLock(self.path / "backfill.lock"),
            research=self.research,
            research_since=lambda: since,
            research_fallback=self.fallback if fallback else None,
            clock=lambda: now,
            today=lambda: today,
            rng=random.Random(7),
            on_job=on_job,
        )


@pytest.fixture
def world(tmp_path: Path) -> World:
    return World(tmp_path)


def drain(queue: BackfillQueue) -> float | None:
    for _ in range(200):
        delay = queue.step()
        if delay != 0:
            return delay
    raise AssertionError("the queue never ran dry")


def test_nothing_of_the_research_universe_loads_before_load(world: World) -> None:
    queue = world.queue()
    assert drain(queue) is None
    assert world.done == [Job("daily", "US1")]
    assert not queue.research_loading


def test_after_load_each_member_once_current_first_and_the_missing_stored(world: World) -> None:
    queue = world.queue()
    queue.load_research()
    assert drain(queue) is None  # no error: a missing member is no failure, so no wait
    assert world.done == [Job("daily", "US1"), *(Job("research", s) for s in
                          ("NEW", "GONE", "NONE", "OLD", "REUSED"))]  # fmt: skip
    assert queue.research_loading
    assert ("NEW", SINCE) in world.yahoo.calls  # from Settings > Quant's first day, not 1970
    new = world.service.coverage(world.research.member("NEW").info, Interval.D1)  # type: ignore[union-attr]
    assert new is not None
    assert new.start_ts == date_to_ts(SINCE)
    assert new.source == "yahoo"
    gone = world.service.coverage(world.research.member("GONE").info, Interval.D1)  # type: ignore[union-attr]
    assert gone is not None
    assert gone.source == "alpaca"
    assert world.alpaca_calls == ["GONE", "NONE"]  # only those Yahoo has nothing of
    missing = queue.research_missing()
    assert set(missing) == {"NONE", "REUSED"}
    assert "no provider has its bars" in missing["NONE"]
    assert "of its sessions in the index" in missing["REUSED"]
    assert [r.info.symbol for r in queue.status().rows] == ["US1"]  # the table: trading only


def test_a_restart_does_not_ask_the_missing_again_until_the_file_changes(world: World) -> None:
    first = world.queue()
    first.load_research()
    drain(first)
    world.yahoo.calls.clear()
    world.alpaca_calls.clear()
    again = world.queue()  # the app after a restart: Load is kept
    drain(again)
    assert "NONE" not in [s for s, _ in world.yahoo.calls]
    assert world.alpaca_calls == []
    world.as_of = "2026-01-16"  # a refreshed membership file: every member is tried again
    world.write()
    renewed = world.queue()
    assert renewed.research_missing() == {}
    drain(renewed)
    assert "NONE" in [s for s, _ in world.yahoo.calls]


def test_a_failed_provider_is_an_error_to_retry_not_a_missing_member(world: World) -> None:
    queue = world.queue()
    queue.load_research()
    world.yahoo.fail = ProviderError("Yahoo is down")
    delay = drain(queue)
    assert delay is not None
    assert delay > 0
    assert queue.research_missing() == {}


def test_research_daily_tells_no_data_from_a_failure(world: World) -> None:
    world.queue()
    none = world.research.member("NONE")
    assert none is not None
    with pytest.raises(NoDataError):
        world.service.research_daily(none.info, SINCE)
    world.yahoo.fail = ProviderError("down")
    with pytest.raises(DataUnavailableError) as raised:
        world.service.research_daily(none.info, SINCE, world.fallback)
    assert not isinstance(raised.value, NoDataError)


def symbols(calls: list[tuple[str, date]]) -> list[str]:
    return [s for s, _ in calls]


def test_a_day_later_alpaca_series_are_refreshed_by_alpaca_only(world: World) -> None:
    queue = world.queue()
    queue.load_research()
    drain(queue)
    world.yahoo.calls.clear()
    world.alpaca_calls.clear()
    drain(world.queue())  # a restart the same day: nothing is downloaded again
    assert (world.yahoo.calls, world.alpaca_calls) == ([], [])
    drain(world.queue(today=TODAY + timedelta(days=1)))
    assert "GONE" not in symbols(world.yahoo.calls)  # never a reused ticker's bars spliced in
    assert world.alpaca_calls == ["GONE"]
    gone = world.service.coverage(world.research.member("GONE").info, Interval.D1)  # type: ignore[union-attr]
    assert gone is not None
    assert gone.source == "alpaca"
    world.fallback = lambda info, start, end: BarFrame.empty()
    later = world.queue(today=TODAY + timedelta(days=2))
    drain(later)
    assert "GONE" not in later.research_missing()  # an empty re-read keeps the bars it had


def test_without_alpaca_its_series_are_served_as_they_were_kept(world: World) -> None:
    """A plan reads a past member too (ADR 0287), from an earlier year than it was kept from."""
    queue = world.queue()
    queue.load_research()
    drain(queue)
    world.yahoo.calls.clear()
    gone = world.research.member("GONE")
    assert gone is not None
    kept = world.service.research_daily(gone.info, SINCE - timedelta(days=400))
    assert (kept.source, kept.stale) == ("alpaca", True)
    assert len(kept.frame) > 0
    assert world.yahoo.calls == []


def test_an_earlier_first_year_downloads_the_members_again_and_asks_the_missing(
    world: World,
) -> None:
    queue = world.queue()
    queue.load_research()
    drain(queue)
    world.yahoo.calls.clear()
    earlier = SINCE - timedelta(days=30)
    again = world.queue(since=earlier)  # Settings > Quant moved back, then a restart
    assert again.research_missing() == {}
    drain(again)
    assert ("NEW", earlier) in world.yahoo.calls  # in full from the new first day
    assert "NONE" in symbols(world.yahoo.calls)
    new = world.service.coverage(world.research.member("NEW").info, Interval.D1)  # type: ignore[union-attr]
    assert new is not None
    assert new.start_ts == date_to_ts(earlier)


def test_the_missing_without_alpaca_are_asked_again_once_its_keys_are_set(world: World) -> None:
    queue = world.queue(fallback=False)
    queue.load_research()
    drain(queue)
    assert {"GONE", "NONE"} <= set(queue.research_missing())
    assert world.alpaca_calls == []
    keyed = world.queue()
    assert keyed.research_missing() == {}
    drain(keyed)
    assert "GONE" not in keyed.research_missing()
    assert "GONE" in world.alpaca_calls


def test_a_member_that_left_before_the_first_year_is_not_asked(world: World) -> None:
    queue = world.queue(since=date(2026, 1, 1))  # OLD, GONE, NONE and REUSED left in 2025
    queue.load_research()
    drain(queue)
    assert symbols(world.yahoo.calls) == ["US1", "NEW"]
    assert world.alpaca_calls == []


def test_a_failing_member_is_counted_apart_from_those_waiting(world: World) -> None:
    queue = world.queue()
    queue.load_research()
    assert queue.step() == 0  # US1's daily bars
    world.yahoo.fail = ProviderError("Yahoo is down")
    waited = queue.step()  # NEW, the first research member, fails: the queue waits
    assert waited is not None
    assert waited > 0
    assert queue.research_failing() == {"NEW"}


def test_the_members_are_read_again_after_the_next_close(world: World) -> None:
    """QB-D8: with the app open across a close, the index's members join the queue again
    (once), so a run after the close sees their new day beside SPY's; past members' bars before
    they left do not change, so they are not read again."""
    queue = world.queue()
    queue.load_research()
    drain(queue)
    first = [j for j in world.done if j.kind == "research"]
    world.done.clear()
    drain(queue)
    assert world.done == []  # the same close: nothing again
    # Friday 23:00 UTC to Tuesday 23:00 (Monday is a holiday): one more close.
    queue._clock = lambda: NOW + 4 * 86_400  # pyright: ignore[reportPrivateUsage]
    drain(queue)
    again = [j for j in world.done if j.kind == "research"]
    assert {j.symbol for j in first} >= {"NEW", "OLD", "GONE"}
    assert {j.symbol for j in again} == {"NEW"}  # OLD and GONE left the index


def test_a_series_fetched_before_the_close_is_read_again_after_it(world: World) -> None:
    """QB-D8 (QB10's review): fetched earlier today, a member's bars are not fresh for a close
    that came after: the tail is asked again."""
    world.queue()
    new = world.research.member("NEW")
    assert new is not None
    world.service.research_daily(new.info, SINCE)
    calls = len(world.yahoo.calls)
    world.service.research_daily(new.info, SINCE)
    assert len(world.yahoo.calls) == calls  # fetched today: read from the cache
    world.service.research_daily(new.info, SINCE, after=int(NOW) + 3_600)
    assert len(world.yahoo.calls) > calls
