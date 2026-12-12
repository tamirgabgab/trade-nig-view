"""SQLite store of the calendar's downloaded events (LP1, ADR 0150), in the bar cache's file.

Tables::

    calendar_events(symbol, source, day, kind, payload)
        one event (``app.data.calendar_events``) of a symbol from a source (alpaca: dividends and
        splits; yahoo: earnings), ``payload`` its JSON; a day can hold two of a kind (a regular
        and a special dividend)
    calendar_fetched(symbol, source, day)
        the day (UTC) a symbol's source was last read: the refresh asks it at most once a day

Only downloaded events live here: the exchange's days off, the user's earnings dates and the Bank
of Israel's decisions are read where they are kept.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from app.data.calendar_events import CalendarEvent, from_json, to_json

_SCHEMA = """
CREATE TABLE IF NOT EXISTS calendar_events (
    symbol TEXT NOT NULL, source TEXT NOT NULL, day TEXT NOT NULL, kind TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (symbol, source, day, kind, payload)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS calendar_fetched (
    symbol TEXT NOT NULL, source TEXT NOT NULL, day TEXT NOT NULL,
    PRIMARY KEY (symbol, source)
) WITHOUT ROWID;
"""


class EventCache:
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

    def replace(
        self,
        symbol: str,
        source: str,
        events: Sequence[CalendarEvent],
        *,
        keep_before: date | None = None,
    ) -> None:
        """``symbol``'s events from ``source`` are now ``events``; with ``keep_before``, the ones
        stored before that day stay too (Yahoo lists only its last few years of reports: an
        older one is kept)."""
        cut = "" if keep_before is None else keep_before.isoformat()
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM calendar_events WHERE symbol = ? AND source = ? AND day >= ?",
                (symbol, source, cut),
            )
            conn.executemany(
                "INSERT OR REPLACE INTO calendar_events VALUES (?, ?, ?, ?, ?)",
                [
                    (symbol, source, e.day.isoformat(), e.kind, json.dumps(to_json(e)))
                    for e in events
                ],
            )

    def read(self, symbols: Sequence[str], start: date, end: date) -> list[CalendarEvent]:
        """The events of ``symbols`` from ``start`` to ``end`` (inclusive), oldest first."""
        if not symbols:
            return []
        marks = ", ".join("?" * len(symbols))
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT payload FROM calendar_events WHERE symbol IN ({marks})"  # noqa: S608 - only placeholders
                " AND day BETWEEN ? AND ? ORDER BY day, symbol, kind",
                (*symbols, start.isoformat(), end.isoformat()),
            ).fetchall()
        return [from_json(json.loads(payload)) for (payload,) in rows]

    def fetched(self, symbol: str, source: str) -> date | None:
        """The day ``symbol``'s ``source`` was last read, if ever."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT day FROM calendar_fetched WHERE symbol = ? AND source = ?",
                (symbol, source),
            ).fetchone()
        return None if row is None else date.fromisoformat(row[0])

    def mark(self, symbol: str, source: str, day: date) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO calendar_fetched VALUES (?, ?, ?)",
                (symbol, source, day.isoformat()),
            )
