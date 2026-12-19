"""XY16 (ADR 0196): the real portfolio's read tools exist for the chat and the MCP server only while
Settings > Keys & privacy's switch is on; each reads, and none changes ``app.db``."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import anyio
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mcp import Client

from app.tools import catalog, mcp_server
from app.tools.catalog import Send
from tests.api import claude_sse as sse
from tests.api.claude_sse import Claude, events, text
from tests.tools.conftest import tables
from tests.tools.test_chat import ask

#: One call of each portfolio tool.
ARGS: dict[str, dict[str, Any]] = {
    "portfolio_accounts": {},
    "portfolio_holdings": {},
    "portfolio_transactions": {},
    "portfolio_performance": {"benchmark": ""},
    "portfolio_allocation": {},
    "portfolio_risk": {},
    "portfolio_income": {},
    "portfolio_plan": {"dimension": "holding", "new_money": 1000, "account_id": 1},
}


def switch(api: TestClient, on: bool) -> None:
    document = api.get("/api/settings").json()
    settings = document["settings"]
    settings["privacy"] = {**settings.get("privacy", {}), "portfolio_tools": on}
    put = api.put("/api/settings", json={"revision": document["revision"], "settings": settings})
    assert put.status_code == 200, put.text


@pytest.fixture
def ledger(api: TestClient) -> TestClient:
    """A brokerage with shekels and AAPL bought, a note on the buy, and holding targets."""
    made = api.post(
        "/api/ledger/accounts", json={"name": "B", "currency": "ILS", "kind": "brokerage"}
    )
    assert made.status_code == 201, made.text
    account = made.json()["id"]
    for body in (
        {"kind": "deposit", "currency": "ILS", "amount": 50_000, "day": "2026-01-05"},
        {"kind": "deposit", "currency": "USD", "amount": 2_000, "day": "2026-01-05"},
        {
            "kind": "buy",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 5,
            "price": 200,
            "day": "2026-01-06",
            "note": "my private note",
        },
    ):
        added = api.post("/api/ledger/transactions", json={"account_id": account, **body})
        assert added.status_code == 201, added.text
    targets = {"weights": {"AAPL": 50, "Cash": 50}}
    assert api.put("/api/ledger/targets/holding", json=targets).status_code == 204
    return api


def _list(send: Send) -> list[str]:
    async def go() -> list[str]:
        async with Client(mcp_server.server(send)) as client:
            return [t.name for t in (await client.list_tools()).tools]

    return anyio.run(go)


def test_off_no_portfolio_tool_is_listed_or_answers(ledger: TestClient, send: Send) -> None:
    assert ARGS.keys() == catalog.PORTFOLIO.keys()
    assert _list(send) == list(catalog.TOOLS)
    with pytest.raises(catalog.InputError):
        catalog.call("portfolio_holdings", {}, send)


def test_on_every_portfolio_tool_answers_and_changes_nothing(
    ledger: TestClient, send: Send, app_db: Path
) -> None:
    switch(ledger, True)
    assert _list(send) == [*catalog.TOOLS, *catalog.PORTFOLIO]
    before = tables(app_db)
    for name, args in ARGS.items():
        result = catalog.call(name, args, send)
        assert "answer" in result, name
        assert tables(app_db) == before, f"{name} changed app.db"
    holdings = catalog.call("portfolio_holdings", {}, send)["answer"]["holdings"]
    assert [h["symbol"] for h in holdings] == ["AAPL"]
    assert "display" in holdings[0]
    txns = catalog.call("portfolio_transactions", {}, send)["answer"]
    assert not [t for t in txns if "note" in t]
    assert "my private note" not in catalog.render({"answer": txns})


def test_the_chat_sends_the_portfolio_tools_only_with_the_switch_on(ledger: TestClient) -> None:
    claude = Claude()
    cast(FastAPI, ledger.app).state.claude_async = sse.client(claude)
    claude.answer(events([text("Off.")]))
    ask(ledger, "What do I hold?")
    switch(ledger, True)
    claude.answer(events([text("On.")]))
    ask(ledger, "What do I hold?")
    off, on = (b["tools"] for b in claude.bodies)
    assert not [t for t in off if t["name"] in catalog.PORTFOLIO]
    assert {t["name"] for t in on} >= set(catalog.PORTFOLIO)
