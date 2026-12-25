"""``/api/ledger/decisions`` (RM7, ADR 0234), on the synthetic E2E prices: AAPL since 2001, SPY
since 2021 and the dollar's rate since 2015."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.ledger_allocation import israel_today
from app.errors import DataUnavailableError
from app.macro.service import CachedSeries, MacroService
from app.planner.data import USD_ILS_BOI


def account(client: TestClient, name: str, kind: str = "brokerage", currency: str = "USD") -> int:
    got = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": currency, "kind": kind}
    )
    assert got.status_code == 201, got.text
    return got.json()["id"]


def add(client: TestClient, account_id: int, kind: str, day: str, **fields: Any) -> None:
    body = {"account_id": account_id, "kind": kind, "day": day, "currency": "USD"}
    got = client.post("/api/ledger/transactions", json=body | fields)
    assert got.status_code == 201, got.text


def read(client: TestClient, **params: Any) -> dict[str, Any]:
    got = client.get("/api/ledger/decisions", params=params)
    assert got.status_code == 200, got.text
    return got.json()


def held(client: TestClient) -> tuple[int, int, int]:
    """A dollar account that sold AAPL for SPY, an exempt shekel one with a share, and a pension."""
    usd = account(client, "Broker")
    ils = account(client, "Bank", "investment_provident_fund", "ILS")
    fund = account(client, "Pension", "pension", "ILS")
    add(client, usd, "deposit", "2024-02-05", amount=100_000)
    add(client, usd, "buy", "2024-02-05", symbol="AAPL", units=300, price=150, fee=7)
    add(client, usd, "sell", "2025-03-03", symbol="AAPL", units=200, price=160, fee=7)
    add(client, usd, "buy", "2025-03-03", symbol="SPY", units=50, price=500, fee=7)
    add(client, usd, "tax", "2025-03-04", amount=400)
    add(client, ils, "deposit", "2024-06-03", amount=50_000, currency="ILS")
    add(client, ils, "buy", "2024-06-03", symbol="TEVA.TA", units=10, price=10, currency="ILS")
    add(client, fund, "balance", "2024-01-31", amount=80_000, currency="ILS")
    add(client, fund, "deposit", "2024-08-01", amount=5_000, currency="ILS")
    add(client, fund, "balance", "2025-06-30", amount=95_000, currency="ILS")
    return usd, ils, fund


def test_an_empty_ledger(e2e_client: TestClient) -> None:
    got = read(e2e_client)
    assert got["days"] == []
    assert got["to_index"] is None
    assert got["evidence_untouched"]["months"] == 0
    assert e2e_client.get("/api/ledger/decisions?account_id=9").status_code == 404


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_the_profit_is_performances_and_the_lines_add_up_to_it(
    e2e_client: TestClient, currency: str
) -> None:
    held(e2e_client)
    whole = e2e_client.get("/api/ledger/performance", params={"currency": currency}).json()
    for period, name in (("all", "Since start"), ("ytd", "Year to date"), ("year", "1 year")):
        got = read(e2e_client, currency=currency, period=period)
        want = next(p for p in whole["periods"] if p["name"] == name)
        assert got["profit"] == pytest.approx(want["profit"])
        assert sum(c["total"] for c in got["contributions"]) == pytest.approx(want["profit"])
        assert got["days"][0] == want["start"]
    kinds = {c["kind"] for c in read(e2e_client, currency=currency)["contributions"]}
    assert kinds == {"holding", "fund", "cash", "costs"}


STEPS = ("put_in", "prices", "dollar", "dividends", "interest", "fees", "tax")


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_the_way_ends_at_the_value_and_goes_on_to_what_a_sale_leaves(
    e2e_client: TestClient, currency: str
) -> None:
    usd, _, fund = held(e2e_client)
    add(e2e_client, usd, "buy", "2024-03-04", symbol="SPY", units=400, price=50)  # a gain waits
    add(e2e_client, usd, "dividend", "2025-05-05", symbol="SPY", amount=80, tax=20)
    sold = e2e_client.get("/api/ledger/if-sold").json()
    value = e2e_client.get("/api/ledger/performance", params={"currency": currency}).json()["value"]
    for asked in ({}, {"period": "ytd"}, {"start": "2025-01-01"}):
        got = read(e2e_client, currency=currency, **asked)
        way = got["way"]
        assert way["start"] + sum(way[k] or 0 for k in STEPS) == pytest.approx(way["value"])
        assert way["value"] == pytest.approx(value[-1])
        assert way["value"] - way["start"] - way["put_in"] == pytest.approx(got["profit"])
        assert (way["start"] == 0) == (not asked)
        # The tax waiting is today's whatever the period, and Net worth's own.
        view = way["value"] / sold["value"]
        assert way["sale_tax"] == pytest.approx(-sold["tax"] * view)
        assert way["sale_fees"] == pytest.approx(-sold["fees"] * view)
        assert way["value"] + way["sale_tax"] + way["sale_fees"] == pytest.approx(
            sold["after_tax"] * view
        )
    assert sold["tax"] > 0
    # Without the funds the same tax waits: none of it is theirs.
    alone = read(e2e_client, currency=currency, funds=False)["way"]
    assert alone["sale_tax"] == pytest.approx(way["sale_tax"])
    assert alone["value"] < way["value"]
    # An account alone: its tax depends on the others' losses, so none is said.
    for one in (usd, fund):
        alone = read(e2e_client, currency=currency, account_id=one)["way"]
        assert alone["sale_tax"] is None
        assert alone["sale_fees"] is None
    assert read(e2e_client, account_id=fund)["way"]["fees"] == 0


def test_losses_leave_no_tax_and_an_unknown_cost_is_said(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2024-02-05", amount=100_000)
    add(e2e_client, usd, "buy", "2024-02-05", symbol="AAPL", units=100, price=900)
    assert e2e_client.get("/api/ledger/if-sold").json()["tax"] <= 0
    assert read(e2e_client)["way"]["sale_tax"] == 0
    add(e2e_client, usd, "opening_lot", "2010-01-04", symbol="AAPL", units=5, price=5)
    want = [w for w in e2e_client.get("/api/ledger/if-sold").json()["warnings"] if "cost" in w]
    got = read(e2e_client)["warnings"]
    assert want
    assert [w for w in got if "cost" in w] == want  # once


def test_the_way_says_what_net_worth_says_of_a_loss_bought_again(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2024-02-05", amount=100_000)
    add(e2e_client, usd, "buy", "2024-02-05", symbol="AAPL", units=100, price=900)
    other = account(e2e_client, "Second")
    today = israel_today().isoformat()
    add(e2e_client, other, "deposit", today, amount=2000)
    add(e2e_client, other, "buy", today, symbol="AAPL", units=100, price=20)
    said = e2e_client.get("/api/ledger/if-sold").json()["warnings"]
    want = [w for w in said if w.startswith("AAPL: bought again")]
    assert want
    got = read(e2e_client, period="ytd")["warnings"]
    assert [w for w in got if w.startswith("AAPL: bought again")] == want


def test_a_portfolio_in_shekels_needs_no_dollar_rate_for_the_sales_tax(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ils = account(e2e_client, "Bank", currency="ILS")
    add(e2e_client, ils, "deposit", "2024-06-03", amount=50_000, currency="ILS")
    add(e2e_client, ils, "buy", "2024-06-03", symbol="TEVA.TA", units=10, price=1, currency="ILS")
    get = MacroService.get

    def no_rate(self: MacroService, series: str) -> CachedSeries:
        if series == USD_ILS_BOI:
            raise DataUnavailableError("not here")
        return get(self, series)

    monkeypatch.setattr(MacroService, "get", no_rate)
    sold = e2e_client.get("/api/ledger/if-sold")
    assert sold.status_code == 200, sold.text
    assert sold.json()["tax"] > 0
    assert read(e2e_client)["way"]["sale_tax"] == pytest.approx(-sold.json()["tax"])
    assert read(e2e_client, currency="USD")["way"]["sale_tax"] is None
    # A dollar with no rate: Net worth refuses, and the way ends at the value.
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2024-02-05", amount=100)
    assert e2e_client.get("/api/ledger/if-sold").status_code == 422
    assert read(e2e_client)["way"]["sale_tax"] is None


def test_the_index_and_the_portfolio_left_untouched(e2e_client: TestClient) -> None:
    _, _, fund = held(e2e_client)
    got = read(e2e_client)
    assert got["index"] == "SPY"
    assert got["has_funds"]
    index = got["to_index"]
    assert index["ahead"] == pytest.approx(index["mine"] - index["theirs"])
    assert got["ahead_index"][-1] == pytest.approx(index["ahead"])
    assert len(got["ahead_index"]) == len(got["days"])
    assert got["evidence_index"]["months"] >= 24
    assert got["to_untouched"] is None  # nothing was held before the first day
    years = {y["year"]: y for y in got["years"]}
    assert years[2024]["ahead_untouched"] is None
    assert years[2025]["ahead_untouched"] is not None
    assert got["evidence_untouched"]["months"] >= 12

    later = read(e2e_client, start="2025-01-01")
    assert later["days"][0] == "2025-01-01"
    assert later["ahead_untouched"][-1] == pytest.approx(later["to_untouched"]["ahead"])
    assert later["after_tax"] is None  # since the start only
    alone = read(e2e_client, start="2025-01-01", funds=False)
    assert alone["to_untouched"] == later["to_untouched"]  # the funds are not in it
    assert alone["to_index"]["mine"] < later["to_index"]["mine"]
    pension = read(e2e_client, account_id=fund, start="2025-01-01")
    assert pension["to_untouched"] is None
    assert [c["kind"] for c in pension["contributions"]] == ["fund"]


def test_the_years_shekels_ahead_are_each_years_own(e2e_client: TestClient) -> None:
    held(e2e_client)
    last = read(e2e_client)["years"][-1]
    got = read(e2e_client, start=f"{last['year']}-01-01")
    assert got["to_index"]["ahead"] == pytest.approx(last["ahead_index"])
    assert got["to_untouched"]["ahead"] == pytest.approx(last["ahead_untouched"])


def test_after_tax(e2e_client: TestClient) -> None:
    held(e2e_client)
    got = read(e2e_client)
    after = got["after_tax"]
    if_sold = e2e_client.get("/api/ledger/if-sold").json()
    paid = 400 * 3.6  # near: the rate of the day
    # The tax of the sale of 2025 is in it too, and the one the bank took is added back.
    assert after["mine"] + after["my_tax"] == pytest.approx(
        got["to_index"]["mine"] + paid, rel=0.01
    )
    assert after["my_tax"] >= max(if_sold["tax"], 0)
    assert after["ahead"] == pytest.approx(after["mine"] - after["theirs"])
    # The switch is of the line before tax: after tax always pays it.
    gross = read(e2e_client, dividend_tax=False)
    assert gross["after_tax"] == pytest.approx(after)
    dollars = read(e2e_client, currency="USD")["after_tax"]
    assert dollars["mine"] / after["mine"] == pytest.approx(dollars["theirs"] / after["theirs"])
    assert got["not_modelled"]


def test_a_funds_own_tax_is_not_added_back(e2e_client: TestClient) -> None:
    """Its balances are after it, and its tax is not in the estimate."""
    held(e2e_client)
    savings = account(e2e_client, "Savings", "brokerage", "ILS")
    add(e2e_client, savings, "balance", "2024-03-01", amount=50_000, currency="ILS")
    before = [read(e2e_client, funds=f)["after_tax"]["mine"] for f in (True, False)]
    add(e2e_client, savings, "tax", "2025-06-01", amount=5000, currency="ILS")
    add(e2e_client, savings, "balance", "2025-06-02", amount=50_000, currency="ILS")
    after = [read(e2e_client, funds=f)["after_tax"]["mine"] for f in (True, False)]
    assert after == pytest.approx(before)


def test_after_tax_says_there_is_no_cpi(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    held(e2e_client)
    get = MacroService.get

    def no_cpi(self: MacroService, series: str) -> CachedSeries:
        if series == "cpi":
            raise DataUnavailableError("not here")
        return get(self, series)

    monkeypatch.setattr(MacroService, "get", no_cpi)
    for period in ("all", "ytd"):  # the way's tax too, in every period (WV5)
        warnings = read(e2e_client, period=period)["warnings"]
        assert warnings.count("No CPI (not here): shekel gains nominal") == 1


def test_a_loss_the_exempt_account_bought_too_counts_when_both_are_sold(
    e2e_client: TestClient,
) -> None:
    usd, exempt, _ = held(e2e_client)
    today = read(e2e_client)["days"][-1]
    add(e2e_client, usd, "deposit", "2025-03-04", amount=90_000)
    add(e2e_client, usd, "buy", "2025-03-04", symbol="AAPL", units=100, price=900)
    got = [read(e2e_client)["after_tax"]["my_tax"]]
    add(e2e_client, exempt, "buy", today, symbol="AAPL", units=100, price=150)
    for rule in ("count", "exclude"):
        doc = e2e_client.get("/api/settings").json()
        doc["settings"]["portfolio"]["bought_back"] = rule
        body = {"revision": doc["revision"], "settings": doc["settings"]}
        assert e2e_client.put("/api/settings", json=body).status_code == 200
        got.append(read(e2e_client)["after_tax"]["my_tax"])
    assert got[1:] == pytest.approx(got[:1] * 2)


def test_an_empty_year_before_the_index_began(e2e_client: TestClient) -> None:
    """SPY's bars start in 2021; the account was empty when that year began."""
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2019-01-07", amount=1000)
    add(e2e_client, usd, "withdrawal", "2019-03-04", amount=1000)
    add(e2e_client, usd, "deposit", "2021-11-01", amount=1000)
    years = {y["year"]: y for y in read(e2e_client)["years"]}
    assert years[2021]["ahead_index"] is not None
    assert years[2021]["index"] is None  # not a whole year of it
    assert years[2022]["index"] is not None


def test_an_index_with_no_price_says_so(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2019-01-07", amount=1000)
    got = read(e2e_client)
    assert got["to_index"] is None
    assert got["after_tax"] is None
    assert any("SPY: no price before 2021" in w for w in got["warnings"])
    assert got["years"][-1]["ahead_index"] is not None
    none = read(e2e_client, index="NOSUCH")
    assert none["index"] is None
    assert "No bars of the index NOSUCH" in none["warnings"]
    late = e2e_client.get("/api/ledger/decisions?start=2190-01-01")
    assert late.status_code == 422


def test_after_tax_leaves_a_funds_interest_and_dividends_alone(e2e_client: TestClient) -> None:
    """RM11's review: its balances are after them, and their tax was taken off once more."""
    held(e2e_client)
    savings = account(e2e_client, "Savings", "brokerage", "USD")
    add(e2e_client, savings, "balance", "2024-03-01", amount=50_000)
    before = read(e2e_client)["after_tax"]
    add(e2e_client, savings, "interest", "2025-06-01", amount=5000)
    add(e2e_client, savings, "dividend", "2025-06-01", symbol="AAPL", amount=1000)
    add(e2e_client, savings, "balance", "2025-06-02", amount=50_000)
    after = read(e2e_client)["after_tax"]
    assert (after["mine"], after["my_tax"]) == pytest.approx((before["mine"], before["my_tax"]))


def test_a_row_typed_ahead_is_no_decision_yet(e2e_client: TestClient) -> None:
    """RM11's review: one sent the days, and every number, on to its own."""
    usd, _, _ = held(e2e_client)
    as_is = read(e2e_client)
    ahead = (israel_today() + timedelta(days=40)).isoformat()
    add(e2e_client, usd, "sell", ahead, symbol="AAPL", units=100, price=1)
    add(e2e_client, usd, "interest", ahead, amount=9000)
    add(e2e_client, usd, "opening_lot", ahead, symbol="AAPL", units=100, amount=1)
    assert read(e2e_client) == as_is
