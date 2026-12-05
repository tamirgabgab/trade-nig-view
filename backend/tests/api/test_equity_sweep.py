"""ES3c's ``/api/planner/equity-sweep``: the default sweep on the daily bars, a case against
``/api/planner/equity-compare``, the background job with its result, and the 422s."""

from __future__ import annotations

import time as clock
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.bars import date_to_ts

T0 = date_to_ts(date(2024, 3, 1))


def post(client: TestClient, status: int = 200, **body: Any) -> dict[str, Any]:
    response = client.post("/api/planner/equity-sweep", json={"symbol": "AAPL", **body})
    assert response.status_code == status, response.text
    return response.json()


def test_the_default_sweep_every_5_bars_of_5_years_held_24_months(e2e_client: TestClient) -> None:
    out = post(e2e_client)
    assert (out["x_param"], out["y_param"], out["metric"]) == ("t0", None, "espp_vs_regular")
    assert out["y"] == []
    n = len(out["x"])
    assert len(out["value"]) == len(out["t0"]) == len(out["sale"]) == n
    stats = out["stats"]
    assert stats["count"] + stats["skipped"] == n
    assert sum(out["counts"]) == stats["count"]
    # The purchases from 5 years back of the last bar; the later 2 years cannot be sold yet.
    assert stats["skipped"] > 0
    assert stats["independent"] is not None
    assert out["verified"] is False


def test_a_case_is_the_comparison_read_at_its_sale_bar(e2e_client: TestClient) -> None:
    sweep = {"x": {"param": "holding", "start": 6, "stop": 18, "step": 6}, "metric": "net_espp"}
    out = post(e2e_client, time=T0, sweep=sweep)
    one = e2e_client.post("/api/planner/equity-compare", json={"symbol": "AAPL", "time": T0}).json()
    for sale, value in zip(out["sale"], out["value"], strict=True):
        k = one["time"].index(sale)
        assert value == pytest.approx(one["espp"]["net_pct"][k], rel=1e-9)
    assert out["x"] == [6, 12, 18]


def test_two_parameters_x_major(e2e_client: TestClient) -> None:
    sweep = {
        "x": {"param": "marginal", "start": 0.31, "stop": 0.33, "step": 0.01},
        "y": {"param": "vesting", "start": 0, "stop": 6, "step": 3},
        "metric": "net_rsu",
    }
    out = post(e2e_client, time=T0, sweep=sweep)
    assert len(out["x"]) == 3
    assert out["y"] == [0, 3, 6]
    assert len(out["value"]) == 9


def test_the_job_gives_the_same_result(e2e_client: TestClient) -> None:
    job = e2e_client.post("/api/planner/equity-sweep/job", json={"symbol": "AAPL"}).json()
    for _ in range(200):
        state = e2e_client.get(f"/api/planner/jobs/{job['id']}").json()["state"]
        if state != "running":
            break
        clock.sleep(0.05)
    result = e2e_client.get(f"/api/planner/equity-sweep/jobs/{job['id']}")
    assert result.status_code == 200, result.text
    assert result.json() == post(e2e_client)


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ({"sweep": {"x": {"param": "holding"}}}, "Pick the purchase day"),
        (
            {"sweep": {"x": {"param": "t0", "step": 1}, "y": {"param": "holding", "step": 1}}},
            "at most",
        ),
        (
            {"time": T0, "sweep": {"x": {"param": "marginal"}, "y": {"param": "marginal"}}},
            "different",
        ),
    ],
)
def test_refusals(e2e_client: TestClient, body: dict[str, Any], message: str) -> None:
    out = post(e2e_client, 422, **body)
    assert message in out["detail"]
