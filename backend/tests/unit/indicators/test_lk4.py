"""LK4's rolling statistics on hand-computed vectors and their edge cases: a constant return, one
bar that moved alone, a price that is not positive, and the relations to what already exists."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import sectors
from app.analysis.expr_eval import UNBOUNDED
from app.indicators.catalog import CATALOG
from app.indicators.registry import Params
from app.models.bars import BarFrame, FloatArray

NAN = math.nan
DAY = 86_400
IDS = ("skew", "kurtosis", "autocorr", "vol_of_vol", "rolling_sharpe", "drawdown")


def frame(close: list[float]) -> BarFrame:
    n = len(close)
    return BarFrame.from_columns(
        time=[t * DAY for t in range(n)],
        open=close,
        high=close,
        low=close,
        close=close,
        volume=[1.0] * n,
    )


def of_returns(r: list[float]) -> BarFrame:
    """Closes from 100 with these log returns."""
    return frame([100.0, *(100 * np.exp(np.cumsum(r))).tolist()])


def run(indicator: str, bars: BarFrame, params: Params) -> FloatArray:
    return next(iter(CATALOG[indicator].run(bars, params).values()))


def test_skewness_by_hand() -> None:
    # 1%, 1%, 4%: mean 2, deviations -1, -1, 2; m2 = 2, m3 = 2, g1 = 1/sqrt 2, G1 = sqrt 6 g1.
    np.testing.assert_allclose(
        run("skew", of_returns([0.01, 0.01, 0.04]), {"length": 3}), [NAN] * 3 + [math.sqrt(3)]
    )
    # 2, 4, 6 is symmetric.
    assert run("skew", of_returns([0.02, 0.04, 0.06]), {"length": 3})[-1] == pytest.approx(0)


def test_kurtosis_by_hand() -> None:
    # Excel: =KURT(1,2,3,4,5) is -1.2, whatever the unit.
    up = of_returns([0.01, 0.02, 0.03, 0.04, 0.05])
    np.testing.assert_allclose(run("kurtosis", up, {"length": 5}), [NAN] * 5 + [-1.2])


def test_one_bar_that_moved_alone_reaches_the_window_bounds() -> None:
    fall = of_returns([0.0] * 9 + [-0.2])
    assert run("skew", fall, {"length": 10})[-1] == pytest.approx(-math.sqrt(10))
    assert run("kurtosis", fall, {"length": 10})[-1] == pytest.approx(10)


def test_autocorrelation_by_hand() -> None:
    # Returns 1, 2, 4, 3 (%): the pairs (2, 1), (4, 2), (3, 4); deviations -1, 1, 0 and
    # -4/3, -1/3, 5/3: top 1, squares 2 and 14/3.
    out = CATALOG["autocorr"].run(of_returns([0.01, 0.02, 0.04, 0.03]), {"length": 3})
    np.testing.assert_allclose(out["autocorr"], [NAN] * 4 + [1 / math.sqrt(28 / 3)])
    np.testing.assert_allclose(out["upper"], [NAN] * 4 + [1.96 / math.sqrt(3)])
    np.testing.assert_allclose(out["lower"], [NAN] * 4 + [-1.96 / math.sqrt(3)])


def test_moves_that_alternate_or_repeat_are_minus_and_plus_one() -> None:
    zigzag = of_returns([0.01, -0.01] * 6)
    assert run("autocorr", zigzag, {"length": 8})[-1] == pytest.approx(-1)
    trend = of_returns([0.001 * k for k in range(12)])
    assert run("autocorr", trend, {"length": 8})[-1] == pytest.approx(1)


def test_vol_of_vol_by_hand() -> None:
    # Pairs of returns (0, 2), (2, 2), (2, 6) %: deviations 1, 0, 2 %. The last two: mean 1,
    # deviation 1: 100%. The first two: mean 0.5, deviation 0.5: 100% too.
    out = run("vol_of_vol", of_returns([0.0, 0.02, 0.02, 0.06]), {"vol_length": 2, "length": 2})
    np.testing.assert_allclose(out, [NAN] * 3 + [100, 100])
    out = run("vol_of_vol", of_returns([0.0, 0.02, 0.02, 0.06]), {"vol_length": 2, "length": 3})
    np.testing.assert_allclose(out[-1], 100 * math.sqrt(2 / 3))


def test_vol_of_vol_does_not_depend_on_the_level_of_the_volatility() -> None:
    r = np.random.default_rng(4).normal(0, 0.01, 60).tolist()
    params: Params = {"vol_length": 5, "length": 20}
    calm, wild = of_returns(r), of_returns([5 * x for x in r])
    np.testing.assert_allclose(run("vol_of_vol", calm, params), run("vol_of_vol", wild, params))


def test_sharpe_by_hand() -> None:
    # Simple returns 1% and 3% on bars a calendar day apart (365.25 a year): mean 2, s = sqrt 2.
    bars = frame([100.0, 101.0, 101.0 * 1.03])
    want = math.sqrt(2) * math.sqrt(365.25)
    free = run("rolling_sharpe", bars, {"length": 2, "risk_free_pct": 0.0})
    np.testing.assert_allclose(free, [NAN, NAN, want])
    rate = 1.05 ** (1 / 365.25) - 1
    paid = run("rolling_sharpe", bars, {"length": 2, "risk_free_pct": 5.0})
    np.testing.assert_allclose(paid[-1], want * (0.02 - rate) / 0.02)


def test_drawdown_by_hand_and_as_the_nearness_to_the_high() -> None:
    bars = frame([100.0, 120.0, 90.0, 60.0, 66.0])
    np.testing.assert_allclose(
        run("drawdown", bars, {"length": 2}), [NAN, 0, -25, -100 / 3, 0], atol=1e-12
    )
    # The peak of 120 is still in a window of 4.
    np.testing.assert_allclose(run("drawdown", bars, {"length": 4})[-2:], [-50, -45])
    near = run("high_52w", bars, {"length": 4, "basis": "close"})
    np.testing.assert_allclose(run("drawdown", bars, {"length": 4}), 100 * (near - 1))


@pytest.mark.parametrize("indicator", IDS[:-1])
@pytest.mark.parametrize("growth", [1.0, 1.01, 0.997])
def test_a_constant_return_has_no_value(indicator: str, growth: float) -> None:
    """No spread: 0/0, and the rounding of the returns must not pass for a shape."""
    bars = frame([100 * growth**t for t in range(60)])
    params: Params = {
        "length": 10,
        **({"vol_length": 5} if indicator == "vol_of_vol" else {}),
        **({"risk_free_pct": 0.0} if indicator == "rolling_sharpe" else {}),
    }
    assert np.isnan(run(indicator, bars, params)).all()


@pytest.mark.parametrize("indicator", IDS)
def test_a_price_that_is_not_positive_is_a_gap_and_not_a_value(indicator: str) -> None:
    """Oil closed below 0 in April 2020: no value while a return from or to it is in the window (a
    return below 0 has no meaning), and values again once it left. The drawdown only needs a
    positive peak: more than all of it was lost."""
    close = (50 + np.random.default_rng(5).normal(0, 1, 300)).tolist()
    close[100], close[101] = -37.0, 0.0
    params = {"length": 30} if indicator == "drawdown" else {}
    out = run(indicator, frame(close), {**CATALOG[indicator].defaults(), **params})
    if indicator == "drawdown":
        assert out[100] < -100
    else:
        assert np.isnan(out[100:160]).all()
    assert np.isfinite(out[200:]).all()


def test_the_autocorrelation_works_in_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Block by block the numbers are the same, bit for bit (the memory of a long chart)."""
    close = (50 + np.random.default_rng(6).normal(0, 1, 300)).tolist()
    whole = run("autocorr", frame(close), {"length": 20})
    monkeypatch.setattr(sectors, "_BLOCK", 7 * 20)
    np.testing.assert_array_equal(run("autocorr", frame(close), {"length": 20}), whole)


def test_rules_may_read_all_of_them() -> None:
    """None reads the whole history, the drawdown's peak neither: alerts and the screener take
    them (the Sharpe's bars a year are measured on what was read, as Historical Volatility's)."""
    assert not UNBOUNDED & set(IDS)


def test_warm_ups() -> None:
    warm = {i: CATALOG[i].warmup(CATALOG[i].defaults()) for i in IDS}
    assert warm == {
        "skew": 63,
        "kurtosis": 63,
        "autocorr": 64,
        "vol_of_vol": 83,
        "rolling_sharpe": 63,
        "drawdown": 251,
    }
