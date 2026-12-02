"""``GET /api/spread`` (A2b): the pane's bars, the range check, and no spread without Alpaca."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data import spread_profile as sp
from app.data.cache.spread_cache import SpreadCache
from app.data.spread_profile import SpreadProfiles
from app.data.spread_service import SpreadService
from tests.unit.data.test_spread_profile import FULL, HALF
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


@pytest.mark.parametrize("start", [2**62, 7_300_000_000])  # an int64 overflow (a 500), year 2201
def test_a_time_past_the_calendar_is_a_validation_error(client: TestClient, start: int) -> None:
    params = {"symbol": "AAA", "interval": "1s", "start": start, "end": start + 10}
    response = client.get("/api/spread", params=params)
    assert (response.status_code, response.json()["code"]) == (422, "validation_error")


def test_no_spread_without_alpaca(client: TestClient) -> None:
    params = {"symbol": "AAA", "interval": "1s", "start": OPEN, "end": OPEN + 299}
    response = client.get("/api/spread", params=params)
    assert response.status_code == 422
    assert "Alpaca" in response.json()["detail"]


def test_the_table_is_refused_without_alpaca_and_starts_no_thread(client: TestClient) -> None:
    for method in ("GET", "POST"):
        response = client.request(method, "/api/spread/profile", params={"symbol": "AAA"})
        assert response.status_code == 422
        assert "Alpaca" in response.json()["detail"]
    profiles = cast("FastAPI", client.app).state.spread_profiles
    assert profiles._thread is None


def test_the_table_is_filled_in_the_background_and_read_by_mark(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def days(now: float, *, always: bool = False) -> list[tuple[int, int, int]]:
        return [HALF, FULL]

    monkeypatch.setattr(sp, "profile_days", days)
    now = OPEN + 5 * 86_400
    cache = SpreadCache(tmp_path / "spread.db")
    service = SpreadService([Source(now=now)], cache)
    state = cast("FastAPI", client.app).state
    state.spread_service = service
    state.spread_profiles = profiles = SpreadProfiles(service.source, cache, clock=lambda: now)
    try:
        started = client.post("/api/spread/profile", params={"symbol": "AAA"}).json()
        assert started["planned"] == 40
        body: dict[str, Any] = {}
        for _ in range(500):
            body = client.get("/api/spread/profile", params={"symbol": "AAA"}).json()
            if body["done"] == 40 and not body["running"]:
                break
            threading.Event().wait(0.01)
        assert (body["done"], body["error"], body["span_s"]) == (40, None, 10)
        first = body["by_slot"][0]
        assert (first["slot"], first["n"]) == (0, 2)
        assert first["quoted_cents"] == pytest.approx(2.0)
        assert first["paid_cents"] == pytest.approx(1.0)
        assert [y["year"] for y in body["by_year"]] == [2026]
        assert len(body["by_slot"]) == 23
    finally:
        profiles.stop()
