"""Settings > Keys & privacy and About's diagnostics (DEF11, ADR 0141): the keys as set or not and
never a key (in any response, the diagnostics, the export or the log), what leaves the machine
named for every URL in the code, and the log level applied at once."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, cast

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app import privacy
from app.data.providers.alpaca_stream import WS_LOGGER
from app.main import create_app
from app.models.settings import AppSettings
from app.settings_live import NAME
from app.storage.documents import DocumentStore
from tests.api.test_data_settings import save
from tests.conftest import FIXTURES_DIR, IsolatedSettings

if TYPE_CHECKING:
    import anthropic

KEY_ID, SECRET, TIINGO, CLAUDE = "PKTESTKEYID0001", "TESTSECRET0002", "TIINGOKEY0003", "sk-ant-0004"
BOT, CHAT = "7000000009:AAHTESTTOKEN0005xxxxxxxxxxxxx", "-987650006"
BACKUP = "SENTINEL-backup-password"
SECRETS = (KEY_ID, SECRET, TIINGO, CLAUDE, BOT, CHAT, BACKUP)
APP = Path(__file__).resolve().parents[2] / "app"


@pytest.fixture
def root_level() -> Iterator[None]:
    """The loggers' levels put back after a test that changes them."""
    levels = {name: logging.getLogger(name).level for name in privacy.LOGGERS}
    yield
    for name, level in levels.items():
        logging.getLogger(name).setLevel(level)


def client_with(tmp_path: Path, **keys: SecretStr) -> TestClient:
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=FIXTURES_DIR / "universe.toml",
        fixtures_dir=FIXTURES_DIR,
        log_level="WARNING",
    )
    return TestClient(create_app(settings.model_copy(update=keys)))


@pytest.fixture
def keyed(tmp_path: Path, root_level: None) -> Iterator[TestClient]:
    """Every key set in ``.env`` (fake values a leak would show)."""
    keys = {
        "alpaca_api_key_id": SecretStr(KEY_ID),
        "alpaca_api_secret_key": SecretStr(SECRET),
        "tiingo_api_key": SecretStr(TIINGO),
        "anthropic_api_key": SecretStr(CLAUDE),
        "telegram_bot_token": SecretStr(BOT),
        "telegram_chat_id": SecretStr(CHAT),
        "backup_password": SecretStr(BACKUP),
    }
    with client_with(tmp_path, **keys) as client:
        yield client


def test_each_key_is_set_or_not_with_its_command(tmp_path: Path, root_level: None) -> None:
    with client_with(tmp_path, alpaca_api_key_id=SecretStr(KEY_ID)) as client:
        body = client.get("/api/settings/privacy").json()
    keys = {k["id"]: (k["set"], k["env"], k["command"]) for k in body["keys"]}
    assert keys == {
        # half of Alpaca's pair is not a key
        "alpaca": (
            False, ["ALPACA_API_KEY_ID", "ALPACA_API_SECRET_KEY"], r".\scripts\alpaca-keys.ps1"
        ),
        "anthropic": (False, ["ANTHROPIC_API_KEY"], "Add ANTHROPIC_API_KEY to .env"),
        "tiingo": (False, ["TIINGO_API_KEY"], "Add TIINGO_API_KEY to .env"),
        "telegram": (
            False, ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"], r".\scripts\telegram-setup.ps1"
        ),
        "backup": (False, ["BACKUP_PASSWORD"], r".\scripts\backup-password.ps1"),
    }  # fmt: skip
    assert body["env_log_level"] == "WARNING"
    hosts = {d["host"]: d["key"] for d in body["destinations"]}
    assert hosts == {
        "*.finance.yahoo.com": None,
        "data.alpaca.markets": "alpaca",
        "stream.data.alpaca.markets": "alpaca",
        "api.tiingo.com": "tiingo",
        "edge.boi.gov.il": None,
        "api.anthropic.com": "anthropic",
        "api.telegram.org": "telegram",
    }


def test_market_data_reads_the_same_keys(keyed: TestClient) -> None:
    status = keyed.get("/api/settings/status").json()["providers"]
    mine = {k["id"]: k for k in keyed.get("/api/settings/privacy").json()["keys"]}
    for p in status:
        if p["id"] != "yahoo":
            key = mine[p["id"]]
            assert (p["key"] == "set", p["command"]) == (key["set"], key["command"])


def test_every_url_in_the_code_is_a_destination() -> None:
    """A module that can call out (it imports a network client) with a URL constant the table
    does not name: the table is out of date. Other URLs are a source's citation."""
    named = {d.host for d in privacy.DESTINATIONS}
    constant = re.compile(
        r'^[A-Z0-9_]+(?:\s*:[^=\n]+)?\s*=\s*\(?\s*"(?:https|wss)://([^/"]+)', re.MULTILINE
    )
    forms = 'API_V2 = "https://a.example"\nURL: Final = "https://b.example/x"\nU = (\n    "https://c.example"'
    assert constant.findall(forms) == ["a.example", "b.example", "c.example"]
    client = re.compile(r"^\s*(?:import|from) (?:httpx2|websockets|yfinance|anthropic)\b", re.M)
    texts = {path.name: path.read_text(encoding="utf-8") for path in APP.rglob("*.py")}
    found = {
        (name, host)
        for name, text in texts.items()
        if client.search(text)
        for host in constant.findall(text)
    }
    assert {"alpaca.py", "tiingo.py", "boi.py", "halt_feed.py"} <= {name for name, _ in found}
    assert {(name, host) for name, host in found if host not in named} == set()


def test_claude_goes_to_the_named_host_whatever_the_environment_says(
    tmp_path: Path, root_level: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://proxy.example")
    with client_with(tmp_path, anthropic_api_key=SecretStr(CLAUDE)) as client:
        claude = cast("anthropic.Anthropic", client.app.state.claude)  # type: ignore[attr-defined]
        assert str(claude.base_url).rstrip("/") == privacy.ANTHROPIC_URL


def test_the_log_level_applies_at_once_and_reset_puts_env_back(
    tmp_path: Path, root_level: None
) -> None:
    with client_with(tmp_path) as client:
        assert logging.getLogger().level == logging.WARNING  # .env's
        assert save(client, privacy={"log_level": "DEBUG"}).status_code == 200
        assert {logging.getLogger(n).level for n in privacy.LOGGERS} == {logging.DEBUG}
        assert WS_LOGGER.level == logging.WARNING  # never the auth frame with its keys
        assert save(client, privacy={"log_level": "ERROR"}).status_code == 200
        assert logging.getLogger("uvicorn.access").level == logging.ERROR  # its own handler
        assert save(client, privacy={"log_level": "VERBOSE"}).status_code == 422
        revision = client.get("/api/settings").json()["revision"]
        assert client.delete(f"/api/settings?revision={revision}").status_code == 204
        assert {logging.getLogger(n).level for n in privacy.LOGGERS} == {logging.WARNING}


def test_a_saved_log_level_applies_at_start(tmp_path: Path, root_level: None) -> None:
    with client_with(tmp_path) as client:
        assert save(client, privacy={"log_level": "ERROR"}).status_code == 200
    logging.getLogger().setLevel(logging.INFO)
    with client_with(tmp_path):
        assert logging.getLogger().level == logging.ERROR


def test_a_document_from_before_reads_with_no_log_level() -> None:
    before = json.loads((FIXTURES_DIR / "def10_settings_before.json").read_text(encoding="utf-8"))
    assert "privacy" not in before
    assert AppSettings.model_validate(before).privacy.log_level is None


def test_the_diagnostics_say_which_settings_changed_and_never_a_key(keyed: TestClient) -> None:
    assert save(keyed, chart={"grid": "off"}, privacy={"log_level": "ERROR"}).status_code == 200
    d = keyed.get("/api/diagnostics").json()
    assert d["keys"] == {
        "alpaca": True,
        "anthropic": True,
        "tiingo": True,
        "telegram": True,
        "backup": True,
    }
    assert (d["app"], d["schema_version"], d["revision"], d["log_level"]) == (
        "0.1.0",
        7,
        1,
        "ERROR",
    )
    assert d["settings_readable"] is True
    assert d["changed"] == {"chart.grid": "off", "privacy.log_level": "ERROR"}
    assert d["data_dir"].endswith("data")
    assert re.fullmatch(r"3\.\d+\.\d+", d["python"])


def test_the_diagnostics_still_answer_when_the_saved_document_is_broken(keyed: TestClient) -> None:
    store = cast("DocumentStore", keyed.app.state.settings_store)  # type: ignore[attr-defined]
    store.put(NAME, 0, {"schema_version": 3, "chart": {"grid": "plaid"}})
    d = keyed.get("/api/diagnostics")
    assert d.status_code == 200
    assert (d.json()["settings_readable"], d.json()["revision"], d.json()["changed"]) == (
        False,
        1,
        {},
    )


def test_no_key_reaches_any_response_the_export_or_the_log(
    keyed: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    """Every GET with no path parameter, at DEBUG: the keys are in none of them. A stream never
    ends, so it is left out: the board's first event is ``/api/board``'s snapshot, read here."""
    caplog.set_level(logging.DEBUG)
    assert save(keyed, privacy={"log_level": "DEBUG"}).status_code == 200
    paths = keyed.get("/api/openapi.json").json()["paths"]
    routes = [
        path
        for path, ops in paths.items()
        if "get" in ops
        and "{" not in path
        and "text/event-stream" not in ops["get"]["responses"].get("200", {}).get("content", {})
    ]
    assert "/api/board" in routes
    assert {"/api/settings", "/api/settings/privacy", "/api/diagnostics"} <= set(routes)
    texts = {path: keyed.get(path).text for path in routes}
    app_db = (Path(keyed.app.state.live.env.chartlab_data_dir) / "app.db").read_bytes()  # type: ignore[attr-defined]
    for secret in SECRETS:
        assert [path for path, text in texts.items() if secret in text] == []
        assert secret not in caplog.text
        assert secret.encode() not in app_db
