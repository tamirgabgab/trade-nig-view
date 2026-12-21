"""LK1's money flow indicators on hand-computed vectors and their edge cases: a bar with no range,
no volume, bar 0 without a change, and the warm-ups the registry states."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame

NAN = math.nan
DAY = 86_400


def frame(high: list[float], low: list[float], close: list[float], volume: list[float]) -> BarFrame:
    return BarFrame.from_columns(
        time=[DAY * (19_000 + i) for i in range(len(close))],
        open=close,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


# Bars: CLV = +1 (close on the high), -1 (on the low), 0 (mid), 0 (no range), 0.5.
BARS = frame(
    high=[11, 12, 12, 13, 14],
    low=[9, 10, 10, 13, 10],
    close=[11, 10, 11, 13, 13],
    volume=[100, 200, 300, 400, 100],
)


def test_accdist_by_hand() -> None:
    # Flows: +100, -200, 0, 0 (high = low), +50; summed from bar 0's own flow.
    out = CATALOG["accdist"].run(BARS, {})["ad"]
    np.testing.assert_allclose(out, [100, -100, -100, -100, -50])


def test_cmf_by_hand() -> None:
    out = CATALOG["cmf"].run(BARS, {"length": 2})["cmf"]
    np.testing.assert_allclose(out, [NAN, -100 / 300, -200 / 500, 0, 50 / 500])


def test_cmf_without_volume_is_nan_never_zero() -> None:
    quiet = frame([11, 12, 12], [9, 10, 10], [11, 10, 11], [0, 0, 0])
    assert np.isnan(CATALOG["cmf"].run(quiet, {"length": 2})["cmf"]).all()


def test_chaikin_osc_by_hand() -> None:
    # A/D 100, -100, -100, -100, -50; EMA 1 is the line itself, EMA 2 (alpha 2/3) is seeded on
    # bars 0-1 by their mean, 0, then recurses.
    out = CATALOG["chaikin_osc"].run(BARS, {"fast_length": 1, "slow_length": 2})["osc"]
    ema2 = [NAN, 0.0]
    for x in (-100.0, -100.0, -50.0):
        ema2.append(ema2[-1] + 2 / 3 * (x - ema2[-1]))
    np.testing.assert_allclose(out, np.array([100, -100, -100, -100, -50]) - ema2)


def test_efi_by_hand() -> None:
    # Forces from bar 1: (10-11)*200 = -200, (11-10)*300 = 300, 2*400 = 800, 0*100 = 0.
    out = CATALOG["efi"].run(BARS, {"length": 2})["efi"]
    seed = (-200 + 300) / 2
    after = seed + 2 / 3 * (800 - seed)
    np.testing.assert_allclose(out, [NAN, NAN, seed, after, after + 2 / 3 * (0 - after)])


def test_klinger_signs_volume_by_the_typical_price() -> None:
    # Typical prices 31/3, 32/3, 11, 13, 37/3: up, up, up, then down (13 to 12.33).
    out = CATALOG["klinger"].run(BARS, {"fast_length": 1, "slow_length": 1, "signal_length": 1})
    # Fast = slow: the KVO is 0 wherever both EMAs have a value; bar 0 has no change.
    np.testing.assert_allclose(out["kvo"], [NAN, 0, 0, 0, 0])
    two = CATALOG["klinger"].run(BARS, {"fast_length": 1, "slow_length": 2, "signal_length": 1})
    signed = [200, 300, 400, -100]  # bar 1 on: up, up, up, down
    slow = [(200 + 300) / 2]
    for x in signed[2:]:
        slow.append(slow[-1] + 2 / 3 * (x - slow[-1]))
    np.testing.assert_allclose(two["kvo"], [NAN, NAN, *(np.array(signed[1:]) - slow)])
    np.testing.assert_allclose(two["signal"], two["kvo"])


def test_klinger_counts_an_unchanged_typical_price_as_a_rise() -> None:
    flat = frame([10, 10, 10], [10, 10, 10], [10, 10, 10], [5, 7, 9])
    out = CATALOG["klinger"].run(flat, {"fast_length": 1, "slow_length": 2, "signal_length": 1})
    assert out["kvo"][2] == pytest.approx(9 - (7 + 9) / 2)


@pytest.mark.parametrize(
    ("indicator", "params"),
    [
        ("accdist", {}),
        ("cmf", {"length": 20}),
        ("chaikin_osc", {"fast_length": 3, "slow_length": 10}),
        ("efi", {"length": 13}),
        ("klinger", {"fast_length": 34, "slow_length": 55, "signal_length": 13}),
    ],
)
def test_the_stated_warmup_is_the_first_value(indicator: str, params: dict[str, int]) -> None:
    n = 120
    rng = np.random.default_rng(7)
    close = 100 + np.cumsum(rng.normal(size=n))
    bars = frame(list(close + 1), list(close - 1), list(close), list(rng.uniform(1, 9, n)))
    spec = CATALOG[indicator]
    out = spec.run(bars, params)
    last = max(int(np.argmax(~np.isnan(y))) for y in out.values())
    assert last == spec.warmup(params)
    assert spec.needs_volume(params)
