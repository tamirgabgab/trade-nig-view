"""The tool catalogue's tests (XY7, ADR 0178): the e2e universe with something in every store a
tool reads (two alerts, a journal decision, a saved backtest run, a paper account), and the
catalogue's ``Send`` routed to the app's own ``TestClient`` (no socket)."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import agents as agents_api
from app.data.bar_service import BarService
from app.models.bars import Interval
from app.storage.documents import SCHEMA_VERSION, DocumentStore
from app.tools.catalog import Send
from tests.api.conftest import e2e_client  # noqa: F401  # pyright: ignore[reportUnusedImport] - the e2e universe
from tests.api.test_journal import record
from tests.api.test_strategies import SMA_CROSS
from tests.api.test_watchers import PRICE

#: 11:12:30 in New York on the e2e data's last day (as the skills' tests), and 10:00 that morning.
NOW = datetime(2026, 11, 20, 16, 12, 30, tzinfo=UTC)
MORNING = datetime(2026, 11, 20, 15, 0, 0, tzinfo=UTC)
MODEL = "Position — v1 · long+short"

#: One call of each tool. A tool added to the catalogue without one fails ``test_every_tool``.
ARGS: dict[str, dict[str, Any]] = {
    "watchlists": {},
    "quotes": {"symbols": ["AAPL", "MSFT"]},
    "bars": {"symbol": "AAPL", "limit": 5},
    "indicator": {"symbol": "AAPL", "id": "sma", "limit": 5},
    "backtest_runs": {},
    "backtest_run": {"run_id": 1, "limit": 3},
    "journal": {},
    "alerts": {},
    "screen_fields": {"symbols": ["AAPL", "MSFT"], "fields": ["price", "change_pct", "atr_pct"]},
    "calendar": {"start": "2026-11-01", "end": "2026-12-31"},
    "news": {"symbol": "AAPL"},
    "paper_accounts": {},
    "learn_pages": {},
    "learn_page": {"slug": "rsi"},
}


@pytest.fixture
def app_db(tmp_path: Path) -> Path:
    """The e2e app's ``app.db`` (``e2e_client``'s data directory)."""
    path = tmp_path / "data" / "app.db"
    assert path.is_file()
    return path


def tables(path: Path) -> dict[str, list[str]]:
    """Every table's rows (sorted): ``app.db``'s content, whatever the file's bytes."""
    con = sqlite3.connect(path)
    try:
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        rows = (con.execute(f'SELECT * FROM "{n}"') for n in names)  # noqa: S608 - its own names
        return {n: sorted(map(repr, r)) for n, r in zip(names, rows, strict=True)}
    finally:
        con.close()


@pytest.fixture
def api(e2e_client: TestClient) -> TestClient:  # noqa: F811 - the imported fixture
    """The app with two alerts, two journal decisions (one closed by now, its outcome not yet
    joined; one open), a saved backtest run and a paper account."""
    app = cast(FastAPI, e2e_client.app)
    app.dependency_overrides[agents_api.clock] = lambda: MORNING
    service = cast(BarService, app.state.bar_service)
    service.history(service.resolve("AAPL"), Interval.MIN1)  # the cache a fresh price reads
    for alert in (PRICE, {**PRICE, "title": "Above 1", "rule": {"kind": "price", "level": 1}}):
        assert e2e_client.post("/api/alerts", json=alert).status_code == 201
    record(e2e_client)  # 60 one-minute bars: closed by NOW
    app.dependency_overrides[agents_api.clock] = lambda: NOW
    record(e2e_client)
    run = e2e_client.post("/api/backtest", json={"symbol": "AAPL", "strategy": SMA_CROSS})
    assert run.status_code == 200, run.text
    assert [r["id"] for r in e2e_client.get("/api/backtest/runs").json()] == [1]
    model: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "strategy": SMA_CROSS,
        "model": {"data_until": "2026-06-01", "symbols": ["AAPL", "SPY", "MSFT"]},
    }
    cast(DocumentStore, app.state.strategies).put(MODEL, 0, model)
    opened = e2e_client.post("/api/accounts", json={"profile": "position", "model": MODEL})
    assert opened.status_code == 200, opened.text
    return e2e_client


@pytest.fixture
def send(api: TestClient) -> Send:
    def through(method: str, url: str, body: Mapping[str, Any] | None) -> tuple[int, Any]:
        response = api.request(method, "/api" + url, json=body)
        return response.status_code, response.json() if response.content else None

    return through
