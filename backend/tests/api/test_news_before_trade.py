"""News before the trade through the API (DT8, ADR 0128): each headline's tags and day, each day's
move from yesterday's close on a fixed clock (a weekend, a replay), New since you looked across a
restart, the earnings date and its check, and the News settings of an older document. Offline: the
headlines are stored by the test, as the poll would."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import agents as agents_api
from app.data.cache.news_cache import NewsCache
from app.data.news import Headline
from app.main import create_app
from app.models.bars import Interval, date_to_ts
from app.models.settings import NewsSettings
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings

FIRST, LAST = date(2026, 10, 1), date(2026, 11, 21)
#: Saturday 21 Nov 2026, noon UTC: the e2e data's last session was Friday the 20th.
SATURDAY = datetime(2026, 11, 21, 12, tzinfo=UTC)
FRIDAY_NOON = int(datetime(2026, 11, 20, 17, tzinfo=UTC).timestamp())  # 12:00 New York
AFTER_CLOSE = int(datetime(2026, 11, 20, 22, tzinfo=UTC).timestamp())  # 17:00 New York


def item(time: int, text: str) -> Headline:
    return Headline(time, time, text, "benzinga", f"https://x/{time}", ("AAPL",))


def settings(tmp_path: Path) -> IsolatedSettings:
    return IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
    )


def on_saturday(api: TestClient) -> TestClient:
    cast(FastAPI, api.app).dependency_overrides[agents_api.clock] = lambda: SATURDAY
    return api


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(settings(tmp_path))) as api:
        found = [
            item(FRIDAY_NOON, "Acme CEO Resigns After SEC Probe"),
            item(FRIDAY_NOON - 86_400, "Acme Q3 Earnings Beat"),
            item(AFTER_CLOSE, "Fed Holds Rates; Acme Shares Are Trading Higher"),
        ]
        NewsCache(tmp_path / "data" / "bars.db").store(
            ["AAPL"], date_to_ts(FIRST), date_to_ts(LAST), found
        )
        yield on_saturday(api)


def news(client: TestClient, **params: Any) -> dict[str, Any]:
    r = client.get("/api/news", params={"symbol": "AAPL", **params})
    assert r.status_code == 200, r.text
    return r.json()


def headlines(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {h["headline"]: h for b in body["bars"] for h in b["headlines"]}


def daily_closes(client: TestClient) -> dict[str, float]:
    bars = client.get(
        "/api/bars", params={"symbol": "AAPL", "interval": "1D", "adjusted": False, "limit": 5}
    ).json()["bars"]
    return {b["time"]: b["close"] for b in bars}


def test_each_headline_has_its_tags_and_its_trading_day(client: TestClient) -> None:
    found = headlines(news(client))
    assert found["Acme CEO Resigns After SEC Probe"]["tags"] == ["people", "regulatory"]
    assert found["Acme CEO Resigns After SEC Probe"]["day"] == "2026-11-20"
    assert found["Acme Q3 Earnings Beat"]["tags"] == ["earnings"]
    after = found["Fed Holds Rates; Acme Shares Are Trading Higher"]
    assert (after["tags"], after["day"]) == (["macro"], "2026-11-23")  # after Friday's close


def test_each_days_move_on_a_saturday(client: TestClient) -> None:
    closes = daily_closes(client)
    moves = {m["day"]: m for m in news(client)["moves"]}
    monday = moves["2026-11-23"]  # the headline after Friday's close: Monday, not a Saturday 0 %
    assert (monday["state"], monday["move"], monday["age_s"]) == ("not_open", None, None)
    friday = moves["2026-11-20"]
    assert friday["state"] == "closed"
    expected = 100 * (closes["2026-11-20"] / closes["2026-11-19"] - 1)
    assert friday["move"] == pytest.approx(expected)
    assert moves["2026-11-19"]["move"] == pytest.approx(
        100 * (closes["2026-11-19"] / closes["2026-11-18"] - 1)
    )


def test_a_replay_moves_only_up_to_the_cursor(client: TestClient) -> None:
    body = news(client, interval="1D", origin=date_to_ts(date(2026, 11, 19)))
    assert {m["day"] for m in body["moves"]} == {"2026-11-19"}  # Friday's is after the cursor
    assert body["moves"][0]["state"] == "closed"


def test_new_since_you_looked_keeps_the_newest_and_survives_a_restart(tmp_path: Path) -> None:
    with TestClient(create_app(settings(tmp_path))) as api:
        assert news(api)["seen"] is None  # never looked
        r = api.post("/api/news/seen", json={"symbol": "AAPL", "time": FRIDAY_NOON})
        assert r.json() == {"symbol": "AAPL", "time": FRIDAY_NOON}
        older = api.post("/api/news/seen", json={"symbol": "AAPL", "time": 5})
        assert older.json()["time"] == FRIDAY_NOON  # a later look keeps the newest
    with TestClient(create_app(settings(tmp_path))) as api:  # a restart
        assert news(api)["seen"] == FRIDAY_NOON


def test_the_earnings_date_and_its_check(client: TestClient) -> None:
    assert client.get("/api/earnings/AAPL").json() == {"symbol": "AAPL", "report": None}
    span = {
        "symbol": "AAPL",
        "interval": "5m",
        "entry_time": int(datetime(2026, 12, 7, 20, tzinfo=UTC).timestamp()),  # Mon 15:00 NY
        "bars": 30,
    }
    unknown = client.post("/api/earnings/check", json=span).json()
    assert (unknown["status"], unknown["report"]) == ("unknown", None)
    put = client.put("/api/earnings/AAPL", json={"date": "2026-12-07", "when": "after_close"})
    assert put.status_code == 200, put.text
    inside = client.post("/api/earnings/check", json=span).json()
    assert inside["status"] == "inside"
    assert inside["text"] == "Earnings inside the trade: 2026-12-07, after the close"
    flat = client.post("/api/earnings/check", json={**span, "flat_by": "close"}).json()
    assert flat["status"] == "outside"  # flat by Monday's close: sold before the report
    assert client.delete("/api/earnings/AAPL").status_code == 204
    assert client.get("/api/earnings/AAPL").json()["report"] is None
    bad = client.put("/api/earnings/AAPL", json={"date": "7 Dec", "when": "after_close"})
    assert bad.status_code == 422


def test_an_etf_has_no_earnings(client: TestClient) -> None:
    span = {"symbol": "SPY", "interval": "1D", "entry_time": date_to_ts(date(2026, 12, 7)),
            "bars": 5}  # fmt: skip
    assert client.post("/api/earnings/check", json=span).json()["status"] == "none"


def test_an_older_settings_document_reads_the_news_defaults(client: TestClient) -> None:
    saved = client.put(
        "/api/settings",
        json={"revision": 0, "settings": {"day_trading": {"alerts": {"move_pct": 4}}}},
    )
    assert saved.status_code == 200, saved.text
    day = client.get("/api/settings").json()["settings"]["day_trading"]
    assert day["alerts"]["move_pct"] == 4
    assert day["news"] == NewsSettings().model_dump(mode="json")
    assert day["news"]["moving_pct"] == 3.0
    bad = {"day_trading": {"news": {"moving_pct": 0, "tags": ["gossip"]}}}
    assert client.put("/api/settings", json={"revision": 1, "settings": bad}).status_code == 422


def test_the_e9_counts_do_not_change(client: TestClient) -> None:
    """The tags, the moves and seen only add fields: the counts and marks stay as E9's."""
    body = news(client)
    assert [b["count"] for b in body["bars"]] == [1, 1, 1]
    assert {b["time"] for b in body["bars"]} == {None, "2026-11-20", "2026-11-19"}
    assert Interval.D1.value == body["interval"]


def test_an_impossible_or_far_date_is_refused_or_unknown_not_an_error(client: TestClient) -> None:
    """DT16's review (ADR 0140): 2026-02-30 passed the pattern and crashed the check (500); a
    trade past the calendar's last session crashed it too."""
    bad = client.put("/api/earnings/AAPL", json={"date": "2026-02-30", "when": "after_close"})
    assert bad.status_code == 422
    far = client.put("/api/earnings/AAPL", json={"date": "2199-01-05", "when": "before_open"})
    assert far.status_code == 200, far.text
    late = {"symbol": "AAPL", "interval": "5m", "bars": 30,
            "entry_time": int(datetime(2199, 1, 5, 3, tzinfo=UTC).timestamp())}  # fmt: skip
    got = client.post("/api/earnings/check", json=late)
    assert got.status_code == 200, got.text
    assert got.json()["status"] == "unknown"
