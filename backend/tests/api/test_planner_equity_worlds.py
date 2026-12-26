"""ES5's ``/api/planner/equity-worlds``: every start of history and simulated worlds (both
methods) on the daily bars, the bands' order and shapes, determinism by seed, the background job
with its result, and the 422s."""

from __future__ import annotations

import time as clock
from itertools import pairwise
from typing import Any

import pytest
from fastapi.testclient import TestClient

BODY: dict[str, Any] = {
    "salary": 40_000, "year": 2026, "growth_pct": 3,
    "espp": {"symbol": "AAPL", "start": "2021-01-01"},
    "rsu": {"symbol": "AAPL", "start": "2021-01-01"},
}  # fmt: skip


def post(client: TestClient, status: int = 200, **extra: Any) -> dict[str, Any]:
    response = client.post("/api/planner/equity-worlds", json={**BODY, **extra})
    assert response.status_code == status, response.text
    return response.json()


def _same(a: dict[str, Any], b: dict[str, Any]) -> None:
    assert {**a, "seconds": 0} == {**b, "seconds": 0}


def _check_bands(out: dict[str, Any]) -> None:
    years = len(out["years"])
    for way in ("hold", "diversify"):
        w = out[way]
        for name in ("wealth", "wealth_real", "concentration"):
            bands = w[name]
            rows = [bands[f"p{p}"] for p in (10, 25, 50, 75, 90)]
            assert all(len(row) == years for row in rows)
            for lo, hi in pairwise(rows):
                assert all(x <= y + 1e-9 for x, y in zip(lo, hi, strict=True))
        assert all(0.0 <= c <= 1.0 for c in w["concentration"]["p90"])
        assert len(w["end"]) == len(w["end_real"]) == out["count"]
        assert w["stats"]["p10"] <= w["stats"]["median"] <= w["stats"]["p90"]
    assert 0.0 <= out["won"] <= 1.0
    assert out["verified"] is True


def test_every_start_of_history(e2e_client: TestClient) -> None:
    out = post(e2e_client, mode="history", years=3)
    assert out["mode"] == "history"
    assert out["years"] == [1, 2, 3]
    assert out["count"] > 1
    assert out["splice"] is None
    assert out["model"] is None
    assert out["first_start"] < out["last_start"]
    _check_bands(out)
    # The diversified money sits in the index, so diversify holds less of the employer's stock.
    hold, div = out["hold"]["concentration"]["p50"], out["diversify"]["concentration"]["p50"]
    assert all(d <= h + 1e-9 for d, h in zip(div, hold, strict=True))


def test_simulated_worlds_by_bootstrap(e2e_client: TestClient) -> None:
    out = post(e2e_client, runs=30, years=8)
    assert (out["mode"], out["method"], out["count"]) == ("simulate", "bootstrap", 30)
    assert out["splice"] is not None
    assert out["model"] is None
    _check_bands(out)
    # Worlds differ, so the band is not a line at the horizon.
    assert out["hold"]["wealth"]["p90"][-1] > out["hold"]["wealth"]["p10"][-1]


def test_simulated_worlds_by_the_model(e2e_client: TestClient) -> None:
    out = post(e2e_client, runs=30, years=8, method="model")
    m = out["model"]
    assert {"AAPL", "INDEX", "CPI"} <= set(m["series"])
    k = len(m["series"])
    assert len(m["mean_pct"]) == len(m["sd_pct"]) == k
    assert all(m["correlation"][i][i] == pytest.approx(1.0) for i in range(k))
    # The stock's expected growth is the index's.
    stock, index = m["series"].index("AAPL"), m["series"].index("INDEX")
    assert m["mean_pct"][stock] == pytest.approx(m["mean_pct"][index], rel=1e-9)
    _check_bands(out)


def test_a_typed_mean_and_volatility_replace_the_stock_s(e2e_client: TestClient) -> None:
    out = post(e2e_client, runs=10, method="model", stock_mean_pct=5, stock_sd_pct=40)
    m = out["model"]
    stock = m["series"].index("AAPL")
    assert m["mean_pct"][stock] == pytest.approx(5.0, rel=1e-9)
    assert m["sd_pct"][stock] == pytest.approx(40.0, rel=1e-9)


def test_the_same_seed_gives_the_same_worlds(e2e_client: TestClient) -> None:
    a = post(e2e_client, runs=12, seed=3)
    _same(a, post(e2e_client, runs=12, seed=3))
    b = post(e2e_client, runs=12, seed=4)
    assert a["hold"]["end"] != b["hold"]["end"]
    # More worlds leave the first ones as they were.
    more = post(e2e_client, runs=20, seed=3)
    assert more["hold"]["end"][:12] == a["hold"]["end"]


def test_savings_add_to_both_ways_and_lower_the_concentration(e2e_client: TestClient) -> None:
    a = post(e2e_client, mode="history", years=3)
    b = post(e2e_client, mode="history", years=3, savings=500_000)
    for way in ("hold", "diversify"):
        assert all(y > x for x, y in zip(a[way]["end"], b[way]["end"], strict=True))
        assert b[way]["concentration"]["p50"][-1] < a[way]["concentration"]["p50"][-1]


def test_the_job_gives_the_same_result(e2e_client: TestClient) -> None:
    extra = {"runs": 12, "years": 7}
    job = e2e_client.post("/api/planner/equity-worlds/job", json={**BODY, **extra}).json()
    for _ in range(400):
        state = e2e_client.get(f"/api/planner/jobs/{job['id']}").json()["state"]
        if state != "running":
            break
        clock.sleep(0.05)
    result = e2e_client.get(f"/api/planner/equity-worlds/jobs/{job['id']}")
    assert result.status_code == 200, result.text
    _same(result.json(), post(e2e_client, **extra))


@pytest.mark.parametrize(
    "bad",
    [{"runs": 5}, {"runs": 10_001}, {"years": 0}, {"years": 41}, {"savings": -1},
     {"block_months": 0}, {"mode": "both"}, {"method": "garch"}, {"stock_sd_pct": -1}],
)  # fmt: skip
def test_bad_fields_are_422(e2e_client: TestClient, bad: dict[str, Any]) -> None:
    post(e2e_client, 422, **bad)


def test_refusals(e2e_client: TestClient) -> None:
    assert "years" in post(e2e_client, 422, mode="history", years=30)["detail"]
    # Years that end before the last bar leave nothing to draw.
    assert "before the last bar" in post(e2e_client, 422, years=1)["detail"]
    response = e2e_client.post("/api/planner/equity-worlds", json={"salary": 40_000, "year": 2026})
    assert response.status_code == 422, response.text


def test_the_worlds_cost_linked_to_the_cpi(e2e_client: TestClient) -> None:
    plain = post(e2e_client, mode="history", years=3)
    linked = post(e2e_client, mode="history", years=3, linkage="cpi", insurance=False)
    assert linked["hold"]["end"] != plain["hold"]["end"]
    assert any("linked to the CPI" in w for w in linked["assumptions"])
    assert any("section 345A" in w for w in linked["assumptions"])
