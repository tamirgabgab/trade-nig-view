"""Property tests of the Auction Volume indicator (E7): a share is never negative, it scales
with neither the shares nor a split (the sizes and the volume move together), NaN exactly where a
size or the volume is missing, the golden model on any day, and no lookahead."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data.auctions import CLOSE_SIZE, OPEN_SIZE
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.auction_models import golden_share
from tests.golden.harness import check_no_lookahead, compare

SPEC = get_spec("auction_volume")
# No subnormal sizes: a split of 0.1 sends 5e-324 shares to 0, which no real size is.
size = st.one_of(st.just(math.nan), st.floats(0, 1e9, allow_nan=False, allow_subnormal=False))
day = st.tuples(size, size, st.one_of(st.just(0.0), st.floats(1, 1e10, allow_nan=False)))


def frame(days: list[tuple[float, float, float]], factor: float = 1.0) -> BarFrame:
    n = len(days)
    flat = np.full(n, 10.0)
    volume = [v * factor for _, _, v in days]
    bars = BarFrame.from_columns(
        SECONDS_PER_DAY * np.arange(n), flat, flat, flat, flat, volume=volume
    )
    auction = np.full((n, 4), np.nan)
    auction[:, OPEN_SIZE] = [o * factor for o, _, _ in days]
    auction[:, CLOSE_SIZE] = [c * factor for _, c, _ in days]
    return replace(bars, auction=auction)


@settings(max_examples=200, deadline=None)
@given(days=st.lists(day, min_size=1, max_size=40), factor=st.sampled_from([2.0, 3.0, 0.1]))
def test_the_share_is_the_golden_models_and_free_of_splits(
    days: list[tuple[float, float, float]], factor: float
) -> None:
    out = SPEC.run(frame(days), {})
    gold = golden_share([d[0] for d in days], [d[1] for d in days], [d[2] for d in days])
    for name, col in (("open", 0), ("close", 1)):
        compare(out[name], gold[name])
        missing = [math.isnan(d[col]) or d[2] == 0 for d in days]
        assert np.isnan(out[name]).tolist() == missing
        assert (out[name][~np.isnan(out[name])] >= 0).all()
        np.testing.assert_allclose(SPEC.run(frame(days, factor), {})[name], out[name], rtol=1e-12)


@settings(max_examples=50, deadline=None)
@given(data=st.data(), days=st.lists(day, min_size=1, max_size=30))
def test_no_lookahead(data: st.DataObject, days: list[tuple[float, float, float]]) -> None:
    ks = data.draw(st.lists(st.integers(0, len(days) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(SPEC, frame(days), {}, ks)
