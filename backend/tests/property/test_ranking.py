"""QB8 (ADR 0154): properties of the ranking math. ``check_no_lookahead`` on every series a day's
value is read from (the composite, the trend, the top groups, the tranches' book): appending later
days never changes it; a forward return of day t reads closes up to t + 1 + h only. Ranks are
invariant to a monotone map, the IC is symmetric and in [-1, 1], BH never lets more noise through
than its q in expectation (unit test), and the board's limit holds."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import ranking as rk
from app.api.ranking_run import stock_features

_seeds = st.integers(0, 10_000)


def _panel(seed: int, t: int, n: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    close = np.exp(np.cumsum(rng.normal(0, 0.02, size=(t, n)), axis=0))
    close[rng.random((t, n)) < 0.05] = np.nan
    f = np.round(rng.normal(size=(t, n)), 1)
    f[rng.random((t, n)) < 0.1] = np.nan
    return close, f


@settings(max_examples=30, deadline=None)
@given(_seeds, st.integers(30, 80), st.integers(3, 15), st.data())
def test_no_lookahead(seed: int, t: int, n: int, data: st.DataObject) -> None:
    """check_no_lookahead: day k's value on the days up to k equals the full panel's."""
    close, f = _panel(seed, t, n)
    g = np.round(np.random.default_rng(seed + 1).normal(size=f.shape), 1)
    h = data.draw(st.sampled_from([1, 5]))
    full_c = rk.composite([f, g], [1.0, -1.0])
    full_t = rk.trend(close[:, 0], close[:, 1], 5)
    full_top = rk.top(f, 1.0, 3, 3)
    full_b = rk.tranches(full_top, close, np.full(n, 0.002), h)
    full_y = rk.forward_returns(close, h)
    for k in data.draw(st.lists(st.integers(0, t - 1), min_size=1, max_size=5)):
        cut = slice(0, k + 1)
        np.testing.assert_allclose(
            rk.composite([f[cut], g[cut]], [1.0, -1.0])[k], full_c[k], rtol=0, atol=0
        )
        np.testing.assert_allclose(
            rk.trend(close[cut, 0], close[cut, 1], 5)[k], full_t[k], rtol=0, atol=0
        )
        top = rk.top(f[cut], 1.0, 3, 3)
        np.testing.assert_array_equal(top[k], full_top[k])
        np.testing.assert_allclose(
            rk.tranches(top, close[cut], np.full(n, 0.002), h)[k], full_b[k], rtol=1e-12, atol=1e-15
        )
        # The label of day j reads closes up to j + 1 + h: known by day k for j <= k - 1 - h.
        j = k - 1 - h
        if j >= 0:
            np.testing.assert_allclose(
                rk.forward_returns(close[cut], h)[j], full_y[j], rtol=0, atol=0
            )


@settings(max_examples=30, deadline=None)
@given(_seeds, st.integers(5, 30), st.integers(4, 20))
def test_ic_is_rank_invariant_symmetric_and_bounded(seed: int, t: int, n: int) -> None:
    _, f = _panel(seed, t, n)
    y = np.random.default_rng(seed + 2).normal(size=f.shape)
    ic = rk.daily_ic(f, y, 3).ic
    np.testing.assert_allclose(rk.daily_ic(np.exp(f) * 3 + 1, y, 3).ic, ic, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(rk.daily_ic(y, f, 3).ic, ic, rtol=1e-12, atol=1e-12)
    ok = np.isfinite(ic)
    assert (np.abs(ic[ok]) <= 1 + 1e-12).all()


@settings(max_examples=40, deadline=None)
@given(_seeds, st.integers(2, 25), st.floats(0.1, 1.0), st.integers(1, 10))
def test_pick_never_takes_two_correlated(seed: int, n: int, max_rho: float, k: int) -> None:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(60, n)) + rng.normal(size=(60, 1)) * rng.uniform(0, 2, n)
    rho: np.ndarray = np.asarray(np.corrcoef(x.T), dtype=np.float64)
    order = [int(i) for i in rng.permutation(n)]
    taken = rk.pick(order, rho, max_rho, k)
    assert len(taken) <= k
    assert all(rho[a, b] < max_rho for a in taken for b in taken if a != b)
    assert taken == sorted(taken, key=order.index)  # in the board's order
    # Greedy: every one skipped before the last taken is correlated with one taken before it.
    for i in order[: order.index(taken[-1])] if taken else []:
        if i not in taken:
            before = [j for j in taken if order.index(j) < order.index(i)]
            assert any(rho[i, j] >= max_rho for j in before)


@settings(max_examples=10, deadline=None)
@given(_seeds, st.integers(280, 340), st.data())
def test_a_stocks_features_read_no_later_bar(seed: int, t: int, data: st.DataObject) -> None:
    """check_no_lookahead on the run's four features (the s-score, the 12-1 momentum, the 52-week
    high, the beta), each along the stock's own bars with gaps: day k's values on the days up to
    k equal the full series'."""
    rng = np.random.default_rng(seed)
    walk = np.exp(np.cumsum(rng.normal(0, 0.01, size=(t, 3)), axis=0))
    close, market, sector = (walk[:, 0] * walk[:, 1], walk[:, 1], walk[:, 2] * walk[:, 1])
    close[rng.random(t) < 0.03] = np.nan
    full = stock_features(close, market, sector, 60, (2.0, 30.0))
    for k in data.draw(st.lists(st.integers(250, t - 1), min_size=1, max_size=4)):
        cut = slice(0, k + 1)
        part = stock_features(close[cut], market[cut], sector[cut], 60, (2.0, 30.0))
        np.testing.assert_allclose(part[k], full[k], rtol=1e-12, atol=1e-15)
