"""The whole demo day (OP3, ADR 0210) on the app itself with the E2E test data, before and after a
ledger of one of everything is written: a check of the ledger is not first run on yours."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.rich_ledger import DAY, rich_client, write_ledger
from tests.skills.conftest import Ran
from tests.unit.test_demo_day import demo_day

__all__ = ["rich_client"]

#: The Planner skill's plan, a benchmark, the market, Ctrl+K's calculator, an apartment against SPY
#: and the Planner's solved values: no data of yours.
ANYWHERE = {
    "910",
    "1449",
    "1724",
    "1740",
    "1825",
    "2069",
    "2080",
    "2122",
    "2143",
    "2238",
    "2247",
    "2248",
    "2387",
    "2399",
    "2409",
}
#: The checks of the ledger that the sample has rows for.
LEDGER = {
    *("1528", "1733", "1750", "1773", "1812", "1839", "1854", "1868", "1883", "1884"),
    *("2028", "2037", "2153", "2172", "2188", "2197", "2457", "2466"),
}


def test_the_demo_day_on_the_app(
    rich_client: TestClient, skill: Callable[..., Ran], monkeypatch: pytest.MonkeyPatch
) -> None:
    def planner(command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        assert command[1] == str(demo_day.PLANNER)
        ran = skill(rich_client, "chartlab-planner", *command[2:])
        return subprocess.CompletedProcess(command, ran.code, stdout=ran.out)

    def send(method: str, url: str, body: Any) -> tuple[int, Any]:
        got = rich_client.request(method, "/api" + url, json=body)
        return got.status_code, got.json() if got.content else None

    noon = datetime(DAY.year, DAY.month, DAY.day, 12, tzinfo=UTC).timestamp()
    clock = SimpleNamespace(time=lambda: noon, monotonic=time.monotonic, sleep=time.sleep)
    monkeypatch.setattr(demo_day, "subprocess", SimpleNamespace(run=planner))
    monkeypatch.setattr(demo_day, "time", clock)

    def passed() -> set[str]:
        lines: list[str] = demo_day.run(demo_day.CHECKS, demo_day.Api(send))
        assert not [line for line in lines if line.startswith("FAIL")]
        return {line.split()[1] for line in lines if line.startswith("PASS")}

    assert not ANYWHERE - passed()
    write_ledger(rich_client)
    assert not (ANYWHERE | LEDGER) - passed()
