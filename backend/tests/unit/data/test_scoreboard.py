"""The Alpaca-against-Yahoo scoreboard (ADR 0042)."""

from __future__ import annotations

import math

import pytest

from app.data.scoreboard import compare
from app.models.bars import BarFrame


def frame(times: list[int], closes: list[float], volumes: list[float]) -> BarFrame:
    return BarFrame.from_columns(
        time=times, open=closes, high=closes, low=closes, close=closes, volume=volumes
    )


def test_common_bars_differences_and_missing_bars() -> None:
    alpaca = frame([0, 60, 120, 180], [100.0, 100.0, 200.0, 50.0], [10.0, 20.0, 30.0, 40.0])
    yahoo = frame([60, 120, 240], [100.1, 200.0, 50.0], [10.0, 15.0, 5.0])
    score = compare(alpaca, yahoo)
    # Common span 60..180: Alpaca has 60, 120, 180; Yahoo 60, 120 (240 is outside the span).
    assert (score.common, score.only_alpaca, score.only_yahoo) == (2, 1, 0)
    assert score.close_bp_max == pytest.approx(1e4 * 0.1 / 100.1)
    assert score.close_bp_median == pytest.approx(1e4 * 0.1 / 100.1 / 2)
    assert score.volume_ratio_median == pytest.approx((2.0 + 2.0) / 2)


def test_no_overlap_reports_nothing_common() -> None:
    score = compare(frame([0], [1.0], [1.0]), BarFrame.empty())
    assert score.common == 0
    assert math.isnan(score.close_bp_median)
