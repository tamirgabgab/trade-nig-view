"""ES5's link: the Equity tab's proceeds as the Market plan's deposits (``equity``), and on to
Withdraw. Off, every number is the same; on, each sold lot's net, each refund and each lot still
held at the end (sold on the last bar before it) is a deposit on its day."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import planner
from app.api.planner import EQUITY_TAXED

EQUITY: dict[str, Any] = {
    "salary": 40_000, "year": 2026, "growth_pct": 3,
    "espp": {"symbol": "AAPL", "start": "2021-01-01", "sale": "quick", "leftover": "refund"},
    "rsu": {"symbol": "AAPL", "start": "2021-01-01", "sale": "keep"},
}  # fmt: skip
MARKET: dict[str, Any] = {
    "assets": [{"symbol": "SPY"}],
    "use_fx": False,
    "deposits": [{"date": "2021-03-01", "amount": 100_000}],
    "end": "2025-06-02",
    "inflation": {"mean_pct": 0},
}


def market(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/market", json={**MARKET, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_off_changes_nothing(e2e_client: TestClient) -> None:
    plain = market(e2e_client)
    off = market(e2e_client, equity=None)
    assert off == plain
    assert plain["equity_deposits"] == []


def test_the_proceeds_are_deposits_on_their_days(e2e_client: TestClient) -> None:
    plain = market(e2e_client)
    on = market(e2e_client, equity=EQUITY)
    got = on["equity_deposits"]
    kinds = {d["kind"] for d in got}
    # The ESPP sold on each purchase day, the RSU kept and sold before the end, the refunds.
    assert kinds == {"sold", "end", "refund"}
    dates = [d["date"] for d in got]
    assert dates == sorted(dates)
    assert all(d < MARKET["end"] for d in dates)
    assert all(d["amount"] > 0 for d in got)
    # Each one is a deposit row beside the user's own, and the money put in adds up.
    assert len(on["deposits"]) == len(plain["deposits"]) + len(got)
    added = sum(d["amount"] for d in got)
    assert on["summary"]["deposited"] == pytest.approx(plain["summary"]["deposited"] + added)
    assert on["summary"]["net_value"] > plain["summary"]["net_value"]
    assert EQUITY_TAXED in on["assumptions"]
    assert EQUITY_TAXED not in plain["assumptions"]


def test_a_lot_kept_is_sold_on_the_last_bar_before_the_end(e2e_client: TestClient) -> None:
    keep = {**EQUITY, "espp": None, "rsu": {**EQUITY["rsu"], "sale": "keep"}}
    got = market(e2e_client, equity=keep)["equity_deposits"]
    assert {d["kind"] for d in got} == {"end"}
    assert len({d["date"] for d in got}) == 1


def test_withdraw_starts_from_the_plan_with_the_proceeds(e2e_client: TestClient) -> None:
    plan = {
        "start": MARKET["end"], "months": 12, "capital": 0,
        "rule": {"kind": "fixed", "amount": 2_000, "indexed": False},
        "returns": {"mode": "mix"}, "inflation": {"mean_pct": 0},
    }  # fmt: skip

    def handed(**market: Any) -> dict[str, Any]:
        body = {**plan, "plan": {**MARKET, **market}}
        response = e2e_client.post("/api/planner/withdraw", json=body)
        assert response.status_code == 200, response.text
        return response.json()

    with_equity = handed(equity=EQUITY)
    assert with_equity["accumulated"]["value"] > handed()["accumulated"]["value"]
    assert EQUITY_TAXED in with_equity["assumptions"]
    assert handed(equity=None)["accumulated"] == handed()["accumulated"]


def test_the_equity_tab_s_notes_reach_the_market_plan(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def noted(*args: Any) -> list[Any]:
        args[-1].append("The dollar's note")
        return []

    monkeypatch.setattr(planner, "equity_deposits", noted)
    assert "The dollar's note" in market(e2e_client, equity=EQUITY)["warnings"]


def test_the_equity_tab_s_notes_reach_both_phases(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.api.test_planner_withdraw_retire import RETIRE  # noqa: PLC0415 (its e2e data)

    def noted(*args: Any) -> list[Any]:
        args[-1].append("The dollar's note")
        return []

    monkeypatch.setattr(planner, "equity_deposits", noted)
    body = {**RETIRE, "plan": {**RETIRE["plan"], "equity": EQUITY}}
    response = e2e_client.post("/api/planner/withdraw/retire/study", json=body)
    assert response.status_code == 200, response.text
    assert "The dollar's note" in response.json()["warnings"]


def test_the_proceeds_by_the_cpi(e2e_client: TestClient) -> None:
    plain = market(e2e_client, equity=EQUITY)
    linked = market(e2e_client, equity={**EQUITY, "linkage": "cpi"})
    got, was = ([d["amount"] for d in m["equity_deposits"]] for m in (linked, plain))
    assert len(got) == len(was)
    assert got != was
    assert any("linked to the CPI" in w for w in linked["assumptions"])
