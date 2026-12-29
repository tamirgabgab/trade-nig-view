"""XY13 (ADR 0191): ``/api/ledger/performance``, the baskets and the prices the user types."""

from __future__ import annotations

import base64
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.symbols import SymbolInfo


def _account(
    client: TestClient, kind: str = "brokerage", currency: str = "USD", name: str = "A"
) -> int:
    made = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": currency, "kind": kind}
    )
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _add(client: TestClient, account: int, **body: object) -> None:
    made = client.post("/api/ledger/transactions", json={"account_id": account, **body})
    assert made.status_code == 201, made.text


def _performance(client: TestClient, **query: str | int) -> Any:
    got = client.get("/api/ledger/performance", params=query)
    assert got.status_code == 200, got.text
    return got.json()


def test_an_empty_ledger_has_no_days(client: TestClient) -> None:
    body = _performance(client)
    assert body["days"] == []
    assert body["periods"] == []
    assert client.get("/api/ledger/performance", params={"account_id": 9}).status_code == 404


def test_a_brokerage_account_by_its_bars_against_a_benchmark(client: TestClient) -> None:
    """1,010 in and 10 AAA at 101 on 2026-01-26; AAA closes at 119 on 2026-02-20, its last bar."""
    a = _account(client)
    _add(client, a, kind="deposit", currency="USD", amount=1010, day="2026-01-26")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=101, day="2026-01-26")
    body = _performance(client, currency="USD", benchmark="^IDX")
    days = body["days"]
    assert isinstance(days, list)
    assert days[0] == "2026-01-26"
    value = body["value"]
    assert isinstance(value, list)
    assert value[0] == pytest.approx(1010)
    assert value[-1] == pytest.approx(1190)
    assert body["invested"][-1] == pytest.approx(1010)
    assert body["benchmark"] == "IDX"
    assert body["benchmark_growth"][0] == pytest.approx(1.0)
    since = body["periods"][0]
    assert since["name"] == "Since start"
    assert since["twr"] == pytest.approx(1190 / 1010 - 1)
    assert since["prices"] is None  # the split is in shekels only
    assert "AAA: price carried from 2026-02-20" in body["warnings"]
    shekels = _performance(client, currency="ILS", benchmark="")
    assert shekels["benchmark"] is None
    period = shekels["periods"][0]
    assert period["prices"] + period["dollar"] == pytest.approx(period["profit"])


def test_a_fund_follows_its_basket_between_balances(client: TestClient) -> None:
    """A shekel study fund on AAA (fully hedged, no fee): its value moves with AAA's adjusted
    close."""
    a = _account(client, "study_fund", "ILS")
    basket = {"members": [{"symbol": "aaa", "weight": 100}], "hedged": 100}
    assert client.put(f"/api/ledger/baskets/{a}", json=basket).status_code == 204
    assert client.get("/api/ledger/baskets").json()[str(a)]["members"][0]["symbol"] == "AAA"
    _add(client, a, kind="balance", currency="ILS", amount=10_000, day="2026-01-26")
    _add(client, a, kind="balance", currency="ILS", amount=10_500, day="2026-01-28")
    body = _performance(client, account_id=a)
    value = body["value"]
    assert isinstance(value, list)
    assert value[1] == pytest.approx(10_000 * 99.96 / 98.98, rel=1e-9)
    assert value[2] == 10_500
    (anchor,) = body["anchors"]
    assert anchor["anchored"] is True
    assert anchor["gap"] == pytest.approx(10_500 / anchor["estimate"] - 1)
    assert client.delete(f"/api/ledger/baskets/{a}").status_code == 204
    assert client.delete(f"/api/ledger/baskets/{a}").status_code == 404


def test_a_basket_is_refused_off_a_fund_off_100_percent_or_without_bars(client: TestClient) -> None:
    broker = _account(client)
    fund = _account(client, "provident_fund", "ILS", "Fund")
    good = {"members": [{"symbol": "AAA", "weight": 60}], "cash": 40}
    assert client.put(f"/api/ledger/baskets/{broker}", json=good).status_code == 422
    assert client.put(f"/api/ledger/baskets/{fund}", json=good).status_code == 204
    short = {"members": [{"symbol": "AAA", "weight": 60}]}
    refused = client.put(f"/api/ledger/baskets/{fund}", json=short)
    assert refused.status_code == 422
    assert "60%, not 100%" in refused.json()["detail"]
    nobars = {"members": [{"symbol": "ZZZQ", "weight": 100}]}
    assert (
        "ZZZQ: not a symbol"
        in client.put(f"/api/ledger/baskets/{fund}", json=nobars).json()["detail"]
    )
    twice = {"members": [{"symbol": "AAA", "weight": 50}, {"symbol": "aaa", "weight": 50}]}
    assert client.put(f"/api/ledger/baskets/{fund}", json=twice).status_code == 422
    assert client.put("/api/ledger/baskets/99", json=good).status_code == 404
    assert client.delete(f"/api/ledger/accounts/{fund}").status_code == 204
    assert client.get("/api/ledger/baskets").json() == {}


def test_the_users_own_prices_value_a_symbol_with_no_bars(client: TestClient) -> None:
    a = _account(client, currency="ILS")
    _add(
        client,
        a,
        kind="opening_lot",
        currency="ILS",
        symbol="XYZ.TA",
        units=10,
        amount=1000,
        day="2026-03-01",
    )
    assert (
        client.put(
            "/api/ledger/prices/xyz.ta", json={"day": "2026-03-02", "price": 120}
        ).status_code
        == 204
    )
    assert client.get("/api/ledger/prices").json() == {
        "XYZ.TA": [{"day": "2026-03-02", "price": 120.0}]
    }
    value = _performance(client)["value"]
    assert isinstance(value, list)
    assert (value[0], value[1]) == (1000, 1200)
    gone = client.delete("/api/ledger/prices/XYZ.TA", params={"day": "2026-03-02"})
    assert gone.status_code == 204
    assert (
        client.delete("/api/ledger/prices/XYZ.TA", params={"day": "2026-03-02"}).status_code == 404
    )
    assert "XYZ.TA: no price, counted at its cost" in _performance(client)["warnings"]


def test_a_model_portfolio_is_out_of_the_real_total(client: TestClient) -> None:
    real = _account(client, "cash", "ILS", "Cash")
    model = _account(client, "model", "ILS", "Model")
    _add(client, real, kind="deposit", currency="ILS", amount=100, day="2026-01-26")
    _add(client, model, kind="balance", currency="ILS", amount=5000, day="2026-01-26")
    assert _performance(client)["value"][0] == 100
    assert _performance(client, account_id=model)["value"][0] == 5000


def test_a_benchmark_outside_the_universe_is_read(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """QQQM is not a symbol of the universe: its bars are still read (here AAA's, stubbed)."""
    from app.data.bar_service import BarService  # noqa: PLC0415

    daily = BarService.daily
    asked: list[str] = []

    def stub(self: BarService, info: SymbolInfo) -> object:
        asked.append(info.symbol)
        return daily(
            self, info.model_copy(update={"symbol": "AAA"}) if info.symbol == "QQQM" else info
        )

    monkeypatch.setattr(BarService, "daily", stub)
    a = _account(client)
    _add(client, a, kind="deposit", currency="USD", amount=1010, day="2026-01-26")
    body = _performance(client, currency="USD", benchmark="QQQM")
    assert "QQQM" in asked
    assert body["benchmark"] == "QQQM"
    assert body["benchmark_growth"][0] == pytest.approx(1.0)


def test_a_typed_price_is_in_the_currency_of_the_holdings_trades(client: TestClient) -> None:
    """A dollar holding with no bars and a dividend credited in shekels: its typed $12 stays $12."""
    a = _account(client, currency="ILS")
    _add(
        client,
        a,
        kind="opening_lot",
        currency="USD",
        symbol="NOBARS",
        units=10,
        amount=100,
        day="2026-03-01",
    )
    _add(client, a, kind="dividend", currency="ILS", symbol="NOBARS", amount=5, day="2026-03-02")
    client.put("/api/ledger/prices/NOBARS", json={"day": "2026-03-01", "price": 12})
    body = _performance(client, currency="USD")
    assert body["value"][0] == pytest.approx(120)


def test_a_benchmark_listed_after_the_start_is_1_on_its_first_close(client: TestClient) -> None:
    """The ledger starts on 2026-01-20; ^IDX's bars start on 2026-01-26."""
    a = _account(client)
    _add(client, a, kind="deposit", currency="USD", amount=100, day="2026-01-20")
    growth = _performance(client, currency="USD", benchmark="^IDX")["benchmark_growth"]
    assert growth[:6] == [None] * 6
    assert growth[6] == pytest.approx(1.0)


def test_a_pair_is_refused_in_a_basket(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def pair(info: SymbolInfo) -> bool:
        return info.symbol == "AAA"

    monkeypatch.setattr("app.api.ledger_performance.is_pair", pair)
    fund = _account(client, "study_fund", "ILS")
    refused = client.put(
        f"/api/ledger/baskets/{fund}", json={"members": [{"symbol": "AAA", "weight": 100}]}
    )
    assert refused.status_code == 422
    assert "a pair cannot be held" in refused.json()["detail"]


@pytest.mark.parametrize("path", ["prices", "stand-ins"])
def test_a_symbol_with_a_slash_can_be_priced_and_stood_for(client: TestClient, path: str) -> None:
    """RM11's review: BRK/B was accepted in the ledger, and its price and stand-in were a 404."""
    body = {"prices": {"day": "2026-01-05", "price": 5}, "stand-ins": {"symbol": "SPY"}}[path]
    got = client.put(f"/api/ledger/{path}/BRK%2FB", json=body)
    assert got.status_code != 404, got.text
    day = {"day": "2026-01-05"} if path == "prices" else {}
    client.delete(f"/api/ledger/{path}/BRK%2FB", params=day)
    assert "BRK/B" not in client.get(f"/api/ledger/{path}").json()


def test_the_falls_leave_a_withdrawal_out(client: TestClient) -> None:
    """DH0: half the money taken out is no fall; the deepest one is the growth's own."""
    a = _account(client)
    _add(client, a, kind="deposit", currency="USD", amount=2020, day="2026-01-26")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=101, day="2026-01-26")
    before = _performance(client, currency="USD", benchmark="")
    _add(client, a, kind="withdrawal", currency="USD", amount=1010, day="2026-02-25")
    body = _performance(client, currency="USD", benchmark="^IDX")
    assert body["value"][-1] == pytest.approx(before["value"][-1] - 1010)
    assert body["falls"] == [
        {**f, "benchmark": g["benchmark"], "days": g["days"]}
        for f, g in zip(before["falls"], body["falls"], strict=True)
    ]
    peak, deepest = 1.0, 0.0
    for g in body["growth"]:
        peak = max(peak, g)
        deepest = min(deepest, g / peak - 1)
    assert min((f["depth"] for f in body["falls"]), default=0.0) == pytest.approx(deepest, abs=1e-9)
    assert body["below_peak"] == pytest.approx(body["growth"][-1] / peak - 1, abs=1e-9)


def test_a_transaction_typed_ahead_does_not_lengthen_a_fall(client: TestClient) -> None:
    a = _account(client)
    _add(client, a, kind="deposit", currency="USD", amount=1010, day="2026-01-26")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=5, price=202, day="2026-01-26")
    before = _performance(client, currency="USD", benchmark="")
    assert before["falls"][0]["recovery"] is None
    ahead = (date.fromisoformat(before["days"][-1]) + timedelta(days=30)).isoformat()
    _add(client, a, kind="deposit", currency="USD", amount=10, day=ahead)
    body = _performance(client, currency="USD", benchmark="")
    assert body["days"][-1] == ahead
    assert (body["falls"], body["below_peak"]) == (before["falls"], before["below_peak"])


# A file of prices (DH3)


def _file(text: str, **more: object) -> dict[str, object]:
    return {"content": base64.b64encode(text.encode()).decode(), **more}


def test_a_file_of_prices_is_shown_beside_the_ledgers_and_saved_at_once(client: TestClient) -> None:
    account = _account(client, currency="ILS")
    _add(
        client,
        account,
        kind="buy",
        currency="ILS",
        symbol="FUND",
        units=10,
        price=120,
        day="2026-01-05",
    )
    typed = "/api/ledger/prices/FUND"
    for day, price in (("2026-01-31", 121), ("2026-02-28", 125)):
        assert client.put(typed, json={"day": day, "price": price}).status_code == 204
    text = "Date,NAV\n31/01/2026,12100\n28/02/2026,12600\n31/03/2026,12700\nsoon,1\n"
    path = "/api/ledger/price-file/fund"
    raw = client.post(path, json=_file(text)).json()
    assert (raw["day_column"], raw["price_column"], raw["problem"]) == ("Date", "NAV", None)
    assert raw["times"] == pytest.approx(100, rel=0.02)
    shown = client.post(path, json=_file(text, agorot=True)).json()
    assert shown["times"] is None
    assert [(r["day"], r["price"], r["before"]) for r in shown["rows"]] == [
        ("2026-01-31", 121, 121),
        ("2026-02-28", 126, 125),
        ("2026-03-31", 127, None),
        (None, None, None),
    ]
    assert shown["rows"][3]["error"] == "'soon' is not a date"
    before = client.get("/api/ledger/prices").json()
    assert before["FUND"] == [
        {"day": "2026-01-31", "price": 121},
        {"day": "2026-02-28", "price": 125},
    ]  # a preview writes nothing

    days = "/api/ledger/price-days/fund"
    new = {"days": [{"day": "2026-02-28", "price": 126}, {"day": "2026-03-31", "price": 127}]}
    assert client.put(days, json=new).status_code == 204
    assert [p["price"] for p in client.get("/api/ledger/prices").json()["FUND"]] == [121, 126, 127]
    value = _performance(client, account_id=account)["value"][-1]
    assert value == pytest.approx(1270)
    # Its undo: the days as they were.
    old = {"days": [{"day": "2026-02-28", "price": 125}, {"day": "2026-03-31", "price": None}]}
    assert client.put(days, json=old).status_code == 204
    assert client.get("/api/ledger/prices").json() == before


def test_a_file_far_from_the_trades_is_told_before_any_price_is_typed(client: TestClient) -> None:
    account = _account(client, currency="ILS")
    _add(
        client,
        account,
        kind="buy",
        currency="ILS",
        symbol="FUND",
        units=10,
        price=120,
        day="2026-01-05",
    )
    body = _file("2026-01-31,12100\n", agorot=False)
    assert client.post("/api/ledger/price-file/FUND", json=body).json()["times"] > 90


def test_a_bad_file_and_a_bad_price_write_nothing(client: TestClient) -> None:
    path = "/api/ledger/price-file/FUND"
    assert client.post(path, json={"content": "%%%"}).status_code == 422
    assert client.post(path, json=_file("")).status_code == 422
    unknown = client.post(path, json=_file("a,b\nx,y\n")).json()
    assert unknown["problem"] == "Pick the column of the date and the column of the price"
    wrong = client.post(path, json=_file("a,b\nx,y\n", day_column="a", price_column="NAV"))
    assert wrong.json()["problem"] == "The file has no column NAV"
    for days in ([], [{"day": "2026-01-31", "price": 0}], [{"day": "2026-01-31", "price": -1}]):
        put = client.put("/api/ledger/price-days/FUND", json={"days": days})
        assert put.status_code == 422
    assert client.get("/api/ledger/prices").json() == {}
