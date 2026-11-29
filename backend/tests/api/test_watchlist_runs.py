"""``/api/watchlist`` (B5): each symbol's row and a one-symbol portfolio against ``/api/backtest``,
the portfolios' bounds, the screener against ``/api/strategies/signals``, the last closed bar."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import watchlist_runs
from app.api.watchlist_runs import last_closed
from app.models.bars import Interval
from app.models.symbols import SymbolInfo
from tests.api.test_strategies import SMA_CROSS


def _post(api: TestClient, path: str, **body: Any) -> Any:
    r = api.post(f"/api/watchlist/{path}", json={"strategy": SMA_CROSS} | body)
    assert r.status_code == 200, r.text
    return r.json()


def _backtest(api: TestClient, symbol: str) -> Any:
    return api.post("/api/backtest", json={"symbol": symbol, "strategy": SMA_CROSS}).json()


def test_one_symbol_at_equal_weight_is_its_backtest(api: TestClient) -> None:
    body = _post(api, "run", symbols=["AAPL"])
    run = _backtest(api, "AAPL")
    [row] = body["symbols"]
    assert row["strategy"] == run["strategy"]
    assert row["buy_and_hold"] == run["buy_and_hold"]
    assert row["first"] == run["time"][0]
    assert row["trials"] == 1  # the backtest after it ran the same configuration
    equal, parity = body["portfolios"]
    assert (equal["weighting"], parity["weighting"]) == ("equal", "risk_parity")
    assert equal["time"] == run["time"]
    np.testing.assert_allclose(equal["equity"], run["equity"], rtol=1e-9)
    np.testing.assert_allclose(equal["buy_and_hold_equity"], run["buy_and_hold_equity"], rtol=1e-9)
    assert equal["strategy"]["total_return"] == pytest.approx(run["strategy"]["total_return"])
    assert equal["skipped"] == 0


def test_a_watchlist_shares_one_capital(api: TestClient) -> None:
    body = _post(api, "run", symbols=["AAPL", "SPY", "ZZZZ", "AAPL"], target_volatility_pct=10)
    rows = {r["symbol"]: r for r in body["symbols"]}
    assert list(rows) == ["AAPL", "SPY", "ZZZZ"]  # in order, once each
    assert "ZZZZ" in rows["ZZZZ"]["note"]
    assert rows["SPY"]["strategy"] == _backtest(api, "SPY")["strategy"]
    for p in body["portfolios"]:
        equity = np.array(p["equity"])
        assert len(equity) == len(p["time"]) == len(p["buy_and_hold_equity"])
        assert np.all(equity > 0)
        assert p["strategy"]["trades"] > 0
    equal, parity = body["portfolios"]
    # Buy-and-hold in equal weight ends at the mean of each symbol's (both end on the same day).
    held = [_backtest(api, s)["buy_and_hold_equity"][-1] for s in ("AAPL", "SPY")]
    assert equal["buy_and_hold_equity"][-1] == pytest.approx(np.mean(held))
    # A 10 % volatility target shared by two symbols trades smaller than half each: less exposure.
    assert parity["strategy"]["exposure"] <= equal["strategy"]["exposure"] + 1e-12
    assert abs(parity["strategy"]["max_drawdown"]) < abs(equal["strategy"]["max_drawdown"])


def test_a_volatility_sized_risk_parity_reads_the_forecast_the_run_sized_by(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # V1a-5: not computed again (a watchlist holds more symbols than the forecast's cache).
    def again(*_: Any) -> None:
        raise AssertionError("the forecast was computed again")

    monkeypatch.setattr(watchlist_runs, "har_volatility", again)
    strategy = SMA_CROSS | {"sizing": {"kind": "volatility", "value": 15}}
    body = _post(api, "run", symbols=["AAPL", "SPY"], strategy=strategy)
    assert body["portfolios"][1]["strategy"]["trades"] > 0


def test_an_alias_of_a_symbol_already_run_is_skipped(api: TestClient) -> None:
    body = _post(api, "run", symbols=["^GSPC", "SPX", "AAPL"])
    assert [r["symbol"] for r in body["symbols"]] == ["^GSPC", "AAPL"]
    screened = _post(api, "screen", symbols=["SPX", "^GSPC"])
    assert [r["symbol"] for r in screened["rows"]] == ["^GSPC"]
    held = body["portfolios"][0]["buy_and_hold"]
    assert held["trades"] == 2  # each symbol's buy-and-hold


def test_a_watchlist_where_nothing_runs_is_refused(api: TestClient) -> None:
    r = api.post("/api/watchlist/run", json={"strategy": SMA_CROSS, "symbols": ["ZZZZ"]})
    assert r.status_code == 422
    assert "No symbol of the watchlist could run" in r.json()["detail"]


def test_the_screener_reads_the_last_closed_bar(api: TestClient) -> None:
    body = _post(api, "screen", symbols=["AAPL", "ZZZZ"])
    row, missing = body["rows"]
    assert missing["note"] is not None
    signals = api.post(
        "/api/strategies/signals", json={"symbol": "AAPL", "strategy": SMA_CROSS}
    ).json()
    bars = api.get("/api/bars", params={"symbol": "AAPL", "interval": "1D", "limit": 20000}).json()
    times = [b["time"] for b in bars["bars"]]
    assert row["time"] == times[-1]  # a history long closed: its last bar
    assert row["long_entry"] == (times[-1] in signals["long_entry"])
    assert row["short_exit"] == (times[-1] in signals["short_exit"])
    entries = sorted(signals["long_entry"] + signals["short_entry"])
    side = "long" if entries[-1] in signals["long_entry"] else "short"
    assert row["last_entry"] == {
        "side": side,
        "bars_ago": len(times) - 1 - times.index(entries[-1]),
    }
    assert row["regime"] in ("trend", "random", "reversion")
    assert 0 <= row["volatility_percentile"] <= 100
    assert row["p_up"] is None  # only on request
    forecast = _post(api, "screen", symbols=["AAPL"], forecast=True)["rows"][0]
    assert 0 < forecast["p_up"] < 1


def _info(**extra: Any) -> SymbolInfo:
    base = {
        "symbol": "X",
        "display": "X",
        "name": "X",
        "type": "stock",
        "group": "G",
        "exchange": "NYSE",
    }
    return SymbolInfo.model_validate(base | extra)


def test_a_bar_still_forming_is_left_out() -> None:
    day = 86_400
    monday = int(datetime(2026, 11, 23, tzinfo=UTC).timestamp())  # bars are dated at 00:00 UTC
    daily = np.array([monday - 3 * day, monday], dtype=np.int64)  # Friday, then Monday
    ny = _info()

    def at(hour: int, minute: int = 0) -> datetime:  # Monday, New York time
        return datetime(2026, 11, 23, hour + 5, minute, tzinfo=UTC)

    assert last_closed(daily, Interval.D1, ny, at(15, 59)) == 0  # Monday's bar is forming
    assert last_closed(daily, Interval.D1, ny, at(16)) == 1  # closed at 16:00
    early = _info(cash_hours="09:30-13:00")
    assert last_closed(daily, Interval.D1, early, at(13)) == 1
    weekly = np.array([monday - 7 * day, monday], dtype=np.int64)
    assert last_closed(weekly, Interval.W1, ny, at(17)) == 0  # this week's bar until the week ends
    hours = np.array([monday + 14 * 3600, monday + 15 * 3600], dtype=np.int64)
    now = datetime(2026, 11, 23, 15, 30, tzinfo=UTC)
    assert last_closed(hours, Interval.H1, ny, now) == 0  # the 15:00 bar ends at 16:00
    assert last_closed(hours, Interval.H1, ny, datetime(2026, 11, 23, 16, tzinfo=UTC)) == 1
    # A session's last bar ends at the close: 15:30 to 16:00 New York, closed at 16:10.
    late = np.array([monday + 19 * 3600 + 1800, monday + 20 * 3600 + 1800], dtype=np.int64)
    assert last_closed(late, Interval.H1, ny, datetime(2026, 11, 23, 21, 10, tzinfo=UTC)) == 1
    # Tel Aviv closes at 14:00 on a Friday (12:00 UTC in November).
    friday = int(datetime(2026, 11, 27, tzinfo=UTC).timestamp())
    tase = _info(timezone="Asia/Jerusalem", cash_hours="09:59-17:14", friday_hours="09:59-14:00")
    days = np.array([friday - day, friday], dtype=np.int64)
    assert last_closed(days, Interval.D1, tase, datetime(2026, 11, 27, 11, 59, tzinfo=UTC)) == 0
    assert last_closed(days, Interval.D1, tase, datetime(2026, 11, 27, 12, tzinfo=UTC)) == 1
    # CME crude: a session from 18:00 the day before; today's bar is forming until 18:00.
    crude = _info(type="future", session_start="18:00")
    assert last_closed(daily, Interval.D1, crude, at(16, 30)) == 0
    assert last_closed(daily, Interval.D1, crude, at(18)) == 1
