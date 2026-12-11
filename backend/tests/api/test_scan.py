"""``/api/scan/orb`` (DT6, ADR 0127) on the synthetic e2e universe, offline, on a fixed clock: the
four states, both sides, the symbols left out, the ranking, and an early close (a 5m fixture of
JPM written for the test around 2025-11-28, a 13:00 close)."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import agents as agents_api
from app.data.trading_calendar import nyse_hours
from app.main import create_app
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings

#: AAPL's 5m bars of 2026-11-20 (the e2e data's last day), at a time in New York (EST: UTC-5).
DAY = (2026, 11, 20)
ALL = {"side": "both", "rank_days": 5, "min_dollar_volume": None}


def at(client: TestClient, hour: int, minute: int, day: tuple[int, int, int] = DAY) -> None:
    when = datetime(*day, hour + 5, minute, 30, tzinfo=UTC)
    cast(FastAPI, client.app).dependency_overrides[agents_api.clock] = lambda: when


def scan(client: TestClient, symbols: list[str], **settings: Any) -> Any:
    r = client.post("/api/scan/orb", json={"symbols": symbols, "scan": {**ALL, **settings}})
    assert r.status_code == 200, r.text
    return r.json()


def states(body: Any) -> dict[tuple[str, str], str]:
    return {(r["symbol"], r["side"]): r["state"] for r in body["rows"]}


def test_the_four_states_through_the_day(e2e_client: TestClient) -> None:
    at(e2e_client, 9, 0)
    assert states(scan(e2e_client, ["AAPL"])) == {
        ("AAPL", "long"): "not_open",
        ("AAPL", "short"): "not_open",
    }
    at(e2e_client, 9, 40)  # 10 minutes into a 15-minute range
    assert set(states(scan(e2e_client, ["AAPL"])).values()) == {"forming"}

    at(e2e_client, 10, 30)
    body = scan(e2e_client, ["AAPL"])
    long, short = sorted(body["rows"], key=lambda r: r["side"])
    assert (long["state"], short["state"]) == ("waiting", "triggered")
    assert long["level"] == 24.91
    assert long["distance_pct"] > 0
    assert short["trigger_price"] < short["level"]  # a close below the range's low
    assert short["candidate"]  # a trigger passed stage 1
    assert 0 <= long["age_s"] < 300  # the last closed bar's age
    assert body["survivorship"].startswith("Today's listed symbols only")

    at(e2e_client, 15, 59)  # after the entry window's 15:30
    final = states(scan(e2e_client, ["AAPL"]))
    assert final == {("AAPL", "long"): "expired", ("AAPL", "short"): "triggered"}


def test_left_out_partial_and_the_ranking(e2e_client: TestClient) -> None:
    at(e2e_client, 10, 30)
    body = scan(e2e_client, ["AAPL", "MSFT", "SPX", "BTC-USD", "NOPE"], side="long")
    left = {x["symbol"]: x["reason"] for x in body["left_out"]}
    assert left["^GSPC"] == "not a US stock or ETF"
    assert left["BTC-USD"] == "not a US stock or ETF"
    assert "NOPE" in left
    assert [(r["symbol"], r["state"]) for r in body["rows"]] == [
        ("AAPL", "waiting"),
        ("MSFT", "no_data"),  # no 5m bars: the scan says it is partial
    ]
    assert body["no_data"] == 1
    assert body["rows"][0]["relative_volume"] > 0
    by_dollars = scan(e2e_client, ["MSFT", "AAPL"], side="long", rank="dollar_volume")
    assert by_dollars["rows"][0]["symbol"] == "AAPL"
    # Under the liquidity minimum (the e2e data's dollar volume is far below $1e12).
    thin = scan(e2e_client, ["AAPL"], side="long", min_dollar_volume=1e12)
    assert thin["rows"] == []
    assert thin["left_out"] == [{"symbol": "AAPL", "reason": "under the liquidity minimum"}]


def test_the_volume_multiple_delays_or_drops_the_trigger(e2e_client: TestClient) -> None:
    at(e2e_client, 15, 59)
    plain = next(r for r in scan(e2e_client, ["AAPL"], side="short")["rows"])
    loud = next(r for r in scan(e2e_client, ["AAPL"], side="short", volume_x=50)["rows"])
    assert plain["state"] == "triggered"
    assert loud["state"] == "expired"  # no bar near 50x the range's volume
    assert loud["volume_low"]  # it closed beyond, too quiet


# --- an early close -------------------------------------------------------------------------------


def _jpm_bars(path: Path) -> None:
    """JPM's 5m bars of 2025-11-24 to 2025-11-28 (Thanksgiving's Friday closes at 13:00): flat at
    100 inside 99.5-100.5, and on the 28th a close of 101 at 12:40, after the window's 12:30."""
    _, opens, closes = nyse_hours()
    lines = ["time,open,high,low,close,volume"]
    first = datetime(2025, 11, 24, tzinfo=UTC).timestamp()
    last = datetime(2025, 11, 29, tzinfo=UTC).timestamp()
    breakout = datetime(2025, 11, 28, 17, 40, tzinfo=UTC).timestamp()  # 12:40 in New York
    for o, c in zip(opens, closes, strict=True):
        if not first <= o < last:
            continue
        for t in range(int(o), int(c), 300):
            close = 101.0 if t == breakout else 100.0
            stamp = datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            lines.append(f"{stamp},100,{max(close, 100.5)},99.5,{close},50000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def short_day(tmp_path: Path) -> Iterator[TestClient]:
    data = tmp_path / "e2e"
    shutil.copytree(E2E_DATA, data, ignore=shutil.ignore_patterns("__pycache__"))
    _jpm_bars(data / "5m" / "JPM.csv")
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=data / "universe.toml",
        fixtures_dir=data,
    )
    with TestClient(create_app(settings)) as client:
        yield client


def test_an_early_close_ends_the_window_at_1230(short_day: TestClient) -> None:
    at(short_day, 12, 0, (2025, 11, 28))
    body = scan(short_day, ["JPM"], side="long", rank_days=2)
    assert datetime.fromtimestamp(body["window_end"], UTC).hour == 17  # 12:30 in New York
    assert body["rows"][0]["state"] == "waiting"
    at(short_day, 12, 45, (2025, 11, 28))  # the 12:40 bar closed above the range, too late
    late = scan(short_day, ["JPM"], side="long", rank_days=2)["rows"][0]
    assert late["state"] == "expired"
    assert late["last"] == 101.0
    assert late["trigger_time"] is None


def test_a_window_that_ends_before_it_starts_is_refused(e2e_client: TestClient) -> None:
    """DT16's open table: the scan's entry window is validated (by ``CheckSettings``), a 422."""
    r = e2e_client.post(
        "/api/scan/orb",
        json={"symbols": ["AAPL"], "check": {"window_start": "15:30", "window_end": "09:45"}},
    )
    assert r.status_code == 422
    assert "the entry window must start before it ends" in r.text
