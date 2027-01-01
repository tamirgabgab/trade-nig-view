"""An agent's journal: an append-only table of ``app.db`` (AG0, ADR 0086).

One row per event, in the order written: ``start`` (the hash the agent froze, its first run),
``order`` (a decision at a bar's close: open, close or reverse, for the next open), ``fill`` (a
fill: its units in the account and its price) and ``run`` (the cursor a run reached, its equity); a
live account's (AG2) ``pause``, ``resume`` and ``retire``, at the cursor they took effect
(``known_at``); an account with limits' (AG4, ADR 0094) ``block`` (an entry a limit cut:
``blocked`` or ``trimmed``, or a daily loss ``stop``) and ``kill`` (the kill switch); ``rule``, the
stop rule added to a running account (BT4); ``version``, an indicator or the engine that this run
computed with another version than the run before it (ADR 0332). Each row has the wall-clock time it
was written, the bar it is about and when that bar closed (``known_at``), where the bars came from
and whether the bar is in the strategy's sample.

SQLite enforces the rest: a row is never updated, and none is deleted while its agent exists;
deleting the agent (its document in ``agents``) deletes its rows in the same statement. A run
writes after the rows it read, or not at all (two runs at once: the second is refused).

Beside it (AG3, ADR 0092), on the same terms: ``agent_seen``, the bars a forward agent's run read
that were not final yet (``SeenBar``, written with the run's rows: append-only, gone with the
agent), and ``agent_reconciliation``, each agent's last reconciliation report (replaced by the
next; the journal itself is never rewritten).
"""

from __future__ import annotations

import json
import math
import sqlite3
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.errors import ChartLabError
from app.storage.documents import connect

Kind = Literal[
    "start", "order", "fill", "run", "pause", "resume", "retire", "block", "kill", "rule", "version"
]
#: The backtest engine's name among the versions a run was computed with (the others: indicators').
ENGINE = "engine"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_journal (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    agent       TEXT NOT NULL,
    wall        TEXT NOT NULL,
    kind        TEXT NOT NULL,
    known_at    INTEGER,
    bar_time    INTEGER,
    strategy    TEXT,
    symbol      TEXT,
    interval    TEXT,
    source      TEXT,
    provisional INTEGER NOT NULL DEFAULT 0,
    in_sample   INTEGER,
    action      TEXT,
    side        INTEGER,
    reason      TEXT,
    units       REAL,
    price       REAL,
    at          TEXT,
    detail      TEXT
);
CREATE INDEX IF NOT EXISTS agent_journal_agent ON agent_journal (agent, id);
CREATE TRIGGER IF NOT EXISTS agent_journal_no_update BEFORE UPDATE ON agent_journal
BEGIN
    SELECT RAISE(ABORT, 'agent_journal is append-only');
END;
CREATE TRIGGER IF NOT EXISTS agent_journal_no_delete BEFORE DELETE ON agent_journal
WHEN EXISTS (SELECT 1 FROM agents WHERE name = OLD.agent)
BEGIN
    SELECT RAISE(ABORT, 'agent_journal rows go with their agent only');
END;
CREATE TRIGGER IF NOT EXISTS agent_journal_with_agent AFTER DELETE ON agents
BEGIN
    DELETE FROM agent_journal WHERE agent = OLD.name;
END;
CREATE TABLE IF NOT EXISTS agent_seen (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    agent       TEXT NOT NULL,
    run         INTEGER NOT NULL,
    symbol      TEXT NOT NULL,
    interval    TEXT NOT NULL,
    bar_time    INTEGER NOT NULL,
    open        REAL,
    high        REAL,
    low         REAL,
    close       REAL,
    volume      REAL,
    provisional INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS agent_seen_bar ON agent_seen (agent, symbol, interval, bar_time);
CREATE TRIGGER IF NOT EXISTS agent_seen_no_update BEFORE UPDATE ON agent_seen
BEGIN
    SELECT RAISE(ABORT, 'agent_seen is append-only');
END;
CREATE TRIGGER IF NOT EXISTS agent_seen_no_delete BEFORE DELETE ON agent_seen
WHEN EXISTS (SELECT 1 FROM agents WHERE name = OLD.agent)
BEGIN
    SELECT RAISE(ABORT, 'agent_seen rows go with their agent only');
END;
CREATE TABLE IF NOT EXISTS agent_reconciliation (
    agent   TEXT PRIMARY KEY,
    report  TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS agent_extras_with_agent AFTER DELETE ON agents
BEGIN
    DELETE FROM agent_seen WHERE agent = OLD.name;
    DELETE FROM agent_reconciliation WHERE agent = OLD.name;
END;
"""


_COLUMNS = (
    "wall",
    "kind",
    "known_at",
    "bar_time",
    "strategy",
    "symbol",
    "interval",
    "source",
    "provisional",
    "in_sample",
    "action",
    "side",
    "reason",
    "units",
    "price",
    "at",
    "detail",
)


class JournalChangedError(ChartLabError):
    """Another run wrote to the journal since this one read it."""

    status = HTTPStatus.CONFLICT
    code = "journal_changed"


class JournalRow(BaseModel):
    seq: int = Field(default=0, description="Its place in the agent's journal (0: not written)")
    wall: str = Field(default="", description="When it was written (UTC, ISO 8601)")
    kind: Kind
    known_at: int | None = Field(
        default=None, description="When its bar closed (UTC epoch s); a run's: its cursor"
    )
    bar_time: int | None = Field(default=None, description="Its bar's time (UTC epoch s)")
    strategy: str | None = None
    symbol: str | None = None
    interval: str | None = None
    source: str | None = Field(default=None, description="Where its bars came from")
    provisional: bool = Field(default=False, description="Its bar was not final yet (Yahoo's)")
    in_sample: bool | None = Field(
        default=None, description="Its bar's day is in its strategy's data (`data_until`)"
    )
    action: str | None = Field(
        default=None,
        description="order: open, close, reverse, or a priced entry order's cancel or expire; "
        "fill: entry or exit; block: blocked, trimmed or stop (AG4); a trend portfolio's order or "
        "fill: buy or sell (BT4)",
    )
    side: int | None = Field(default=None, description="1 long, -1 short, 0 flat (a close)")
    reason: str | None = Field(
        default=None, description="A decision's; a pause's: below_band, its stop rule (BT4)"
    )
    units: float | None = Field(default=None, description="A fill's, in the account (0: not taken)")
    price: float | None = Field(
        default=None, description="A fill's; a priced order's limit or stop (AG1a)"
    )
    at: str | None = Field(default=None, description="Where in its bar: open, close or inside")
    detail: dict[str, object] | None = Field(
        default=None,
        description="start: the hash; run: the equity, whether it diverged, the rows of the "
        "journal it no longer computes (`gone`, by seq), and, where they are not those of the run "
        "before it, the `versions` it was computed with; a version: its `id`, `from` and `to`; a "
        "priced order: its kind (`order`) and "
        "a stop-limit's `limit`; a block: the dollars `asked` and `given` (a stop: the day's "
        "`change_pct`); a kill: its `drawdown_pct`; a trend portfolio's order or fill: the "
        "asset's share of the account, `from_pct` and `to_pct`; a retire: the user's `reason`",
    )


@dataclass(frozen=True, slots=True)
class SeenBar:
    """A bar as a run read it (its prices as the engine traded them): ``run`` is the seq of
    that run's ``run`` row (0: not written yet)."""

    run: int
    symbol: str
    interval: str
    bar_time: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    provisional: bool

    def values(self) -> tuple[float, float, float, float, float]:
        return self.open, self.high, self.low, self.close, self.volume

    def same(self, other: SeenBar) -> bool:
        """The same prices, volume and finality."""
        pairs = zip(self.values(), other.values(), strict=True)
        return self.provisional == other.provisional and all(equal(a, b) for a, b in pairs)


def equal(a: float, b: float, rel: float = 0.0) -> bool:
    """``a`` and ``b`` the same to ``rel`` of the larger (``NaN`` the same as ``NaN`` only)."""
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return abs(a - b) <= rel * max(abs(a), abs(b))


class Journal:
    """The ``agent_journal`` table (thread-safe: one lock). Created after the ``agents`` table,
    which its triggers name."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def append(
        self,
        agent: str,
        rows: Sequence[JournalRow],
        after: int,
        seen: Sequence[SeenBar] = (),
    ) -> None:
        """Write ``rows`` after the agent's ``after`` rows (the ones its run read), all or none;
        ``seen``: the bars the run read, written as the last row's (its ``run`` row's)."""
        marks = ", ".join("?" * (len(_COLUMNS) + 1))
        sql = f"INSERT INTO agent_journal (agent, {', '.join(_COLUMNS)}) VALUES ({marks})"  # noqa: S608 - fixed columns
        with self._lock, self._conn:
            count = "SELECT COUNT(*) FROM agent_journal WHERE agent = ?"
            if self._conn.execute(count, (agent,)).fetchone()[0] != after:
                raise JournalChangedError("Another run of this agent wrote meanwhile: run it again")
            self._conn.executemany(sql, [(agent, *_values(r)) for r in rows])
            if seen:
                last = "SELECT MAX(id) FROM agent_journal WHERE agent = ?"
                run = self._conn.execute(last, (agent,)).fetchone()[0]
                self._conn.executemany(
                    "INSERT INTO agent_seen (agent, run, symbol, interval, bar_time, open, high,"
                    " low, close, volume, provisional) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        (
                            agent,
                            run,
                            b.symbol,
                            b.interval,
                            b.bar_time,
                            *(None if math.isnan(v) else v for v in b.values()),  # no NaN in SQL
                            int(b.provisional),
                        )
                        for b in seen
                    ],
                )

    def seen(self, agent: str, symbol: str, interval: str, since: int = 0) -> list[SeenBar]:
        """The bars of ``symbol`` at ``interval`` the agent's runs read, from ``since`` (a bar's
        time), in the order written."""
        with self._lock:
            found = self._conn.execute(
                "SELECT run, symbol, interval, bar_time, open, high, low, close, volume,"
                " provisional FROM agent_seen WHERE agent = ? AND symbol = ? AND interval = ?"
                " AND bar_time >= ? ORDER BY id",
                (agent, symbol, interval, since),
            ).fetchall()
        return [
            SeenBar(
                int(r[0]),
                str(r[1]),
                str(r[2]),
                int(r[3]),
                *(float("nan") if v is None else float(v) for v in r[4:9]),
                provisional=bool(r[9]),
            )
            for r in found
        ]

    def put_report(self, agent: str, report: str) -> None:
        """The agent's reconciliation report (JSON), in place of the last."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO agent_reconciliation (agent, report) VALUES (?, ?)"
                " ON CONFLICT (agent) DO UPDATE SET report = excluded.report",
                (agent, report),
            )

    def report(self, agent: str) -> str | None:
        with self._lock:
            found = self._conn.execute(
                "SELECT report FROM agent_reconciliation WHERE agent = ?", (agent,)
            ).fetchone()
        return None if found is None else str(found[0])

    def rows(self, agent: str) -> list[JournalRow]:
        """The agent's rows, in the order written."""
        with self._lock:
            found = self._conn.execute(
                f"SELECT id, {', '.join(_COLUMNS)} FROM agent_journal WHERE agent = ? ORDER BY id",  # noqa: S608 - fixed columns
                (agent,),
            ).fetchall()
        return [_row(r) for r in found]

    def close(self) -> None:
        self._conn.close()


def _values(r: JournalRow) -> tuple[object, ...]:
    data = r.model_dump(exclude={"seq"})
    data["detail"] = None if r.detail is None else json.dumps(r.detail)
    return tuple(data[c] for c in _COLUMNS)


def _row(found: sqlite3.Row | tuple[object, ...]) -> JournalRow:
    data = dict(zip(("seq", *_COLUMNS), found, strict=True))
    detail = data["detail"]
    data["detail"] = None if detail is None else json.loads(str(detail))
    return JournalRow.model_validate(data)
