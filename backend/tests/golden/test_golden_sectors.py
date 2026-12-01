"""Golden models vs ``app.analysis.sectors`` (E2): every bar of every golden data set, each
against SPY on the days both have, ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis.sectors import (
    PERIODS,
    common_days,
    period_return,
    relative_strength,
    trend,
)
from app.models.bars import SECONDS_PER_DAY
from tests.golden.harness import compare, golden_frames
from tests.golden.sector_models import (
    golden_common_days,
    golden_period_return,
    golden_relative_strength,
    golden_trend,
)

FRAMES = golden_frames()
DATA = sorted(FRAMES)
MARKET = "data/SPY"
WINDOWS = (2, 21, 63)


@pytest.mark.parametrize("data", DATA)
@pytest.mark.parametrize("column", ["adj_close", "close"])
def test_period_returns_match_the_golden_model_at_every_bar(data: str, column: str) -> None:
    frame = FRAMES[data]
    days = frame.time // SECONDS_PER_DAY
    prices = getattr(frame, column)
    listed, plain = days.tolist(), prices.tolist()
    for period in PERIODS:
        actual = np.array([period_return(days, prices, period, e) for e in range(len(days))])
        compare(actual, (golden_period_return(listed, plain, period, e) for e in range(len(days))))
        # A history that starts after the anchor has no return, and later ones do.
        assert np.isnan(actual[0])
        assert not np.isnan(actual[-1]) or len(days) < 800


@pytest.mark.parametrize("data", DATA)
def test_common_days_and_relative_strength_match_the_golden_models(data: str) -> None:
    frame, market = FRAMES[data], FRAMES[MARKET]
    days, ref_days = frame.time // SECONDS_PER_DAY, market.time // SECONDS_PER_DAY
    ia, ib = common_days(days, ref_days)
    want_a, want_b = golden_common_days(days.tolist(), ref_days.tolist())
    assert ia.tolist() == want_a
    assert ib.tolist() == want_b
    assert len(ia) > 250  # Tel Aviv's days and New York's still share most of a year

    price, ref = frame.adj_close[ia], market.adj_close[ib]
    rs = relative_strength(price, ref)
    compare(rs, golden_relative_strength(price.tolist(), ref.tolist()))
    for window in WINDOWS:
        compare(trend(rs, window), golden_trend(rs.tolist(), window))


def test_tel_aviv_and_new_york_share_no_sunday_and_no_friday_before_2026() -> None:
    tase, nyse = FRAMES["data/TEVA.TA"], FRAMES[MARKET]
    days = tase.time // SECONDS_PER_DAY
    ia, _ = common_days(days, nyse.time // SECONDS_PER_DAY)
    weekday = (days[ia] + 3) % 7  # 1970-01-01 was a Thursday: Monday is 0
    switch = (np.datetime64("2026-01-05") - np.datetime64("1970-01-01")).astype(int)
    assert set(weekday[days[ia] < switch].tolist()) == {0, 1, 2, 3}  # Monday to Thursday
    assert set(weekday[days[ia] >= switch].tolist()) == {0, 1, 2, 3, 4}
    assert len(ia) < len(days)  # the Sundays are Tel Aviv's alone
