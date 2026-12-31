"""``/api/ledger/repay-mortgage`` (MG2, ADR 0301): the same three ways on money of a real holding,
against ``/planner/mortgage`` and a scalar model of its lots; nothing is written."""

from __future__ import annotations

import inspect
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.tools import catalog

TODAY = date(2026, 12, 20)
MORTGAGE: dict[str, Any] = {
    "start": "2022-12-20",
    "tracks": [{"amount": 333_000, "months": 288, "rate_pct": 4.8}],
    "amount": 100_000,
}


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for name in ("mortgage", "ledger_allocation", "ledger_performance"):
        monkeypatch.setattr(f"app.api.{name}.israel_today", lambda: TODAY)
    return e2e_client


def add(client: TestClient, account: int, day: str, **body: Any) -> None:
    row = {"account_id": account, "day": day, "currency": "ILS", **body}
    made = client.post("/api/ledger/transactions", json=row)
    assert made.status_code == 201, made.text


@pytest.fixture
def account(client: TestClient) -> int:
    """No fee; AAA in two lots of 1,000: at 50 on 2 January 2025, and at 250 on 1 December."""
    body = {"name": "A", "currency": "ILS", "kind": "brokerage"}
    a = int(client.post("/api/ledger/accounts", json=body).json()["id"])
    add(client, a, "2025-01-02", kind="deposit", amount=400_000)
    add(client, a, "2025-01-02", kind="buy", symbol="AAA", units=1000, amount=50_000)
    add(client, a, "2026-12-01", kind="buy", symbol="AAA", units=1000, amount=250_000)
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": None}
    assert client.put(f"/api/ledger/accounts/{a}/terms", json=terms).status_code == 204
    return a


def post(client: TestClient, path: str, **changes: Any) -> Any:
    return client.post(f"/api/{path}", json={**MORTGAGE, **changes})


def run(client: TestClient, account: int, **changes: Any) -> dict[str, Any]:
    body = {"account_id": account, "symbol": "AAA", "price": 200} | changes
    got = post(client, "ledger/repay-mortgage", **body)
    assert got.status_code == 200, got.text
    return got.json()


def new_money(client: TestClient, **changes: Any) -> dict[str, Any]:
    got = post(client, "planner/mortgage", **changes)
    assert got.status_code == 200, got.text
    return got.json()


def bars(got: dict[str, Any]) -> list[float]:
    return [o["bar"]["nominal_pct"] for o in got["options"]]


def test_a_holding_against_a_scalar_model_of_its_lots(client: TestClient, account: int) -> None:
    """Units of the first lot alone, with a big real gain: what is sold, and the account at the
    end month by month, for the units kept and for what the repayment leaves."""
    transactions = client.get("/api/ledger/transactions").json()
    got = run(client, account)
    assert client.get("/api/ledger/transactions").json() == transactions
    tried = {"account_id": account, "symbol": "AAA", "price": 200, "net": 100_000}
    sale = client.post("/api/ledger/sale", json=tried).json()
    (lot,) = sale["lots"]
    units = sale["units"]
    linked = 200 * units - lot["taxable"]  # the cost after the CPI's rise since 2025
    tax = 0.25 * (200 * units - linked)
    assert 200 * (units - 1) - tax * (units - 1) / units < 100_000 <= 200 * units - tax
    for row in got["sales"]:
        assert (row["units"], row["gross"]) == (units, 200 * units)
        assert (row["tax"], row["net"]) == pytest.approx((tax, 200 * units - tax))
    spare = 200 * units - tax - 100_000
    assert 0 <= spare < 200

    r, prices, grow = 0.048 / 12, 1.02 ** (1 / 12), 1.06 ** (1 / 12)
    payment = 333_000 * r / (1 - (1 + r) ** -240)
    value = 200 * units * grow**240
    kept = value - 0.25 * (value - linked * prices**240)
    assert got["keep"]["money"] == pytest.approx(kept, rel=1e-9)
    lower = got["options"][1]
    total = gain = 0.0
    for k in range(241):
        paid = payment * 100 / 333 if k else spare
        total += paid * grow ** (240 - k)
        gain += paid * (grow ** (240 - k) - prices ** (240 - k))
    assert lower["money"] == pytest.approx(total - 0.25 * gain, rel=1e-9)
    assert lower["ahead"] == pytest.approx(kept - lower["money"], rel=1e-7)
    # The tax now is money that no longer grows: a lower return is enough to keep the holding.
    assert all(a < b for a, b in zip(bars(got), bars(new_money(client)), strict=True))
    for option in got["options"]:
        at_bar = run(client, account, return_pct=option["bar"]["nominal_pct"])
        here = next(o for o in at_bar["options"] if o["after"] == option["after"])
        assert here["ahead"] == pytest.approx(0, abs=1e-3)


def test_with_no_gain_it_is_new_money(client: TestClient, account: int) -> None:
    """Bought at 40 and worth 40 with no CPI between: only the last unit's change is left over."""
    add(client, account, str(TODAY), kind="buy", symbol="NEW", units=3000, amount=120_000)
    got = run(client, account, symbol="new", price=40)
    assert [s["units"] for s in got["sales"]] == [2500, 2500]
    assert bars(got) == pytest.approx(bars(new_money(client)), abs=1e-9)
    assert got["keep"]["money"] == pytest.approx(new_money(client)["keep"]["money"])


def test_the_dearer_way_sells_more_of_two_lots(client: TestClient, account: int) -> None:
    """A fee that differs by way: the cheaper way keeps the units it did not sell, and the bar of
    each is its own."""
    fee = {"average_pct": 2, "granted_pct": 5, "amount": 200_000, "notice": False}
    got = run(client, account, **fee)
    shorter, lower = got["sales"]
    assert shorter["units"] > lower["units"] > 1000  # into the second lot, which has a loss
    needs = [200_000 + o["fee"]["total"] for o in got["options"]]
    for row, need in zip(got["sales"], needs, strict=True):
        assert row["net"] == pytest.approx(row["gross"] - row["tax"])
        assert need <= row["net"] < need + 260
    assert any("has a loss" in w for w in got["warnings"])
    # One way alone (the bank's share for both): the same units, and the same bar as before.
    share = run(client, account, **fee, fee_way="share")
    assert share["sales"][0]["units"] == share["sales"][1]["units"] == lower["units"]
    assert bars(share)[1] == pytest.approx(bars(got)[1], abs=0.02)


def test_an_exempt_account_sells_and_ends_with_no_tax(client: TestClient, account: int) -> None:
    taxed = run(client, account)
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": True}
    assert client.put(f"/api/ledger/accounts/{account}/terms", json=terms).status_code == 204
    got = run(client, account)
    assert got["exempt"] is True
    assert [(s["units"], s["tax"]) for s in got["sales"]] == [(500, 0), (500, 0)]
    assert got["keep"]["money"] == pytest.approx(100_000 * 1.06**20)
    assert taxed["keep"]["money"] < 200 * taxed["sales"][0]["units"] * 1.06**20


def test_a_dollar_holding_is_in_shekels_and_says_what_it_assumes(
    client: TestClient, account: int
) -> None:
    add(client, account, "2026-01-05", kind="deposit", currency="USD", amount=200_000)
    add(
        client,
        account,
        "2026-01-05",
        kind="buy",
        currency="USD",
        symbol="AAPL",
        units=1000,
        price=100,
    )
    got = run(client, account, symbol="AAPL", price=150)
    assert got["currency"] == "USD"
    assert any("dollar moves with" in a for a in got["assumptions"])
    assert not any("dollar moves with" in a for a in run(client, account)["assumptions"])
    tried = {"account_id": account, "symbol": "AAPL", "price": 150, "net": 100_000}
    sale = client.post("/api/ledger/sale", json=tried).json()
    row = got["sales"][0]
    assert (row["units"], row["gross"]) == pytest.approx((sale["units"], sale["gross_ils"]))
    assert (row["tax"], row["net"]) == pytest.approx((sale["now"]["tax"], sale["now"]["net"]))


def test_what_cannot_be_sold_is_refused(client: TestClient, account: int) -> None:
    def refused(**changes: Any) -> tuple[int, str]:
        body = {"account_id": account, "symbol": "AAA", "price": 200} | changes
        got = post(client, "ledger/repay-mortgage", **body)
        return got.status_code, got.json()["detail"]

    assert refused(symbol="ZZZ") == (404, f"No ZZZ held in account {account}")
    status, detail = refused(price=20)
    assert status == 422
    assert "All of AAA is not enough" in detail
    assert refused(price=None)[1] == "No price of AAA: type one"
    status, detail = refused(amount=400_000)
    assert "repay up to it" in detail
    # Dollars from before the Bank of Israel's first rate.
    old = {"kind": "buy", "currency": "USD", "symbol": "OLD", "units": 5000, "amount": 5000}
    add(client, account, "1950-01-03", **old)
    assert "no shekel cost" in refused(symbol="OLD")[1]


def test_no_claude_tool_reads_it() -> None:
    source = inspect.getsource(catalog)
    assert "repay-mortgage" not in source
    assert "mortgage-history" not in source
    assert "planner/mortgage" not in source


def test_the_tracks_are_compared_on_the_holding(client: TestClient, account: int) -> None:
    """The picked track's row is its option; one whose fee the holding cannot pay has no bar."""
    linked = {"amount": 333_000, "months": 288, "rate_pct": 3.2, "linked": True}
    got = run(client, account, tracks=[*MORTGAGE["tracks"], linked])
    for way, option in zip(got["tracks"][0]["ways"], got["options"], strict=True):
        assert way["bars"][1] == option["bar"]["nominal_pct"]
        assert way["fee"] == option["fee"]["total"]
    assert all(way["bars"][1] is not None for way in got["tracks"][1]["ways"])
    # All of the holding leaves 30 above the repayment: no fee on the linked track, 60 on prime.
    tried = {"account_id": account, "symbol": "AAA", "price": 200, "units": 2000}
    net = client.post("/api/ledger/sale", json=tried).json()["now"]["net"]
    prime = {"amount": 400_000, "months": 288, "kind": "prime", "rate_pct": -0.5}
    tracks = [{**linked, "amount": 400_000}, prime]
    first, second = run(client, account, tracks=tracks, amount=net - 30)["tracks"]
    assert all(way["bars"][1] is not None for way in first["ways"])
    assert [way["bars"] for way in second["ways"]] == [[None] * 3] * 2
    assert [way["fee"] for way in second["ways"]] == [60, 60]


def swept(client: TestClient, **changes: Any) -> dict[str, Any]:
    job = post(client, "ledger/mortgage-history/job", **changes)
    assert job.status_code == 200, job.text
    ident = job.json()["id"]
    while client.get(f"/api/planner/jobs/{ident}").json()["state"] == "running":
        pass
    done = client.get(f"/api/ledger/mortgage-history/jobs/{ident}")
    assert done.status_code == 200, done.text
    return done.json()


def test_the_sweep_of_todays_portfolio(client: TestClient, account: int) -> None:
    """One dollar share held: the sweep of the Market tab's mix of it, but for the tax, whose index
    is the CPI and not the dollar, and the dividends."""
    for day, symbol, units in (("2026-01-05", "AAPL", 100), ("2026-01-05", "ZZZ", 10)):
        add(client, account, day, kind="deposit", currency="USD", amount=20_000)
        buy = {"kind": "buy", "currency": "USD", "symbol": symbol, "units": units, "price": 100}
        add(client, account, day, **buy)
    loan = {"tracks": [{"amount": 333_000, "months": 108, "rate_pct": 4.8}]}
    got = swept(client, **loan)
    assert got["own"] == 60
    assert [s["months"] for s in got["sweeps"]] == [60, 120, 180, 240]
    assert [(m["symbol"], m["weight_pct"]) for m in got["mix"]] == [("AAPL", 100)]
    assert got["mix"][0]["parts"][0]["symbol"] == "AAPL"
    said = " ".join(got["warnings"])
    assert "AAA: No daily prices" in said
    assert "ZZZ: No daily prices" in said
    assert "chosen knowing how they did" in said
    windows = got["sweeps"][0]["windows"]
    assert windows[0]["start"] >= got["since"]
    mix = {"assets": [{"symbol": "AAPL"}], "taxes": {"dividend_pct": 0}}
    same = post(client, "planner/mortgage/history", **loan, tax_pct=0, market=mix).json()
    free = swept(client, **loan, tax_pct=0)
    by_day = {w["start"]: w["ways"] for w in same["sweeps"][0]["windows"]}
    shared = [w for w in free["sweeps"][0]["windows"] if w["start"] in by_day]
    assert len(shared) > 50
    for w in shared:
        for mine, theirs in zip(w["ways"], by_day[w["start"]], strict=True):
            assert mine["fee"] == theirs["fee"]
            assert mine["earned_pct"] == pytest.approx(theirs["earned_pct"], abs=0.2)


def test_a_portfolio_with_no_prices_has_no_sweep(client: TestClient, account: int) -> None:
    assert account
    got = post(client, "ledger/mortgage-history/job")
    assert got.status_code == 422
    assert got.json()["detail"] == "No security of today's portfolio has daily prices"
