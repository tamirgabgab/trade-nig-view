"""``/api/alerts`` (G8): create, list, pause, resume, delete, clear the log; RFC 9457 problems."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

PRICE: dict[str, Any] = {
    "symbol": "aaa",
    "title": "AAA crossing 1000",
    "rule": {"kind": "price", "level": 1000},
}


def test_an_alert_is_created_armed_listed_paused_and_deleted(client: TestClient) -> None:
    created = client.post("/api/alerts", json=PRICE)
    assert created.status_code == 201
    alert = created.json()
    assert alert["symbol"] == "AAA"
    assert alert["active"]
    assert alert["trigger"] == "once"
    assert alert["side"] == "below"  # armed on the fixture's last close, under 1000

    listed = client.get("/api/alerts").json()
    assert [a["id"] for a in listed["alerts"]] == [alert["id"]]
    assert listed["log"] == []
    assert listed["seq"] == 0

    paused = client.put(f"/api/alerts/{alert['id']}", json={"active": False}).json()
    assert not paused["active"]
    assert paused["side"] is None
    assert client.put(f"/api/alerts/{alert['id']}", json={"active": True}).json()["side"] == "below"

    assert client.delete("/api/alerts/log").status_code == 204
    assert client.delete(f"/api/alerts/{alert['id']}").status_code == 204
    assert client.get("/api/alerts").json()["alerts"] == []


def test_an_indicator_alert_is_armed_on_the_last_closed_bar(client: TestClient) -> None:
    body = {
        "symbol": "AAA",
        "title": "AAA 1D: RSI crosses above 70",
        "trigger": "every",
        "rule": {
            "kind": "indicator",
            "interval": "1D",
            "indicators": [{"id": "rsi", "params": {"length": 14}}],
            "condition": {
                "left": {"indicator": 0, "output": "rsi"},
                "op": "crosses_above",
                "right": {"value": 70},
            },
        },
    }
    alert = client.post("/api/alerts", json=body).json()
    assert isinstance(alert["checked"], int)
    assert alert["fired"] == 0


def test_problems(client: TestClient) -> None:
    missing = client.put("/api/alerts/nope", json={"active": False})
    assert missing.status_code == 404
    assert missing.json()["code"] == "alert_not_found"
    assert client.delete("/api/alerts/nope").status_code == 404
    unknown = client.post("/api/alerts", json={**PRICE, "symbol": "ZZZZ"})
    assert unknown.status_code == 404
    assert unknown.json()["code"] == "symbol_not_found"
    rules: list[dict[str, Any]] = [
        {"kind": "price", "level": -1},
        {"kind": "price", "level": 1, "direction": "sideways"},
        {"kind": "indicator", "interval": "1D", "condition": {}},
        {"kind": "volume", "level": 1},
    ]
    for rule in rules:
        bad = client.post("/api/alerts", json={**PRICE, "rule": rule})
        assert bad.status_code == 422, rule
        assert bad.headers["content-type"].startswith("application/problem+json")
    condition = {"left": {"price": "close"}, "op": "gt", "right": {"value": 1}}
    never = {"kind": "indicator", "interval": "1D", "extended": True, "condition": condition}
    unavailable = client.post("/api/alerts", json={**PRICE, "rule": never})
    assert unavailable.status_code == 422
    assert unavailable.json()["code"] == "interval_unavailable"
