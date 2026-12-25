"""``/api/alerts`` (G8): create, list, pause, resume, delete, clear the log; RFC 9457 problems."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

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

    level = {**PRICE, "title": "AAA crossing 900", "rule": {"kind": "price", "level": 900}}
    moved = client.patch(f"/api/alerts/{alert['id']}", json=level).json()
    assert (moved["id"], moved["rule"]["level"], moved["side"]) == (alert["id"], 900, "below")
    assert client.patch("/api/alerts/gone", json=level).status_code == 404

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


def test_several_alerts_are_created_all_or_none(client: TestClient) -> None:
    move = {"kind": "move", "pct": 5, "direction": "either"}
    two = [
        {"symbol": "aaa", "title": "AAA moves 5%", "rule": move},
        {**PRICE, "title": "AAA crossing 900", "rule": {"kind": "price", "level": 900}},
    ]
    made = client.post("/api/alerts/batch", json={"alerts": two})
    assert made.status_code == 201
    assert [a["title"] for a in made.json()["alerts"]] == ["AAA moves 5%", "AAA crossing 900"]
    assert len(client.get("/api/alerts").json()["alerts"]) == 2

    # One unknown symbol, or one over the 100: none of them is kept, and the reason names it.
    unknown = client.post(
        "/api/alerts/batch", json={"alerts": [PRICE, {**PRICE, "symbol": "ZZZZ"}]}
    )
    assert unknown.status_code == 422
    assert unknown.json()["detail"].startswith("ZZZZ: ")
    over = client.post("/api/alerts/batch", json={"alerts": [PRICE] * 99})
    assert over.status_code == 422
    assert over.json()["code"] == "too_many_alerts"
    assert client.post("/api/alerts/batch", json={"alerts": []}).status_code == 422
    assert len(client.get("/api/alerts").json()["alerts"]) == 2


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


def test_dt7_rules_check_the_symbols_clock(client: TestClient) -> None:
    # AAA trades on the fixtures' own exchange: no NYSE clock for a time, a bell or an ORB.
    for rule in ({"kind": "time", "at": "10:00"}, {"kind": "bell"}, {"kind": "orb"}):
        refused = client.post("/api/alerts", json={**PRICE, "rule": rule})
        assert refused.status_code == 422, rule
        assert refused.json()["code"] == "alert_rule_unavailable"
    move = client.post("/api/alerts", json={**PRICE, "rule": {"kind": "move", "pct": 3}})
    assert move.status_code == 201
    plan = {"symbol": "AAA", "side": "long", "stop": 1, "target": 2, "entry_time": 0}
    assert client.post("/api/alerts/plan", json=plan).json()["code"] == "alert_rule_unavailable"


def test_alert_my_plan_and_delete_expired(e2e_client: TestClient) -> None:
    plan = {"symbol": "AAPL", "side": "long", "stop": 1, "target": 2, "entry_time": 0}
    made = e2e_client.post("/api/alerts/plan", json=plan)
    assert made.status_code == 201, made.text
    body = made.json()
    assert len(body["alerts"]) == 3
    assert {a["date"] for a in body["alerts"]} == {body["day"]}  # today's or the next session
    stop = next(a for a in body["alerts"] if a["title"].startswith("AAPL stop"))
    level = {**PRICE, "symbol": "AAPL"}
    assert e2e_client.patch(f"/api/alerts/{stop['id']}", json=level).status_code == 422
    mine = e2e_client.post("/api/alerts", json=level).json()
    other = {**PRICE, "symbol": "SPY"}
    assert e2e_client.patch(f"/api/alerts/{mine['id']}", json=other).status_code == 422
    assert e2e_client.delete(f"/api/alerts/{mine['id']}").status_code == 204
    yesterday = datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=1)
    dated = {**PRICE, "symbol": "AAPL", "date": yesterday.isoformat()}
    gone = e2e_client.post("/api/alerts", json=dated).json()
    assert gone["expired"]
    assert e2e_client.delete("/api/alerts/expired").json() == {"deleted": 1}
    listed = e2e_client.get("/api/alerts").json()
    assert len(listed["alerts"]) == 3
    assert listed["polled"] == []
