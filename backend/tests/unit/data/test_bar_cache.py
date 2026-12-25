from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from app.data.cache import bar_cache
from app.data.cache.bar_cache import BarCache
from app.models.bars import BarFrame, date_to_ts
from tests.unit.data.factories import bars

DAYS = [date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7)]


def test_store_and_read_roundtrip(tmp_path: Path) -> None:
    cache = BarCache(tmp_path / "bars.db")
    frame = bars(DAYS, [1.0, 2.0, 3.0], adj=[0.9, 1.9, 3.0])
    cache.store(
        "AAA",
        "1D",
        frame,
        covered_start_ts=date_to_ts(date(2026, 1, 1)),
        covered_end_ts=date_to_ts(DAYS[-1]),
        fetched_at=123.0,
        source="fixtures",
    )
    assert cache.read("AAA", "1D").equals(frame)
    coverage = cache.coverage("AAA", "1D")
    assert coverage is not None
    assert (coverage.start_ts, coverage.end_ts) == (
        date_to_ts(date(2026, 1, 1)),
        date_to_ts(DAYS[-1]),
    )
    assert (coverage.fetched_at, coverage.source) == (123.0, "fixtures")


def test_unknown_symbol_is_empty(tmp_path: Path) -> None:
    cache = BarCache(tmp_path / "bars.db")
    assert len(cache.read("NOPE", "1D")) == 0
    assert cache.coverage("NOPE", "1D") is None


def test_upsert_overwrites_and_coverage_grows(tmp_path: Path) -> None:
    cache = BarCache(tmp_path / "bars.db")
    first, refreshed = bars(DAYS[:2], [1.0, 2.0]), bars(DAYS[1:], [2.5, 3.0])
    cache.store(
        "AAA",
        "1D",
        first,
        covered_start_ts=date_to_ts(DAYS[0]),
        covered_end_ts=date_to_ts(DAYS[1]),
        fetched_at=1.0,
        source="a",
    )
    cache.store(
        "AAA",
        "1D",
        refreshed,
        covered_start_ts=date_to_ts(DAYS[1]),
        covered_end_ts=date_to_ts(DAYS[2]),
        fetched_at=2.0,
        source="b",
    )
    assert cache.read("AAA", "1D").close.tolist() == [1.0, 2.5, 3.0]
    coverage = cache.coverage("AAA", "1D")
    assert coverage is not None
    assert (coverage.start_ts, coverage.end_ts) == (date_to_ts(DAYS[0]), date_to_ts(DAYS[2]))


def test_replace_all_drops_old_history(tmp_path: Path) -> None:
    cache = BarCache(tmp_path / "bars.db")
    cache.store(
        "AAA",
        "1D",
        bars(DAYS, [1.0, 2.0, 3.0]),
        covered_start_ts=0,
        covered_end_ts=date_to_ts(DAYS[2]),
        fetched_at=1.0,
        source="a",
    )
    cache.store(
        "AAA",
        "1D",
        bars(DAYS[2:], [9.0]),
        covered_start_ts=date_to_ts(DAYS[2]),
        covered_end_ts=date_to_ts(DAYS[2]),
        fetched_at=2.0,
        source="a",
        replace_all=True,
    )
    assert cache.read("AAA", "1D").close.tolist() == [9.0]
    coverage = cache.coverage("AAA", "1D")
    assert coverage is not None
    assert coverage.start_ts == date_to_ts(DAYS[2])


def test_symbols_are_isolated(tmp_path: Path) -> None:
    cache = BarCache(tmp_path / "bars.db")
    cache.store(
        "AAA",
        "1D",
        bars(DAYS, [1.0, 2.0, 3.0]),
        covered_start_ts=0,
        covered_end_ts=1,
        fetched_at=1.0,
        source="a",
    )
    assert len(cache.read("BBB", "1D")) == 0


def test_the_newest_bars_alone_can_be_read_and_the_depths_of_every_series(tmp_path: Path) -> None:
    cache = BarCache(tmp_path / "bars.db")
    frame = bars(DAYS, [1.0, 2.0, 3.0])
    cache.store(
        "AAA",
        "1D",
        frame,
        covered_start_ts=date_to_ts(date(2025, 12, 1)),
        covered_end_ts=date_to_ts(DAYS[-1]),
        fetched_at=5.0,
        source="yahoo",
    )
    # The sector views read a symbol's last bars, counted from its own end (E2).
    assert cache.read("AAA", "1D", tail=2).equals(frame.take(slice(1, None)))
    assert cache.read("AAA", "1D", tail=9).equals(frame)
    assert len(cache.read("NOPE", "1D", tail=2)) == 0
    # Asked from December, its first bar is in January: the backfill table shows both (E1).
    coverage, first = cache.depths()[("AAA", "1D")]
    assert (coverage.start_ts, coverage.source) == (date_to_ts(date(2025, 12, 1)), "yahoo")
    assert first == date_to_ts(DAYS[0])


def test_a_store_survives_another_writer_after_each_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # WAL: a read before a transaction's first write pins a snapshot; once another connection
    # commits, the write fails at once ("database is locked"), whatever the busy timeout. The
    # backfill queue's two threads and the news poll write the same file.
    path = tmp_path / "bars.db"
    cache = BarCache(path)
    connect = sqlite3.connect

    def poke() -> None:
        with closing(connect(path, timeout=0.5)) as other, other:
            other.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('poke', '1')")

    class Raced(sqlite3.Connection):
        def execute(self, sql: str, *args: Any) -> sqlite3.Cursor:
            cursor = super().execute(sql, *args)
            if sql.lstrip().upper().startswith("SELECT"):
                poke()
            return cursor

    def raced(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        return connect(*args, factory=Raced, **kwargs)

    monkeypatch.setattr(bar_cache.sqlite3, "connect", raced)
    for end in (60, 120):  # an empty frame: nothing written before the coverage
        cache.store(
            "AAA",
            "1m",
            BarFrame.empty(),
            covered_start_ts=0,
            covered_end_ts=end,
            fetched_at=1.0,
            source="alpaca",
        )
    coverage = cache.coverage("AAA", "1m")
    assert coverage is not None
    assert (coverage.start_ts, coverage.end_ts) == (0, 120)


def test_clear_keeps_only_what_cannot_be_downloaded_again_and_undo_restores(
    tmp_path: Path,
) -> None:
    """DEF5: Yahoo's 1h bars older than Yahoo serves stay; the rest goes aside for an undo."""
    cache = BarCache(tmp_path / "bars.db")
    old, recent = date_to_ts(DAYS[0]), date_to_ts(DAYS[-1])

    def put(symbol: str, interval: str, source: str) -> None:
        frame = bars(DAYS, [1.0, 2.0, 3.0])
        cache.store(symbol, interval, frame, covered_start_ts=old, covered_end_ts=recent,
                    fetched_at=1.0, source=source)  # fmt: skip

    put("AAA", "1D", "yahoo")
    put("AAA", "1h", "yahoo")  # older than the window below: Yahoo no longer has it
    put("BBB", "1h", "alpaca")  # Alpaca keeps 1h since 2016
    put("CCC", "5m", "yahoo")  # inside its window
    keep = {"1h": recent, "5m": old}
    assert cache.clear(keep) == 9
    assert cache.can_undo()
    assert [s for s in ("AAA", "BBB", "CCC") if cache.coverage(s, "1h") or cache.coverage(s, "1D")
            or cache.coverage(s, "5m")] == ["AAA"]  # fmt: skip
    assert cache.coverage("AAA", "1D") is None
    assert len(cache.read("AAA", "1h")) == 3
    put("AAA", "1D", "yahoo")  # fetched again meanwhile
    assert cache.undo_clear() == 6  # the other two series; AAA 1D's own three were back
    assert not cache.can_undo()
    assert len(cache.read("CCC", "5m")) == 3
    assert cache.coverage("BBB", "1h") is not None
    assert cache.undo_clear() == 0


def test_clear_keeps_the_daily_bars_of_a_symbol_that_stopped_trading(tmp_path: Path) -> None:
    """ADR 0271: no provider has them any more, and a paper account may still read them. One whose
    downloads fail since its last bar, or that Alpaca serves, is downloaded again."""
    cache = BarCache(tmp_path / "bars.db")
    end = date_to_ts(DAYS[-1])
    later = end + 11 * 86_400

    def put(symbol: str, source: str, shift: int, fetched_at: int) -> None:
        close = [1.0, 2.0, 3.0]
        times = bars(DAYS, close).time + shift
        frame = BarFrame.from_columns(times, close, close, close, close)
        cache.store(symbol, "1D", frame, covered_start_ts=0, covered_end_ts=later,
                    fetched_at=fetched_at, source=source)  # fmt: skip

    put("LIVE", "yahoo", 11 * 86_400, later)
    put("GONE", "yahoo", 0, later)
    put("FAILS", "yahoo", 0, end)
    put("PAST", "alpaca", 0, later)
    assert cache.clear({}) == 9
    assert [s for s in ("LIVE", "GONE", "FAILS", "PAST") if len(cache.read(s, "1D"))] == ["GONE"]
    assert cache.coverage("GONE", "1D") is not None


def test_a_clear_that_fails_halfway_leaves_every_bar_where_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEF5: the renames and creates are one transaction with the copies: nothing half done."""
    cache = BarCache(tmp_path / "bars.db")
    frame = bars(DAYS, [1.0, 2.0, 3.0])
    cache.store("AAA", "1D", frame, covered_start_ts=date_to_ts(DAYS[0]),
                covered_end_ts=date_to_ts(DAYS[-1]), fetched_at=1.0, source="yahoo")  # fmt: skip
    monkeypatch.setattr(bar_cache, "_CLEAR", (*bar_cache._CLEAR, "SELECT * FROM no_such_table"))  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(sqlite3.OperationalError):
        cache.clear({})
    assert len(cache.read("AAA", "1D")) == 3
    assert cache.coverage("AAA", "1D") is not None
    assert not cache.can_undo()
