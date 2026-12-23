"""``/api/ledger/theses``, ``/reviews``, ``/rules``, ``/answers`` and ``/trades`` (RM9, ADR 0242),
on the synthetic E2E prices: AAPL since 2001, SPY since 2021 and the dollar's rate since 2015."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.ledger_allocation import israel_day, israel_today
from app.planner.deposits import add_months
from app.storage.ledger import LedgerStore
from app.tools import catalog
from tests.api.test_ledger_decisions import account, add

WHY = {"why": "Cheap for its cash flow", "sell_when": "Margins under 30%"}


def get(client: TestClient, path: str, **params: Any) -> Any:
    got = client.get(f"/api/ledger/{path}", params=params)
    assert got.status_code == 200, got.text
    return got.json()


def send(client: TestClient, method: str, path: str, body: Any = None, status: int = 204) -> Any:
    got = client.request(method, f"/api/ledger/{path}", json=body)
    assert got.status_code == status, got.text
    return got.json() if status in (200, 201) else got.text


def switch(client: TestClient, rule: str, value: float | None) -> None:
    send(client, "PUT", f"rules/{rule}", {"value": value})


def one(client: TestClient, rule: str, **params: Any) -> dict[str, Any]:
    return next(r for r in get(client, "rules", **params)["rules"] if r["rule"] == rule)


@pytest.fixture
def at(e2e_client: TestClient) -> Callable[[str], None]:
    """Sets the day the ledger's own clock is on (a thesis' and a rule's); today's stays."""
    store = cast("LedgerStore", cast("FastAPI", e2e_client.app).state.ledger)

    def on(day: str) -> None:
        moment = datetime.fromisoformat(f"{day}T12:00:00+00:00").timestamp()
        store._clock = lambda: moment  # pyright: ignore[reportPrivateUsage]

    return on


def trade(account_id: int, kind: str, day: str, symbol: str, units: float, price: float,
          **more: Any) -> dict[str, Any]:  # fmt: skip
    body = {"account_id": account_id, "kind": kind, "day": day, "currency": "USD"}
    return body | {"symbol": symbol, "units": units, "price": price} | more


# Theses


def test_a_thesis_is_kept_in_versions(e2e_client: TestClient, at: Callable[[str], None]) -> None:
    usd = account(e2e_client, "Broker")
    model = account(e2e_client, "Model", "model")
    add(e2e_client, usd, "opening_lot", "2023-01-09", symbol="AAPL", units=9, price=100)
    add(e2e_client, usd, "buy", "2024-02-05", symbol="AAPL", units=1, price=100)
    add(e2e_client, model, "buy", "2024-02-05", symbol="MSFT", units=1, price=100)
    at("2024-03-01")
    send(e2e_client, "POST", "theses/aapl", WHY | {"review": "2099-01-01"})
    at("2025-03-01")
    send(e2e_client, "POST", "theses/AAPL", {"why": "  Still cheap  "})
    send(e2e_client, "POST", "theses/SPY", WHY)
    got = get(e2e_client, "theses")
    aapl, spy = got["symbols"]  # the Model portfolio's is not here
    assert got["next_review"] == add_months(israel_today(), 12).isoformat()
    assert (aapl["symbol"], aapl["held"], aapl["bought"]) == ("AAPL", True, "2023-01-09")
    assert aapl["versions"] == [
        {
            "written": "2025-03-01",
            "why": "Still cheap",
            "sell_when": "",
            "review": got["next_review"],
        },
        {"written": "2024-03-01", "review": "2099-01-01"} | WHY,
    ]
    assert (spy["symbol"], spy["held"], spy["bought"]) == ("SPY", False, None)
    send(e2e_client, "DELETE", "theses/AAPL")
    assert get(e2e_client, "theses")["symbols"][0]["versions"] == []  # held, with none written
    send(e2e_client, "DELETE", "theses/AAPL", status=404)


def test_a_thesis_the_server_refuses(e2e_client: TestClient) -> None:
    yesterday = (israel_today() - timedelta(days=1)).isoformat()
    for bad in ({"why": " "}, {"why": "x" * 501}, {"why": "x", "written": "2020-01-01"}):
        send(e2e_client, "POST", "theses/AAPL", bad, status=422)
    assert "has passed" in send(
        e2e_client, "POST", "theses/AAPL", WHY | {"review": yesterday}, status=422
    )
    assert get(e2e_client, "theses")["symbols"] == []


def test_a_review_is_due_from_its_day_for_what_is_held(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "buy", "2024-02-05", symbol="AAPL", units=1, price=100)
    today = israel_today().isoformat()
    for symbol in ("AAPL", "SPY"):
        send(e2e_client, "POST", f"theses/{symbol}", WHY | {"review": today})
    assert get(e2e_client, "reviews") == [{"symbol": "AAPL", "review": today}]
    send(e2e_client, "POST", "theses/AAPL", WHY)  # still holds
    assert get(e2e_client, "reviews") == []


# Rules


def test_every_rule_is_off_at_first(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "buy", "2024-02-05", symbol="AAPL", units=1, price=100, fee=50)
    got = get(e2e_client, "rules")
    assert (got["index"], got["breaches"], got["warnings"]) == ("SPY", [], [])
    assert [(r["rule"], r["value"], r["first"]) for r in got["rules"]] == [
        ("weight", None, 20),
        ("pace", None, 3),
        ("held", None, 90),
        ("back", None, 30),
        ("thesis", None, 0),
        ("fee", None, 0.5),
        ("rise", None, 20),
        ("fall", None, 10),
    ]
    body = {"transaction": trade(usd, "buy", "2024-02-06", "AAPL", 1, 100, fee=50)}
    assert send(e2e_client, "POST", "rules/check", body, status=200) == []


def test_a_limit_out_of_its_range_and_a_rule_nobody_knows(e2e_client: TestClient) -> None:
    for rule, value in (("weight", 101), ("held", 0), ("thesis", 1), ("fee", -1)):
        send(e2e_client, "PUT", f"rules/{rule}", {"value": value}, status=422)
    send(e2e_client, "PUT", "rules/luck", {"value": 1}, status=422)
    assert {r["value"] for r in get(e2e_client, "rules")["rules"]} == {None}


def test_the_trades_since_a_rule_and_before_it(
    e2e_client: TestClient, at: Callable[[str], None]
) -> None:
    """A commission limit of 1% from June, of 3% from September: a trade of 2% broke it in July and
    kept it in October; the one of 5% in May is before it, by today's 3%."""
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2024-01-02", amount=10_000)
    for day, fee in (("2024-05-06", 5), ("2024-07-08", 2), ("2024-10-07", 2)):
        add(e2e_client, usd, "buy", day, symbol="AAPL", units=1, price=100, fee=fee)
    at("2024-06-01")
    switch(e2e_client, "fee", 1)
    at("2024-09-01")
    switch(e2e_client, "fee", 3)
    switch(e2e_client, "fee", 3)  # as it was: no new version
    got = get(e2e_client, "rules", currency="USD")
    fee = next(r for r in got["rules"] if r["rule"] == "fee")
    assert (fee["value"], fee["changed"], fee["since"]["costs"]) == (3, "2024-09-01", [])
    assert [fee["since"][k] for k in ("kept", "broke", "unread", "over")] == [1, 1, 0, 1]
    assert [fee["before"][k] for k in ("kept", "broke", "unread", "over")] == [0, 1, 0, 2]
    july, may = got["breaches"]
    assert (july["day"], july["symbol"], july["side"]) == ("2024-07-08", "AAPL", "buy")
    assert july["broken"] == [{"rule": "fee", "number": 2, "limit": 1, "since": True}]
    assert may["broken"] == [{"rule": "fee", "number": 5, "limit": 3, "since": False}]
    switch(e2e_client, "fee", None)
    assert get(e2e_client, "rules")["breaches"] == []


def test_the_share_is_of_the_whole_portfolio_on_the_day(
    e2e_client: TestClient, at: Callable[[str], None]
) -> None:
    """The same number as the allocation of that day: the holding over the holdings and the cash."""
    usd, bank = account(e2e_client, "Broker"), account(e2e_client, "Bank", currency="ILS")
    model = account(e2e_client, "Model", "model")
    add(e2e_client, usd, "deposit", "2024-02-05", amount=100_000)
    add(e2e_client, bank, "deposit", "2024-02-05", amount=100_000, currency="ILS")
    add(e2e_client, model, "buy", "2024-02-05", symbol="AAPL", units=900, price=100)
    today = israel_today()
    while today.weekday() >= 5:
        today -= timedelta(days=1)
    add(e2e_client, usd, "buy", today.isoformat(), symbol="AAPL", units=300, price=150)
    at("2020-01-01")
    switch(e2e_client, "weight", 1)
    [breach] = get(e2e_client, "rules")["breaches"]
    lines = get(e2e_client, "allocation")
    shares = {g["name"]: g["weight"] for g in lines["dimensions"]["holding"]}
    assert breach["broken"][0]["number"] == pytest.approx(100 * shares["AAPL"], rel=1e-3)


def test_what_breaking_a_rule_cost(e2e_client: TestClient, at: Callable[[str], None]) -> None:
    """Twelve buys with a commission and twelve with none; and with a rule of patience."""
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2022-01-03", amount=1_000_000)
    first = date(2022, 1, 10)
    for k in range(24):
        day = (first + timedelta(days=28 * k)).isoformat()
        add(e2e_client, usd, "buy", day, symbol="AAPL", units=2, price=100)
        if k % 2:
            add(e2e_client, usd, "buy", day, symbol="MSFT", units=2, price=100)
    at("2022-01-01")
    switch(e2e_client, "pace", 1)
    rule = one(e2e_client, "pace")
    assert rule["since"]["kept"] + rule["since"]["broke"] == 36
    costs = {c["months"]: c for c in rule["since"]["costs"]}
    assert list(costs) == [1, 3, 6, 12]
    assert min(costs[1]["kept"], costs[1]["broke"]) >= 10
    for c in costs.values():
        assert c["gap"] == pytest.approx(c["broke_mean"] - c["kept_mean"])
        assert c["low"] < c["gap"] < c["high"]
        assert c["told"] == (c["low"] > 0 or c["high"] < 0)
    assert rule["before"]["costs"][0]["gap"] is None
    against_itself = one(e2e_client, "pace", index="AAPL")["since"]["costs"][0]
    assert against_itself["kept"] + against_itself["broke"] < 36
    assert get(e2e_client, "rules", index="NOPE.TA")["warnings"][-1:] == [
        "No bars of the index NOPE.TA"
    ]


def test_a_row_is_checked_before_it_is_saved(
    e2e_client: TestClient, at: Callable[[str], None]
) -> None:
    usd = account(e2e_client, "Broker")
    model = account(e2e_client, "Model", "model")
    add(e2e_client, usd, "deposit", "2024-01-02", amount=10_000)
    add(e2e_client, usd, "buy", "2024-06-03", symbol="AAPL", units=9, price=100)
    at("2024-06-10")
    for rule, value in (("held", 90), ("thesis", 0), ("fee", 1)):
        switch(e2e_client, rule, value)

    def check(row: dict[str, Any], **more: Any) -> list[tuple[str, float]]:
        got = send(e2e_client, "POST", "rules/check", {"transaction": row} | more, status=200)
        return [(b["rule"], b["number"]) for b in got]

    sale = trade(usd, "sell", "2024-07-03", "AAPL", 1, 100)
    assert check(sale) == [("held", 30)]
    assert check(sale | {"fee": 5}) == [("fee", 5), ("held", 30)]
    assert check(sale | {"day": "2024-06-07"}) == []  # before the rules
    today = israel_today().isoformat()
    buy = trade(usd, "buy", today, "SPY", 1, 100)
    assert check(buy) == [("thesis", 1)]
    assert check(buy, thesis=True) == []  # written with it, today
    assert check(buy | {"day": "2024-07-03"}, thesis=True) == [("thesis", 1)]  # a year late
    assert check(buy | {"account_id": model}) == []
    assert check({k: v for k, v in buy.items() if k in ("account_id", "day", "currency")}
                 | {"kind": "deposit", "amount": 5}) == []  # fmt: skip
    body = {"transaction": sale | {"units": 99}}
    assert "held" in send(e2e_client, "POST", "rules/check", body, status=422)
    assert len(get(e2e_client, "transactions")) == 2


def test_a_buy_typed_now_is_the_last_of_its_day(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    today = israel_today().isoformat()
    add(e2e_client, usd, "deposit", today, amount=10_000)
    switch(e2e_client, "pace", 1)
    add(e2e_client, usd, "buy", today, symbol="AAPL", units=1, price=100)
    body = {"transaction": trade(usd, "buy", today, "SPY", 1, 100)}
    [got] = send(e2e_client, "POST", "rules/check", body, status=200)
    send(e2e_client, "POST", "trades", body, status=201)
    [breach] = get(e2e_client, "rules")["breaches"]
    assert (got["number"], breach["symbol"], breach["broken"]) == (2, "SPY", [got])


def test_a_row_typed_ahead_has_not_happened_yet(
    e2e_client: TestClient, at: Callable[[str], None]
) -> None:
    usd = account(e2e_client, "Broker")
    today = israel_today()
    ahead = (today + timedelta(days=40)).isoformat()
    add(e2e_client, usd, "deposit", "2024-01-02", amount=10_000)
    near = (add_months(today, -1) + timedelta(days=5)).isoformat()  # a month on: five days ahead
    add(e2e_client, usd, "buy", near, symbol="AAPL", units=1, price=100)
    at("2024-01-01")
    switch(e2e_client, "pace", 1)
    as_is = get(e2e_client, "rules")
    add(e2e_client, usd, "buy", ahead, symbol="SPY", units=1, price=100)
    assert get(e2e_client, "rules") == as_is
    assert sum(c["kept"] for r in as_is["rules"] for c in r["since"]["costs"]) == 0
    assert [s["symbol"] for s in get(e2e_client, "theses")["symbols"]] == ["AAPL"]
    # Typed for the same day, it is checked on what is there by then.
    body = {"transaction": trade(usd, "buy", ahead, "AAPL", 1, 100)}
    [got] = send(e2e_client, "POST", "rules/check", body, status=200)
    assert (got["rule"], got["number"]) == ("pace", 2)


def test_the_commission_rule_has_a_sum_from_its_first_day(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    switch(e2e_client, "fee", 0.5)
    for _ in range(2):  # an empty ledger, then no trade since the rule
        fee = one(e2e_client, "fee")
        assert (fee["since"]["over"], fee["since"]["costs"]) == (0, [])
        add(e2e_client, usd, "deposit", "2024-01-02", amount=10_000)


# What the user said


def test_a_trade_is_saved_with_its_words(e2e_client: TestClient, at: Callable[[str], None]) -> None:
    usd = account(e2e_client, "Broker")
    add(e2e_client, usd, "deposit", "2024-01-02", amount=10_000)
    at("2024-06-03")
    switch(e2e_client, "held", 90)
    body = {"transaction": trade(usd, "buy", "2024-06-03", "aapl", 9, 100), "thesis": WHY}
    saved = send(e2e_client, "POST", "trades", body, status=201)
    assert (saved["symbol"], saved["note"]) == ("AAPL", "")
    sale = trade(usd, "sell", "2024-07-03", "AAPL", 4, 100)
    said = {"transaction": sale, "reason": "Needed the money", "as_written": False}
    send(e2e_client, "POST", "trades", said, status=201)
    [breach] = get(e2e_client, "rules")["breaches"]
    assert (breach["reason"], breach["broken"][0]["number"]) == ("Needed the money", 30)
    [row] = get(e2e_client, "sales")["sales"]
    assert (row["sell_when"], row["as_written"]) == ("Margins under 30%", False)
    # The second row of the same sale, with nothing said, forgets nothing.
    send(e2e_client, "POST", "trades", {"transaction": sale | {"units": 1}}, status=201)
    assert get(e2e_client, "rules")["breaches"][0]["reason"] == "Needed the money"
    key = {"account_id": usd, "day": "2024-07-03", "symbol": "AAPL", "side": "sell"}
    send(e2e_client, "PUT", "answers", key | {"as_written": True})
    assert get(e2e_client, "rules")["breaches"][0]["reason"] == "Needed the money"
    send(e2e_client, "PUT", "answers", key | {"reason": ""})
    assert get(e2e_client, "rules")["breaches"][0]["reason"] == ""
    assert get(e2e_client, "sales")["sales"][0]["as_written"] is True
    send(e2e_client, "PUT", "answers", key | {"side": "buy", "reason": "x"}, status=404)


def test_a_refused_trade_saves_none_of_its_words(e2e_client: TestClient) -> None:
    usd = account(e2e_client, "Broker")
    oversold = {"transaction": trade(usd, "sell", "2024-07-03", "AAPL", 4, 100), "thesis": WHY}
    send(e2e_client, "POST", "trades", oversold, status=422)
    late = {"thesis": WHY | {"review": "2020-01-01"}}
    body = {"transaction": trade(usd, "buy", "2024-07-03", "AAPL", 4, 100)} | late
    send(e2e_client, "POST", "trades", body, status=422)
    cash = {"account_id": usd, "kind": "deposit", "day": "2024-07-03", "currency": "USD"}
    body = {"transaction": cash | {"amount": 5}, "reason": "x"}
    send(e2e_client, "POST", "trades", body, status=422)
    assert get(e2e_client, "transactions") == []
    assert get(e2e_client, "theses")["symbols"] == []


def test_a_trade_whose_words_fail_is_not_saved_either(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    usd = account(e2e_client, "Broker")

    def full(*_: Any) -> None:
        raise sqlite3.OperationalError("database or disk is full")

    monkeypatch.setattr(LedgerStore, "_update_answer", full)
    body = {"transaction": trade(usd, "buy", "2024-07-03", "AAPL", 4, 100), "thesis": WHY}
    with pytest.raises(sqlite3.OperationalError):
        e2e_client.post("/api/ledger/trades", json=body | {"reason": "Sure of it"})
    assert get(e2e_client, "transactions") == []
    assert get(e2e_client, "theses")["symbols"] == []


def test_a_symbol_with_a_slash(e2e_client: TestClient) -> None:
    send(e2e_client, "POST", "theses/BRK%2Fb", WHY)
    assert [s["symbol"] for s in get(e2e_client, "theses")["symbols"]] == ["BRK/B"]
    send(e2e_client, "DELETE", "theses/BRK%2FB")
    assert get(e2e_client, "theses")["symbols"] == []


def test_the_words_outlive_a_row_typed_again_and_go_with_the_account(
    e2e_client: TestClient, at: Callable[[str], None]
) -> None:
    usd = account(e2e_client, "Broker")
    at("2024-06-03")
    switch(e2e_client, "fee", 1)
    row = trade(usd, "buy", "2024-07-03", "AAPL", 1, 100, fee=5)
    body = {"transaction": row, "reason": "In a hurry"}
    saved = send(e2e_client, "POST", "trades", body, status=201)
    send(e2e_client, "DELETE", f"transactions/{saved['id']}")
    assert get(e2e_client, "rules")["breaches"] == []
    send(e2e_client, "POST", "transactions", row, status=201)
    assert get(e2e_client, "rules")["breaches"][0]["reason"] == "In a hurry"
    send(e2e_client, "DELETE", f"accounts/{usd}")
    store = cast("LedgerStore", cast("FastAPI", e2e_client.app).state.ledger)
    assert store.answers() == {}


def test_a_day_is_israels() -> None:
    late = datetime(2026, 6, 1, 21, 30, tzinfo=UTC).timestamp()
    assert israel_day(late) == date(2026, 6, 2)


def test_nothing_claude_reads_has_the_users_words(client: TestClient) -> None:
    """With XY16's switch on too: no portfolio tool's endpoint is one of RM9's (theses, rules and
    answers) or RM10's (the employer's shares), and none of their models is in what one takes or
    answers with."""
    spec = cast("FastAPI", client.app).openapi()
    schemas = spec["components"]["schemas"]

    def models(node: Any, seen: set[str]) -> set[str]:
        """The names of the models ``node`` reaches."""
        if isinstance(node, dict):
            found = cast("dict[str, Any]", node)
            ref = str(found.get("$ref", "")).rsplit("/", 1)[-1]
            if ref and ref not in seen:
                seen.add(ref)
                models(schemas[ref], seen)
            for v in found.values():
                models(v, seen)
        elif isinstance(node, list):
            for v in cast("list[Any]", node):
                models(v, seen)
        return seen

    mine = (
        "theses",
        "reviews",
        "rules",
        "answers",
        "trades",
        "employer",
        "awards",
        "proposed",
        "goals",
    )
    words = models([v for p, v in spec["paths"].items() if p.split("/")[-1] in mine], set())
    words -= models(spec["paths"]["/api/ledger/transactions"], set())
    words |= {"LedgerThesisIn", "LedgerCheckIn", "LedgerPastSale"}
    assert {"LedgerThesis", "LedgerBreach", "LedgerAnswerIn", "LedgerTradeIn"} <= words
    assert {"LedgerAward", "LedgerExposureCell", "LedgerProposedAwards"} <= words
    endpoints = [t.endpoint for t in catalog.listed(True).values() if "/ledger" in t.endpoint]
    assert len(endpoints) >= 10
    for endpoint in endpoints:
        method, path = endpoint.split(" ", 1)
        # The health and Check splits name the employer's symbols too (RM10).
        assert not set(path.split("/")) & {*mine, "health", "splits"}
        assert not models(spec["paths"][f"/api{path}"][method.lower()], set()) & words, endpoint
