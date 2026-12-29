from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import numpy as np
import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from app.data.cache import bar_cache
from app.data.cache.bar_cache import BarCache
from app.models.bars import BarFrame, date_to_ts
from tests.unit.data.factories import bars

SPAN: Any = {"covered_start_ts": 0, "covered_end_ts": 1, "fetched_at": 1.0}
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


@given(
    st.lists(
        st.tuples(*[st.floats(allow_nan=False)] * 6), min_size=1, max_size=20
    )  # subnormals, both zeros and the infinities too
)
@example([(1.617774080624025e-229,) * 6])  # as SQLite's decimals gave it back on Windows: a bit off
@example([(23.49, 0.001, 98765.4321, 1 / 3 + 1, 412.07 / 7, 1.23456789e15)])
def test_a_read_gives_every_double_back(rows: list[tuple[float, ...]]) -> None:
    """The series travels as integers (DH2): not one bit of a number may change."""
    columns = np.array(rows, dtype=np.float64).T
    frame = BarFrame(np.arange(len(rows), dtype=np.int64) * 86_400 - 10**9, *columns)
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        cache = BarCache(Path(folder) / "bars.db")
        cache.store("AAA", "1D", frame, **SPAN, source="x")
        got, newest = cache.read("AAA", "1D"), cache.read("AAA", "1D", tail=3)
    for name in ("time", "open", "high", "low", "close", "adj_close", "volume"):
        want = getattr(frame, name)
        assert getattr(got, name).tolist() == want.tolist()
        assert getattr(newest, name).tolist() == want[-3:].tolist()


def test_only_numbers_that_integers_cannot_hold_are_read_row_by_row(tmp_path: Path) -> None:
    cache = BarCache(tmp_path / "bars.db")

    def exact(*prices: float) -> bool:
        a = np.array(prices)
        frame = BarFrame(np.arange(len(a), dtype=np.int64) * 86_400, a, a, a, a, a, a * 1e6)
        cache.store("AAA", "1D", frame, **SPAN, source="x", replace_all=True)
        asked = {"symbol": "AAA", "interval": "1D", "scale": 2.0**62}
        sql = bar_cache._SERIES.format(rows=bar_cache._ROWS)  # pyright: ignore[reportPrivateUsage]
        with closing(sqlite3.connect(tmp_path / "bars.db")) as conn:
            return bool(conn.execute(sql, asked).fetchone()[1])

    assert exact(0.0, 0.0101, 23.49 * 0.98765, 98_765.4321, 1 / 3)
    assert not exact(23.49, 1.1e-9)


def test_a_read_beside_a_computation_does_not_wait_for_it_at_every_row(tmp_path: Path) -> None:
    """``sqlite3`` hands the GIL over at each row: 6,600 of them took half a minute beside a busy
    thread, which holds it 5 ms at a time (DH2)."""
    cache, n = BarCache(tmp_path / "bars.db"), 6600
    a = np.linspace(1.0, 2.0, n)
    frame = BarFrame(np.arange(n, dtype=np.int64) * 86_400, a, a, a, a, a, a)
    cache.store("AAA", "1D", frame, **SPAN, source="x")
    done = threading.Event()

    def busy() -> None:
        while not done.is_set():
            pass

    thread = threading.Thread(target=busy)
    thread.start()
    try:
        began = time.perf_counter()
        assert len(cache.read("AAA", "1D")) == n
        took = time.perf_counter() - began
    finally:
        done.set()
        thread.join()
    assert took < 5.0  # 0.05 s here; 27 s a row at a time
