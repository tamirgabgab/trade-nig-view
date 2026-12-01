"""A crypto symbol through the API (E5, ADR 0070), in a universe of the test's own: daily bars on
every day of the week, a quote, a backtest and a mixed watchlist; its intraday bars wait for the
one venue that serves them."""

from __future__ import annotations

import csv
import math
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.api.test_sectors import LAST, app_with
from tests.api.test_strategies import SMA_CROSS

CRYPTO = """
[[symbols]]
symbol = "BTC-USD"
display = "BTC"
name = "Bitcoin"
type = "crypto"
group = "Crypto"
exchange = "CRYPTO"
timezone = "UTC"
"""
FIRST = date(2022, 1, 1)  # a Saturday


@pytest.fixture
def api(tmp_path: Path) -> Iterator[TestClient]:
    client = app_with(tmp_path, CRYPTO, rate=False)
    with (tmp_path / "fixtures" / "daily" / "BTC-USD.csv").open("w", newline="") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["date", "open", "high", "low", "close", "adj_close", "volume"])
        day, price = FIRST, 40_000.0
        while day <= LAST:  # a bar every day, weekends included
            close = price * (1 + 0.02 * math.sin(day.toordinal() / 9))
            high, low = max(price, close) * 1.01, min(price, close) * 0.99
            out.writerow([day.isoformat(), price, high, low, close, close, 1000.0])
            day, price = day + timedelta(days=1), close
    with client:
        yield client


def test_daily_bars_cover_every_day_and_weeks_run_monday_to_sunday(api: TestClient) -> None:
    info = next(s for s in api.get("/api/symbols").json() if s["symbol"] == "BTC-USD")
    assert (info["type"], info["timezone"], info["has_extended_hours"]) == ("crypto", "UTC", False)
    days = api.get("/api/bars", params={"symbol": "BTC-USD", "interval": "1D"}).json()["bars"]
    assert len(days) == (LAST - FIRST).days + 1
    assert [b["time"] for b in days[:3]] == ["2022-01-01", "2022-01-02", "2022-01-03"]
    weeks = api.get("/api/bars", params={"symbol": "BTC-USD", "interval": "1W"}).json()["bars"]
    # The first week holds the Saturday and the Sunday only; the next starts on Monday.
    assert [b["time"] for b in weeks[:2]] == ["2022-01-01", "2022-01-03"]
    assert (weeks[0]["volume"], weeks[1]["volume"]) == (2000.0, 7000.0)
    [quote] = api.get("/api/quotes", params={"symbols": "BTC-USD"}).json()
    assert (quote["pending"], quote["error"]) == (False, None)
    assert quote["last"] == pytest.approx(days[-1]["close"])


def test_intraday_bars_wait_for_their_one_venue(api: TestClient) -> None:
    r = api.get("/api/bars", params={"symbol": "BTC-USD", "interval": "1h"})
    assert (r.status_code, r.json()["code"]) == (503, "data_unavailable")
    assert "no provider has 1h bars" in r.json()["detail"]


def test_a_backtest_and_a_watchlist_with_a_stock(api: TestClient) -> None:
    run = api.post("/api/backtest", json={"symbol": "BTC-USD", "strategy": SMA_CROSS}).json()
    assert (run["interval"], run["strategy"]["trades"] > 10) == ("1D", True)
    assert len(run["time"]) == (LAST - FIRST).days + 1  # traded on weekends too
    both = api.post(
        "/api/watchlist/run", json={"symbols": ["BTC-USD", "JPM"], "strategy": SMA_CROSS}
    ).json()
    assert [r["symbol"] for r in both["symbols"]] == ["BTC-USD", "JPM"]
    assert [(s["sector"], s["symbols"]) for s in both["sectors"]] == [
        ("Financials", ["JPM"]),
        ("No sector", ["BTC-USD"]),
    ]
    # One grid for both: every day the crypto trades, the stock holding its last mark.
    assert len(both["portfolios"][0]["time"]) >= len(run["time"])
