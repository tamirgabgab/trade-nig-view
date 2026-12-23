"""``/api/ledger/sales`` (RM8, ADR 0238), on the synthetic E2E prices: AAPL since 2001, SPY since
2021 and the dollar's rate since 2015."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.ledger_allocation import israel_today
from tests.api.test_ledger_decisions import account, add


def read(client: TestClient, **params: Any) -> dict[str, Any]:
    got = client.get("/api/ledger/sales", params=params)
    assert got.status_code == 200, got.text
    return got.json()


def switched(client: TestClient) -> int:
    """A dollar account that sold AAPL at a gain for SPY and some cash, then SPY at a loss."""
    usd = account(client, "Broker")
    add(client, usd, "deposit", "2024-02-05", amount=100_000)
    add(client, usd, "buy", "2024-02-05", symbol="AAPL", units=300, price=100)
    add(client, usd, "sell", "2024-03-04", symbol="AAPL", units=100, price=160, fee=10)
    add(client, usd, "buy", "2024-03-11", symbol="SPY", units=10, price=1199)
    add(client, usd, "sell", "2024-12-02", symbol="SPY", units=10, price=1000)
    return usd


def test_an_empty_ledger_and_an_unknown_account(e2e_client: TestClient) -> None:
    got = read(e2e_client)
    assert (got["index"], got["sales"], got["means"], got["habits"]) == ("SPY", [], [], [])
    assert e2e_client.get("/api/ledger/sales?account_id=9").status_code == 404


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_each_sale_against_what_it_bought(e2e_client: TestClient, currency: str) -> None:
    usd = switched(e2e_client)
    got = read(e2e_client, currency=currency)
    spy, aapl = got["sales"]  # the newest first
    assert (spy["symbol"], spy["into"], aapl["symbol"]) == ("SPY", [], "AAPL")
    assert aapl["into"] == [{"symbol": "SPY", "share": pytest.approx(11_990 / 15_990)}]
    assert not aapl["back"]
    assert [a["months"] for a in aapl["after"]] == [1, 3, 6, 12]
    assert all(a[k] is not None for a in aapl["after"] for k in ("sold", "into", "index"))
    assert {a["index"] for a in spy["after"]} == {None}  # the index itself was sold
    if currency == "USD":
        assert (aapl["amount"], aapl["fee"]) == (16_000, 10)
        assert [a["into"] for a in spy["after"]] == [0, 0, 0, 0]  # dollars that waited
        # The dividends in, as the chart's ADJ has them.
        asked = {"symbol": "AAPL", "interval": "1D", "adjusted": True, "start": "2024-03-04"}
        bars = e2e_client.get("/api/bars", params=asked).json()["bars"]
        month = [b["close"] for b in bars if b["time"] <= "2024-04-04"]
        assert aapl["after"][0]["sold"] == pytest.approx(month[-1] / month[0] - 1, abs=1e-4)
    else:
        assert aapl["amount"] > 40_000
        assert any(a["into"] != 0 for a in spy["after"])
    assert not [w for w in got["warnings"] if "comparison" in w or "index" in w]
    assert read(e2e_client, account_id=usd, currency=currency) == got


def test_the_sales_tax_adds_up_to_the_years(e2e_client: TestClient) -> None:
    """The gain adds a quarter of itself, the loss after it takes some back. Two taxable accounts
    sell in turns, over a year whose loss is carried on: each year's sales add up to its line of Tax
    by year. An exempt account's sale adds nothing."""
    switched(e2e_client)
    other = account(e2e_client, "Bank")
    add(e2e_client, other, "opening_lot", "2024-02-05", symbol="AAPL", units=900, price=150)
    for day, price in (("2024-04-08", 170), ("2024-12-09", 100), ("2025-02-10", 170)):
        add(e2e_client, other, "sell", day, symbol="AAPL", units=300, price=price)
    add(e2e_client, 1, "sell", "2025-01-06", symbol="AAPL", units=100, price=300)
    exempt = account(e2e_client, "Provident", "investment_provident_fund")
    add(e2e_client, exempt, "opening_lot", "2024-02-05", symbol="AAPL", units=9, price=10)
    add(e2e_client, exempt, "sell", "2024-05-06", symbol="AAPL", units=9, price=160)
    got = read(e2e_client)["sales"]
    tax = {(s["account_id"], s["symbol"], s["day"]): s["tax"] for s in got}
    assert tax[1, "AAPL", "2024-03-04"] > 0 > tax[1, "SPY", "2024-12-02"]
    assert tax[exempt, "AAPL", "2024-05-06"] == 0
    income = e2e_client.get("/api/ledger/income", params={"fetch": False}).json()
    lines = {y["year"]: y for y in income["years"]}
    assert lines[2024]["carried_out"] > 0
    for year, line in lines.items():
        added = sum(t for (_, _, day), t in tax.items() if day.startswith(str(year)))
        assert added == pytest.approx(line["tax"] - line["refund"], abs=0.01)
    assert lines[2025]["tax"] > 0


def test_a_mean_waits_for_ten_sales_and_leaves_out_what_was_bought_back(
    e2e_client: TestClient,
) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2022-01-03", amount=1_000_000)
    add(e2e_client, usd, "buy", "2022-01-03", symbol="AAPL", units=1000, price=100)
    day = date(2022, 2, 1)
    for k in range(10):
        add(e2e_client, usd, "sell", day.isoformat(), symbol="AAPL", units=10, price=100)
        again = "AAPL" if k == 0 else "SPY"
        add(e2e_client, usd, "buy", day.isoformat(), symbol=again, units=2, price=500)
        day += timedelta(days=60)
    got = read(e2e_client)
    assert [s["back"] for s in got["sales"]].count(True) == 1
    month = {m["against"]: m for m in got["means"] if m["months"] == 1}
    assert (month["into"]["n"], month["into"]["mean"]) == (9, None)
    assert got["min_sales"] == 10
    add(e2e_client, usd, "sell", day.isoformat(), symbol="AAPL", units=10, price=100)
    got = read(e2e_client)
    month = {m["against"]: m for m in got["means"] if m["months"] == 1}
    assert (month["into"]["n"], month["into"]["windows"]) == (10, 10)
    gaps = [s["after"][0]["into"] - s["after"][0]["sold"] for s in got["sales"] if not s["back"]]
    assert month["into"]["mean"] == pytest.approx(sum(gaps) / 10)
    assert month["into"]["low"] < month["into"]["mean"] < month["into"]["high"]
    year = {m["against"]: m for m in got["means"] if m["months"] == 12}
    assert year["index"]["windows"] == 2


def test_gains_and_losses_sold_with_and_without_december(e2e_client: TestClient) -> None:
    switched(e2e_client)
    whole, but_december = read(e2e_client)["habits"]
    assert (whole["december"], but_december["december"]) == (True, False)
    assert (whole["gains_sold"], whole["losses_sold"]) == (0, 1)  # March held AAPL alone
    assert whole["verdict"] == "few"
    assert (but_december["gains"], but_december["losses"], but_december["days"]) == (0, 0, 0)


def test_an_index_and_a_symbol_with_no_bars(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "opening_lot", "2024-02-05", symbol="NOPRICE", units=3, price=10)
    add(e2e_client, usd, "sell", "2024-03-04", symbol="NOPRICE", units=3, price=12)
    got = read(e2e_client, index="NOTHERE")
    assert got["index"] is None
    [sale] = got["sales"]
    assert {(a["sold"], a["index"]) for a in sale["after"]} == {(None, None)}
    assert got["warnings"] == [
        "No bars of the index NOTHERE",
        "No close near a day of a comparison: NOPRICE",
    ]


def test_a_model_portfolio_has_its_own_sales_and_owes_no_tax(e2e_client: TestClient) -> None:
    model = account(e2e_client, "Plan", "model")
    add(e2e_client, model, "opening_lot", "2022-02-07", symbol="AAPL", units=9, price=100)
    add(e2e_client, model, "sell", "2024-03-04", symbol="AAPL", units=9, price=160)
    [sale] = read(e2e_client, account_id=model)["sales"]
    assert (sale["symbol"], sale["tax"]) == ("AAPL", None)
    assert all(a["sold"] is not None for a in sale["after"])
    assert read(e2e_client)["sales"] == []  # never in the real total


def test_a_row_typed_ahead_brings_no_length_forward(e2e_client: TestClient) -> None:
    today = israel_today()
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "opening_lot", "2024-02-05", symbol="AAPL", units=9, price=100)
    sold = today - timedelta(days=25)
    add(e2e_client, usd, "sell", sold.isoformat(), symbol="AAPL", units=3, price=160)
    ahead = today + timedelta(days=14)
    add(e2e_client, usd, "sell", ahead.isoformat(), symbol="AAPL", units=3, price=160)
    got = read(e2e_client)
    [sale] = got["sales"]
    assert {a[k] for a in sale["after"] for k in ("sold", "into", "index")} == {None}
    assert not [w for w in got["warnings"] if "comparison" in w]
