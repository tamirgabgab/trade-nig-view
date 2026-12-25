"""``GET /api/wall`` (WV4): one request for many small charts. Its change is the period return of
``/sectors/returns``, by the same data; the formulas are checked on a hand-made history."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.wall import MAX_POINTS, wall_chart
from app.models.bars import BarFrame, FloatArray, date_to_ts

Row = dict[str, Any]
LAST = date(2026, 11, 20)


def wall(client: TestClient, **params: str) -> list[Row]:
    response = client.get("/api/wall", params=params)
    assert response.status_code == 200, response.text
    body: list[Row] = response.json()
    return body


def frame(close: FloatArray, adj: FloatArray | None = None) -> BarFrame:
    """A bar a calendar day up to ``LAST``, each 1 above and below its close."""
    n = len(close)
    first = date_to_ts(LAST - timedelta(days=n - 1))
    return BarFrame(
        time=np.arange(n, dtype=np.int64) * 86_400 + first,
        open=close - 0.5,
        high=close + 1.0,
        low=close - 1.0,
        close=close,
        adj_close=close if adj is None else adj,
        volume=np.ones(n),
    )


def test_the_change_is_the_period_return_of_sectors(e2e_client: TestClient) -> None:
    theirs = e2e_client.get("/api/sectors/returns", params={"basis": "total"}).json()
    rows = {m["symbol"]: m["returns"] for g in theirs["groups"] for m in g["members"]}
    assert rows
    for period in ("1M", "3M", "1Y"):
        for chart in wall(e2e_client, symbols=",".join(rows), range=period):
            assert chart["change"] == pytest.approx(rows[chart["symbol"]][period], rel=1e-12)


def test_the_drawing_ends_at_the_quote_and_the_change_is_between_its_ends(
    e2e_client: TestClient,
) -> None:
    [quote] = e2e_client.get("/api/quotes", params={"symbols": "AAPL"}).json()
    [line] = wall(e2e_client, symbols="AAPL")
    assert line["candles"] == []
    assert line["closes"][-1] == pytest.approx(quote["last"], rel=1e-12)
    assert line["closes"][0] == line["base"]
    assert line["change"] == pytest.approx(line["closes"][-1] / line["closes"][0] - 1, rel=1e-12)
    [candles] = wall(e2e_client, symbols="AAPL", range="1M")
    assert candles["closes"] == []
    assert candles["candles"][-1][3] == pytest.approx(quote["last"], rel=1e-12)
    assert candles["low"] == min(low for _, _, low, _ in candles["candles"])
    assert candles["high"] == max(high for _, high, _, _ in candles["candles"])


def test_the_symbols_come_in_the_order_asked_and_an_unknown_one_says_so(
    e2e_client: TestClient,
) -> None:
    body = wall(e2e_client, symbols="MSFT, NOPE,AAPL")
    assert [c["symbol"] for c in body] == ["MSFT", "NOPE", "AAPL"]
    assert [c["error"] for c in body] == [None, "unknown symbol", None]
    assert e2e_client.get("/api/wall", params={"symbols": "AAPL", "range": "2D"}).status_code == 422


def test_without_points_the_numbers_are_the_same(e2e_client: TestClient) -> None:
    for period in ("1M", "5Y"):
        [full] = wall(e2e_client, symbols="AAPL", range=period)
        [bare] = wall(e2e_client, symbols="AAPL", range=period, points="false")
        assert bare == {**full, "closes": [], "candles": []}


def test_dividends_are_in_the_change_and_the_drawing_ends_at_the_price() -> None:
    # Flat at 100, and a dividend of 10% paid 5 days before the end; the provider's adjusted
    # close is of another day's download (a last factor that is not 1).
    n = 60
    adj = np.full(n, 100.0) * 0.98
    adj[: n - 5] *= 0.9
    chart = wall_chart("X", frame(np.full(n, 100.0), adj), "1M", points=True)
    assert chart.change == pytest.approx(1 / 0.9 - 1, rel=1e-12)
    assert chart.base == pytest.approx(90.0, rel=1e-12)
    assert chart.candles[-1] == pytest.approx((99.5, 101.0, 99.0, 100.0), rel=1e-12)
    # One month back from 20 November is 20 October: 32 bars with both ends.
    assert len(chart.candles) == 32


def test_a_history_inside_the_range_has_no_change_and_says_from_when() -> None:
    chart = wall_chart("X", frame(np.arange(100.0, 130.0)), "6M", points=True)
    assert (chart.change, chart.since) == (None, "2026-10-22")
    assert len(chart.closes) == 30


def test_a_price_that_is_not_positive_has_no_change() -> None:
    close = np.linspace(-5.0, 5.0, 400)
    close[200] = 0.0
    chart = wall_chart("X", frame(close), "1Y", points=True)
    assert chart.change is None
    assert (chart.low, chart.high) == (pytest.approx(close[-366]), 5.0)
    # A spread of 5 whose first leg paid dividends: only its adjusted closes are below zero.
    flat = np.full(400, 5.0)
    chart = wall_chart("X", frame(flat, np.linspace(-15.0, 5.0, 400)), "1Y", points=True)
    assert (chart.change, chart.low, chart.high) == (None, 5.0, 5.0)


def test_a_long_line_keeps_its_ends_and_its_extremes() -> None:
    close = np.linspace(100.0, 200.0, 2000)
    close[-6], close[-13] = 500.0, 5.0  # not two of the closes kept
    chart = wall_chart("X", frame(close), "5Y", points=True)
    assert len(chart.closes) <= MAX_POINTS + 3
    assert (chart.closes[0], chart.closes[-1]) == (chart.base, 200.0)
    assert (chart.low, chart.high) == (min(chart.closes), max(chart.closes)) == (5.0, 500.0)
