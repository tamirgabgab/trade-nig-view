"""``GET /api/spread`` (A2b): the pane's bars, the range check, and no spread without Alpaca."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data.cache.spread_cache import SpreadCache
from app.data.spread_service import SpreadService
from tests.unit.data.test_spread_service import OPEN, Source


def test_the_spread_is_served_per_bar(client: TestClient, tmp_path: Path) -> None:
    cast("FastAPI", client.app).state.spread_service = SpreadService(
        [Source(now=OPEN + 86_400)], SpreadCache(tmp_path / "spread.db")
    )
    params = {"symbol": "AAA", "interval": "30s", "start": OPEN - 30, "end": OPEN + 59}
    body = client.get("/api/spread", params=params).json()
    assert body["symbol"] == "AAA"
    assert [b["time"] for b in body["bars"]] == [OPEN, OPEN + 30]
    assert [b["cents"] for b in body["bars"]] == pytest.approx([2.0, 2.0])
    assert [b["bps"] for b in body["bars"]] == pytest.approx([2.0, 2.0])


def test_an_hour_a_request_at_most(client: TestClient) -> None:
    params = {"symbol": "AAA", "interval": "1s", "start": OPEN, "end": OPEN + 3600}
    response = client.get("/api/spread", params=params)
    assert response.status_code == 422
    assert response.json()["code"] == "spread_range"


def test_no_spread_without_alpaca(client: TestClient) -> None:
    params = {"symbol": "AAA", "interval": "1s", "start": OPEN, "end": OPEN + 299}
    response = client.get("/api/spread", params=params)
    assert response.status_code == 422
    assert "Alpaca" in response.json()["detail"]
