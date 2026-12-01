"""The order flow through the API (E10): the registry entry, the indicator on the bars of a
symbol whose order flow is stored (NaN elsewhere), a Day rule that reads it, and the backfill
table's fields. Offline: the cache is filled by the test, as the queue would."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.data.cache.flow_cache import FlowCache
from app.data.flow_service import CHUNK_S
from app.data.order_flow import Carry, FlowSums
from app.main import create_app
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings

# The e2e AAPL has 5m bars of 20 sessions to 2026-11-20 (EST: 14:30 to 21:00 UTC).
DAY = 1_795_132_800  # 2026-11-20 00:00 UTC
OPEN = DAY + 14 * 3600 + 30 * 60
CHUNKS = 78


def store(path: Path, symbol: str, first: int, chunks: int) -> None:
    """Chunks ``first..first + chunks - 1`` of the session: each minute k of the session bought
    200 + k shares, sold 100 and left 50 unclassified."""
    cache = FlowCache(path)
    for c in range(first, first + chunks):
        minute = OPEN + CHUNK_S * c + 60 * np.arange(5, dtype=np.int64)
        k = (minute - OPEN) // 60
        sums = FlowSums(minute, (200 + k).astype(np.float64), np.full(5, 100.0), np.full(5, 50.0))
        cache.store(symbol, sums, OPEN + CHUNK_S * c, Carry(100.0, 1), 1.0)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
    )
    with TestClient(create_app(settings)) as c:
        store(tmp_path / "data" / "bars.db", "AAPL", 0, 12)  # the session's first hour
        yield c


def compute(client: TestClient, interval: str, **params: Any) -> dict[str, np.ndarray]:
    body = {"id": "order_flow", "symbol": "AAPL", "interval": interval, "params": params}
    r = client.post("/api/indicators/compute", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    times = np.array(out["time"])
    series = {
        name: np.array([np.nan if v is None else v for v in values])
        for name, values in out["outputs"].items()
    }
    return {"time": times, **series}


def test_the_registry_lists_it_with_its_scales(client: TestClient) -> None:
    spec = next(i for i in client.get("/api/indicators").json() if i["id"] == "order_flow")
    assert (spec["category"], spec["overlay"], spec["intraday_only"]) == ("volume", False, True)
    assert [o["name"] for o in spec["outputs"]] == ["buy", "sell", "imbalance", "unclassified"]
    assert [o["plot"] for o in spec["outputs"]] == ["histogram", "histogram", "line", "line"]
    assert spec["outputs"][0]["style"]["price_scale"] == "volume"
    assert spec["levels"] == [0]
    assert spec["learn_slug"] == "order-flow"
    assert client.get("/api/learn/order-flow").status_code == 200


def test_the_bars_of_a_stored_hour_have_values_and_every_other_bar_is_empty(
    client: TestClient,
) -> None:
    out = compute(client, "5m")
    stored = (out["time"] >= OPEN) & (out["time"] < OPEN + 3600)
    assert stored.sum() == 12
    # Bar j of the session holds minutes 5j..5j+4: 5 * 200 + (5j + ... + 5j + 4) bought.
    j = np.arange(12)
    np.testing.assert_array_equal(out["buy"][stored], 1000 + 25 * j + 10)
    np.testing.assert_array_equal(out["sell"][stored], np.full(12, -500.0))
    buy = 1010 + 25 * j
    np.testing.assert_allclose(out["imbalance"][stored], 100 * (buy - 500) / (buy + 500))
    np.testing.assert_allclose(out["unclassified"][stored], 100 * 250 / (buy + 750))
    # Not downloaded: the rest of that session and the 19 sessions before it. Never a zero.
    for name in ("buy", "sell", "imbalance", "unclassified"):
        assert np.isnan(out[name][~stored]).all()
    assert (~stored).sum() == 20 * 78 - 12


def test_longer_bars_sum_their_minutes_and_a_half_stored_bar_is_empty(
    client: TestClient, tmp_path: Path
) -> None:
    quarter = compute(client, "15m")
    stored = (quarter["time"] >= OPEN) & (quarter["time"] < OPEN + 3600)
    five = compute(client, "5m")
    first_hour = five["buy"][(five["time"] >= OPEN) & (five["time"] < OPEN + 3600)]
    np.testing.assert_array_equal(quarter["buy"][stored], first_hour.reshape(4, 3).sum(axis=1))
    # One more chunk: a third of the next 15m bar. The bar stays empty until all of it is in.
    store(tmp_path / "data" / "bars.db", "AAPL", 12, 1)
    again = compute(client, "15m")
    assert np.isfinite(again["buy"]).sum() == 4
    assert np.isfinite(compute(client, "5m")["buy"]).sum() == 13
    store(tmp_path / "data" / "bars.db", "AAPL", 13, 2)
    assert np.isfinite(compute(client, "15m")["buy"]).sum() == 5
    # The length sums bars: the first value needs two bars with order flow.
    two = compute(client, "5m", length=2)
    assert np.isfinite(two["buy"]).sum() == 14


def test_a_daily_bar_and_another_symbol_have_none(client: TestClient) -> None:
    daily = compute(client, "1D")
    assert np.isnan(daily["buy"]).all()
    r = client.post(
        "/api/indicators/compute", json={"id": "order_flow", "symbol": "MSFT", "interval": "1D"}
    )
    assert r.status_code == 200
    assert all(v is None for v in r.json()["outputs"]["imbalance"])


def test_a_day_rule_reads_the_imbalance(client: TestClient) -> None:
    strategy: dict[str, Any] = {
        "kind": "rules",
        "profile": "day",
        "indicators": [{"id": "order_flow", "params": {}}],
        "long": {
            "entry": [[{"left": {"indicator": 0, "output": "imbalance"}, "op": "gt",
                        "right": {"value": 30}}]],
        },
    }  # fmt: skip
    r = client.post("/api/strategies/signals", json={"symbol": "AAPL", "strategy": strategy})
    assert r.status_code == 200, r.text
    entries = r.json()["long_entry"]
    # The imbalance is above 30 % on every stored bar ((1010 - 500) / 1510 = 34 % and up), and
    # a bar without order flow is no signal: NaN is not above anything.
    assert entries == [OPEN + 300 * k for k in range(12)]
    run = client.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy})
    assert run.status_code == 200, run.text
    assert run.json()["strategy"]["trades"] == 1  # in at the stored hour, flat at the close


def test_the_backfill_table_says_what_is_stored_and_refuses_a_mark_offline(
    client: TestClient,
) -> None:
    status = client.get("/api/backfill").json()
    assert status["flow_sessions"] == 20
    row = next(r for r in status["rows"] if r["symbol"] == "AAPL")
    # Offline no provider has trades and quotes: not offered, whatever the cache holds.
    assert (row["flow_marked"], row["flow_done"], row["flow_bytes"]) == (False, None, None)
    r = client.post("/api/backfill/flow", json={"symbol": "AAPL", "marked": True})
    assert r.status_code == 422
    assert r.json()["code"] == "not_backfillable"
    assert "trades and quotes of AAPL" in r.json()["detail"]
    assert (
        client.post("/api/backfill/flow", json={"symbol": "ZZZZ", "marked": True}).status_code
        == 404
    )
    # Unmarking is always allowed.
    assert (
        client.post("/api/backfill/flow", json={"symbol": "AAPL", "marked": False}).status_code
        == 200
    )
