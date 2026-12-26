"""The compute response says why an indicator against a benchmark has no line."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.indicators.catalog import CATALOG

AGAINST = [i for i, spec in CATALOG.items() if spec.with_peers is not None]


def compute(client: TestClient, symbol: str, indicator: str = "beta_vs", **body: Any) -> Any:
    params = {"benchmark": body.pop("benchmark", "auto")}
    asked = {"symbol": symbol, "id": indicator, "params": params, **body}
    response = client.post("/api/indicators/compute", json=asked)
    assert response.status_code == 200, response.text
    return response.json()


def empty(answer: Any) -> bool:
    return all(v is None for values in answer["outputs"].values() for v in values)


@pytest.mark.parametrize("indicator", AGAINST)
def test_no_automatic_benchmark(e2e_client: TestClient, indicator: str) -> None:
    what = "sector ETF" if indicator == "residual_mr" else "benchmark"
    answer = compute(e2e_client, "TEVA.TA", indicator)
    assert empty(answer)
    assert answer["note"] == f"No automatic {what} for TEVA.TA: choose one"
    assert compute(e2e_client, "AAPL", indicator)["note"] is None


def test_a_benchmark_with_no_bars(e2e_client: TestClient) -> None:
    answer = compute(e2e_client, "AAPL", benchmark="QQQ")
    assert empty(answer)
    assert answer["note"] == "No bars of QQQ to compare with"
    # The names are the settings': DX-Y.NYB is DXY there.
    assert compute(e2e_client, "AAPL", benchmark="DX-Y.NYB")["note"] == (
        "No bars of DXY to compare with"
    )


def test_a_benchmark_whose_bars_are_at_other_times(e2e_client: TestClient) -> None:
    # A stock's hours start at half past, a coin's on the hour.
    answer = compute(e2e_client, "AAPL", benchmark="BTC-USD", interval="1h")
    assert empty(answer)
    assert answer["note"] == "No bar shared with BTC here"
    daily = compute(e2e_client, "AAPL", benchmark="BTC-USD")
    assert not empty(daily)
    assert daily["note"] is None


def test_on_a_longer_interval(e2e_client: TestClient) -> None:
    def daily_on_hours(symbol: str, benchmark: str) -> Any:
        return compute(
            e2e_client, symbol, benchmark=benchmark, interval="1h", indicator_interval="1D"
        )

    assert daily_on_hours("BTC-USD", "auto")["note"] == "No automatic benchmark for BTC: choose one"
    assert daily_on_hours("AAPL", "QQQ")["note"] == "No bars of QQQ to compare with"
    assert daily_on_hours("AAPL", "SPY")["note"] is None
