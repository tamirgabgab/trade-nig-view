"""The compute response says why an indicator against a benchmark has no line."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.indicators import benchmark_note
from app.data.bar_service import BarService
from app.errors import ChartLabError, DataUnavailableError, IntervalUnavailableError
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, Interval

AGAINST = [i for i, spec in CATALOG.items() if spec.with_peers is not None]


def compute(client: TestClient, symbol: str, indicator: str = "beta_vs", **body: Any) -> Any:
    params = {"benchmark": body.pop("benchmark", "auto")}
    asked = {"symbol": symbol, "id": indicator, "params": params, **body}
    response = client.post("/api/indicators/compute", json=asked)
    assert response.status_code == 200, response.text
    return response.json()


def empty(answer: Any) -> bool:
    return all(v is None for values in answer["outputs"].values() for v in values)


@pytest.mark.parametrize("indicator", AGAINST)
def test_no_automatic_benchmark(e2e_client: TestClient, indicator: str) -> None:
    what = "sector ETF" if indicator == "residual_mr" else "benchmark"
    answer = compute(e2e_client, "TEVA.TA", indicator)
    assert empty(answer)
    # A reason that lasts: `note`, as no volume is (the alert form leaves the indicator out).
    assert answer["note"] == f"No automatic {what} for TEVA.TA: choose one"
    assert answer["benchmark_note"] is None
    answer = compute(e2e_client, "AAPL", indicator)
    assert (answer["note"], answer["benchmark_note"]) == (None, None)


def test_a_benchmark_with_no_bars(e2e_client: TestClient) -> None:
    answer = compute(e2e_client, "AAPL", benchmark="QQQ")
    assert empty(answer)
    assert answer["benchmark_note"] == "1D bars of QQQ could not be loaded"
    # It has daily bars and no source of 5m ones; named as in the settings (SPX is ^GSPC).
    answer = compute(e2e_client, "AAPL", benchmark="^GSPC", interval="5m")
    assert empty(answer)
    assert answer["benchmark_note"] == "5m bars of SPX could not be loaded"
    assert compute(e2e_client, "AAPL", benchmark="^GSPC")["benchmark_note"] is None


def test_a_benchmark_whose_bars_are_at_other_times(e2e_client: TestClient) -> None:
    # A stock's hours start at half past, a coin's on the hour.
    answer = compute(e2e_client, "AAPL", benchmark="BTC-USD", interval="1h")
    assert empty(answer)
    assert answer["benchmark_note"] == "Too few bars in a row shared with BTC"
    daily = compute(e2e_client, "AAPL", benchmark="BTC-USD")
    assert not empty(daily)
    assert daily["benchmark_note"] is None


def test_on_a_longer_interval(e2e_client: TestClient) -> None:
    def daily_on_hours(symbol: str, benchmark: str) -> Any:
        return compute(
            e2e_client, symbol, benchmark=benchmark, interval="1h", indicator_interval="1D"
        )

    assert daily_on_hours("BTC-USD", "auto")["note"] == "No automatic benchmark for BTC: choose one"
    assert daily_on_hours("AAPL", "QQQ")["benchmark_note"] == "1D bars of QQQ could not be loaded"
    assert daily_on_hours("AAPL", "SPY")["benchmark_note"] is None


@pytest.mark.parametrize("higher", [{}, {"interval": "1h", "indicator_interval": "1D"}])
def test_a_benchmark_that_failed_to_load_is_asked_once(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch, higher: dict[str, str]
) -> None:
    asked: list[str] = []
    get_bars = BarService.get_bars

    def paused(self: BarService, symbol: str, *args: Any, **kwargs: Any) -> Any:
        if symbol != "AAPL":
            asked.append(symbol)
            raise DataUnavailableError("Yahoo is paused after repeated failures")
        return get_bars(self, symbol, *args, **kwargs)

    monkeypatch.setattr(BarService, "get_bars", paused)
    answer = compute(e2e_client, "AAPL", benchmark="SPY", **higher)
    assert empty(answer)
    assert answer["benchmark_note"] == "1D bars of SPY could not be loaded"
    assert asked == ["SPY"]


def bars(time: np.ndarray[Any, np.dtype[np.int64]]) -> BarFrame:
    close = np.ones(len(time))
    return BarFrame(time, close, close, close, close, close, close)


def note(read: dict[str, BarFrame | ChartLabError], frame: BarFrame, **more: Any) -> str | None:
    interval, extended = more.get("interval", Interval.MIN15), more.get("extended", False)
    drawn = {"beta": np.full(len(frame), more.get("value", np.nan))}
    spec, params = CATALOG["beta_vs"], {"benchmark": "SPY", "length": 60}
    return benchmark_note(
        spec,
        params,
        frame,
        interval,
        read,
        drawn,
        since=more.get("since", 0),
        extended=extended,
    )


def test_windows_that_always_cross_the_night() -> None:
    # Five days of a coin; the stock has 26 of each day's 96 bars, never 61 in a row.
    coin = np.arange(5 * 96, dtype=np.int64) * 900
    stock = coin[(coin % 86_400 >= 14 * 3600) & (coin % 86_400 < 14 * 3600 + 26 * 900)]
    assert note({"SPY": bars(stock)}, bars(coin)) == "Too few bars in a row shared with SPY"
    assert note({"SPY": bars(stock)}, bars(coin), value=1.0) is None
    assert note({"SPY": bars(coin[:60])}, bars(coin)) == "Too few bars in a row shared with SPY"
    # Enough of them: empty for another reason, which the note does not guess.
    assert note({"SPY": bars(coin[:61])}, bars(coin)) is None
    # A coin with fewer bars than the window itself: empty as any indicator is there.
    assert note({"SPY": bars(coin[:9])}, bars(coin[:60])) is None


def test_a_drawn_window_with_no_shared_bar() -> None:
    # A long weekend on screen: Friday's run is in the bars before it, for the warm-up.
    coin = np.arange(400, dtype=np.int64) * 900
    read: dict[str, BarFrame | ChartLabError] = {"SPY": bars(coin[:100])}
    assert note(read, bars(coin), since=150) == "Too few bars in a row shared with SPY"
    assert note(read, bars(coin), since=50) is None
    assert note(read, bars(coin), since=400) is None  # nothing on screen


def test_daily_bars_need_not_be_in_a_row() -> None:
    days = np.arange(130, dtype=np.int64) * 86_400
    daily = {"interval": Interval.D1}
    assert note({"SPY": bars(days[::2])}, bars(days), **daily) is None
    assert note({"SPY": bars(days[:60])}, bars(days), **daily) == "Too few bars shared with SPY"


def test_extended_hours_the_benchmark_does_not_have() -> None:
    read: dict[str, BarFrame | ChartLabError] = {"^GSPC": IntervalUnavailableError("no")}
    frame = bars(np.arange(3, dtype=np.int64) * 900)
    said = note(read, frame, extended=True)
    assert said == "15m extended-hours bars of SPX could not be loaded"


def test_a_weekend_on_a_longer_interval(e2e_client: TestClient) -> None:
    def daily_on_hours(start: str, end: str) -> Any:
        window = [int(np.datetime64(t, "s").astype(np.int64)) for t in (start, end)]
        return compute(
            e2e_client,
            "BTC-USD",
            benchmark="SPY",
            interval="1h",
            indicator_interval="1D",
            start=window[0],
            end=window[1],
        )

    # The hours of a day read the bar of the day before: SPY has none on a Saturday or a Sunday
    # (Monday's own is not read yet).
    for start, end in (("15T02", "15T20"), ("16T02", "16T20"), ("15T02", "16T20")):
        weekend = daily_on_hours(f"2026-11-{start}:00", f"2026-11-{end}:00")
        assert empty(weekend)
        assert weekend["benchmark_note"] == "Too few bars shared with SPY"
    saturday = daily_on_hours("2026-11-14T02:00", "2026-11-14T20:00")
    assert not empty(saturday)
    assert saturday["benchmark_note"] is None
