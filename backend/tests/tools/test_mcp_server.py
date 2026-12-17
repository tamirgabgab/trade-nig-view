"""The MCP server (XY7, ADR 0179) through the protocol, with the official package's in-process
client: it lists exactly the catalogue, answers a call with the catalogue's text, and says in one
line that ChartLab is not running (a real refused connection on a closed loopback port)."""

from __future__ import annotations

import json
import os
import re
import socket
import sys
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import anyio
import mcp_types as types
import pytest
from mcp import Client, StdioServerParameters

from app.config import REPO_ROOT
from app.tools import catalog, http, mcp_server
from app.tools.catalog import Send
from app.tools.http import NOT_RUNNING, sender
from tests.tools.conftest import ARGS


def _list(send: Send) -> list[types.Tool]:
    async def go() -> list[types.Tool]:
        async with Client(mcp_server.server(send)) as client:
            return (await client.list_tools()).tools

    return anyio.run(go)


def _call(send: Send, name: str, arguments: dict[str, Any]) -> types.CallToolResult:
    async def go() -> types.CallToolResult:
        async with Client(mcp_server.server(send)) as client:
            return await client.call_tool(name, arguments)

    return anyio.run(go)


def _text(result: types.CallToolResult) -> str:
    [content] = result.content
    assert isinstance(content, types.TextContent)
    return content.text


def test_the_server_lists_exactly_the_catalogue(send: Send) -> None:
    listed = _list(send)
    assert [t.name for t in listed] == list(catalog.TOOLS)
    for tool in listed:
        entry = catalog.TOOLS[tool.name]
        assert tool.description == entry.description
        assert tool.input_schema == entry.schema()
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


def test_a_call_answers_with_the_catalogues_text(send: Send) -> None:
    for name in ("quotes", "learn_pages", "backtest_run"):
        result = _call(send, name, ARGS[name])
        assert not result.is_error, _text(result)
        assert json.loads(_text(result)) == catalog.call(name, ARGS[name], send)


def test_a_wrong_input_or_a_refusal_is_one_line_marked_as_an_error(send: Send) -> None:
    wrong = _call(send, "bars", {"symbol": "AAPL", "limit": 9999})
    assert wrong.is_error
    assert _text(wrong).startswith("bars: limit: Input should be less than or equal to 500")
    refused = _call(send, "bars", {"symbol": "NOPE"})
    assert refused.is_error
    assert _text(refused).startswith("ChartLab refused it: ")
    unknown = _call(send, "place_order", {})
    assert unknown.is_error
    assert "\n" not in _text(unknown)


def _closed_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_one_line_when_chartlab_is_not_running() -> None:
    down = sender(f"http://127.0.0.1:{_closed_port()}/api")
    with pytest.raises(catalog.NotRunningError):
        down("GET", "/watchlists", None)
    result = _call(down, "watchlists", {})
    assert result.is_error
    assert _text(result) == NOT_RUNNING
    assert "\n" not in NOT_RUNNING


@pytest.fixture
def refusing() -> Iterator[str]:
    """A loopback server that answers every request with an RFC 9457 problem."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = json.dumps({"title": "Not Found", "detail": "No symbol NOPE"}).encode()
            self.send_response(404)
            self.send_header("Content-Type", "application/problem+json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/api"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_a_problem_over_http_is_its_title_and_detail(refusing: str) -> None:
    result = _call(sender(refusing), "bars", {"symbol": "NOPE"})
    assert result.is_error
    assert _text(result) == "ChartLab refused it: Not Found: No symbol NOPE"


def test_the_server_speaks_stdio_only() -> None:
    """No network listener: no HTTP transport or web server is imported."""
    source = (REPO_ROOT / "backend" / "app" / "tools" / "mcp_server.py").read_text("utf-8")
    imports = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", source, re.MULTILINE)
    assert "mcp.server.stdio" in imports
    for name in imports:
        if name.startswith("mcp"):  # the package's transports other than stdio
            assert not re.search(r"sse|streamable|http", name), name
        assert name.split(".")[0] not in {"uvicorn", "starlette", "fastapi", "socket"}, name


def test_the_module_serves_the_catalogue_over_stdio() -> None:
    """``python -m app.tools.mcp_server`` as Claude Desktop starts it: a real process on stdio."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.tools.mcp_server"],
        cwd=REPO_ROOT / "backend",
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "backend")},
    )

    async def go() -> list[str]:
        async with Client(params) as client:
            return [t.name for t in (await client.list_tools()).tools]

    assert anyio.run(go) == list(catalog.TOOLS)


@pytest.fixture
def slow() -> Iterator[str]:
    """A loopback server that answers after a second."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            time.sleep(1)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, format: str, *args: Any) -> None:
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}/api"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_a_slow_answer_is_one_line(slow: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(http, "TIMEOUT_S", 0.2)
    result = _call(sender(slow), "watchlists", {})
    assert result.is_error
    assert _text(result) == http.TIMED_OUT


def test_an_answer_it_cannot_read_is_one_line() -> None:
    def broken(method: str, url: str, body: Any) -> tuple[int, Any]:
        raise ValueError("Expecting value:\nline 1 column 1 (char 0)")

    result = _call(broken, "watchlists", {})
    assert result.is_error
    assert _text(result) == (
        "ChartLab's answer could not be read "
        "(ValueError: Expecting value: line 1 column 1 (char 0))"
    )
