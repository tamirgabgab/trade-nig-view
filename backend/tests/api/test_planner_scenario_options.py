"""Three and four options on ``/api/planner/run``, ``/study`` and ``/simulate`` (TY7): the
pair the pairwise studies compare, and every option ranked."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_scenario import BASE, HISTORICAL, HOME, MARKET


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def post(client: TestClient, path: str, **changes: Any) -> dict[str, Any]:
    response = client.post(f"/api/planner/{path}", json={**BASE, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_a_copy_of_option_a_ties_with_it_and_leaves_the_pair_alone(client: TestClient) -> None:
    pair = post(client, "run")
    body = post(client, "run", more=[BASE["x"]])
    a, b, c = body["options"]
    assert c == a
    assert (body["x"], body["y"]) == (pair["x"], pair["y"]) == (a, b)
    assert body["difference"] == pair["difference"]
    assert body["objective"]["all"] == [
        body["objective"]["x"],
        body["objective"]["y"],
        body["objective"]["x"],
    ]


def test_the_pair_is_the_responses_x_and_y(client: TestClient) -> None:
    rich = {"market": {**MARKET, "deposits": [{"date": "2012-01-02", "amount": 100_000}]}}
    body = post(client, "run", more=[rich], pair=[2, 0])
    a, _, c = body["options"]
    assert (body["x"], body["y"]) == (c, a)
    assert body["difference"] == pytest.approx(c["wealth"] - a["wealth"])
    # One budget: C's own deposit tops A and B up on its day.
    assert a["topped_up"] == pytest.approx(100_000)
    assert body["spent"] == pytest.approx(post(client, "run")["spent"] + 100_000)


BAD: list[dict[str, object]] = [
    {"pair": [0, 0]},
    {"pair": [0, 2]},
    {"more": [{}, {}, {}]},
]


@pytest.mark.parametrize("changes", BAD)
def test_pairs_and_options_beyond_range_are_validation_errors(
    client: TestClient, changes: dict[str, Any]
) -> None:
    response = client.post("/api/planner/run", json={**BASE, **changes})
    assert response.status_code == 422


def test_option_cs_error_names_its_field(client: TestClient) -> None:
    bad = {"home": {**HOME, "equity": 2_000_000}}
    response = client.post("/api/planner/run", json={**BASE, "more": [bad]})
    assert response.status_code == 422
    assert str(response.json().get("field", "")).startswith("c.")


def test_a_study_ranks_every_option(client: TestClient) -> None:
    body = post(
        client,
        "study",
        more=[BASE["x"], {"market": {"assets": [{"symbol": "AAPL"}], "use_fx": False}}],
        step_months=12,
        horizons_years=[5],
    )
    ranking = body["ranking"]
    assert sum(ranking["best"]) == pytest.approx(1.0)
    # A and its copy C tie in every window: the same share and half against each other.
    assert ranking["best"][0] == pytest.approx(ranking["best"][2])
    assert ranking["beats"][0][2] == pytest.approx(0.5)
    assert all(len(w["objectives"]) == 4 for w in body["windows"])
    assert body["summary"]["objective"]["p_win"] == pytest.approx(ranking["beats"][0][1])
    cells = [c for row in body["win_map"]["rows"] for c in row["cells"] if c is not None]
    assert cells
    assert all(c["best"] in (1, 3, None) for c in cells)  # A ties with C: never alone


def test_a_simulation_ranks_every_option(client: TestClient) -> None:
    x = {"home": {**HOME, **HISTORICAL}}
    body = post(client, "simulate", x=x, more=[x], runs=20)
    ranking, samples = body["ranking"], body["samples"]
    assert sum(ranking["best"]) == pytest.approx(1.0)
    assert ranking["best"][0] == pytest.approx(ranking["best"][2])
    assert [len(v) for v in samples["objectives"]] == [20, 20, 20]
    assert samples["objectives"][0] == samples["x_objective"]
    assert body["objective"]["p_win"] == pytest.approx(ranking["beats"][0][1])


def test_a_mix_outside_the_pair_is_noted_where_every_option_is_ranked(client: TestClient) -> None:
    # A and B hold AAPL; C, outside the pair, holds NVDA.
    apartment = {"home": {**HOME, "start": "2016-01-15"}, "market": MARKET}
    other = {"market": {**MARKET, "assets": [{"symbol": "NVDA"}]}}
    three = {"x": apartment, "more": [other], "end": "2021-01-15"}
    # The run's breakeven market return and sensitivity are the pair's: one mix, no note.
    run = post(client, "run", **three)["assumptions"]
    assert not any("different mixes" in note for note in run)
    # The worlds rank every option: one modelled market replaces C's mix too.
    worlds = post(client, "simulate", **three, method="monte_carlo", runs=10)["assumptions"]
    assert any("hold different mixes" in note for note in worlds)
