"""The auctions through the API (E7): the backtest's auction fills and their note, the Auction
Volume indicator on the bars of a symbol whose auctions are stored (NaN elsewhere), and the
backfill table's field. Offline: the cache is filled by the test, as the queue would."""

from __future__ import annotations

import csv
import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.data.auctions import DayAuction
from app.data.cache.auction_cache import AuctionCache
from app.data.trading_calendar import nyse_hours
from app.main import create_app
from tests.api.conftest import E2E_DATA
from tests.api.test_strategies import SMA_CROSS
from tests.conftest import IsolatedSettings

EPOCH = date(1970, 1, 1)
FIRST = date(2025, 1, 2)  # the first day stored
#: The e2e AAPL's daily bars: day -> (open, close, volume, dividend factor). Weekdays, holidays
#: included.
with (E2E_DATA / "daily" / "AAPL.csv").open(encoding="utf-8") as f:
    BARS = {
        (date.fromisoformat(r["date"]) - EPOCH).days: (
            float(r["open"]),
            float(r["close"]),
            float(r["volume"]),
            float(r["adj_close"]) / float(r["close"]),
        )
        for r in csv.DictReader(f)
    }


def official(day: int) -> tuple[float, float]:
    """The stored official open and close of a day: 1 % above the bar's open, 1 % below its
    close (so a fill at either is told from the bar's own)."""
    o, c, _, _ = BARS[day]
    return round(o * 1.01, 6), round(c * 0.99, 6)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
    )
    with TestClient(create_app(settings)) as api:
        sessions = nyse_hours()[0]
        last = max(BARS)
        days = [d for d in sessions.tolist() if (FIRST - EPOCH).days <= d <= last and d in BARS]
        stored: list[DayAuction] = []
        for d in days:
            (o, c), volume = official(d), BARS[d][2]
            stored.append(DayAuction(d, o, volume * 0.02, c, volume * 0.1))
        cache = AuctionCache(tmp_path / "data" / "bars.db")
        cache.store("AAPL", (FIRST - EPOCH).days, last, stored, [1.0] * len(stored))
        yield api


def backtest(client: TestClient, start: str | None = None, **settings: Any) -> dict[str, Any]:
    body = {"symbol": "AAPL", "strategy": SMA_CROSS, "start": start, "settings": settings}
    r = client.post("/api/backtest", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_the_auction_fills_take_the_official_open_where_stored(client: TestClient) -> None:
    plain = backtest(client, "2025-03-03")
    on = backtest(client, "2025-03-03", auction_fills=True)
    assert plain["auction_note"] is None
    assert on["auction_note"] is None  # every fill's session is stored
    # (A price 1 % away can change a decision: the runs need not have the same trades.)
    assert len(on["trades"]) > 2
    assert on["trades"][0]["entry_price"] != plain["trades"][0]["entry_price"]
    sessions = set(nyse_hours()[0].tolist())
    checked = adjusted = 0
    for t in on["trades"]:
        day = (date.fromisoformat(t["entry_time"][:10]) - EPOCH).days
        if day in sessions:  # (the e2e bars trade on holidays too: those fill at the bar's open)
            # Dividend-adjusted as the bars are: the stored price times the day's factor.
            assert t["entry_price"] == pytest.approx(official(day)[0] * BARS[day][3], rel=1e-9)
            checked += 1
            adjusted += BARS[day][3] < 1
    assert checked > 2
    assert adjusted > 0  # some before a later dividend


@pytest.mark.parametrize(
    ("start", "why"),
    [
        (None, "before 2016, where Alpaca's auctions begin"),  # 2001 on: its trades end in 2005
        ("2024-06-03", "on days not downloaded yet \\(the backfill queue fetches them\\)"),
    ],
)
def test_the_note_counts_the_fills_without_their_auction(
    client: TestClient, start: str | None, why: str
) -> None:
    assert backtest(client, start)["auction_note"] is None  # the setting is off
    on = backtest(client, start, auction_fills=True)
    found = re.fullmatch(
        rf"(\d+) fills at a session's open or close took the bar's own price for want of its "
        rf"auction: (\d+) {why}",
        on["auction_note"],
    )
    assert found is not None, on["auction_note"]
    total, counted = (int(g) for g in found.groups())
    assert total == counted
    assert 2 < total <= 2 * len(on["trades"])  # an entry and an exit each, at most


def test_the_indicator_reads_the_stored_days_and_nothing_else(client: TestClient) -> None:
    body: dict[str, Any] = {
        "id": "auction_volume",
        "symbol": "AAPL",
        "interval": "1D",
        "params": {},
    }
    r = client.post("/api/indicators/compute", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    days = [(date.fromisoformat(t) - EPOCH).days for t in out["time"]]
    opens = np.array([np.nan if v is None else v for v in out["outputs"]["open"]])
    closes = np.array([np.nan if v is None else v for v in out["outputs"]["close"]])
    stored = np.isin(days, nyse_hours()[0]) & (np.array(days) >= (FIRST - EPOCH).days)
    assert stored.sum() > 300
    np.testing.assert_allclose(opens[stored], 2.0, rtol=1e-9)  # 2 % of the day's volume
    np.testing.assert_allclose(closes[stored], 10.0, rtol=1e-9)
    assert np.isnan(opens[~stored]).all()
    weekly = client.post("/api/indicators/compute", json=body | {"interval": "1W"}).json()
    assert all(v is None for v in weekly["outputs"]["close"])  # a week holds several auctions


def test_the_backfill_row_has_no_auctions_offline(client: TestClient) -> None:
    row = next(r for r in client.get("/api/backfill").json()["rows"] if r["symbol"] == "AAPL")
    assert row["auctions"] is None  # no provider of auctions offline, whatever is stored


def test_a_watchlist_run_says_of_each_symbol_which_fills_missed_their_auction(
    client: TestClient,
) -> None:
    body = {"symbols": ["AAPL"], "strategy": SMA_CROSS, "settings": {"auction_fills": True}}
    r = client.post("/api/watchlist/run", json=body)
    assert r.status_code == 200, r.text
    (row,) = r.json()["symbols"]
    assert "before 2016, where Alpaca's auctions begin" in row["auction_note"]
    off = client.post("/api/watchlist/run", json=body | {"settings": {}}).json()
    assert off["symbols"][0]["auction_note"] is None
