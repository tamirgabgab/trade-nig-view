"""SQLite store of the recorded trading halts (E8, ADR 0076), in the bar cache's file.

Table::

    halts(symbol, start, end, kind, reason, before, after, priced)
        primary key (symbol, start): a halt of a universe symbol, its times the SIP's (UTC epoch
        seconds; ``end`` NULL until its resumption is recorded), its kind (halt | luld) and
        reason, and the last trade's price before it and the first after it at their day's
        shares (``priced``: they were asked for; NULL where there was none)

A halt is recorded from the stream as it comes: there is no history to download. The prices are
read split-adjusted by the factor the official auctions store for their day (``auctions``, E7):
a split after a halt rescales them as it rescales the auctions. Dividend-adjusted bars take them
times the halt's day's dividend factor (``attach``).
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import numpy as np

from app.data.adjust import Dividends
from app.data.cache.auction_cache import AuctionCache
from app.data.halts import Halt, place
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval
from app.models.symbols import SymbolInfo

#: The longest a bar spans past its time (a month), for the halts ``attach`` reads.
SPAN_S = 31 * SECONDS_PER_DAY

_SCHEMA = """
CREATE TABLE IF NOT EXISTS halts (
    symbol TEXT NOT NULL, start REAL NOT NULL, end REAL, kind TEXT NOT NULL, reason TEXT NOT NULL,
    before REAL, after REAL, priced INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (symbol, start)
) WITHOUT ROWID;
"""


def _num(v: float | None) -> float:
    return math.nan if v is None else float(v)


class HaltCache:
    """Thread-safe by construction: one short-lived connection per operation (WAL mode)."""

    def __init__(self, path: Path) -> None:
        self._path = path
        AuctionCache(path)  # its table: the split factors of the prices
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

    def begin(self, symbol: str, at: float, kind: str, reason: str) -> None:
        """``symbol`` halted at ``at``; a halt still open from the day before ``at`` keeps its
        start and takes the newer kind and reason (a pause extended into a halt). An older one
        open is one whose resumption was never recorded (the app was closed): it stays as it is,
        ending with its session (``app.data.halts.place``), and this one is new."""
        with self._connect() as conn:
            updated = conn.execute(
                "UPDATE halts SET kind = ?, reason = ? WHERE symbol = ? AND end IS NULL"
                " AND start > ?",
                (kind, reason, symbol, at - SECONDS_PER_DAY),
            ).rowcount
            if not updated:
                conn.execute(
                    "INSERT OR IGNORE INTO halts (symbol, start, kind, reason) VALUES (?, ?, ?, ?)",
                    (symbol, at, kind, reason),
                )

    def resume(self, symbol: str, at: float) -> None:
        """``symbol``'s newest open halt (if any, begun by ``at``) ended at ``at``; an older one
        open, whose resumption was never recorded, stays as it is."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE halts SET end = ? WHERE symbol = ? AND start = (SELECT MAX(start)"
                " FROM halts WHERE symbol = ? AND end IS NULL AND start <= ?)",
                (at, symbol, symbol, at),
            )

    def unpriced(self, ended_by: float) -> list[tuple[str, float, float]]:
        """(symbol, start, end) of each halt ended by ``ended_by`` whose prices were not asked."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol, start, end FROM halts WHERE priced = 0 AND end <= ? ORDER BY end",
                (ended_by,),
            ).fetchall()
        return [(str(s), float(a), float(b)) for s, a, b in rows]

    def price(self, symbol: str, start: float, before: float, after: float) -> None:
        """The prices around a halt, at their day's shares (``NaN``: no trade)."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE halts SET before = ?, after = ?, priced = 1 WHERE symbol = ? AND start = ?",
                (
                    None if math.isnan(before) else before,
                    None if math.isnan(after) else after,
                    symbol,
                    start,
                ),
            )

    def read(self, symbol: str, first: float, last: float) -> list[Halt]:
        """``symbol``'s halts begun by ``last`` and not ended before ``first`` (an open one
        counts as ending a day after its start), in time order, prices split-adjusted."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT h.start, h.end, h.kind, h.reason, h.before / COALESCE(a.factor, 1.0),"
                " h.after / COALESCE(a.factor, 1.0) FROM halts h LEFT JOIN auctions a"
                " ON a.symbol = h.symbol AND a.day = CAST(h.start / ? AS INTEGER)"
                " WHERE h.symbol = ? AND h.start <= ? AND COALESCE(h.end, h.start + ?) >= ?"
                " ORDER BY h.start",
                (SECONDS_PER_DAY, symbol, last, SECONDS_PER_DAY, first),
            ).fetchall()
        return [
            Halt(float(s), _num(e), str(k), str(r), _num(b), _num(a)) for s, e, k, r, b, a in rows
        ]

    def recent(self, begun: float, ended: float) -> list[tuple[str, Halt]]:
        """(symbol, halt) of every halt still open begun at ``begun`` or later, and of every halt
        ended at ``ended`` or later, in time order (without their prices)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT symbol, start, end, kind, reason FROM halts"
                " WHERE (end IS NULL AND start >= ?) OR end >= ? ORDER BY start",
                (begun, ended),
            ).fetchall()
        return [(str(y), Halt(float(s), _num(e), str(k), str(r))) for y, s, e, k, r in rows]

    def attach(
        self,
        info: SymbolInfo,
        interval: Interval,
        frame: BarFrame,
        dividends: Dividends | None = None,
    ) -> BarFrame:
        """``frame`` with ``BarFrame.halt`` where a halt is recorded in its span
        (``app.data.halts.place``); unchanged where none is. ``dividends``: the bars are
        dividend-adjusted, and so are the prices around each halt (by its day's factor)."""
        if not len(frame):
            return frame
        found = self.read(info.symbol, float(frame.time[0]), float(frame.time[-1]) + SPAN_S)
        if not found:
            return frame
        if dividends is not None:
            days = np.array([int(h.start) // SECONDS_PER_DAY for h in found], dtype=np.int64)
            found = [
                replace(h, before=h.before * k, after=h.after * k)
                for h, k in zip(found, dividends(days).tolist(), strict=True)
            ]
        return replace(frame, halt=place(frame, interval, found))
