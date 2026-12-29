"""UT5 (ADR 0192): ``/api/today`` gathers what changed after ``since`` from the other stores."""

from __future__ import annotations

import time
from collections.abc import Sequence
from datetime import date, datetime
from typing import cast

import pytest
from fastapi.testclient import TestClient

from app.models.symbols import SymbolInfo
from app.storage.decisions import Decisions
from app.storage.inbox import Inbox, NewMessage
from app.tools import catalog
from tests.api.test_agent import _proposal, _store  # pyright: ignore[reportPrivateUsage]
from tests.api.test_journal import at

EMPTY_BLOCKS = ("fired", "accounts", "journal", "proposals", "problems")


def _state(client: TestClient) -> object:
    return client.app.state  # type: ignore[attr-defined]


def test_nothing_yet_is_a_day_back_and_every_block_empty(client: TestClient) -> None:
    before = time.time()
    got = client.get("/api/today").json()
    assert before - 86_400 - 1 <= got["since"] <= got["now"] - 86_400 + 1
    for block in EMPTY_BLOCKS:
        assert got[block] == [], block
    assert got["portfolio"] == {"added": [], "imported": [], "holdings": []}


def test_the_last_session_is_new_yorks_last_close(client: TestClient) -> None:
    def last(text: str) -> str:
        at(client, datetime.fromisoformat(text))
        return client.get("/api/today").json()["session"]

    assert last("2026-11-20T20:59+00:00") == "2026-11-19"  # Friday, a minute before the close
    assert last("2026-11-20T21:00+00:00") == "2026-11-20"
    assert last("2026-11-23T01:00+00:00") == "2026-11-20"  # the weekend


def test_only_what_came_after_since_is_listed(client: TestClient) -> None:
    inbox = cast("Inbox", _state(client).inbox)  # type: ignore[attr-defined]
    now = time.time()
    inbox.add(
        [
            NewMessage(kind="alert", title="Old firing", created=now - 100),
            NewMessage(kind="alert", title="AAPL crossed 190", created=now - 30),
            NewMessage(kind="follow_up", title="AAPL follow-up", created=now - 29),
            NewMessage(kind="portfolio", title="Portfolio: a rule", created=now - 28.5),
            NewMessage(kind="backup", title="The backup failed", created=now - 28),
            NewMessage(kind="app", title="Could not save", created=now - 27),
        ]
    )
    got = client.get("/api/today", params={"since": now - 50}).json()
    assert [m["title"] for m in got["fired"]] == [
        "Portfolio: a rule",
        "AAPL follow-up",
        "AAPL crossed 190",
    ]
    assert [(p["kind"], p["text"]) for p in got["problems"]] == [("backup", "The backup failed")]
    assert got["since"] == now - 50


def test_a_firing_stays_behind_many_newer_messages(client: TestClient) -> None:
    """The bell lists its 200 newest; Today reads every message after the boundary (UT9)."""
    inbox = cast("Inbox", _state(client).inbox)  # type: ignore[attr-defined]
    now = time.time()
    notes = [
        NewMessage(kind="account", title=f"Note {i}", created=now - 50 + i * 0.1)
        for i in range(250)
    ]
    inbox.add([NewMessage(kind="alert", title="AAPL crossed 190", created=now - 60), *notes])
    got = client.get("/api/today", params={"since": now - 100}).json()
    assert [m["title"] for m in got["fired"]] == ["AAPL crossed 190"]


def test_the_journal_lists_outcomes_learnt_after_since_and_not_a_voided_decision(
    client: TestClient,
) -> None:
    decisions = cast("Decisions", _state(client).decisions)  # type: ignore[attr-defined]
    for d, side in (("a" * 12, "long"), ("b" * 12, "short"), ("c" * 12, "long")):
        decisions.append(d, "decision", 50, {"symbol": "AAPL", "side": side})
    decisions.append("a" * 12, "outcome", 150, {"code": "stop", "r": -1.0, "known_at": 140})
    decisions.append("b" * 12, "outcome", 250, {"code": "target", "r": 2.0, "known_at": 240})
    decisions.append("c" * 12, "outcome", 260, {"code": "target", "r": 2.0, "known_at": 255})
    decisions.append("c" * 12, "void", 270, {})
    (closed,) = client.get("/api/today", params={"since": 200}).json()["journal"]
    assert closed == {
        "id": "b" * 12,
        "symbol": "AAPL",
        "side": "short",
        "code": "target",
        "r": 2.0,
        "known_at": 240,
    }


def test_every_waiting_proposal_with_the_new_ones_marked(client: TestClient) -> None:
    from app.models.agent import StudySet  # noqa: PLC0415

    universe = StudySet(kind="universe")
    p1, p2, p3 = (_proposal(p, universe) for p in ("p1", "p2", "p3"))
    _store(client, p1, p2, p3.model_copy(update={"state": "dismissed"}))
    since = 1_797_242_400 + 1.5  # 2026-12-14T10:00:01.5Z: p2 is after it, p1 before
    got = client.get("/api/today", params={"since": since}).json()["proposals"]
    assert [(p["id"], p["new"]) for p in got] == [("p2", True), ("p1", False)]


def test_the_ledger_lists_transactions_typed_after_since(client: TestClient) -> None:
    account = client.post(
        "/api/ledger/accounts", json={"name": "Bank", "currency": "USD", "kind": "brokerage"}
    ).json()["id"]
    since = time.time() - 1
    client.post(
        "/api/ledger/transactions",
        json={"account_id": account, "currency": "USD", "kind": "deposit", "amount": 5000,
              "day": "2026-01-05"},
    )  # fmt: skip
    client.post(
        "/api/ledger/transactions",
        json={"account_id": account, "currency": "USD", "kind": "buy", "symbol": "AAPL",
              "units": 10, "price": 100, "day": "2026-01-06"},
    )  # fmt: skip
    portfolio = client.get("/api/today", params={"since": since}).json()["portfolio"]
    assert [t["kind"] for t in portfolio["added"]] == ["buy", "deposit"]
    (held,) = portfolio["holdings"]
    assert (held["symbol"], held["units"], held["currency"]) == ("AAPL", 10, "USD")
    later = client.get("/api/today", params={"since": time.time() + 1}).json()["portfolio"]
    assert later["added"] == []


def test_a_holding_typed_by_its_short_name_acts_on_the_chart_s_symbol(
    e2e_client: TestClient,
) -> None:
    account = e2e_client.post(
        "/api/ledger/accounts", json={"name": "Coins", "currency": "USD", "kind": "brokerage"}
    ).json()["id"]
    e2e_client.post(
        "/api/ledger/transactions",
        json={"account_id": account, "currency": "USD", "kind": "buy", "symbol": "btc",
              "units": 1, "price": 100, "day": "2026-01-06"},
    )  # fmt: skip
    (held,) = e2e_client.get("/api/today").json()["portfolio"]["holdings"]
    assert (held["symbol"], held["chart_symbol"]) == ("BTC", "BTC-USD")
    assert held["change_pct"] is not None


def test_the_watchlists_movers_and_the_calendar_on_the_e2e_data(e2e_client: TestClient) -> None:
    got = e2e_client.get("/api/today").json()
    assert got["movers"], "the E2E watchlist has daily bars"
    moves = [abs(m["change_pct"]) for m in got["movers"]]
    assert moves == sorted(moves, reverse=True)
    assert len(got["movers"]) <= 8
    # Each mover's line is its watchlist row's (FL1, ADR 0245).
    asked = {"symbols": ",".join(m["symbol"] for m in got["movers"])}
    quotes = e2e_client.get("/api/quotes", params=asked).json()
    assert [m["spark"] for m in got["movers"]] == [q["spark"] for q in quotes]
    assert all((len(m["spark"]), m["spark"][-1]) == (20, m["last"]) for m in got["movers"])
    assert isinstance(got["calendar"], list)


def test_what_is_ahead_is_the_holdings_and_the_markets_not_the_watchlists(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DH6: the next two weeks; a Model portfolio holds nothing."""

    class Day(date):
        @classmethod
        def today(cls) -> date:
            return date(2026, 11, 9)

    monkeypatch.setattr("app.api.today.date", Day)
    typed = {"currency": "USD", "kind": "buy", "units": 1, "price": 100, "day": "2026-01-06"}
    for name, kind, symbol in (("Bank", "brokerage", "AAA"), ("Idea", "model", "BBB")):
        account = {"name": name, "currency": "USD", "kind": kind}
        made = client.post("/api/ledger/accounts", json=account).json()["id"]
        row = {**typed, "account_id": made, "symbol": symbol}
        assert client.post("/api/ledger/transactions", json=row).status_code < 300
    got = client.get("/api/today").json()["upcoming"]
    assert (got["start"], got["end"]) == ("2026-11-09", "2026-11-23")
    days = [e["date"] for e in got["events"]]
    assert days == sorted(days)
    assert all("2026-11-09" <= d <= "2026-11-23" for d in days)
    own = [(e["symbol"], e["kind"], e["date"]) for e in got["events"] if e["symbol"] is not None]
    assert own == [("AAA", "dividend", "2026-11-10")]
    # The market's: the same as the calendar page's, whatever is held.
    asked = {"start": "2026-11-09", "end": "2026-11-23"}
    page = client.get("/api/calendar", params=asked).json()
    assert [e for e in got["events"] if e["symbol"] is None] == [
        e for e in page["events"] if e["symbol"] is None
    ]
    assert got["known"] == page["known"]


def test_the_held_symbols_dates_are_asked_of_the_background(client: TestClient) -> None:
    asked: list[str] = []

    class Refresher:
        def ask(self, infos: Sequence[SymbolInfo]) -> None:
            asked.extend(i.symbol for i in infos)

        def pending(self, infos: Sequence[SymbolInfo]) -> list[str]:
            return [i.symbol for i in infos]

        def stop(self) -> None: ...

    _state(client).calendar_refresher = Refresher()  # type: ignore[attr-defined]
    account = {"name": "Bank", "currency": "USD", "kind": "brokerage"}
    made = client.post("/api/ledger/accounts", json=account).json()["id"]
    row = {"account_id": made, "currency": "USD", "kind": "buy", "symbol": "AAA", "units": 1,
           "price": 100, "day": "2026-01-06"}  # fmt: skip
    client.post("/api/ledger/transactions", json=row)
    # A US ticker the universe does not have is read too; a name nothing reads is said.
    for symbol in ("ZZZT", "My fund"):
        typed = client.post("/api/ledger/transactions", json={**row, "symbol": symbol})
        assert typed.status_code == 201, typed.text
    got = client.get("/api/today").json()["upcoming"]
    assert got["pending"] == ["AAA", "ZZZT"]
    assert asked == ["AAA", "ZZZT"]
    assert got["not_covered"] == ["MY FUND"]


def test_no_claude_tool_reads_today_it_carries_the_ledger() -> None:
    """CLAUDE.md §10 (ADR 0190): the ledger reaches no Claude tool, and Today carries it."""
    assert not any("today" in str(entry) for entry in catalog.ALLOWED)


def test_a_failed_download_is_a_problem_while_data_quality_shows_it(client: TestClient) -> None:
    from app.data.backfill import BackfillQueue  # noqa: PLC0415

    queue = cast("BackfillQueue", _state(client).backfill)  # type: ignore[attr-defined]
    errors = {"AAA": {"series": "1D", "text": "HTTP 503"}}
    queue._mutate(lambda d: d.update(errors=errors))  # pyright: ignore[reportPrivateUsage]
    got = client.get("/api/today").json()["problems"]
    assert got == [{"kind": "backfill", "symbol": "AAA", "text": "1D: HTTP 503", "created": None}]
    # A series no longer wanted (1m, unmarked) is left out, as Data quality leaves it out.
    errors = {"AAA": {"series": "1m", "text": "HTTP 503"}}
    queue._mutate(lambda d: d.update(errors=errors))  # pyright: ignore[reportPrivateUsage]
    assert client.get("/api/today").json()["problems"] == []


def test_a_card_named_twice_never_refuses_the_settings() -> None:
    from app.models.settings import General  # noqa: PLC0415

    got = General.model_validate({"today": {"order": ["goals", "movers", "goals"]}}).today
    assert got.order == ["goals", "movers"]
    assert (got.hidden, got.chart, got.span) == ([], "value", "1Y")
