"""Golden models vs XY5's and XY6's indicators (ADR 0177): every bar of every golden data set,
``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.indicators.ma import MA_TYPES
from app.indicators.mfi import mfi
from app.models.bars import BarFrame
from tests.golden.conftest import Row
from tests.golden.harness import Comparison, compare, golden_frames
from tests.golden.models import golden_ma_of, golden_source
from tests.golden.xy5_models import (
    golden_aroon,
    golden_cci,
    golden_ichimoku,
    golden_mfi,
    golden_psar,
    golden_roc,
    golden_willr,
)

FRAMES = golden_frames()
DATA = sorted(FRAMES)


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


def _ohlc(frame: BarFrame) -> tuple[list[float], list[float], list[float], list[float]]:
    return frame.open.tolist(), frame.high.tolist(), frame.low.tolist(), frame.close.tolist()


@pytest.mark.parametrize("lengths", [(9, 26, 52, 26), (1, 2, 3, 1), (20, 60, 120, 30)])
@pytest.mark.parametrize("data", DATA)
def test_ichimoku_matches_golden_model(
    lengths: tuple[int, int, int, int], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    conv, base, span_b, d = lengths
    params = {"conversion_length": conv, "base_length": base, "span_b_length": span_b}
    ours = CATALOG["ichimoku"].run(frame, {**params, "displacement": d})
    _o, h, lo, c = _ohlc(frame)
    want = golden_ichimoku(h, lo, c, conv, base, span_b, d)
    for name in ("tenkan", "kijun", "span_a", "span_b", "cloud_a", "cloud_b", "chikou"):
        stats = compare(ours[name], want[name])
        _record(scoreboard, f"ichimoku.{name}", ",".join(map(str, lengths)), data, stats)


@pytest.mark.parametrize("factors", [(0.02, 0.02, 0.2), (0.01, 0.005, 0.1), (0.1, 0.1, 0.5)])
@pytest.mark.parametrize("data", DATA)
def test_psar_matches_golden_model(
    factors: tuple[float, float, float], data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    start, inc, cap = factors
    ours = CATALOG["psar"].run(frame, {"start": start, "increment": inc, "maximum": cap})["sar"]
    _o, h, lo, c = _ohlc(frame)
    stats = compare(ours, golden_psar(h, lo, c, start, inc, cap))
    _record(scoreboard, "psar", ",".join(map(str, factors)), data, stats)


@pytest.mark.parametrize("length", [1, 14, 25, 100])
@pytest.mark.parametrize("data", DATA)
def test_aroon_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["aroon"].run(frame, {"length": length})
    want = golden_aroon(frame.high.tolist(), frame.low.tolist(), length)
    for name in ("up", "down"):
        _record(scoreboard, f"aroon.{name}", str(length), data, compare(ours[name], want[name]))


@pytest.mark.parametrize(("length", "source"), [(20, "hlc3"), (2, "close"), (100, "hl2")])
@pytest.mark.parametrize("data", DATA)
def test_cci_matches_golden_model(
    length: int, source: str, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    ours = CATALOG["cci"].run(frame, {"length": length, "source": source, "ma_type": "none"})
    stats = compare(ours["cci"], golden_cci(golden_source(source, *_ohlc(frame)), length))
    _record(scoreboard, "cci", f"{length},{source}", data, stats)


@pytest.mark.parametrize("ma_type", sorted(MA_TYPES))
def test_cci_smoothing_matches_golden_model(ma_type: str) -> None:
    frame = FRAMES["data/MSFT"]
    m = max(5, MA_TYPES[ma_type].min_length)
    ours = CATALOG["cci"].run(frame, {"ma_type": ma_type, "ma_length": m})
    cci = golden_cci(golden_source("hlc3", *_ohlc(frame)), 20)
    compare(ours["cci"], cci)
    want = golden_ma_of(ma_type, cci, m, frame.volume.tolist())
    if ma_type == "mcginley":
        # Looser, with a reason: McGinley's step divides by (x / M)^4, and on an oscillator that
        # crosses zero M passes near 0 (and falls back to the EMA below it), so a 1-ulp difference
        # in the EMA seed (numpy's vs the scalar loop's) grows to ~4e-9 relative. On a price
        # series (RSI's and the moving averages' tests) it holds at 1e-9.
        np.testing.assert_array_equal(np.isnan(ours["cci_ma"]), np.isnan(want))
        np.testing.assert_allclose(ours["cci_ma"], want, rtol=1e-7, atol=1e-9, equal_nan=True)
    else:
        compare(ours["cci_ma"], want)


@pytest.mark.parametrize("length", [1, 14, 50])
@pytest.mark.parametrize("data", DATA)
def test_mfi_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    frame = FRAMES[data]
    ours = CATALOG["mfi"].run(frame, {"length": length})["mfi"]
    _o, h, lo, c = _ohlc(frame)
    stats = compare(ours, golden_mfi(h, lo, c, frame.volume.tolist(), length))
    _record(scoreboard, "mfi", str(length), data, stats)


@pytest.mark.parametrize(("length", "source"), [(14, "close"), (1, "close"), (50, "hl2")])
@pytest.mark.parametrize("data", DATA)
def test_willr_matches_golden_model(
    length: int, source: str, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    ours = CATALOG["willr"].run(frame, {"length": length, "source": source})["percent_r"]
    x = golden_source(source, *_ohlc(frame))
    stats = compare(ours, golden_willr(frame.high.tolist(), frame.low.tolist(), x, length))
    _record(scoreboard, "willr", f"{length},{source}", data, stats)


@pytest.mark.parametrize(("length", "source"), [(9, "close"), (1, "close"), (200, "ohlc4")])
@pytest.mark.parametrize("data", DATA)
def test_roc_matches_golden_model(
    length: int, source: str, data: str, scoreboard: list[Row]
) -> None:
    frame = FRAMES[data]
    ours = CATALOG["roc"].run(frame, {"length": length, "source": source})["roc"]
    stats = compare(ours, golden_roc(golden_source(source, *_ohlc(frame)), length))
    _record(scoreboard, "roc", f"{length},{source}", data, stats)


def test_mfi_matches_golden_model_through_a_negative_typical_price() -> None:
    """A spread below zero (or CL=F on 2020-04-20): a negative flow is counted, as the docstring
    and Pine say, never a NaN where the golden model has a value."""
    close = [5.0, 3, 1, -1, -3, -2, -4, -1, 2, 1]
    n = len(close)
    frame = BarFrame.from_columns(
        time=[86_400 * (19_000 + i) for i in range(n)],
        open=close,
        high=close,
        low=close,
        close=close,
        volume=[1.0] * n,
    )
    ours = CATALOG["mfi"].run(frame, {"length": 3})["mfi"]
    want = golden_mfi(close, close, close, [1.0] * n, 3)
    np.testing.assert_allclose(ours, want, rtol=1e-9, atol=1e-12, equal_nan=True)
    assert not np.isnan(ours[4:]).any()


def test_mfi_is_nan_where_flows_cancel_and_never_made_up() -> None:
    """Flows of +2 and -2 in one window (a rise to 2, a fall to -2): 1 + up/down is 0, a NaN as
    Pine's division by 0, never an infinity; a NaN volume is a NaN, not 100."""
    close = [0.0, 2.0, -2.0, -2.0]
    n = len(close)
    frame = BarFrame.from_columns(
        time=[86_400 * (19_000 + i) for i in range(n)],
        open=close,
        high=close,
        low=close,
        close=close,
        volume=[1.0] * n,
    )
    out = CATALOG["mfi"].run(frame, {"length": 2})["mfi"]
    assert np.isnan(out[2])
    assert not np.isinf(out).any()
    rising = [1.0, 2.0, 3.0, 4.0]
    gap = BarFrame.from_columns(
        time=[86_400 * (19_000 + i) for i in range(4)],
        open=rising,
        high=rising,
        low=rising,
        close=rising,
        volume=[1.0, math.nan, 1.0, 1.0],
    )
    assert np.isnan(mfi(gap, 2)[2])
