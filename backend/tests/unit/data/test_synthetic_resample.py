"""A copy's other draws (TY5, ``app.data.synthetic_shuffle.resampled``) as a DUT.

* the defaults (a permutation of days, no rescale) are K3's copy bar for bit, and a stored
  definition without the new fields loads to them;
* the units: days, calendar weeks from Monday, calendar months;
* each method's order against its own reading: whole units, blocks of consecutive units (mod m),
  geometric blocks of the stated mean, a permutation of weeks that keeps the total return;
* golden model: a scalar loop of the rebuild with the rescale, ``rtol=1e-12``;
* the rescale hits the mean and standard deviation exactly on the path, keeps every bar valid and
  counts the floor;
* properties over random sources, methods, intervals and blocks: the source's dates and length,
  valid bars;
* the range checks in units.
"""

from __future__ import annotations

from datetime import date
from typing import get_args

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data.synthetic import shuffle_daily
from app.data.synthetic_shuffle import (
    FLOOR_RATIO,
    copy_decimals,
    pick,
    resampled,
    shuffled,
    source_slice,
    unit_starts,
)
from app.data.validate import validate_bars
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.models.synthetic import Interval, Method, ShuffleDefinition
from tests.unit.data.test_synthetic_shuffle import days, definition, source
from tests.unit.planner.test_learn_examples import shows

METHODS: tuple[Method, ...] = get_args(Method)
INTERVALS: tuple[Interval, ...] = get_args(Interval)


def moves_of(src: BarFrame) -> int:
    return len(src) - 1


def test_the_defaults_are_k3s_copy_bar_for_bit() -> None:
    src = source()
    copy = resampled(src, definition()).frame
    old = shuffled(src, 21, 3)
    cols = ("open", "high", "low", "close", "volume")
    for got, want in zip(
        (getattr(copy, c) for c in cols), (getattr(old, c) for c in cols), strict=True
    ):
        np.testing.assert_array_equal(got, want)
    np.testing.assert_array_equal(shuffle_daily(definition(), src).close, old.close)


def test_a_stored_copy_without_the_new_fields_loads_to_the_defaults() -> None:
    stored = {
        "kind": "shuffle",
        "name": "OLD",
        "full_name": "Old copy",
        "source": "AAPL",
        "start": "2010-01-04",
        "end": "2012-12-31",
        "block_days": 10,
        "seed": 4,
    }
    loaded = ShuffleDefinition.model_validate(stored)
    assert (loaded.method, loaded.interval, loaded.block_days) == ("permutation", "day", 10)
    assert loaded.rescale_mean_pct is None
    assert loaded.rescale_vol_pct is None


def test_the_units_are_days_weeks_from_monday_and_months() -> None:
    # 2010-01-04 is a Monday: bars 1 to 4 are that week, bar 5 starts the next one.
    src = source(60)
    np.testing.assert_array_equal(unit_starts(src.time, "day"), np.arange(59))
    weeks = unit_starts(src.time, "week")
    np.testing.assert_array_equal(weeks[:3], [0, 4, 9])
    months = unit_starts(src.time, "month")
    first_of_feb = int(np.flatnonzero(src.time[1:] >= _ts(date(2010, 2, 1)))[0])
    first_of_mar = int(np.flatnonzero(src.time[1:] >= _ts(date(2010, 3, 1)))[0])
    np.testing.assert_array_equal(months, [0, first_of_feb, first_of_mar])


def _ts(day: date) -> int:
    return (day - date(1970, 1, 1)).days * SECONDS_PER_DAY


def _runs(order: IntArray) -> list[IntArray]:
    """The order cut where it leaves a move's next one."""
    return np.split(order, np.flatnonzero(np.diff(order) != 1) + 1)


@pytest.mark.parametrize("interval", INTERVALS)
def test_iid_draws_whole_units_and_cuts_only_the_last(interval: Interval) -> None:
    src = source()
    starts = unit_starts(src.time, interval)
    moves = moves_of(src)
    lengths = np.diff(np.r_[starts, moves])
    order = pick(starts, moves, "iid", 1, 9)
    assert len(order) == moves
    at = 0
    while at < moves:
        unit = int(np.searchsorted(starts, int(order[at]), side="right")) - 1
        assert order[at] == starts[unit]  # a unit starts where the last one ended
        take = min(int(lengths[unit]), moves - at)
        np.testing.assert_array_equal(order[at : at + take], starts[unit] + np.arange(take))
        at += take
    np.testing.assert_array_equal(pick(starts, moves, "iid", 1, 9), order)  # same seed
    assert not np.array_equal(pick(starts, moves, "iid", 1, 10), order)


def test_fixed_blocks_are_runs_of_consecutive_days_mod_the_range() -> None:
    src = source()
    moves = moves_of(src)  # 599: 28 blocks of 21 and the 29th cut to 11
    order = pick(unit_starts(src.time, "day"), moves, "blocks", 21, 5)
    for block in np.split(order, np.arange(21, moves, 21)):
        np.testing.assert_array_equal((block - block[0]) % moves, np.arange(len(block)))
    assert len(order) == moves


def test_stationary_blocks_have_the_stated_mean_length() -> None:
    # Long draws: the blocks' lengths are geometric, mean b (Politis-Romano).
    moves, block = 200_000, 12
    starts = np.arange(moves)  # a unit a move
    order = pick(starts, moves, "stationary", block, 1)
    continued = (order[1:] - order[:-1]) % moves == 1
    # A new start that lands on the next unit by chance (1 in 200,000) reads as a continuation.
    mean = moves / (1 + np.count_nonzero(~continued))
    assert mean == pytest.approx(block, rel=0.03)  # se of the mean ~ b/sqrt(16,000) ~ 0.8%
    assert pick(starts, 50, "stationary", 1, 1).shape == (50,)


def test_a_permutation_of_weeks_keeps_whole_weeks_and_the_total_return() -> None:
    src = source()
    d = definition(interval="week", block_days=4)
    copy = resampled(src, d).frame
    starts = unit_starts(src.time, "week")
    order = pick(starts, moves_of(src), "permutation", 4, 3)
    np.testing.assert_array_equal(np.sort(order), np.arange(moves_of(src)))
    assert not np.array_equal(order, np.arange(moves_of(src)))
    assert copy.close[-1] == pytest.approx(src.close[-1], rel=1e-12)
    for run in _runs(order):
        assert run[0] in starts  # every run starts a week


def test_a_bootstrap_changes_the_total_return() -> None:
    src = source()
    for method in ("iid", "blocks", "stationary"):
        copy = resampled(src, definition(method=method)).frame
        assert copy.close[-1] != pytest.approx(src.close[-1], rel=1e-6)
        np.testing.assert_array_equal(copy.time, src.time)
        assert copy.close[0] == src.close[0]


def golden(
    src: BarFrame, order: IntArray, rescale: tuple[float, float] | None
) -> tuple[FloatArray, ...]:
    """The rebuild by a scalar loop from an order of moves, with the rescale written out."""
    ratios = [
        [float(col[k + 1]) / float(src.close[k]) for k in range(len(src) - 1)]
        for col in (src.open, src.high, src.low, src.close)
    ]
    picked = [[r[int(k)] for k in order] for r in ratios]
    if rescale is not None:
        mean, sd = rescale
        rets = [c - 1 for c in picked[3]]
        bar = sum(rets) / len(rets)
        hat = (sum((x - bar) ** 2 for x in rets) / len(rets)) ** 0.5
        picked = [[max(1 + mean + (x - 1 - bar) * sd / hat, 0.01) for x in r] for r in picked]
    o, h, lo, c = ([float(col[0])] for col in (src.open, src.high, src.low, src.close))
    for k in range(len(order)):
        prev = c[-1]
        o.append(prev * picked[0][k])
        h.append(max(prev * picked[1][k], o[-1], prev * picked[3][k]))
        lo.append(min(prev * picked[2][k], o[-1], prev * picked[3][k]))
        c.append(prev * picked[3][k])
    h[0], lo[0] = max(h[0], o[0], c[0]), min(lo[0], o[0], c[0])
    return tuple(np.array(x) for x in (o, h, lo, c))


@pytest.mark.parametrize(
    ("method", "interval", "block", "rescale"),
    [
        ("iid", "day", 1, None),
        ("blocks", "week", 3, None),
        ("stationary", "month", 2, None),
        ("permutation", "day", 21, (10.0, 20.0)),
        ("stationary", "day", 21, (-20.0, 60.0)),
        ("blocks", "month", 3, (5.0, 15.0)),
    ],
)
def test_the_rebuild_matches_the_golden_model(
    method: Method, interval: Interval, block: int, rescale: tuple[float, float] | None
) -> None:
    src = source()
    changes: dict[str, object] = {"method": method, "interval": interval, "block_days": block}
    target = None
    if rescale is not None:
        changes |= {"rescale_mean_pct": rescale[0], "rescale_vol_pct": rescale[1]}
        per_year = moves_of(src) / ((src.time[-1] - src.time[0]) / (365.25 * SECONDS_PER_DAY))
        target = ((1 + rescale[0] / 100) ** (1 / per_year) - 1, rescale[1] / 100 / per_year**0.5)
    d = definition(**changes)
    copy = resampled(src, d).frame
    order = pick(unit_starts(src.time, interval), moves_of(src), method, block, 3)
    for got, want in zip(
        (copy.open, copy.high, copy.low, copy.close), golden(src, order, target), strict=True
    ):
        np.testing.assert_allclose(got, want, rtol=1e-12)


@pytest.mark.parametrize("method", METHODS)
def test_the_rescale_hits_the_mean_and_volatility_on_the_path(method: Method) -> None:
    src = source(800)
    d = definition(method=method, rescale_mean_pct=12.0, rescale_vol_pct=30.0)
    drawn = resampled(src, d)
    r = drawn.frame.close[1:] / drawn.frame.close[:-1] - 1
    per_year = moves_of(src) / ((src.time[-1] - src.time[0]) / (365.25 * SECONDS_PER_DAY))
    assert drawn.floored == 0
    np.testing.assert_allclose(r.mean(), 1.12 ** (1 / per_year) - 1, rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(r.std(), 0.30 / np.sqrt(per_year), rtol=1e-9)
    assert (1 + r.mean()) ** per_year == pytest.approx(1.12, rel=1e-9)
    assert validate_bars(drawn.frame)[1].ok


def test_the_floor_catches_a_rescale_too_wide_and_is_counted() -> None:
    src = source(300)
    d = definition(end=date(2011, 3, 1), rescale_mean_pct=-50.0, rescale_vol_pct=100.0)
    # Scaled by hand past -99% a day: the stored bounds stop short, so call the rebuild's way.
    drawn = resampled(_spiky(src), d)
    assert drawn.floored >= 1
    ratios = drawn.frame.close[1:] / drawn.frame.close[:-1]
    assert ratios.min() >= FLOOR_RATIO - 1e-15
    assert validate_bars(drawn.frame)[1].ok


def _spiky(src: BarFrame) -> BarFrame:
    """The source with one day falling 95%: scaled up by a large volatility it passes -99%."""
    close = src.close.copy()
    close[150:] *= 0.05
    return BarFrame.from_columns(
        time=src.time,
        open=np.r_[src.open[:150], close[150:]],
        high=np.r_[src.high[:150], close[150:] * 1.001],
        low=np.r_[src.low[:150], close[150:] * 0.999],
        close=close,
        volume=src.volume,
    )


@settings(max_examples=60, deadline=None)
@given(
    n=st.integers(120, 700),
    method=st.sampled_from(METHODS),
    interval=st.sampled_from(INTERVALS),
    block=st.integers(1, 6),
    seed=st.integers(0, 1_000_000),
    rescale=st.booleans(),
)
def test_every_draw_keeps_the_dates_the_length_and_valid_bars(
    n: int, method: Method, interval: Interval, block: int, seed: int, rescale: bool
) -> None:
    src = source(n, seed % 7)
    units = len(unit_starts(src.time, interval))
    if method != "iid" and block >= units:
        block = 1
    if method == "permutation" and units < 2:
        return
    changes: dict[str, object] = {
        "method": method,
        "interval": interval,
        "block_days": block,
        "seed": seed,
        "end": date(2013, 12, 31),
    }
    if rescale:
        changes |= {"rescale_mean_pct": 8.0, "rescale_vol_pct": 25.0}
    drawn = resampled(src, definition(**changes))
    np.testing.assert_array_equal(drawn.frame.time, src.time)
    assert drawn.units == units
    assert validate_bars(drawn.frame)[1].ok
    order = pick(unit_starts(src.time, interval), n - 1, method, block, seed)
    assert order.min() >= 0
    assert order.max() < n - 1


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"interval": "month", "block_days": 40}, "Blocks of 40 months leave one block of 36"),
        ({"interval": "week", "method": "blocks", "block_days": 200}, "nothing to draw"),
    ],
)
def test_the_range_needs_two_blocks_of_units(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        source_slice(definition(**changes), source(800))


def test_iid_takes_any_block_and_the_rescale_comes_in_pairs() -> None:
    assert len(source_slice(definition(method="iid", block_days=1000), source())) == 600
    with pytest.raises(ValueError, match="come together"):
        definition(rescale_mean_pct=5.0)


def test_the_learn_pages_rescaled_example() -> None:
    # docs/indicators/synthetic-symbols.md: the copy 100, 80, 100, 120, 108 rescaled to 9% and 22%.
    close = np.array([100.0, 120.0, 108.0, 86.4, 108.0])
    src = BarFrame.from_columns(
        time=days("2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"),
        open=close,
        high=close,
        low=close,
        close=close,
    )
    rescaled = definition(block_days=2, seed=0, rescale_mean_pct=9.0, rescale_vol_pct=22.0)
    got = resampled(src, rescaled)
    np.testing.assert_allclose(
        got.frame.close, [100.0, 98.5968, 99.8788, 100.8773, 100.0679], atol=1e-4
    )
    shown = [f"{c:.2f}" for c in got.frame.close]
    shows("synthetic-symbols", f"100, {shown[1]},", ", ".join(shown[2:]))


def test_a_copy_far_below_its_source_gains_price_digits() -> None:
    src = np.array([50.0, 120.0])
    assert copy_decimals(src, np.array([60.0, 300.0]), 2) == 2  # the same decade or above
    assert copy_decimals(src, np.array([0.004, 9.0]), 2) == 6  # 10 to 0.001: four more
    assert copy_decimals(src, np.array([1e-12, 1.0]), 2) == 8  # at most 8
