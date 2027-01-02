"""QW4 (ADR 0253): ``/api/ledger/overview``, the page's headline and Holdings' numbers."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import ledger_performance
from app.errors import DataUnavailableError


def _account(client: TestClient, kind: str = "brokerage", name: str = "A") -> int:
    body = {"name": name, "currency": "ILS", "kind": kind}
    made = client.post("/api/ledger/accounts", json=body)
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _add(client: TestClient, account: int, **body: object) -> None:
    made = client.post("/api/ledger/transactions", json={"account_id": account, **body})
    assert made.status_code == 201, made.text


def _overview(client: TestClient) -> Any:
    got = client.get("/api/ledger/overview")
    assert got.status_code == 200, got.text
    return got.json()


def test_an_empty_ledger_and_an_empty_account_are_zeros(client: TestClient) -> None:
    empty = _overview(client)
    assert (empty["accounts"], empty["holdings"]) == ({}, [])
    assert empty["total"]["value"] == 0
    assert (empty["total"]["start"], empty["total"]["day"]["base"]) == (None, 0)
    a = _account(client)
    assert _overview(client)["accounts"][str(a)] == empty["total"]


def test_the_headline_is_performances_and_the_rows_add_up_to_it(client: TestClient) -> None:
    """Two accounts and a Model: the total is the first two, the weights are of it."""
    a = _account(client)
    b = _account(client, name="B")
    model = _account(client, "model", name="M")
    _add(client, a, kind="deposit", currency="USD", amount=2000, day="2026-01-26")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=101, day="2026-01-26")
    for account in (b, model):
        _add(
            client,
            account,
            kind="opening_lot",
            currency="USD",
            symbol="AAA",
            units=2,
            amount=150,
            day="2026-01-27",
        )
    got = _overview(client)
    for key, account in (("total", None), (a, a), (b, b), (model, model)):
        head = got["total"] if account is None else got["accounts"][str(key)]
        query = {} if account is None else {"account_id": account}
        whole = client.get("/api/ledger/performance", params={"benchmark": "", **query}).json()
        since = whole["periods"][0]
        assert head["value"] == pytest.approx(whole["value"][-1])
        assert head["start"] == since["start"]
        assert head["profit"] == pytest.approx(since["profit"])
        assert head["twr_pct"] == pytest.approx(100 * since["twr"])
    rows = {r["account_id"]: r for r in got["holdings"]}
    total = got["total"]
    assert rows[model]["weight_pct"] is None
    assert rows[a]["weight_pct"] == pytest.approx(100 * rows[a]["value"] / total["value"])
    assert total["gain"] == pytest.approx(rows[a]["gain"] + rows[b]["gain"])
    held = client.get("/api/ledger/holdings").json()["holdings"]
    cost = {h["account_id"]: h["cost_ils"] for h in held}
    assert rows[b]["gain"] == pytest.approx(rows[b]["value"] - cost[b])
    assert rows[b]["gain_pct"] == pytest.approx(100 * rows[b]["gain"] / cost[b])
    assert total["gain_pct"] == pytest.approx(100 * total["gain"] / (cost[a] + cost[b]))
    # The day is AAA's last session, from Performance's value at the close before it.
    [quote] = client.get("/api/quotes", params={"symbols": "AAA"}).json()
    assert rows[a]["price"] == pytest.approx(quote["last"])
    ils, usd = (
        client.get(
            "/api/ledger/performance", params={"account_id": b, "currency": c, "benchmark": ""}
        ).json()
        for c in ("ILS", "USD")
    )
    k = ils["days"].index("2026-02-20")
    made = ils["value"][k] - ils["value"][k - 1]
    assert rows[b]["day"]["amount"] == pytest.approx(made)
    assert rows[b]["day"]["base"] == pytest.approx(ils["value"][k - 1])
    rate = ils["value"][k] / usd["value"][k]
    assert rows[b]["day"]["prices"] == pytest.approx(2 * quote["change"] * rate)
    day = total["day"]
    assert day["amount"] == pytest.approx(day["prices"] + day["dollar"])
    assert day["prices"] == pytest.approx(rows[a]["day"]["prices"] + rows[b]["day"]["prices"])
    assert (total["closes_from"], total["closes_to"]) == ("2026-02-20", "2026-02-20")
    assert (total["still"], total["no_gain"]) == ([], [])


def test_a_typed_price_and_a_fund_with_no_basket_are_still(client: TestClient) -> None:
    a = _account(client)
    lot = {"kind": "opening_lot", "currency": "ILS", "units": 10, "amount": 1000}
    _add(client, a, symbol="XYZ.TA", day="2026-03-01", **lot)
    _add(client, a, symbol="NOPE.TA", day="2026-03-01", **lot)
    price = {"day": "2026-03-02", "price": 120}
    assert client.put("/api/ledger/prices/xyz.ta", json=price).status_code == 204
    fund = _account(client, "pension", "Pension")
    _add(client, fund, kind="balance", currency="ILS", amount=5000, day="2026-03-01")
    got = _overview(client)
    total = got["total"]
    assert (total["value"], total["day"]["amount"]) == (1200 + 1000 + 5000, 0)
    assert total["still"] == ["NOPE.TA", "XYZ.TA", "Pension"]
    assert (total["gain"], total["no_gain"]) == (200, ["NOPE.TA"])
    assert (total["closes_from"], total["closes_to"]) == (None, None)
    # DP1: each account's own warnings, word for word Allocation's.
    nope = "NOPE.TA: no price, counted at its cost"
    assert nope in total["warnings"]
    assert got["accounts"][str(a)]["warnings"] == total["warnings"]
    assert got["accounts"][str(fund)]["warnings"] == []
    assert total["warnings"] == client.get("/api/ledger/allocation").json()["warnings"]
    row, typed = got["holdings"]
    assert (row["price"], row["value"], row["gain"], row["day"]) == (None, 1000, None, None)
    assert (typed["price"], typed["gain"], typed["gain_pct"], typed["day"]) == (120, 200, 20, None)


def test_dollars_with_no_rate_are_refused_and_shekels_are_not(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def none(_: object) -> None:
        raise DataUnavailableError("offline")

    monkeypatch.setattr(ledger_performance, "official_usd_ils", none)
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=100, day="2026-03-01")
    # A Model's dollars are in no total, so they hide nothing but itself.
    model = _account(client, "model", name="M")
    _add(client, model, kind="deposit", currency="USD", amount=100, day="2026-03-01")
    got = _overview(client)
    assert (got["total"]["value"], list(got["accounts"])) == (100, [str(a)])
    _add(client, a, kind="deposit", currency="USD", amount=100, day="2026-03-01")
    refused = client.get("/api/ledger/overview")
    assert refused.status_code == 422
    assert "dollar rate" in refused.json()["detail"]
