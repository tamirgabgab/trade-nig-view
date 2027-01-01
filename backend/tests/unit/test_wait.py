"""TX3 (ADR 0311): the price that uses a wait up, against its closed form and by hand; the share of
the past; and the interest of an advance put off."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger.tax import Income, Taxed
from app.ledger.wait import ENOUGH, Side, even_price, past, put_off

NOW, LATER = date(2027, 12, 20), date(2028, 1, 1)


def _taxed(sold: list[tuple[date, float]], income: float | None = None) -> Taxed:
    got = None if income is None else Income(income, 2027)
    return Taxed([(d, v, True) for d, v in sold], [], [], None, 0.25, 0.25, income=got)


def _stays(
    base: Taxed, day: date, units: float, cost: float, fee: float = 0.0
) -> Callable[..., float]:
    """What stays of ``units`` that cost ``cost`` each, sold on ``day``, by the price; an unused
    loss worth 0 or ``later``."""

    def stays(price: float, later: float = 0.0) -> float:
        gross = units * price
        got = base.added(day.year, [(day, gross * (1 - fee) - units * cost, True)])
        return Side(gross, gross * fee, got.tax, got.left).stays(later)

    return stays


def test_a_gain_that_waits_out_of_the_surtax() -> None:
    """600,000 a year and 300,000 of gains: 40,000 more pay 3% of surtax, 1,200, and nothing of it
    in January. 100 units at 1,000 may then fall by 1,200 / (100 x 0.75) = 16."""
    base = _taxed([(date(2027, 5, 1), 300_000)], income=600_000)
    now, later = (_stays(base, d, 100, 600) for d in (NOW, LATER))
    assert (now(1000), later(1000)) == (pytest.approx(88_800), pytest.approx(90_000))
    assert even_price(later, now(1000), 1000) == pytest.approx(984)


def test_a_loss_that_this_years_gains_would_use() -> None:
    """A loss of 20,000 takes 5,000 off this year and nothing off a year with no gains: the 100
    units at 600 must rise by 50, a shekel a shekel, for the loss is taxed at nothing. With gains
    enough in January it saves the same there, and waiting costs only the time."""
    base = _taxed([(date(2027, 5, 1), 30_000)])
    now, later = (_stays(base, d, 100, 800) for d in (NOW, LATER))
    assert (now(600), later(600)) == (pytest.approx(65_000), pytest.approx(60_000))
    assert even_price(later, now(600), 600) == pytest.approx(650)
    assert later(600, 0.25) == pytest.approx(now(600, 0.25))


@given(
    units=st.integers(1, 5_000),
    cost=st.floats(1, 500),
    up=st.floats(1.5, 4),
    fee=st.floats(0, 0.02),
    worth=st.floats(0, 0.1),
)
def test_the_closed_form_where_all_of_the_gain_is_taxed(
    units: int, cost: float, up: float, fee: float, worth: float
) -> None:
    """p - p* = W / (U (1 - fee)(1 - tax)) while the later sale is still a gain."""
    price = cost * up
    later = _stays(_taxed([]), LATER, units, cost, fee)
    more = worth * units * price * 0.2
    even = even_price(later, later(price) - more, price)
    assert even is not None
    assert price - even == pytest.approx(
        more / (units * (1 - fee) * 0.75), rel=1e-5, abs=1e-6 * price
    )
    assert later(even) == pytest.approx(later(price) - more, rel=1e-8)


def test_a_price_that_is_never_even() -> None:
    assert even_price(lambda p: p + 100, 50, 10) == 0.0  # more even for nothing
    assert even_price(lambda p: -1.0, 50, 10) is None  # the fee takes all of it


def test_the_past_is_counted_by_hand() -> None:
    """12 days of 100, 90, 100, 90...: over one day 6 of the 11 periods fall by a tenth, over two
    none does."""
    days = np.arange(100, 112)
    close = np.array([100.0, 90.0] * 6)
    got = past(days, close, 0.9, 1)
    assert got is not None
    assert (got.share, got.periods, got.since) == (pytest.approx(6 / 11), 11, 100)
    up = past(days, close, 1.11, 1)
    assert up is not None
    assert up.share == pytest.approx(5 / 11)  # 100 / 90 is a rise of 11.1%
    none = past(days, close, 0.9, 2)
    assert none is not None
    assert none.share == 0.0


def test_a_period_ends_at_its_last_close_and_a_short_past_says_nothing() -> None:
    """A weekend has Friday's close; and five periods have to fit one after another."""
    days = np.array([1, 2, 5, 6, 7, 8, 9])  # no 3 and 4
    close = np.array([100.0, 100.0, 50.0, 50.0, 50.0, 50.0, 50.0])
    got = past(days, close, 0.5, 1)
    assert got is not None
    assert (got.share, got.periods) == (0.0, 6)  # from day 2 to day 3: still its own close
    assert past(days, close, 0.5, 2) is None
    assert days[-1] - days[0] < ENOUGH * 2
    assert past(days[:0], close[:0], 0.5, 1) is None


def test_an_advance_put_off_from_july_to_january() -> None:
    """10,000 over the 184 days from 31 July to 31 January, at 3.25% a year."""
    days = (date(2028, 1, 31) - date(2027, 7, 31)).days
    assert days == 184
    assert put_off(10_000, 10_000, 0.0325, days) == pytest.approx(162.54, abs=0.01)
    assert put_off(10_000, 10_000, 0.0, days) == 0.0
    # Only the part both have: one that a loss covers on one side is not put off.
    assert put_off(10_000, 14_000, 0.0325, days) == put_off(10_000, 10_000, 0.0325, days)
    assert put_off(0, 10_000, 0.0325, days) == put_off(-5_000, 10_000, 0.0325, days) == 0.0
    # What a loss takes off an advance, half a year later.
    assert put_off(-10_000, -12_000, 0.0325, days) == pytest.approx(-162.54, abs=0.01)
