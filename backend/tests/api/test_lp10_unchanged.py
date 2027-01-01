"""LP10 (CSV export) only adds: the backtest, the decision journal and a paper account read
exactly as before (the CSV files are made in the browser from these responses). The alerts'
``GET /api/alerts`` is held by ``test_alerts_before_lp5.py``.

Each ``fixtures/lp10_<name>_before.json`` was recorded on the code before LP10 (``LP10_RECORD=1``,
commit ``cc985168``).
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any, cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent.accounts import FINAL_S
from app.data.bar_service import BarService
from app.models.bars import Interval
from tests.api.test_accounts import (
    Clock,
    _at,  # pyright: ignore[reportPrivateUsage]
    _closes,  # pyright: ignore[reportPrivateUsage]
    _open,  # pyright: ignore[reportPrivateUsage]
    _service,  # pyright: ignore[reportPrivateUsage]
    clock,  # noqa: F401  # pyright: ignore[reportUnusedImport]  # a fixture
    model,  # noqa: F401  # pyright: ignore[reportUnusedImport]  # a fixture
)
from tests.api.test_journal import MORNING, NOW, at, record, tag_id
from tests.api.test_strategies import SMA_CROSS
from tests.snapshots import near

FIXTURES = Path(__file__).parents[1] / "fixtures"


def _before(name: str, got: Any) -> Any:
    """The recorded response (``LP10_RECORD=1`` writes it, once, on the code before LP10)."""
    path = FIXTURES / f"lp10_{name}_before.json"
    if os.environ.get("LP10_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_the_backtest_reads_as_before(api: TestClient) -> None:
    response = api.post("/api/backtest", json={"symbol": "AAPL", "strategy": SMA_CROSS})
    assert response.status_code == 200, response.text
    got = {k: v for k, v in response.json().items() if k not in ("drawdowns", "rolling")}  # XY1
    assert got["calc"].pop("cash_interest") is False  # BT1: not paid unless it is asked for
    assert got == near(_before("backtest", got))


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


def _stable(view: dict[str, Any]) -> dict[str, Any]:
    """The account's view without what a run cannot repeat: its id and the wall clock."""
    journal = [{k: v for k, v in row.items() if k != "wall"} for row in view["journal"]]
    return {k: v for k, v in view.items() if k not in ("id", "journal")} | {"journal": journal}


def test_a_paper_account_reads_as_before(
    api: TestClient,
    clock: Clock,  # noqa: F811
    model: str,  # noqa: F811
) -> None:
    # BT1's interest on idle cash is Settings', on at first: off here, as it was.
    off = {"calculations": {"risk_free_pct": 0, "cash_interest": False}}
    assert api.put("/api/settings", json={"revision": 0, "settings": off}).status_code == 200
    account = _open(api, stop_below_band=False)["id"]  # BT4's rule is on at first: off, as it was
    service = _service(api, clock)
    for close in _closes(date(2026, 11, 2), date(2026, 11, 20)):
        clock.now = _at(close + FINAL_S)
        service.step()
    got = _stable(api.get(f"/api/accounts/{account}").json())
    for new in ("trend", "stop_rule", "retired_why", "now"):  # BT4's: none here
        assert got.pop(new) is None
    assert got.pop("paused_by_rule") is False
    assert got.pop("changes") == []  # AG11's, and the versions its first run was computed with
    first = next(row for row in got["journal"] if row["kind"] == "run")
    assert first["detail"].pop("versions").keys() == {"engine", "sma"}
    assert got == near(_before("account", got))
