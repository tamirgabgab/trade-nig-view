"""XY5 and XY6: every number in the seven indicator pages' worked examples, computed by the app's
own code. Each test names its page; a page that quotes a number this file does not check can
drift."""

from __future__ import annotations

import math

import numpy as np

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame

NAN = math.nan
DAY = 86_400


def _frame(
    high: list[float], low: list[float], close: list[float], volume: list[float] | None = None
) -> BarFrame:
    n = len(close)
    return BarFrame.from_columns(
        time=[DAY * (19_000 + i) for i in range(n)],
        open=close,
        high=high,
        low=low,
        close=close,
        volume=volume if volume is not None else [1.0] * n,
    )


def _closes(close: list[float], volume: list[float] | None = None) -> BarFrame:
    return _frame(close, close, close, volume)


def _same(actual: np.ndarray, want: list[float], digits: int | None = None) -> None:
    got = actual if digits is None else np.round(actual, digits)
    np.testing.assert_allclose(got, want, rtol=1e-12, atol=1e-12, equal_nan=True)


def test_ichimoku_md() -> None:
    f = _frame([10, 12, 11, 13], [8, 9, 10, 9], [9, 11, 10, 12])
    params = {"conversion_length": 1, "base_length": 2, "span_b_length": 3, "displacement": 2}
    out = CATALOG["ichimoku"].run(f, params)
    _same(out["tenkan"], [9, 10.5, 10.5, 11])
    _same(out["kijun"], [NAN, 10, 10.5, 11])
    _same(out["span_a"], [NAN, 10.25, 10.5, 11])
    _same(out["span_b"], [NAN, NAN, 10, 11])
    _same(out["cloud_a"], [NAN, NAN, 10.25, 10.5])
    _same(out["cloud_b"], [NAN, NAN, NAN, 10])


def test_parabolic_sar_md() -> None:
    f = _frame([10, 11, 12, 13, 12.5], [9, 10, 11, 12, 9], [9.5, 10.5, 11.5, 12.5, 9.2])
    _same(CATALOG["psar"].run(f, {})["sar"], [NAN, 9, 9, 9.12, 13])
    assert round(9.12 + 0.06 * (13 - 9.12), 4) == 9.3528  # the flip's unclamped value


def test_aroon_md() -> None:
    f = _frame([7, 9, 8, 8, 7], [5, 4, 4, 6, 7], [6, 5, 7, 7, 7])
    assert all(lo <= c <= hi for hi, lo, c in zip(f.high, f.low, f.close, strict=True))
    out = CATALOG["aroon"].run(f, {"length": 2})
    _same(out["up"], [NAN, NAN, 50, 0, 50])
    _same(out["down"], [NAN, NAN, 100, 50, 0])


def test_cci_md() -> None:
    f = _closes([1, 2, 3, 4, 8, 8])
    out = CATALOG["cci"].run(f, {"length": 3, "source": "close", "ma_type": "none"})["cci"]
    _same(out, [NAN, NAN, 100, 100, 100, 50])
    std = CATALOG["cci"].run(_closes([0, 0, 3]), {"length": 3, "source": "close"})["cci"]
    _same(std, [NAN, NAN, 100])
    assert round(2 / (0.015 * math.sqrt(2)), 2) == 94.28  # with the standard deviation


def test_mfi_md() -> None:
    out = CATALOG["mfi"].run(_closes([10, 11, 10, 10, 12], [1, 1, 2, 3, 1]), {"length": 2})["mfi"]
    _same(out, [NAN, NAN, 35.48, 0, 100], digits=2)


def test_williams_r_md() -> None:
    f = _frame([10, 12, 12, 11, 11, 11], [8, 9, 10, 11, 11, 10], [9, 12, 11, 11, 11, 10])
    out = CATALOG["willr"].run(f, {"length": 2})["percent_r"]
    _same(out, [NAN, 0, -33.33, -50, NAN, -100], digits=2)


def test_roc_md() -> None:
    out = CATALOG["roc"].run(_closes([10, 11, 12, 9.9]), {"length": 2})["roc"]
    _same(out, [NAN, NAN, 20, -10], digits=10)
