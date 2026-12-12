from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import cast

import pytest

from app.errors import ChartLabError, RevisionConflictError
from app.storage.documents import DocumentStore, migrate
from app.storage.drawings import DrawingsRepository


class MissingError(ChartLabError):
    status = 404
    code = "missing"


def store(tmp_path: Path, table: str = "layouts") -> DocumentStore:
    return DocumentStore(tmp_path / "app.db", table, MissingError)


def test_create_bump_and_reopen(tmp_path: Path) -> None:
    repo = store(tmp_path)
    assert repo.get("Main") is None
    first, stamp = repo.put("Main", 0, {"symbol": "AAA"})
    second, _ = repo.put("Main", first, {"symbol": "BBB"})
    assert (first, second) == (1, 2)
    assert stamp.endswith("Z")
    repo.close()

    found = store(tmp_path).get("Main")
    assert found is not None
    assert found[:2] == (2, {"symbol": "BBB", "schema_version": 1})


@pytest.mark.parametrize("stale", [0, 2])
def test_a_stale_revision_is_a_conflict(tmp_path: Path, stale: int) -> None:
    repo = store(tmp_path)
    repo.put("Main", 0, {"a": 1})
    with pytest.raises(RevisionConflictError, match="revision 1"):
        repo.put("Main", stale, {"a": 2})
    found = repo.get("Main")
    assert found is not None
    assert found[:2] == (1, {"a": 1, "schema_version": 1})


def test_delete_checks_existence_and_revision(tmp_path: Path) -> None:
    repo = store(tmp_path)
    with pytest.raises(MissingError):
        repo.delete("Main", 1)
    repo.put("Main", 0, {})
    with pytest.raises(RevisionConflictError):
        repo.delete("Main", 0)
    repo.delete("Main", 1)
    assert repo.get("Main") is None
    assert repo.put("Main", 0, {})[0] == 1  # created afresh


def test_rename_checks_existence_revision_and_the_new_name(tmp_path: Path) -> None:
    repo = store(tmp_path)
    repo.put("A", 0, {"a": 1})
    repo.put("B", 0, {"b": 1})
    with pytest.raises(MissingError):
        repo.rename("Nope", "C", 1)
    with pytest.raises(RevisionConflictError):
        repo.rename("A", "C", 2)
    with pytest.raises(RevisionConflictError):
        repo.rename("A", "B", 1)
    assert repo.rename("A", "C", 1)[:2] == (2, {"a": 1, "schema_version": 1})
    assert repo.get("A") is None
    found = repo.get("C")
    assert found is not None
    assert found[:2] == (2, {"a": 1, "schema_version": 1})
    assert repo.rename("C", "C", 2)[0] == 3  # the same name: only the revision moves


def test_put_all_overwrites_by_name_in_one_step(tmp_path: Path) -> None:
    repo = store(tmp_path)
    repo.put("A", 0, {"a": 1})
    repo.put_all({"A": {"a": 2}, "B": {"b": 1}})
    assert [(n, r, d) for n, r, _, d in sorted(repo.list())] == [
        ("A", 2, {"a": 2, "schema_version": 1}),
        ("B", 1, {"b": 1, "schema_version": 1}),
    ]
    with pytest.raises(TypeError):  # one bad document: none of them is written
        repo.put_all({"C": {"c": 1}, "D": {"x": object()}})
    assert repo.get("C") is None


def test_list_is_newest_first_then_by_name(tmp_path: Path) -> None:
    repo = store(tmp_path)
    stamps = {"c": "2026-06-01T00:00:00Z", "a": "2026-06-01T00:00:00Z", "b": "2026-06-02T00:00:00Z"}
    for name in stamps:
        repo.put(name, 0, {"n": name})
    with sqlite3.connect(tmp_path / "app.db") as conn:
        conn.executemany(
            "UPDATE layouts SET updated_at = ? WHERE name = ?",
            [(stamp, name) for name, stamp in stamps.items()],
        )
    conn.close()
    rows = repo.list()
    assert [row[0] for row in rows] == ["b", "a", "c"]
    assert rows[0] == ("b", 1, "2026-06-02T00:00:00Z", {"n": "b", "schema_version": 1})


def test_tables_are_independent(tmp_path: Path) -> None:
    layouts, watchlists = store(tmp_path), store(tmp_path, "watchlists")
    layouts.put("Main", 0, {})
    assert watchlists.get("Main") is None
    assert watchlists.list() == []


def test_table_name_must_be_an_identifier(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="table"):
        store(tmp_path, "x; DROP TABLE drawings")


def test_migrate_keeps_v1_and_refuses_a_newer_schema() -> None:
    assert migrate({"sections": []}) == {"sections": [], "schema_version": 1}
    with pytest.raises(ValueError, match="unsupported"):
        migrate({"schema_version": 99})


def test_migrate_runs_the_steps_from_the_stored_version() -> None:
    def v1(d: dict[str, object]) -> dict[str, object]:
        return {**d, "steps": [*cast("list[str]", d.get("steps", [])), "1->2"]}

    def v2(d: dict[str, object]) -> dict[str, object]:
        return {**d, "steps": [*cast("list[str]", d.get("steps", [])), "2->3"]}

    assert migrate({}, (v1, v2)) == {"steps": ["1->2", "2->3"], "schema_version": 3}
    assert migrate({"schema_version": 2}, (v1, v2)) == {"steps": ["2->3"], "schema_version": 3}
    assert migrate({"schema_version": 3}, (v1, v2)) == {"schema_version": 3}
    for bad in (4, 0, "2"):
        with pytest.raises(ValueError, match="unsupported"):
            migrate({"schema_version": bad}, (v1, v2))


def test_a_new_kind_opens_beside_the_tables_an_older_database_has(tmp_path: Path) -> None:
    """An ``app.db`` from before the planner's scenarios: its layouts stay, and the new kind
    saves and reads back in the same file."""
    layouts = store(tmp_path)
    layouts.put("Main", 0, {"symbol": "AAA"})
    layouts.close()

    scenarios = store(tmp_path, "scenarios")
    assert scenarios.list() == []
    revision, _ = scenarios.put("Haifa", 0, {"state": {"version": 1}})
    scenarios.close()

    found = store(tmp_path, "scenarios").get("Haifa")
    assert found is not None
    assert found[:2] == (revision, {"state": {"version": 1}, "schema_version": 1})
    kept = store(tmp_path).get("Main")
    assert kept is not None
    assert kept[1]["symbol"] == "AAA"


def test_every_connection_to_app_db_shares_it_safely(tmp_path: Path) -> None:
    # Each store holds its own connection to app.db (and a leaderboard run writes from a thread):
    # a reader never waits for a writer (WAL), and a writer waits 30 s, not 5, for another (V4).
    path = tmp_path / "app.db"
    for conn in (store(tmp_path)._conn, DrawingsRepository(path)._conn):  # pyright: ignore[reportPrivateUsage]
        assert conn.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert conn.execute("PRAGMA busy_timeout").fetchone() == (30_000,)
