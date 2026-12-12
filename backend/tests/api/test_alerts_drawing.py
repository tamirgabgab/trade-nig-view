"""Alerts on drawings (LP5, ADR 0154) through the API: an alert on a saved drawing, refused on one
not saved, paused when a save drops its drawing and resumed when a save brings it back."""

from __future__ import annotations

from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data.alerts import GONE, AlertService


def save(client: TestClient, drawings: list[dict[str, Any]]) -> None:
    revision = client.get("/api/drawings/AAPL").json()["revision"]
    saved = client.put("/api/drawings/AAPL", json={"revision": revision, "drawings": drawings})
    assert saved.status_code == 200, saved.text


def line(price: float) -> dict[str, Any]:
    return {
        "id": "h1",
        "type": "horizontal_line",
        "points": [{"time": 1_700_000_000, "price": price}],
    }


RULE: dict[str, Any] = {"kind": "drawing", "drawing_id": "h1", "interval": "1D"}
ALERT: dict[str, Any] = {"symbol": "AAPL", "title": "Horizontal line, AAPL 1D", "rule": RULE}


def alert(client: TestClient) -> dict[str, Any]:
    return client.get("/api/alerts").json()["alerts"][0]


def test_an_alert_follows_its_drawing_through_the_saves(e2e_client: TestClient) -> None:
    missing = e2e_client.post("/api/alerts", json=ALERT)
    assert missing.status_code == 422
    assert missing.json()["code"] == "alert_rule_unavailable"
    save(e2e_client, [line(1e6)])
    made = e2e_client.post("/api/alerts", json=ALERT)
    assert made.status_code == 201, made.text
    assert made.json()["side"] == "below"
    assert made.json()["rule"]["seen"]
    save(e2e_client, [line(1.0)])  # dragged under the price: armed afresh, no firing
    assert (alert(e2e_client)["side"], e2e_client.get("/api/alerts").json()["log"]) == ("above", [])
    save(e2e_client, [])
    gone = alert(e2e_client)
    assert (gone["active"], gone["note"]) == (False, GONE)
    save(e2e_client, [line(1.0)])  # Undo
    back = alert(e2e_client)
    assert (back["active"], back["note"], back["side"]) == (True, None, "above")


def test_a_rule_a_drawing_cannot_have_is_a_problem(e2e_client: TestClient) -> None:
    save(e2e_client, [line(1e6)])
    channel = {**ALERT, "rule": {**RULE, "edge": "upper"}}
    refused = e2e_client.post("/api/alerts", json=channel)
    assert refused.status_code == 422
    assert refused.headers["content-type"].startswith("application/problem+json")
    seconds = {**ALERT, "rule": {**RULE, "interval": "5s"}}
    assert e2e_client.post("/api/alerts", json=seconds).status_code == 422


def test_a_save_answers_even_when_following_its_alerts_fails(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = cast(AlertService, cast(FastAPI, e2e_client.app).state.alerts)

    def broken(symbol: str) -> None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(service, "follow", broken)
    save(e2e_client, [line(1.0)])
    assert e2e_client.get("/api/drawings/AAPL").json()["drawings"][0]["id"] == "h1"
