"""Property tests of the portfolio's attribution (E4): whatever the sleeves, the weights and the
grouping, the sleeves' parts add up to the whole portfolio's result."""

from __future__ import annotations

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from app.backtest.engine import Trade
from app.backtest.portfolio import Sleeve, combine

CAPITAL = 1000.0


def sleeve(seed: int) -> Sleeve:
    """A run on its own calendar (gaps, a late start), flat except inside its trades."""
    rng = np.random.default_rng(seed)
    n = int(rng.integers(2, 40))
    times = int(rng.integers(0, 10)) + np.cumsum(rng.choice([1, 1, 2, 5], n))
    trades: list[Trade] = []
    at = int(rng.integers(0, 4))
    while at < n - 1:
        end = min(at + int(rng.integers(0, 7)), n - 1)
        trades.append(
            Trade(
                side=int(rng.choice([1, -1])),
                entry_index=at,
                entry_price=1.0,
                exit_index=end,
                exit_price=1.0,
                reason="exit",
                bars=end - at + 1,
                pnl=0.0,
                ret=0.0,
                r_multiple=None,
                mae=0.0,
                mfe=0.0,
            )
        )
        at = end + int(rng.integers(0, 5))  # 0: a reversal on the exit's bar
    touched = np.zeros(n, dtype=np.bool_)
    for t in trades:
        touched[t.entry_index : t.exit_index + 1] = True
    moves = np.where(touched, rng.choice([0.9, 0.97, 1.0, 1.02, 1.2], n), 1.0)
    return Sleeve(times.astype(np.int64), CAPITAL * np.cumprod(moves), trades)


SEEDS = st.integers(0, 2**32 - 1)


@given(
    st.lists(SEEDS, min_size=1, max_size=6),
    st.sampled_from([0.1, 0.34, 0.5, 1.0]),
    st.data(),
)
def test_the_sleeves_parts_add_up_to_the_portfolio(
    seeds: list[int], weight: float, data: st.DataObject
) -> None:
    sleeves = [sleeve(s) for s in seeds]
    unsized = data.draw(st.integers(0, len(sleeves)))  # this sleeve has no forecast: never sized
    c = combine(sleeves, CAPITAL, lambda i, _k: None if i == unsized else weight)
    assert np.isclose(c.added.sum(), c.equity[-1] - CAPITAL, rtol=1e-9, atol=1e-6)
    # Any grouping of the sleeves: the groups' parts add up too.
    groups = data.draw(st.lists(st.integers(0, 2), min_size=len(sleeves), max_size=len(sleeves)))
    parts = [c.added[[g == b for g in groups]].sum() for b in range(3)]
    assert np.isclose(sum(parts), c.equity[-1] - CAPITAL, rtol=1e-9, atol=1e-6)
    assert int(c.taken.sum()) >= len(c.trades)  # the rest are still open at the end
    assert c.taken.sum() - len(c.trades) <= len(sleeves)
    if unsized < len(sleeves):
        assert (c.taken[unsized], c.added[unsized]) == (0, 0.0)


@given(st.lists(SEEDS, min_size=2, max_size=5), st.sampled_from([0.2, 0.5]))
def test_a_sleeve_s_part_does_not_depend_on_the_order_of_the_others_when_cash_is_plenty(
    seeds: list[int], weight: float
) -> None:
    """With weights that never use up the cash, each sleeve's allocations depend on the equity at
    the last close only: reversing the sleeves' order gives each the same part."""
    sleeves = [sleeve(s) for s in seeds]
    w = weight / len(sleeves)
    a = combine(sleeves, CAPITAL, lambda _i, _k: w)
    b = combine(sleeves[::-1], CAPITAL, lambda _i, _k: w)
    np.testing.assert_allclose(a.added, b.added[::-1], rtol=1e-9, atol=1e-9)
    np.testing.assert_allclose(a.equity, b.equity, rtol=1e-12)
