"""The API answers its own machine only: a Host and an Origin check (V4-1, ADR 0056)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings

CODE = "def signals(bars, params, ind):\n    return {}\n"


def test_a_request_for_another_host_name_is_refused(client: TestClient) -> None:
    # DNS rebinding: a page at evil.example whose name now points at 127.0.0.1.
    r = client.get("/api/health", headers={"host": "evil.example:8000"})
    assert r.status_code == 400
    assert r.json()["code"] == "invalid_host"


@pytest.mark.parametrize("host", ['a"b.evil.example:8000', "evil.example:99999", "[::1", ""])
def test_a_host_header_starlette_cannot_parse_is_refused(client: TestClient, host: str) -> None:
    # Starlette reads such a Host as the server's own address (127.0.0.1): fail closed (V4).
    r = client.get("/api/health", headers={"host": host})
    assert r.status_code == 400


def test_a_rebound_page_cannot_save_a_python_strategy(api: TestClient, tmp_path: Path) -> None:
    body = {"module": "planted", "code": CODE, "confirmed": True}
    r = api.post("/api/strategies/python", json=body, headers={"host": "evil.example:8000"})
    assert r.status_code == 400
    assert not (tmp_path / "strategies" / "planted.py").exists()


@pytest.mark.parametrize(
    "origin",
    [
        "http://evil.example",
        "http://evil.example:5173",
        "null",
        "http://[::1",  # unparseable: was a 500
        "http://localhost:99999",
        "http://localhost:8888",  # another local server's page: was let through (port unchecked)
    ],
)
def test_a_change_from_another_sites_page_is_refused(client: TestClient, origin: str) -> None:
    # A body-less POST needs no CORS preflight: only the Origin tells it apart.
    r = client.post("/api/leaderboard/day/stop", headers={"origin": origin})
    assert r.status_code == 403
    assert r.json()["code"] == "foreign_origin"


@pytest.mark.parametrize(
    "headers",
    [
        {"origin": "http://localhost:5173"},
        {"origin": "http://127.0.0.1:5173"},
        {"origin": "http://[::1]:5173"},
        {"origin": "http://testserver"},  # the backend's own page (/api/docs)
        {},
    ],
)
def test_the_apps_own_page_and_local_tools_get_through(
    client: TestClient, headers: dict[str, str]
) -> None:
    r = client.post("/api/leaderboard/day/stop", headers=headers)
    assert r.status_code not in (400, 403)
    assert client.get("/api/health", headers={"host": "127.0.0.1:8000"}).status_code == 200
    assert client.get("/api/health", headers={"host": "localhost:8000"}).status_code == 200
    assert client.get("/api/health", headers={"host": "[::1]:8000"}).status_code == 200


def test_only_this_machines_names_are_allowed_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CHARTLAB_ALLOWED_HOSTS", raising=False)
    assert Settings(_env_file=None).chartlab_allowed_hosts == ["localhost", "127.0.0.1", "::1"]  # pyright: ignore[reportCallIssue]


def test_the_test_settings_read_the_hosts_as_env_writes_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.conftest import IsolatedSettings  # noqa: PLC0415 - the class under test

    monkeypatch.setenv("CHARTLAB_ALLOWED_HOSTS", "localhost,127.0.0.1")
    assert IsolatedSettings().chartlab_allowed_hosts == ["localhost", "127.0.0.1"]


def test_every_answer_tells_the_browser_what_a_page_may_do(client: TestClient) -> None:
    """DH1 (ADR 0291): a JSON answer, a refusal and Swagger's page, the one that names hosts."""
    refused = client.get("/api/health", headers={"host": "evil.example"})
    assert refused.status_code == 400
    for r in (client.get("/api/health"), client.get("/api/none"), refused):
        policy = r.headers["content-security-policy"]
        assert "default-src 'self'" in policy
        assert "frame-ancestors 'none'" in policy
        assert "unsafe" not in policy.replace("style-src-attr 'unsafe-inline';", "")
        assert "http" not in policy
        assert r.headers["x-frame-options"] == "DENY"
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["referrer-policy"] == "no-referrer"
    docs = client.get("/api/docs").headers["content-security-policy"]
    assert "cdn.jsdelivr.net" in docs
    assert "frame-ancestors 'none'" in docs
