"""AG5 (ADR 0095): the expectation band, its simultaneous lower band, the reliability and the sign
test, each against a scalar golden model (``rtol=1e-9, atol=1e-12``) and hand vectors."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.backtest.evaluation import (
    BAND_BLOCK,
    CHUNK,
    SEED,
    band,
    reliability,
    sign_test,
    simultaneous,
    stationary_index,
)

RTOL, ATOL = 1e-9, 1e-12


def _golden_paths(returns: list[float], horizon: int, block: int, draws: int) -> list[list[float]]:
    """The stationary block bootstrap one step at a time, on the same random numbers: a block
    starts at a uniform bar (the j-th block at the j-th draw) and goes on with a chance of
    ``1 - 1 / block`` (wrapping at the end)."""
    rng = np.random.default_rng(SEED)
    n = len(returns)
    out: list[list[float]] = []
    for done in range(0, draws, CHUNK):
        k = min(CHUNK, draws - done)
        new = rng.random((k, horizon)) < 1 / block
        starts = rng.integers(0, n, size=(k, horizon))
        for row in range(k):
            growth, at, blocks = 1.0, 0, 0
            path: list[float] = []
            for t in range(horizon):
                if t == 0 or new[row, t]:
                    at = int(starts[row, blocks])  # the j-th block starts at the j-th draw
                    blocks += 1
                else:
                    at = (at + 1) % n
                growth *= 1 + returns[at]
                path.append(growth)
            out.append(path)
    return out


def _percentile(values: list[float], q: float) -> float:
    s = sorted(values)
    pos = q / 100 * (len(s) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (pos - lo) * (s[hi] - s[lo])


def _golden_simultaneous(paths: list[list[float]], alpha: float) -> list[float]:
    d, t = len(paths), len(paths[0])
    depth: list[int] = []
    for i in range(d):
        lowest = d
        for j in range(t):
            rank = sum(1 for o in range(d) if paths[o][j] < paths[i][j])
            lowest = min(lowest, rank)
        depth.append(lowest)
    allowed = math.floor(alpha * d)
    k = max(kk for kk in range(d + 1) if sum(1 for m in depth if m < kk) <= allowed)
    k = min(k, d - 1)
    return [sorted(p[j] for p in paths)[k] for j in range(t)]


def test_the_band_against_its_golden_model() -> None:
    rng = np.random.default_rng(7)
    returns = rng.normal(0.0005, 0.01, 90)
    b = band(returns, 40, block=5, draws=250)
    assert b is not None
    paths = _golden_paths(returns.tolist(), 40, 5, 250)
    for q, got in ((5, b.p5), (50, b.p50), (95, b.p95)):
        want = [_percentile([p[j] for p in paths], q) for j in range(40)]
        np.testing.assert_allclose(got, want, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(b.lower, _golden_simultaneous(paths, 0.05), rtol=RTOL, atol=ATOL)
    assert b.draws == 250


def test_the_index_with_as_many_bars_as_steps_is_b4s() -> None:
    a = stationary_index(np.random.default_rng(3), 20, 30, 4)
    b = stationary_index(np.random.default_rng(3), 20, 30, 4, 30)
    np.testing.assert_array_equal(a, b)
    c = stationary_index(np.random.default_rng(3), 20, 300, 4, 7)
    assert c.min() >= 0
    assert c.max() < 7


def test_the_simultaneous_band_by_hand() -> None:
    # Four paths of two steps; with alpha 0.25 one path may cross. Depths: A 0, B 1, C 1, D 2...
    paths = np.array([[1.0, 4.0], [2.0, 1.0], [3.0, 2.0], [4.0, 3.0]])
    # ranks: column 0 -> 0,1,2,3; column 1 -> 3,0,1,2; depths 0,0,1,2: two paths at 0 > 1 allowed,
    # so k = 0: the band is each column's lowest
    np.testing.assert_array_equal(simultaneous(paths, 0.25), [1.0, 1.0])
    # with alpha 0.5, two may cross: k = 1, the second lowest of each column
    np.testing.assert_array_equal(simultaneous(paths, 0.5), [2.0, 2.0])


def test_one_step_is_the_pointwise_order_statistic() -> None:
    paths = np.arange(100, dtype=np.float64)[::-1, None] + 1.0
    assert simultaneous(paths, 0.05)[0] == 6.0  # the sixth lowest


def test_no_band_without_two_returns_or_a_step() -> None:
    assert band(np.array([0.01]), 10) is None
    assert band(np.array([0.01, 0.02]), 0) is None
    assert BAND_BLOCK == 21  # answer 78


def test_reliability_against_its_golden_model() -> None:
    rng = np.random.default_rng(1)
    f = rng.random(500)
    o = (rng.random(500) < f).astype(np.float64)
    r = reliability(f, o)
    for b in range(10):
        inside = [i for i in range(500) if min(int(f[i] * 10), 9) == b]
        assert r.count[b] == len(inside)
        if inside:
            assert r.forecast[b] == pytest.approx(
                sum(f[i] for i in inside) / len(inside), rel=1e-9, abs=1e-12
            )
            assert r.observed[b] == pytest.approx(
                sum(o[i] for i in inside) / len(inside), rel=1e-9, abs=1e-12
            )
    assert r.brier == pytest.approx(
        sum((f[i] - o[i]) ** 2 for i in range(500)) / 500, rel=1e-9, abs=1e-12
    )
    base = sum(o) / 500
    assert r.brier_base == pytest.approx(sum((base - x) ** 2 for x in o) / 500, rel=1e-9, abs=1e-12)


def test_reliability_by_hand() -> None:
    r = reliability(np.array([0.05, 0.95, 1.0, 0.55]), np.array([0.0, 1.0, 1.0, 0.0]))
    assert r.count == (1, 0, 0, 0, 0, 1, 0, 0, 0, 2)  # 1.0: the top bin
    assert r.brier == pytest.approx((0.05**2 + 0.05**2 + 0 + 0.55**2) / 4)
    assert r.brier_base == pytest.approx(0.25)
    assert math.isnan(r.forecast[3])


def test_the_sign_test_by_hand() -> None:
    assert sign_test(5, 5) == pytest.approx(2 / 32)
    assert sign_test(0, 5) == pytest.approx(2 / 32)
    assert sign_test(3, 6) == 1.0
    assert sign_test(0, 0) == 1.0
    assert sign_test(9, 10) == pytest.approx(2 * 11 / 1024)
