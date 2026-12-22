"""``/api/ledger/stress`` and ``/stand-ins`` (RM5, ADR 0232), on the synthetic E2E prices: AAPL
since 2001, SPY since 2021 and the dollar's rate since 2015."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.ledger import stress

DAY = date(2026, 11, 20)


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("app.api.ledger_allocation.israel_today", lambda: DAY)
    return e2e_client


def account(client: TestClient, name: str, kind: str = "brokerage", currency: str = "USD") -> int:
    got = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": currency, "kind": kind}
    )
    assert got.status_code == 201, got.text
    return got.json()["id"]


def add(client: TestClient, account_id: int, kind: str, **fields: Any) -> None:
    body = {"account_id": account_id, "kind": kind, "day": "2025-01-06", "currency": "USD"}
    got = client.post("/api/ledger/transactions", json=body | fields)
    assert got.status_code == 201, got.text


def held(client: TestClient) -> None:
    """A dollar account with AAPL, SPY and dollars, and a shekel one with a share and shekels."""
    usd, ils = account(client, "Broker"), account(client, "Bank", currency="ILS")
    add(client, usd, "deposit", amount=100_000)
    add(client, usd, "buy", symbol="AAPL", units=100, price=10)
    add(client, usd, "buy", symbol="SPY", units=10, price=10)
    add(client, ils, "deposit", amount=50_000, currency="ILS")
    add(client, ils, "buy", symbol="TEVA.TA", units=10, price=10, currency="ILS")


def read(client: TestClient, **params: Any) -> dict[str, Any]:
    got = client.get("/api/ledger/stress", params=params)
    assert got.status_code == 200, got.text
    return got.json()


def test_an_empty_ledger(client: TestClient) -> None:
    got = read(client, spy_pct=-20)
    assert got["total"] == 0
    assert got["starts"] is None
    assert [e["played"] for e in got["episodes"]] == [None] * len(stress.EPISODES)
    assert got["shock"] is None
    assert got["hedge"] is None
    assert got["holdings"] == []


def test_the_episodes_a_period_and_the_shocks(client: TestClient) -> None:
    held(client)
    got = read(client, spy_pct=-20, start="2024-01-01", end="2024-06-30")
    by = {e["id"]: e for e in got["episodes"]}
    assert list(by) == [e.id for e in stress.EPISODES]
    assert by["us-1973"]["played"] is None
    assert by["us-2022"]["start"] == "2021-12-31"
    assert by["us-2022"]["end"] == "2022-09-30"
    played = by["us-2022"]["played"]
    assert played["missing"] == []
    lines = {x["name"]: x for x in played["lines"]}
    assert set(lines) == {"AAPL", "SPY", "TEVA.TA", "USD cash"}
    # TEVA.TA's prices start in April 2022 and TA-125 is not in this universe: SPY at its beta.
    (part,) = lines["TEVA.TA"]["stand_ins"]
    assert (part["symbol"], part["how"], part["last"]) == ("SPY", "beta", "2022-04-18")
    assert played["stood_in"] == pytest.approx(lines["TEVA.TA"]["value"])
    assert sum(x["value"] * x["change"] for x in lines.values()) == pytest.approx(
        played["change"] * played["covered"]
    )
    assert got["total"] == pytest.approx(played["covered"])
    assert got["period"]["played"]["low_day"] <= "2024-06-30"
    assert got["shock"]["spy"] == -0.2
    assert got["worst"]["spy"] == -0.2
    assert read(client, usd_pct=-10)["worst"] is None
    alone = read(client, usd_pct=-10, together=False)["shock"]
    assert (alone["spy"], alone["dollar"]) == (0, -0.1)
    assert {x["name"]: x["change"] for x in alone["lines"]}["USD cash"] == pytest.approx(-0.1)
    assert got["hedge"]["dollars"] == pytest.approx(
        sum(lines[s]["value"] for s in ("AAPL", "SPY", "USD cash")) / got["total"]
    )
    assert {h["name"] for h in got["hedges"]} == {"AAPL", "SPY"}
    assert got["months"] >= stress.MIN_ROWS


def test_a_stand_in_of_the_users_own(client: TestClient) -> None:
    held(client)
    holdings = {h["symbol"]: h for h in read(client)["holdings"]}
    assert holdings["SPY"]["chosen"] is None
    assert holdings["SPY"]["suggested"] is None  # nothing stands for the market itself
    assert holdings["AAPL"]["suggested"] == {"symbol": "XLK", "how": "asis"}
    put = client.put("/api/ledger/stand-ins/spy", json={"symbol": "aapl", "how": "asis"})
    assert put.status_code == 204, put.text
    got = read(client)
    spy = next(h for h in got["holdings"] if h["symbol"] == "SPY")
    assert spy["chosen"] == {"symbol": "AAPL", "how": "asis"}
    assert [(p["symbol"], p["how"]) for p in spy["parts"]] == [("SPY", None), ("AAPL", "asis")]
    crisis = next(e for e in got["episodes"] if e["id"] == "us-2020")["played"]
    lines = {x["name"]: x["change"] for x in crisis["lines"]}
    assert lines["SPY"] == pytest.approx(lines["AAPL"])
    assert client.delete("/api/ledger/stand-ins/SPY").status_code == 204
    assert client.delete("/api/ledger/stand-ins/SPY").status_code == 404
    assert next(h for h in read(client)["holdings"] if h["symbol"] == "SPY")["chosen"] is None


def test_a_typed_holding_is_left_out_until_it_has_a_stand_in(client: TestClient) -> None:
    ils = account(client, "Bank", currency="ILS")
    add(client, ils, "opening_lot", symbol="MYFUND", units=10, amount=1_000, currency="ILS")
    got = read(client)
    assert [x["name"] for x in got["excluded"]] == ["MYFUND"]
    assert got["holdings"][0]["parts"] == []
    refused = client.put("/api/ledger/stand-ins/MYFUND", json={"symbol": "SPY", "how": "beta"})
    assert refused.status_code == 422
    assert "use it as it is" in refused.json()["detail"]
    client.put("/api/ledger/stand-ins/MYFUND", json={"symbol": "SPY", "how": "asis"})
    got = read(client)
    assert got["excluded"] == []
    assert got["hedge"]["dollars"] == 1  # an index in dollars, not hedged


def test_a_share_a_bank_bought_in_shekels_carries_the_dollar(client: TestClient) -> None:
    ils = account(client, "Bank", currency="ILS")
    add(client, ils, "deposit", amount=50_000, currency="ILS")
    add(client, ils, "buy", symbol="AAPL", units=10, amount=1_000, currency="ILS")
    got = read(client, usd_pct=-10, together=False)
    (line,) = got["shock"]["lines"]
    assert line["change"] < -0.09
    assert [h["name"] for h in got["hedges"]] == ["AAPL"]
    assert got["holdings"][0]["suggested"] == {"symbol": "XLK", "how": "asis"}


def test_what_is_refused(client: TestClient) -> None:
    for params, detail in (
        ({"start": "2024-01-01"}, "both its days"),
        ({"start": "2024-01-02", "end": "2024-01-01"}, "after it starts"),
        ({"start": "2024-01-02", "end": "2030-01-01"}, "not after today"),
    ):
        got = client.get("/api/ledger/stress", params=params)
        assert got.status_code == 422
        assert detail in got.json()["detail"]
    assert client.get("/api/ledger/stress", params={"spy_pct": -100}).status_code == 422
    for body, detail in (
        ({"symbol": "NOPE", "how": "asis"}, "not a symbol"),
        ({"symbol": "SPY", "how": "asis"}, "itself"),
    ):
        got = client.put("/api/ledger/stand-ins/SPY", json=body)
        assert got.status_code == 422
        assert detail in got.json()["detail"]


def test_no_claude_tool_reads_it() -> None:
    from app.tools.catalog import TOOLS  # noqa: PLC0415

    assert not [name for name, t in TOOLS.items() if "/ledger/st" in t.endpoint]
