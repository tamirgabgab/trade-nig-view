"""TY9's breakeven map on ``/api/planner/map``: every cell is the engine's difference at that
point, each row's line is the breakevens' bisection, today's point is the plan as typed, and the
map runs in the background beside Compare's runs."""

from __future__ import annotations

from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.api.jobs import Jobs
from app.api.scenario import APPRECIATION, TOLERANCE, ScenarioRequest, scenario_spec
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.planner import study
from app.planner.breakeven_map import APPRECIATIONS, MARKET_RETURNS
from app.planner.data import MacroMemo
from app.planner.objective import Kind, Objective
from app.planner.scenario_data import Change, ScenarioSpec, difference, run
from tests.api.test_planner_scenario import BASE, HOME, MARKET
from tests.api.test_planner_scenario_options import post as run_post

SAVED = {**MARKET, "deposits": [{"date": "2012-01-02", "amount": 100_000}]}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


#: The plain map, drawn once for the module: every e2e client gives the same one.
DRAWN: dict[str, dict[str, Any]] = {}


def post(client: TestClient, **changes: Any) -> dict[str, Any]:
    if not changes and "base" in DRAWN:
        return DRAWN["base"]
    response = client.post("/api/planner/map", json={**BASE, **changes})
    assert response.status_code == 200, response.text
    if not changes:
        DRAWN["base"] = response.json()
    return response.json()


def engine(client: TestClient, body: dict[str, Any]) -> tuple[ScenarioSpec, MacroMemo]:
    state = cast("Any", client.app.state)  # type: ignore[attr-defined]
    macro = MacroMemo(cast("MacroService", state.macro_service))
    bars, universe = cast("BarService", state.bar_service), cast("Universe", state.universe)
    spec, _, _ = scenario_spec(ScenarioRequest.model_validate(body), bars, macro, universe)
    return spec, macro


def test_every_cell_is_the_difference_there(client: TestClient) -> None:
    body = post(client)
    assert (body["appreciations"], body["market_returns"]) == (
        list(APPRECIATIONS),
        list(MARKET_RETURNS),
    )
    assert (len(body["cells"]), len(body["cells"][0])) == (17, 13)
    assert body["appreciations"][0] == -0.02
    assert body["market_returns"][-1] == 0.14
    spec, macro = engine(client, BASE)
    for m, row in zip(MARKET_RETURNS, body["cells"], strict=True):
        for a, got in zip(APPRECIATIONS, row, strict=True):
            result = run(spec, macro, Change(appreciation=a, market_return=m))
            assert got["nominal"] == pytest.approx(result.x.wealth - result.y.wealth, rel=1e-12)
            assert got["real"] == pytest.approx(
                result.x.wealth_real - result.y.wealth_real, rel=1e-12
            )
            assert got["objective"] is None
    assert body["objective"] == "end_value"


def test_each_rows_line_is_the_breakevens_bisection(client: TestClient) -> None:
    body = post(client)
    assert body["solutions"] == [[] if a is None else [a] for a in body["line"]]
    spec, macro = engine(client, BASE)
    for m, line, row in zip(MARKET_RETURNS, body["line"], body["cells"], strict=True):

        def gap(a: float, m: float = m) -> float:
            return difference(spec, macro, Change(appreciation=a, market_return=m))

        assert line == study.breakeven(gap, APPRECIATION[0], APPRECIATION[-1], tolerance=TOLERANCE)
        if line is not None:  # the cells change sign across it
            left = [c["nominal"] for a, c in zip(APPRECIATIONS, row, strict=True) if a < line]
            right = [c["nominal"] for a, c in zip(APPRECIATIONS, row, strict=True) if a > line]
            assert all(v < 0 for v in left) or all(v > 0 for v in left)
            if left and right:
                assert (left[-1] > 0) != (right[0] > 0)
    assert any(v is not None for v in body["line"])
    # The run's own breakeven appreciation is a line at the mix's real return, not on this map.
    assert run_post(client, "run")["breakeven"]["appreciation"] is not None


def test_an_objective_is_compared_in_the_cells_and_the_line(client: TestClient) -> None:
    body = post(client, objective={"kind": "average"})
    assert body["objective"] == "average"
    spec, macro = engine(client, {**BASE, "objective": {"kind": "average"}})
    chosen = Objective(kind=Kind.AVERAGE)
    m, a = MARKET_RETURNS[5], APPRECIATIONS[7]
    result = run(spec, macro, Change(appreciation=a, market_return=m))
    want = study.side_objective(result, result.x, chosen) - study.side_objective(
        result, result.y, chosen
    )
    assert body["cells"][5][7]["objective"] == pytest.approx(want, rel=1e-12)
    # A goal is 0 or 1: the map compares the end value.
    goal = post(client, objective={"kind": "goal", "goal": 1_000_000})
    assert goal["objective"] == "end_value"
    assert goal["cells"][0][0]["objective"] is None


def test_today_is_the_plan_as_typed(client: TestClient) -> None:
    body = post(client)
    # The e2e apartment grows at an assumed 3% a year.
    assert body["today"]["appreciation"] == pytest.approx(0.03, abs=1e-3)
    assert -0.5 < body["today"]["market_return"] < 1.0
    assert any("today's point is the plan as typed" in w for w in body["assumptions"])


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ({"x": {"market": SAVED}, "y": {"market": MARKET}}, "needs an apartment in the pair"),
        ({"x": {"home": HOME}, "y": {"home": {**HOME, "price": 1_200_000}}}, "asset mix"),
    ],
)
def test_a_map_without_its_axes_is_refused(
    client: TestClient, case: dict[str, Any], reason: str
) -> None:
    response = client.post("/api/planner/map", json={**case, "end": BASE["end"]})
    assert response.status_code == 422
    assert reason in response.json()["detail"]


def test_three_options_say_every_option_moves(client: TestClient) -> None:
    body = post(client, more=[{"market": MARKET}], pair=[0, 2])
    assert any("Every option takes the point's rates" in w for w in body["assumptions"])


def ended(client: TestClient, started: Any) -> dict[str, Any]:
    assert started.status_code == 200, started.text
    jobs = cast("Jobs", client.app.state.planner_jobs)  # type: ignore[attr-defined]
    for thread in jobs.threads:
        thread.join(120)
    return client.get(f"/api/planner/jobs/{started.json()['id']}").json()


def test_the_map_in_the_background_is_the_synchronous_one(client: TestClient) -> None:
    compare = client.post("/api/planner/simulate/job", json={**BASE, "runs": 10})
    job = ended(client, client.post("/api/planner/map/job", json=BASE))
    assert job["state"] == "done"
    got = client.get(f"/api/planner/map/jobs/{job['id']}").json()
    assert got == post(client)
    # Its own kind: Compare's run beside it was not stopped.
    assert ended(client, compare)["state"] == "done"


def test_a_stopped_map_ends_at_its_next_row(client: TestClient) -> None:
    started = client.post("/api/planner/map/job", json=BASE)
    job_id = started.json()["id"]
    assert client.delete(f"/api/planner/jobs/{job_id}").status_code == 204
    assert ended(client, started)["state"] == "cancelled"
    stopped = client.get(f"/api/planner/map/jobs/{job_id}")
    assert (stopped.status_code, stopped.json()["code"]) == (409, "job_cancelled")
