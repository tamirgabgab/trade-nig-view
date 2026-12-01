"""SQLite cache of the official auctions (E7, ADR 0074), in the bar cache's file.

Tables::

    auctions(symbol, day, open_price, open_size, close_price, close_size, factor)
        primary key (symbol, day): a session's official open and close (``app.data.auctions``),
        split-adjusted by ``factor``, the split factor of its day when it was stored (NULL: none)
    auction_spans(symbol, first, last)   primary key (symbol)
        the days asked of the provider, one unbroken span (a day in it without a row had none)

Past auctions do not change, so nothing expires; like the bar cache, the file is disposable.
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from app.data.auctions import DayAuction

_SCHEMA = """
CREATE TABLE IF NOT EXISTS auctions (
    symbol TEXT NOT NULL, day INTEGER NOT NULL,
    open_price REAL, open_size REAL, close_price REAL, close_size REAL, factor REAL NOT NULL,
    PRIMARY KEY (symbol, day)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS auction_spans (
    symbol TEXT PRIMARY KEY, first INTEGER NOT NULL, last INTEGER NOT NULL
) WITHOUT ROWID;
"""


def _num(v: float | None) -> float:
    return math.nan if v is None else float(v)  # SQLite keeps a NaN as NULL


class AuctionCache:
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

    def spans(self) -> dict[str, tuple[int, int]]:
        """symbol -> (first, last) day asked of the provider."""
        with self._connect() as conn:
            rows = conn.execute("SELECT symbol, first, last FROM auction_spans").fetchall()
        return {s: (int(a), int(b)) for s, a, b in rows}

    def oldest(self) -> dict[str, int]:
        """symbol -> its oldest stored day (later than the span's first for a newer listing)."""
        with self._connect() as conn:
            rows = conn.execute("SELECT symbol, MIN(day) FROM auctions GROUP BY symbol").fetchall()
        return {s: int(d) for s, d in rows}

    def store(
        self, symbol: str, first: int, last: int, days: list[DayAuction], factors: list[float]
    ) -> None:
        """The days ``first..last`` (inclusive) as asked, ``days`` already split-adjusted by
        their ``factors``; the span grows to take them in (they adjoin it)."""
        rows = [
            (symbol, a.day, a.open_price, a.open_size, a.close_price, a.close_size, f)
            for a, f in zip(days, factors, strict=True)
        ]
        with self._connect() as conn:
            conn.executemany("INSERT OR REPLACE INTO auctions VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
            conn.execute(
                "INSERT INTO auction_spans VALUES (?, ?, ?) ON CONFLICT(symbol) DO UPDATE SET"
                " first = MIN(first, excluded.first), last = MAX(last, excluded.last)",
                (symbol, first, last),
            )

    def read(self, symbol: str, first: int, last: int) -> list[DayAuction]:
        """The stored days of ``first..last`` (inclusive), in day order."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT day, open_price, open_size, close_price, close_size FROM auctions"
                " WHERE symbol = ? AND day BETWEEN ? AND ? ORDER BY day",
                (symbol, first, last),
            ).fetchall()
        return [DayAuction(int(d), _num(a), _num(b), _num(c), _num(e)) for d, a, b, c, e in rows]

    def factors(self, symbol: str) -> dict[int, float]:
        """day -> the split factor its stored row was adjusted by."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT day, factor FROM auctions WHERE symbol = ?", (symbol,)
            ).fetchall()
        return {int(d): float(f) for d, f in rows}

    def rescale(self, symbol: str, day: int, ratio: float, factor: float) -> None:
        """A split after ``day`` was stored: its prices divided by ``ratio``, its sizes
        multiplied, and ``factor`` its new split factor."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE auctions SET open_price = open_price / ?, close_price = close_price / ?,"
                " open_size = open_size * ?, close_size = close_size * ?, factor = ?"
                " WHERE symbol = ? AND day = ?",
                (ratio, ratio, ratio, ratio, factor, symbol, day),
            )
