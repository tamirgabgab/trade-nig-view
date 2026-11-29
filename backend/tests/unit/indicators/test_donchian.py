"""Donchian Channels: hand vectors (the window includes the current bar) and the warm-up."""

from __future__ import annotations

import numpy as np

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.unit.indicators.test_composites import arr

NAN = np.nan
DC = CATALOG["donchian"]


def frame(high: list[float], low: list[float]) -> BarFrame:
    close = [(h + lo) / 2 for h, lo in zip(high, low, strict=True)]
    return BarFrame.from_columns(
        time=[86_400 * k for k in range(len(high))], open=close, high=high, low=low, close=close
    )


def test_three_bar_channel_by_hand() -> None:
    bars = frame(high=[10, 12, 11, 9, 15, 8], low=[8, 9, 7, 6, 10, 5])
    out = DC.run(bars, {"length": 3})
    np.testing.assert_array_equal(out["upper"], arr(NAN, NAN, 12, 12, 15, 15))
    np.testing.assert_array_equal(out["lower"], arr(NAN, NAN, 7, 6, 6, 5))
    np.testing.assert_array_equal(out["basis"], arr(NAN, NAN, 9.5, 9, 10.5, 10))


def test_length_one_is_the_bar_itself() -> None:
    bars = frame(high=[3, 5, 4], low=[1, 2, 3])
    out = DC.run(bars, {"length": 1})
    np.testing.assert_array_equal(out["upper"], bars.high)
    np.testing.assert_array_equal(out["lower"], bars.low)


def test_an_old_extreme_leaves_after_n_bars() -> None:
    # The 20 high holds the 3-bar upper channel for bars 1..3, then drops out on bar 4.
    bars = frame(high=[5, 20, 6, 7, 6, 6], low=[4, 4, 4, 4, 4, 4])
    out = DC.run(bars, {"length": 3})
    np.testing.assert_array_equal(out["upper"], arr(NAN, NAN, 20, 20, 7, 7))


def test_warmup_and_spec() -> None:
    assert DC.warmup({"length": 20}) == 19
    assert [o.name for o in DC.outputs] == ["upper", "basis", "lower"]
    assert DC.learn_slug == "donchian-channels"
