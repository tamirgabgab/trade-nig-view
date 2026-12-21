"""Property tests for LK4's rolling statistics: no lookahead, the bounds the estimators have, and
what a scaled or mirrored price does to them."""

from __future__ import annotations

import math

import numpy as np
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from app.indicators.catalog import CATALOG
from app.indicators.registry import Params
from app.models.bars import BarFrame, FloatArray
from tests.golden.harness import check_no_lookahead
from tests.property.test_bands_oscillators_properties import bars

PARAMS: dict[str, Params] = {
    "skew": {"length": 5},
    "kurtosis": {"length": 6},
    "autocorr": {"length": 5},
    "vol_of_vol": {"vol_length": 3, "length": 4},
    "rolling_sharpe": {"length": 5, "risk_free_pct": 3.0},
    "drawdown": {"length": 5},
}
EPS = 1e-6


def run(indicator: str, frame: BarFrame) -> FloatArray:
    return next(iter(CATALOG[indicator].run(frame, PARAMS[indicator]).values()))


@settings(max_examples=40, deadline=None)
@given(data=st.data(), frame=bars(), indicator=st.sampled_from(sorted(PARAMS)))
def test_no_lookahead(data: st.DataObject, frame: BarFrame, indicator: str) -> None:
    ks = data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(CATALOG[indicator], frame, PARAMS[indicator], ks)


@given(frame=bars())
def test_bounds(frame: BarFrame) -> None:
    """|G1| <= sqrt n; -2(n-1)/(n-3) <= G2 <= n; |rho| <= 1; the VoV of n values is at most
    sqrt(n-1) of the mean; -100 <= D <= 0 for positive prices."""
    assume((frame.close > 0).all())
    k = 6
    for indicator, low, high in (
        ("skew", -math.sqrt(5), math.sqrt(5)),
        ("kurtosis", -2 * (k - 1) / (k - 3), k),
        ("autocorr", -1.0, 1.0),
        ("vol_of_vol", 0.0, 100 * math.sqrt(3)),
        ("drawdown", -100.0, 0.0),
    ):
        y = run(indicator, frame)
        valid = y[~np.isnan(y)]
        assert ((valid >= low - EPS) & (valid <= high + EPS)).all(), indicator


def mirrored(frame: BarFrame) -> BarFrame:
    """The price upside down in logs: every log return changes sign."""
    flat = 1e4 / frame.close
    return BarFrame.from_columns(
        time=frame.time, open=flat, high=flat, low=flat, close=flat, volume=frame.volume
    )


@given(frame=bars())
def test_a_mirrored_price_flips_the_skew_only(frame: BarFrame) -> None:
    assume((frame.close > 0).all())
    other = mirrored(frame)
    np.testing.assert_allclose(run("skew", other), -run("skew", frame), rtol=1e-6, atol=1e-6)
    for indicator in ("kurtosis", "autocorr", "vol_of_vol"):
        np.testing.assert_allclose(
            run(indicator, other), run(indicator, frame), rtol=1e-6, atol=1e-6
        )
