"""``/api/planner/market/goal`` (CR3): every answer, typed into the plan, gives the goal; the
return against the flows' own; the first day against a sale on every day."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.planner.deposits import add_months, day_number
from app.planner.xirr import xirr

MARKET: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}, {"symbol": "NVDA"}],
    "use_fx": False,
    "deposits": [
        {"date": "2015-07-01", "amount": 50_000},
        {"date": "2017-03-10", "amount": 20_000},
    ],
    "recurring": [{"start": "2015-07-01", "amount": 2_000, "count": 100}],
    "end": "2025-07-15",
    "inflation": {"mean_pct": 2},
}
PLANS: dict[str, dict[str, Any]] = {
    "plain": {},
    "fees": {"fees": {"deposit_pct": 1, "buy_pct": 0.1, "sell_pct": 0.2, "management_pct": 0.7}},
    "a flat fee": {"fees": {"monthly_fee": 40}},
    "by year": {"taxes": {"timing": "yearly", "rebalance": True}},
    "by the law": {"taxes": {"base": "law"}},
    "a tax shield": {"taxes": {"base": "real", "shield": True}},
    "indexed": {"recurring": [{**MARKET["recurring"][0], "indexed": True}]},
    "a path of value": {"deposit_rule": {"kind": "value_averaging", "return_pct": 3}},
    "the dip": {"deposit_rule": {"kind": "dip", "fall_pct": 20}},
    "a glide path": {"glide": {"weights": [1, 0]}},
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def post(client: TestClient, path: str, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/planner/market{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def real(client: TestClient, plan: dict[str, Any]) -> float:
    return post(client, "", plan)["summary"]["net_value_real"]


def times(rows: list[dict[str, Any]], factor: float) -> list[dict[str, Any]]:
    return [{**row, "amount": row["amount"] * factor} for row in rows]


@pytest.mark.parametrize("name", PLANS)
def test_each_deposit_found_typed_into_the_plan_gives_the_goal(
    client: TestClient, name: str
) -> None:
    plan = {**MARKET, **PLANS[name]}
    net = real(client, plan)
    goal = 1.4 * net
    found = post(client, "/goal", {**plan, "goal": goal})
    assert found["net"] == pytest.approx(net, rel=1e-12)
    (more,) = found["recurring"]["solutions"]
    (once,) = found["one_off"]["solutions"]
    assert more > 1 < once
    assert found["recurring"]["typed"] == [2_000]
    assert found["one_off"]["typed"] == [50_000, 20_000]
    assert not found["one_off"]["added"]
    assert [r["reached"] for r in found["one_off"]["ranges"]] == [False, True]
    typed = {**plan, "recurring": times(plan["recurring"], more)}
    assert real(client, typed) == pytest.approx(goal, rel=1e-6)
    typed = {**plan, "deposits": times(plan["deposits"], once)}
    assert real(client, typed) == pytest.approx(goal, rel=1e-6)
    # Buy the dip waits for the mix's own falls: no constant return.
    assert (found["rate"] is None) == (name == "the dip")


def test_the_plans_own_net_is_reached_by_the_plan_as_typed(client: TestClient) -> None:
    found = post(client, "/goal", {**MARKET, "goal": real(client, MARKET)})
    assert found["recurring"]["solutions"] == pytest.approx([1.0], abs=1e-5)
    assert found["one_off"]["solutions"] == pytest.approx([1.0], abs=1e-5)
    assert found["reached"] is not None
    # In shekels of the end: 2% a year on, for ten years and two weeks.
    years = (date(2025, 7, 15) - date(2015, 7, 1)).days / 365.25
    assert found["nominal"] / found["net"] == pytest.approx(1.02**years, rel=1e-3)


@pytest.mark.parametrize("tax", [0, 25])
def test_the_return_is_the_one_of_the_flows_with_the_goal_before_its_tax(
    client: TestClient, tax: float
) -> None:
    plan = {**MARKET, "taxes": {"gains_pct": tax}}
    goal = 600_000
    found = post(client, "/goal", {**plan, "goal": goal})
    flows = [(date.fromisoformat(d["date"]), d["amount"]) for d in MARKET["deposits"]]
    flows += [(add_months(date(2015, 7, 1), k), 2_000) for k in range(100)]
    put_in = sum(a for _, a in flows)
    before = (found["nominal"] - tax / 100 * put_in) / (1 - tax / 100)
    days = [day_number(d) for d, _ in flows]
    expected = xirr([*days, day_number(date(2025, 7, 15))], [*(-a for _, a in flows), before])
    assert found["rate"]["solutions"] == pytest.approx([expected], abs=1e-6)
    assert [r["reached"] for r in found["rate"]["ranges"]] == [False, True]


@pytest.mark.parametrize("name", ["plain", "fees", "a flat fee", "by year", "a tax shield"])
def test_the_first_day_against_a_sale_on_every_day(client: TestClient, name: str) -> None:
    start, end = date(2016, 1, 5), date(2016, 7, 20)
    plan = {
        **MARKET, **PLANS[name], "end": str(end),
        "deposits": [{"date": str(start), "amount": 20_000}],
        "recurring": [{"start": "2016-02-05", "amount": 500, "count": 5}],
    }  # fmt: skip

    def sold(day: date) -> float:
        response = client.post("/api/planner/market", json={**plan, "end": str(day)})
        ok = response.status_code == 200
        return response.json()["summary"]["net_value_real"] if ok else 0.0

    days = [start + timedelta(days=k) for k in range(1, (end - start).days + 1)]
    every = {day: sold(day) for day in days}
    months = [add_months(start, k) for k in range(1, 7)]
    for goal in (0.7 * max(every.values()), 0.98 * max(every.values())):
        found = post(client, "/goal", {**plan, "goal": goal})["reached"]
        on = next((m for m in [*months, end] if every[m] >= goal), None)
        if on is None:
            assert found is None
            continue
        before = max((m for m in months if m < on), default=start)
        assert found == str(next(d for d, v in every.items() if d > before and v >= goal))


def test_what_is_not_needed_or_not_there(client: TestClient) -> None:
    # The one-off sums alone reach a small goal: no recurring deposit is needed.
    small = post(client, "/goal", {**MARKET, "goal": 30_000})
    assert small["recurring"]["solutions"] == []
    assert [r["reached"] for r in small["recurring"]["ranges"]] == [True]
    assert small["reached"] < "2015-09"
    # No one-off sum typed: one on the plan's first day; typed there, it gives the goal.
    alone: dict[str, Any] = {**MARKET, "deposits": []}
    goal = 1.5 * real(client, alone)
    found = post(client, "/goal", {**alone, "goal": goal})["one_off"]
    assert found["added"]
    assert found["typed"] == [goal]
    lump = {"date": "2015-07-01", "amount": found["solutions"][0] * goal}
    assert real(client, {**alone, "deposits": [lump]}) == pytest.approx(goal, rel=1e-6)
    # No recurring deposits: nothing to multiply; far above the plan: never reached.
    once = post(client, "/goal", {**MARKET, "recurring": [], "goal": 1e9})
    assert once["recurring"] is None
    assert once["reached"] is None
    bad = client.post("/api/planner/market/goal", json={**MARKET, "goal": 0})
    assert bad.status_code == 422
