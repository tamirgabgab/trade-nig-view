"""The Auction Volume indicator (E7): hand vectors, the golden model on every bar, and what a bar
without a stored auction shows."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from app.data.auctions import CLOSE_SIZE, OPEN_SIZE
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.auction_models import golden_share
from tests.golden.harness import check_no_lookahead, compare

SPEC = get_spec("auction_volume")
NAN = math.nan


def frame(
    open_size: list[float] | None, close_size: list[float] | None, volume: list[float]
) -> BarFrame:
    n = len(volume)
    flat = np.full(n, 10.0)
    bars = BarFrame.from_columns(
        SECONDS_PER_DAY * np.arange(n), flat, flat, flat, flat, volume=volume
    )
    if open_size is None or close_size is None:
        return bars
    auction = np.full((n, 4), NAN)
    auction[:, OPEN_SIZE], auction[:, CLOSE_SIZE] = open_size, close_size
    auction[:, 0] = auction[:, 2] = 10.0  # prices: not read
    return replace(bars, auction=auction)


def run(bars: BarFrame) -> dict[str, list[float]]:
    return {k: v.tolist() for k, v in SPEC.run(bars, {}).items()}


def test_each_day_by_hand() -> None:
    out = run(frame([100, 50, NAN, 2000], [300, 10, 50, 0], [1000, 0, 500, 2000]))
    assert out["open"][0] == 10  # 100 of 1000 shares
    assert out["close"][0] == 30
    assert math.isnan(out["open"][1])  # no volume: no share of it
    assert math.isnan(out["close"][1])
    assert math.isnan(out["open"][2])  # the opening auction not stored
    assert out["close"][2] == 10
    assert out["open"][3] == 100  # the whole day in the opening auction
    assert out["close"][3] == 0  # a closing auction of no shares


def test_bars_without_auctions_have_no_value() -> None:
    # Not a US stock or ETF, not downloaded yet, or not daily bars: no auction on the frame.
    for values in run(frame(None, None, [1000.0] * 5)).values():
        assert np.isnan(values).all()
    assert all(len(v) == 0 for v in run(frame(None, None, [])).values())


def test_the_spec() -> None:
    assert not SPEC.overlay
    assert not SPEC.intraday_only
    assert SPEC.params == ()
    assert [o.name for o in SPEC.outputs] == ["open", "close"]
    assert SPEC.warmup({}) == 0
    assert SPEC.learn_slug == "auction-volume"


def generated(seed: int, n: int = 500) -> BarFrame:
    """Days with and without auctions, days of no volume, auctions larger than a thin day."""
    rng = np.random.default_rng(seed)
    volume = rng.integers(0, 10**7, n).astype(np.float64)
    volume[rng.random(n) < 0.05] = 0.0
    sizes = rng.random((n, 2)) * volume[:, None] * rng.choice([0.05, 0.3, 1.5], (n, 1))
    sizes[rng.random(n) < 0.1] = NAN  # not stored
    sizes[200:260, 0] = NAN  # opens not stored
    return frame(sizes[:, 0].tolist(), sizes[:, 1].tolist(), volume.tolist())


@pytest.mark.parametrize("seed", range(4))
def test_matches_the_golden_model_on_every_bar(seed: int) -> None:
    bars = generated(seed)
    assert bars.auction is not None
    out = SPEC.run(bars, {})
    gold = golden_share(
        bars.auction[:, OPEN_SIZE].tolist(),
        bars.auction[:, CLOSE_SIZE].tolist(),
        bars.volume.tolist(),
    )
    for name in ("open", "close"):
        compare(out[name], gold[name])
        assert np.isfinite(out[name]).sum() > 300


def test_no_lookahead() -> None:
    check_no_lookahead(SPEC, generated(9), {}, [0, 1, 5, 199, 200, 259, 260, 400, 499])
