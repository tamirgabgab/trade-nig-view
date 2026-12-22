"""NT7 (the research agent) only adds: every alert kind and an NT2/NT3 watcher (through
``GET /api/alerts`` and as the stored document), a watcher's follow-ups (its shadow trades and its
record), NT6's board, NT5's event study, the indicator registry and the settings document read
exactly as before.

Each ``fixtures/nt7_<name>_before.json`` was recorded on the code before NT7 (``NT7_RECORD=1``,
commit ``360d189d``), on a fixed clock and fixed ids.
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
from app.data.follow_ups import FollowUpService
from app.models.bars import Interval
from app.models.settings import AppSettings
from tests.api.nt6_settings import without_nt6
from tests.api.nt7_settings import without_nt7
from tests.api.test_event_research import RSI_LOW, _run  # pyright: ignore[reportPrivateUsage]
from tests.api.test_follow_ups import RevealedDaily
from tests.api.test_nt2_unchanged import RULES
from tests.api.test_nt4_unchanged import EXPRESSION
from tests.api.test_watchers import (
    ABOVE,
    _after_close,  # pyright: ignore[reportPrivateUsage]
)
from tests.api.xy8_settings import without_xy8
from tests.snapshots import near, rows_before_lk8, without_xy5

FIXTURES = Path(__file__).parents[1] / "fixtures"


def _before(name: str, got: Any) -> Any:
    """The recorded value (``NT7_RECORD=1`` writes it, once, on the code before NT7)."""
    path = FIXTURES / f"nt7_{name}_before.json"
    if os.environ.get("NT7_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_alerts_watchers_follow_ups_and_the_board_read_as_before(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = cast(FastAPI, e2e_client.app)
    service = cast(AlertService, app.state.alerts)
    follow = cast(FollowUpService, app.state.follow_ups)
    count = itertools.count()
    monkeypatch.setattr(alerts_module.uuid, "uuid4", lambda: uuid.UUID(int=next(count)))
    trade_ids = itertools.count()
    monkeypatch.setattr(
        "app.data.follow_ups.uuid.uuid4", lambda: uuid.UUID(int=10**6 + next(trade_ids))
    )
    clock = [0.0]
    real = cast(BarService, app.state.bar_service)
    revealed = cast(BarService, RevealedDaily(real, clock))
    service._bars = revealed  # pyright: ignore[reportPrivateUsage]
    service._clock = lambda: clock[0]  # pyright: ignore[reportPrivateUsage]
    service._start = lambda: None  # pyright: ignore[reportPrivateUsage]
    service._started = 0.0  # pyright: ignore[reportPrivateUsage]
    follow._bars = revealed  # pyright: ignore[reportPrivateUsage]
    follow._clock = lambda: clock[0]  # pyright: ignore[reportPrivateUsage]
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
            "follow_up": {"horizon": 3},
        }
        made = e2e_client.post("/api/alerts", json=watcher)
        assert made.status_code == 201, made.text
    service._check()  # pyright: ignore[reportPrivateUsage]  # takes the state
    for i in range(start + 1, len(daily.frame) - 10):
        clock[0] = _after_close(daily, i)
        service._check()  # pyright: ignore[reportPrivateUsage]
    got = e2e_client.get("/api/alerts").json()
    assert [f for f in got["log"] if f["kind"] == "watcher"], "the watchers fired"
    assert got == _before("alerts", got)
    held = service._store.get(DOCUMENT)  # pyright: ignore[reportPrivateUsage]
    assert held is not None
    assert held[1] == _before("document", held[1])
    ups = e2e_client.get("/api/follow-ups").json()
    assert any(t["state"] == "closed" for t in ups["trades"]), "a trade closed"
    assert ups == near(_before("follow_ups", ups))
    rows = e2e_client.get("/api/board").json()["rows"]  # its boot id is new each start
    assert rows, "the board has the watchers' rows"
    # LK8 (ADR 0219) measures them in sigma: the rows' own values read as before
    assert rows_before_lk8(rows) == near(rows_before_lk8(_before("board", rows)))


def test_an_event_study_reads_as_before(e2e_client: TestClient) -> None:
    got = _run(
        e2e_client,
        title="Oversold",
        set={"kind": "symbols", "symbols": ["AAPL", "MSFT"]},
        filters=RSI_LOW,
        horizons=[1, 5],
        regime=False,
    )
    assert got["variants"][0]["horizons"][0]["n"] > 0
    assert got.pop("computed_at")  # the wall clock
    assert got == near(_before("event_study", got))


def test_the_indicator_registry_reads_as_before(api: TestClient) -> None:
    got = without_xy5(api.get("/api/indicators").json())
    assert got == _before("indicators", got)


def test_the_settings_document_reads_as_before(api: TestClient) -> None:
    saved = api.put(
        "/api/settings", json={"revision": 0, "settings": AppSettings().model_dump(mode="json")}
    )
    assert saved.status_code == 200, saved.text
    got = without_nt7(without_nt6(api.get("/api/settings").json()["settings"]))
    without_xy8(got)  # XY8 (ADR 0180) adds the Chat task: the rest reads as before
    assert got == _before("settings", got)
