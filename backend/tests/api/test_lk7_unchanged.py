"""LK7 (gates, ``until`` and "held for") only adds: watchers with AND, OR and XOR groups, fields,
crosses and expressions, on both triggers, over 70 checks, are stored, fire, say and stand on the
board exactly as before.

``fixtures/lk7_watchers_before.json`` was recorded on the code before LK7 (``LK7_RECORD=1``, commit
``dc4b9646``), on a fixed clock and fixed ids.
"""

from __future__ import annotations

import json
import os
from typing import Any

from fastapi.testclient import TestClient

from app.data.alerts import DOCUMENT, AlertService
from tests.api.test_board_api import _rows  # pyright: ignore[reportPrivateUsage]
from tests.api.test_watchers import (
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
    clock,
    service,
)
from tests.conftest import FIXTURES_DIR
from tests.snapshots import near, rows_before_lk8

__all__ = ["clock", "service"]  # the watchers' fixtures

FILTERS: dict[str, Any] = {
    "indicators": [{"id": "sma", "params": {"length": 20}}, {"id": "rsi"}],
    "groups": [
        {"op": "or", "rows": [
            {"left": {"indicator": 1, "output": "rsi"}, "op": "lt", "right": {"value": 45}},
            {"left": {"field": "price"}, "op": "crosses_above",
             "right": {"indicator": 0, "output": "ma"}},
            {"left": {"expr": "within(rsi(14) < 40, 5) and close > open"}},
        ]},
        {"op": "xor", "rows": [
            {"left": {"field": "change_pct"}, "op": "gt", "right": {"value": 0}},
            {"left": {"expr": "close / sma(50)"}, "op": "gt", "right": {"value": 1}},
            {"left": {"field": "regime"}, "op": "in", "right": {"values": [0, 1]}},
        ]},
        {"rows": [{"left": {"field": "volume_ratio"}, "op": "gt", "right": {"value": 0.4}}]},
    ],
}  # fmt: skip


def test_watchers_fire_and_are_stored_as_before(
    e2e_client: TestClient, service: AlertService, clock: list[float]
) -> None:
    daily = _daily(e2e_client)
    start = len(daily.frame) - 70
    clock[0] = _after_close(daily, start)
    _watch(e2e_client, "rearm", filters=FILTERS, rearm_bars=2)
    _watch(e2e_client, "every", filters=FILTERS, cooldown=3)
    fired: list[Any] = []
    board: list[Any] = []
    for i in range(start, len(daily.frame)):
        clock[0] = _after_close(daily, i)
        fired += [f.model_dump(mode="json") for f in _check(service)]
        if i % 10 == 0:
            board.append(_rows(e2e_client))
    held = service._store.get(DOCUMENT)  # pyright: ignore[reportPrivateUsage]
    assert held is not None
    assert len({f["alert_id"] for f in fired}) == 2, "both watchers fired"
    got: dict[str, Any] = {
        "alerts": e2e_client.get("/api/alerts").json(),
        "document": held[1],
        "fired": fired,
        "board": board,
    }
    path = FIXTURES_DIR / "lk7_watchers_before.json"
    if os.environ.get("LK7_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    before: dict[str, Any] = json.loads(path.read_text())
    # LK8 (ADR 0218) measures the board in sigma: the rows' own values read as before
    for x in (got, before):
        x["board"] = [rows_before_lk8(rows) for rows in x["board"]]
    assert got == near(before)
