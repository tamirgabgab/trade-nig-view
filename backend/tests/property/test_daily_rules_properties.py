"""Properties of the scanner's five daily rules (DT6, ``app/setups``): no lookahead (a bar's
signal is the same on every prefix that holds it) and a NaN never fires."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.setups import (
    daily_bull_flag,
    daily_close_high,
    daily_oversold_bounce,
    daily_reclaim_mean,
    daily_rsi_oversold,
)

closes = st.lists(st.floats(1, 1000, allow_nan=False), min_size=1, max_size=80).map(np.array)


def _all(c: np.ndarray, rsi: np.ndarray, mean: np.ndarray) -> list[np.ndarray]:
    return [
        daily_close_high.rule(c, 5),
        daily_bull_flag.rule(c, 3, 2, 1.0, 5.0),
        daily_reclaim_mean.rule(c, mean),
        daily_rsi_oversold.rule(rsi, 30.0),
        daily_oversold_bounce.rule(c, rsi, 30.0),
    ]


@settings(max_examples=150)
@given(closes, st.integers(0, 10_000))
def test_check_no_lookahead(c: np.ndarray, seed: int) -> None:
    rng = np.random.default_rng(seed)
    rsi, mean = rng.uniform(0, 100, len(c)), c * rng.uniform(0.95, 1.05, len(c))
    full = _all(c, rsi, mean)
    for k in range(len(c)):
        part = _all(c[: k + 1], rsi[: k + 1], mean[: k + 1])
        for a, b in zip(full, part, strict=True):
            assert a[k] == b[k]


@given(st.integers(1, 80))
def test_nan_never_fires(n: int) -> None:
    nan = np.full(n, np.nan)
    for signal in _all(nan, nan, nan):
        assert not signal.any()
