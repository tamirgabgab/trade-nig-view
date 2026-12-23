"""XY16 (ADR 0197): ``/api/ledger/chart``, the real trades of a symbol and the average cost held,
in the chart's split terms and currency, per account; a Model portfolio out."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient


def _account(client: TestClient, name: str, kind: str = "brokerage", currency: str = "USD") -> int:
    made = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": currency, "kind": kind}
    )
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _add(client: TestClient, account: int, **body: object) -> None:
    added = client.post("/api/ledger/transactions", json={"account_id": account, **body})
    assert added.status_code == 201, added.text


def _chart(client: TestClient, symbol: str = "AAA", adjusted: bool = False) -> dict[str, Any]:
    """Unadjusted bars unless asked: the prices paid, in split terms."""
    got = client.get("/api/ledger/chart", params={"symbol": symbol, "adjusted": adjusted})
    assert got.status_code == 200, got.text
    return got.json()


def test_the_trades_and_the_cost_are_in_the_charts_split_terms(client: TestClient) -> None:
    """10 bought at 100 before a 2-for-1 split are at 50 on the split-adjusted bars; after 6 sold
    first in, first out, 14 of the first lot (50 each) and 4 at 60 are held: 940 / 18."""
    a = _account(client, "Leumi")
    _add(client, a, kind="deposit", currency="USD", amount=5000, day="2026-01-02")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=100, day="2026-01-05")
    _add(client, a, kind="split", currency="USD", symbol="AAA", ratio=2, day="2026-02-02")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=4, price=60, day="2026-03-02")
    _add(client, a, kind="sell", currency="USD", symbol="AAA", units=6, price=70, day="2026-04-01")
    model = _account(client, "Theory", kind="model")
    _add(client, model, kind="deposit", currency="USD", amount=1000, day="2026-01-02")
    _add(
        client, model, kind="buy", currency="USD", symbol="AAA", units=1, price=90, day="2026-01-05"
    )
    body = _chart(client, "aaa")
    assert (body["symbol"], body["currency"]) == ("AAA", "USD")
    [leumi] = body["accounts"]
    assert leumi["name"] == "Leumi"
    marks = [(t["day"], t["side"], t["units"], t["price"]) for t in leumi["trades"]]
    assert marks == [
        ("2026-01-05", "buy", 10, pytest.approx(50)),
        ("2026-03-02", "buy", 4, pytest.approx(60)),
        ("2026-04-01", "sell", 6, pytest.approx(70)),
    ]
    assert leumi["average_cost"] == pytest.approx(940 / 18)


def test_a_shekel_trade_of_a_dollar_symbol_is_at_the_days_rate(client: TestClient) -> None:
    a = _account(client, "Shekels", currency="ILS")
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2026-01-05")
    _add(client, a, kind="buy", currency="ILS", symbol="AAA", units=1, price=400, day="2026-01-05")
    [account] = _chart(client)["accounts"]
    [mark] = account["trades"]
    assert 400 / 4.5 < mark["price"] < 400 / 3  # 400 shekels at the Bank of Israel's rate
    assert account["average_cost"] == pytest.approx(mark["price"], rel=0.05)


def test_a_symbol_sold_out_has_its_trades_and_no_cost_and_another_none(client: TestClient) -> None:
    a = _account(client, "Out")
    _add(client, a, kind="deposit", currency="USD", amount=1000, day="2026-01-02")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=2, price=100, day="2026-01-05")
    _add(client, a, kind="sell", currency="USD", symbol="AAA", units=2, price=110, day="2026-01-06")
    [account] = _chart(client)["accounts"]
    assert len(account["trades"]) == 2
    assert account["average_cost"] is None
    assert _chart(client, "BBB")["accounts"] == []


def test_a_symbol_typed_by_its_display_name_is_on_its_chart(client: TestClient) -> None:
    """Bought as IDX (the universe's display name of ^IDX): its chart, as the holdings list opens
    it by the provider symbol, has the trade and the cost."""
    a = _account(client, "Leumi")
    _add(client, a, kind="deposit", currency="USD", amount=5000, day="2026-01-02")
    _add(client, a, kind="buy", currency="USD", symbol="IDX", units=2, price=100, day="2026-01-05")
    [account] = _chart(client, "^IDX")["accounts"]
    assert [t["units"] for t in account["trades"]] == [2]
    assert account["average_cost"] == pytest.approx(100)


def test_on_dividend_adjusted_bars_a_trade_sits_by_the_days_factor(client: TestClient) -> None:
    """AAA's fixture closes at 101 on 2026-01-26 with an adjusted close of 98.98: a buy at 101
    that day is drawn at 98.98 on the adjusted chart, the cost line stays the price paid."""
    a = _account(client, "Leumi")
    _add(client, a, kind="deposit", currency="USD", amount=5000, day="2026-01-02")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=2, price=101, day="2026-01-26")
    [raw] = _chart(client)["accounts"]
    [adjusted] = _chart(client, adjusted=True)["accounts"]
    assert raw["trades"][0]["price"] == pytest.approx(101)
    assert adjusted["trades"][0]["price"] == pytest.approx(98.98)
    assert adjusted["average_cost"] == raw["average_cost"] == pytest.approx(101)


def test_two_spellings_of_a_symbol_make_one_average_cost(client: TestClient) -> None:
    """IDX typed by hand and ^IDX from a file are one holding: (2 x 100 + 2 x 200) / 4."""
    a = _account(client, "Leumi")
    _add(client, a, kind="deposit", currency="USD", amount=5000, day="2026-01-02")
    _add(client, a, kind="buy", currency="USD", symbol="IDX", units=2, price=100, day="2026-01-05")
    _add(client, a, kind="buy", currency="USD", symbol="^IDX", units=2, price=200, day="2026-01-06")
    [account] = _chart(client, "^IDX")["accounts"]
    assert len(account["trades"]) == 2
    assert account["average_cost"] == pytest.approx(150)


def test_a_split_typed_ahead_moves_no_mark_yet(client: TestClient) -> None:
    """RM11's review: the bars are not split yet, and the mark was at half its price."""
    a = _account(client, "Leumi")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=100, day="2026-01-05")
    ahead = (date.today() + timedelta(days=9)).isoformat()
    _add(client, a, kind="split", currency="USD", symbol="AAA", ratio=2, day=ahead)
    [account] = _chart(client)["accounts"]
    assert account["trades"][0]["price"] == pytest.approx(100)
