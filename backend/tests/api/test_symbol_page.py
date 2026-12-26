"""WV7 (ADR 0272): what a symbol's page asks the server for: the ledger's spellings of one symbol,
what fired on it and the watchers that cover it."""

from __future__ import annotations

import time
from typing import Any, cast

from fastapi.testclient import TestClient

from app.data.alerts import AlertService
from app.storage.inbox import Inbox, Link, NewMessage
from app.tools import catalog
from tests.api.test_ledger_decisions import account, add
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)

__all__ = ["clock", "service"]  # the watchers' fixtures


def page(client: TestClient, symbol: str) -> dict[str, Any]:
    got = client.get("/api/symbol-page", params={"symbol": symbol})
    assert got.status_code == 200, got.text
    return got.json()


def test_every_spelling_of_a_symbol_in_the_ledger_and_the_theses(e2e_client: TestClient) -> None:
    broker, model = account(e2e_client, "Broker"), account(e2e_client, "Mine", kind="model")
    add(e2e_client, broker, "deposit", "2024-02-05", amount=100_000)
    for one, symbol in ((broker, "SPX"), (model, "^GSPC"), (broker, "NOTLISTED"), (broker, "SPY")):
        add(e2e_client, one, "buy", "2024-02-05", symbol=symbol, units=1, price=10)
    wrote = e2e_client.post("/api/ledger/theses/QQQ", json={"why": "Growth"})
    assert wrote.status_code == 204, wrote.text

    # What the holdings chart as one symbol is one page, by whichever name it is asked.
    charted: dict[str, set[str]] = {}
    for h in e2e_client.get("/api/ledger/holdings").json()["holdings"]:
        charted.setdefault(h["chart_symbol"], set()).add(h["symbol"])
    assert charted["^GSPC"] == {"SPX", "^GSPC"}
    for symbol, names in charted.items():
        for asked in (symbol, *names, symbol.lower()):
            got = page(e2e_client, asked)
            assert (got["symbol"], set(got["names"])) == (symbol, names)
    assert page(e2e_client, "QQQ")["names"] == ["QQQ"]  # a thesis alone
    never = page(e2e_client, "NVDA")
    assert (never["names"], never["fired"], never["fired_count"]) == ([], [], 0)


def test_what_fired_is_the_symbols_own_and_counts_all_that_is_kept(client: TestClient) -> None:
    inbox = cast("Inbox", client.app.state.inbox)  # type: ignore[attr-defined]
    assert page(client, "AAPL")["kept_from"] is None
    now = time.time()
    inbox.add(
        [
            NewMessage(kind="app", title="Oldest", created=now - 500, link=Link(symbol="AAPL")),
            NewMessage(kind="alert", title="First", created=now - 400, link=Link(symbol="AAPL")),
            NewMessage(kind="alert", title="Other", created=now - 300, link=Link(symbol="AAP")),
            NewMessage(kind="follow_up", title="Last", created=now, link=Link(symbol="AAPL")),
            NewMessage(kind="portfolio", title="No symbol", created=now, link=Link(view="x")),
        ]
    )
    got = page(client, "AAPL")
    assert [m["title"] for m in got["fired"]] == ["Last", "First"]
    assert (got["fired_count"], got["kept_from"]) == (2, now - 500)
    newest, count = inbox.of_symbol("AAPL", {"alert", "follow_up"}, limit=1)
    assert ([m.title for m in newest], count) == (["Last"], 2)


def test_a_watcher_stands_on_the_page_of_each_symbol_it_covers(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    result = _daily(e2e_client)
    clock[0] = _after_close(result, len(result.frame) - 50)
    made = _watch(e2e_client, "rearm")
    _check(service)
    rows = e2e_client.get("/api/board").json()["rows"]
    assert page(e2e_client, "AAPL")["watched"] == [r for r in rows if r["alert_id"] == made["id"]]
    assert page(e2e_client, "SPY")["watched"] == []


def test_no_claude_tool_reads_it() -> None:
    endpoints = {*catalog.ALLOWED, *(t.endpoint for t in catalog.PORTFOLIO.values())}
    assert "GET /settings" in endpoints  # as they are written
    assert "GET /symbol-page" not in endpoints
