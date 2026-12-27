"""``/api/planner/hindsight/compare`` (MX5) on the E2E bars: each comparison is of the plan the tab
ran, its numbers add up, and the deposits shown before a run are the ones it puts in."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_hindsight import PLAN, run

YEARLY = {"every_months": 12}
OFTEN = {"every_months": 12, "deposits": True}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def rows(client: TestClient, of: str, **changes: Any) -> list[dict[str, Any]]:
    body = {**PLAN, **changes, "of": of}
    response = client.post("/api/planner/hindsight/compare", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["of"] == of
    return response.json()["rows"]


def finals(found: list[dict[str, Any]]) -> dict[str, float]:
    return {r["key"]: r["side"]["final"] for r in found}


def test_the_ladder_of_the_plan(client: TestClient) -> None:
    got = finals(rows(client, "ladder"))
    assert list(got) == ["equal", "one_stock", "each_deposit", "switches"]
    assert got["one_stock"] <= got["each_deposit"] <= got["switches"]
    plan = run(client, buy=OFTEN)  # buys on the deposits' days too, as the ladder does
    assert got["equal"] == pytest.approx(plan["even"]["final"])
    assert got["switches"] == pytest.approx(plan["route"]["final"])


def test_every_rhythm_and_the_plan_among_them(client: TestClient) -> None:
    found = rows(client, "often", recurring=[])
    assert len(found) == 68
    mine = run(client, recurring=[])["route"]["final"]
    (same,) = [r for r in found if (r["key"], r["month"], r["switches"]) == ("12", 1, True)]
    assert same["side"]["final"] == pytest.approx(mine)
    # One deposit, whose day always counts: more often and more to do never leave less.
    best = {(r["key"], r["switches"]): 0.0 for r in found}
    for r in found:
        key = r["key"], r["switches"]
        best[key] = max(best[key], r["side"]["final"])
    assert best["12", True] <= best["6", True] <= best["3", True] <= best["1", True]
    assert all(best[k, False] <= best[k, True] for k in ("24", "12", "6", "3", "1"))


def test_what_each_input_costs(client: TestClient) -> None:
    costs = {"management_pct": 0.5, "conversion_pct": 0.3}
    limits = {"split": "range", "most_pct": 50}
    found = rows(client, "costs", costs=costs, limits=limits)
    got = finals(found)
    assert list(got) == [
        "plan", "commissions", "management", "conversion", "taxes", "split", "all_costs", "dollar",
    ]  # fmt: skip
    mine = run(client, costs=costs, limits=limits)
    assert got["plan"] == pytest.approx(mine["route"]["final"])
    assert got["split"] == pytest.approx(mine["without"]["final"])
    assert all(v >= got["plan"] for k, v in got.items() if k != "dollar")
    bare = next(r["side"] for r in found if r["key"] == "all_costs")
    assert (bare["costs"], bare["taxes"]) == (pytest.approx(0.0), pytest.approx(0.0))
    flat = run(client, costs=costs, limits=limits, use_fx=False)
    assert got["dollar"] == pytest.approx(flat["route"]["final"])


def test_the_dollar_is_no_row_without_one(client: TestClient) -> None:
    assert "dollar" not in finals(rows(client, "costs", use_fx=False))
    assert "dollar" not in finals(rows(client, "costs", assets=[{"symbol": "TEVA.TA"}],
                                       deposits=[{"date": "2023-03-01", "amount": 1000}],
                                       recurring=[]))  # fmt: skip
    # Deposits in dollars without the dollar's moves are worth the first day's rate.
    dollars = {"deposit_currency": "USD"}
    got = finals(rows(client, "costs", **dollars))
    flat = run(client, **dollars, use_fx=False)
    assert got["dollar"] == pytest.approx(flat["route"]["final"])


def test_the_dollar_at_one_rate(client: TestClient) -> None:
    """Deposits in dollars into a stock in shekels move with it too, and a least commission in
    dollars stays one: at one rate all along the row is the plan's own sum."""
    abroad = {"deposit_currency": "USD", "assets": [{"symbol": "TEVA.TA"}]}
    got = finals(rows(client, "costs", **abroad))
    assert got["dollar"] == pytest.approx(run(client, **abroad, use_fx=False)["route"]["final"])
    # The rate of the first day, and not 1: five dollars are some eighteen shekels.
    least = finals(rows(client, "costs", costs={"least_commission": 5}))
    bare = finals(rows(client, "costs", costs={"buy_pct": 0, "sell_pct": 0}))
    paid = run(client, costs={"least_commission": 5})["route"]["purchases"]
    assert bare["dollar"] - least["dollar"] > 5 * 2.5 * paid


def test_the_same_sum_put_in_another_way(client: TestClient) -> None:
    found = rows(client, "schedules")
    assert [r["key"] for r in found] == ["0", "12", "6", "3", "1"]
    assert {round(r["side"]["deposited"], 4) for r in found} == {116_000}


def test_a_comparison_in_the_background_and_a_refusal(client: TestClient) -> None:
    body = {**PLAN, "of": "ladder"}
    job = client.post("/api/planner/hindsight/compare/job", json=body).json()
    other = client.post("/api/planner/hindsight/compare/job", json={**body, "of": "schedules"})
    for started, of in ((job, "ladder"), (other.json(), "schedules")):  # neither stops the other
        while client.get(f"/api/planner/jobs/{started['id']}").json()["state"] == "running":
            pass
        got = client.get(f"/api/planner/hindsight/compare/jobs/{started['id']}")
        assert (got.status_code, got.json()["of"]) == (200, of)
    refused = client.post(
        "/api/planner/hindsight/compare", json={**body, "end": "2021-01-01"}
    )  # fmt: skip
    assert (refused.status_code, refused.json()["field"]) == (422, "hindsight_end")


def test_the_deposits_before_a_run(client: TestClient) -> None:
    def shown(**body: Any) -> dict[str, Any]:
        response = client.post("/api/planner/hindsight/deposits", json=body)
        assert response.status_code == 200, response.text
        return response.json()

    form = {
        "deposits": PLAN["deposits"],
        "recurring": [{"start": "2021-06-01", "amount": 1000, "raise_pct": 10, "indexed": True}],
        "end": "2024-01-01",
    }
    got = shown(**form)
    ran = run(client, **form)
    assert got["total"] == pytest.approx(ran["route"]["deposited"])
    put = [(r["date"], r["amount"]) for r in ran["actions"] if r["kind"] == "deposit"]
    assert [d for d, _ in put] == got["dates"]
    assert [a for _, a in put] == pytest.approx(got["amounts"])
    # With no end: until today.
    open_end = shown(recurring=[{"start": "2021-06-01", "amount": 1000}])
    assert open_end["end"] == dt.date.today().isoformat()
    twice = shown(deposits=[{"date": "2021-01-04", "amount": x} for x in (5, 7)], end="2022-01-01")
    assert (twice["dates"], twice["amounts"], twice["total"]) == (["2021-01-04"], [12], 12)
    # No further than today, as no run is.
    late = shown(recurring=form["recurring"], end="2090-01-01")
    assert late["end"] == open_end["end"]
    assert len(late["dates"]) == len(open_end["dates"])
    for wrong in ({}, {**form, "end": "2020-01-01"}):
        assert client.post("/api/planner/hindsight/deposits", json=wrong).status_code == 422
