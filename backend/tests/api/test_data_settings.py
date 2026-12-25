"""Settings > Market data and Storage (DEF5, ADR 0129): the read-only status (a key's state, never
the key), Clear the bars cache and its undo, the second backup folder's checks, and the limits a
request reads from the document at once."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.data.cache.bar_cache import BarCache
from app.main import create_app
from app.models.bars import BarFrame
from app.models.settings import AppSettings
from app.storage.documents import DocumentStore
from tests.api.conftest import E2E_DATA
from tests.api.test_planner_withdraw_study import refused
from tests.api.test_strategies import SMA_CROSS
from tests.conftest import FIXTURES_DIR, IsolatedSettings

KEY_ID, SECRET, TIINGO = "PKTESTKEYID0001", "TESTSECRET0002", "TIINGOKEY0003"


@pytest.fixture
def keyed(tmp_path: Path) -> Iterator[TestClient]:
    """Every key set in ``.env`` (fake values a leak would show)."""
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=FIXTURES_DIR / "universe.toml",
        fixtures_dir=FIXTURES_DIR,
        alpaca_api_key_id=SecretStr(KEY_ID),
        alpaca_api_secret_key=SecretStr(SECRET),
        tiingo_api_key=SecretStr(TIINGO),
    )
    with TestClient(create_app(settings)) as client:
        yield client


def save(client: TestClient, **changes: dict[str, Any]) -> Any:
    """Change sections of the stored document (``changes``: a section's fields)."""
    got = client.get("/api/settings").json()
    settings = got["settings"]
    for section, fields in changes.items():
        settings[section] = {**settings[section], **fields}
    return client.put("/api/settings", json={"revision": got["revision"], "settings": settings})


def test_the_status_says_whether_a_key_is_set_and_never_the_key(
    keyed: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    status = keyed.get("/api/settings/status")
    assert status.status_code == 200
    body = status.json()
    keys = {p["id"]: (p["key"], p["command"]) for p in body["providers"]}
    assert keys == {
        "yahoo": ("none", None),
        "alpaca": ("set", r".\scripts\alpaca-keys.ps1"),
        "tiingo": ("set", "Add TIINGO_API_KEY to .env"),
    }
    assert body["offline"] is True
    assert body["offline_forced"] is True
    assert save(keyed, market_data={"providers": ["yahoo", "alpaca"]}).status_code == 200
    seen = [
        keyed.get("/api/settings/status").text,
        keyed.get("/api/settings").text,  # what Settings exports
        keyed.get("/api/health").text,
    ]
    app_db = (Path(keyed.app.state.live.env.chartlab_data_dir) / "app.db").read_bytes()  # type: ignore[attr-defined]
    for secret in (KEY_ID, SECRET, TIINGO):
        assert all(secret not in text for text in seen)
        assert secret.encode() not in app_db
        assert secret not in caplog.text


def test_a_key_not_in_env_is_not_set(client: TestClient) -> None:
    keys = {p["id"]: p["key"] for p in client.get("/api/settings/status").json()["providers"]}
    assert keys == {"yahoo": "none", "alpaca": "not set", "tiingo": "not set"}


def test_a_new_provider_order_waits_for_a_restart(client: TestClient) -> None:
    assert save(client, market_data={"providers": ["alpaca", "yahoo"]}).status_code == 200
    status = client.get("/api/settings/status").json()
    assert status["started_providers"] == ["yahoo", "tiingo"]  # until a restart
    assert status["defaults"]["providers"] == ["yahoo", "tiingo"]  # .env's default chain


def test_the_status_gives_the_sizes_and_the_dollar_now(client: TestClient) -> None:
    status = client.get("/api/settings/status").json()
    assert status["sizes"]["app_db"] > 0
    assert status["sizes"]["bars_db"] > 0
    # No ILS=X fixture: the Bank of Israel's last rate.
    assert status["usd_ils"]["source"] == "boi"
    assert status["usd_ils"]["rate"] > 3
    assert status["can_undo_clear"] is False
    # The screen's source before it is saved (no ILS=X fixture: still the Bank of Israel's).
    assert client.get("/api/settings/status?fx_source=yahoo").json()["usd_ils"] == status["usd_ils"]
    assert client.get("/api/settings/status?fx_source=ecb").status_code == 422


def _app_tables(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    with sqlite3.connect(path) as conn:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        return {n: sorted(conn.execute(f"SELECT * FROM {n}").fetchall()) for n in names}  # noqa: S608 - the file's own table names


def test_clear_the_bars_cache_moves_bars_aside_and_undo_puts_them_back(tmp_path: Path) -> None:
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
    )
    with TestClient(create_app(settings)) as client:
        assert save(client, storage={"memory_gb": 3}).status_code == 200
        assert client.get("/api/bars", params={"symbol": "AAPL", "interval": "1D"}).is_success
        app_db = settings.chartlab_data_dir / "app.db"
        state = cast("FastAPI", client.app).state
        strategies = cast("DocumentStore", state.strategies)
        agents = cast("DocumentStore", state.agents)
        strategies.put("mine", 0, {"name": "mine"})  # a strategy and an account to keep
        agents.put("account", 0, {"definition": {"account": {}}})
        before = _app_tables(app_db)
        assert before["strategies"]
        assert before["agents"]
        cleared = client.post("/api/bars-cache/clear").json()
        assert cleared["bars"] > 1000
        assert cleared["can_undo"] is True
        assert client.get("/api/settings/status").json()["can_undo_clear"] is True
        # Strategies, accounts, settings and every other table of app.db are untouched.
        assert _app_tables(app_db) == before
        with sqlite3.connect(settings.chartlab_data_dir / "bars.db") as conn:
            assert conn.execute("SELECT COUNT(*) FROM bars").fetchone()[0] == 0
        back = client.post("/api/bars-cache/undo").json()
        assert back == {"bars": cleared["bars"], "can_undo": False}
        assert client.post("/api/bars-cache/undo").json()["bars"] == 0  # once
    # A restart drops what a clear kept aside: nothing to undo any more.
    with TestClient(create_app(settings)) as client:
        client.post("/api/bars-cache/clear")
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/bars-cache/undo").json()["bars"] == 0


def test_clear_keeps_the_bars_of_an_account_s_asset_the_universe_no_longer_has(
    tmp_path: Path,
) -> None:
    """ADR 0271: no one downloads them again, and the account is computed from them."""
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
    )
    with TestClient(create_app(settings)) as client:
        state = cast("FastAPI", client.app).state
        cache = BarCache(settings.chartlab_data_dir / "bars.db")
        for symbol in ("AAPL", "OLDX", "LEFT"):
            frame = BarFrame.from_columns([0], [1.0], [1.0], [1.0], [1.0])
            cache.store(
                symbol, "1D", frame, covered_start_ts=0, covered_end_ts=0, fetched_at=1.0,
                source="yahoo",
            )  # fmt: skip
        trend = {"symbols": ["AAPL", "OLDX"]}
        cast("DocumentStore", state.agents).put("a", 0, {"definition": {"trend": trend}})
        assert client.post("/api/bars-cache/clear").json()["bars"] == 2
        assert [s for s in ("AAPL", "OLDX", "LEFT") if len(cache.read(s, "1D"))] == ["OLDX"]


def test_the_second_backup_folder_must_be_a_writable_folder_outside_the_data(
    client: TestClient, tmp_path: Path
) -> None:
    data = Path(client.app.state.live.env.chartlab_data_dir)  # type: ignore[attr-defined]
    for folder, error in (
        ("backups", "full path"),
        (str(tmp_path / "missing"), "No such folder"),
        (str(data), "outside the data folder"),
    ):
        response = save(client, storage={"backup_dir": folder})
        assert response.status_code == 422, folder
        assert error in response.json()["detail"]
    good = tmp_path / "usb"
    good.mkdir()
    assert save(client, storage={"backup_dir": str(good)}).status_code == 200
    assert list(good.iterdir()) == []  # the write test left nothing behind
    good.rmdir()  # unplugged: other changes still save, the folder unchanged
    assert save(client, storage={"keep_daily": 9}).status_code == 200


def test_the_memory_limit_is_read_at_once(e2e_client: TestClient) -> None:
    # 5,000 worlds of 100 years: about 2.7 GB (test_planner_withdraw_study).
    assert "2 GB at most" in refused(e2e_client, "/simulate", runs=5000, months=1200)
    assert save(e2e_client, storage={"memory_gb": 0.5}).status_code == 200
    assert "0.5 GB at most" in refused(e2e_client, "/simulate", runs=5000, months=1200)


def test_the_limits_are_checked_at_the_api(client: TestClient) -> None:
    for fields in ({"memory_gb": 0.1}, {"history_bars": 10}, {"keep_daily": 0}):
        assert save(client, storage=fields).status_code == 422, fields
    assert save(client, market_data={"providers": ["yahoo", "yahoo"]}).status_code == 422
    assert AppSettings().storage.history_bars == 250_000


def test_a_run_records_its_history_limit_and_a_saved_one_keeps_250000(api: TestClient) -> None:
    run = {"symbol": "AAPL", "strategy": SMA_CROSS}
    saved = api.post("/api/backtest", json=run).json()
    assert saved["history_limit"] == 250_000
    small = api.post("/api/backtest", json={**run, "history_limit": 50_000}).json()
    assert small["history_limit"] == 50_000
    assert api.post("/api/backtest", json={**run, "history_limit": 10}).status_code == 422


def test_a_document_from_before_def5_reads_and_imports_with_the_defaults(
    client: TestClient,
) -> None:
    """No structural change (DEF5 kept SCHEMA_VERSION 3): the new sections and fields are optional,
    so a saved document and an exported file from before DEF5 take today's behaviour."""
    old = AppSettings().model_dump(mode="json")
    del old["market_data"], old["storage"]
    old["currency"] = {"shekel": "ILS", "dollar": "$", "place": "before"}
    saved = client.put("/api/settings", json={"revision": 0, "settings": old})
    assert saved.status_code == 200, saved.text
    got = client.get("/api/settings").json()["settings"]
    defaults = AppSettings().model_dump(mode="json")
    assert got["market_data"] == defaults["market_data"]
    assert got["storage"] == defaults["storage"]
    assert got["currency"] == {**defaults["currency"], "shekel": "ILS"}
