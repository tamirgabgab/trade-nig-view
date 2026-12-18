"""NT2 (watchers) only adds: every existing alert kind (through ``GET /api/alerts`` and as the
stored document), a fired alert's Telegram line, the settings document and the indicator registry
read exactly as before.

Each ``fixtures/nt2_<name>_before.json`` was recorded on the code before NT2 (``NT2_RECORD=1``,
commit ``0108e529``), on a fixed clock and fixed ids.
"""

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
from app.data.alerts import DOCUMENT, AlertService
from app.models.settings import AppSettings, Dates
from app.notify.service import alert_line
from tests.api.nt4_settings import without_nt4
from tests.api.nt5_settings import without_nt5
from tests.api.nt6_settings import without_nt6
from tests.api.nt7_settings import without_nt7
from tests.api.xy8_settings import without_xy8
from tests.snapshots import without_xy5

FIXTURES = Path(__file__).parents[1] / "fixtures"
NOW = datetime(2026, 12, 9, 15, 0, tzinfo=UTC).timestamp()  # a Wednesday, 10:00 in New York

RULES: list[dict[str, Any]] = [
    {"title": "price", "rule": {"kind": "price", "level": 1}},
    {"title": "price up", "trigger": "rearm", "telegram": False,
     "rule": {"kind": "price", "level": 1e6, "direction": "crossing_up"}},
    {"title": "indicator", "trigger": "every", "rule": {
        "kind": "indicator", "interval": "1D",
        "indicators": [{"id": "rsi", "params": {"length": 14}}],
        "condition": {"left": {"indicator": 0, "output": "rsi"}, "op": "crosses_above",
                      "right": {"value": 70}},
    }},
    {"title": "time", "telegram": True, "rule": {"kind": "time", "at": "10:30"}},
    {"title": "late time", "trigger": "every", "rule": {"kind": "time", "at": "09:45"}},
    {"title": "bell", "rule": {"kind": "bell", "after_min": 5}},
    {"title": "move", "rule": {"kind": "move", "pct": 3}},
    {"title": "orb", "rule": {"kind": "orb", "minutes": 15}},
    {"title": "dated", "date": "2026-12-10", "rule": {"kind": "price", "level": 2}},
]  # fmt: skip

clock = [NOW]


def _before(name: str, got: Any) -> Any:
    """The recorded value (``NT2_RECORD=1`` writes it, once, on the code before NT2)."""
    path = FIXTURES / f"nt2_{name}_before.json"
    if os.environ.get("NT2_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


@pytest.fixture
def fixed(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> AlertService:
    """The app's alerts on a clock the test moves, with ids 0, 1, 2..."""
    service = cast(AlertService, cast(FastAPI, e2e_client.app).state.alerts)
    count = itertools.count()
    monkeypatch.setattr(alerts_module.uuid, "uuid4", lambda: uuid.UUID(int=next(count)))
    service._clock = lambda: clock[0]  # pyright: ignore[reportPrivateUsage]
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]  # the test checks itself
    return service


def test_every_existing_alert_kind_reads_and_is_stored_as_before(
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
    assert got["log"], "the time alert rang"
    assert got == _before("alerts", got)
    held = fixed._store.get(DOCUMENT)  # pyright: ignore[reportPrivateUsage]
    assert held is not None
    stored = held[1]
    assert stored == _before("document", stored)
    line = alert_line(got["log"][0] | {"decimals": 2}, Dates(), clock[0] + 120)
    assert line == _before("line", line)


def test_the_indicator_registry_reads_as_before(api: TestClient) -> None:
    # NT3's two Expression indicators (ADR 0166) came after; the others read as before.
    listing = without_xy5(api.get("/api/indicators").json())
    got = [s for s in listing if s["id"] not in ("expr", "expr_price")]
    assert got == _before("indicators", got)


def test_the_settings_document_reads_as_before(api: TestClient) -> None:
    saved = api.put(
        "/api/settings", json={"revision": 0, "settings": AppSettings().model_dump(mode="json")}
    )
    assert saved.status_code == 200, saved.text
    got = without_nt7(
        without_nt6(without_nt5(without_nt4(api.get("/api/settings").json()["settings"])))
    )
    without_xy8(got)  # XY8 (ADR 0180) adds the Chat task: the rest reads as before
    n = got["notifications"]
    # NT2's own fields, with their defaults; the rest reads as before.
    assert (n.pop("watcher_cap"), n.pop("watcher_rearm_bars"), n.pop("research_at")) == (
        1000,
        3,
        "06:00",
    )
    assert n["channels"].pop("watcher") == {
        "app": True,
        "sound": True,
        "browser": True,
        "telegram": True,
    }
    assert got == _before("settings", got)
