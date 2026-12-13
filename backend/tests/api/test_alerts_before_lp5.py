"""Every alert kind that existed before LP5 (ADR 0154) reads the same through ``GET /api/alerts``
after it: the snapshot was written on the commit before LP5, on a fixed clock and fixed ids."""

from __future__ import annotations

import itertools
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data import alerts as alerts_module
from app.data.alerts import AlertService

BEFORE = Path(__file__).parents[1] / "fixtures" / "lp5_alerts_before.json"
NOW = datetime(2026, 12, 9, 15, 0, tzinfo=UTC).timestamp()  # a Wednesday, 10:00 in New York

RULES: list[dict[str, Any]] = [
    {"title": "price", "rule": {"kind": "price", "level": 1}},
    {"title": "price up", "trigger": "rearm", "rule": {"kind": "price", "level": 1e6,
                                                       "direction": "crossing_up"}},
    {"title": "indicator", "trigger": "every", "rule": {
        "kind": "indicator", "interval": "1D",
        "indicators": [{"id": "rsi", "params": {"length": 14}}],
        "condition": {"left": {"indicator": 0, "output": "rsi"}, "op": "crosses_above",
                      "right": {"value": 70}},
    }},
    {"title": "time", "rule": {"kind": "time", "at": "10:30"}},
    {"title": "late time", "trigger": "every", "rule": {"kind": "time", "at": "09:45"}},
    {"title": "bell", "rule": {"kind": "bell", "after_min": 5}},
    {"title": "move", "rule": {"kind": "move", "pct": 3}},
    {"title": "orb", "rule": {"kind": "orb", "minutes": 15}},
    {"title": "dated", "date": "2026-12-10", "rule": {"kind": "price", "level": 2}},
]  # fmt: skip


@pytest.fixture
def fixed(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> AlertService:
    """The app's alerts on a clock the test moves, with ids 0, 1, 2..."""
    service = cast(AlertService, cast(FastAPI, e2e_client.app).state.alerts)
    count = itertools.count()
    monkeypatch.setattr(alerts_module.uuid, "uuid4", lambda: uuid.UUID(int=next(count)))
    service._clock = lambda: clock[0]  # pyright: ignore[reportPrivateUsage]
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]  # the test checks itself
    return service


clock = [NOW]


def test_every_existing_alert_kind_reads_as_before_lp5(
    e2e_client: TestClient, fixed: AlertService
) -> None:
    clock[0] = NOW
    for body in RULES:
        made = e2e_client.post("/api/alerts", json={"symbol": "AAPL", **body})
        assert made.status_code == 201, made.text
    plan = {"symbol": "AAPL", "side": "long", "stop": 1, "target": 2e6, "entry_time": NOW}
    assert e2e_client.post("/api/alerts/plan", json=plan).status_code == 201
    clock[0] = NOW + 45 * 60  # 10:45: the time alert rings
    fixed._check()  # pyright: ignore[reportPrivateUsage]
    got = e2e_client.get("/api/alerts").json()
    if os.environ.get("LP5_WRITE_BEFORE"):  # once, on the commit before LP5
        BEFORE.write_text(json.dumps(got, indent=1, sort_keys=True) + "\n")
    # NT1 (ADR 0161) added three fields with defaults; the rest reads as before.
    assert [a.pop("telegram") for a in got["alerts"]] == [None] * (len(RULES) + 3)
    assert sum(a.pop("plan") for a in got["alerts"]) == 3
    assert [f.pop("kind") for f in got["log"]] == ["time"]
    assert got == json.loads(BEFORE.read_text())
    assert len(got["alerts"]) == len(RULES) + 3
    assert got["log"], "the time alert rang"
