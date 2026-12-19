"""``GET /api/seasonality`` on the synthetic e2e universe (offline)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.data.bar_service import BarService, BarsResult
from app.models.bars import BarFrame


def season(client: TestClient, status: int = 200, **params: str | float) -> Any:
    response = client.get("/api/seasonality", params={"symbol": "AAPL", **params})
    assert response.status_code == status, response.text
    return response.json()


def test_the_three_cuts(e2e_client: TestClient) -> None:
    body = season(e2e_client)
    assert body["returns"] == "log"
    assert [c["label"] for c in body["turn"]] == ["Turn of month", "Rest of month"]
    assert body["turn"][1]["p"] is None  # one comparison, on the turn's row
    assert [c["label"] for c in body["weekdays"]] == ["Mon", "Tue", "Wed", "Thu", "Fri"]
    total = {sum(c["n"] for c in body[cut]) for cut in ("months", "weekdays", "turn")}
    assert len(total) == 1
    tested = [c for cut in ("months", "weekdays", "turn") for c in body[cut] if c["p"] is not None]
    assert tested
    assert all(c["p"] <= c["p_holm"] <= 1 for c in tested)
    assert season(e2e_client, returns="simple")["returns"] == "simple"


def test_settings_and_the_query_set_the_test_and_are_echoed(e2e_client: TestClient) -> None:
    """DEF13: Settings > Quant's fewest days, turn days and level, unless the query asks."""
    body = season(e2e_client)
    assert (body["min_n"], body["turn_days"], body["alpha"]) == (30, 3, 0.05)
    got = e2e_client.get("/api/settings").json()
    settings = got["settings"]
    settings["quant"] |= {"seasonality_min_n": 200, "seasonality_turn_days": 1}
    settings["quant"]["seasonality_alpha"] = 0.01
    saved = e2e_client.put(
        "/api/settings", json={"revision": got["revision"], "settings": settings}
    )
    assert saved.status_code == 200, saved.text
    strict = season(e2e_client)
    assert (strict["min_n"], strict["turn_days"], strict["alpha"]) == (200, 1, 0.01)
    # A month under 200 days has no interval or p; one turn day is a smaller turn.
    assert all(c["ci_low"] is None for c in strict["months"] if c["n"] < 200)
    assert strict["turn"][0]["n"] < body["turn"][0]["n"]
    asked = season(e2e_client, min_n=30, turn_days=3, alpha=0.05)
    assert asked["turn"] == body["turn"]
    assert season(e2e_client, 422, min_n=5)["status"] == 422


def test_replay_and_short_history(e2e_client: TestClient) -> None:
    replayed = season(e2e_client, origin=1_704_844_800)  # 2024-01-10: December is the last whole
    assert replayed["last"] == "2023-12-29"
    assert season(e2e_client)["last"] > replayed["last"]
    assert season(e2e_client, 422, origin=0)["code"] == "not_enough_history"


def test_a_spread_through_zero_is_refused(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = cast("BarService", e2e_client.app.state.bar_service)  # type: ignore[attr-defined]
    real = service.get_bars

    def crossing(*args: Any, **kwargs: Any) -> BarsResult:
        result = real(*args, **kwargs)
        f = result.frame
        close = f.close - f.close.mean()  # some closes under zero
        return replace(
            result, frame=BarFrame(f.time, f.open, f.high, f.low, close, close, f.volume)
        )

    monkeypatch.setattr(service, "get_bars", crossing)
    assert season(e2e_client, 422)["code"] == "non_positive_prices"


def test_a_spread_under_zero_only_after_the_replay_cursor_is_read(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cursor cuts the bars before the check: closes under zero after it do not refuse."""
    origin = 1_704_844_800  # 2024-01-10
    service = cast("BarService", e2e_client.app.state.bar_service)  # type: ignore[attr-defined]
    real = service.get_bars

    def later_negative(*args: Any, **kwargs: Any) -> BarsResult:
        result = real(*args, **kwargs)
        f = result.frame
        close = f.close.copy()
        close[f.time > origin] = -1.0
        return replace(
            result, frame=BarFrame(f.time, f.open, f.high, f.low, close, close, f.volume)
        )

    monkeypatch.setattr(service, "get_bars", later_negative)
    assert season(e2e_client, origin=origin)["last"] == "2023-12-29"
    assert season(e2e_client, 422)["code"] == "non_positive_prices"
