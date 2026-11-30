"""``POST /api/backtest`` (B1): the engine behind the API, on the long e2e histories."""

from __future__ import annotations

import bisect
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from fastapi.testclient import TestClient

from tests.api.test_strategies import SMA_CROSS

EXAMPLE_NAME = "Example: MA 20/50 cross with the weekly trend"


def _run(api: TestClient, strategy: dict[str, Any], **extra: Any) -> Any:
    return api.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy, **extra})


def _example(api: TestClient) -> dict[str, Any]:
    examples = api.get("/api/strategies").json()["examples"]
    return next(e["strategy"] for e in examples if e["name"] == EXAMPLE_NAME)


def test_an_example_strategy(api: TestClient) -> None:
    response = _run(api, _example(api))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["interval"] == "1D"
    assert (body["max_trades"], body["reversal_window"]) == (10, 20)
    n = body["bars"]
    assert len(body["time"]) == len(body["equity"]) == len(body["buy_and_hold_equity"]) == n
    s = body["strategy"]
    assert s["trades"] == len(body["trades"]) > 5
    assert s["net_profit"] == pytest.approx(body["equity"][-1] - 100_000)
    # Whole shares of a stock (B3): the cash left over earns nothing, so the trades' profits add up
    # to the run's (their returns no longer compound to it).
    assert body["equity"][-1] - 100_000 == pytest.approx(sum(t["pnl"] for t in body["trades"]))
    assert body["buy_and_hold"]["trades"] == 1
    assert body["buy_and_hold"]["exposure"] == 1
    assert set(body["hindsight"]) == {"net_profit", "total_return", "cagr"}
    first = body["trades"][0]
    assert first["side"] in ("long", "short")
    assert isinstance(first["entry_time"], str)
    assert first["entry_time"] <= first["exit_time"]
    assert {"reversed", "closed", "held", "scores"} <= set(body["decisions"])


def test_the_trades_by_side_and_the_months(api: TestClient) -> None:
    body = _run(api, _example(api)).json()
    sides, trades = body["sides"], body["trades"]
    assert sides["all"]["trades"] == len(trades) == body["strategy"]["trades"]
    assert sides["long"]["trades"] + sides["short"]["trades"] == len(trades)
    assert sides["long"]["trades"] == sum(t["side"] == "long" for t in trades)
    assert sides["all"]["net_profit"] == pytest.approx(sum(t["pnl"] for t in trades))
    assert sides["all"]["win_rate"] == body["strategy"]["win_rate"]
    months = body["months"]
    first, last = body["time"][0], body["time"][-1]
    assert (months[0]["year"], months[0]["month"]) == (int(first[:4]), int(first[5:7]))
    assert (months[-1]["year"], months[-1]["month"]) == (int(last[:4]), int(last[5:7]))
    # The months chain to the run, from the capital.
    growth = np.prod([1 + m["strategy"] for m in months])
    assert growth == pytest.approx(body["equity"][-1] / 100_000)
    held = np.prod([1 + m["buy_and_hold"] for m in months])
    assert held == pytest.approx(body["buy_and_hold_equity"][-1] / 100_000)


def test_a_weekly_runs_months_count_each_week_where_it_closes(api: TestClient) -> None:
    """V1a-11: a week is stamped with its first trading day; a month row counts its last."""
    body = _run(api, SMA_CROSS | {"profile": "long_term"}, interval="1W").json()
    daily = api.get("/api/bars", params={"symbol": "AAPL", "interval": "1D", "limit": 50000})
    days = [b["time"] for b in daily.json()["bars"]]
    weeks = body["time"]
    ends = [days[bisect.bisect_left(days, w) - 1] for w in weeks[1:]] + [days[-1]]
    keys = [(int(d[:4]), int(d[5:7])) for d in ends]
    assert keys != [(int(w[:4]), int(w[5:7])) for w in weeks]  # some week closes a month later
    want: list[float] = []
    before = 100_000.0
    for key in dict.fromkeys(keys):
        last = body["equity"][max(i for i, k in enumerate(keys) if k == key)]
        want.append(last / before - 1)
        before = last
    assert [(m["year"], m["month"]) for m in body["months"]] == list(dict.fromkeys(keys))
    assert [m["strategy"] for m in body["months"]] == pytest.approx(want)


def test_sizing_and_every_cost_reach_the_engine(api: TestClient) -> None:
    strategy = _example(api)
    plain = _run(api, strategy).json()
    half = _run(api, strategy | {"sizing": {"kind": "equity", "value": 50}}).json()
    assert half["trades"][0]["entry_price"] == plain["trades"][0]["entry_price"]
    assert abs(half["strategy"]["max_drawdown"]) < abs(plain["strategy"]["max_drawdown"])
    costly = {
        "cost_pct": 0.05,
        "per_unit": 0.01,
        "per_fill": 5,
        "slippage_bps": 10,
        "slippage_range_pct": 5,
        "borrow_pct": 2,
    }
    dear = _run(api, strategy, settings=costly).json()
    assert dear["strategy"]["net_profit"] < plain["strategy"]["net_profit"]
    assert dear["trades"][0]["entry_price"] != plain["trades"][0]["entry_price"]  # slipped
    assert dear["decisions"]["unsized"] == 0
    risk = strategy | {"sizing": {"kind": "risk", "value": 1}}
    r = _run(api, risk | {"exits": {"stop": None}})
    assert r.status_code == 422
    assert "needs a stop" in r.text


def test_costs_lower_the_net_result(api: TestClient) -> None:
    example = _example(api)
    free = _run(api, example, settings={"cost_pct": 0}).json()["strategy"]["net_profit"]
    paid = _run(api, example, settings={"cost_pct": 0.5}).json()["strategy"]["net_profit"]
    assert paid < free


def test_start_and_until_cut_the_bars(api: TestClient) -> None:
    body = _run(api, SMA_CROSS, start="2015-01-01", until="2020-12-31").json()
    assert body["time"][0] >= "2015-01-01"
    assert body["time"][-1] <= "2020-12-31"
    assert all("2015-01-01" <= t["entry_time"] <= "2020-12-31" for t in body["trades"])


def test_a_python_strategy_and_a_cap(api: TestClient) -> None:
    py = {
        "kind": "python",
        "profile": "position",
        "module": "breakout_weekly_trend",
        "max_trades": 1,
    }
    body = _run(api, py).json()
    assert body["max_trades"] == 1
    months = [t["entry_time"][:7] for t in body["trades"]]
    assert len(months) == len(set(months))  # at most one entry a month


def test_a_day_strategy_is_flat_at_every_close(api: TestClient) -> None:
    day = SMA_CROSS | {"profile": "day", "indicators": [{"id": "sma", "params": {"length": 6}}]}
    response = _run(api, day)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["interval"] == "5m"
    trades = body["trades"]
    assert trades
    zone = ZoneInfo("America/New_York")

    def day_of(ts: int) -> object:
        return datetime.fromtimestamp(ts, UTC).astimezone(zone).date()

    assert all(day_of(t["entry_time"]) == day_of(t["exit_time"]) for t in trades)
    assert "session" in {t["reason"] for t in trades}


@pytest.mark.parametrize(
    ("extra", "status", "code"),
    [
        ({"start": "2099-01-01"}, 422, "too_few_bars"),
        ({"settings": {"cost_pct": -1}}, 422, None),
        ({"interval": "1h"}, 422, "invalid_strategy"),
    ],
)
def test_errors(api: TestClient, extra: dict[str, Any], status: int, code: str | None) -> None:
    response = _run(api, SMA_CROSS, **extra)
    assert response.status_code == status
    if code is not None:
        assert response.json()["code"] == code


def test_monday_open_to_wednesday_close(api: TestClient) -> None:
    weekday = {"indicator": 0, "output": "weekday"}
    strategy = {
        "kind": "rules",
        "profile": "position",
        "indicators": [{"id": "calendar"}],
        "long": {
            "entry": [[{"left": weekday, "op": "eq", "right": {"value": 1}}]],
            "exit": [[{"left": weekday, "op": "eq", "right": {"value": 3}}]],
            "entry_fill": "open",
            "exit_fill": "close",
        },
        "max_trades": 10,
    }
    body = _run(api, strategy, start="2024-01-01", until="2024-12-31").json()
    trades = body["trades"]
    assert len(trades) > 40  # one a week, less holiday weeks
    bars = api.get(
        "/api/bars",
        params={"symbol": "AAPL", "interval": "1D", "start": "2024-01-01", "end": "2024-12-31"},
    ).json()["bars"]
    by_day = {b["time"]: b for b in bars}
    assert {t["reason"] for t in trades[:-1]} == {"exit"}  # the last may end with the data
    for t in trades[:-1]:
        entry, out = date.fromisoformat(t["entry_time"]), date.fromisoformat(t["exit_time"])
        assert entry.isoweekday() == 1
        assert out.isoweekday() == 3
        assert t["entry_price"] == pytest.approx(by_day[t["entry_time"]]["open"])
        assert t["exit_price"] == pytest.approx(by_day[t["exit_time"]]["close"])
