"""Golden models vs ``app.analysis.realized`` (E6): every bar of every data set,
``rtol=1e-9, atol=1e-12`` (variances of about 1e-4: the absolute tolerance is 1e-8 of a value)."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import realized
from app.analysis import volatility as vol
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY
from tests.golden.realized_models import (
    daily_from,
    five_minute_bars,
    golden_daily_rv,
    golden_har_series,
    golden_known,
    golden_qlike,
    golden_sigma_window,
)

CALENDAR = nyse_hours()
#: The calendar row of 2022-01-03: the sessions after it hold half days (the days after
#: Thanksgiving, Christmas Eve) and every kind of week.
FIRST = int(np.searchsorted(CALENDAR[0], 18_995))
#: seed -> (sessions, share of the bars missing)
SETS = {"clean": (11, 700, 0.0), "gaps": (12, 700, 0.03), "short": (13, 110, 0.0)}
RTOL, ATOL = 1e-9, 1e-12


def _rv(name: str) -> tuple[np.ndarray, np.ndarray]:
    seed, count, drop = SETS[name]
    five = five_minute_bars(CALENDAR, FIRST, count, seed, drop=drop)
    assert five.session is not None
    days = daily_from(five).time // SECONDS_PER_DAY
    dut = realized.daily_rv(five, days, CALENDAR)
    gold = golden_daily_rv(
        five.time.tolist(),
        five.open.tolist(),
        five.close.tolist(),
        five.session.tolist(),
        days.tolist(),
        tuple(c[FIRST - 1 : FIRST + count + 1].tolist() for c in CALENDAR),
    )
    return dut, np.array(gold)


@pytest.mark.parametrize("data", sorted(SETS))
def test_the_realized_variance_matches_the_golden_model_on_every_day(data: str) -> None:
    dut, gold = _rv(data)
    np.testing.assert_allclose(dut, gold, rtol=RTOL, atol=ATOL, equal_nan=True)
    assert np.isnan(dut[0])  # no session before the first: no overnight move
    if data == "clean":
        assert np.isfinite(dut[1:]).all()
    if data == "gaps":  # 3 % of the bars missing: some days fall under 90 % of their slots
        assert 0 < np.isnan(dut[1:]).sum() < len(dut) - 1


@pytest.mark.parametrize("data", sorted(SETS))
@pytest.mark.parametrize("h", [1, 5, 22])
def test_the_har_rv_forecast_matches_the_golden_model_at_every_bar(data: str, h: int) -> None:
    rv, _ = _rv(data)
    dut = realized.har_series(rv, h)
    gold = np.array(golden_har_series(rv.tolist(), h))
    np.testing.assert_allclose(dut, gold, rtol=RTOL, atol=ATOL, equal_nan=True)
    if data == "clean" and h == 1:
        assert np.isfinite(dut[-1])
    if data == "short":  # 110 sessions: a fit for a day ahead, none for a week (30 x 5 pairs)
        assert np.isfinite(dut).any() == (h == 1)


@pytest.mark.parametrize("data", sorted(SETS))
@pytest.mark.parametrize("m", [1, 5, 21])
def test_the_window_and_the_known_value_match_the_golden_model(data: str, m: int) -> None:
    rv, _ = _rv(data)
    window = realized.sigma_window(rv, m)
    gold = golden_sigma_window(rv.tolist(), m)
    np.testing.assert_allclose(window, gold, rtol=RTOL, atol=ATOL, equal_nan=True)
    np.testing.assert_allclose(
        realized.known(window), golden_known(gold), rtol=RTOL, atol=ATOL, equal_nan=True
    )


@pytest.mark.parametrize("h", [1, 5])
def test_the_score_of_the_forecast_matches_the_golden_qlike(h: int) -> None:
    """The forecast against the realized variance of the next h days: QLIKE by its definition."""
    rv, _ = _rv("clean")
    forecast = realized.har_series(rv, h)
    outcome = vol.forward_mean(rv, h)
    ok = np.isfinite(forecast) & np.isfinite(outcome)
    assert ok.sum() > 300
    assert vol.qlike(outcome[ok], forecast[ok]) == pytest.approx(
        golden_qlike(outcome[ok].tolist(), forecast[ok].tolist()), rel=RTOL
    )
    naive = vol.trailing_mean(rv, h)
    # On a variance that clusters, the regression beats "the next h days as the last h".
    assert vol.qlike(outcome[ok], forecast[ok]) < vol.qlike(outcome[ok], naive[ok])
