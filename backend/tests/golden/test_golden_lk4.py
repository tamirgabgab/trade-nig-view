"""Golden models vs LK4's rolling statistics: every bar of every golden data set, ``rtol=1e-9,
atol=1e-12``; then pandas, an outside implementation of the same estimators (TA-Lib has none of
them)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import FloatArray
from tests.golden.conftest import Row
from tests.golden.harness import Comparison, compare, golden_frames
from tests.golden.lk4_models import (
    golden_autocorr,
    golden_drawdown,
    golden_kurtosis,
    golden_sharpe,
    golden_skew,
    golden_vol_of_vol,
)
from tests.golden.models import golden_bars_per_year

FRAMES = golden_frames()
DATA = sorted(FRAMES)


def _record(
    rows: list[Row], indicator: str, params: str, data: str, stats: Comparison, check: str
) -> None:
    rows.append(
        {
            "check": check,
            "indicator": indicator,
            "params": params,
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )


@pytest.mark.parametrize("length", [63, 4, 252])
@pytest.mark.parametrize("data", DATA)
def test_the_shape_and_the_autocorrelation_match_the_golden_models(
    length: int, data: str, scoreboard: list[Row]
) -> None:
    close = FRAMES[data].close.tolist()
    want = {
        "skew": {"skew": golden_skew(close, length)},
        "kurtosis": {"kurtosis": golden_kurtosis(close, length)},
        "autocorr": golden_autocorr(close, length),
    }
    for indicator, outputs in want.items():
        ours = CATALOG[indicator].run(FRAMES[data], {"length": length})
        for name, values in outputs.items():
            stats = compare(ours[name], values)
            _record(scoreboard, f"{indicator}.{name}", str(length), data, stats, "golden")


@pytest.mark.parametrize("lengths", [(21, 63), (2, 2), (5, 20)])
@pytest.mark.parametrize("data", DATA)
def test_vol_of_vol_matches_golden_model(
    lengths: tuple[int, int], data: str, scoreboard: list[Row]
) -> None:
    v, n = lengths
    ours = CATALOG["vol_of_vol"].run(FRAMES[data], {"vol_length": v, "length": n})["vov"]
    stats = compare(ours, golden_vol_of_vol(FRAMES[data].close.tolist(), v, n))
    _record(scoreboard, "vol_of_vol", str(lengths), data, stats, "golden")


@pytest.mark.parametrize("params", [(63, 0.0), (63, 4.5), (2, 0.0), (252, 20.0)])
@pytest.mark.parametrize("data", DATA)
def test_rolling_sharpe_matches_golden_model(
    params: tuple[int, float], data: str, scoreboard: list[Row]
) -> None:
    frame, (n, rate) = FRAMES[data], params
    ours = CATALOG["rolling_sharpe"].run(frame, {"length": n, "risk_free_pct": rate})["sharpe"]
    stats = compare(ours, golden_sharpe(frame.close.tolist(), frame.time.tolist(), n, rate))
    _record(scoreboard, "rolling_sharpe", str(params), data, stats, "golden")


@pytest.mark.parametrize("length", [252, 1, 20])
@pytest.mark.parametrize("data", DATA)
def test_drawdown_matches_golden_model(length: int, data: str, scoreboard: list[Row]) -> None:
    ours = CATALOG["drawdown"].run(FRAMES[data], {"length": length})["drawdown"]
    stats = compare(ours, golden_drawdown(FRAMES[data].close.tolist(), length))
    _record(scoreboard, "drawdown", str(length), data, stats, "golden")


@pytest.mark.parametrize("length", [63, 20])
@pytest.mark.parametrize("data", DATA)
def test_the_estimators_are_those_of_pandas(length: int, data: str, scoreboard: list[Row]) -> None:
    """pandas' own ``skew``, ``kurt``, ``corr``, ``std`` and ``mean`` on every bar. ``rtol=1e-7``
    and not 1e-9: pandas updates its rolling sums bar by bar, and their rounding adds up over the
    series (the golden models above sum each window afresh)."""
    frame = FRAMES[data]
    close = pd.Series(frame.close)
    simple = close / close.shift(1) - 1
    log = pd.Series(np.log1p(simple.to_numpy(np.float64)))
    vol = log.rolling(21).std(ddof=0)
    year = np.sqrt(np.array(golden_bars_per_year(frame.time.tolist())))
    want: dict[tuple[str, str], pd.Series] = {
        ("skew", "skew"): log.rolling(length).skew(),
        ("kurtosis", "kurtosis"): log.rolling(length).kurt(),
        ("autocorr", "autocorr"): log.rolling(length).corr(log.shift(1)),
        ("vol_of_vol", "vov"): 100 * vol.rolling(length).std(ddof=0) / vol.rolling(length).mean(),
        ("rolling_sharpe", "sharpe"): (
            simple.rolling(length).mean() / simple.rolling(length).std() * year
        ),
    }
    for (indicator, name), values in want.items():
        ours = CATALOG[indicator].run(frame, {"length": length})[name]
        stats = _like_pandas(ours, values)
        _record(scoreboard, f"{indicator}.{name}", str(length), data, stats, "pandas")


def _like_pandas(ours: FloatArray, values: pd.Series) -> Comparison:
    want = values.to_numpy(np.float64)
    np.testing.assert_array_equal(np.isnan(ours), np.isnan(want))
    np.testing.assert_allclose(ours, want, rtol=1e-7, atol=1e-9, equal_nan=True)
    ok = ~np.isnan(want)
    off = np.abs(ours[ok] - want[ok])
    return Comparison(float(off.max()), float((off / np.abs(want[ok])).max()), int(ok.sum()))
