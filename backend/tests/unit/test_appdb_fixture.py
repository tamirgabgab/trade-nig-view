"""Every committed ``app.db`` fixture opens with the current code, and the code's schema is the
newest fixture's (AB3, ADR 0176). A round that changes the schema bumps ``VERSION`` with its
migration and adds ``app-v<VERSION>.db`` (``scripts/make_appdb_fixture.py``); the old ones stay."""

from __future__ import annotations

import base64
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.storage.backup import backups
from app.storage.documents import DocumentStore
from app.storage.schema import VERSION, file_version
from tests.conftest import FIXTURES_DIR

APPDB = FIXTURES_DIR / "appdb"
FIXTURES = sorted(APPDB.glob("app-v*.db"))


def _schema(path: Path) -> set[tuple[str, str]]:
    """Every table, index and trigger, by type and name."""
    with closing(sqlite3.connect(path)) as conn:
        rows = conn.execute(
            "SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall()
    return {(str(t), str(n)) for t, n in rows}


def _rows(path: Path) -> dict[str, list[tuple[object, ...]]]:
    """Every table's rows but ``schema_log``'s, which each open writes."""
    with closing(sqlite3.connect(path)) as conn:
        tables = [t for kind, t in _schema(path) if kind == "table" and t != "schema_log"]
        return {t: conn.execute(f'SELECT * FROM "{t}"').fetchall() for t in tables}  # noqa: S608


@pytest.fixture
def opened(
    settings: Settings, request: pytest.FixtureRequest
) -> Iterator[tuple[TestClient, Path, Path]]:
    """The app on a copy of a fixture: (client, the copy, the fixture)."""
    fixture: Path = request.param
    data = settings.chartlab_data_dir
    data.mkdir(parents=True)
    shutil.copyfile(fixture, data / "app.db")  # never the committed file: WAL writes beside it
    with TestClient(create_app(settings)) as client:
        yield client, data / "app.db", fixture


def test_there_is_a_fixture_of_the_codes_version() -> None:
    assert APPDB / f"app-v{VERSION}.db" in FIXTURES


@pytest.mark.parametrize("opened", FIXTURES, indirect=True, ids=lambda p: p.name)
def test_an_old_fixture_opens_and_every_table_reads(opened: tuple[TestClient, Path, Path]) -> None:
    client, copy, fixture = opened
    assert file_version(copy) == VERSION
    before, after = _rows(fixture), _rows(copy)
    assert all(before.values()), [t for t, rows in before.items() if not rows]  # data everywhere
    assert {t: after[t] for t in before} == before  # nothing lost or changed by the open
    state = cast("dict[str, object]", vars(cast("FastAPI", client.app).state)["_state"])
    stores = [s for s in state.values() if isinstance(s, DocumentStore)]
    for store in stores:  # every document, through its store's own upgrade steps
        assert store.list() is not None
    urls = ("/api/watchlists", "/api/layouts/Synthetic", "/api/drawings/AAA", "/api/settings")
    ledger = ("holdings", "transactions", "baskets", "prices", "performance")
    for url in (*urls, *(f"/api/ledger/{name}" for name in ledger)):
        assert client.get(url).status_code == 200, url


@pytest.mark.parametrize("opened", [APPDB / "app-v11.db"], indirect=True, ids=lambda p: p.name)
def test_lk7s_watcher_and_screen_read_back(opened: tuple[TestClient, Path, Path]) -> None:
    """A stored alert the code cannot read is dropped: every new field of the rule is still here."""
    client = opened[0]
    (alert,) = client.get("/api/alerts").json()["alerts"]
    assert alert["rule"]["hold_bars"] == 3
    at_least, score = alert["rule"]["filters"]["groups"]
    assert (at_least["op"], at_least["k"], at_least["rows"][0]["until"]) == ("at_least", 1, 35)
    assert (score["op"], score["threshold"]) == ("score", 1.5)
    assert [r["weight"] for r in score["rows"]] == [2, -0.5]
    (screen,) = client.get("/api/screens").json()["screens"]
    assert screen["filters"] == alert["rule"]["filters"]


@pytest.mark.parametrize("opened", [APPDB / "app-v16.db"], indirect=True, ids=lambda p: p.name)
def test_lk14s_machine_reads_back(opened: tuple[TestClient, Path, Path]) -> None:
    alerts = opened[0].get("/api/alerts").json()["alerts"]
    (machine,) = [a["rule"]["machine"] for a in alerts if "machine" in a["rule"]]
    above, higher = machine["states"]
    assert (above["name"], above["limit"], above["after"], above["ring"]) == (
        "Above", 10, "Idle", False
    )  # fmt: skip
    assert above["moves"] == [{"when": "close > @level", "to": "Higher"}]
    assert above["remember"] == [{"name": "level", "expr": "highest(high, 5)"}]
    assert (higher["ring"], machine["cancel"]) == (True, "close < @entry_low")


@pytest.mark.parametrize("opened", [APPDB / "app-v19.db"], indirect=True, ids=lambda p: p.name)
def test_ui2s_edited_row_is_known_as_its_file_gave_it(
    opened: tuple[TestClient, Path, Path],
) -> None:
    client = opened[0]
    row = client.get("/api/ledger/transactions").json()[0]
    assert (row["as_imported"]["amount"], row["amount"]) == (20, 21)
    mapping = client.get("/api/ledger/mappings").json()["Synthetic"]
    csv = b"day,kind,symbol,units,amount\n2026-01-06,buy,AAA,2,20\n"
    body = {"account_id": row["account_id"], "file_name": "synthetic.csv", "mapping": mapping}
    body["content"] = base64.b64encode(csv).decode()
    preview = client.post("/api/ledger/import/preview", json=body).json()
    assert [r["known"] for r in preview["rows"]] == [True]


@pytest.mark.parametrize("opened", FIXTURES[-1:], indirect=True, ids=lambda p: p.name)
def test_a_new_file_has_the_newest_fixtures_schema(
    opened: tuple[TestClient, Path, Path], settings: Settings, tmp_path: Path
) -> None:
    """A table, column, index or trigger added with no new version (and no new fixture) fails."""
    _, copy, _ = opened
    fresh = settings.model_copy(update={"chartlab_data_dir": tmp_path / "fresh"})
    with TestClient(create_app(fresh)):
        pass
    assert _layout(tmp_path / "fresh" / "app.db") == _layout(copy)


def _layout(path: Path) -> dict[str, object]:
    """Each table's columns (name, type, not null, default, key) and each index's and trigger's
    SQL: a column added to a store's ``CREATE TABLE`` with no migration differs here. Not the
    tables' SQL, which an ``ALTER TABLE ADD COLUMN`` rewrites."""
    out: dict[str, object] = {}
    with closing(sqlite3.connect(path)) as conn:
        for kind, name, sql in conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ):
            if kind == "table":
                columns = conn.execute(f'PRAGMA table_xinfo("{name}")').fetchall()
                out[f"table {name}"] = sorted(tuple(c[1:]) for c in columns)
            else:
                out[f"{kind} {name}"] = sql
    return out


@pytest.mark.parametrize("opened", FIXTURES[:1], indirect=True, ids=lambda p: p.name)
def test_the_app_db_of_before_ab3_is_stamped_and_opens(
    opened: tuple[TestClient, Path, Path], settings: Settings, tmp_path: Path
) -> None:
    """Today's ``app.db`` on the user's machine: version 0 and no ``schema_log``."""
    _, _, fixture = opened
    data = tmp_path / "before"
    data.mkdir()
    shutil.copyfile(fixture, data / "app.db")
    with closing(sqlite3.connect(data / "app.db")) as conn, conn:
        conn.execute("DROP TABLE schema_log")
        conn.execute("PRAGMA user_version = 0")
    before = _rows(data / "app.db")
    with TestClient(create_app(settings.model_copy(update={"chartlab_data_dir": data}))):
        pass
    assert file_version(data / "app.db") == VERSION
    assert {t: rows for t, rows in _rows(data / "app.db").items() if t in before} == before
    # Stamped 1 with no backup (the user's choice); only the upgrade past 1 backs it up first.
    folder = data / "backups"
    upgrades = [b.upgrade for b in backups(folder)] if folder.exists() else []
    assert upgrades == ([(1, VERSION)] if VERSION > 1 else [])
