"""Property tests of the realized variance and its HAR-RV forecast (E6): no lookahead, the golden
model on generated sessions (missing bars, short days, bars out of hours), non-negative, free of
the price's unit, and bounded below by the day's own move."""

from __future__ import annotations

import math

import numpy as np
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from app.analysis import realized
from app.analysis import volatility as vol
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.realized_models import golden_daily_rv, golden_har_series

STEP = realized.STEP_S
Case = tuple[BarFrame, np.ndarray, realized.Calendar]


@st.composite
def sessions(draw: st.DrawFn) -> Case:
    """A calendar of 2 to 8 sessions (some days skipped, 2 to 14 slots each) and 5m bars on it:
    most slots kept, a few bars before the open or after the close, one day off the calendar."""
    n = draw(st.integers(2, 8))
    steps = draw(st.lists(st.sampled_from([1, 1, 1, 3]), min_size=n, max_size=n))
    days = np.cumsum(steps).astype(np.int64) + 500
    slots = np.array(draw(st.lists(st.integers(2, 14), min_size=n, max_size=n)), dtype=np.int64)
    opens = days * SECONDS_PER_DAY + 34_200
    closes = opens + STEP * slots
    move = st.sampled_from([0.0, 0.0, 0.004, -0.006, 0.02, -0.03])
    time: list[int] = []
    o: list[float] = []
    c: list[float] = []
    day: list[int] = []
    price = 50.0
    for k in range(n):
        if draw(st.integers(0, 9)) == 0:  # a session without bars
            continue
        price *= math.exp(draw(move))
        for j in range(-1, int(slots[k]) + 1):  # one slot before the open, one after the close
            start = price
            price *= math.exp(draw(move))
            outside = j < 0 or j == slots[k]
            if draw(st.integers(0, 9)) < (8 if outside else 1):
                continue
            time.append(int(opens[k]) + STEP * j)
            o.append(start)
            c.append(price)
            day.append(int(days[k]))
    if draw(st.booleans()):  # a day the calendar does not know, after the last
        time.append(int(closes[-1]) + SECONDS_PER_DAY)
        o.append(price)
        c.append(price * 1.01)
        day.append(int(days[-1]) + 1)
    frame = BarFrame.from_columns(time, o, np.maximum(o, c), np.minimum(o, c), c)
    asked = np.arange(int(days[0]) - 1, int(days[-1]) + 3, dtype=np.int64)
    return frame.with_session(np.array(day, dtype=np.int64)), asked, (days, opens, closes)


def _rv(case: Case) -> np.ndarray:
    five, days, calendar = case
    return realized.daily_rv(five, days, calendar)


@settings(max_examples=150, deadline=None)
@given(case=sessions())
def test_the_realized_variance_matches_the_golden_model(case: Case) -> None:
    five, days, calendar = case
    assert five.session is not None
    gold = golden_daily_rv(
        five.time.tolist(),
        five.open.tolist(),
        five.close.tolist(),
        five.session.tolist(),
        days.tolist(),
        tuple(x.tolist() for x in calendar),
    )
    np.testing.assert_allclose(_rv(case), gold, rtol=1e-9, atol=1e-12, equal_nan=True)


@settings(max_examples=150, deadline=None)
@given(data=st.data(), case=sessions())
def test_no_lookahead_a_day_reads_only_bars_up_to_its_own_close(
    data: st.DataObject, case: Case
) -> None:
    five, days, calendar = case
    if len(five) == 0:
        return
    assert five.session is not None
    cut = data.draw(st.integers(0, len(five)))
    whole, prefix = _rv(case), realized.daily_rv(five.take(slice(0, cut)), days, calendar)
    # The days whose bars are all inside the prefix: every session before the first one cut.
    settled = days < (five.session[cut] if cut < len(five) else days[-1] + 1)
    np.testing.assert_array_equal(prefix[settled], whole[settled])
    # A later day has no bars in the prefix, or only its first ones: never a value of its own
    # that the whole history then changes (a session with bars still to come is not complete
    # unless its closing bar is already there, and then its value may only gain the missing bars).
    assert np.isnan(prefix[days > (five.session[cut - 1] if cut else days[0] - 1)]).all()


@settings(max_examples=100, deadline=None)
@given(case=sessions(), unit=st.sampled_from([0.01, 3.0, 250.0]))
def test_non_negative_free_of_the_unit_and_at_least_the_days_move(case: Case, unit: float) -> None:
    five, days, calendar = case
    rv = _rv(case)
    ok = np.isfinite(rv)
    assert (rv[ok] >= 0).all()
    scaled = BarFrame.from_columns(
        five.time, five.open * unit, five.high * unit, five.low * unit, five.close * unit
    ).with_session(five.session)
    np.testing.assert_allclose(
        realized.daily_rv(scaled, days, calendar), rv, rtol=1e-9, atol=1e-15, equal_nan=True
    )
    # Cauchy-Schwarz: n + 1 squared returns that sum to the close-to-close move r hold at least
    # r^2 / (n + 1).
    assert five.session is not None
    cal_days, opens, closes = calendar
    counted: list[int] = days[ok].tolist()
    for d in counted:
        k = int(np.searchsorted(cal_days, d))
        inside = (five.session == d) & (five.time >= opens[k]) & (five.time < closes[k])
        before = (five.session == cal_days[k - 1]) & (five.time < closes[k - 1])
        move = math.log(five.close[inside][-1] / five.close[before][-1])
        assert rv[days == d][0] >= move * move / (inside.sum() + 1) - 1e-15


@st.composite
def variances(draw: st.DrawFn) -> np.ndarray:
    """90 to 170 daily variances with up to two days missing: long enough for a first fit."""
    n = draw(st.integers(90, 170))
    rv = np.array(draw(st.lists(st.floats(1e-6, 1e-2), min_size=n, max_size=n)), dtype=np.float64)
    missing: list[int] = draw(st.lists(st.integers(0, n - 1), max_size=2))
    rv[missing] = math.nan
    return rv


@settings(max_examples=60, deadline=None)
@given(rv=variances(), h=st.sampled_from([1, 2]), cut=st.integers(0, 170))
def test_the_forecast_has_no_lookahead_and_matches_the_golden_model(
    rv: np.ndarray, h: int, cut: int
) -> None:
    whole = realized.har_series(rv, h)
    cut = min(cut, len(rv))
    np.testing.assert_array_equal(realized.har_series(rv[:cut], h), whole[:cut])
    # A variance that does not move leaves the regression without rank: the DUT then takes the
    # least-squares solution of least norm, and the golden model's elimination has no pivot. The
    # centred scatter matrix only grows as rows are added, so a first fit window of full rank
    # means every later window has full rank too.
    x, y = realized.har_design(rv, h)
    first = next((t for t in range(0, len(rv), vol.REFIT) if vol.har_fit(x, y, h, t)), None)
    if first is not None:
        rows = np.isfinite(x).all(axis=1) & np.isfinite(y) & (np.arange(len(rv)) <= first - h)
        assume(np.linalg.cond(x[rows] - x[rows].mean(axis=0) + [1, 0, 0, 0]) < 1e5)
    np.testing.assert_allclose(
        whole, golden_har_series(rv.tolist(), h), rtol=1e-9, atol=1e-12, equal_nan=True
    )
    known = realized.known(whole)
    assert (np.isfinite(known) >= np.isfinite(whole)).all()
    np.testing.assert_array_equal(known[np.isfinite(whole)], whole[np.isfinite(whole)])
