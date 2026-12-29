"""SQLite bar cache (ADR 0005).

Tables::

    bars(symbol, interval, ts, open, high, low, close, adj_close, volume, source)
        primary key (symbol, interval, ts)
    coverage(symbol, interval, start_ts, end_ts, fetched_at, source)
        primary key (symbol, interval)

``coverage`` records the inclusive date range that has been requested from a provider, even if
the provider returned no bars for part of it (weekends, before an IPO), so we never re-request it.
The cache is disposable: deleting the file is always safe.

Settings > Storage's *Clear the bars cache* (DEF5, ADR 0129) renames the tables to
``cleared_bars`` and ``cleared_coverage`` and brings back only what cannot be downloaded again, so
it can be undone until the next clear or the app's next start (``drop_cleared``). A series of
Yahoo's intraday bars older than Yahoo still serves (``keep``) stays, and so do the daily bars of a
symbol that stopped trading (``ENDED``), which a paper account may still read (ADR 0271): nothing
could bring them back.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.models.bars import ENDED, BarFrame

SCHEMA_VERSION = 1

_BARS = """CREATE TABLE IF NOT EXISTS bars (
    symbol TEXT NOT NULL, interval TEXT NOT NULL, ts INTEGER NOT NULL,
    open REAL NOT NULL, high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL,
    adj_close REAL NOT NULL, volume REAL NOT NULL, source TEXT NOT NULL,
    PRIMARY KEY (symbol, interval, ts)
) WITHOUT ROWID"""
_COVERAGE = """CREATE TABLE IF NOT EXISTS coverage (
    symbol TEXT NOT NULL, interval TEXT NOT NULL,
    start_ts INTEGER NOT NULL, end_ts INTEGER NOT NULL,
    fetched_at REAL NOT NULL, source TEXT NOT NULL,
    PRIMARY KEY (symbol, interval)
)"""
_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
{_BARS};
{_COVERAGE};
"""


#: The side tables of the last clear (the app drops them at its start: ``drop_cleared``).
_DROP_CLEARED = ("DROP TABLE IF EXISTS cleared_bars", "DROP TABLE IF EXISTS cleared_coverage")
#: A clear renames the tables aside (no copy of the bars), then brings the kept series back.
_CLEAR = (
    "ALTER TABLE bars RENAME TO cleared_bars",
    "ALTER TABLE coverage RENAME TO cleared_coverage",
    _BARS,
    _COVERAGE,
    "INSERT INTO bars SELECT * FROM cleared_bars"
    " WHERE (symbol, interval) IN (SELECT symbol, interval FROM kept)",
    "INSERT INTO coverage SELECT * FROM cleared_coverage"
    " WHERE (symbol, interval) IN (SELECT symbol, interval FROM kept)",
    "DELETE FROM cleared_bars WHERE (symbol, interval) IN (SELECT symbol, interval FROM kept)",
    "DELETE FROM cleared_coverage WHERE (symbol, interval) IN (SELECT symbol, interval FROM kept)",
)

_ROWS = (
    "SELECT ts, open, high, low, close, adj_close, volume FROM bars"
    " WHERE symbol = :symbol AND interval = :interval ORDER BY ts"
)
#: Every number is read as two integers: its whole part, and the rest times 2^62 (``:scale``).
_COLUMNS = ("open", "high", "low", "close", "adj_close", "volume")
_SCALE = 2.0**62
_WHOLE = [f"CAST({c} AS INTEGER)" for c in _COLUMNS]
_REST = [
    f"CAST(({c} - {whole}) * :scale AS INTEGER)" for c, whole in zip(_COLUMNS, _WHOLE, strict=True)
]
_NUMBERS = ", ".join(f"{w}, {r}" for w, r in zip(_WHOLE, _REST, strict=True))
_EXACT = " AND ".join(
    f"{c} = {w} + {r} / :scale" for c, w, r in zip(_COLUMNS, _WHOLE, _REST, strict=True)
)
_INTEGERS = 1 + 2 * len(_COLUMNS)
#: A series (``{rows}``) as one text of 16 hexadecimal digits an integer, and whether every number
#: comes back exactly. Not as decimals: some versions of SQLite lose the last bit of some doubles.
_SERIES = (
    f"SELECT group_concat(printf('{'%016x' * _INTEGERS}', ts, {_NUMBERS}), ''), min({_EXACT})"  # noqa: S608
    " FROM (SELECT * FROM ({rows}) ORDER BY ts)"
)


@dataclass(frozen=True, slots=True)
class Coverage:
    start_ts: int
    end_ts: int
    fetched_at: float
    source: str


class BarCache:
    """Thread-safe by construction: one short-lived connection per operation (WAL mode)."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)
            conn.execute(
                "INSERT OR REPLACE INTO meta(key, value) VALUES ('schema_version', ?)",
                (str(SCHEMA_VERSION),),
            )

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection]:
        conn = sqlite3.connect(self._path, timeout=30.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            with conn:  # commits on success, rolls back on error
                yield conn
        finally:
            conn.close()

    def coverage(self, symbol: str, interval: str) -> Coverage | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT start_ts, end_ts, fetched_at, source FROM coverage"
                " WHERE symbol = ? AND interval = ?",
                (symbol, interval),
            ).fetchone()
        if row is None:
            return None
        return Coverage(int(row[0]), int(row[1]), float(row[2]), str(row[3]))

    def stats(self, symbol: str, interval: str) -> tuple[int, int | None, int | None]:
        """(bars, first, last) of a cached series without reading it (the data-quality tab)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*), MIN(ts), MAX(ts) FROM bars WHERE symbol = ? AND interval = ?",
                (symbol, interval),
            ).fetchone()
        return (
            int(row[0]),
            (None if row[1] is None else int(row[1])),
            (None if row[2] is None else int(row[2])),
        )

    def depths(self) -> dict[tuple[str, str], tuple[Coverage, int | None]]:
        """(coverage, time of the oldest bar) of every cached series, by (symbol, interval), in
        one connection: a row and an index seek per series, whatever its size (the backfill
        queue's plan and table read every series at once)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol, interval, start_ts, end_ts, fetched_at, source FROM coverage"
            ).fetchall()
            out: dict[tuple[str, str], tuple[Coverage, int | None]] = {}
            for symbol, interval, start, end, fetched_at, source in rows:
                first = conn.execute(
                    "SELECT MIN(ts) FROM bars WHERE symbol = ? AND interval = ?",
                    (symbol, interval),
                ).fetchone()[0]
                out[(str(symbol), str(interval))] = (
                    Coverage(int(start), int(end), float(fetched_at), str(source)),
                    None if first is None else int(first),
                )
        return out

    def read(self, symbol: str, interval: str, tail: int | None = None) -> BarFrame:
        """The cached bars, oldest first; only the newest ``tail`` of them when given (the sector
        views read a few years of every symbol, counted from each one's own last bar).

        One row holds the whole series (DH2, ADR 0292): ``sqlite3`` gives the GIL up at every row
        and waits for it again, so 6,600 rows took 12 ms alone, seconds beside three other reads
        and half a minute beside a computation."""
        rows = _ROWS if tail is None else f"{_ROWS} DESC LIMIT :tail"
        asked = {"symbol": symbol, "interval": interval, "tail": tail, "scale": _SCALE}
        with self._connect() as conn:
            packed, exact = conn.execute(_SERIES.format(rows=rows), asked).fetchone()
            if packed is None:
                return BarFrame.empty()
            if not exact:  # a number under 0.001 with more bits than fit, say: row by row
                each = conn.execute(f"SELECT * FROM ({rows}) ORDER BY ts", asked).fetchall()  # noqa: S608
                data = np.array(each, dtype=np.float64)
                return BarFrame(data[:, 0].astype(np.int64), *data[:, 1:].T.copy())
        parts = np.frombuffer(bytes.fromhex(packed), dtype=">i8").reshape(-1, _INTEGERS)
        values = parts[:, 1::2] + parts[:, 2::2] / _SCALE
        return BarFrame(parts[:, 0].astype(np.int64), *values.T.copy())

    def store(
        self,
        symbol: str,
        interval: str,
        frame: BarFrame,
        *,
        covered_start_ts: int,
        covered_end_ts: int,
        fetched_at: float,
        source: str,
        replace_all: bool = False,
    ) -> None:
        """Upsert ``frame`` and extend coverage to include ``[covered_start_ts, covered_end_ts]``.

        ``replace_all`` drops every cached bar of the symbol first (used after a split or
        dividend changed the adjustment of history).
        """
        rows = [
            (
                symbol,
                interval,
                int(frame.time[i]),
                float(frame.open[i]),
                float(frame.high[i]),
                float(frame.low[i]),
                float(frame.close[i]),
                float(frame.adj_close[i]),
                float(frame.volume[i]),
                source,
            )
            for i in range(len(frame))
        ]
        with self._connect() as conn:
            if replace_all:
                conn.execute(
                    "DELETE FROM bars WHERE symbol = ? AND interval = ?", (symbol, interval)
                )
                conn.execute(
                    "DELETE FROM coverage WHERE symbol = ? AND interval = ?", (symbol, interval)
                )
            conn.executemany(
                "INSERT OR REPLACE INTO bars VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows
            )
            # One statement, no read first: in WAL a read would pin a snapshot, and a commit by
            # another connection (the queue's other thread, the news poll) would then fail this
            # write at once ("database is locked").
            conn.execute(
                "INSERT INTO coverage VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(symbol, interval) DO UPDATE SET"
                " start_ts = MIN(start_ts, excluded.start_ts),"
                " end_ts = MAX(end_ts, excluded.end_ts),"
                " fetched_at = excluded.fetched_at, source = excluded.source",
                (symbol, interval, covered_start_ts, covered_end_ts, fetched_at, source),
            )

    def clear(self, keep: dict[str, int], unlisted: Collection[str] = ()) -> int:
        """Move every series but the ones ``keep`` protects aside; the bars moved.

        ``keep`` maps an interval to the oldest time Yahoo still serves it: a series of that
        interval with a Yahoo bar before it stays. So does the daily one of a symbol that stopped
        trading, or of one ``unlisted``: no one asks for its bars any more. The tables are renamed,
        not copied (the file does not grow); the last clear's side tables go first.
        """
        with self._connect() as conn:
            # One transaction, DDL included (sqlite3 opens one only before DML): no reader sees
            # the tables half renamed, and a crash leaves them as they were.
            conn.execute("BEGIN IMMEDIATE")
            for drop in _DROP_CLEARED:
                conn.execute(drop)
            conn.execute("CREATE TEMP TABLE kept (symbol TEXT, interval TEXT)")
            conn.executemany(
                "INSERT INTO kept SELECT DISTINCT symbol, interval FROM bars"
                " WHERE interval = ? AND source = 'yahoo' AND ts < ?",
                keep.items(),
            )
            conn.execute(
                "INSERT INTO kept SELECT b.symbol, b.interval FROM bars b"
                " JOIN coverage c ON c.symbol = b.symbol AND c.interval = b.interval"
                " WHERE b.interval = '1D' AND b.source = 'yahoo' GROUP BY b.symbol HAVING"
                " MIN((SELECT MAX(ts) FROM bars WHERE interval = '1D'), c.fetched_at)"
                " - MAX(b.ts) > ?",
                (ENDED,),
            )
            conn.executemany("INSERT INTO kept VALUES (?, '1D')", [(s,) for s in unlisted])
            for statement in _CLEAR:
                conn.execute(statement)
            return int(conn.execute("SELECT COUNT(*) FROM cleared_bars").fetchone()[0])

    def drop_cleared(self) -> None:
        """Forget the last clear (the app's start: an undo lasts until ChartLab restarts); its
        space goes to the bars downloaded next."""
        with self._connect() as conn:
            for drop in _DROP_CLEARED:
                conn.execute(drop)

    def undo_clear(self) -> int:
        """Put the last clear's bars back (those fetched again meanwhile win); the bars back."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")  # the rows back and the side tables gone, at once
            if not self._cleared(conn):
                return 0
            back = conn.execute("INSERT OR IGNORE INTO bars SELECT * FROM cleared_bars").rowcount
            conn.execute(
                "INSERT INTO coverage SELECT * FROM cleared_coverage WHERE 1"
                " ON CONFLICT(symbol, interval) DO UPDATE SET"
                " start_ts = MIN(start_ts, excluded.start_ts),"
                " end_ts = MAX(end_ts, excluded.end_ts)"
            )
            for drop in _DROP_CLEARED:
                conn.execute(drop)
        return back

    def can_undo(self) -> bool:
        with self._connect() as conn:
            return self._cleared(conn)

    @staticmethod
    def _cleared(conn: sqlite3.Connection) -> bool:
        return (
            conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'cleared_bars'"
            ).fetchone()
            is not None
        )
