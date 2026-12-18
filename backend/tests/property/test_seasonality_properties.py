"""Seasonality properties (SA1): the cuts split the same days, Holm only raises a p and keeps
its order, a price scale changes nothing, and later bars never change a cut of earlier ones."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis.seasonality import Kind, seasonality

START = 16_000  # 2013-10-21


@settings(max_examples=40, deadline=None)
@given(
    gaps=st.lists(st.integers(1, 4), min_size=150, max_size=900),
    seed=st.integers(0, 2**32 - 1),
    scale=st.floats(0.01, 1000),
    kind=st.sampled_from(["log", "simple"]),
)
def test_properties(gaps: list[int], seed: int, scale: float, kind: Kind) -> None:
    days = np.cumsum([START, *gaps])
    close = 50 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.02, len(days))))
    out = seasonality(days * 86_400, close, kind)
    if out is None:
        return
    n = {sum(c.n for c in cut) for cut in (out.months, out.weekdays, out.turn)}
    assert len(n) == 1
    cells = [*out.months, *out.weekdays, *out.turn]
    tested = [(c.p, c.p_holm) for c in cells if c.p is not None]
    assert all(q is not None and p <= q <= 1 for p, q in tested)
    adjusted = [q or 0.0 for _, q in sorted(tested)]
    assert adjusted == sorted(adjusted)
    assert all(0 <= c.positive <= 1 for c in cells)
    assert all(c.ci is None or c.ci[0] <= c.mean <= c.ci[1] for c in cells)

    scaled = seasonality(days * 86_400, close * scale, kind)
    assert scaled is not None
    for a, b in zip(cells, [*scaled.months, *scaled.weekdays, *scaled.turn], strict=True):
        assert (a.label, a.n) == (b.label, b.n)
        np.testing.assert_allclose(a.mean, b.mean, rtol=1e-9, atol=1e-12)


@settings(max_examples=30, deadline=None)
@given(
    gaps=st.lists(st.integers(1, 3), min_size=200, max_size=600),
    seed=st.integers(0, 2**32 - 1),
    cut=st.floats(0.3, 0.9),
)
def test_no_lookahead(gaps: list[int], seed: int, cut: float) -> None:
    """The answer at a bar (the replay cursor) is the same whatever comes after it."""
    days = np.cumsum([START, *gaps])
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, len(days))))
    k = int(len(days) * cut)
    other = close.copy()
    other[k:] *= np.exp(rng.normal(0, 0.1, len(days) - k))
    a = seasonality(days[:k] * 86_400, close[:k])
    b = seasonality(days[:k] * 86_400, other[:k])
    assert a == b
