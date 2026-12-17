"""XY2: every finished ``POST /api/backtest`` is saved, reopens exactly as it was, keeps under a
name outside the Recent cap, and deletes with Undo."""

from __future__ import annotations

import json
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.storage import backtest_runs
from app.storage.backtest_runs import BacktestRuns
from tests.api.test_strategies import SMA_CROSS

PY = {"kind": "python", "profile": "position", "module": "breakout_weekly_trend"}


def _run(api: TestClient, strategy: dict[str, Any] = SMA_CROSS, **extra: Any) -> Any:
    response = api.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def _runs(api: TestClient) -> list[dict[str, Any]]:
    return api.get("/api/backtest/runs").json()


def test_a_run_is_saved_and_reopens_as_it_was(api: TestClient) -> None:
    body = _run(api, start="2020-01-02")
    [row] = _runs(api)
    s = row["summary"]
    assert (s["symbol"], s["interval"], s["strategy"]) == ("AAPL", "1D", "Unsaved")
    assert s["total_return"] == body["strategy"]["total_return"]
    assert s["buy_and_hold_return"] == body["buy_and_hold"]["total_return"]
    assert (s["first"], s["last"], s["bars"]) == (body["time"][0], body["time"][-1], body["bars"])
    assert (row["name"], row["kept"], s["code"]) == (None, False, None)
    assert 0 < row["size"] < len(json.dumps(body))  # compressed
    saved = api.get(f"/api/backtest/runs/{row['id']}").json()
    assert saved["response"] == body  # exactly what was seen
    assert saved["request"]["start"] == "2020-01-02"
    assert saved["request"]["strategy"]["profile"] == "position"
    assert "cursor" not in saved["request"]


def test_the_same_run_again_is_one_row_and_a_replay_is_none(api: TestClient) -> None:
    _run(api)
    _run(api)  # a reload of the page asks for the same run again
    _run(api, cursor="2020-06-01")  # a replay's cut is not a run
    assert len(_runs(api)) == 1
    _run(api, settings={"capital": 50_000})
    assert len(_runs(api)) == 2


def test_the_strategy_s_name_and_a_python_file_s_hash(api: TestClient) -> None:
    put = api.put("/api/strategies/Cross", json={"revision": 0, "strategy": SMA_CROSS})
    assert put.status_code == 200
    _run(api)
    _run(api, PY)
    example = api.get("/api/strategies").json()["examples"][0]
    _run(api, example["strategy"])
    ran_example, py, cross = _runs(api)
    assert ran_example["summary"]["strategy"] == example["name"]
    assert cross["summary"]["strategy"] == "Cross"
    assert py["summary"]["strategy"] == "breakout_weekly_trend"
    assert len(py["summary"]["code"]) == 12
    # The strategy deleted: its runs still open, under the name they had.
    assert api.delete("/api/strategies/Cross", params={"revision": 1}).status_code == 204
    assert api.get(f"/api/backtest/runs/{cross['id']}").status_code == 200
    assert _runs(api)[2]["summary"]["strategy"] == "Cross"


def test_the_recent_cap_and_a_kept_run(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(backtest_runs, "RECENT_CAP", 2)
    _run(api, settings={"capital": 1000})
    first = _runs(api)[0]["id"]
    kept = api.patch(f"/api/backtest/runs/{first}", json={"name": " Mine ", "kept": True}).json()
    assert (kept["name"], kept["kept"]) == ("Mine", True)
    for capital in (2000, 3000, 4000):
        _run(api, settings={"capital": capital})
    rows = _runs(api)
    assert [r["summary"]["capital"] for r in rows] == [4000, 3000, 1000]  # 2000 pushed out
    # Back to Recent: it loses its name, and is the oldest of three now.
    back = api.patch(f"/api/backtest/runs/{first}", json={"name": "Mine", "kept": False}).json()
    assert (back["name"], back["kept"]) == (None, False)
    _run(api, settings={"capital": 5000})
    assert [r["summary"]["capital"] for r in _runs(api)] == [5000, 4000]


def test_a_run_deleted_past_undo_is_saved_anew(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _run(api)
    assert api.delete(f"/api/backtest/runs/{_runs(api)[0]['id']}").status_code == 204
    monkeypatch.setattr(backtest_runs, "UNDO_SECONDS", -1)  # the hour has passed
    _run(api)
    assert len(_runs(api)) == 1


def test_delete_and_undo(api: TestClient) -> None:
    _run(api)
    run_id = _runs(api)[0]["id"]
    assert api.delete(f"/api/backtest/runs/{run_id}").status_code == 204
    assert _runs(api) == []
    assert api.get(f"/api/backtest/runs/{run_id}").status_code == 404
    assert api.delete(f"/api/backtest/runs/{run_id}").status_code == 404
    _run(api)  # the same run again does not bring it back
    assert _runs(api) == []
    restored = api.post(f"/api/backtest/runs/{run_id}/restore")
    assert restored.status_code == 200
    assert [r["id"] for r in _runs(api)] == [run_id]
    assert api.post("/api/backtest/runs/999/restore").status_code == 404
    assert api.patch("/api/backtest/runs/999", json={"kept": True}).status_code == 404


def test_a_run_saved_before_a_field_was_added_still_opens(api: TestClient) -> None:
    body = _run(api)
    old = {k: v for k, v in body.items() if k not in ("drawdowns", "rolling")}  # before XY1
    store = cast("BacktestRuns", cast("FastAPI", api.app).state.backtest_runs)
    row = _runs(api)[0]
    run_id = store.add("old", {"symbol": "AAPL"}, row["summary"], json.dumps(old))
    saved = api.get(f"/api/backtest/runs/{run_id}").json()
    assert saved["response"] == old


def test_the_recent_runs_bytes(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _run(api, settings={"capital": 1000})
    size = _runs(api)[0]["size"]
    monkeypatch.setattr(backtest_runs, "RECENT_BYTES", size * 2 + size // 2)
    for capital in (2000, 3000):
        _run(api, settings={"capital": capital})
    assert [r["summary"]["capital"] for r in _runs(api)] == [3000, 2000]
    monkeypatch.setattr(backtest_runs, "RECENT_BYTES", 1)  # the newest always stays
    _run(api, settings={"capital": 4000})
    assert [r["summary"]["capital"] for r in _runs(api)] == [4000]
