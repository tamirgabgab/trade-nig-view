"""``/api/planner/hindsight/known`` and ``/lists`` (MX7) on the E2E bars: what stands beside the
ceiling is what the tab shows elsewhere, and the ways that know nothing stay under it."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_hindsight import PLAN, run


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def ask(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/hindsight/known", json={**PLAN, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_the_ways_beside_the_ceiling(client: TestClient) -> None:
    got, plan = ask(client), run(client)
    ways = {w["key"]: w for w in got["ways"]}
    assert [*ways] == ["winner", "loser", "even", "index"]
    # The same equal split and S&P 500 the results have, and the ladder's last rung.
    for key in ("even", "index"):
        assert ways[key]["left"]["final"] == pytest.approx(plan[key]["final"])
        assert ways[key]["left"]["yearly_real"] == pytest.approx(plan[key]["yearly_real"])
    ladder = client.post(
        "/api/planner/hindsight/compare", json={**PLAN, "of": "ladder"}
    ).json()["rows"]  # fmt: skip
    top = got["ceiling"]["final"]
    assert top == pytest.approx(ladder[-1]["side"]["final"])
    for way in ways.values():
        assert way["of_ceiling"] == pytest.approx(way["left"]["final"] / top)
        assert 0.0 <= way["beats"] <= 1.0
        assert way["measured"] == pytest.approx(way["left"]["final"], rel=0.05)
    assert got["routes"]["high"] <= got["ceiling_measured"] * (1 + 1e-9)
    assert max(ways[k]["of_ceiling"] for k in ("winner", "loser", "even")) <= 1.0


def test_a_pick_a_decision_and_its_look_back(client: TestClient) -> None:
    got = ask(client, lookback_months=6)
    assert got["picks"][0]["date"] == "2021-03-01"
    assert all(p["date"][5:7] == "01" for p in got["picks"][1:])
    for p in got["picks"]:
        assert (p["winner"] is None) == (p["loser"] is None)
        if p["winner"] is not None:
            assert p["winner_change"] >= p["loser_change"]
            assert p["winner_change"] > 0.0  # else it would have waited in cash
    always = ask(client, lookback_months=6, may_wait=False)
    assert all(p["winner"] is not None for p in always["picks"])
    assert always["routes"]["low"] >= got["routes"]["low"]


def test_the_random_routes_and_their_bars(client: TestClient) -> None:
    few = ask(client, end="2024-01-05")["routes"]
    # Cash or a stock on four decisions; one of the three joins between the second and the third.
    assert (few["every"], few["count"]) == (True, 3 * 3 * 4 * 4)
    many = ask(client, switch={"every_months": 3})["routes"]
    assert (many["every"], many["count"]) == (False, 10_000)
    for x in (few, many):
        assert sum(x["counts"]) == x["count"]
        assert (x["edges"][0], x["edges"][-1]) == (x["low"], x["high"])
        assert x["quantiles"] == sorted(x["quantiles"])
        assert x["low"] <= x["quantiles"][0] <= x["quantiles"][-1] <= x["high"]
    # A fixed seed: the same plan has the same answer.
    assert ask(client, switch={"every_months": 3})["routes"] == many


def test_whether_a_winner_repeats(client: TestClient) -> None:
    got = ask(client, lookback_months=12)["repeat"]
    pairs = got["pairs"]
    assert all(a["middle"] == b["first"] for a, b in pairwise(pairs))
    for p in pairs:
        assert p["winner"]["before"] >= p["loser"]["before"]
        assert 1 <= p["winner"]["place"] <= p["stocks"]
    assert got["winner"]["firsts"] == sum(p["winner"]["place"] == 1 for p in pairs)
    assert got["winner"]["firsts_expected"] == pytest.approx(sum(1 / p["stocks"] for p in pairs))
    assert ask(client, assets=[{"symbol": "AAPL"}])["repeat"] is None


def test_in_the_background_and_a_refusal(client: TestClient) -> None:
    job = client.post("/api/planner/hindsight/known/job", json=PLAN).json()
    while client.get(f"/api/planner/jobs/{job['id']}").json()["state"] == "running":
        pass
    done = client.get(f"/api/planner/hindsight/known/jobs/{job['id']}")
    assert (done.status_code, done.json()["ways"][0]["key"]) == (200, "winner")
    for wrong in ({"lookback_months": 0}, {"end": "2020-01-01"}):
        refused = client.post("/api/planner/hindsight/known", json={**PLAN, **wrong})
        assert refused.status_code == 422


def test_what_the_stocks_may_be_picked_from(client: TestClient) -> None:
    lists = {x["name"]: x for x in client.get("/api/planner/hindsight/lists").json()}
    index = lists["S&P 500"]
    assert index["as_of"] is not None
    symbols = {m["symbol"]: m for m in index["members"]}
    assert symbols["AAPL"]["kind"] == "Information Technology"
    funds = {m["symbol"] for m in lists["ETFs in New York"]["members"]}
    assert {"SPY", "XLK"} <= funds
    assert not funds & {m["symbol"] for m in lists["Funds in Tel Aviv"]["members"]}
