"""An agent's journal (AG0): append-only in SQLite itself, deleted only with its agent; the hash
of a definition: all that decides a trade, nothing else."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from app.agent.definition import AgentDefinition, AgentStrategy, Frozen, digest
from app.agent.journal import Journal, JournalChangedError, JournalRow
from app.api.backtest import BacktestSettings
from app.backtest.profiles import ProfileId
from app.backtest.strategy import PythonStrategy
from app.errors import ChartLabError
from app.storage.documents import DocumentStore


@pytest.fixture
def stores(tmp_path: Path) -> Iterator[tuple[DocumentStore, Journal, Path]]:
    path = tmp_path / "app.db"
    agents = DocumentStore(path, "agents", ChartLabError)
    journal = Journal(path)
    yield agents, journal, path
    journal.close()
    agents.close()


def _order(at: int) -> JournalRow:
    return JournalRow(kind="order", known_at=at, bar_time=at - 100, action="open", side=1)


def test_rows_come_back_in_order_and_are_never_changed(
    stores: tuple[DocumentStore, Journal, Path],
) -> None:
    agents, journal, path = stores
    agents.put("a", 0, {"schema_version": 1})
    start = JournalRow(kind="start", wall="2026-12-02T10:00:00+00:00", detail={"hash": "h"})
    journal.append("a", [start, _order(200)], 0)
    journal.append("a", [_order(300)], 2)
    rows = journal.rows("a")
    assert [(r.seq, r.kind, r.known_at) for r in rows] == [
        (1, "start", None),
        (2, "order", 200),
        (3, "order", 300),
    ]
    assert rows[0].detail == {"hash": "h"}
    assert rows[0].wall == start.wall
    with sqlite3.connect(path) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute("UPDATE agent_journal SET units = 1 WHERE id = 2")
        with pytest.raises(sqlite3.IntegrityError, match="with their agent"):
            conn.execute("DELETE FROM agent_journal WHERE id = 3")
    assert journal.rows("a") == rows


def test_deleting_an_agent_deletes_its_rows_only(
    stores: tuple[DocumentStore, Journal, Path],
) -> None:
    agents, journal, _ = stores
    for name in ("a", "b"):
        agents.put(name, 0, {"schema_version": 1})
        journal.append(name, [_order(200)], 0)
    agents.delete("a", 1)
    assert journal.rows("a") == []
    assert [r.known_at for r in journal.rows("b")] == [200]


def test_a_batch_is_written_whole_or_not_at_all(
    stores: tuple[DocumentStore, Journal, Path],
) -> None:
    _, journal, _ = stores
    bad = JournalRow.model_construct(kind="fill", units=1.0)  # a row without its NOT NULL wall
    bad.wall = None  # type: ignore[assignment] - what SQLite refuses
    with pytest.raises(sqlite3.IntegrityError):
        journal.append("a", [_order(200), bad], 0)
    assert journal.rows("a") == []


def test_a_run_writes_after_the_rows_it_read_or_not_at_all(
    stores: tuple[DocumentStore, Journal, Path],
) -> None:
    _, journal, _ = stores
    journal.append("a", [_order(200)], 0)
    with pytest.raises(JournalChangedError):  # another run wrote since this one read none
        journal.append("a", [_order(200)], 0)
    assert [r.known_at for r in journal.rows("a")] == [200]


DEFINITION = AgentDefinition(
    profile=ProfileId.POSITION,
    strategies=[AgentStrategy(strategy="cross", symbols=["AAPL", "SPY"])],
    start=date(2020, 1, 2),
    mode="replay",
    end=date(2021, 12, 31),
)
FROZEN = [
    Frozen(
        name="cross",
        strategy=PythonStrategy(profile=ProfileId.POSITION, module="cross"),
        data_until=date(2019, 12, 31),
        source_sha256="0" * 64,
    )
]


@pytest.mark.parametrize(
    ("definition", "frozen"),
    [
        (DEFINITION.model_copy(update={"start": date(2020, 1, 3)}), FROZEN),
        (DEFINITION.model_copy(update={"settings": BacktestSettings(cost_pct=0.1)}), FROZEN),
        (
            DEFINITION.model_copy(
                update={"strategies": [AgentStrategy(strategy="cross", symbols=["AAPL"])]}
            ),
            FROZEN,
        ),
        (DEFINITION, [FROZEN[0].model_copy(update={"data_until": date(2020, 1, 1)})]),
        (DEFINITION, [FROZEN[0].model_copy(update={"source_sha256": "1" * 64})]),
        (
            DEFINITION,
            [
                FROZEN[0].model_copy(
                    update={"strategy": PythonStrategy(profile=ProfileId.POSITION, module="x")}
                )
            ],
        ),
    ],
)
def test_the_hash_changes_with_anything_that_decides_a_trade(
    definition: AgentDefinition, frozen: list[Frozen]
) -> None:
    assert digest(definition, frozen) != digest(DEFINITION, FROZEN)


def test_the_hash_is_the_same_for_the_same_agent() -> None:
    again = AgentDefinition.model_validate_json(DEFINITION.model_dump_json())
    assert digest(again, list(FROZEN)) == digest(DEFINITION, FROZEN)
    assert len(digest(DEFINITION, FROZEN)) == 64


@pytest.mark.parametrize(
    "window",
    [
        {"mode": "replay"},
        {"mode": "replay", "end": "2019-12-31"},
        {"mode": "forward", "end": "2021-12-31"},
    ],
)
def test_a_window_needs_its_end_and_a_forward_agent_none(window: dict[str, str]) -> None:
    data = DEFINITION.model_dump(mode="json", exclude={"end"}) | window
    with pytest.raises(ValueError, match="end"):
        AgentDefinition.model_validate(data)
