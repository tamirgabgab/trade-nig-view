"""RM1 (ADR 0218): ``/api/ledger/sale`` and ``/api/ledger/if-sold``, against the same sale written
in the ledger, and what neither ever does: write."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.ledger_allocation import israel_today
from app.errors import DataUnavailableError

TODAY = israel_today()


def _account(client: TestClient, kind: str = "brokerage", name: str = "A") -> int:
    made = client.post("/api/ledger/accounts", json={"name": name, "currency": "ILS", "kind": kind})
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _add(client: TestClient, account: int, day: date | str, **body: object) -> None:
    row = {"account_id": account, "day": str(day), "currency": "ILS", **body}
    made = client.post("/api/ledger/transactions", json=row)
    assert made.status_code == 201, made.text


def _get(client: TestClient, path: str) -> Any:
    got = client.get(f"/api/ledger/{path}")
    assert got.status_code == 200, got.text
    return got.json()


def _settings(client: TestClient, **portfolio: object) -> None:
    doc = client.get("/api/settings").json()
    doc["settings"]["portfolio"] |= portfolio
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200


def _sale(client: TestClient, account: int, symbol: str, **body: object) -> Any:
    got = client.post("/api/ledger/sale", json={"account_id": account, "symbol": symbol, **body})
    assert got.status_code == 200, got.text
    return got.json()


def _year(client: TestClient) -> Any:
    return next(y for y in _get(client, "income")["years"] if y["year"] == TODAY.year)


@pytest.fixture
def account(client: TestClient) -> int:
    """Nominal; AAA in two lots of 10 (500 and 1,500 shekels) and BBB, 10 for 9,000 and now 600
    each (a price typed by hand); a 1% fee."""
    _settings(client, tax_base="nominal")
    a = _account(client)
    _add(client, a, "2025-01-02", kind="deposit", amount=50_000)
    _add(client, a, "2025-01-02", kind="buy", symbol="AAA", units=10, amount=500)
    _add(client, a, "2025-03-03", kind="buy", symbol="AAA", units=10, amount=1500)
    _add(client, a, "2025-03-03", kind="buy", symbol="BBB", units=10, amount=9000)
    typed = client.put("/api/ledger/prices/BBB", json={"day": "2026-01-02", "price": 600})
    assert typed.status_code < 300, typed.text
    terms = {"fee_min": 5, "fee_pct": 1, "tax_exempt": None}
    assert client.put(f"/api/ledger/accounts/{a}/terms", json=terms).status_code == 204
    return a


def test_a_sale_tried_out_is_the_ledgers_own_once_written(client: TestClient, account: int) -> None:
    """15 units at 200: the first lot and half the second. The year's tax moves by exactly the
    simulated number once the sale is typed; until then nothing is written."""
    _add(client, account, "2025-06-02", kind="buy", symbol="CCC", units=1, amount=1000)
    _add(client, account, TODAY, kind="sell", symbol="CCC", units=1, amount=600)
    before = (_get(client, "transactions"), _year(client))
    got = _sale(client, account, "aaa", units=15, price=200)
    assert (_get(client, "transactions"), _year(client)) == before
    assert [(x["buy_day"], x["units"]) for x in got["lots"]] == [
        ("2025-01-02", 10),
        ("2025-03-03", 5),
    ]
    assert (got["gross"], got["fee"], got["price_day"]) == (3000, 30, None)
    assert sum(x["taxable"] for x in got["lots"]) == pytest.approx(2970 - 1250)
    now, january = got["now"], got["january"]
    assert now["tax"] == pytest.approx(0.25 * (1720 - 400))
    assert now["net"] == pytest.approx(2970 - now["tax"])
    # January has this year's loss carried, so here it is the same; only the year differs.
    assert (january["year"], january["tax"]) == (TODAY.year + 1, pytest.approx(now["tax"]))
    assert (before[1]["carried_out"], now["carried_out"]) == pytest.approx((400, 0))
    assert now["surtax"] is None
    assert "surtax" in got["not_modelled"][0]
    _add(client, account, TODAY, kind="sell", symbol="AAA", units=15, amount=3000, fee=30)
    assert _year(client)["tax"] - before[1]["tax"] == pytest.approx(now["tax"])


def test_january_is_cheaper_after_a_gain_and_dearer_for_a_loss(
    client: TestClient, account: int
) -> None:
    """A loss sold now lowers this year's tax on a gain already made; in January it lowers
    nothing yet, and is carried."""
    _add(client, account, TODAY, kind="sell", symbol="AAA", units=10, amount=4500)
    got = _sale(client, account, "BBB", units=10, price=600)
    loss = 9000 - 6000 + 60
    assert got["now"]["tax"] == pytest.approx(-0.25 * loss)
    assert got["now"]["net"] == pytest.approx(5940)  # the saving is not this sale's money
    assert got["january"]["tax"] == 0
    assert got["january"]["carried_out"] == pytest.approx(loss)


def test_a_net_amount_finds_the_units_from_every_holding(client: TestClient, account: int) -> None:
    got = _sale(client, account, "AAA", net=1000, price=200)
    assert got["now"]["net"] >= 1000
    assert _sale(client, account, "AAA", units=got["units"] - 1, price=200)["now"]["net"] < 1000
    others = {o["symbol"]: o for o in got["others"]}
    assert list(others) == ["AAA", "BBB"]  # the ledger's order: no best one
    assert others["AAA"]["units"] == got["units"]  # at the typed price
    for other in others.values():
        assert other["net"] >= 1000 or other["short"] > 0
    much = _sale(client, account, "AAA", net=1_000_000, price=200)
    assert much["units"] == much["held"] == 20
    assert much["short"] == pytest.approx(1_000_000 - much["now"]["net"])


def test_the_last_close_is_the_price_with_its_day(client: TestClient, account: int) -> None:
    got = _sale(client, account, "AAA", units=1)
    assert got["price"] > 0
    assert date.fromisoformat(got["price_day"]) <= TODAY
    assert got["others"] == []
    # Only what this answer stands on is warned about: AAA's old close, not BBB's.
    assert {w.split(":")[0] for w in got["warnings"]} == {"AAA"}
    assert _sale(client, account, "AAA", units=1, price=200)["warnings"] == []
    _add(client, account, "2025-03-03", kind="buy", symbol="NOPRICE", units=4, amount=400)
    asked = _sale(client, account, "AAA", net=100)
    assert [o["symbol"] for o in asked["others"]] == ["AAA", "BBB"]
    assert "No price, not in the list: NOPRICE (A)" in asked["warnings"]


def test_a_sale_that_cannot_be_is_refused_with_the_reason(client: TestClient, account: int) -> None:
    _add(client, account, "2025-03-03", kind="buy", symbol="NOPRICE", units=4, amount=400)

    def refused(status: int, **body: object) -> str:
        got = client.post("/api/ledger/sale", json={"account_id": account, **body})
        assert got.status_code == status, got.text
        return str(got.json()["detail"])

    assert "No ZZZ held" in refused(404, symbol="ZZZ", units=1)
    assert "Only 20 units" in refused(422, symbol="AAA", units=21)
    assert "type one" in refused(422, symbol="NOPRICE", units=1)
    refused(422, symbol="AAA")
    refused(422, symbol="AAA", units=1, net=1)
    assert _sale(client, account, "NOPRICE", units=1, price=100)["now"]["tax"] == 0
    # A holding sold whole is no longer one.
    _add(client, account, TODAY, kind="sell", symbol="NOPRICE", units=4, amount=400)
    assert "No NOPRICE held" in refused(404, symbol="NOPRICE", units=1, price=100)


def test_an_exempt_account_sells_with_no_tax(client: TestClient, account: int) -> None:
    fund = _account(client, "investment_provident_fund", "Fund")
    _add(client, fund, "2025-01-02", kind="deposit", amount=5000)
    _add(client, fund, "2025-01-02", kind="buy", symbol="AAA", units=10, amount=100)
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": True}
    assert client.put(f"/api/ledger/accounts/{fund}/terms", json=terms).status_code == 204
    got = _sale(client, fund, "AAA", units=10, price=200)
    assert got["exempt"] is True
    assert (got["now"]["tax"], got["now"]["net"]) == (0, 2000)
    row = next(x for x in _get(client, "if-sold")["holdings"] if x["account_id"] == fund)
    assert row["tax"] == 0


def test_the_portfolio_if_it_were_all_sold(client: TestClient, account: int) -> None:
    """The total is one sale of everything: the rows, each alone, add up to more when one is a
    loss. The fund and the holding with no price stay at their whole value."""
    fund = _account(client, "study_fund", "My fund")
    _add(client, fund, "2025-01-02", kind="balance", amount=10_000)
    _add(client, account, "2025-03-03", kind="buy", symbol="NOPRICE", units=4, amount=400)
    got = _get(client, "if-sold")
    assert got["value"] == pytest.approx(_get(client, "allocation")["total"])
    assert got["whole"] == ["NOPRICE (no price)", "My fund"]
    assert [x["symbol"] for x in got["holdings"]] == ["AAA", "BBB"]
    assert got["fees"] == pytest.approx(sum(x["fee"] for x in got["holdings"]))
    gains = [x["gain"] - x["fee"] for x in got["holdings"]]
    assert min(gains) < 0 < max(gains)
    assert got["tax"] == pytest.approx(0.25 * max(sum(gains), 0))
    assert got["after_tax"] == pytest.approx(got["value"] - got["fees"] - got["tax"])
    assert sum(max(x["tax"], 0) for x in got["holdings"]) > got["tax"]


def test_a_lot_with_no_shekel_cost_has_no_known_tax(client: TestClient, account: int) -> None:
    """Dollars bought before the Bank of Israel's first rate: never a tax of 0."""
    usd = {"kind": "buy", "currency": "USD", "symbol": "AAA", "units": 100, "amount": 100}
    other = _account(client, name="Old")
    _add(client, other, "1950-01-03", **usd)
    got = _get(client, "if-sold")
    row = next(x for x in got["holdings"] if x["account_id"] == other)
    assert (row["tax"], row["gain"]) == (None, None)
    note = "AAA: a lot has no shekel cost: its tax is not known, and not counted"
    assert note in got["warnings"]
    # The simulator says the same: no tax and nothing "stays"; an amount cannot be solved for.
    tried = _sale(client, other, "AAA", units=1, price=200)
    assert (tried["now"], tried["january"]) == (None, None)
    assert tried["gross_ils"] > 0
    assert note in tried["warnings"]
    ask = {"account_id": other, "symbol": "AAA", "net": 100, "price": 200}
    refused = client.post("/api/ledger/sale", json=ask)
    assert refused.status_code == 422
    assert "type the units" in refused.json()["detail"]
    # Nor is it in the list of what an amount takes from each holding.
    asked = _sale(client, account, "BBB", net=100, price=600)
    assert [(o["account_id"], o["symbol"]) for o in asked["others"]] == [
        (account, "AAA"),
        (account, "BBB"),
    ]
    assert "A lot has no shekel cost, not in the list: AAA (Old)" in asked["warnings"]
    assert note not in _sale(client, account, "BBB", units=1, price=600)["warnings"]


def test_a_typed_price_is_converted_for_the_other_currencys_holding(
    client: TestClient, account: int
) -> None:
    """AAA in shekels in one account and in dollars in another: one share, one worth."""
    usd = _account(client, name="Dollars")
    _add(client, usd, TODAY, kind="buy", currency="USD", symbol="AAA", units=20, amount=4000)
    rate = _sale(client, usd, "AAA", units=1, price=1)["gross_ils"]
    from_dollars = _sale(client, usd, "AAA", net=500, price=200)
    from_shekels = _sale(client, account, "AAA", net=500, price=200 * rate)
    one, two = (
        {o["account_id"]: o["units"] for o in got["others"] if o["symbol"] == "AAA"}
        for got in (from_dollars, from_shekels)
    )
    assert one == two


def test_dollars_need_the_dollar_rate(
    client: TestClient, account: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dollar is never counted as a shekel, a dollar close of a holding bought in shekels (AAA)
    included; a portfolio in shekels alone needs no rate."""

    def missing(_: object) -> object:
        raise DataUnavailableError("no rate")

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", missing)

    def refused(got: Any) -> bool:
        return got.status_code == 422 and "dollar rate" in got.json()["detail"]

    aaa = {"account_id": account, "symbol": "AAA", "units": 1}
    assert refused(client.get("/api/ledger/if-sold"))
    assert refused(client.post("/api/ledger/sale", json=aaa))
    # A typed price is in shekels; what an amount takes from BBB does not list AAA's close.
    assert _sale(client, account, "AAA", units=1, price=100)["gross_ils"] == 100
    listed = _sale(client, account, "BBB", net=100)["others"]
    assert [o["symbol"] for o in listed] == ["BBB"]
    _add(client, account, "2025-06-02", kind="sell", symbol="AAA", units=20, amount=2000)
    assert _get(client, "if-sold")["value"] > 0
    _add(client, account, "2025-06-03", kind="deposit", currency="USD", amount=9)
    assert refused(client.get("/api/ledger/if-sold"))


def test_a_holding_says_its_chart_and_whether_it_is_a_models(
    client: TestClient, account: int
) -> None:
    model = _account(client, "model", "Try")
    _add(client, model, "2025-01-02", kind="buy", symbol="AAA", units=1, amount=100)
    _add(client, account, "2025-01-02", kind="buy", symbol="IDX", units=1, amount=100)
    rows = {(h["account_id"], h["symbol"]): h for h in _get(client, "holdings")["holdings"]}
    assert rows[model, "AAA"]["model"] is True
    assert rows[account, "IDX"]["chart_symbol"] == "^IDX"
    assert rows[account, "IDX"]["model"] is False
    assert _sale(client, account, "IDX", units=1, price=100)["symbol"] == "IDX"
    # What is confirmed of it reaches a plan by either name.
    fund = {"kind": "fund", "country": "US"}
    assert client.put("/api/ledger/securities", json={"IDX": fund}).status_code == 204
    assert _get(client, "securities") == {"IDX": fund, "^IDX": fund}


def test_an_empty_ledger_is_worth_nothing_sold(client: TestClient) -> None:
    got = _get(client, "if-sold")
    assert (got["value"], got["after_tax"], got["holdings"]) == (0, 0, [])


def test_a_typed_income_adds_the_surtax_to_the_sale_and_the_year(
    client: TestClient, account: int
) -> None:
    """Above the threshold already: every taxable shekel pays 3% more, from its year on."""
    _add(client, account, "2025-06-02", kind="sell", symbol="AAA", units=1, amount=1000)
    assert _year(client)["surtax"] is None
    plain = _sale(client, account, "AAA", units=5, price=200)
    _settings(client, incomes_ils={TODAY.year: 900_000})
    got = _sale(client, account, "AAA", units=5, price=200)
    taxable = sum(x["taxable"] for x in got["lots"])
    assert got["now"]["surtax"] == pytest.approx(0.03 * taxable)
    assert got["now"]["tax"] == pytest.approx(plain["now"]["tax"] + 0.03 * taxable)
    assert "surtax" not in " ".join(got["not_modelled"])
    years = {y["year"]: y["surtax"] for y in _get(client, "income")["years"]}
    assert years[TODAY.year] == 0
    assert all(v is None for y, v in years.items() if y < TODAY.year)


def test_the_plan_counts_the_years_earlier_loss(client: TestClient, account: int) -> None:
    """RM1: a plan's sale is what it adds to the year, so an earlier loss lowers it."""
    client.put("/api/ledger/targets/holding", json={"weights": {"BBB": 20, "Cash": 80}})
    body = {"dimension": "holding", "mode": "with_sales"}

    def plan() -> Any:
        got = client.post("/api/ledger/plan", json=body)
        assert got.status_code == 200, got.text
        return got.json()

    first = plan()
    assert first["tax"] > 0
    assert first["tax"] == pytest.approx(sum(t["tax"] for t in first["trades"]))
    carried = {"amount": 1_000_000, "year": TODAY.year}
    assert client.put("/api/ledger/carried-loss", json=carried).status_code == 204
    assert plan()["tax"] == 0
