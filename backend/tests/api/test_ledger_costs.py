"""``/api/ledger/costs`` and the funds' fees (RM8, ADR 0238), on the synthetic E2E prices."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.errors import DataUnavailableError
from app.macro.service import CachedSeries, MacroService
from tests.api.test_ledger_decisions import account, add, held


def read(client: TestClient) -> dict[str, Any]:
    got = client.get("/api/ledger/costs")
    assert got.status_code == 200, got.text
    return got.json()


def test_an_empty_ledger(e2e_client: TestClient) -> None:
    assert read(e2e_client) == {"years": [], "funds": [], "no_fee": [], "warnings": []}


def test_the_years_the_funds_and_the_tax_beside_them(e2e_client: TestClient) -> None:
    usd, _, _ = held(e2e_client)
    add(e2e_client, usd, "dividend", "2025-05-15", symbol="SPY", amount=100, tax=25)
    add(e2e_client, usd, "fee", "2025-06-02", amount=12)
    got = read(e2e_client)
    years = {y["year"]: y for y in got["years"]}
    assert [y["year"] for y in got["years"]] == sorted(years, reverse=True)
    assert years[2024]["start"] == "2024-01-31"
    assert 20 < years[2024]["commissions"] < 30  # one of 7 dollars
    assert years[2024]["fund_fees"] == 0
    assert years[2025]["fund_fees"] > 0
    for y in years.values():
        parts = ("commissions", "conversions", "account_fees", "fund_fees", "management")
        assert y["total"] == pytest.approx(sum(y[p] for p in parts))
    assert 75 < years[2025]["income_tax"] < 100
    income = e2e_client.get("/api/ledger/income", params={"fetch": False}).json()
    for y in income["years"]:
        assert years[y["year"]]["sales_tax"] == pytest.approx(
            y["tax"] - y["refund"] + (y["surtax"] or 0)
        )
    [spy] = got["funds"]
    assert (spy["symbol"], spy["fee_pct"], spy["checked"]) == ("SPY", 0.0945, False)
    assert spy["source"].startswith("https://www.ssga.com/")
    assert spy["as_of"] == "2026-12-22"
    assert spy["yearly"] > 0
    assert got["no_fee"] == ["Pension"]


def test_the_fee_the_user_types_and_the_suggestion_back(e2e_client: TestClient) -> None:
    held(e2e_client)
    before = {y["year"]: y["fund_fees"] for y in read(e2e_client)["years"]}
    put = e2e_client.put("/api/ledger/fund-fees", json={"SPY": 0.189})
    assert put.status_code == 204, put.text
    got = read(e2e_client)
    [spy] = got["funds"]
    assert (spy["fee_pct"], spy["checked"], spy["suggested_pct"]) == (0.189, True, 0.0945)
    after = {y["year"]: y["fund_fees"] for y in got["years"]}
    assert after[2025] == pytest.approx(2 * before[2025], rel=1e-2)
    assert e2e_client.put("/api/ledger/fund-fees", json={"SPY": None}).status_code == 204
    [spy] = read(e2e_client)["funds"]
    assert (spy["fee_pct"], spy["checked"]) == (0.0945, False)
    for wrong in (-1, 25):
        got = e2e_client.put("/api/ledger/fund-fees", json={"SPY": wrong})
        assert got.status_code == 422


def test_a_fund_with_no_fee_is_not_known_and_never_0(e2e_client: TestClient) -> None:
    """A symbol the list does not have, called a fund by the user."""
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "opening_lot", "2024-02-05", symbol="AAPL", units=3, price=10)
    assert read(e2e_client)["funds"] == []
    issuer = {"AAPL": {"kind": "fund", "country": "US"}}
    assert e2e_client.put("/api/ledger/securities", json=issuer).status_code == 204
    [fund] = read(e2e_client)["funds"]
    assert (fund["fee_pct"], fund["yearly"], fund["source"]) == (None, None, None)


def test_a_fund_the_app_has_no_bars_of_is_still_a_fund(e2e_client: TestClient) -> None:
    """VOO is not in the trading universe, and its fee is in the list: suggested as an American
    fund, and a fund here also when the user confirmed a share."""
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "opening_lot", "2024-02-05", symbol="VOO", units=3, price=400)
    [suggested] = e2e_client.get("/api/ledger/income").json()["securities"]
    assert (suggested["kind"], suggested["country"], suggested["checked"]) == ("fund", "US", False)
    for _ in range(2):
        [voo] = read(e2e_client)["funds"]
        assert (voo["symbol"], voo["fee_pct"], voo["checked"]) == ("VOO", 0.03, False)
        issuer = {"VOO": {"kind": "share", "country": "US"}}
        assert e2e_client.put("/api/ledger/securities", json=issuer).status_code == 204


def test_accounts_of_balances(e2e_client: TestClient) -> None:
    """A dividend of a fund typed in one holds no unit of it; a savings account has no basket to
    type a fee in."""
    study = account(e2e_client, "Study", "study_fund", currency="ILS")
    add(e2e_client, study, "balance", "2024-02-05", amount=1000)
    add(e2e_client, study, "dividend", "2024-05-06", symbol="SPY", amount=10)
    cash = account(e2e_client, "Savings", "cash", currency="ILS")
    add(e2e_client, cash, "balance", "2024-02-05", amount=1000)
    got = read(e2e_client)
    assert [(f["symbol"], f["yearly"]) for f in got["funds"]] == [("SPY", 0)]
    assert got["no_fee"] == ["Study"]


def test_the_commissions_are_the_ones_of_decisions(e2e_client: TestClient) -> None:
    """The demo day's check, as it asks: at the real rates of the days, over a dollar account, an
    exempt one and a fund."""
    usd, _, _ = held(e2e_client)
    add(e2e_client, usd, "sell", "2025-08-04", symbol="AAPL", units=5, price=200, fee=9)
    exempt = account(e2e_client, "Provident", "investment_provident_fund", currency="ILS")
    add(e2e_client, exempt, "opening_lot", "2024-06-03", symbol="SPY", units=2, price=500, fee=3)
    lines = e2e_client.get("/api/ledger/decisions").json()["contributions"]
    taken = -sum(c["fees"] for c in lines if c["kind"] == "holding")
    paid = sum(y["commissions"] for y in read(e2e_client)["years"])
    assert paid == pytest.approx(taken, abs=0.005)
    assert paid > 60


def test_a_basket_with_a_fee_is_known(e2e_client: TestClient) -> None:
    held(e2e_client)
    fund = next(
        a["id"] for a in e2e_client.get("/api/ledger/accounts").json() if a["name"] == "Pension"
    )
    basket = {"members": [{"symbol": "SPY", "weight": 100}], "fee_balance": 0.5}
    assert e2e_client.put(f"/api/ledger/baskets/{fund}", json=basket).status_code == 204
    got = read(e2e_client)
    assert got["no_fee"] == []
    assert all(y["management"] > 0 for y in got["years"])


def test_without_the_dollars_rate_no_conversion_is_judged(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def gone(self: MacroService, series: str) -> CachedSeries:
        raise DataUnavailableError(f"no {series}")

    usd, _, _ = held(e2e_client)
    add(e2e_client, usd, "fx", "2025-03-05", amount=100, to_currency="ILS", to_amount=360)
    assert read(e2e_client)["years"][-2]["conversions"] is not None
    monkeypatch.setattr(MacroService, "get", gone)
    got = read(e2e_client)
    assert {y["conversions"] for y in got["years"]} == {None}
    assert "Conversions are left out: there is no rate to set them against" in got["warnings"]


def test_the_tax_of_interest_is_no_tax_on_sales(e2e_client: TestClient) -> None:
    """RM11's review: with no sale at all, the tax Israel is owed on interest and on a dividend
    was in the row of the sales."""
    usd = account(e2e_client, "Abroad")
    add(e2e_client, usd, "deposit", "2025-01-02", amount=10_000)
    add(e2e_client, usd, "buy", "2025-01-02", symbol="AAPL", units=10, price=100)
    add(e2e_client, usd, "interest", "2025-05-15", amount=1000, tax=50)
    add(e2e_client, usd, "dividend", "2025-05-15", symbol="AAPL", amount=100, tax=15)
    [year] = [y for y in read(e2e_client)["years"] if y["year"] == 2025]
    [taxed] = [
        y
        for y in e2e_client.get("/api/ledger/income", params={"fetch": False}).json()["years"]
        if y["year"] == 2025
    ]
    assert year["sales_tax"] == 0
    # 25% of each, some of it withheld and the rest owed.
    rate = taxed["interest"] / 1000
    assert taxed["owed"] == pytest.approx((200 + 10) * rate)
    assert year["income_tax"] == pytest.approx((250 + 25) * rate)
