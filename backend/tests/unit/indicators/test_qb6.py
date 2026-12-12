"""QB6's indicators (ADR 0152) on hand-computed vectors, and their params and benchmark rules."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.indicators.benchmark import auto_benchmark, for_symbol, peers
from app.indicators.catalog import CATALOG
from app.indicators.registry import InvalidParamsError, resolve_params
from app.models.bars import BarFrame
from app.models.symbols import SymbolInfo

NAN = math.nan
DAY = 86_400


def frame(
    high: list[float],
    low: list[float],
    close: list[float],
    volume: list[float] | None = None,
    time: list[int] | None = None,
) -> BarFrame:
    n = len(close)
    return BarFrame.from_columns(
        time=time if time is not None else [DAY * (19_000 + i) for i in range(n)],
        open=close,
        high=high,
        low=low,
        close=close,
        volume=volume if volume is not None else [1.0] * n,
    )


def closes(c: list[float], volume: list[float] | None = None) -> BarFrame:
    return frame(c, c, c, volume)


def same(actual: np.ndarray, want: list[float]) -> None:
    np.testing.assert_allclose(actual, want, rtol=1e-12, atol=1e-12, equal_nan=True)


def test_adx_by_hand() -> None:
    """Lengths 1: every RMA is its input. Bar 1: up 2 beats down -1, TR 2.5 -> +DI 80, -DI 0,
    ADX 100; bar 2: down 1 -> -DI 50; bar 3: up 1 and down 1 tie -> both 0, DX 0, ADX 0."""
    f = frame([10, 12, 11, 12], [9, 10, 9, 8], [9.5, 11, 10, 10])
    out = CATALOG["adx"].run(f, {"di_length": 1, "adx_length": 1})
    same(out["plus_di"], [NAN, 80, 0, 0])
    same(out["minus_di"], [NAN, 0, 50, 0])
    same(out["adx"], [NAN, 100, 100, 0])


def test_adx_keeps_the_last_di_over_flat_bars() -> None:
    """A bar with no true range (flat at the close before) keeps the last DIs (Pine's fixnan)."""
    f = frame([10, 12, 11], [9, 10, 11], [9.5, 11, 11])
    out = CATALOG["adx"].run(f, {"di_length": 1, "adx_length": 1})
    same(out["plus_di"], [NAN, 80, 80])
    same(out["minus_di"], [NAN, 0, 0])
    flat = frame([10, 10, 10], [10, 10, 10], [10, 10, 10])
    out = CATALOG["adx"].run(flat, {"di_length": 1, "adx_length": 1})
    assert np.isnan(out["plus_di"]).all()  # never a value to keep


def test_supertrend_by_hand() -> None:
    """ATR 1 (the true range), factor 1, on closes. Bar 0 has no close before it, so its upper
    band stays at Pine's nz 0; bar 1 is down at its upper band 12; bar 2 closes 14.5 above it (up,
    at its lower band 9.5); bar 3 closes 8.5 under 9.5 (down, at its upper band 8.5 + 6.5)."""
    f = frame([11, 11, 15, 10], [9, 9, 13, 8], [10, 10, 14.5, 8.5])
    out = CATALOG["supertrend"].run(f, {"atr_length": 1, "factor": 1.0, "source": "close"})
    same(out["up"], [NAN, NAN, 9.5, NAN])
    same(out["down"], [0, 12, NAN, 15])


def test_keltner_by_hand() -> None:
    """Length 1 (basis = close), true-range bands x1, BB of 1 bar (no spread): a squeeze
    wherever the bar has a range; a flat bar is no squeeze (strictly inside)."""
    f = frame([11, 12, 11], [9, 10, 11], [10, 11, 11])
    params = {"length": 1, "mult": 1.0, "bands_style": "tr", "bb_length": 1, "bb_mult": 2.0}
    out = CATALOG["keltner"].run(f, params)
    same(out["basis"], [10, 11, 11])
    same(out["upper"], [12, 13, 11])
    same(out["lower"], [8, 9, 11])
    same(out["squeeze"], [1, 1, 0])
    off = CATALOG["keltner"].run(f, {**params, "squeeze": False})
    assert np.isnan(off["squeeze"]).all()


def test_momentum_and_high_by_hand() -> None:
    out = CATALOG["momentum_12_1"].run(closes([100, 110, 121, 133.1]), {"length": 3, "skip": 1})
    same(out["momentum"], [NAN, NAN, NAN, 121 / 100 - 1])
    high = CATALOG["high_52w"].run(closes([10, 20, 15, 0]), {"length": 2})
    same(high["ratio"], [NAN, 1, 0.75, 0])
    f = frame([12, 25, 16], [9, 18, 14], [10, 20, 15])
    by_highs = CATALOG["high_52w"].run(f, {"length": 2, "basis": "high"})
    same(by_highs["ratio"], [NAN, 20 / 25, 15 / 25])


def test_rvol_on_daily_bars_by_hand() -> None:
    out = CATALOG["rvol"].run(closes([1, 1, 1, 1, 1], [10, 20, 30, 60, 0]), {"length": 2})
    same(out["rvol"], [NAN, NAN, 2, 60 / 25, 0])
    zero = CATALOG["rvol"].run(closes([1, 1, 1], [0, 0, 5]), {"length": 2})
    same(zero["rvol"], [NAN, NAN, NAN])  # no usual volume to compare with


def test_rvol_compares_the_same_time_of_day() -> None:
    """Two bars a session (14:30 and 15:30 UTC) on three days: the third day's bars against the
    same hour of the two days before, not against the bar before them."""
    times = [DAY * d + h for d in (20_000, 20_001, 20_002) for h in (52_200, 55_800)]
    f = frame([1.0] * 6, [1.0] * 6, [1.0] * 6, [100, 50, 300, 150, 400, 50], times)
    f = f.with_session(np.array([t // DAY for t in times], dtype=np.int64))
    out = CATALOG["rvol"].run(f, {"length": 2, "zone": "UTC"})
    same(out["rvol"], [NAN, NAN, NAN, NAN, 400 / 200, 50 / 100])


def test_rvol_follows_the_exchange_clock_across_daylight_saving() -> None:
    """09:30 New York is 14:30 UTC in winter and 13:30 UTC in summer: by the exchange's clock the
    two opens are the same slot."""
    winter, summer = 1_709_217_000, 1_710_768_600  # 2024-02-29 and 2024-03-18, 09:30 New York
    times = [winter, winter + DAY, summer]
    f = frame([1.0] * 3, [1.0] * 3, [1.0] * 3, [10, 30, 40], times)
    f = f.with_session(np.array([t // DAY for t in times], dtype=np.int64))
    by_exchange = CATALOG["rvol"].run(f, {"length": 2, "zone": "America/New_York"})["rvol"]
    same(by_exchange, [NAN, NAN, 2.0])
    by_utc = CATALOG["rvol"].run(f, {"length": 2, "zone": "UTC"})["rvol"]
    assert np.isnan(by_utc).all()


def test_avwap_by_hand() -> None:
    f = closes([10, 20, 30, 40], [1, 1, 2, 0])
    anchor = int(f.time[1])
    out = CATALOG["avwap"].run(f, {"anchor": anchor})["vwap"]
    same(out, [NAN, 20, 80 / 3, 80 / 3])
    assert np.isnan(CATALOG["avwap"].run(f, {"anchor": 0})["vwap"]).all()  # not placed yet
    before = CATALOG["avwap"].run(f, {"anchor": int(f.time[0]) - DAY})["vwap"]
    assert np.isnan(before).all()  # its sums cannot be known


def test_avwap_anchor_on_another_interval() -> None:
    """An intraday anchor on daily bars starts at its day; a day on intraday bars starts at that
    day's session, not at the evening bars of the session before that open after midnight UTC."""
    daily = closes([10, 20, 30], [1, 1, 1])
    noon = int(daily.time[1]) + 14 * 3600
    same(CATALOG["avwap"].run(daily, {"anchor": noon})["vwap"], [NAN, 20, 25])
    d = 20_000
    times = [DAY * d + 50_000, DAY * (d + 1) + 600, DAY * (d + 1) + 50_000]
    sessions = np.array([d, d, d + 1], dtype=np.int64)  # bar 1: last session's evening
    hourly = frame([1, 2, 4], [1, 2, 4], [1, 2, 4], [1, 1, 1], times).with_session(sessions)
    same(CATALOG["avwap"].run(hourly, {"anchor": DAY * (d + 1)})["vwap"], [NAN, NAN, 4])
    between = CATALOG["avwap"].run(hourly, {"anchor": times[0] + 1})["vwap"]
    same(between, [NAN, 2, 3])  # the first bar at or after it


def test_time_params_are_whole_seconds() -> None:
    spec = CATALOG["avwap"]
    assert resolve_params(spec, {"anchor": 1_700_000_000.0})["anchor"] == 1_700_000_000
    for bad in (-1, 1.5, "2024-01-02", True):
        with pytest.raises(InvalidParamsError):
            resolve_params(spec, {"anchor": bad})


def _info(symbol: str, kind: str, currency: str, sector: str | None = None) -> SymbolInfo:
    return SymbolInfo.model_validate(
        {
            "symbol": symbol,
            "display": symbol,
            "name": symbol,
            "exchange": "X",
            "type": kind,
            "group": "G",
            "currency": currency,
            "sector": sector,
        }
    )


@pytest.mark.parametrize(
    ("info", "want"),
    [
        (_info("AAPL", "stock", "USD", "Information Technology"), "XLK"),
        (_info("JPM", "stock", "USD", "Financials"), "XLF"),
        (_info("QQQ", "etf", "USD"), "SPY"),
        (_info("SPY", "etf", "USD"), None),  # never against itself
        (_info("^GSPC", "index", "USD"), "SPY"),
        (_info("BTC-USD", "crypto", "USD"), None),
        (_info("TEVA.TA", "stock", "ILS", "Health Care"), None),
    ],
)
def test_auto_benchmark(info: SymbolInfo, want: str | None) -> None:
    assert auto_benchmark(info) == want
    bound = for_symbol({"benchmark": "auto"}, info)
    assert bound["benchmark"] == (want or "auto")
    assert peers(bound) == (() if want is None else (want,))
    assert for_symbol({"benchmark": "XLE"}, info)["benchmark"] == "XLE"  # a choice stays


def test_benchmark_choices_are_the_universe() -> None:
    options = CATALOG["beta_vs"].params[0].options
    assert options[0] == "auto"
    assert {"SPY", "XLK", "XLF", "QQQ"} <= set(options)


def _log_closes(steps: list[float]) -> list[float]:
    return [100 * math.exp(sum(steps[:i])) for i in range(len(steps) + 1)]


def test_beta_correlation_and_rs_by_hand() -> None:
    """A stock whose log return is twice the benchmark's every bar: beta 2, correlation 1."""
    m = [0.01, -0.02, 0.03, 0.005]
    bench, stock = closes(_log_closes(m)), closes(_log_closes([2 * v for v in m]))
    peer = {"SPY": bench}
    params = {"benchmark": "SPY", "length": 3}
    beta = CATALOG["beta_vs"].run(stock, params, peers=peer)["beta"]
    corr = CATALOG["corr_vs"].run(stock, params, peers=peer)["corr"]
    np.testing.assert_allclose(beta, [NAN, NAN, NAN, 2, 2], rtol=1e-9, equal_nan=True)
    np.testing.assert_allclose(corr, [NAN, NAN, NAN, 1, 1], rtol=1e-9, equal_nan=True)
    p, b = closes([10, 20, 40]), closes([5, 5, 5])
    rs = CATALOG["rel_strength"]
    same(rs.run(p, {"benchmark": "SPY"}, peers={"SPY": b})["ratio"], [2, 4, 8])
    slope = rs.run(p, {"benchmark": "SPY", "show": "slope", "slope_length": 2}, peers={"SPY": b})
    same(slope["slope"], [NAN, 1, 1])  # the ratio doubles a bar
    assert np.isnan(slope["ratio"]).all()


def test_without_the_benchmark_bars_nothing_is_made_up() -> None:
    stock = closes([10, 11, 12, 13])
    for name in ("beta_vs", "corr_vs", "rel_strength"):
        spec = CATALOG[name]
        for out in (
            spec.run(stock, {"benchmark": "SPY"}),
            spec.run(stock, {"benchmark": "SPY"}, peers={}),
            spec.run(stock, {}, peers={"SPY": stock}),  # "auto" not bound to a symbol
        ):
            assert all(np.isnan(v).all() for v in out.values()), name


def test_benchmark_missing_on_a_day_is_a_gap_not_a_fill() -> None:
    stock = closes([10, 11, 12, 13])
    bench = stock.take(np.array([0, 1, 3]))  # no bar on day 2
    ratio = CATALOG["rel_strength"].run(stock, {"benchmark": "SPY"}, peers={"SPY": bench})
    same(ratio["ratio"], [1, 1, NAN, 1])
