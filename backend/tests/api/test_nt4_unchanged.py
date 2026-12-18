"""NT4 (the follow-up: shadow trades, check-ins and each watcher's record) only adds: every existing
alert kind and an NT2/NT3 watcher (through ``GET /api/alerts``, as the stored document and as a
firing's Telegram line), the indicator registry, the settings document and the decision journal
read exactly as before.

Each ``fixtures/nt4_<name>_before.json`` was recorded on the code before NT4 (``NT4_RECORD=1``,
commit ``b955736a``), on a fixed clock and fixed ids.
"""

from __future__ import annotations

import itertools
import json
import os
import uuid
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data import alerts as alerts_module
from app.data.alerts import DOCUMENT, AlertService
from app.data.bar_service import BarService
from app.models.bars import Interval
from app.models.settings import AppSettings, Dates
from app.notify.service import alert_line
from tests.api.nt4_settings import without_nt4
from tests.api.nt5_settings import without_nt5
from tests.api.nt6_settings import without_nt6
from tests.api.nt7_settings import without_nt7
from tests.api.test_journal import MORNING, NOW, at, record, tag_id
from tests.api.test_nt2_unchanged import RULES
from tests.api.test_watchers import (
    ABOVE,
    Revealed,
    _after_close,  # pyright: ignore[reportPrivateUsage]
)
from tests.api.xy8_settings import without_xy8
from tests.snapshots import near, without_xy5

FIXTURES = Path(__file__).parents[1] / "fixtures"

EXPRESSION: dict[str, Any] = {
    "indicators": [],
    "groups": [{"op": "and", "rows": [{"left": {"expr": "close > sma(20)"}}]}],
}


def _before(name: str, got: Any) -> Any:
    """The recorded value (``NT4_RECORD=1`` writes it, once, on the code before NT4)."""
    path = FIXTURES / f"nt4_{name}_before.json"
    if os.environ.get("NT4_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_alerts_and_watchers_read_and_are_stored_as_before(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = cast(AlertService, cast(FastAPI, e2e_client.app).state.alerts)
    count = itertools.count()
    monkeypatch.setattr(alerts_module.uuid, "uuid4", lambda: uuid.UUID(int=next(count)))
    clock = [0.0]
    real = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    service._bars = cast(BarService, Revealed(real, clock))  # pyright: ignore[reportPrivateUsage]
    service._clock = lambda: clock[0]  # pyright: ignore[reportPrivateUsage]
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    service._started = 0.0  # pyright: ignore[reportPrivateUsage]
    daily = real.get_bars("AAPL", Interval.D1, limit=10**9)
    start = len(daily.frame) - 120
    clock[0] = _after_close(daily, start)
    for body in RULES:
        made = e2e_client.post("/api/alerts", json={"symbol": "AAPL", **body})
        assert made.status_code == 201, made.text
    for title, filters in (("Above SMA 20", ABOVE), ("Above SMA 20, an expression", EXPRESSION)):
        watcher = {
            "symbol": "AAPL",
            "title": title,
            "trigger": "every",
            "rule": {"kind": "watcher", "filters": filters, "cooldown": 2},
        }
        made = e2e_client.post("/api/alerts", json=watcher)
        assert made.status_code == 201, made.text
    service._check()  # pyright: ignore[reportPrivateUsage]  # takes the state
    for i in range(start + 1, len(daily.frame)):
        clock[0] = _after_close(daily, i)
        service._check()  # pyright: ignore[reportPrivateUsage]
        if sum(f.kind == "watcher" for f in service.snapshot().log) >= 2:
            break
    got = e2e_client.get("/api/alerts").json()
    fired = [f for f in got["log"] if f["kind"] == "watcher"]
    assert fired, "the watchers fired"
    assert got == _before("alerts", got)
    held = service._store.get(DOCUMENT)  # pyright: ignore[reportPrivateUsage]
    assert held is not None
    assert held[1] == _before("document", held[1])
    lines = [alert_line(f | {"decimals": 2}, Dates(), clock[0] + 120) for f in fired]
    assert lines == _before("lines", lines)


def test_the_indicator_registry_reads_as_before(api: TestClient) -> None:
    got = without_xy5(api.get("/api/indicators").json())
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
    assert got == _before("settings", got)


def test_the_journal_reads_as_before(api: TestClient) -> None:
    service = cast(BarService, cast(FastAPI, api.app).state.bar_service)
    service.history(service.resolve("AAPL"), Interval.MIN1)  # as test_journal.py's fixture
    at(api, MORNING)
    record(api, note="first", tags=[tag_id(api, name) for name in ("Breakout", "FOMO")])
    record(api, entered=False, confidence=40)
    at(api, NOW)
    got = api.get("/api/journal").json()
    for entry in got["entries"]:  # a random id
        del entry["id"]
    for day in got["lessons"]["days"]:  # the same ids
        del day["ids"]
    assert got == near(_before("journal", got))
