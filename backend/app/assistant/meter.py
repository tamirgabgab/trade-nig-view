"""Claude's meter (DEF7, ADR 0134): what each answer cost, the month's sum and the budget.

Every answer Claude returns is a row of ``claude_usage`` in ``app.db`` (append-only): when (UTC
epoch seconds), the task, the model asked and the one that answered (a fallback can differ), the
effort and the length sent, how it stopped, its tokens and its estimated cost (the tokens the API
returns times the list price, ``claude.MODELS``; null for a model the app does not price, so the
sum is then "at least"). A refusal, a cut-off answer and the first of two that failed the checks
are billed, so they are rows too; a call the API refused (an error, no answer) is not.

**The month** is the calendar month in Settings > Dates & time's zone ("exchange" names no zone:
UTC), from the 1st at 00:00. **The budget** (Settings > Claude, none by default): once the
month's sum reaches it, no call goes to Claude (``ClaudeBudgetError``) until the next month or a
higher budget (the user's answer 5). It is an estimate: the bill is Anthropic's.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.assistant.claude import MODELS, ClaudeBudgetError, ClaudeChoice, Plan, cost_of
from app.display import fmt
from app.models.settings import AppSettings, ClaudeTaskId
from app.storage.documents import connect

if TYPE_CHECKING:
    from anthropic.types.beta import BetaMessage

_SCHEMA = """
CREATE TABLE IF NOT EXISTS claude_usage (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    at          INTEGER NOT NULL,
    task        TEXT NOT NULL,
    asked       TEXT NOT NULL,
    answered    TEXT NOT NULL,
    effort      TEXT NOT NULL,
    max_tokens  INTEGER NOT NULL,
    stop        TEXT,
    input       INTEGER NOT NULL,
    output      INTEGER NOT NULL,
    cache_read  INTEGER NOT NULL,
    cache_write INTEGER NOT NULL,
    cost        REAL
);
CREATE INDEX IF NOT EXISTS claude_usage_at ON claude_usage (at);
CREATE TRIGGER IF NOT EXISTS claude_usage_no_update BEFORE UPDATE ON claude_usage
BEGIN
    SELECT RAISE(ABORT, 'claude_usage is append-only');
END;
"""


class Spent(BaseModel):
    key: str = Field(description="A task, or a model")
    calls: int
    cost_usd: float
    at_least: bool = Field(description="An answer of a model the app does not price is in it")


class ClaudeMonth(BaseModel):
    """``GET /api/assistant/usage``: this month's estimated cost and the budget."""

    month: str = Field(description="YYYY-MM, in the time zone below")
    time_zone: str
    calls: int
    cost_usd: float
    at_least: bool
    budget_usd: float | None
    blocked: bool = Field(description="The budget is spent: no call to Claude this month")
    by_task: list[Spent]
    by_model: list[Spent]


class Ledger:
    """The ``claude_usage`` table and the budget (thread-safe: one lock); a ``claude.Meter``."""

    def __init__(
        self,
        path: Path,
        settings: Callable[[], AppSettings],
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        self._settings, self._clock = settings, clock
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def plan(self, task: ClaudeTaskId, choice: ClaudeChoice | None = None) -> Plan:
        """``task``'s call: the picker's model and effort, else Settings > Claude's (the effort
        one the model takes), Settings' length, this ledger as the meter."""
        claude = self._settings().claude
        chosen = getattr(claude, task)
        model = choice.model if choice is not None and choice.model is not None else chosen.model
        asked = choice.effort if choice is not None and choice.effort is not None else chosen.effort
        effort = MODELS[model].effort(asked)
        return Plan(task, model, effort, claude.max_tokens, self)

    def check(self) -> None:
        month = self.month()
        if month.blocked:
            raise ClaudeBudgetError(
                f"This month's Claude budget ({fmt(month.budget_usd, 'money', currency='$')}) is "
                "spent: no call until "
                "the next month, or raise it in Settings > Claude"
            )

    def record(self, plan: Plan, message: BetaMessage) -> None:
        u = message.usage
        tokens = (
            u.input_tokens,
            u.output_tokens,
            u.cache_read_input_tokens or 0,
            u.cache_creation_input_tokens or 0,
        )
        row = (
            int(self._clock()),
            plan.task,
            plan.model,
            message.model,
            plan.effort,
            plan.max_tokens,
            message.stop_reason,
            *tokens,
            cost_of(message.model, tokens),
        )
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO claude_usage (at, task, asked, answered, effort, max_tokens, stop, "
                "input, output, cache_read, cache_write, cost) VALUES "
                "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                row,
            )

    def month(self) -> ClaudeMonth:
        """This month's rows summed, by task and by answering model."""
        s = self._settings()
        zone = s.dates.time_zone if s.dates.time_zone != "exchange" else "UTC"
        now = datetime.fromtimestamp(self._clock(), UTC).astimezone(ZoneInfo(zone))
        first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        nxt = first.replace(year=first.year + first.month // 12, month=first.month % 12 + 1)
        with self._lock:
            rows = self._conn.execute(
                "SELECT task, answered, cost FROM claude_usage WHERE at >= ? AND at < ?",
                (int(first.timestamp()), int(nxt.timestamp())),
            ).fetchall()
        total = sum(r[2] or 0.0 for r in rows)
        budget = s.claude.budget_usd
        return ClaudeMonth(
            month=first.strftime("%Y-%m"),
            time_zone=zone,
            calls=len(rows),
            cost_usd=total,
            at_least=any(r[2] is None for r in rows),
            budget_usd=budget,
            blocked=budget is not None and total >= budget,
            by_task=_split(rows, 0),
            by_model=_split(rows, 1),
        )

    def close(self) -> None:
        self._conn.close()


def _split(rows: list[tuple[str, str, float | None]], at: int) -> list[Spent]:
    keys = sorted({str(r[at]) for r in rows})
    return [
        Spent(
            key=k,
            calls=sum(1 for r in rows if r[at] == k),
            cost_usd=sum(r[2] or 0.0 for r in rows if r[at] == k),
            at_least=any(r[2] is None for r in rows if r[at] == k),
        )
        for k in keys
    ]
