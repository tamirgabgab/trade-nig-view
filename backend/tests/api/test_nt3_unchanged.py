"""NT3 (expressions, strategy watchers) only adds: every existing alert kind and an NT2 watcher
(through ``GET /api/alerts``, as the stored document and as a firing's Telegram line), the indicator
registry (less NT3's own Expression indicators), the settings document and a saved screen (its
document, its stored result and its hash) read exactly as before.

Each ``fixtures/nt3_<name>_before.json`` was recorded on the code before NT3 (``NT3_RECORD=1``,
commit ``4bfd6d0b``), on a fixed clock and fixed ids.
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

from app.api import screens as screens_module
from app.data import alerts as alerts_module
from app.data.alerts import DOCUMENT, AlertService
from app.data.bar_service import BarService
from app.models.bars import Interval
from app.models.screens import ScreenBody
from app.models.settings import AppSettings, Dates
from app.notify.service import alert_line
from tests.api.nt4_settings import without_nt4
from tests.api.nt5_settings import without_nt5
from tests.api.nt6_settings import without_nt6
from tests.api.nt7_settings import without_nt7
from tests.api.test_nt2_unchanged import RULES
from tests.api.test_screens import run, watchlist
from tests.api.test_watchers import (
    ABOVE,
    Revealed,
    _after_close,  # pyright: ignore[reportPrivateUsage]
)
from tests.api.xy8_settings import without_xy8
from tests.snapshots import near, without_xy5

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: NT3's own indicators, not in the registry before it.
NT3_INDICATORS = {"expr", "expr_price"}


def _before(name: str, got: Any) -> Any:
    """The recorded value (``NT3_RECORD=1`` writes it, once, on the code before NT3)."""
    path = FIXTURES / f"nt3_{name}_before.json"
    if os.environ.get("NT3_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_alerts_and_a_watcher_read_and_are_stored_as_before(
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
    watcher = {
        "symbol": "AAPL",
        "title": "Above SMA 20",
        "trigger": "every",
        "rule": {"kind": "watcher", "filters": ABOVE, "cooldown": 2},
    }
    assert e2e_client.post("/api/alerts", json=watcher).status_code == 201
    service._check()  # pyright: ignore[reportPrivateUsage]  # takes the state
    for i in range(start + 1, len(daily.frame)):
        clock[0] = _after_close(daily, i)
        service._check()  # pyright: ignore[reportPrivateUsage]
        if any(f.kind == "watcher" for f in service.snapshot().log):
            break
    got = e2e_client.get("/api/alerts").json()
    fired = [f for f in got["log"] if f["kind"] == "watcher"]
    assert fired, "the watcher fired"
    assert got == _before("alerts", got)
    held = service._store.get(DOCUMENT)  # pyright: ignore[reportPrivateUsage]
    assert held is not None
    assert held[1] == _before("document", held[1])
    line = alert_line(fired[0] | {"decimals": 2}, Dates(), clock[0] + 120)
    assert line == _before("line", line)


def test_the_indicator_registry_reads_as_before(api: TestClient) -> None:
    got = [
        i for i in without_xy5(api.get("/api/indicators").json()) if i["id"] not in NT3_INDICATORS
    ]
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


SCREEN: dict[str, Any] = {
    "filters": {
        "indicators": [{"id": "sma", "params": {"length": 20}}, {"id": "rsi"}],
        "groups": [
            {"op": "and", "rows": [
                {"left": {"field": "price"}, "op": "gt",
                 "right": {"indicator": 0, "output": "ma"}},
                {"left": {"indicator": 1, "output": "rsi", "ago": 2}, "op": "lt",
                 "right": {"value": 80}},
            ]},
            {"op": "or", "rows": [
                {"left": {"field": "volume_ratio"}, "op": "gt", "right": {"value": 0.5}},
                {"left": {"field": "regime"}, "op": "in", "right": {"values": [0, 1]}},
            ]},
        ],
    },
    "source": {"watchlist": "LP9"},
}  # fmt: skip


def test_a_saved_screen_and_its_result_read_as_before(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(screens_module, "now", lambda: datetime(2026, 12, 9, 22, 0, tzinfo=UTC))
    watchlist(api)
    saved = api.put("/api/screens/NT3", json={"revision": 0, **SCREEN})
    assert saved.status_code == 200, saved.text
    result = run(api, {**SCREEN, "name": "NT3"})
    listed = api.get("/api/screens").json()
    for s in listed["screens"]:
        s.pop("updated_at", None)
    for r in (result, *(s["result"] for s in listed["screens"])):
        for row in r["rows"]:
            del row["spark"]  # FL1 (ADR 0245) adds it: the rest reads as before
    got = {
        "result": result,
        "listed": listed,
        "hash": screens_module.body_hash(ScreenBody.model_validate(SCREEN)),
    }
    assert got == near(_before("screen", got))  # an RSI, a change: computed
