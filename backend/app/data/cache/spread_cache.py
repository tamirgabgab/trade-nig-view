"""SQLite cache of the spread (A2b, ADR 0054), in the bar cache's file.

Tables::

    spread(symbol, ts, quoted, rel, held)       primary key (symbol, ts)
        app.data.quotes' sums of one second: Q (dollar-seconds), R and D (seconds)
    spread_chunks(symbol, start)                primary key (symbol, start)
        the five-minute chunks stored whole (a chunk that reached the 15-minute cut is not)
    spread_marks(symbol, at, ...)               primary key (symbol, at)
        the time-of-day table's samples (app.data.spread_profile), at the day's own prices

Quote history never changes, so nothing expires; like the bar cache, the file is disposable.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

import numpy as np

from app.data.quotes import SpreadSums

_SCHEMA = """
CREATE TABLE IF NOT EXISTS spread (
    symbol TEXT NOT NULL, ts INTEGER NOT NULL,
    quoted REAL NOT NULL, rel REAL NOT NULL, held REAL NOT NULL,
    PRIMARY KEY (symbol, ts)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS spread_chunks (
    symbol TEXT NOT NULL, start INTEGER NOT NULL, PRIMARY KEY (symbol, start)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS spread_marks (
    symbol TEXT NOT NULL, at INTEGER NOT NULL, day INTEGER NOT NULL, slot INTEGER NOT NULL,
    span INTEGER NOT NULL, quoted REAL, quoted_bps REAL, paid REAL, paid_bps REAL,
    trades INTEGER NOT NULL,
    PRIMARY KEY (symbol, at)
) WITHOUT ROWID;
"""


class SpreadMark(NamedTuple):
    """One sample of the time-of-day table: cents at the day's own prices; None without a quote
    (quoted) or without a price-setting trade (paid)."""

    at: int
    day: int
    slot: int
    span: int
    quoted: float | None
    quoted_bps: float | None
    paid: float | None
    paid_bps: float | None
    trades: int


class SpreadCache:
    """Thread-safe by construction: one short-lived connection per operation (WAL mode)."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection]:
        conn = sqlite3.connect(self._path, timeout=30.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            with conn:  # commits on success, rolls back on error
                yield conn
        finally:
            conn.close()

    def done(self, symbol: str, chunks: Sequence[int]) -> set[int]:
        """The chunks of ``chunks`` (their starts) stored whole."""
        if not chunks:
            return set()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT start FROM spread_chunks WHERE symbol = ? AND start BETWEEN ? AND ?",
                (symbol, min(chunks), max(chunks)),
            ).fetchall()
        return {int(r[0]) for r in rows} & set(chunks)

    def store(self, symbol: str, sums: SpreadSums, chunk: int | None) -> None:
        """Upsert the seconds of ``sums``; ``chunk`` (its start) is then stored whole."""
        rows = [
            (symbol, int(t), float(q), float(r), float(d))
            for t, q, r, d in zip(sums.second, sums.quoted, sums.rel, sums.held, strict=True)
        ]
        with self._connect() as conn:
            conn.executemany("INSERT OR REPLACE INTO spread VALUES (?, ?, ?, ?, ?)", rows)
            if chunk is not None:
                conn.execute("INSERT OR REPLACE INTO spread_chunks VALUES (?, ?)", (symbol, chunk))

    def read(self, symbol: str, start: int, end: int) -> SpreadSums:
        """The stored seconds of ``start..end`` (inclusive), in time order."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT ts, quoted, rel, held FROM spread"
                " WHERE symbol = ? AND ts BETWEEN ? AND ? ORDER BY ts",
                (symbol, start, end),
            ).fetchall()
        if not rows:
            return SpreadSums.empty()
        data = np.array(rows, dtype=np.float64)
        return SpreadSums(data[:, 0].astype(np.int64), data[:, 1], data[:, 2], data[:, 3])

    def store_marks(self, symbol: str, marks: Sequence[SpreadMark]) -> None:
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO spread_marks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(symbol, *m) for m in marks],
            )

    def marks(self, symbol: str) -> list[SpreadMark]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT at, day, slot, span, quoted, quoted_bps, paid, paid_bps, trades"
                " FROM spread_marks WHERE symbol = ? ORDER BY at",
                (symbol,),
            ).fetchall()
        return [SpreadMark(*r) for r in rows]
