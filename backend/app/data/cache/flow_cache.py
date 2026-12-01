"""SQLite cache of the order flow (E10, ADR 0072), in the bar cache's file.

Tables::

    flow(symbol, ts, buy, sell, other)          primary key (symbol, ts)
        app.data.order_flow's sums of one minute (its start): B, S and U, split-adjusted
    flow_chunks(symbol, start, price, sign, factor)   primary key (symbol, start)
        the five-minute chunks stored whole, each with the tick test's state at its end and the
        split factor of its day the sums were multiplied by (a later split rescales them)

Only sums are stored, never a trade or a quote. Trade history does not change, so nothing
expires; like the bar cache, the file is disposable.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from app.data.order_flow import Carry, FlowSums
from app.models.bars import SECONDS_PER_DAY, IntArray

_SCHEMA = """
CREATE TABLE IF NOT EXISTS flow (
    symbol TEXT NOT NULL, ts INTEGER NOT NULL,
    buy REAL NOT NULL, sell REAL NOT NULL, other REAL NOT NULL,
    PRIMARY KEY (symbol, ts)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS flow_chunks (
    symbol TEXT NOT NULL, start INTEGER NOT NULL, price REAL, sign INTEGER NOT NULL,
    factor REAL NOT NULL,
    PRIMARY KEY (symbol, start)
) WITHOUT ROWID;
"""


class FlowCache:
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

    def done(self, symbol: str, start: int, end: int) -> IntArray:
        """The starts, ascending, of the chunks of ``start..end`` (inclusive) stored whole."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT start FROM flow_chunks WHERE symbol = ? AND start BETWEEN ? AND ?"
                " ORDER BY start",
                (symbol, start, end),
            ).fetchall()
        return np.array([r[0] for r in rows], dtype=np.int64)

    def done_by_symbol(self, start: int, end: int) -> dict[str, IntArray]:
        """``done`` of every symbol with a chunk in ``start..end``, in one read."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol, start FROM flow_chunks WHERE start BETWEEN ? AND ?"
                " ORDER BY symbol, start",
                (start, end),
            ).fetchall()
        out: dict[str, list[int]] = {}
        for symbol, chunk in rows:
            out.setdefault(symbol, []).append(chunk)
        return {symbol: np.array(chunks, dtype=np.int64) for symbol, chunks in out.items()}

    def carry(self, symbol: str, chunk: int) -> Carry | None:
        """The tick test's state at the end of the chunk starting at ``chunk``; None when that
        chunk is not stored."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT price, sign FROM flow_chunks WHERE symbol = ? AND start = ?",
                (symbol, chunk),
            ).fetchone()
        return None if row is None else Carry(row[0], row[1])

    def store(self, symbol: str, sums: FlowSums, chunk: int, carry: Carry, factor: float) -> None:
        """The minutes of the chunk starting at ``chunk`` (``sums`` already times ``factor``, the
        split factor of its day), which is then stored whole."""
        rows = [
            (symbol, int(t), float(b), float(s), float(u))
            for t, b, s, u in zip(sums.minute, sums.buy, sums.sell, sums.other, strict=True)
        ]
        with self._connect() as conn:
            conn.executemany("INSERT OR REPLACE INTO flow VALUES (?, ?, ?, ?, ?)", rows)
            conn.execute(
                "INSERT OR REPLACE INTO flow_chunks VALUES (?, ?, ?, ?, ?)",
                (symbol, chunk, carry.price, carry.sign, factor),
            )

    def factors(self, symbol: str) -> dict[int, float]:
        """UTC day number -> the split factor its stored chunks were multiplied by."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT start / ?, MIN(factor) FROM flow_chunks WHERE symbol = ? GROUP BY 1",
                (SECONDS_PER_DAY, symbol),
            ).fetchall()
        return {int(day): float(factor) for day, factor in rows}

    def rescale(self, symbol: str, day: int, ratio: float, factor: float) -> None:
        """The stored sums of ``day`` times ``ratio``, now at the split factor ``factor``."""
        first, last = day * SECONDS_PER_DAY, (day + 1) * SECONDS_PER_DAY - 1
        with self._connect() as conn:
            conn.execute(
                "UPDATE flow SET buy = buy * ?, sell = sell * ?, other = other * ?"
                " WHERE symbol = ? AND ts BETWEEN ? AND ?",
                (ratio, ratio, ratio, symbol, first, last),
            )
            conn.execute(
                "UPDATE flow_chunks SET factor = ? WHERE symbol = ? AND start BETWEEN ? AND ?",
                (factor, symbol, first, last),
            )

    def read(self, symbol: str, start: int, end: int) -> FlowSums:
        """The stored minutes of ``start..end`` (inclusive), in time order."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT ts, buy, sell, other FROM flow"
                " WHERE symbol = ? AND ts BETWEEN ? AND ? ORDER BY ts",
                (symbol, start, end),
            ).fetchall()
        if not rows:
            return FlowSums.empty()
        data = np.array(rows, dtype=np.float64)
        return FlowSums(data[:, 0].astype(np.int64), data[:, 1], data[:, 2], data[:, 3])
