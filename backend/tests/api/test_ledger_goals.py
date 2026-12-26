"""``/api/ledger/goals`` (RM10, ADR 0244), on the synthetic E2E prices: SPY since 2021, AAPL since
2001, the dollar's rate since 2015."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import ledger_goals
from app.api.ledger_stress import portfolio_of
from app.errors import DataUnavailableError
from app.ledger import goals as engine
from app.ledger.allocation import Position
from app.ledger.stress import Portfolio
from app.storage.ledger import LedgerStore
from tests.api.test_ledger_employer import RSU, award, portfolio, setting

DAY = date(2026, 11, 20)
HOME = {"name": "Home", "day": "2030-11-20", "amount": 60_000, "accounts": [1]}


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for name in ("ledger_allocation", "ledger_employer", "ledger_goals"):
        monkeypatch.setattr(f"app.api.{name}.israel_today", lambda: DAY)
    return e2e_client


def goal(client: TestClient, status: int = 204, **fields: Any) -> str:
    got = client.post("/api/ledger/goals", json=HOME | fields)
    assert got.status_code == status, got.text
    return got.text


def read(client: TestClient) -> dict[str, Any]:
    got = client.get("/api/ledger/goals")
    assert got.status_code == 200, got.text
    return got.json()


def study_fund(client: TestClient) -> int:
    got = client.post(
        "/api/ledger/accounts", json={"name": "Study", "currency": "ILS", "kind": "study_fund"}
    )
    number = got.json()["id"]
    body = {
        "account_id": number,
        "currency": "ILS",
        "kind": "balance",
        "day": "2026-11-01",
        "amount": 9000,
    }
    assert client.post("/api/ledger/transactions", json=body).status_code == 201
    return number


def test_none_yet_and_the_accounts_to_choose_from(client: TestClient) -> None:
    portfolio(client)
    fund = study_fund(client)
    for day, amount in (("2025-11-20", 700), ("2025-11-21", 600), ("2026-11-20", 1800)):
        client.post(
            "/api/ledger/transactions",
            json={
                "account_id": fund,
                "currency": "ILS",
                "kind": "deposit",
                "day": day,
                "amount": amount,
            },
        )
    client.post("/api/ledger/accounts", json={"name": "M", "currency": "USD", "kind": "model"})
    got = read(client)
    assert got["goals"] == []
    assert [a["name"] for a in got["accounts"]] == ["Broker", "Study"]
    assert [a["monthly"] for a in got["accounts"]] == [0, 200]  # a year back, not a day more
    assert got["accounts"][0]["value"] > 0
    assert got["employer"] == 0


def test_a_goals_odds_and_the_deposit_it_needs(client: TestClient) -> None:
    portfolio(client)
    goal(client)
    [got] = read(client)["goals"]
    assert (got["name"], got["day"], got["linked"], got["reason"]) == (
        "Home",
        "2030-11-20",
        True,
        None,
    )
    seen = got["outlook"]
    assert (seen["months"], seen["first"]) == (48, "2021-03-01")
    assert seen["past"] == 65  # from SPY's first whole month to the CPI's last
    for odds in (seen["history"], seen["cautious"]):
        assert odds["low"] < odds["median"] < odds["high"]
    assert seen["cautious_real"] <= seen["real"]
    assert seen["cautious"]["reached"] <= seen["history"]["reached"]
    # With the deposit the cautious odds need, they are the wanted ones.
    need = seen["cautious"]["deposit"]
    assert need > 0
    body = HOME | {"deposit": need}
    assert client.put(f"/api/ledger/goals/{got['id']}", json=body).status_code == 204
    [again] = read(client)["goals"]
    assert again["outlook"]["cautious"]["reached"] >= 0.8
    assert again["outlook"]["cautious"]["deposit"] == need
    # A higher share wanted needs more, and a lower mean too.
    setting(client, "portfolio", goal_odds_pct=95.0, goal_real_pct=1.0)
    [strict] = read(client)["goals"]
    assert strict["outlook"]["cautious"]["deposit"] > need
    assert strict["outlook"]["cautious_real"] == pytest.approx(0.01)


def test_the_way_to_a_goal_ends_at_its_odds(client: TestClient) -> None:
    portfolio(client)
    award(client, RSU)
    goal(client, employer=True, deposit=100)
    [got] = read(client)["goals"]
    for cautious, name in ((False, "history"), (True, "cautious")):
        way = client.get(f"/api/ledger/goals/{got['id']}/path", params={"cautious": cautious})
        assert way.status_code == 200, way.text
        path, odds = way.json(), got["outlook"][name]
        assert (path["days"][0], path["days"][-1]) == ("2026-11-20", "2030-11-20")
        assert len(path["days"]) == 25
        assert [path[k][-1] for k in ("low", "median", "high")] == [
            odds[k] for k in ("low", "median", "high")
        ]
        assert path["low"][0] == path["high"][0] < got["value"]
    assert client.get("/api/ledger/goals/77/path").status_code == 404
    goal(client, name="Gone", day="2026-11-20")
    gone = next(g for g in read(client)["goals"] if g["name"] == "Gone")
    way = client.get(f"/api/ledger/goals/{gone['id']}/path")
    assert (way.status_code, "move it ahead" in way.text) == (422, True)


def test_an_exempt_account_pays_nothing_and_a_fund_with_no_basket_stands_still(
    client: TestClient,
) -> None:
    fund = study_fund(client)
    goal(client, accounts=[fund], amount=9000, linked=False)
    [got] = read(client)["goals"]
    odds = got["outlook"]["history"]
    assert (odds["reached"], odds["low"], odds["high"], odds["deposit"]) == (1, 9000, 9000, 0)
    assert "Study: A fund with no basket, so it stays at its value" in got["warnings"]
    # What it follows moves it, less its fee.
    basket = {"members": [{"symbol": "SPY", "weight": 100}], "fee_balance": 1, "fee_deposit": 2}
    assert client.put(f"/api/ledger/baskets/{fund}", json=basket).status_code < 300
    [moves] = read(client)["goals"]
    assert moves["warnings"] == []
    assert moves["outlook"]["history"]["low"] < moves["outlook"]["history"]["high"]


def test_a_taxed_fund_kept_by_its_balances_says_its_gain_is_not_taxed(client: TestClient) -> None:
    """RM11's review: its odds were called after tax with no word on the gain nobody knows."""
    fund = study_fund(client)
    goal(client, accounts=[fund])
    said = "Study is kept by its balances: the gain in it so far is not known"
    assert not any(said in w for w in read(client)["goals"][0]["warnings"])
    taxed = {"fee_min": 0, "fee_pct": 0, "tax_exempt": False}
    assert client.put(f"/api/ledger/accounts/{fund}/terms", json=taxed).status_code < 300
    assert any(said in w for w in read(client)["goals"][0]["warnings"])


def test_sold_today_the_employers_shares_pay_what_their_own_screen_says(
    client: TestClient,
) -> None:
    """RM11's review: with another gains rate in Settings a goal taxed them by it, and Holdings by
    section 102's 25%."""
    award(client, RSU)
    setting(client, "planner", gains_tax_pct=30.0)
    goal(client, accounts=[], employer=True)
    [got] = read(client)["goals"]
    way = client.get(f"/api/ledger/goals/{got['id']}/path").json()
    shares = client.get("/api/ledger/employer").json()
    assert shares["capital"] > 0
    assert way["low"][0] == pytest.approx(shares["after_tax"])


def test_the_employers_shares_serve_a_goal_only_when_asked(client: TestClient) -> None:
    portfolio(client)
    award(client, RSU)
    goal(client, name="With", employer=True)
    goal(client, name="Without")
    goal(client, name="Alone", accounts=[], employer=True)
    got = read(client)
    by = {g["name"]: g for g in got["goals"]}
    assert by["With"]["value"] == pytest.approx(by["Without"]["value"] + got["employer"])
    assert by["Alone"]["value"] == got["employer"] > 0
    assert (
        by["With"]["outlook"]["history"]["median"] > by["Without"]["outlook"]["history"]["median"]
    )
    assert by["Alone"]["outlook"]["history"]["deposit"] is None
    assert got["warnings"][:2] == [
        "Broker: in more than one goal, and counted whole in each",
        "The employer's shares: in more than one goal, and counted whole in each",
    ]


def test_one_goal_with_no_outlook_does_not_fail_the_others(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    portfolio(client)
    goal(client, name="Gone", day="2026-11-20")
    goal(client)
    gone, home = read(client)["goals"]
    assert (gone["outlook"], gone["reason"]) == (
        None,
        "Its day has come: move it ahead to see its odds",
    )
    assert home["outlook"] is not None
    monkeypatch.setattr(engine, "MIN_MONTHS", 71)
    assert "Only 65 whole months" in read(client)["goals"][1]["reason"]


def test_dollar_shares_with_no_rate_stop_only_the_goals_they_serve(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fund = study_fund(client)
    award(client, RSU)
    goal(client, name="With", accounts=[fund], employer=True)
    goal(client, name="Without", accounts=[fund])

    def none(*_: Any) -> None:
        raise DataUnavailableError("No rate")

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", none)
    both, alone = read(client)["goals"]
    assert (both["outlook"], both["reason"]) == (
        None,
        "No Bank of Israel dollar rate: AAPL is in dollars",
    )
    assert alone["outlook"] is not None


def test_the_way_to_a_goal_whose_account_is_deleted_on_the_way(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The goal is read after the accounts, so it names none that is gone."""
    portfolio(client)
    goal(client)
    [got] = read(client)["goals"]
    built = ledger_goals.Desk

    def desk(store: LedgerStore, *rest: Any) -> Any:
        store.delete_account(1)
        return built(store, *rest)

    monkeypatch.setattr(ledger_goals, "Desk", desk)
    way = client.get(f"/api/ledger/goals/{got['id']}/path")
    assert (way.status_code, "No account serves it" in way.text) == (422, True)


def test_refusals_and_deleting(client: TestClient) -> None:
    portfolio(client)
    client.post("/api/ledger/accounts", json={"name": "M", "currency": "USD", "kind": "model"})
    assert "real accounts" in goal(client, 422, accounts=[2])
    assert "real accounts" in goal(client, 422, accounts=[77])
    assert "Choose an account" in goal(client, 422, accounts=[])
    assert "goes into an account" in goal(client, 422, accounts=[], employer=True, deposit=1)
    assert "at most 60 years" in goal(client, 422, day="2087-01-01")
    assert "Name the goal" in goal(client, 422, name=" ")
    goal(client, 422, amount=0)
    assert client.put("/api/ledger/goals/9", json=HOME).status_code == 404
    assert client.delete("/api/ledger/goals/9").status_code == 404
    goal(client)
    # An account that is deleted leaves its goals.
    assert client.delete("/api/ledger/accounts/1").status_code < 300
    [left] = read(client)["goals"]
    assert (left["accounts"], left["reason"]) == ([], "No account serves it")
    assert client.delete(f"/api/ledger/goals/{left['id']}").status_code == 204
    assert read(client)["goals"] == []


def test_shares_that_cannot_be_followed_leave_no_odds(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Their value is in what serves the goal, so odds without them would be another goal's."""
    portfolio(client)
    award(client, RSU)
    goal(client, name="With", employer=True)
    goal(client, name="Without")

    def cut(lines: Sequence[Position], today: Any, saved: Any) -> Portfolio:
        p = portfolio_of(lines, today, saved)
        if any(x.account_id == 0 for x in lines):
            p.columns.clear()
            p.excluded.append(("AAPL", 1.0, "No daily prices and no stand-in: choose one"))
        return p

    monkeypatch.setattr("app.api.ledger_goals.portfolio_of", cut)
    both, alone = read(client)["goals"]
    assert both["outlook"] is None
    assert "The employer's AAPL cannot be followed. No daily prices" in both["reason"]
    assert alone["outlook"] is not None


def test_a_goal_with_an_account_added_since_the_ledger_was_read(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RM11's review: a goal saved while the page is read names an account it does not know."""
    portfolio(client)
    built = ledger_goals.Desk

    def desk(store: LedgerStore, *rest: Any) -> Any:
        got = built(store, *rest)
        if not store.goals():
            new = store.add_account("New", "ILS", "brokerage").id
            goal(client, accounts=[1, new])
        return got

    monkeypatch.setattr(ledger_goals, "Desk", desk)
    [got] = read(client)["goals"]
    assert got["accounts"] == [1]


def test_a_baskets_fees_are_of_an_account_kept_by_its_balances(client: TestClient) -> None:
    """RM11's review: with a trade typed the account is its holdings, and the basket's yearly fee
    was still taken from their growth, and its other from each deposit."""
    study = study_fund(client)
    lot = {"account_id": study, "currency": "USD", "kind": "opening_lot", "day": "2026-01-05"}
    lot |= {"symbol": "SPY", "units": 5, "price": 500}
    assert client.post("/api/ledger/transactions", json=lot).status_code == 201
    goal(client, accounts=[study])
    [before] = read(client)["goals"]
    assert before["outlook"] is not None
    basket = {"members": [{"symbol": "SPY", "weight": 100}], "fee_balance": 2, "fee_deposit": 4}
    assert client.put(f"/api/ledger/baskets/{study}", json=basket).status_code == 204
    [after] = read(client)["goals"]
    assert after["outlook"] == before["outlook"]


def test_the_employers_cost_linked_to_the_cpi(client: TestClient) -> None:
    portfolio(client)
    award(client, RSU)
    goal(client, employer=True, accounts=[])
    plain = read(client)["goals"][0]["outlook"]
    setting(client, "equity", linkage="cpi")
    linked = read(client)["goals"][0]["outlook"]
    assert linked["history"]["median"] != plain["history"]["median"]
    assert linked["history"]["median"] == pytest.approx(plain["history"]["median"], rel=0.2)
