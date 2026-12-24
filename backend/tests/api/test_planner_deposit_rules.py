"""Deposits that follow the path (TY4) on ``/api/planner/market``, Withdraw's plan and both
phases, on the synthetic e2e data (AAPL's bars from 2001-12-24, NVDA's from 2015-05-25)."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

MARKET: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}, {"symbol": "NVDA"}],
    "use_fx": False,
    "deposits": [{"date": "2015-07-01", "amount": 50_000}],
    "recurring": [{"start": "2015-07-01", "amount": 2_000, "count": 120}],
    "end": "2025-07-15",
    "inflation": {"mean_pct": 2},
}
WITHDRAW: dict[str, Any] = {
    "start": "2025-07-15",
    "months": 12,
    "capital": 0,
    "rule": {"kind": "fixed", "amount": 2_000, "indexed": False},
    "returns": {"mode": "mix"},
    "inflation": {"mean_pct": 2},
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def market(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/market", json={**MARKET, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_value_averaging_beside_the_same_money_in_equal_deposits(client: TestClient) -> None:
    body = market(client, deposit_rule={"kind": "value_averaging"}, vehicles={})
    rule, rows = body["deposit_rule"], body["deposits"]
    assert rule["kind"] == "value_averaging"
    assert rule["decided"] == 120
    # The one-off deposit as typed; each saving between 0 and 3 times its 2,000.
    assert rows[0]["amount"] == 50_000
    assert all(0 <= r["amount"] <= 6_000 + 1e-6 for r in rows[1:])
    assert len({round(r["amount"], 6) for r in rows[1:]}) > 2
    assert rule["rule"]["deposited"] == pytest.approx(body["summary"]["deposited"])
    assert rule["plain"]["deposited"] == pytest.approx(rule["rule"]["deposited"])
    assert rule["rule"]["net_value"] == pytest.approx(body["summary"]["net_value"])
    assert rule["plain"]["net_value"] != pytest.approx(rule["rule"]["net_value"])
    largest = max(r["amount"] for r in rows)
    assert rule["rule"]["largest"] == pytest.approx(largest) == 50_000
    assert rule["plain"]["largest"] == 50_000
    # The funds get the same amounts.
    for vehicle in body["vehicles"]:
        assert vehicle["deposited"] == pytest.approx(rule["rule"]["deposited"])
    assert any("Value averaging" in a for a in body["assumptions"])


def test_selling_above_the_path_needs_the_tax_by_year(client: TestClient) -> None:
    rule = {"kind": "value_averaging", "sell": True}
    response = client.post("/api/planner/market", json={**MARKET, "deposit_rule": rule})
    assert response.status_code == 422
    assert response.json()["field"] == "deposits"
    body = market(client, deposit_rule=rule, taxes={"timing": "yearly"})
    out = body["deposit_rule"]
    assert out["sales"]
    assert out["rule"]["taken"] == pytest.approx(sum(s["amount"] for s in out["sales"]))
    assert out["plain"]["taken"] == 0.0
    assert body["summary"]["xirr_net"] == out["rule"]["xirr_net"]
    # The money sold reached the hand: it is in the net gain.
    summary = body["summary"]
    gain = summary["net_value"] + out["rule"]["taken"] - summary["deposited"]
    assert summary["net_gain"] == pytest.approx(gain)


def test_buy_the_dip_beside_every_deposit_as_typed(client: TestClient) -> None:
    typed = market(client)
    rule = {"kind": "dip", "fall_pct": 30, "spread_pct": 0}
    body = market(client, deposit_rule=rule, vehicles={})
    out = body["deposit_rule"]
    assert out["kind"] == "dip"
    assert 0 < out["bought"] < 120
    assert out["rule"]["deposited"] == pytest.approx(290_000)
    assert out["plain"]["net_value"] == pytest.approx(typed["summary"]["net_value"])
    # What was saved and the cash's interest after its tax: in the account or still in cash.
    assert out["cash"] >= 0
    assert out["interest"] > 0
    assert out["interest_tax"] == pytest.approx(0.15 * out["interest"])
    kept = 290_000 + out["interest"] - out["interest_tax"]
    assert sum(r["amount"] for r in body["deposits"]) + out["cash"] == pytest.approx(kept)
    # The totals count the cash left, on the savings' own flows.
    summary = body["summary"]
    assert summary["net_value"] == pytest.approx(out["rule"]["net_value"])
    assert summary["deposited"] == pytest.approx(290_000)
    assert summary["net_gain"] == pytest.approx(summary["net_value"] - 290_000)
    assert summary["xirr_net"] == out["rule"]["xirr_net"]
    assert summary["net_value_real"] < summary["net_value"]
    # A fall buys the cash saved before it: a deposit larger than any typed one.
    assert out["rule"]["largest"] > out["plain"]["largest"] == 50_000
    # The funds get what the account bought; the cash would wait beside them alike.
    bought = sum(r["amount"] for r in body["deposits"])
    for vehicle in body["vehicles"]:
        assert vehicle["deposited"] == pytest.approx(bought)
    assert (
        out["account_xirr_net"]
        == market(client, deposit_rule=rule)["deposit_rule"]["account_xirr_net"]
    )
    assert out["account_xirr_net"] != out["rule"]["xirr_net"]
    assert any("deposits the rule bought" in a for a in body["assumptions"])


def test_a_glide_path_to_todays_weights_is_todays_mix(client: TestClient) -> None:
    plain = market(client)
    still = market(client, glide={"weights": [3, 3]})
    assert still["summary"]["net_value"] == pytest.approx(plain["summary"]["net_value"], rel=1e-9)
    moved = market(client, glide={"weights": [0, 1], "steps": True})
    assert moved["summary"]["net_value"] != pytest.approx(plain["summary"]["net_value"])
    response = client.post("/api/planner/market", json={**MARKET, "glide": {"weights": [1]}})
    assert response.status_code == 422
    assert "every asset" in response.json()["detail"]


@pytest.mark.parametrize(
    "changes",
    [
        {"deposit_rule": {"kind": "dip", "fall_pct": 100}},
        {"deposit_rule": {"kind": "dip", "share_pct": 0}},
        {"deposit_rule": {"kind": "value_averaging", "most_times": -1}},
        {"glide": {"weights": [-1, 1]}},
    ],
)
def test_rule_fields_beyond_their_range_are_validation_errors(
    client: TestClient, changes: dict[str, Any]
) -> None:
    response = client.post("/api/planner/market", json={**MARKET, **changes})
    assert response.status_code == 422


def test_a_dips_path_is_real_from_the_first_saving(client: TestClient) -> None:
    """UI1: the path in shekels of the first deposit's day as typed, as the net value, real; the
    first purchase, after the first fall, comes later."""
    rule = {"kind": "dip", "fall_pct": 30, "spread_pct": 0}
    body = market(client, deposits=[], deposit_rule=rule, inflation={"mean_pct": 10})
    assert body["deposits"][0]["date"] > "2016"
    summary, last = body["summary"], body["path"][-1]
    assert last["real"] / last["value"] == pytest.approx(
        summary["net_value_real"] / summary["net_value"]
    )


def test_withdraw_takes_the_dips_cash_in_on_the_last_deposit_day(client: TestClient) -> None:
    plan = {**MARKET, "deposit_rule": {"kind": "dip", "fall_pct": 30}, "glide": {"weights": [1, 1]}}
    response = client.post("/api/planner/withdraw", json={**WITHDRAW, "plan": plan})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["accumulated"]["deposited"] == pytest.approx(290_000)
    assert "Buy the dip: the cash left went in on the last deposit day" in body["warnings"]
    assert any("glide path ends" in w for w in body["warnings"])


@pytest.mark.parametrize("kind", ["value_averaging", "dip"])
def test_both_phases_run_the_rule_on_every_realization(client: TestClient, kind: str) -> None:
    plan = {**MARKET, "deposit_rule": {"kind": kind}, "glide": {"weights": [1, 2]}}
    body = {**WITHDRAW, "plan": plan, "retire": {"birth": "1970-05-01"}, "runs": 20}
    plain = {**body, "plan": MARKET}
    response = client.post("/api/planner/withdraw/retire/simulate", json=body)
    assert response.status_code == 200, response.text
    other = client.post("/api/planner/withdraw/retire/simulate", json=plain).json()
    got = response.json()
    assert got["start_worth"] != pytest.approx(other["start_worth"])
    assert any("glide path ends" in a for a in got["assumptions"])
