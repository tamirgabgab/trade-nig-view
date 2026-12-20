"""Properties of TY8's fan (``app.planner.fan``): the months drawn start at 0, rise, are at most
241 and end with the end day; the bands are ordered; the shares of being best sum to 1 every month;
P(X > Y) + P(Y > X) = 1 (a tie counting half each way); and a copy of an option ties with it."""

from __future__ import annotations

import itertools
from datetime import date, timedelta

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from app.planner import fan
from app.planner.deposits import EPOCH, add_months, day_number

days = st.integers(day_number(date(1950, 1, 1)), day_number(date(2100, 1, 1)))


@given(days, st.integers(1, 365 * 60))
def test_the_months_rise_from_zero_to_the_end(first: int, span: int) -> None:
    end = first + span
    months = fan.drawn_months(first, end)
    start = EPOCH + timedelta(days=first)
    assert len(months) <= fan.POINTS + 1
    assert all(b > a for a, b in itertools.pairwise(months))
    assert months[0] in (0, 1)
    assert day_number(add_months(start, months[-1])) >= end
    if len(months) > 1:
        assert months[0] == 0
        assert day_number(add_months(start, months[-2])) < end


@st.composite
def realizations(draw: st.DrawFn) -> np.ndarray:
    rng = np.random.default_rng(draw(st.integers(0, 2**31 - 1)))
    shape = (draw(st.integers(1, 40)), draw(st.integers(2, 4)), draw(st.integers(1, 30)))
    # Rounded, so ties happen.
    return np.round(rng.normal(1e6, 3e5, shape), -5)


@given(realizations())
def test_the_bands_are_ordered_and_the_odds_add_up(values: np.ndarray) -> None:
    found = fan.fan(values, values, (0, 1))
    assert np.all(np.diff(found.bands, axis=0) >= 0)
    np.testing.assert_allclose(found.best.sum(axis=0), 1.0, rtol=1e-12)
    np.testing.assert_allclose(found.lead + fan.fan(values, values, (1, 0)).lead, 1.0)
    assert np.all((found.lead >= 0) & (found.lead <= 1))


@given(realizations())
def test_a_copy_ties_with_its_option(values: np.ndarray) -> None:
    copied = np.concatenate([values, values[:, :1]], axis=1)
    found = fan.fan(copied, copied, (0, copied.shape[1] - 1))
    np.testing.assert_allclose(found.lead, 0.5)
    np.testing.assert_allclose(found.best[0], found.best[-1])
