"""The news event study (E9): excess returns, which unusual days count, the bands on hand
vectors, and the golden model on generated histories."""

from __future__ import annotations

import math
from typing import cast

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis.news_study import AFTER, BEFORE, OFFSETS, excess, study
from tests.golden.harness import compare
from tests.golden.news_models import golden_study

NAN = math.nan


def test_the_excess_return_takes_spys_away() -> None:
    close = np.array([100.0, 110.0, 99.0])
    spy = np.array([400.0, 440.0, 440.0])
    a = excess(close, spy)
    assert math.isnan(a[0])
    assert a[1] == pytest.approx(0.0, abs=1e-15)  # up 10 % on a day SPY rose 10 %
    assert a[2] == pytest.approx(math.log(0.9))
    np.testing.assert_allclose(excess(close, None)[1:], np.diff(np.log(close)))
    assert np.isnan(excess(close, np.array([400.0, NAN, 440.0]))[1:]).all()  # SPY missing


def test_each_offset_by_hand() -> None:
    a = np.full(40, 0.01)  # every other day up 1 % against SPY
    a[0] = NAN  # the first day has no return
    unusual = np.zeros(40, dtype=bool)
    unusual[[10, 25]] = True
    a[10], a[11] = 0.06, -0.03  # one news day up 6 %, the day after down 3 %
    a[25], a[26] = -0.06, 0.03  # the other the other way
    s = study(a, unusual)
    assert s.events.tolist() == [10, 25]
    k0, k1 = OFFSETS.index(0), OFFSETS.index(1)
    assert s.signed.mean[k0] == pytest.approx(0.0)  # no direction on average
    assert s.absolute.mean[k0] == pytest.approx(0.06)  # but 6 % moves
    assert s.signed.mean[k1] == pytest.approx(0.0)
    assert s.absolute.mean[k1] == pytest.approx(0.03)
    se = math.sqrt((0.06**2 + 0.06**2) / 1) / math.sqrt(2)
    assert s.signed.hi[k0] == pytest.approx(1.96 * se)
    assert s.absolute.lo[k0] == pytest.approx(0.06)  # both moved 6 %: no spread
    assert s.signed.mean[0] == pytest.approx(0.01)  # five days before: an ordinary day
    others = np.delete(a[1:], [9, 24])
    assert s.other_signed == pytest.approx(others.mean())
    assert s.other_absolute == pytest.approx(np.abs(others).mean())


def test_an_unusual_day_in_anothers_after_days_or_too_near_an_end_is_not_counted() -> None:
    a = np.full(60, 0.01)
    a[0] = NAN
    unusual = np.zeros(60, dtype=bool)
    unusual[[3, 12, 20, 30, 40, 55]] = True
    a[33] = NAN  # in 30's window (days 25 to 40), not in 40's (35 to 50)
    s = study(a, unusual)
    # 3: five days before it reach the first day (no return); 12: counted; 20: within 12's
    # ten days after; 30: a missing day in its window; 40: counted; 55: fewer than ten after.
    assert s.events.tolist() == [12, 40]
    assert (BEFORE, AFTER) == (5, 10)


def test_no_or_one_event_gives_no_interval() -> None:
    a = np.full(30, 0.01)
    none = study(a, np.zeros(30, dtype=bool))
    assert len(none.events) == 0
    assert np.isnan(none.signed.mean).all()
    one = np.zeros(30, dtype=bool)
    one[10] = True
    s = study(a, one)
    assert s.signed.mean[0] == pytest.approx(0.01)
    assert np.isnan(s.signed.lo).all()


@settings(max_examples=60, deadline=None)
@given(
    st.lists(st.floats(-0.08, 0.08), min_size=2, max_size=120),
    st.lists(st.floats(-0.03, 0.03), min_size=120, max_size=120),
    st.lists(st.booleans(), min_size=120, max_size=120),
    st.booleans(),
)
def test_the_golden_model(
    moves: list[float], spy_moves: list[float], flags: list[bool], against_spy: bool
) -> None:
    n = len(moves)
    close = 100 * np.exp(np.cumsum(moves))
    spy = 400 * np.exp(np.cumsum(spy_moves[:n]))
    unusual = np.array(flags[:n])
    s = study(excess(close, spy if against_spy else None), unusual)
    gold = golden_study(close.tolist(), spy.tolist() if against_spy else None, flags[:n])
    assert s.events.tolist() == gold["events"]
    for name, band in (("signed", s.signed), ("absolute", s.absolute)):
        mean, lo, hi = cast("tuple[list[float], ...]", gold[name])
        compare(band.mean, np.asarray(mean))
        compare(band.lo, np.asarray(lo))
        compare(band.hi, np.asarray(hi))
    compare(np.array([s.other_signed, s.other_absolute]),
            np.array([gold["other_signed"], gold["other_absolute"]]))  # fmt: skip
