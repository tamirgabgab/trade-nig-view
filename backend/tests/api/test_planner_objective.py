"""TY0's objective through the Planner's endpoints: at its default (the end value) every new field
is a number the response already had, so nothing a screen shows moves; the other objectives are
checked against what they must equal on the same run."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_scenario import BASE, HISTORICAL, HOME
from tests.api.test_planner_withdraw import FLAT
from tests.api.test_planner_withdraw_home import HOME as HOME_KEPT
from tests.api.test_planner_withdraw_retire import RETIRE
from tests.api.test_planner_withdraw_study import MIX


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def post(client: TestClient, path: str, body: dict[str, Any], **changes: Any) -> dict[str, Any]:
    response = client.post(f"/api/planner/{path}", json={**body, **changes})
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------- Compare


def test_a_run_scores_the_real_end_value_by_default(client: TestClient) -> None:
    body = post(client, "run", BASE)
    objective = body["objective"]
    assert objective["kind"] == "end_value"
    assert objective["x"] == pytest.approx(body["x"]["wealth_real"], rel=1e-12)
    assert objective["y"] == pytest.approx(body["y"]["wealth_real"], rel=1e-12)
    assert objective["difference"] == pytest.approx(body["difference_real"], rel=1e-12)
    assert body["breakeven"]["objective"] == "end_value"


def test_the_breakevens_follow_a_continuous_objective_and_not_a_goal(client: TestClient) -> None:
    plain = post(client, "run", BASE)["breakeven"]
    average = post(client, "run", BASE, objective={"kind": "average"})
    assert average["objective"]["kind"] == "average"
    assert average["breakeven"]["objective"] == "average"
    # The breakeven solves on the average now, not on the end value.
    assert 0.03 < average["breakeven"]["appreciation"] != pytest.approx(plain["appreciation"])
    goal = post(client, "run", BASE, objective={"kind": "goal"})
    assert goal["objective"]["x"] in (0, 1)
    assert goal["breakeven"] == plain  # a goal has no crossing: the end value's breakevens


def test_compare_has_no_income_so_an_income_objective_scores_the_end_value(
    client: TestClient,
) -> None:
    body = post(client, "run", BASE, objective={"kind": "consumption"})
    assert body["objective"]["kind"] == "end_value"
    assert body["objective"]["x"] == pytest.approx(body["x"]["wealth_real"], rel=1e-12)
    assert any("consumption" in w for w in body["warnings"])


def test_a_drawdown_objective_is_the_end_value_less_its_penalty(client: TestClient) -> None:
    plain = post(client, "run", BASE)["objective"]
    soft = post(client, "run", BASE, objective={"kind": "drawdown", "penalty": 0})["objective"]
    assert soft["x"] == pytest.approx(plain["x"], rel=1e-12)
    hard = post(client, "run", BASE, objective={"kind": "drawdown", "penalty": 1})["objective"]
    assert hard["x"] <= plain["x"]


def test_a_study_scores_every_window_and_cell(client: TestClient) -> None:
    body = post(client, "study", BASE, first_start="2005-01-15", step_months=6)
    summary = body["summary"]
    objective = summary["objective"]
    assert objective["kind"] == "end_value"
    # The same deflator on both sides of a window: x is ahead in real terms when it is in cash.
    assert objective["p_win"] == summary["p_win"]
    assert objective["median_difference"] == pytest.approx(
        summary["median_difference_real"], rel=1e-9
    )
    for window in body["windows"]:
        ahead = window["x_wealth"] > window["y_wealth"]
        assert (window["x_objective"] > window["y_objective"]) == ahead
    for row in body["win_map"]["rows"]:
        for cell in row["cells"]:
            if cell is not None:
                assert np.sign(cell["objective_difference"]) == np.sign(cell["difference"])


def test_a_simulation_scores_every_world(client: TestClient) -> None:
    home = {**HOME, **HISTORICAL}
    body = post(client, "simulate", BASE, x={"home": home}, runs=30)
    objective, samples = body["objective"], body["samples"]
    assert objective["kind"] == "end_value"
    assert objective["p_win"] == body["p_win"]
    assert samples["x_objective"] == samples["x_wealth_real"]
    assert objective["x"]["p50"] == pytest.approx(body["x"]["wealth_real"]["p50"], rel=1e-9)
    assert objective["dominance"] == body["dominance"]


# ---------------------------------------------------------------- Withdraw


def test_a_withdrawal_scores_what_is_left_by_default(client: TestClient) -> None:
    body = post(client, "withdraw", FLAT)
    assert body["objective"] == {
        "kind": "end_value",
        "value": pytest.approx(body["summary"]["balance_real"], rel=1e-12),
    }
    taken = post(client, "withdraw", FLAT, objective={"kind": "withdrawals"})
    assert taken["objective"]["value"] == pytest.approx(body["summary"]["taken_real"], rel=1e-12)
    # Risk neutral, the certainty equivalent is the mean month: 10,000 for five whole years.
    neutral = post(client, "withdraw", FLAT, objective={"kind": "consumption", "gamma": 0})
    assert neutral["objective"]["value"] == pytest.approx(10_000, rel=1e-12)
    # The goal names the start by default: 400,000 left is under the 1,000,000 put in.
    goal = post(client, "withdraw", FLAT, objective={"kind": "goal"})
    assert goal["objective"]["value"] == 0
    met = post(client, "withdraw", FLAT, objective={"kind": "goal", "goal": 400_000})
    assert met["objective"]["value"] == 1


def test_every_realization_of_a_study_is_scored(client: TestClient) -> None:
    plain = post(client, "withdraw/study", MIX)
    assert plain["objective"] == "end_value"
    for one in plain["realizations"]:
        assert one["objective"] == pytest.approx(one["left_real"], rel=1e-12)
    taken = post(client, "withdraw/study", MIX, objective={"kind": "withdrawals"})
    assert taken["objective"] == "withdrawals"
    for one in taken["realizations"]:
        assert one["objective"] == pytest.approx(one["taken_real"], rel=1e-12)
    worst = post(client, "withdraw/study", MIX, objective={"kind": "worst_year"})
    for one in worst["realizations"]:
        # A year's mean month is at least the year's lowest month.
        assert one["objective"] >= one["lowest_net_real"] - 1e-9


def test_the_goal_of_a_plan_with_an_apartment_is_its_start_counted_net(client: TestClient) -> None:
    """What is left is net of the account's sale (the tax on all of it, at a cost share of 0), so
    the start the goal names is too: the study's ``start_worth``, not the gross 3,000,000."""
    body = {
        **FLAT,
        "cost_share_pct": 0,
        "rule": {"kind": "fixed", "amount": 1, "indexed": False},
        "returns": {"mode": "assumed", "yearly_pct": 1},
        "home": HOME_KEPT,
    }
    run = post(client, "withdraw", body, objective={"kind": "goal"})
    left = run["summary"]["liquidation_real"]
    assert 2_750_000 < left < 3_000_000
    assert run["objective"]["value"] == 1


def test_each_world_of_a_retirement_names_its_own_start(client: TestClient) -> None:
    body = post(client, "withdraw/retire/simulate", RETIRE, runs=20, objective={"kind": "goal"})
    met = [one["objective"] for one in body["realizations"]]
    assert met == [float(one["left_real"] >= one["switch_value"]) for one in body["realizations"]]
    assert 0 < sum(met) < len(met)  # the median start would not tell them apart
