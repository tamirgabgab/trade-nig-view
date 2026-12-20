"""TY8 on ``/api/planner/simulate`` and ``/study``: the fan's last month is the existing numbers,
each world and window has its colours, and a clicked world or window is that realization alone."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.scenario import scenario_spec
from app.api.simulate import SimulateRequest, _worlds  # pyright: ignore[reportPrivateUsage]
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.planner.data import MacroMemo
from app.planner.paths import make_world
from app.planner.scenario_data import Change, run
from app.planner.study import worth_path
from tests.api.test_planner_scenario import BASE, HISTORICAL, HOME, MARKET

WORLD_X = {"home": {**HOME, **HISTORICAL}}
RICH = {"market": {**MARKET, "deposits": [{"date": "2012-01-02", "amount": 100_000}]}}
ON_THE_WAY = ["end_value", "average", "drawdown"]


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def post(client: TestClient, path: str, **changes: Any) -> dict[str, Any]:
    response = client.post(f"/api/planner/{path}", json={**BASE, **changes})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("kind", [*ON_THE_WAY, "goal", "slope"])
def test_the_last_months_odds_are_p_win(client: TestClient, kind: str) -> None:
    objective = {"kind": kind}
    worlds = post(client, "simulate", x=WORLD_X, runs=30, objective=objective)
    windows = post(client, "study", step_months=6, horizons_years=[5], objective=objective)
    if kind in ON_THE_WAY:
        assert worlds["fan"]["by"] == kind
        assert worlds["fan"]["lead"][-1] == pytest.approx(worlds["objective"]["p_win"], abs=1e-6)
        assert windows["fan"]["lead"][-1] == pytest.approx(
            windows["summary"]["objective"]["p_win"], abs=1e-6
        )
    else:  # a goal and a slope follow the net worth: the end value's odds
        assert worlds["fan"]["by"] == "end_value"
        assert worlds["fan"]["lead"][-1] == pytest.approx(worlds["p_win"], abs=1e-6)
        assert windows["fan"]["lead"][-1] == pytest.approx(windows["summary"]["p_win"], abs=1e-6)


def test_the_last_months_bands_are_the_real_end_values(client: TestClient) -> None:
    body = post(client, "simulate", x=WORLD_X, runs=30)
    samples, bands = body["samples"], body["fan"]["bands"]
    for band, name in zip(bands, ["x_wealth_real", "y_wealth_real"], strict=True):
        for p in (10, 25, 50, 75, 90):
            want = np.percentile(samples[name], p)
            assert band[f"p{p}"][-1] == pytest.approx(want, abs=0.01)
    assert len(body["fan"]["months"]) == len(bands[0]["p50"]) == 121


def test_every_options_odds_of_being_best_at_the_end_are_the_ranking(client: TestClient) -> None:
    worlds = post(client, "simulate", x=WORLD_X, more=[RICH], pair=[2, 1], runs=20)
    windows = post(client, "study", more=[RICH], pair=[2, 1], step_months=12, horizons_years=[5])
    for body in (worlds, windows):
        fan = body["fan"]
        assert len(fan["bands"]) == len(fan["best"]) == 3
        best = [row[-1] for row in fan["best"]]
        np.testing.assert_allclose(best, body["ranking"]["best"], atol=1e-6)
        assert fan["lead"][-1] == pytest.approx(body["ranking"]["beats"][2][1], abs=1e-6)


def test_each_world_and_window_has_its_colours(client: TestClient) -> None:
    worlds = post(client, "simulate", x=WORLD_X, runs=12)["samples"]
    assert len(worlds["market_return"]) == len(worlds["inflation"]) == 12
    assert len(set(worlds["market_return"])) > 1  # each world its own market
    windows = post(client, "study", step_months=12, horizons_years=[5])["windows"]
    assert all(w["market_return"] is not None for w in windows)
    # The e2e plan assumes a constant inflation: the same rate in every window.
    assert {round(w["inflation"], 3) for w in windows} == {0.025}
    # A goal's scatter plots each window's real end values: the end value's objective.
    for w in windows:
        assert w["x_wealth_real"] == pytest.approx(w["x_objective"], rel=1e-12)
        assert w["y_wealth_real"] == pytest.approx(w["y_objective"], rel=1e-12)
        assert w["x_wealth_real"] < w["x_wealth"]  # in the window's first day's shekels


def test_a_clicked_world_is_that_world_alone(client: TestClient) -> None:
    body = {**BASE, "x": WORLD_X, "runs": 12}
    samples = post(client, "simulate", **body)["samples"]
    clicked = post(client, "simulate/world", **body, index=7)
    assert clicked["wealth"][0] == pytest.approx(samples["x_wealth"][7], abs=0.01)
    assert clicked["wealth"][1] == pytest.approx(samples["y_wealth"][7], abs=0.01)
    # The engine alone, on world 7 of the same seed.
    request = SimulateRequest.model_validate(body)
    state = cast("Any", client.app.state)  # type: ignore[attr-defined]
    macro = MacroMemo(cast("MacroService", state.macro_service))
    bars, universe = cast("BarService", state.bar_service), cast("Universe", state.universe)
    spec, _, _ = scenario_spec(request, bars, macro, universe)
    _, worlds, _ = _worlds(request, spec, macro)
    alone = run(spec, macro, Change(world=make_world(worlds, 7)))
    days, worth = worth_path(alone.x)
    assert [p["worth"] for p in clicked["paths"]["x"]] == pytest.approx(list(worth), rel=1e-12)
    assert len(clicked["paths"]["x"]) == len(days)


def test_a_world_beyond_the_runs_is_refused(client: TestClient) -> None:
    response = client.post("/api/planner/simulate/world", json={**BASE, "runs": 10, "index": 10})
    assert response.status_code == 422
    assert "10 worlds" in response.json()["detail"]


def test_a_clicked_window_is_that_window_alone(client: TestClient) -> None:
    study = {"step_months": 12, "horizons_years": [5]}
    windows = post(client, "study", **study)["windows"]
    window = windows[3]
    clicked = post(client, "study/window", **study, start=window["start"])
    assert clicked["wealth"][:2] == pytest.approx([window["x_wealth"], window["y_wealth"]])
    assert clicked["paths"]["x"][0]["date"] >= window["start"]


def test_a_start_no_window_has_is_refused(client: TestClient) -> None:
    response = client.post("/api/planner/study/window", json={**BASE, "start": "2004-03-02"})
    assert response.status_code == 422
    assert "No window" in response.json()["detail"]
