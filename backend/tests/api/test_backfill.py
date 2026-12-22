"""``/api/backfill`` and the quotes read through the queue (E1, ADR 0066)."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import main as app_main
from app.data.providers.base import DataProvider, ProviderError
from app.main import create_app
from app.models.bars import BarFrame, Interval
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings
from tests.unit.data.factories import bars
from tests.unit.data.test_backfill import FakeAlpaca
from tests.unit.data.test_bar_service import FakeProvider
from tests.unit.data.test_bar_service_alpaca import session

TODAY = date.today()


def test_offline_the_table_shows_what_is_cached_and_nothing_downloads(
    e2e_client: TestClient,
) -> None:
    status = e2e_client.get("/api/backfill").json()
    assert (status["enabled"], status["available"], status["running"]) == (False, False, False)
    assert status["free_bytes"] > 0
    rows = {r["symbol"]: r for r in status["rows"]}
    assert rows["AAPL"]["daily"] is None
    assert rows["AAPL"]["intraday"] == {}  # no provider backfills offline
    assert rows["AAPL"]["state"] == "idle"  # no queue offline

    # Offline a quote loads its fixture itself (no queue), and the table then shows the depth.
    quote = e2e_client.get("/api/quotes", params={"symbols": "AAPL"}).json()[0]
    assert (quote["pending"], quote["error"]) == (False, None)
    aapl = next(r for r in e2e_client.get("/api/backfill").json()["rows"] if r["symbol"] == "AAPL")
    assert aapl["daily"]["complete"]
    assert aapl["daily"]["first"] < "2010-01-01"
    assert aapl["state"] == "done"


def test_offline_there_is_nothing_to_start_or_mark(e2e_client: TestClient) -> None:
    start = e2e_client.post("/api/backfill/start")
    assert start.status_code == 422
    assert start.json()["code"] == "not_backfillable"
    mark = e2e_client.post("/api/backfill/minute", json={"symbol": "AAPL", "marked": True})
    assert mark.status_code == 422
    unknown = e2e_client.post("/api/backfill/minute", json={"symbol": "NOPE", "marked": True})
    assert unknown.status_code == 404
    assert e2e_client.post("/api/backfill/pause").json()["running"] is False


def test_offline_the_actions_table_lists_every_us_symbol_unchecked(
    e2e_client: TestClient,
) -> None:
    body = e2e_client.get("/api/data-quality/actions/all").json()
    assert body["enabled"] is False
    symbols = [r["symbol"] for r in body["rows"]]
    assert "AAPL" in symbols
    assert "^GSPC" not in symbols
    assert {r["checked"] for r in body["rows"]} == {None}


@pytest.fixture
def online(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The app as it runs with providers (not OFFLINE), on fake ones: its queue's thread works."""
    daily = bars([TODAY - timedelta(days=d) for d in (2, 1)], [10.0, 11.0])
    minutes = session(TODAY - timedelta(days=1))
    sip = FakeAlpaca(
        "alpaca",
        BarFrame.empty(),
        only=set(),
        hourly=minutes,
        minutes={Interval.MIN5: minutes, Interval.MIN1: minutes},
    )

    def providers(_settings: object) -> list[DataProvider]:
        return [FakeProvider("yahoo", daily), sip]

    monkeypatch.setattr(app_main, "build_providers", providers)
    settings = IsolatedSettings(
        offline=False,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
    )
    with TestClient(create_app(settings)) as client:
        yield client


Body = dict[str, Any]


def wait_for(check: Callable[[Body], bool], client: TestClient, path: str) -> Body:
    for _ in range(2000):  # 20 s at most: a slow Windows runner writes its cache slowly
        body: Body = client.get(path).json()
        if check(body):
            return body
        time.sleep(0.01)
    raise AssertionError(f"{path} never got there")


def test_every_daily_series_downloads_by_itself_and_quotes_only_read(online: TestClient) -> None:
    def all_daily(body: Body) -> bool:
        return all(r["daily"] is not None for r in body["rows"])

    status = wait_for(all_daily, online, "/api/backfill")
    assert (status["enabled"], status["available"], status["running"]) == (True, True, False)
    quotes = online.get("/api/quotes", params={"symbols": "AAPL,SPY"}).json()
    assert [(q["pending"], q["last"]) for q in quotes] == [(False, 11.0), (False, 11.0)]
    # Not started: no intraday series yet.
    aapl = next(r for r in status["rows"] if r["symbol"] == "AAPL")
    assert aapl["intraday"] == {"1h": None, "5m": None, "1m": None}
    assert aapl["state"] == "idle"


def test_a_watchlists_map_computes_its_pairs_from_the_cached_legs(online: TestClient) -> None:
    """LK5's review: the queue holds no pair and no synthetic symbol, so one asked of it would be
    "still downloading" for ever."""
    wait_for(
        lambda body: all(r["daily"] is not None for r in body["rows"]), online, "/api/backfill"
    )
    pair = online.post("/api/synthetic/pairs", json={"a": "AAPL", "b": "MSFT", "op": "ratio"})
    symbols = ["AAPL", pair.json()["symbol"]]
    lists = {"revision": 0, "sections": [{"title": "S", "symbols": symbols}]}
    assert online.put("/api/watchlists/Mine", json=lists).status_code == 200
    body = online.get("/api/sectors/rotation", params={"watchlist": "Mine"}).json()
    assert [p["symbol"] for p in body["points"]] == symbols
    assert (body["missing"], body["failed"]) == ([], [])


def test_start_mark_and_pause(online: TestClient) -> None:
    marked = online.post("/api/backfill/minute", json={"symbol": "aapl", "marked": True}).json()
    aapl = next(r for r in marked["rows"] if r["symbol"] == "AAPL")
    assert aapl["marked"]
    assert aapl["minute_bytes"] > 80e6
    assert online.post("/api/backfill/start").json()["running"] is True

    def done(body: Body) -> bool:
        return body["total_days"] > 0 and body["done_days"] == body["total_days"]

    status = wait_for(done, online, "/api/backfill")
    rows = {r["symbol"]: r for r in status["rows"]}
    assert rows["AAPL"]["intraday"]["1m"]["complete"]
    assert rows["AAPL"]["intraday"]["5m"]["covered_from"] == "2016-01-01"
    assert rows["MSFT"]["intraday"]["1m"] is None
    assert rows["^GSPC"]["intraday"] == {}
    assert online.post("/api/backfill/pause").json()["running"] is False


def test_a_quote_is_pending_until_the_queue_has_its_bars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Yahoo fails, so the queue's thread cannot have the bars before the quote is read.
    down = FakeProvider("yahoo", BarFrame.empty(), fail=ProviderError("not yet"))

    def providers(_settings: object) -> list[DataProvider]:
        return [down]

    monkeypatch.setattr(app_main, "build_providers", providers)
    settings = IsolatedSettings(
        offline=False,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
    )
    with TestClient(create_app(settings)) as client:
        quote = client.get("/api/quotes", params={"symbols": "AAPL"}).json()[0]
        assert (quote["pending"], quote["last"], quote["error"]) == (True, None, None)
