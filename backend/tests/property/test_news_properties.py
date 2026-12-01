"""Property tests of the News indicator (E9): the golden model on any counts, a ratio never
negative, an unusual bar always at least the minimum and the factor, NaN exactly where a bar or
its window is unknown, and no lookahead."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.harness import check_no_lookahead, compare
from tests.golden.news_models import golden_news

SPEC = get_spec("news")
count = st.one_of(st.just(math.nan), st.integers(0, 40).map(float))
params = st.fixed_dictionaries(
    {
        "length": st.integers(5, 12),
        "factor": st.sampled_from([1.0, 2.0, 3.0, 4.5]),
        "min_count": st.integers(1, 6),
    }
)


def frame(counts: list[float]) -> BarFrame:
    flat = np.full(len(counts), 10.0)
    bars = BarFrame.from_columns(SECONDS_PER_DAY * np.arange(len(counts)), flat, flat, flat, flat)
    return replace(bars, news=np.asarray(counts, dtype=np.float64))


@settings(max_examples=200, deadline=None)
@given(counts=st.lists(count, min_size=1, max_size=60), p=params)
def test_the_golden_model_and_what_unusual_means(counts: list[float], p: dict[str, float]) -> None:
    out = SPEC.run(frame(counts), p)
    gold = golden_news(counts, int(p["length"]), p["factor"], int(p["min_count"]))
    for name in ("count", "unusual", "ratio"):
        compare(out[name], gold[name])
    known = ~np.isnan(out["ratio"])
    assert (out["ratio"][known] >= 0).all()
    np.testing.assert_array_equal(np.isnan(out["unusual"]), ~known)
    hit = out["unusual"] > 0
    assert (out["count"][hit] >= p["min_count"]).all()
    assert (out["ratio"][hit] >= p["factor"]).all()


@settings(max_examples=50, deadline=None)
@given(data=st.data(), counts=st.lists(count, min_size=1, max_size=40), p=params)
def test_no_lookahead(data: st.DataObject, counts: list[float], p: dict[str, float]) -> None:
    ks = data.draw(st.lists(st.integers(0, len(counts) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(SPEC, frame(counts), p, ks)
