"""The Rotation indicator by hand (LK5, ADR 0214)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis.sectors import quadrant, rotation
from app.indicators.catalog import CATALOG
from app.indicators.rotation import quadrants
from app.models.bars import Interval
from tests.unit.indicators.test_qb6 import closes

NAN = float("nan")
NUMBER = {"leading": 1.0, "weakening": 2.0, "lagging": 3.0, "improving": 4.0, None: NAN}


def test_the_normalised_distances_by_hand() -> None:
    # R = 1, 2, 1, 2 with n = m = 2: every window of two moves is +ln 2 and -ln 2, whose standard
    # deviation is ln 2; the first full one ends on bar 2.
    price, bench = np.array([10.0, 20.0, 10.0, 20.0]), np.full(4, 10.0)
    x, y = rotation(price, bench, 2, 2)
    own_x, own_y = rotation(price, bench, 2, 2, normalized=True)
    sigma = 100 * math.log(2)
    np.testing.assert_allclose(own_x, [NAN, NAN, *(100 + (x[2:] - 100) / sigma)], equal_nan=True)
    np.testing.assert_allclose(own_y, [NAN, NAN, *(100 + (y[2:] - 100) / sigma)], equal_nan=True)


def test_twice_the_move_at_twice_the_volatility_stands_at_the_same_place() -> None:
    """What the switch is for: the same path at twice its size is twice as far on the plain map and
    (to first order) at the same place on the normalised one."""
    rng = np.random.default_rng(5)
    moves = np.cumsum(rng.normal(0.0002, 0.002, 300))
    bench = np.full(300, 50.0)
    quiet, wild = 20 * np.exp(moves), 20 * np.exp(2 * moves)
    far = [rotation(p, bench)[0][-1] - 100 for p in (quiet, wild)]
    assert far[1] / far[0] == pytest.approx(2, rel=0.05)
    own = [rotation(p, bench, normalized=True)[0][-1] - 100 for p in (quiet, wild)]
    assert own[1] / own[0] == pytest.approx(1, rel=0.05)


def test_a_pair_that_never_varies_has_no_normalised_place() -> None:
    steady = 50.0 * np.exp(0.01 * np.arange(60.0))  # 1 % a bar, always: no spread to measure by
    x, y = rotation(steady, np.full(60, 50.0), 10, 5, normalized=True)
    assert np.isnan(x).all()
    assert np.isnan(y).all()


def test_the_quadrant_is_the_maps_as_a_number_clockwise() -> None:
    values = [99.0, 100.0, 101.0, NAN]
    x, y = (g.ravel() for g in np.meshgrid(values, values))
    want = [NUMBER[quadrant(float(a), float(b))] for a, b in zip(x, y, strict=True)]
    np.testing.assert_array_equal(quadrants(x, y), want)
    assert set(want) >= {1.0, 2.0, 3.0, 4.0}


def test_bars_the_benchmark_lacks_are_passed_over() -> None:
    """A coin's hourly chart against SPY: the averages run over the bars both have, and the bars
    between them have no value (63 unbroken bars in a row never come)."""
    rng = np.random.default_rng(9)
    coin = closes((100 * np.exp(np.cumsum(rng.normal(0, 0.01, 600)))).tolist())
    kept = np.arange(600) % 5 == 0
    spy = closes((50 * np.exp(np.cumsum(rng.normal(0, 0.01, 600)))).tolist()).take(kept)
    spec, params = CATALOG["rotation"], {"benchmark": "SPY", "normalized": True}
    sparse = spec.run(coin, params, peers={"SPY": spy}, interval=Interval.H1)
    shared = spec.run(coin.take(kept), params, peers={"SPY": spy}, interval=Interval.H1)
    for name, values in sparse.items():
        np.testing.assert_array_equal(values[kept], shared[name])
        assert np.isnan(values[~kept]).all()
    assert not np.isnan(shared["quadrant"][-5:]).any()


def test_no_benchmark_no_value() -> None:
    frame = closes([1.0 + 0.01 * k for k in range(120)])
    spec = CATALOG["rotation"]
    out = spec.run(frame, {"benchmark": "SPY"})
    assert all(np.isnan(values).all() for values in out.values())
