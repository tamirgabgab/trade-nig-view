"""ES3a's ``/api/planner/equity-compare``: the indicator's E0 and A, the pure function's numbers,
the lookback window's marks, the 1h interval's daily RSU value, and the 422s."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.models.bars import date_to_ts
from app.planner.equity_compare import Terms, equity_compare


def post(client: TestClient, status: int = 200, **body: Any) -> dict[str, Any]:
    response = client.post("/api/planner/equity-compare", json={"symbol": "AAPL", **body})
    assert response.status_code == status, response.text
    return response.json()


T0 = date_to_ts(date(2024, 3, 1))


def test_the_endpoint_is_the_indicator_and_the_pure_function(e2e_client: TestClient) -> None:
    out = post(e2e_client, time=T0, amount=10_000, vesting_months=12, p=0.1)
    ind = e2e_client.post(
        "/api/indicators/compute",
        json={"symbol": "AAPL", "id": "espp_price", "params": {"rsu_line": True}},
    ).json()
    times = np.array([date_to_ts(date.fromisoformat(t)) for t in ind["time"]])
    source = np.array(ind["outputs"]["source"], dtype=np.float64)
    i0 = int(np.searchsorted(times, T0))
    assert out["t0"] == int(times[i0])
    assert out["e0"] == pytest.approx(ind["outputs"]["price"][i0], rel=1e-12)
    assert out["a"] == pytest.approx(ind["outputs"]["rsu"][i0], rel=1e-12)
    want = equity_compare(
        times, source, i0, out["e0"], out["a"],
        Terms(vesting_months=12, amount=10_000.0, p=0.1),
    )  # fmt: skip
    assert out["espp"]["net"] == pytest.approx(want.espp.net.tolist(), rel=1e-12)
    assert out["rsu"]["net_pct"] == pytest.approx(want.rsu.net_pct.tolist(), rel=1e-12)  # type: ignore[union-attr]
    assert out["espp_breakeven"]["net_after"] == pytest.approx(want.espp_breakeven.net_after)
    assert out["vest_time"] == date_to_ts(date(2025, 3, 1))  # t0 is 1 Mar 2024 (a Friday)
    assert out["verified"] is False
    assert 1 - out["e0"] / out["r0"] >= 0.15 - 1e-12


def test_the_lookback_window_marks(e2e_client: TestClient) -> None:
    out = post(e2e_client, time=T0, lookback_months=6)
    assert out["lookback_start"] == date_to_ts(date(2023, 9, 1))
    assert out["lookback_start"] <= out["min_time"] <= out["t0"]
    # The min bar is t0 when the price fell over the offering, else the lookback's.
    expected = 0.85 * out["r0"] if out["min_time"] == out["t0"] else out["e0"]
    assert out["e0"] == pytest.approx(expected)
    assert out["e0"] == pytest.approx(0.85 * out["min_price"])


def test_hourly_bars_read_the_daily_grant_value(e2e_client: TestClient) -> None:
    bars = e2e_client.get("/api/bars", params={"symbol": "AAPL", "interval": "1h"}).json()["bars"]
    last = bars[-1]["time"]
    out = post(e2e_client, status=200, interval="1h", time=last, lookback_months=1)
    daily = e2e_client.get("/api/bars", params={"symbol": "AAPL"}).json()["bars"]
    day = datetime.fromtimestamp(last, UTC).date()
    before = [b["close"] for b in daily if date.fromisoformat(b["time"]) < day]
    assert out["a"] == pytest.approx(sum(before[-30:]) / 30, rel=1e-12)


def test_short_history_and_no_bar_are_422(e2e_client: TestClient) -> None:
    bars = e2e_client.get("/api/bars", params={"symbol": "AAPL", "interval": "1h"}).json()["bars"]
    body = post(e2e_client, status=422, interval="1h", time=bars[0]["time"], lookback_months=6)
    assert body["code"] == "equity_compare_unavailable"
    assert "6 months" in body["detail"]
    assert post(e2e_client, status=422, time=4_000_000_000)["code"] == "equity_compare_unavailable"


@pytest.mark.parametrize(
    "bad",
    [{"discount": 60}, {"marginal_rate": 1.0}, {"vesting_months": 49}, {"amount": 0}, {"p": -1}],
)
def test_bad_terms_are_422(e2e_client: TestClient, bad: dict[str, Any]) -> None:
    assert post(e2e_client, status=422, time=T0, **bad)["code"] == "validation_error"
