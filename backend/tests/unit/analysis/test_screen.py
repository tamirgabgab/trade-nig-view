"""The free screener's fields and filter logic (LP9) against hand values."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis.screen import Fields, judge
from app.backtest.signals import IndicatorSource
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, Interval
from app.models.screens import FilterGroup, ScreenOperand

DAY0 = 1_700_000_000 // SECONDS_PER_DAY * SECONDS_PER_DAY


def frame(close: list[float], volume: list[float] | None = None) -> BarFrame:
    c = np.asarray(close, dtype=np.float64)
    o = np.concatenate(([c[0]], c[:-1])) + 0.5  # a gap up of 0.5 each day
    t = DAY0 + SECONDS_PER_DAY * np.arange(len(c), dtype=np.int64)
    v = np.asarray(volume if volume is not None else [100.0] * len(c), dtype=np.float64)
    return BarFrame(t, o, np.maximum(o, c) + 1, np.minimum(o, c) - 1, c, c, v)


def fields(f: BarFrame, has_volume: bool = True, sector: int = 2) -> Fields:
    source = IndicatorSource(f, Interval.D1, lambda _iv: f, ())
    closes = (f.time + SECONDS_PER_DAY).astype(np.float64)
    return Fields(
        f, lambda i, p: source(i, None, p), closes, float(closes[-1]) + 43_200, sector, has_volume
    )


def groups(*rows: Any, op: str = "and") -> list[FilterGroup]:
    return [FilterGroup.model_validate({"op": op, "rows": list(rows)})]


def row(left: dict[str, Any], op: str, right: dict[str, Any]) -> dict[str, Any]:
    return {"left": left, "op": op, "right": right}


def outputs(f: BarFrame, *more: Mapping[str, FloatArray]) -> list[Mapping[str, FloatArray]]:
    return [*more, fields(f)]


# --- Fields ---------------------------------------------------------------------------------------


def test_change_gap_and_age() -> None:
    f = frame([10, 11, 12.1])
    got = fields(f)
    assert got["change_pct"][-1] == pytest.approx(100 * (12.1 / 11 - 1), rel=1e-12)
    assert got["gap_pct"][-1] == pytest.approx(100 * (11.5 / 11 - 1), rel=1e-12)
    assert np.isnan(got["change_pct"][0])
    # A bar that a newer one followed is as old as it was when it closed (LK16).
    assert got["age_days"] == pytest.approx([0, 0, 0.5])
    assert got["price"][-1] == 12.1


def test_volume_ratio_is_over_the_20_bars_before() -> None:
    volume = [float(v) for v in range(1, 23)]  # 22 bars
    f = frame([10.0] * 22, volume)
    got = fields(f)["volume_ratio"]
    assert got[-1] == pytest.approx(22 / np.mean(volume[1:21]), rel=1e-12)
    assert np.isnan(got[19])  # 20 bars before are needed
    assert np.isnan(fields(f, has_volume=False)["volume_ratio"][-1])
    assert np.isnan(fields(f, has_volume=False)["volume"][-1])


def test_52_week_distances() -> None:
    rng = np.random.default_rng(1)
    close = [float(x) for x in 100 + np.cumsum(rng.normal(size=300))]
    f = frame(close)
    got = fields(f)
    high = f.high[-252:].max()
    low = f.low[-252:].min()
    assert got["from_high_52w_pct"][-1] == pytest.approx(100 * (close[-1] / high - 1), rel=1e-12)
    assert got["from_low_52w_pct"][-1] == pytest.approx(100 * (close[-1] / low - 1), rel=1e-12)
    assert np.isnan(got["from_high_52w_pct"][250])


def test_atr_pct_and_sector() -> None:
    f = frame([10.0 + (i % 3) for i in range(40)])
    got = fields(f, sector=4)
    source = IndicatorSource(f, Interval.D1, lambda _iv: f, ())
    atr = source("atr", None, {})["atr"]
    assert got["atr_pct"][-1] == pytest.approx(100 * atr[-1] / f.close[-1], rel=1e-12)
    assert got["sector"][-1] == 4


# --- Filters --------------------------------------------------------------------------------------


def test_and_or_xor() -> None:
    f = frame([10, 11, 12])  # change ≈ 9.09%, price 12
    up = row({"field": "change_pct"}, "gt", {"value": 5})
    big = row({"field": "price"}, "gt", {"value": 100})
    cheap = row({"field": "price"}, "lt", {"value": 20})
    out = outputs(f)
    assert judge(groups(up, cheap), f, out).passed is True
    assert judge(groups(up, big), f, out).passed is False
    assert judge(groups(big, up, op="or"), f, out).passed is True
    assert judge(groups(up, cheap, op="xor"), f, out).passed is False  # two true: even
    assert judge(groups(up, cheap, big, op="xor"), f, out).passed is False
    assert judge(groups(up, big, op="xor"), f, out).passed is True
    assert judge(groups(up, cheap, up, op="xor"), f, out).passed is True  # three: odd
    every = [*groups(up), *groups(big, cheap, op="or")]
    assert judge(every, f, out).passed is True
    assert judge([], f, out).passed is True


def test_a_nan_is_undecided_not_false() -> None:
    f = frame([10.0] * 30)  # too young for the 52-week distance
    young = row({"field": "from_high_52w_pct"}, "lt", {"value": 0})
    fails = row({"field": "price"}, "gt", {"value": 100})
    passes = row({"field": "price"}, "lt", {"value": 100})
    out = outputs(f)
    verdict = judge(groups(young), f, out)
    assert verdict.passed is None
    assert isinstance(verdict.missing, ScreenOperand)
    assert verdict.missing.field == "from_high_52w_pct"
    assert judge(groups(young, fails), f, out).passed is False  # AND: one false decides
    assert judge(groups(young, passes), f, out).passed is None
    assert judge(groups(young, passes, op="or"), f, out).passed is True  # OR: one true decides
    assert judge(groups(young, fails, op="or"), f, out).passed is None
    assert judge(groups(young, passes, op="xor"), f, out).passed is None
    # A decided group that fails decides the whole screen, whatever the undecided one.
    assert judge([*groups(young), *groups(fails)], f, out).passed is False


def test_crosses_read_the_bar_before() -> None:
    ema = {"ma": np.array([10.5, 10.5, 10.5, 10.5])}
    f = frame([10, 10, 10, 11])
    above = row({"field": "price"}, "crosses_above", {"indicator": 0, "output": "ma"})
    assert judge(groups(above), f, outputs(f, ema)).passed is True
    f2 = frame([10, 10, 11, 11.5])
    assert judge(groups(above), f2, outputs(f2, ema)).passed is False  # crossed a bar earlier
    half = {"ma": np.array([np.nan, np.nan, np.nan, 10.5])}
    assert judge(groups(above), f, outputs(f, half)).passed is None  # nothing at t - 1


def test_a_field_on_the_right_and_ago() -> None:
    f = frame([10, 12, 11])
    out = outputs(f)
    assert judge(groups(row({"field": "price"}, "lt", {"field": "price", "ago": 1})), f, out).passed
    assert judge(groups(row({"field": "regime"}, "in", {"values": [1]})), f, out).passed is None


@settings(max_examples=40, deadline=None)
@given(
    st.lists(st.floats(1, 1000), min_size=30, max_size=60),
    st.integers(1, 10),
    st.integers(0, 2),
)
def test_no_lookahead(close: list[float], later: int, which: int) -> None:
    """A field's value at bar t, and so the verdict there, is the same whatever bars come
    after it."""
    f = frame(close)
    n = len(close) - later
    cut = f.take(slice(0, n))
    full = fields(f)
    for key in ("price", "change_pct", "gap_pct", "volume", "volume_ratio", "atr_pct", "sector"):
        np.testing.assert_array_equal(fields(cut)[key], full[key][:n])
    rows = [
        row({"field": "change_pct"}, "gt", {"value": 0}),
        row({"field": "atr_pct"}, "lt", {"field": "change_pct"}),
        row({"field": "price"}, "crosses_above", {"field": "price", "ago": 3}),
    ]
    gs = groups(rows[which], rows[(which + 1) % 3], op="or")
    sliced = {key: full[key][:n] for key in ("price", "change_pct", "atr_pct")}
    assert judge(gs, cut, [sliced]) == judge(gs, cut, outputs(cut))
