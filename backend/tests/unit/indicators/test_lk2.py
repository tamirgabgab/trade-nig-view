"""LK2's indicators on hand-computed vectors and their edge cases: a flat window, a straight run,
the Squeeze's three states and LazyBear's band multiplier, and the warm-ups the registry states."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.indicators.registry import Params
from app.models.bars import BarFrame

NAN = math.nan
DAY = 86_400


def frame(high: list[float], low: list[float], close: list[float]) -> BarFrame:
    return BarFrame.from_columns(
        time=[DAY * (19_000 + i) for i in range(len(close))],
        open=close,
        high=high,
        low=low,
        close=close,
        volume=[1.0] * len(close),
    )


def closes(c: list[float]) -> BarFrame:
    return frame(c, c, c)


def test_efficiency_ratio_by_hand() -> None:
    # Closes 10, 11, 10, 12, 13 with n = 2: |10-10|/2, |12-11|/3, |13-10|/3.
    out = CATALOG["efficiency_ratio"].run(
        closes([10, 11, 10, 12, 13]), {"length": 2, "source": "close"}
    )
    np.testing.assert_allclose(out["er"], [NAN, NAN, 0, 1 / 3, 1])


def test_efficiency_ratio_of_a_flat_window_is_nan_not_one() -> None:
    out = CATALOG["efficiency_ratio"].run(closes([5, 5, 5, 6]), {"length": 2, "source": "close"})
    np.testing.assert_allclose(out["er"], [NAN, NAN, NAN, 1])


def test_chop_by_hand() -> None:
    # Bars [9, 11], [10, 12], [8, 10] with closes 10, 11, 9; n = 2 (log10 2 in the denominator).
    bars = frame([11, 12, 10], [9, 10, 8], [10, 11, 9])
    out = CATALOG["chop"].run(bars, {"length": 2})["chop"]
    # TR: 2, max(2, 2, 0) = 2, max(2, 1, 3) = 3. Windows: (2+2)/(12-9), (2+3)/(12-8).
    want = [NAN, 100 * math.log10(4 / 3) / math.log10(2), 100 * math.log10(5 / 4) / math.log10(2)]
    np.testing.assert_allclose(out, want)


def test_chop_of_a_straight_run_is_zero() -> None:
    # Bars that touch end to end: the travel equals the range.
    bars = frame([2, 3, 4, 5], [1, 2, 3, 4], [2, 3, 4, 5])
    out = CATALOG["chop"].run(bars, {"length": 3})["chop"]
    np.testing.assert_allclose(out[2:], [0, 0], atol=1e-12)


def test_vortex_by_hand() -> None:
    bars = frame([11, 12, 10], [9, 10, 8], [10, 11, 9])
    out = CATALOG["vortex"].run(bars, {"length": 2})
    # Bars 1-2: VM+ |12-9| + |10-10| = 3, VM- |10-11| + |8-12| = 5, TR 2 + 3 = 5.
    np.testing.assert_allclose(out["plus"], [NAN, NAN, 3 / 5])
    np.testing.assert_allclose(out["minus"], [NAN, NAN, 1])


def _squeeze(bars: BarFrame, mult: float) -> dict[str, np.ndarray]:
    params = {"length": 3, "mult": mult, "kc_length": 3, "kc_mult": 1.0, "use_true_range": False}
    return CATALOG["squeeze"].run(bars, params)


def test_the_squeeze_states_and_their_dots() -> None:
    # Closes 10, 12, 11 in bars of range 4: SMA 11, sigma sqrt(2/3) = 0.816, KC 11 +- 4.
    bars = frame([12, 14, 13], [8, 10, 9], [10, 12, 11])
    on = _squeeze(bars, 2.0)  # BB 11 +- 1.63, inside the channel
    assert on["state"][2] == 1
    assert on["on"][2] == 0
    assert np.isnan(on["off"][2])
    off = _squeeze(bars, 10.0)  # BB 11 +- 8.16, outside on both sides
    assert off["state"][2] == -1
    assert off["off"][2] == 0
    assert np.isnan(off["on"][2])
    assert np.isnan(on["state"][:2]).all()
    assert np.isnan(on["mixed"][:2]).all()


def test_the_squeeze_is_mixed_when_the_bands_leave_one_side_only() -> None:
    # Closes 10, 12, 20 in bars of range 4. BB over 2 bars: 16 +- 0.6 * 4 = [13.6, 18.4]; KC over
    # 3 bars: 14 +- 4 = [10, 18]. Inside at the bottom, outside at the top.
    bars = frame([12, 14, 22], [8, 10, 18], [10, 12, 20])
    params = {"length": 2, "mult": 0.6, "kc_length": 3, "kc_mult": 1.0, "use_true_range": False}
    out = CATALOG["squeeze"].run(bars, params)
    assert out["state"][2] == 0
    assert out["mixed"][2] == 0


def test_the_squeeze_momentum_is_a_line_fit_to_the_close_against_its_midpoint() -> None:
    # Closes 1..6 on bars [c - 1, c + 1], k = 3: HH - LL midpoint = c - 1, SMA = c - 1, so the
    # residual is 1 on every bar from bar 2 and the line through it is 1.
    c = [1.0, 2, 3, 4, 5, 6]
    bars = frame([v + 1 for v in c], [v - 1 for v in c], c)
    out = _squeeze(bars, 2.0)
    np.testing.assert_allclose(out["momentum"], [NAN] * 4 + [1, 1])


@pytest.mark.parametrize(
    ("indicator", "params"),
    [
        (
            "squeeze",
            {"length": 20, "mult": 2.0, "kc_length": 20, "kc_mult": 1.5, "use_true_range": True},
        ),
        (
            "squeeze",
            {"length": 30, "mult": 2.0, "kc_length": 5, "kc_mult": 1.5, "use_true_range": True},
        ),
        ("chop", {"length": 14}),
        ("vortex", {"length": 14}),
        ("efficiency_ratio", {"length": 10, "source": "close"}),
    ],
)
def test_the_stated_warmup_is_the_first_value(indicator: str, params: Params) -> None:
    n = 120
    rng = np.random.default_rng(3)
    close = 100 + np.cumsum(rng.normal(size=n))
    bars = frame(
        list(close + rng.uniform(0.5, 2, n)), list(close - rng.uniform(0.5, 2, n)), list(close)
    )
    spec = CATALOG[indicator]
    out = spec.run(bars, params)
    last = max(
        int(np.argmax(~np.isnan(y)))
        for name, y in out.items()
        if name in {"momentum", "state", "chop", "plus", "minus", "er"}
    )
    assert last == spec.warmup(params)
