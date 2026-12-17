"""A Tel Aviv fund's gaps through the whole chain (AB4, ADR 0178): a day Yahoo has no price for
is a day with no bar in the cache, the 1W and 1M bars, an indicator and a backtest, and the data
card counts it. The bars are the recorded ones (``tests/fixtures/tase_funds``), read in shekels
and validated by the Yahoo provider as the app reads them, then served offline."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.data.providers.fixtures import fixture_filename, write_fixture
from app.data.trading_calendar import unpriced_days
from app.data.validate import validate_bars
from app.main import create_app
from app.models.bars import SECONDS_PER_DAY, ts_to_iso_dates
from tests.api.test_strategies import SMA_CROSS
from tests.conftest import IsolatedSettings
from tests.unit.data.test_tase_funds import funds, provider, xtae

SYMBOL = "HRL-F4.TA"  # Tel-Bond 60: many days dropped (an open outside the range) or unpriced
INFO = next(f for f in funds() if f.symbol == SYMBOL)
DAILY, _ = validate_bars(
    provider(SYMBOL).fetch_daily(INFO, date(2025, 12, 1), date(2026, 10, 9)), symbol=SYMBOL
)
DAYS = ts_to_iso_dates(DAILY.time)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    write_fixture(tmp_path / "fixtures" / "daily" / fixture_filename(SYMBOL), DAILY)
    fields = INFO.model_dump(
        exclude_none=True,
        include={
            "symbol",
            "display",
            "name",
            "type",
            "group",
            "exchange",
            "currency",
            "timezone",
            "cash_hours",
            "friday_hours",
        },
    )
    toml = "[[symbols]]\n" + "".join(f'{k} = "{v}"\n' for k, v in fields.items())
    (tmp_path / "universe.toml").write_text(toml, encoding="utf-8")
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=tmp_path / "universe.toml",
        fixtures_dir=tmp_path / "fixtures",
    )
    with TestClient(create_app(settings)) as api:
        yield api


def bars(client: TestClient, interval: str) -> list[dict[str, Any]]:
    r = client.get("/api/bars", params={"symbol": SYMBOL, "interval": interval})
    assert r.status_code == 200, r.text
    return r.json()["bars"]


def test_the_recording_has_gaps_on_open_days() -> None:
    opened, unpriced = unpriced_days(xtae(INFO), DAILY.time // SECONDS_PER_DAY)
    assert unpriced > 50
    assert opened == len(DAYS) + unpriced


def test_the_cache_serves_only_the_priced_days(client: TestClient) -> None:
    daily = bars(client, "1D")
    assert [b["time"] for b in daily] == DAYS  # no day added, none repeated
    np.testing.assert_allclose([b["close"] for b in daily], DAILY.close, rtol=1e-12)
    assert "2026-01-04" not in DAYS  # an open Sunday Yahoo has no bar of


@pytest.mark.parametrize("interval", ["1W", "1M"])
def test_a_week_and_a_month_hold_only_their_priced_days(client: TestClient, interval: str) -> None:
    def period(day: str) -> tuple[int, int]:
        d = date.fromisoformat(day)
        return d.isocalendar()[:2] if interval == "1W" else (d.year, d.month)

    held: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, day in enumerate(DAYS):
        held[period(day)].append(i)
    out = bars(client, interval)
    assert [b["time"] for b in out] == [DAYS[v[0]] for v in held.values()]  # first priced day
    for b, rows in zip(out, held.values(), strict=True):
        assert b["volume"] == pytest.approx(DAILY.volume[rows].sum(), rel=1e-12)
        assert b["close"] == pytest.approx(DAILY.close[rows[-1]], rel=1e-12)
        assert b["high"] == pytest.approx(DAILY.high[rows].max(), rel=1e-12)


def test_an_indicator_reads_the_priced_days_only(client: TestClient) -> None:
    body = {"id": "sma", "symbol": SYMBOL, "interval": "1D", "params": {"length": 3}}
    r = client.post("/api/indicators/compute", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["time"] == DAYS
    sma = np.array([np.nan if v is None else v for v in out["outputs"]["ma"]])
    want = np.convolve(DAILY.close, np.ones(3) / 3, mode="valid")  # the last three bars, no fill
    np.testing.assert_allclose(sma[2:], want, rtol=1e-12)
    assert np.isnan(sma[:2]).all()


def test_a_backtest_runs_on_the_priced_days_only(client: TestClient) -> None:
    r = client.post("/api/backtest", json={"symbol": SYMBOL, "strategy": SMA_CROSS})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["bars"] == len(DAYS)
    assert set(body["time"]) <= set(DAYS)
    for trade in body["trades"]:
        assert trade["entry_time"] in DAYS


def test_the_data_card_counts_the_unpriced_days(client: TestClient) -> None:
    bars(client, "1D")
    body = client.get("/api/data-quality", params={"symbol": SYMBOL}).json()
    daily = next(s for s in body["series"] if s["series"] == "1D")
    opened, unpriced = unpriced_days(xtae(INFO), DAILY.time // SECONDS_PER_DAY)
    assert (daily["open_days"], daily["unpriced_days"]) == (opened, unpriced)
    assert daily["bars"] == opened - unpriced
