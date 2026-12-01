"""The News indicator (E9): hand vectors, the golden model on every bar, and what a bar whose
headlines were not downloaded shows."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.harness import check_no_lookahead, compare
from tests.golden.news_models import golden_news

SPEC = get_spec("news")
NAN = math.nan


def frame(counts: list[float] | None, n: int | None = None) -> BarFrame:
    size = len(counts) if counts is not None else n or 0
    flat = np.full(size, 10.0)
    bars = BarFrame.from_columns(SECONDS_PER_DAY * np.arange(size), flat, flat, flat, flat)
    return bars if counts is None else replace(bars, news=np.asarray(counts, dtype=np.float64))


def run(bars: BarFrame, **params: float) -> dict[str, list[float]]:
    return {k: v.tolist() for k, v in SPEC.run(bars, {"length": 5, **params}).items()}


def test_each_bar_by_hand() -> None:
    #           the first bar has no window; then five usual bars (median 2)
    counts = [NAN, 2, 1, 2, 3, 2, 6, 5, 2, 0, 9]
    out = run(frame(counts))
    assert out["count"][1:] == counts[1:]
    assert all(math.isnan(v) for v in out["ratio"][:6])  # five known bars before bar 6
    assert out["ratio"][6] == 3  # 6 over the median 2
    assert out["unusual"][6] == 6  # at least 3 headlines and 3 times the usual
    assert out["ratio"][7] == 2.5  # 5 over the median of 1, 2, 3, 2, 6: 2
    assert out["unusual"][7] == 0  # not 3 times: shown as nothing
    assert out["ratio"][9] == 0  # no headlines
    assert out["ratio"][10] == 4.5  # 9 over the median of 2, 6, 5, 2, 0: 2
    assert out["unusual"][10] == 9


def test_a_quiet_symbols_median_counts_as_one_and_the_minimum_holds() -> None:
    counts = [NAN, 0, 0, 0, 0, 0, 2, 3]
    out = run(frame(counts))
    assert out["ratio"][6:] == [2.0, 3.0]  # over a median of 0, counted as 1
    assert out["unusual"][6:] == [0.0, 3.0]  # 2 headlines are under the minimum of 3
    assert run(frame(counts), min_count=2, factor=2)["unusual"][6:] == [2.0, 3.0]


def test_an_unknown_bar_breaks_the_usual_for_the_bars_after_it() -> None:
    counts = [NAN, 1, 1, 1, 1, 1, NAN, 1, 1, 1, 1, 1, 4]
    out = run(frame(counts))
    # Bar 5's window holds the first bar (no count), bars 7 to 11 hold bar 6.
    assert all(math.isnan(v) for v in out["ratio"][:12])
    assert out["ratio"][12] == 4


def test_bars_without_news_have_no_value() -> None:
    # Not a US stock or ETF, nothing downloaded yet: no news on the frame.
    for values in run(frame(None, 80)).values():
        assert np.isnan(values).all()
    assert all(len(v) == 0 for v in run(frame(None, 0)).values())


def test_the_spec() -> None:
    assert not SPEC.overlay
    assert SPEC.defaults() == {"length": 60, "factor": 3.0, "min_count": 3}
    assert [o.name for o in SPEC.outputs] == ["count", "unusual", "ratio"]
    assert SPEC.warmup(SPEC.defaults()) == 61
    assert SPEC.lookback(SPEC.defaults()) == 250
    assert SPEC.learn_slug == "news"


def generated(seed: int, n: int = 600) -> BarFrame:
    """Quiet stretches, busy ones, bursts and windows not downloaded."""
    rng = np.random.default_rng(seed)
    counts = rng.poisson(rng.choice([0.3, 2.0, 8.0], n)).astype(np.float64)
    counts[rng.random(n) < 0.03] *= 6  # bursts
    counts[:1] = NAN
    counts[300:310] = NAN  # not asked
    return frame(counts.tolist())


@pytest.mark.parametrize(("seed", "length"), [(0, 60), (1, 5), (2, 61), (3, 200)])
def test_matches_the_golden_model_on_every_bar(seed: int, length: int) -> None:
    bars = generated(seed)
    assert bars.news is not None
    params = {"length": length, "factor": 2.5, "min_count": 3}
    out = SPEC.run(bars, params)
    gold = golden_news(bars.news.tolist(), length, 2.5, 3)
    for name in ("count", "unusual", "ratio"):
        compare(out[name], gold[name])
    assert np.isfinite(out["ratio"]).sum() > 100
    assert (out["unusual"] > 0).sum() > 5


def test_no_lookahead() -> None:
    check_no_lookahead(SPEC, generated(9), SPEC.defaults(), [0, 1, 60, 61, 299, 300, 371, 599])
