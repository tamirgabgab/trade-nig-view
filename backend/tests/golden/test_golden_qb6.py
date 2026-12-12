"""Golden models vs QB6's indicators (ADR 0152): every bar of every golden data set (daily, and the
hourly fixtures for the session-aware ones), ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.golden.conftest import Row
from tests.golden.harness import REPO_ROOT, Comparison, compare, golden_frames, read_daily_csv
from tests.golden.models import golden_source
from tests.golden.qb6_models import (
    golden_align,
    golden_avwap,
    golden_beta_corr,
    golden_dmi,
    golden_high_52w,
    golden_keltner,
    golden_momentum,
    golden_rs,
    golden_rvol,
    golden_supertrend,
    wall_slot,
)
from tests.golden.test_golden_bands_oscillators import HOURLY, hourly_frame

FRAMES = golden_frames()
DATA = sorted(FRAMES)
DAILY = REPO_ROOT / "frontend" / "e2e" / "data" / "daily"
#: Symbols against their benchmarks (the e2e data's: a stock against its sector ETF and SPY).
PAIRS = [("AAPL", "XLK"), ("AAPL", "SPY"), ("JPM", "XLF"), ("MSFT", "SPY"), ("TA35.TA", "SPY")]


def _record(rows: list[Row], indicator: str, params: str, data: str, stats: Comparison) -> None:
    rows.append(
        {
            "check": "golden",
            "indicator": indicator,
            "params": params,
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )


def _hlc(frame: BarFrame) -> tuple[list[float], list[float], list[float]]:
    return frame.high.tolist(), frame.low.tolist(), frame.close.tolist()


@pytest.mark.parametrize(("di", "adx"), [(14, 14), (7, 21), (1, 1), (30, 5)])
@pytest.mark.parametrize("data", DATA)
def test_adx_matches_golden_model(di: int, adx: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["adx"].run(frame, {"di_length": di, "adx_length": adx})
    want = golden_dmi(*_hlc(frame), di, adx)
    for name in ("adx", "plus_di", "minus_di"):
        _record(scoreboard, f"adx.{name}", f"{di},{adx}", data, compare(ours[name], want[name]))


@pytest.mark.parametrize(
    ("n", "k", "source"), [(10, 3.0, "hl2"), (1, 1.0, "close"), (50, 0.5, "hlc3")]
)
@pytest.mark.parametrize("data", DATA)
def test_supertrend_matches_golden_model(
    n: int, k: float, source: str, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    ours = CATALOG["supertrend"].run(frame, {"atr_length": n, "factor": k, "source": source})
    h, lo, c = _hlc(frame)
    src = golden_source(source, frame.open.tolist(), h, lo, c)
    want = golden_supertrend(src, h, lo, c, n, k)
    for name in ("up", "down"):
        _record(scoreboard, f"supertrend.{name}", f"{n},{k}", data, compare(ours[name], want[name]))


@pytest.mark.parametrize(
    ("n", "mult", "atr_n", "bb_n", "bb_mult"),
    [(20, 2.0, 10, 20, 2.0), (20, 1.5, 20, 20, 2.0), (5, 1.0, 3, 30, 1.0)],
)
@pytest.mark.parametrize("data", DATA)
def test_keltner_matches_golden_model(
    n: int, mult: float, atr_n: int, bb_n: int, bb_mult: float, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    params = {
        "length": n,
        "mult": mult,
        "atr_length": atr_n,
        "bb_length": bb_n,
        "bb_mult": bb_mult,
    }
    ours = CATALOG["keltner"].run(frame, params)
    h, lo, c = _hlc(frame)
    want = golden_keltner(c, h, lo, c, n, mult, atr_n, bb_n, bb_mult)
    for name in ("upper", "basis", "lower", "squeeze"):
        _record(scoreboard, f"keltner.{name}", str(params), data, compare(ours[name], want[name]))


@pytest.mark.parametrize(("n", "s"), [(252, 21), (126, 0), (5, 2), (3, 10)])
@pytest.mark.parametrize("data", DATA)
def test_momentum_matches_golden_model(n: int, s: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["momentum_12_1"].run(frame, {"length": n, "skip": s})["momentum"]
    stats = compare(ours, golden_momentum(frame.close.tolist(), n, s))
    _record(scoreboard, "momentum_12_1", f"{n},{s}", data, stats)


@pytest.mark.parametrize(
    ("n", "basis"), [(252, "close"), (252, "high"), (1, "close"), (20, "high")]
)
@pytest.mark.parametrize("data", DATA)
def test_high_52w_matches_golden_model(
    n: int, basis: str, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    ours = CATALOG["high_52w"].run(frame, {"length": n, "basis": basis})["ratio"]
    peak_of = frame.high if basis == "high" else frame.close
    stats = compare(ours, golden_high_52w(frame.close.tolist(), peak_of.tolist(), n))
    _record(scoreboard, "high_52w", f"{n},{basis}", data, stats)


@pytest.mark.parametrize("n", [20, 1, 5])
@pytest.mark.parametrize("data", DATA)
def test_rvol_on_daily_bars_matches_golden_model(n: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["rvol"].run(frame, {"length": n})["rvol"]
    stats = compare(ours, golden_rvol(frame.volume.tolist(), [0] * len(frame), n))
    _record(scoreboard, "rvol", f"{n},daily", data, stats)


@pytest.mark.parametrize("zone", ["America/New_York", "UTC", "Asia/Jerusalem"])
@pytest.mark.parametrize("n", [20, 3])
@pytest.mark.parametrize("name", sorted(HOURLY))
def test_rvol_on_hourly_bars_matches_golden_model(
    zone: str, n: int, name: str, scoreboard: list[Row]
) -> None:
    """The slots by ``zoneinfo``, bar by bar (independent of the code's pandas conversion)."""
    frame = hourly_frame(HOURLY[name])
    ours = CATALOG["rvol"].run(frame, {"length": n, "zone": zone})["rvol"]
    slots = [wall_slot(int(t), zone) for t in frame.time]
    stats = compare(ours, golden_rvol(frame.volume.tolist(), slots, n))
    _record(scoreboard, "rvol", f"{n},{zone}", name, stats)


def _anchors(frame: BarFrame) -> list[int]:
    t = frame.time
    day = int(t[len(t) // 3]) // 86_400 * 86_400
    return [
        0,
        int(t[0]),
        int(t[len(t) // 2]),
        int(t[len(t) // 2]) + 1,  # between bars: the next one
        day,  # a day (placed on daily bars)
        int(t[0]) - 86_400 * 10,  # before the history: no line
        int(t[-1]) + 60,  # after the last bar: no line
    ]


@pytest.mark.parametrize("data", DATA)
def test_avwap_on_daily_bars_matches_golden_model(data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    h, lo, c = _hlc(frame)
    price = golden_source("hlc3", frame.open.tolist(), h, lo, c)
    for anchor in _anchors(frame):
        ours = CATALOG["avwap"].run(frame, {"anchor": anchor})["vwap"]
        want = golden_avwap(price, frame.volume.tolist(), frame.time.tolist(), None, anchor)
        _record(scoreboard, "avwap", str(anchor), data, compare(ours, want))


@pytest.mark.parametrize("name", sorted(HOURLY))
def test_avwap_on_hourly_bars_matches_golden_model(name: str, scoreboard: list[Row]) -> None:
    frame = hourly_frame(HOURLY[name])
    assert frame.session is not None
    h, lo, c = _hlc(frame)
    price = golden_source("hlc3", frame.open.tolist(), h, lo, c)
    for anchor in _anchors(frame):
        ours = CATALOG["avwap"].run(frame, {"anchor": anchor})["vwap"]
        want = golden_avwap(
            price, frame.volume.tolist(), frame.time.tolist(), frame.session.tolist(), anchor
        )
        _record(scoreboard, "avwap", str(anchor), name, compare(ours, want))


def _pair(symbol: str, bench: str) -> tuple[BarFrame, BarFrame]:
    return read_daily_csv(DAILY / f"{symbol}.csv"), read_daily_csv(DAILY / f"{bench}.csv")


@pytest.mark.parametrize("w", [60, 2, 252])
@pytest.mark.parametrize(("symbol", "bench"), PAIRS)
def test_beta_and_correlation_match_golden_model(
    w: int, symbol: str, bench: str, scoreboard: list[Row]
) -> None:
    """On the symbol's own bars, the benchmark's close where it has the day (TA35 trades on
    other days than SPY: those returns are missing, never filled)."""
    stock, other = _pair(symbol, bench)
    peers = {bench: other}
    params = {"benchmark": bench, "length": w}
    beta = CATALOG["beta_vs"].run(stock, params, peers=peers)["beta"]
    corr = CATALOG["corr_vs"].run(stock, params, peers=peers)["corr"]
    b = golden_align(stock.time.tolist(), other.time.tolist(), other.close.tolist())
    want_beta, want_corr = golden_beta_corr(stock.close.tolist(), b, w)
    _record(scoreboard, "beta_vs", str(w), f"{symbol}/{bench}", compare(beta, want_beta))
    _record(scoreboard, "corr_vs", str(w), f"{symbol}/{bench}", compare(corr, want_corr))


@pytest.mark.parametrize("w", [63, 2, 200])
@pytest.mark.parametrize(("symbol", "bench"), PAIRS)
def test_relative_strength_matches_golden_model(
    w: int, symbol: str, bench: str, scoreboard: list[Row]
) -> None:
    stock, other = _pair(symbol, bench)
    peers = {bench: other}
    b = golden_align(stock.time.tolist(), other.time.tolist(), other.close.tolist())
    want_ratio, want_slope = golden_rs(stock.close.tolist(), b, w)
    spec = CATALOG["rel_strength"]
    ratio = spec.run(stock, {"benchmark": bench, "slope_length": w}, peers=peers)["ratio"]
    slope = spec.run(stock, {"benchmark": bench, "slope_length": w, "show": "slope"}, peers=peers)[
        "slope"
    ]
    _record(
        scoreboard, "rel_strength.ratio", str(w), f"{symbol}/{bench}", compare(ratio, want_ratio)
    )
    _record(
        scoreboard, "rel_strength.slope", str(w), f"{symbol}/{bench}", compare(slope, want_slope)
    )
