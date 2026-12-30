"""XY14 and XY15 (ADR 0194): ``/api/ledger`` allocation, targets, plan, account terms, risk,
income and the carried loss."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.ledger_allocation import PAID_WITHIN, israel_today
from app.data.calendar_events import CalendarEvent
from app.errors import DataUnavailableError
from app.models.symbols import SymbolInfo


def _account(
    client: TestClient, kind: str = "brokerage", currency: str = "ILS", name: str = "A"
) -> int:
    made = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": currency, "kind": kind}
    )
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _add(client: TestClient, account: int, **body: object) -> None:
    made = client.post("/api/ledger/transactions", json={"account_id": account, **body})
    assert made.status_code == 201, made.text


def _get(client: TestClient, path: str) -> Any:
    got = client.get(f"/api/ledger/{path}")
    assert got.status_code == 200, got.text
    return got.json()


def _brokerage(client: TestClient) -> int:
    """5,000 shekels in, 10 AAA bought for $1,010 at the day's rate (a dollar deposit first)."""
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2026-01-26")
    _add(client, a, kind="deposit", currency="USD", amount=1010, day="2026-01-26")
    _add(client, a, kind="buy", currency="USD", symbol="AAA", units=10, price=101, day="2026-01-26")
    return a


def test_an_empty_ledger_has_an_empty_allocation(client: TestClient) -> None:
    body = _get(client, "allocation")
    assert body["total"] == 0
    assert set(body["dimensions"]) == {"holding", "asset_type", "sector", "currency", "account"}
    assert all(rows == [] for rows in body["dimensions"].values())
    assert body["active"] is None


def test_the_allocation_adds_up_to_performances_last_value(client: TestClient) -> None:
    _brokerage(client)
    body = _get(client, "allocation")
    last = _get(client, "performance?currency=ILS&benchmark=")["value"][-1]
    assert body["total"] == pytest.approx(last)
    holding = {g["name"]: g for g in body["dimensions"]["holding"]}
    assert set(holding) == {"AAA", "Cash"}
    assert sum(g["weight"] for g in holding.values()) == pytest.approx(1)
    assert {g["name"] for g in body["dimensions"]["asset_type"]} == {"Stocks", "Cash"}
    assert {g["name"] for g in body["dimensions"]["currency"]} == {"USD", "ILS"}
    assert len(body["tradable"]) == 1


def test_targets_that_do_not_sum_to_100_are_refused(client: TestClient) -> None:
    bad = client.put("/api/ledger/targets/holding", json={"weights": {"AAA": 60, "Cash": 30}})
    assert bad.status_code == 422
    assert "90" in bad.json()["detail"]
    assert client.put("/api/ledger/targets/holding", json={"weights": {}}).status_code == 422
    neg = client.put("/api/ledger/targets/holding", json={"weights": {"AAA": 110, "Cash": -10}})
    assert neg.status_code == 422
    assert client.put("/api/ledger/targets/nope", json={"weights": {"A": 100}}).status_code == 422


def test_targets_are_kept_per_dimension_one_active(client: TestClient) -> None:
    _brokerage(client)
    ok = client.put("/api/ledger/targets/holding", json={"weights": {"AAA": 80, "Cash": 20}})
    assert ok.status_code == 204
    put = client.put("/api/ledger/targets/currency", json={"weights": {"USD": 50, "ILS": 50}})
    assert put.status_code == 204
    body = _get(client, "allocation")
    assert body["active"] == "currency"
    assert body["targets"]["holding"] == {"AAA": 80, "Cash": 20}
    aaa = next(g for g in body["dimensions"]["holding"] if g["name"] == "AAA")
    assert aaa["target"] == pytest.approx(0.8)
    assert aaa["drift"] == pytest.approx(aaa["weight"] - 0.8)
    assert client.delete("/api/ledger/targets/currency").status_code == 204
    assert client.delete("/api/ledger/targets/currency").status_code == 404
    assert _get(client, "allocation")["active"] is None


def test_deleting_an_account_drops_the_account_targets_that_name_it(client: TestClient) -> None:
    """The account dimension's targets are kept by name: without the deleted account's line they
    no longer sum to 100 (a plan would sell the rest), so they go; others stay."""
    _brokerage(client)
    b = _account(client, name="B")
    c = _account(client, name="C")
    weights = {"A": 60, "B": 40}
    assert client.put("/api/ledger/targets/account", json={"weights": weights}).status_code == 204
    assert client.delete(f"/api/ledger/accounts/{c}").status_code == 204
    assert _get(client, "allocation")["targets"]["account"] == weights
    assert client.delete(f"/api/ledger/accounts/{b}").status_code == 204
    assert "account" not in _get(client, "allocation")["targets"]


def test_an_empty_fund_is_not_an_account_new_money_goes_to(client: TestClient) -> None:
    a = _brokerage(client)
    _account(client, kind="pension", name="P")
    assert _get(client, "allocation")["tradable"] == [a]
    pension = _account(client, kind="pension", name="With deposits")
    _add(client, pension, kind="deposit", currency="ILS", amount=1_000, day="2026-01-26")
    assert _get(client, "allocation")["tradable"] == [a]
    own = _account(client, kind="investment_provident_fund", name="Self-directed")
    _add(client, own, kind="deposit", currency="ILS", amount=50_000, day="2026-01-26")
    assert _get(client, "allocation")["tradable"] == [a, own]


def test_the_plan_is_a_list_and_writes_nothing(client: TestClient) -> None:
    a = _brokerage(client)
    nothing = client.post("/api/ledger/plan", json={"dimension": "holding"})
    assert nothing.status_code == 422
    client.put("/api/ledger/targets/holding", json={"weights": {"AAA": 90, "Cash": 10}})
    before = _get(client, "transactions")
    got = client.post(
        "/api/ledger/plan",
        json={"dimension": "holding", "mode": "with_sales", "new_money": 1000, "account_id": a},
    )
    assert got.status_code == 200, got.text
    plan = got.json()
    assert plan["trades"]
    assert {t["side"] for t in plan["trades"]} == {"buy"}
    assert all(float(t["units"]).is_integer() for t in plan["trades"])
    assert plan["cost"] == pytest.approx(plan["fees"] + plan["tax"])
    assert {g["name"] for g in plan["after"]} == {"AAA", "Cash"}
    assert _get(client, "transactions") == before


def test_new_money_must_go_to_an_account_that_trades(client: TestClient) -> None:
    _brokerage(client)
    fund = _account(client, "study_fund", name="Fund")
    _add(client, fund, kind="balance", currency="ILS", amount=10_000, day="2026-01-26")
    client.put("/api/ledger/targets/holding", json={"weights": {"AAA": 100}})
    refused = client.post(
        "/api/ledger/plan", json={"dimension": "holding", "new_money": 100, "account_id": fund}
    )
    assert refused.status_code == 422


def test_an_accounts_fee_and_exemption(client: TestClient) -> None:
    a = _account(client)
    fund = _account(client, "study_fund", name="Fund")
    terms = _get(client, "terms")
    assert (terms[str(a)]["exempt"], terms[str(fund)]["exempt"]) == (False, True)
    body = {"fee_min": 15, "fee_pct": 0.1, "tax_exempt": True}
    assert client.put(f"/api/ledger/accounts/{a}/terms", json=body).status_code == 204
    assert client.put("/api/ledger/accounts/99/terms", json=body).status_code == 404
    got = _get(client, "terms")[str(a)]
    assert (got["fee_min"], got["fee_pct"], got["tax_exempt"], got["exempt"]) == (
        15,
        0.1,
        True,
        True,
    )
    assert client.delete(f"/api/ledger/accounts/{a}").status_code == 204
    assert str(a) not in _get(client, "terms")


def test_the_risk_lists_its_rules(client: TestClient) -> None:
    _brokerage(client)
    body = _get(client, "risk")
    assert [c["rule"] for c in body["checks"]] == [
        "holding",
        "currency",
        "sector",
        "var_share",
        "top5",
        "drift",
        "us_assets",
    ]
    holding = body["checks"][0]
    assert holding["name"] == "AAA"
    assert holding["threshold"] == pytest.approx(0.20)
    assert body["level"] == pytest.approx(0.95)
    assert body["riskless"] > 0
    # The test bars are short: AAA is left out with its reason, never valued as riskless.
    assert body["var_normal"] is None or body["periods"] >= 60
    if body["var_normal"] is None:
        assert any(e["name"] == "AAA" for e in body["excluded"])


def test_income_and_the_tax_years(client: TestClient) -> None:
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2025-01-02")
    _add(
        client, a, kind="buy", currency="ILS", symbol="AAA", units=10, amount=1000, day="2025-01-02"
    )
    _add(
        client,
        a,
        kind="sell",
        currency="ILS",
        symbol="AAA",
        units=10,
        amount=1500,
        day="2025-06-02",
    )
    _add(
        client,
        a,
        kind="dividend",
        currency="ILS",
        symbol="AAA",
        amount=100,
        tax=25,
        day="2025-03-02",
    )
    interest = {"kind": "interest", "currency": "ILS", "amount": 40, "tax": 6}
    _add(client, a, **interest, day="2025-04-01")
    body = _get(client, "income")
    assert [(m["month"], m["net"]) for m in body["months"]] == [("2025-03", 75), ("2025-04", 0)]
    assert [(m["interest"], m["interest_withheld"]) for m in body["months"]] == [(0, 0), (34, 6)]
    y2025 = next(y for y in body["years"] if y["year"] == 2025)
    assert y2025["net"] > 0  # by the law, the CPI's rise comes off the 500
    assert y2025["tax"] == pytest.approx(0.25 * y2025["taxable"])
    assert y2025["dividends"] == 100
    assert body["tax_base"] == "law"
    assert body["not_modelled"]
    assert (
        client.put("/api/ledger/carried-loss", json={"amount": 200, "year": 2025}).status_code
        == 204
    )
    again = next(y for y in _get(client, "income")["years"] if y["year"] == 2025)
    assert again["carried_in"] == 200
    assert again["taxable"] == pytest.approx(max(y2025["taxable"] - 200, 0))
    assert client.delete("/api/ledger/carried-loss").status_code == 204
    assert client.delete("/api/ledger/carried-loss").status_code == 404
    assert (
        client.put("/api/ledger/carried-loss", json={"amount": -1, "year": 2025}).status_code == 422
    )


def test_an_exempt_account_is_out_of_the_tax_years(client: TestClient) -> None:
    a = _account(client, "study_fund")
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2025-01-02")
    _add(
        client, a, kind="buy", currency="ILS", symbol="AAA", units=10, amount=1000, day="2025-01-02"
    )
    _add(
        client,
        a,
        kind="sell",
        currency="ILS",
        symbol="AAA",
        units=10,
        amount=1500,
        day="2025-06-02",
    )
    assert all(y["net"] == 0 for y in _get(client, "income")["years"])


def test_the_nominal_base_from_settings_taxes_the_nominal_gain(client: TestClient) -> None:
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2025-01-02")
    _add(
        client, a, kind="buy", currency="ILS", symbol="AAA", units=10, amount=1000, day="2025-01-02"
    )
    _add(
        client,
        a,
        kind="sell",
        currency="ILS",
        symbol="AAA",
        units=10,
        amount=1500,
        day="2025-06-02",
    )
    doc = client.get("/api/settings").json()
    doc["settings"]["portfolio"]["tax_base"] = "nominal"
    saved = client.put(
        "/api/settings", json={"revision": doc["revision"], "settings": doc["settings"]}
    )
    assert saved.status_code == 200, saved.text
    body = _get(client, "income")
    assert body["tax_base"] == "nominal"
    assert next(y for y in body["years"] if y["year"] == 2025)["net"] == pytest.approx(500)


def _settings(client: TestClient, **planner: object) -> None:
    doc = client.get("/api/settings").json()
    doc["settings"]["planner"] |= planner
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    saved = client.put("/api/settings", json=body)
    assert saved.status_code == 200, saved.text


def test_the_tax_years_follow_the_securities_and_the_loss_rules(client: TestClient) -> None:
    """Two shares in shekels, nominal: CCC gains 10,000, BBB loses 10,000 and pays 4,000 whose tax
    a bank in Israel withheld. Israeli, the year owes nothing. BBB set to an issuer abroad, its loss
    is spent on its dividend first, which gives that tax back, and 4,000 of the gain are taxed.
    Settings > Tax then makes the same year strict, and lenient."""
    a = _account(client)
    doc = client.get("/api/settings").json()
    doc["settings"]["portfolio"]["tax_base"] = "nominal"
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200
    _add(client, a, kind="deposit", currency="ILS", amount=50_000, day="2025-01-02")
    for symbol, cost, sold in (("BBB", 20_000, 10_000), ("CCC", 10_000, 20_000)):
        trade = {"currency": "ILS", "symbol": symbol, "units": 10}
        _add(client, a, kind="buy", **trade, amount=cost, day="2025-01-02")
        _add(client, a, kind="sell", **trade, amount=sold, day="2025-06-02")
    paid = {"currency": "ILS", "symbol": "BBB", "amount": 4_000, "tax": 1_000}
    _add(client, a, kind="dividend", **paid, day="2025-03-02")

    def year() -> tuple[float, float, float]:
        got = next(y for y in _get(client, "income")["years"] if y["year"] == 2025)
        return got["taxable"], got["against_dividends"], got["refund"]

    def said() -> list[tuple[str, str, bool]]:
        listed = _get(client, "income")["securities"]
        return [(s["symbol"], s["country"], s["checked"]) for s in listed]

    def set_country(country: str) -> None:
        put = client.put(
            "/api/ledger/securities", json={"BBB": {"kind": "share", "country": country}}
        )
        assert put.status_code == 204, put.text

    # The test universe has BBB in dollars: American until the user says otherwise.
    assert said() == [("BBB", "US", False), ("CCC", "IL", False)]
    assert _get(client, "securities") == {}  # a suggestion is not the user's word
    set_country("IL")
    assert said() == [("BBB", "IL", True), ("CCC", "IL", False)]
    assert year() == (0, 0, 0)
    set_country("US")
    assert year() == (4_000, 4_000, 1_000)
    strict = {"set_off": True, "foreign_first": True, "dividends": False, "funds": False}
    _settings(client, losses={**strict, "carry": False})
    assert year() == (4_000, 4_000, 0)
    assert _get(client, "income")["losses"]["dividends"] is False
    _settings(client, losses={**strict, "set_off": False, "carry": False})
    assert year() == (10_000, 0, 0)
    _settings(client, losses={**strict, "foreign_first": False, "dividends": True, "carry": True})
    assert year() == (0, 0, 0)


def test_a_security_of_an_unknown_kind_or_country_is_refused(client: TestClient) -> None:
    for issuer in ({"kind": "bond", "country": "IL"}, {"kind": "share", "country": "France"}):
        put = client.put("/api/ledger/securities", json={"AAA": issuer})
        assert put.status_code == 422


def test_a_day_after_utcs_today_still_counts(client: TestClient) -> None:
    """A deposit typed with Israel's date just after midnight is UTC's tomorrow."""
    tomorrow = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=1000, day=tomorrow)
    assert _get(client, "allocation")["total"] == pytest.approx(1000)
    assert _get(client, "performance?currency=ILS&benchmark=")["value"][-1] == pytest.approx(1000)


def test_the_plan_never_buys_a_pair(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def pair(info: SymbolInfo) -> bool:
        return info.symbol == "BBB"

    monkeypatch.setattr("app.api.ledger_allocation.is_pair", pair)
    a = _brokerage(client)
    client.put("/api/ledger/targets/holding", json={"weights": {"AAA": 50, "BBB": 50}})
    got = client.post(
        "/api/ledger/plan",
        json={"dimension": "holding", "new_money": 1000, "account_id": a},
    )
    assert got.status_code == 200, got.text
    assert "BBB" not in {t["symbol"] for t in got.json()["trades"]}
    assert "BBB" in {u["group"] for u in got.json()["unfilled"]}


def test_a_holding_with_no_price_is_listed_as_not_covered(client: TestClient) -> None:
    a = _account(client)
    _add(client, a, kind="deposit", currency="ILS", amount=5000, day="2025-01-02")
    _add(
        client, a, kind="buy", currency="ILS", symbol="ZZZ", units=10, amount=1000, day="2025-01-02"
    )
    assert "ZZZ" in _get(client, "income")["not_covered"]


def test_a_plan_with_dollars_needs_the_dollar_rate(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(_: object) -> object:
        raise DataUnavailableError("no rate")

    a = _brokerage(client)
    client.put("/api/ledger/targets/holding", json={"weights": {"AAA": 90, "Cash": 10}})
    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", missing)
    got = client.post("/api/ledger/plan", json={"dimension": "holding", "account_id": a})
    assert got.status_code == 422
    assert "dollar rate" in got.json()["detail"]


def test_a_planner_start_is_the_value_the_mix_and_the_cost_share(client: TestClient) -> None:
    """XY16: the accounts that trade by default; the value (cash in) is the allocation's total,
    the mix the holdings by value, the cost share the lots' shekel cost and the cash over it."""
    _brokerage(client)
    fund = _account(client, "study_fund", name="Fund")
    basket = {"members": [{"symbol": "AAA", "weight": 100}], "hedged": 100}
    assert client.put(f"/api/ledger/baskets/{fund}", json=basket).status_code == 204
    _add(client, fund, kind="balance", currency="ILS", amount=3000, day="2026-01-26")
    start = _get(client, "start")
    allocation = _get(client, "allocation")
    held = {g["name"]: g["value"] for g in allocation["dimensions"]["holding"]}
    assert start["accounts"] == [1]
    assert start["assets"] == [{"symbol": "AAA", "weight": pytest.approx(100), "currency": "USD"}]
    assert start["left_out"] == []
    [aaa] = _get(client, "holdings")["holdings"]
    cost = aaa["cost_ils"] + held["Cash"]
    assert start["cost_share_pct"] == pytest.approx(100 * cost / start["value"])
    assert not any("fund's cost" in w for w in start["warnings"])
    both = client.get("/api/ledger/start", params={"accounts": [1, fund]}).json()
    assert both["accounts"] == [1, fund]
    assert both["value"] == pytest.approx(allocation["total"])
    assert both["value"] > start["value"]
    assert any("fund's cost" in w for w in both["warnings"])


def test_a_planner_start_leaves_a_symbol_without_bars_out_and_warns_on_a_fund(
    client: TestClient,
) -> None:
    """XY16: a holding with no bars stays in the value, out of the mix; a fund by its balances
    has no lots, so its value counts as cost, with the warning."""
    a = _brokerage(client)
    _add(client, a, kind="buy", currency="USD", symbol="ZZZQ", units=1, amount=50, day="2026-01-05")
    fund = _account(client, "study_fund", name="Fund")
    _add(client, fund, kind="balance", currency="ILS", amount=3000, day="2026-01-26")
    start = _get(client, "start")
    assert start["left_out"] == ["ZZZQ"]
    assert [x["symbol"] for x in start["assets"]] == ["AAA"]
    assert not any("fund's cost" in w for w in start["warnings"])
    both = client.get("/api/ledger/start", params={"accounts": [a, fund]}).json()
    assert both["value"] == pytest.approx(start["value"] + 3000)
    assert any("fund's cost" in w for w in both["warnings"])
    fund_only = client.get("/api/ledger/start", params={"accounts": [fund]}).json()
    assert (fund_only["assets"], fund_only["cost_share_pct"]) == ([], 100)


def test_a_dividend_in_shekels_from_abroad_owes_israels_tax_too(client: TestClient) -> None:
    """RM11's review: with no Israeli tax withheld, a dividend of an issuer abroad owed Israel's
    part in dollars only, while Form 1324 listed it in shekels as well."""
    a = _account(client)
    _add(
        client, a, kind="buy", currency="ILS", symbol="FOR", units=10, amount=1000, day="2025-01-02"
    )
    issuers = {"FOR": {"kind": "share", "country": "US"}}
    assert client.put("/api/ledger/securities", json=issuers).status_code == 204
    _add(
        client,
        a,
        kind="dividend",
        currency="ILS",
        symbol="FOR",
        amount=1000,
        tax=100,
        day="2025-03-02",
    )

    def owed() -> tuple[float, float]:
        year = next(y for y in _get(client, "income")["years"] if y["year"] == 2025)
        return year["owed"], year["withheld"]

    assert owed() == (0, 100)  # a bank's in Israel: its 100 were Israel's
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": None, "tax_withheld": False}
    assert client.put(f"/api/ledger/accounts/{a}/terms", json=terms).status_code == 204
    assert owed() == (pytest.approx(150), 100)


@pytest.mark.parametrize(
    ("sold_for", "withheld", "owed", "left"),
    [
        # A loss of 2,000: 25% of the 8,000 left is 2,000, less the 1,500 withheld there.
        (8_000, False, 500, 0),
        # Of 7,000: 750 on the 3,000 left, and the other 750 stay for five years.
        (3_000, False, 0, 750),
        # The bank took 1,000 at the dividend: 500 and 1,000 of it come back.
        (8_000, True, -500, 0),
        (3_000, True, -1_000, 750),
    ],
)
def test_the_whole_foreign_tax_stands_against_what_a_loss_left_of_the_dividends(
    client: TestClient, sold_for: int, withheld: bool, owed: int, left: int
) -> None:
    """ADR 0250, by hand: a dividend of 10,000 from abroad with 1,500 withheld there."""
    a = _account(client)
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": None, "tax_withheld": withheld}
    assert client.put(f"/api/ledger/accounts/{a}/terms", json=terms).status_code == 204
    issuers = {"FOR": {"kind": "share", "country": "US"}}
    row = {"currency": "USD", "symbol": "FOR"}
    _add(client, a, **row, kind="buy", units=10, amount=10_000, day="2025-01-02")
    assert client.put("/api/ledger/securities", json=issuers).status_code == 204
    _add(client, a, **row, kind="dividend", amount=10_000, tax=1_500, day="2025-01-02")
    _add(client, a, **row, kind="sell", units=10, amount=sold_for, day="2025-01-02")

    def year() -> dict[str, Any]:
        return next(y for y in _get(client, "income")["years"] if y["year"] == 2025)

    got = year()
    rate = got["dividends"] / 10_000  # shekels to a dollar that day
    assert got["left_to_pay"] == pytest.approx(owed * rate)
    assert got["foreign_left"] == pytest.approx(left * rate, abs=1e-6)
    assert got["foreign_left_until"] == 2030
    _settings(client, losses={"pro_rata_credit": True})
    got = year()
    kept = 0.10 * sold_for - (1_000 if withheld else 0)
    assert got["left_to_pay"] == pytest.approx(kept * rate)
    assert got["foreign_left"] == 0


def test_a_row_dated_ahead_hides_no_dividend_expected_before_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RM11's review: the list began on the ledger's last day, not today."""
    asked: list[date] = []

    def events(_: object, start: date, *rest: object) -> list[object]:
        asked.append(start)
        return []

    monkeypatch.setattr("app.data.calendar_events.CalendarStore.events", events)
    a = _account(client)
    ahead = israel_today() + timedelta(days=4)
    _add(client, a, kind="deposit", currency="ILS", amount=1000, day=ahead.isoformat())
    _get(client, "income?fetch=false")
    # From the ones that may still be unpaid (DH5), counted from today.
    assert asked == [israel_today() - timedelta(days=PAID_WITHIN)]


def test_an_announced_dividend_is_expected_until_it_is_paid_or_in_the_ledger(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DH5: the days between the ex date and the payment, on the units held before the first."""
    now = israel_today()

    def day(n: int) -> date:
        return now + timedelta(days=n)

    def events(*_: object) -> list[CalendarEvent]:
        return [
            CalendarEvent(day(ex), "dividend", "alpaca", "AAA", "", amount=1.0, pay_date=paid)
            for ex, paid in [
                (-40, day(1)),  # before the buy
                (-20, day(-1)),  # paid, and never typed
                (-10, day(5)),
                (-9, None),  # no day of payment, and its ex date has passed
                (3, day(9)),
            ]
        ]

    monkeypatch.setattr("app.data.calendar_events.CalendarStore.events", events)
    a = _account(client)
    trade = {"currency": "USD", "symbol": "AAA", "price": 100}
    _add(client, a, kind="deposit", currency="USD", amount=5000, day=day(-31).isoformat())
    _add(client, a, kind="buy", units=10, day=day(-30).isoformat(), **trade)
    _add(client, a, kind="sell", units=4, day=day(-10).isoformat(), **trade)

    def expected() -> list[tuple[str, float]]:
        return [(e["day"], e["units"]) for e in _get(client, "income?fetch=false")["expected"]]

    coming = (day(3).isoformat(), 6)
    assert expected() == [(day(-10).isoformat(), 10), coming]
    dividend = {"kind": "dividend", "currency": "USD", "symbol": "AAA", "amount": 10}
    # Typed ahead, it was not received yet, and it does not hide the announced one.
    _add(client, a, **dividend, day=day(5).isoformat())
    assert expected() == [(day(-10).isoformat(), 10), coming]
    assert _get(client, "income?fetch=false")["months"] == []
    # A row stands for one announced dividend: the one paid nearest to its day (DH9).
    _add(client, a, **dividend, day=day(-1).isoformat())
    assert expected() == [(day(-10).isoformat(), 10), coming]
    _add(client, a, **dividend, day=now.isoformat())
    assert expected() == [coming]
    got = _get(client, "income?fetch=false")
    assert sum(m["gross"] > 0 for m in got["months"]) == len(got["months"]) > 0
    assert any(
        w.startswith("1 payment of dividends or interest typed ahead") for w in got["warnings"]
    )


def test_a_dividend_typed_in_one_account_leaves_the_others_expected(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = israel_today()
    ex, pay = now - timedelta(days=5), now + timedelta(days=2)

    def events(*_: object) -> list[CalendarEvent]:
        return [CalendarEvent(ex, "dividend", "alpaca", "AAA", "", amount=1.0, pay_date=pay)]

    monkeypatch.setattr("app.data.calendar_events.CalendarStore.events", events)
    first, second = _account(client, name="One"), _account(client, name="Two")
    for account, units in ((first, 10), (second, 3)):
        day = (now - timedelta(days=30)).isoformat()
        _add(client, account, kind="opening_lot", currency="USD", symbol="AAA", units=units,
             amount=100, day=day)  # fmt: skip
    paid = {"kind": "dividend", "currency": "USD", "symbol": "AAA", "amount": 10}
    _add(client, first, **paid, day=now.isoformat())
    assert [e["units"] for e in _get(client, "income?fetch=false")["expected"]] == [3]


def test_the_allocation_by_day_is_refused_with_no_dollar_rate(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dollar is not a shekel: as Performance (ADR 0274)."""
    _brokerage(client)

    def no_rate(_: object) -> None:
        raise DataUnavailableError("nothing kept")

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", no_rate)
    for path in ("performance?benchmark=", "allocation/days"):
        got = client.get(f"/api/ledger/{path}")
        assert (got.status_code, "No Bank of Israel dollar rate" in got.text) == (422, True)


DIMENSIONS = ("holding", "asset_type", "sector", "currency", "account")


def test_the_allocation_by_day_ends_with_the_table_and_adds_up_to_performance(
    e2e_client: TestClient,
) -> None:
    """DH5, in every dimension: a split, a sale, a fund with a basket and one without, a symbol
    with no bars and a transaction typed ahead."""
    client = e2e_client
    a = _account(client, currency="USD", name="Broker")
    _add(client, a, kind="deposit", currency="USD", amount=9000, day="2026-01-05")
    buy = {"kind": "buy", "currency": "USD", "day": "2026-01-06"}
    _add(client, a, **buy, symbol="AAPL", units=10, price=200)
    _add(client, a, **buy, symbol="MSFT", units=5, price=400)
    _add(client, a, kind="split", currency="USD", symbol="MSFT", ratio=2, day="2026-03-02")
    sell = {"kind": "sell", "currency": "USD", "day": "2026-05-04"}
    _add(client, a, **sell, symbol="AAPL", units=10, price=210)
    _add(client, a, **buy, symbol="NOBARS", units=3, price=50)
    fund = _account(client, kind="study_fund", name="Study")
    _add(client, fund, kind="balance", currency="ILS", amount=8000, day="2026-02-01")
    basket = {
        "members": [{"symbol": "SPY", "weight": 60}, {"symbol": "AAPL", "weight": 30}],
        "cash": 10,
        "hedged": 50,
    }
    assert client.put(f"/api/ledger/baskets/{fund}", json=basket).status_code == 204
    pension = _account(client, kind="pension", name="Cash")
    _add(client, pension, kind="balance", currency="ILS", amount=3000, day="2026-02-01")
    ahead = (datetime.now(UTC) + timedelta(days=20)).date().isoformat()
    _add(client, a, kind="deposit", currency="USD", amount=100, day=ahead)

    table = _get(client, "allocation")["dimensions"]
    whole = _get(client, "performance?currency=ILS&benchmark=")
    for dimension in DIMENSIONS:
        got = _get(client, f"allocation/days?dimension={dimension}")
        assert got["days"] == whole["days"]
        assert got["rest"] is None
        values = {g["name"]: g["values"] for g in got["groups"]}
        assert [sum(v) for v in zip(*values.values(), strict=True)] == pytest.approx(whole["value"])
        last = {name: v[-1] for name, v in values.items() if abs(v[-1]) > 1e-6}
        assert last == pytest.approx({g["name"]: g["value"] for g in table[dimension]})
    holdings = _get(client, "allocation/days")
    by = {g["name"]: dict(zip(holdings["days"], g["values"], strict=True))
          for g in holdings["groups"]}  # fmt: skip
    # Sold in May, and still a part of the past; what is left of it is the fund's.
    assert by["AAPL"]["2026-05-03"] > 1.2 * by["AAPL"]["2026-05-04"] > 0


def test_eight_groups_by_themselves_and_the_rest_together(e2e_client: TestClient) -> None:
    accounts = [_account(e2e_client, kind="cash", name=f"A{k}") for k in range(9)]
    for k, a in enumerate(accounts):
        _add(e2e_client, a, kind="deposit", currency="ILS", amount=1000 - k, day="2026-01-05")
    nine = _get(e2e_client, "allocation/days?dimension=account")
    assert [g["name"] for g in nine["groups"]] == [f"A{k}" for k in range(9)]
    assert nine["rest"] is None
    small = _account(e2e_client, kind="cash", name="Small")
    _add(e2e_client, small, kind="deposit", currency="ILS", amount=5, day="2026-01-06")
    ten = _get(e2e_client, "allocation/days?dimension=account")
    assert [g["name"] for g in ten["groups"]] == [f"A{k}" for k in range(8)]
    assert ten["rest"]["name"] == "2 others"
    assert ten["rest"]["values"][:2] == [992, 997]


def test_an_empty_ledger_has_no_allocation_by_day(client: TestClient) -> None:
    assert _get(client, "allocation/days") == {"days": [], "groups": [], "rest": None}
    assert client.get("/api/ledger/allocation/days?dimension=nope").status_code == 422
