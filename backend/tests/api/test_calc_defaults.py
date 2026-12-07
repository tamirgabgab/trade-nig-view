"""DEF6 (ADR 0131): with every calculation default, the numbers are the ones computed before DEF6.

Each digest is the SHA-256 of a response's numbers, taken on the code before DEF6 (commit
``eea167b3``) on the offline e2e universe: a request without the new fields must read exactly as
it did, to the last bit, and its result names the values it used.
"""

from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace
from typing import Any

import numpy as np
from fastapi.testclient import TestClient

from app.backtest.holdout import split
from app.backtest.leaderboard import holdout_start
from tests.api.test_research import CROSS
from tests.api.test_strategies import SMA_CROSS

#: The fields DEF6 adds to a response (left out of the digest: they did not exist before).
NEW = {"calc", "draws", "seed", "holdout_pct", "min_trades", "levels"}


def digest(value: Any) -> str:
    def strip(v: Any) -> Any:
        if isinstance(v, dict):
            return {k: strip(x) for k, x in v.items() if k not in NEW}  # pyright: ignore[reportUnknownVariableType]
        if isinstance(v, list):
            return [strip(x) for x in v]  # pyright: ignore[reportUnknownVariableType]
        return v

    text = json.dumps(strip(value), sort_keys=True, default=repr)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _ok(r: Any) -> Any:
    assert r.status_code == 200, r.text
    return r.json()


def test_a_backtest_reads_as_before(api: TestClient) -> None:
    body = _ok(api.post("/api/backtest", json={"symbol": "AAPL", "strategy": SMA_CROSS}))
    assert digest(body) == BEFORE["backtest"]


def test_a_research_reads_as_before(api: TestClient) -> None:
    body = _ok(api.post("/api/research/run", json={"symbol": "AAPL", "strategy": CROSS}))
    assert digest(body) == BEFORE["research"]


def test_the_luck_check_reads_as_before(api: TestClient) -> None:
    body = _ok(api.post("/api/evaluate/luck", json={"symbol": "AAPL", "strategy": SMA_CROSS}))
    assert digest(body) == BEFORE["luck"]


def test_the_risk_card_reads_as_before(e2e_client: TestClient) -> None:
    body = _ok(e2e_client.get("/api/risk", params={"symbol": "AAPL"}))
    assert digest(body) == BEFORE["risk"]


def test_the_two_holdouts_split_as_before() -> None:
    days = np.arange(1_000) // 3
    assert split(days, 10) == BEFORE["ideas_split"]
    spans = [SimpleNamespace(frame=SimpleNamespace(time=np.array(t))) for t in SPANS]
    assert holdout_start(spans) == BEFORE["leaderboard_holdout"]  # pyright: ignore[reportArgumentType]


#: Two symbols' first and last bars (epoch seconds).
SPANS = ((1_000_000_000, 1_500_000_000), (1_100_000_000, 1_700_000_123))


BEFORE: dict[str, Any] = {
    "backtest": "db92c6f0364d5972",
    "research": "acfe74854ab3d851",
    "luck": "b3751faed6df1c21",
    "risk": "bc8695abe2eb95fe",
    "ideas_split": 705,
    "leaderboard_holdout": 1489968000,
}
