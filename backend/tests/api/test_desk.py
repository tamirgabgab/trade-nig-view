"""The day-trade desk (DT14, ADR 0135) has no endpoint of its own: it walks one trade through the
endpoints its steps' tabs already read. On the synthetic e2e universe, offline, on a fixed clock:
the walk from the scan's row to the journal, and that the desk's reads change no answer."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import agents as agents_api
from app.data.bar_service import BarService
from app.models.bars import Interval

#: 11:12:30 in New York on the e2e data's last day: AAPL's 11:05 5m bar closed 2.5 minutes ago.
NOW = datetime(2026, 11, 20, 16, 12, 30, tzinfo=UTC)
SCAN = {"symbols": ["AAPL"], "scan": {"side": "both", "min_dollar_volume": None}}


@pytest.fixture
def api(e2e_client: TestClient) -> TestClient:
    app = cast(FastAPI, e2e_client.app)
    app.dependency_overrides[agents_api.clock] = lambda: NOW
    service = cast(BarService, app.state.bar_service)
    service.history(service.resolve("AAPL"), Interval.MIN1)  # the cache a fresh price reads
    return e2e_client


def ok(response: Any) -> Any:
    assert response.status_code == 200, response.text
    return response.json()


def exits(api: TestClient, row: dict[str, Any], **params: Any) -> Any:
    sign = 1 if row["side"] == "long" else -1
    query = {
        "symbol": "AAPL",
        "interval": "5m",
        "time": row["last_time"],
        "entry": row["last"],
        "target": row["last"] * (1 + sign * 0.01),
        "stop": row["last"] * (1 - sign * 0.01),
        **params,
    }
    return ok(api.get("/api/trade-plan/exits", params=query))


def drawn(api: TestClient) -> tuple[dict[str, Any], dict[str, Any]]:
    """Draw the plan, as the desk's button does: the scan row whose close is on its side of the
    opening range's mid, then the exit rules' stop and target for it."""
    rows = ok(api.post("/api/scan/orb", json=SCAN))["rows"]
    for row in rows:
        plan = exits(api, row, rule="range_mid", target_r=2)
        if not plan["refusals"]:
            return row, plan
    raise AssertionError(f"no row the exit rules accept: {rows}")


def test_draw_the_plan_is_the_scan_rows_close_and_the_exit_rules_answer(api: TestClient) -> None:
    row, plan = drawn(api)
    entry, sign = row["last"], 1 if row["side"] == "long" else -1
    assert sign * (entry - plan["stop"]) > 0  # the stop on the losing side
    assert plan["range_low"] <= plan["stop"] <= plan["range_high"]  # the opening range's mid
    risk = abs(entry - plan["stop"])
    assert plan["target"] == pytest.approx(entry + sign * 2 * risk, abs=0.006)  # 2 R, on the tick
    # The drawing as it stands (the exits step's own question) is not refused either.
    stands = ok(
        api.get(
            "/api/trade-plan/exits",
            params={
                "symbol": "AAPL",
                "interval": "5m",
                "time": row["last_time"],
                "entry": entry,
                "target": plan["target"],
                "stop": plan["stop"],
                "rule": "manual",
            },
        )
    )
    assert stands["refusals"] == []
    assert (stands["stop"], stands["target"]) == (plan["stop"], plan["target"])


def test_the_desks_reads_change_no_answer(api: TestClient) -> None:
    row, plan = drawn(api)
    size = {
        "symbol": "AAPL",
        "entry": row["last"],
        "stop": plan["stop"],
        "target": plan["target"],
        "immediate": True,
    }
    span = {
        "symbol": "AAPL",
        "interval": "5m",
        "entry_time": row["last_time"],
        "bars": 12,
        "flat_by": None,
    }

    def answers() -> dict[str, Any]:
        """What the tabs show without the desk."""
        return {
            "scan": ok(api.post("/api/scan/orb", json=SCAN)),
            "exits": exits(api, row, rule="range_mid", target_r=2),
            "size": ok(api.post("/api/trade-plan/size", json=size)),
            "earnings": ok(api.post("/api/earnings/check", json=span)),
            "alerts": ok(api.get("/api/alerts")),
            "journal": ok(api.get("/api/journal")),
            "entries": ok(api.get("/api/day-entries")),
        }

    before = answers()
    # The desk open on the drawing: every step's read, the odds' probability with the size.
    for _ in range(2):
        ok(api.post("/api/scan/orb", json=SCAN))
        exits(api, row, rule="manual")
        ok(api.post("/api/trade-plan/size", json={**size, "odds_p": 0.2}))
        ok(api.post("/api/earnings/check", json=span))
        ok(api.get("/api/alerts"))
        ok(api.get("/api/journal"))
    assert answers() == before


def test_a_decision_from_the_desk_is_the_tabs_record(api: TestClient) -> None:
    """The desk records through the same ``POST /journal`` with the same body: two decisions on
    the same inputs differ only in when they were recorded."""
    row, plan = drawn(api)
    body = {
        "size": {
            "symbol": "AAPL",
            "entry": row["last"],
            "stop": plan["stop"],
            "target": plan["target"],
            "immediate": True,
            "odds_p": 0.2,
        },
        "interval": "5m",
        "h": 12,
        "entered": False,
        "confidence": 40,
    }
    tab = ok(api.post("/api/journal", json=body))
    desk = ok(api.post("/api/journal", json=body))
    assert tab == desk
    entries = ok(api.get("/api/journal"))["entries"]
    assert len(entries) == 2
    assert entries[0]["decision"] == entries[1]["decision"]
    assert entries[0]["id"] != entries[1]["id"]
