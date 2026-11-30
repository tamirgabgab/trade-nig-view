"""Opening range: hand vectors on 5-minute bars (the range ends, sessions reset), daily bars."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np

from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.unit.indicators.test_composites import arr

NAN = np.nan
OR = CATALOG["opening_range"]


def ts(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp())


def frame(times: list[str], high: list[float], low: list[float]) -> BarFrame:
    close = [(h + lo) / 2 for h, lo in zip(high, low, strict=True)]
    t = np.array([ts(x) for x in times])
    bars = BarFrame.from_columns(time=t, open=close, high=high, low=low, close=close)
    return bars.with_session(t // 86_400)


def test_fifteen_minutes_of_five_minute_bars_then_a_new_session() -> None:
    bars = frame(
        ["2026-03-02T14:30", "2026-03-02T14:35", "2026-03-02T14:40", "2026-03-02T14:45",
         "2026-03-02T14:50", "2026-03-03T14:30", "2026-03-03T14:35", "2026-03-03T14:50"],
        high=[10, 12, 11, 15, 9, 20, 21, 25], low=[9, 8, 10, 14, 7, 19, 18, 24],
    )  # fmt: skip
    out = OR.run(bars, {"minutes": 15})
    # Day 1: the bars from 14:30 to 14:40 are the range (high 12, low 8), known at the close of
    # 14:40 (a 5-minute bar ending at 14:45), so a close above 12 at 14:45 crosses it (V1a-6).
    # Day 2: 14:40 is missing, so 14:30 and 14:35 (high 21, low 18) are known from 14:50.
    np.testing.assert_array_equal(out["high"], arr(NAN, NAN, 12, 12, 12, NAN, NAN, 21))
    np.testing.assert_array_equal(out["low"], arr(NAN, NAN, 8, 8, 8, NAN, NAN, 18))


def test_a_bar_longer_than_the_range_is_the_range() -> None:
    bars = frame(
        ["2026-03-02T14:30", "2026-03-02T15:30", "2026-03-03T14:30", "2026-03-03T15:30"],
        high=[5, 9, 7, 8], low=[4, 1, 6, 2],
    )  # fmt: skip
    out = OR.run(bars, {"minutes": 30})
    # The first bar's length is not known yet: its range is known from the next bar. From then
    # on a bar is an hour, so the second session's first bar closes its own range.
    np.testing.assert_array_equal(out["high"], arr(NAN, 5, 7, 7))
    np.testing.assert_array_equal(out["low"], arr(NAN, 4, 6, 6))


def test_a_session_that_ends_inside_its_range_has_none() -> None:
    bars = frame(["2026-03-02T14:30", "2026-03-02T14:35"], high=[5, 6], low=[4, 3])
    out = OR.run(bars, {"minutes": 30})
    assert np.isnan(out["high"]).all()


def test_daily_bars_have_no_session_and_no_range() -> None:
    close = [1.0, 2.0, 3.0]
    bars = BarFrame.from_columns(
        time=[0, 86_400, 172_800], open=close, high=close, low=close, close=close
    )
    out = OR.run(bars, {"minutes": 30})
    assert np.isnan(out["high"]).all()
    assert np.isnan(out["low"]).all()
