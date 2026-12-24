"""XY1 (the backtest report) only adds: the backtest reads as before but for its two new fields,
and Agents' rolling Sharpe, whose function XY1 moved and widened, gives the same numbers.

Each ``fixtures/xy1_<name>_before.json`` was recorded on the code before XY1 (``XY1_RECORD=1``,
commit ``1d573085``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
from fastapi.testclient import TestClient

from app.agent.evaluate import rolling
from tests.api.test_strategies import SMA_CROSS
from tests.snapshots import near

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: What XY1 adds to the backtest's response (left out of the comparison).
ADDED = ("drawdowns", "rolling")


def _before(name: str, got: Any) -> Any:
    """The recorded value (``XY1_RECORD=1`` writes it, once, on the code before XY1)."""
    path = FIXTURES / f"xy1_{name}_before.json"
    if os.environ.get("XY1_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_the_backtest_reads_as_before(api: TestClient) -> None:
    for interval, profile in (("1D", "position"), ("1h", "swing"), ("1W", "long_term")):
        strategy = SMA_CROSS | {"profile": profile}
        body = {"symbol": "AAPL", "interval": interval, "strategy": strategy}
        response = api.post("/api/backtest", json=body)
        assert response.status_code == 200, response.text
        got = {k: v for k, v in response.json().items() if k not in ADDED}
        assert got["calc"].pop("cash_interest") is False  # BT1: not paid unless it is asked for
        assert got == near(_before(f"backtest_{interval}", got))


def test_agents_rolling_sharpe_is_as_before() -> None:
    r = np.random.default_rng(7).normal(0.0005, 0.01, 300)
    r[100:170] = 0.0  # a flat stretch: Agents writes 0 where the window has no spread
    got = rolling(r).tolist()
    assert got == near(_before("agents_rolling", got))
