"""``POST /api/backtest`` (B1): the engine behind the API, on the long e2e histories."""

from __future__ import annotations

import bisect
from datetime import UTC, date, datetime
from typing import Any, cast
from zoneinfo import ZoneInfo

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data.spread_profile import SpreadCurve
from app.models.symbols import SymbolInfo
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
    assert body["source"] == "fixtures"  # the run says where its bars came from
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
    # Each bar's day, as the months count it: one per bar, ascending, in the bar's own month.
    days = body["days"]
    assert len(days) == len(body["equity"]) == len(body["time"])
    assert days == sorted(days)
    month_of = [str(np.datetime64(d, "D"))[:7] for d in days]
    assert month_of == [t[:7] for t in body["time"]]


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
    # The days the response gives are those week ends.
    assert [str(np.datetime64(d, "D")) for d in body["days"]] == ends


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


# ---------------------------------------------------------------- the measured spread (A4b)


class Tables:
    """The symbols' sampled spread tables, as ``SpreadProfiles`` gives them: 20 bps all day for
    the ``ready`` symbols, nothing yet for the others."""

    def __init__(self, *ready: str) -> None:
        self.ready, self.asked = ready, list[str]()

    def request(self, info: SymbolInfo) -> None:
        self.asked.append(info.symbol)

    def stop(self) -> None:  # the app stops its tables when it closes
        pass

    def curve(self, info: SymbolInfo, column: str) -> SpreadCurve | None:
        if info.symbol not in self.ready:
            return None
        day = (date(2026, 11, 20) - date(1970, 1, 1)).days
        flat = np.array([20.0, 20.0])
        return SpreadCurve(
            column,  # pyright: ignore[reportArgumentType]
            np.array([0.0, 23_400.0]),
            flat,
            np.array([2026]),
            np.array([1.0]),
            sessions=20,
            as_of=day,
        )


def _day_run(api: TestClient, tables: Tables | None, spread: str, profile: str = "day") -> Any:
    """SMA_CROSS as a Day strategy (5m bars), or on another profile's bars."""
    if tables is not None:
        cast("FastAPI", api.app).state.spread_profiles = tables
    strategy = SMA_CROSS | {"profile": profile}
    response = _run(api, strategy, settings={"cost_pct": 0, "spread": spread})
    assert response.status_code == 200, response.text
    return response.json()


def test_each_intraday_fill_pays_half_the_measured_spread(api: TestClient) -> None:
    tables = Tables("AAPL")
    free = _day_run(api, tables, "off")
    paid = _day_run(api, tables, "quoted")
    assert free["spread"] is None
    assert paid["spread"] == {"column": "quoted", "sessions": 20, "as_of": "2026-11-20"}
    assert tables.asked == ["AAPL"]  # queued to be sampled further, once for the request
    assert len(paid["trades"]) == len(free["trades"]) > 3
    for was, now in zip(free["trades"], paid["trades"], strict=True):
        way = 1 if now["side"] == "long" else -1  # 20 bps: 10 bps against each fill
        assert now["entry_price"] == pytest.approx(was["entry_price"] * (1 + way * 0.001))
        assert now["exit_price"] == pytest.approx(was["exit_price"] * (1 - way * 0.001))
    assert paid["strategy"]["net_profit"] < free["strategy"]["net_profit"]
    assert paid["buy_and_hold"]["net_profit"] < free["buy_and_hold"]["net_profit"]  # it pays too
    assert _day_run(api, tables, "paid")["spread"]["column"] == "paid"


def test_no_spread_is_paid_without_a_table_or_on_daily_bars(api: TestClient) -> None:
    free = _day_run(api, Tables(), "off")
    waiting = _day_run(api, tables := Tables(), "quoted")  # asked for, not sampled yet
    assert tables.asked == ["AAPL"]
    assert waiting["spread"] is None
    assert waiting["strategy"] == free["strategy"]

    daily = _day_run(api, tables := Tables("AAPL"), "quoted", profile="position")
    assert daily["interval"] == "1D"
    assert daily["spread"] is None  # a daily bar's fills are the auctions
    assert tables.asked == []
    assert daily["strategy"] == _day_run(api, tables, "off", profile="position")["strategy"]


def test_a_symbol_whose_quotes_are_not_sampled_runs_without_the_spread(api: TestClient) -> None:
    # The app's own tables, offline: there are no quotes to sample, and the run goes on.
    body = _day_run(api, None, "quoted")
    assert body["spread"] is None
    assert body["strategy"] == _day_run(api, None, "off")["strategy"]


def test_a_priced_entry_order_counts_what_it_missed(api: TestClient) -> None:
    """AG1a: the cross by a limit 2 % under the close, good for one day: fewer trades than the
    market order's, each entered at its limit or better, and the orders that expired counted."""
    order = {"kind": "limit", "offset": {"kind": "percent", "value": 2}}
    market, limit = _run(api, SMA_CROSS).json(), _run(api, SMA_CROSS | {"entry": order}).json()
    assert (market["decisions"]["expired"], market["decisions"]["cancelled"]) == (0, 0)
    assert 0 < len(limit["trades"]) < len(market["trades"])
    assert limit["decisions"]["expired"] > 0
    explicit = _run(api, SMA_CROSS | {"entry": {"kind": "market"}}).json()
    assert explicit == market  # the default, written out


def test_a_break_even_stop_and_a_scale_out_reach_the_engine(api: TestClient) -> None:
    exits = {
        "stop": {"kind": "percent", "value": 8},
        "break_even": {"kind": "percent", "value": 4},
        "target": {"kind": "percent", "value": 6},
        "second_target": {"kind": "percent", "value": 12},
        "first_share": 50,
    }
    body = _run(api, SMA_CROSS | {"exits": exits}).json()
    reasons = {t["reason"] for t in body["trades"]}
    assert {"break_even", "target"} <= reasons
    plain = _run(api, SMA_CROSS | {"exits": {"stop": exits["stop"]}}).json()
    assert body["equity"] != plain["equity"]
