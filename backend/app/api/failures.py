"""The failure log (BT4, ADR 0265): every rule that fell, one line a rule, side and role: the
stage it fell at, why, when and how many runs tried it.

A line is folded from what was **seen** of a rule: its row in a board's run, the user's reason when
it was dismissed or when its paper account was retired. The last run of each board is read as it
stands; it is folded into the document only when another run takes its place, so a run counts once
however often it is resumed, checked or read. A rule that passes later keeps its line, with the day.

The document (``NAME``, beside the boards' own) also has the rules that never fell: their runs are
counted, and a later fall says how many there were.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal, Protocol, cast

from pydantic import BaseModel, Field

from app.backtest.account import AgainstHolding, Role
from app.backtest.holdout import annual_return
from app.backtest.passport import Passport, TestId
from app.display import fmt
from app.models.agent import Reason
from app.storage.documents import (
    SCHEMA_VERSION,
    Document,
    DocumentStore,
    RevisionConflictError,
)

NAME = "failures"

FallStage = Literal["out_of_sample", "holdout", "robustness", "paper", "dismissed"]

TESTS: dict[TestId, str] = {
    "costs": "double costs",
    "late": "a bar late",
    "numbers": "shifted numbers",
    "start": "another start",
    "best_part": "without its best part",
    "shuffled": "shuffled prices",
}


class Fall(BaseModel):
    board: str = Field(description="A board's name, research (a proposal) or account")
    name: str
    side: str | None = Field(description="null: it never ran")
    role: Role | None
    stage: FallStage | None = Field(description="null: it never fell, its runs are counted")
    why: str
    at: str = Field(description="When (UTC, ISO 8601)")
    tries: int = Field(description="Runs that tried it")
    passed: str | None = Field(default=None, description="When a run of it after that passed")


class Seen(BaseModel):
    """What one run, or one decision of the user's, says of a rule."""

    key: str
    board: str
    name: str
    side: str | None
    role: Role | None
    stage: FallStage | None = None
    why: str = ""
    at: str
    tried: int = 1

    @property
    def row(self) -> str:
        """Its row on its board."""
        return self.key.split("/")[1]


class Held(Protocol):
    @property
    def account(self) -> AgainstHolding | None: ...
    @property
    def passes(self) -> bool | None: ...


class Row(Held, Protocol):
    """A board's row."""

    @property
    def name(self) -> str: ...
    @property
    def holdout(self) -> Held | None: ...
    @property
    def passport(self) -> Passport | None: ...


def now_text() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def moment_of(document: Document) -> str:
    """When a board's run started; one before BT4 kept its last day only, the day before it."""
    until = date.fromisoformat(str(document["until"]))
    return str(document.get("started") or (until + timedelta(days=1)).isoformat())


def key_of(board: str, row: str, role: Role | None) -> str:
    return f"{board}/{row}/{role}"


def short_of(role: Role, fall_pct: float, account: AgainstHolding) -> str:
    """What an account that does not do its role lacks."""
    mine, held = account.strategy, account.buy_and_hold
    if role == "beat":
        return (
            f"{fmt(100 * annual_return(mine), 'percent')} a year, holding "
            f"{fmt(100 * annual_return(held), 'percent')}"
        )
    if mine.sharpe is None or held.sharpe is None or mine.sharpe <= held.sharpe:
        a, b = (fmt(s, "ratio") if s is not None else "none" for s in (mine.sharpe, held.sharpe))
        return f"Sharpe {a}, holding {b}"
    return (
        f"Deepest fall {fmt(-100 * mine.max_drawdown, 'percent')}, more than "
        f"{fmt(fall_pct, 'percent')} of holding's {fmt(-100 * held.max_drawdown, 'percent')}"
    )


def seen_of(
    board: str, key: str, side: str, row: Row, role: Role, fall_pct: float, document: Document
) -> Seen:
    """What a run says of one of its rows: the first of its accounts (out of sample, then the
    holdout) that does not do its role, else the robustness tests it failed, else that it passed
    all that was run."""
    seen = Seen(
        key=key_of(board, key, role),
        board=board,
        name=row.name,
        side=side,
        role=role,
        at=moment_of(document),
    )
    held = row.holdout
    read: list[tuple[FallStage, AgainstHolding | None, bool | None]] = [
        ("out_of_sample", row.account, row.passes)
    ]
    if held is not None:
        read.append(("holdout", held.account, held.passes))
    for stage, account, good in read:
        if account is not None and good is False:
            why = short_of(role, fall_pct, account)
            return seen.model_copy(update={"stage": stage, "why": why})
    tests = [] if row.passport is None else row.passport.tests
    failed = [TESTS[t.id] for t in tests if t.passed is False]
    if failed:
        why = "Failed: " + ", ".join(failed)
        return seen.model_copy(update={"stage": "robustness", "why": why})
    return seen


def fold(lines: dict[str, Fall], seen: Iterable[Seen]) -> dict[str, Fall]:
    """``lines`` with what was ``seen``. A run older than its line only counts."""
    out = dict(lines)
    for s in seen:
        old = out.get(s.key)
        tries = s.tried + (0 if old is None else old.tries)
        if old is not None and old.stage is not None and (old.at > s.at or s.stage is None):
            passed = old.passed if old.at > s.at else old.passed or s.at
            out[s.key] = old.model_copy(update={"tries": tries, "passed": passed})
        else:
            out[s.key] = Fall(**s.model_dump(exclude={"key", "tried"}), tries=tries)
    return out


def read(store: DocumentStore) -> dict[str, Fall]:
    """The document's lines: every run but the boards' last ones."""
    return _read(store)[1]


def _read(store: DocumentStore) -> tuple[int, dict[str, Fall]]:
    found = store.get(NAME)
    if found is None:
        return 0, {}
    lines = cast("dict[str, Any]", found[1]["lines"])
    return found[0], {k: Fall.model_validate(v) for k, v in lines.items()}


def keep(store: DocumentStore, seen: Iterable[Seen]) -> None:
    """Fold ``seen`` into the document."""
    listed = list(seen)
    while listed:  # another line kept meanwhile: fold into it
        revision, lines = _read(store)
        document: Document = {
            "schema_version": SCHEMA_VERSION,
            "lines": {k: v.model_dump(mode="json") for k, v in fold(lines, listed).items()},
        }
        try:
            store.put(NAME, revision, document)
            break
        except RevisionConflictError:
            continue


def dismiss(
    store: DocumentStore,
    walked: list[Seen],
    board: str,
    row: str,
    name: str,
    reason: Reason,
    side: str | None = None,
) -> None:
    """The user's dismissal of a rule: a line for each of its rows ``walked`` in the last run,
    which is gone with it and counts here; or one line, of a rule no board ran."""
    never = Seen(
        key=key_of(board, row, None), board=board, name=name, side=side, role=None, at="", tried=0
    )
    last = {"stage": "dismissed", "why": reason, "at": now_text(), "tried": 0}
    keep(store, [*walked, *(s.model_copy(update=last) for s in walked or [never])])


def fallen(store: DocumentStore, board: str, role: Role | None) -> dict[str, Fall]:
    """The rules that fell before the ``board``'s last run, by their row there."""
    head, tail = f"{board}/", f"/{role}"
    return {
        k.removeprefix(head).removesuffix(tail): v
        for k, v in read(store).items()
        if v.stage is not None and k.startswith(head) and k.endswith(tail)
    }
