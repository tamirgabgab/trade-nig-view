"""XY4 (watchlist columns and the daily note) only adds: a screener run reads every field as
before (the columns share its code), and a saved watchlist reads as before but for its view.

Each ``fixtures/xy4_<name>_before.json`` was recorded on the code before XY4 (``XY4_RECORD=1``,
commit ``8a26ccf6``).
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import screens as screens_module
from tests.api.test_screens import SOURCE, body, gt, run, watchlist
from tests.snapshots import near

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: What XY4 adds to a watchlist (left out of the comparison).
ADDED = ("view",)


def _before(name: str, got: Any) -> Any:
    """The recorded value (``XY4_RECORD=1`` writes it, once, on the code before XY4)."""
    path = FIXTURES / f"xy4_{name}_before.json"
    if os.environ.get("XY4_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_a_screener_run_reads_as_before(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(screens_module, "now", lambda: datetime(2026, 11, 25, 12, tzinfo=UTC))
    watchlist(api)
    fields = [f["id"] for f in api.get("/api/screens/fields").json()["fields"]]
    rows = [gt("price", 0), *[gt(f, -1e12) for f in fields if f not in ("regime", "sector")]]
    regime = {"left": {"field": "regime"}, "op": "in", "right": {"values": [-1, 0, 1]}}
    got = run(api, body([{"op": "or", "rows": rows}, {"rows": [regime]}]))
    assert body([])["source"] == SOURCE
    for row in got["rows"]:
        del row["spark"]  # FL1 (ADR 0245) adds it: the rest reads as before
    assert got == near(_before("screen", got))


def test_a_watchlist_reads_as_before(api: TestClient) -> None:
    watchlist(api, ["AAPL", "MSFT"], name="XY4")
    saved = next(w for w in api.get("/api/watchlists").json()["watchlists"] if w["name"] == "XY4")
    got = {k: v for k, v in saved.items() if k not in (*ADDED, "updated_at")}
    assert got == _before("watchlist", got)
