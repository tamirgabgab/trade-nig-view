"""SQLite cache of the news headlines (E9, ADR 0080), in the bar cache's file.

Tables::

    news(id, time, headline, source, url)   primary key (id): one headline (``app.data.news``)
    news_symbols(symbol, time, id)          primary key (symbol, time, id): the symbols asked that
                                            it names
    news_spans(symbol, first, last)         primary key (symbol)
        the seconds asked of the provider for the symbol, one unbroken span: a time in it with
        no headline had none

A headline already stored is replaced by a newer download of it. The file is disposable, like the
bar cache.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from app.data.news import Headline
from app.models.bars import IntArray

_SCHEMA = """
CREATE TABLE IF NOT EXISTS news (
    id INTEGER PRIMARY KEY, time INTEGER NOT NULL,
    headline TEXT NOT NULL, source TEXT NOT NULL, url TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS news_symbols (
    symbol TEXT NOT NULL, time INTEGER NOT NULL, id INTEGER NOT NULL,
    PRIMARY KEY (symbol, time, id)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS news_spans (
    symbol TEXT PRIMARY KEY, first INTEGER NOT NULL, last INTEGER NOT NULL
) WITHOUT ROWID;
"""


class NewsCache:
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
        """symbol -> (first, last) second asked of the provider."""
        with self._connect() as conn:
            rows = conn.execute("SELECT symbol, first, last FROM news_spans").fetchall()
        return {s: (int(a), int(b)) for s, a, b in rows}

    def store(
        self, symbols: Iterable[str], first: int, last: int, headlines: list[Headline]
    ) -> None:
        """``headlines`` as asked for ``symbols`` over ``first..last`` (inclusive): each
        symbol's span grows to take that in (it adjoins or overlaps the span). A headline is
        linked only to the asked symbols it names: another's span does not hold it."""
        asked = set(symbols)
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO news VALUES (?, ?, ?, ?, ?)",
                [(h.id, h.time, h.headline, h.source, h.url) for h in headlines],
            )
            conn.executemany(
                "INSERT OR IGNORE INTO news_symbols VALUES (?, ?, ?)",
                [(s, h.time, h.id) for h in headlines for s in h.symbols if s in asked],
            )
            conn.executemany(
                "INSERT INTO news_spans VALUES (?, ?, ?) ON CONFLICT(symbol) DO UPDATE SET"
                " first = MIN(first, excluded.first), last = MAX(last, excluded.last)",
                [(s, first, last) for s in asked],
            )

    def oldest(self) -> dict[str, int]:
        """symbol -> the time of its oldest stored headline."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol, MIN(time) FROM news_symbols GROUP BY symbol"
            ).fetchall()
        return {s: int(t) for s, t in rows}

    def times(self, symbol: str, first: int, last: int) -> IntArray:
        """The times of ``symbol``'s headlines in ``first..last`` (inclusive), sorted."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT time FROM news_symbols WHERE symbol = ? AND time BETWEEN ? AND ?"
                " ORDER BY time",
                (symbol, first, last),
            ).fetchall()
        return np.array([int(t) for (t,) in rows], dtype=np.int64)

    def read(self, symbol: str, first: int, last: int) -> list[Headline]:
        """``symbol``'s headlines in ``first..last`` (inclusive), oldest first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT n.id, n.time, n.headline, n.source, n.url FROM news_symbols s"
                " JOIN news n ON n.id = s.id WHERE s.symbol = ? AND s.time BETWEEN ? AND ?"
                " ORDER BY s.time, s.id",
                (symbol, first, last),
            ).fetchall()
        return [Headline(int(i), int(t), h, src, u, (symbol,)) for i, t, h, src, u in rows]
