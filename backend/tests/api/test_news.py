"""The news through the API (E9): the headlines by bar with the unusual ones for the chart's
marks, a bar asked by itself, the replay cut, the event study against SPY, and the News indicator
on the bars. Offline: the cache is filled by the test, as the queue and the poll would."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.data.cache.news_cache import NewsCache
from app.data.news import Headline
from app.main import create_app
from app.models.bars import date_to_ts
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings

FIRST, LAST = date(2024, 1, 1), date(2026, 11, 21)
BURSTS = ("2025-06-02", "2026-03-02", "2026-10-01")  # eight more headlines on each
AFTER_CLOSE = int(datetime(2026, 11, 20, 22, tzinfo=UTC).timestamp())  # after the last bar's


def at(day: str, hour: int) -> int:
    return date_to_ts(date.fromisoformat(day)) + hour * 3600


def item(time: int, text: str) -> Headline:
    return Headline(time, time, text, "benzinga", f"https://x/{time}", ("AAPL",))


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=E2E_DATA / "universe.toml",
        fixtures_dir=E2E_DATA,
    )
    with TestClient(create_app(settings)) as api:
        days = range(date_to_ts(FIRST), date_to_ts(LAST), 86_400)
        found = [
            item(t + 12 * 3600, f"Daily {t}")  # noon on every weekday
            for t in days
            if datetime.fromtimestamp(t, UTC).weekday() < 5  # Mon to Fri
        ]
        found += [item(at(day, 15) + k, f"Burst {k}") for day in BURSTS for k in range(8)]
        found.append(item(AFTER_CLOSE, "After the close"))
        NewsCache(tmp_path / "data" / "bars.db").store(
            ["AAPL"], date_to_ts(FIRST), date_to_ts(LAST), found
        )
        yield api


def news(client: TestClient, **params: Any) -> dict[str, Any]:
    r = client.get("/api/news", params={"symbol": "AAPL", **params})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_headlines_by_bar_newest_first_and_the_unusual_bars(client: TestClient) -> None:
    body = news(client)
    assert (body["offered"], body["since"]) == (False, "2024-01-01")  # offline: no provider
    later, last = body["bars"][:2]
    assert (later["time"], later["count"]) == (None, 1)  # after the last bar's close
    assert later["headlines"][0]["headline"] == "After the close"
    assert (last["time"], last["count"], last["unusual"]) == ("2026-11-20", 1, False)
    assert last["ratio"] == 1.0
    assert len(body["bars"]) == 31  # the 30 newest bars, and the later ones
    assert [m["time"] for m in body["unusual"]] == list(BURSTS)
    assert {m["count"] for m in body["unusual"]} == {9}


def test_a_bar_asked_by_itself_lists_its_headlines_newest_first(client: TestClient) -> None:
    (bar,) = news(client, at=date_to_ts(date(2025, 6, 2)))["bars"]
    assert (bar["time"], bar["count"], bar["unusual"]) == ("2025-06-02", 9, True)
    assert bar["ratio"] == 9.0
    assert [h["headline"] for h in bar["headlines"][:2]] == ["Burst 7", "Burst 6"]
    assert bar["headlines"][-1]["headline"].startswith("Daily")


def test_replay_shows_only_what_came_out_by_the_cursor(client: TestClient) -> None:
    body = news(client, origin=date_to_ts(date(2026, 3, 2)), limit=3)
    assert [b["time"] for b in body["bars"]] == ["2026-03-02", "2026-02-27", "2026-02-26"]
    assert [m["time"] for m in body["unusual"]] == list(BURSTS[:2])


def test_the_rule_takes_the_indicators_parameters(client: TestClient) -> None:
    assert news(client, factor=10)["unusual"] == []
    r = client.get("/api/news", params={"symbol": "AAPL", "factor": 0.5})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")


def test_intraday_bars_and_the_extended_hours_asked_like_the_chart(client: TestClient) -> None:
    body = news(client, interval="5m", limit=1)
    assert body["since"] == "2024-01-01"
    assert len(body["bars"]) == 2  # the later headlines, and the newest bar with one
    r = client.get("/api/news", params={"symbol": "AAPL", "interval": "5m", "extended": True})
    assert r.status_code == 422  # as /api/bars: the e2e AAPL has no extended-hours bars
    assert r.json()["code"] == "interval_unavailable"


def test_a_symbol_without_news_has_none(client: TestClient) -> None:
    body = news(client, symbol="TEVA.TA")
    assert (body["offered"], body["since"], body["bars"], body["unusual"]) == (False, None, [], [])


def test_the_event_study_against_spy(client: TestClient) -> None:
    r = client.get("/api/news/study", params={"symbol": "AAPL"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["benchmark"] == "SPY"
    assert body["offsets"] == list(range(-5, 11))
    assert body["unusual_days"] == 3
    assert body["events"] == list(BURSTS)
    assert len(body["signed"]["mean"]) == len(body["absolute"]["hi"]) == 16
    assert all(x is not None and x >= 0 for x in body["absolute"]["mean"])
    assert body["other_absolute"] > 0
    replay = client.get(
        "/api/news/study", params={"symbol": "AAPL", "origin": date_to_ts(date(2026, 3, 9))}
    ).json()
    assert replay["events"] == [BURSTS[0]]  # 2026-03-02 has fewer than ten days after it
    assert replay["signed"]["lo"] == [None] * 16  # one event: no interval
    spy = client.get("/api/news/study", params={"symbol": "SPY"}).json()
    assert (spy["benchmark"], spy["unusual_days"], spy["events"]) == (None, 0, [])


def test_the_news_indicator_reads_the_counts(client: TestClient) -> None:
    body: dict[str, Any] = {"id": "news", "symbol": "AAPL", "interval": "1D", "params": {}}
    r = client.post("/api/indicators/compute", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    times, outputs = out["time"], out["outputs"]
    assert outputs["count"][times.index("2025-06-02")] == 9
    assert outputs["unusual"][times.index("2025-06-02")] == 9
    assert outputs["unusual"][times.index("2025-06-03")] == 0
    assert outputs["count"][times.index("2023-12-29")] is None  # before the download


def test_the_backfill_row_has_no_news_offline(client: TestClient) -> None:
    row = next(r for r in client.get("/api/backfill").json()["rows"] if r["symbol"] == "AAPL")
    assert row["news"] is None  # no provider of news offline, whatever is stored
