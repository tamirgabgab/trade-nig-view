"""The MCP server reaches the local app only (XY7, ADR 0179; CLAUDE.md section 10), as
``test_alpaca_safety`` checks the market data: the catalogue, the server and the install scripts
name no host but 127.0.0.1:8000, open no socket of their own, and only the server imports the
``mcp`` package, which the app never imports."""

from __future__ import annotations

import re

from app.config import REPO_ROOT
from app.tools import http

SCANNED = (
    *sorted((REPO_ROOT / "backend" / "app" / "tools").glob("*.py")),
    REPO_ROOT / "scripts" / "install_mcp.py",
    REPO_ROOT / "scripts" / "install-mcp.ps1",
    REPO_ROOT / "scripts" / "install-mcp.sh",
)
URL = re.compile(r"\b[a-z][a-z0-9+.-]*://([a-z0-9.\[\]:-]*[a-z0-9\]])", re.IGNORECASE)
LOCAL = "127.0.0.1:8000"
#: A host written without a scheme: an IP address or localhost.
BARE = re.compile(r"\b(?:\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?|localhost(?::\d+)?)\b", re.IGNORECASE)
NETWORK = re.compile(
    r"^\s*(?:from|import)\s+(socket|httpx2?|requests|aiohttp|websockets?|ssl)\b", re.MULTILINE
)
MCP_IMPORT = re.compile(r"^\s*(?:from|import)\s+mcp(?:_types)?\b", re.MULTILINE)


def violations(text: str) -> list[str]:
    """What in ``text`` reaches past the local app (empty when nothing does)."""
    found = [f"host {h}" for h in URL.findall(text) if h != LOCAL]
    found += [f"host {h}" for h in BARE.findall(text) if h not in (LOCAL, "127.0.0.1")]
    found += [f"network import {m}" for m in NETWORK.findall(text)]
    return found


def test_the_rule_catches_another_host() -> None:
    assert violations('BASE = "http://127.0.0.1:8000/api"') == []
    assert violations('BASE = "https://api.example.com/v1"') == ["host api.example.com"]
    assert violations('BASE = "http://127.0.0.1:9000/api"') == [
        "host 127.0.0.1:9000",
        "host 127.0.0.1:9000",
    ]
    assert violations("u = 'http://localhost:8000'") == [
        "host localhost:8000",
        "host localhost:8000",
    ]
    assert violations("import socket\nimport httpx2\n") == [
        "network import socket",
        "network import httpx2",
    ]


def test_the_server_and_its_scripts_reach_the_local_app_only() -> None:
    assert len(SCANNED) >= 7  # the package's modules and the three scripts
    for path in SCANNED:
        assert path.is_file(), path
        assert violations(path.read_text("utf-8")) == [], path
    assert f"http://{LOCAL}/api" == http.BASE


def test_only_the_server_imports_mcp_and_the_app_never_does() -> None:
    app = REPO_ROOT / "backend" / "app"
    importing = {
        p.relative_to(app).as_posix()
        for p in app.rglob("*.py")
        if MCP_IMPORT.search(p.read_text("utf-8"))
    }
    assert importing == {"tools/mcp_server.py"}
    # The chat (XY9, ADR 0180) calls the catalogue in-process; the app never imports the MCP
    # server or the HTTP transport, which reach the app from outside.
    outside = re.compile(
        r"app\.tools(\.| import )(mcp_server|http)\b|from app\.tools import .*\b(mcp_server|http)\b"
    )
    for path in [app / "main.py", *(app / "api").glob("*.py"), *(app / "assistant").glob("*.py")]:
        text = path.read_text("utf-8")
        assert not outside.search(text), path
        assert "app.tools" not in text or path.name in {"chat.py"}, path


def test_no_tool_reads_a_key_or_the_env() -> None:
    for path in SCANNED:
        text = path.read_text("utf-8")
        assert not re.search(r"ALPACA|ANTHROPIC|TELEGRAM|\.env\b|api_key", text), path
