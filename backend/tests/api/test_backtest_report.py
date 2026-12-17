"""XY1 through ``POST /api/backtest``: the drawdown periods and the rolling statistics agree with
the run's own metrics and equity, follow Settings > Calculations, and are left out for weekly
bars."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from fastapi.testclient import TestClient

from app.backtest.metrics import bar_returns
from app.backtest.rolling import rolling_sharpe, session_closes
from tests.api.test_strategies import SMA_CROSS


def _run(api: TestClient, **extra: Any) -> dict[str, Any]:
    profile = extra.pop("profile", "position")
    strategy = SMA_CROSS | {"profile": profile}
    response = api.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_the_deepest_period_is_the_runs_max_drawdown(api: TestClient) -> None:
    got = _run(api)
    for key, metrics in (("strategy", "strategy"), ("buy_and_hold", "buy_and_hold")):
        periods = got["drawdowns"][key]
        assert 0 < len(periods) <= 5
        assert periods[0]["depth"] == got[metrics]["max_drawdown"]
        assert [p["depth"] for p in periods] == sorted(p["depth"] for p in periods)
        for p in periods:
            equity = got["equity" if key == "strategy" else "buy_and_hold_equity"]
            assert got["time"][p["start_index"]] == p["start"]
            assert got["time"][p["trough_index"]] == p["trough"]
            assert p["start_index"] <= p["trough_index"] <= p["end_index"]
            assert equity[p["trough_index"]] <= equity[p["start_index"]]
            if p["recovery"] is None:
                assert p["end_index"] == len(equity) - 1
                assert p["trading_days_to_recover"] is None
            else:
                assert p["trading_days"] == p["trading_days_down"] + p["trading_days_to_recover"]
                assert p["calendar_days"] >= p["trading_days"]


def test_the_rolling_sharpe_reads_the_session_returns(api: TestClient) -> None:
    got = _run(api)
    rolling = got["rolling"]
    assert rolling["periods"] == 252
    assert [w["window"] for w in rolling["windows"]] == [63, 126, 252]
    equity = np.array(got["equity"])
    r = bar_returns(equity, 100_000.0)  # a daily run: a session a bar
    assert len(rolling["days"]) == len(equity)
    first = rolling["windows"][0]
    want = rolling_sharpe(r, 63, flat=math.nan)
    shown = first["sharpe"][62:]
    assert first["sharpe"][:62] == [None] * 62
    np.testing.assert_allclose(
        [math.nan if v is None else v for v in shown], want, rtol=1e-12, atol=1e-12
    )  # computed floats: the same function, the platform's last bit (LP7's lesson)


def test_the_rolling_statistics_follow_settings_calculations(api: TestClient) -> None:
    base = _run(api)["rolling"]["windows"][0]
    other = _run(api, settings={"calc": {"sigma": "population", "risk_free_pct": 4.0}})
    changed = other["rolling"]["windows"][0]
    assert changed["sharpe"] != base["sharpe"]
    assert changed["volatility"] != base["volatility"]
    assert changed["beta"] == base["beta"]  # a slope: no sigma and no risk-free rate in it


def test_an_hourly_run_rolls_over_sessions(api: TestClient) -> None:
    got = _run(api, interval="1h", profile="swing")
    rolling = got["rolling"]
    days = np.array(
        [np.datetime64(d, "D").astype(np.int64) for d in rolling["days"]], dtype=np.int64
    )
    assert len(days) < len(got["equity"])
    assert (np.diff(days) > 0).all()
    assert len(session_closes(days)) == len(days)


def test_a_weekly_run_has_periods_but_no_rolling(api: TestClient) -> None:
    got = _run(api, interval="1W", profile="long_term")
    assert got["rolling"] is None
    assert got["drawdowns"]["buy_and_hold"]
