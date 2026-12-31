"""A track replaced by a new loan (MG4, ADR 0303): by hand, against the scalar model of the contract
that the early repayment is tested with, and on the published average rates."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.models.bars import FloatArray
from app.planner.average_rates import average_rate
from app.planner.deposits import add_months
from app.planner.mortgage import RateKind, Repayment, Track, annuity
from app.planner.prepay import After, early_fee
from app.planner.prepay_data import Path
from app.planner.refinance import Switch, back, may_rise, pays_below, waited
from app.planner.refinance_history import Plan, average_offer, boi_rate, nominal, sweep
from tests.unit.planner.test_prepay import KINDS, effective, scalar_after
from tests.unit.planner.test_prepay_history import MACRO

MOVES = 0.03 + 0.02 * np.sin(np.arange(400) / 7)
PRICES = np.exp(np.cumsum(0.002 + 0.004 * np.sin(np.arange(400))))
FLAT = Path(np.zeros(900), np.ones(900))


def test_two_payments_left_by_hand() -> None:
    """₪300 at 1% a month in three equal principals: ₪200 left after the first, and 102 and 101 to
    pay. At 1% a month they are worth the debt. Two payments of 100, at 0%, are worth 197.04."""
    track = Track(300.0, 3, rate=0.12, repayment=Repayment.EQUAL_PRINCIPAL)
    switch = Switch(track, Track(0.0, 2, rate=0.0), FLAT, 1, 1.01**12 - 1, fee=1.0, costs=0.5)
    worth = 100 / 1.01 + 100 / 1.01**2
    assert switch.left == pytest.approx(200)
    assert switch.above == pytest.approx(0, abs=1e-9)
    assert switch.gain() == pytest.approx(200 - worth - 1.5)
    # 2 / 1.01 is saved after a month and 1 / 1.0201 after two: 1.98 covers the 1.5 paid.
    assert back(switch.saved(), switch.cash) == 1
    # In the loan: 201 are borrowed, and only the costs are paid on the day.
    added = replace(switch, in_loan=True)
    assert (added.borrowed, added.cash) == (pytest.approx(201), 0.5)
    assert added.gain() == pytest.approx(200 - worth * 1.005 - 0.5)


OFFERS = {
    "the same term": Track(0.0, 36, rate=0.04),
    "longer, to prime": Track(0.0, 90, RateKind.PRIME, -0.004),
    "shorter, linked": Track(0.0, 12, rate=0.02, linked=True),
    "variable": Track(0.0, 60, RateKind.VARIABLE, 0.035, reset_months=24),
    "linked variable": Track(0.0, 48, RateKind.VARIABLE, 0.02, linked=True, reset_months=24),
}


@pytest.mark.parametrize("track", KINDS.values(), ids=KINDS)
@pytest.mark.parametrize("offer", OFFERS.values(), ids=OFFERS)
@pytest.mark.parametrize("in_loan", [False, True])
def test_every_kind_against_the_scalar_model(track: Track, offer: Track, in_loan: bool) -> None:
    month, fee, costs, yearly = 24, 4_000.0, 1_500.0, 0.041
    got = Switch(track, offer, Path(MOVES, PRICES), month, yearly, fee, costs, in_loan)
    before = scalar_after(track, MOVES, PRICES, 0, 0.0, After.LOWER)
    left = before[month - 1][4]
    new = replace(offer, amount=left + (fee if in_loan else 0.0))
    after = scalar_after(new, MOVES[month:], PRICES[month:], 0, 0.0, After.LOWER)
    gain, paid_back = -costs - (0.0 if in_loan else fee), list[float]()
    for k in range(1, max(track.months - month, offer.months) + 1):
        worth = (1 + yearly) ** (-k / 12)
        if track.linked:
            worth *= PRICES[month] / PRICES[month + k]
        if month + k <= track.months:
            gain += before[month + k - 1][0] * worth
        if k <= offer.months:
            gain -= after[k - 1][0] * worth
        paid_back.append(gain)
    assert got.left == pytest.approx(left, rel=1e-9)
    assert got.gain() == pytest.approx(gain, rel=1e-9, abs=1e-6)
    assert got.above + got.below() - fee - costs == pytest.approx(gain, rel=1e-9, abs=1e-6)
    short = [k for k, value in enumerate(paid_back, 1) if value < 0]
    want = None if gain < 0 else (short[-1] + 1 if short else 1)
    assert back(got.saved(), got.cash) == want


def fee_of(track: Track, month: int, amount: float, average: float) -> tuple[float, float]:
    """In all, and the reduction."""
    fee = early_fee(track, *FLAT, month, amount, After.LOWER, average=average).share
    return fee.total, fee.reduction


@pytest.mark.parametrize("seed", range(40))
def test_at_the_average_rate_only_the_reduction_is_gained(seed: int) -> None:
    """The plan's identity, on random fixed loans whose rate the average fell below."""
    rng = np.random.default_rng(seed)
    months = int(rng.integers(24, 360))
    month = int(rng.integers(0, months - 1))
    rate = rng.uniform(0.01, 0.09)
    now = rng.uniform(0.0, rate)
    track = Track(rng.uniform(1e4, 2e6), months, rate=rate)
    switch = Switch(track, Track(0.0, months - month, rate=now), FLAT, month, effective(now), 0.0)
    fee, reduction = fee_of(track, month, switch.left, effective(now))
    # Whatever the new term is, and however it is repaid.
    term, how = int(rng.integers(1, 480)), rng.choice([*Repayment][:2])
    for offer in (switch.offer, replace(switch.offer, months=term, repayment=how)):
        for in_loan in (False, True):
            got = replace(switch, offer=offer, fee=fee, in_loan=in_loan)
            assert got.gain() == pytest.approx(reduction - 60, rel=1e-9, abs=1e-6)
    assert reduction == 0 or month >= 36


#: ₪333,000 left for 20 years at 4.80%, four years old, the average 4.00% over 12.
EXAMPLE = Track(333_000 * annuity(1, 0.004, 240) / annuity(1, 0.004, 288), 288, rate=0.048)
FALLEN = Switch(EXAMPLE, Track(0.0, 240, rate=0.04), FLAT, 48, effective(0.04), 0.0)
PAID = replace(FALLEN, fee=fee_of(EXAMPLE, 48, FALLEN.left, effective(0.04))[0])


def test_the_example_of_the_plan() -> None:
    assert PAID.left == pytest.approx(333_000)
    assert PAID.fee == pytest.approx(18_953.53, abs=0.01)
    gains = {0.0425: -2_620.07, 0.04: 4_663.38, 0.038: 10_426.03, 0.035: 18_962.30}
    assert {q: round(PAID.gain(q), 2) for q in gains} == gains
    assert pays_below(PAID) == pytest.approx(0.0416042, abs=1e-7)
    assert pays_below(replace(PAID, in_loan=True)) == pytest.approx(0.04151, abs=1e-5)
    # A longer term gains below the average rate, and its payments add up to more.
    terms = {months: replace(PAID, offer=Track(0.0, months, rate=0.035)) for months in (180, 300)}
    assert {m: round(s.gain()) for m, s in terms.items()} == {180: 15_831, 300: 21_832}
    assert float(np.sum(terms[300].new().payment)) + PAID.fee == pytest.approx(519_076, abs=1)


def test_the_rate_that_pays_gains_nothing() -> None:
    for switch in (PAID, replace(PAID, costs=3_000.0), replace(PAID, in_loan=True)):
        rate = pays_below(switch)
        assert rate is not None
        assert switch.gain(rate) == pytest.approx(0, abs=0.01)
        assert switch.gain(rate - 0.001) > 0 > switch.gain(rate + 0.001)
    # Prime's is a spread, on the path of the Bank of Israel rate.
    prime = Track(EXAMPLE.amount, 288, RateKind.PRIME, -0.005)
    offer = Track(0.0, 240, RateKind.PRIME, -0.008)
    spread = pays_below(Switch(prime, offer, Path(MOVES, PRICES), 48, 0.04, 0.0))
    assert spread == pytest.approx(-0.005, abs=1e-9)
    # No rate pays for costs above all the interest that is left.
    assert pays_below(replace(PAID, costs=400_000.0)) is None


def test_the_fee_is_back_when_it_stays_covered() -> None:
    assert back(np.array([5.0, 5.0, 5.0]), 10.0) == 2
    assert back(np.array([12.0, -4.0, 5.0]), 10.0) == 3  # covered, then not, then to the end
    assert back(np.array([5.0, 4.0]), 10.0) is None
    assert back(np.array([5.0, 4.0]), 0.0) == 0
    assert back(PAID.saved(), PAID.cash) == 176
    assert back(replace(PAID, offer=Track(0.0, 240, rate=0.0425)).saved(), PAID.cash) is None


def waiting(rate: float) -> tuple[Switch, Switch]:
    now = replace(PAID, offer=Track(0.0, 240, rate=rate))
    later = replace(now, month=60, offer=Track(0.0, 228, rate=rate))
    return now, replace(later, fee=fee_of(EXAMPLE, 60, later.left, effective(0.04))[0])


def test_waiting_a_year_for_the_next_reduction() -> None:
    for rate, more in ((0.04, 1_592.67), (0.035, 49.81)):
        now, later = waiting(rate)
        worth = waited(now, later) * later.gain()
        assert worth - now.gain() == pytest.approx(more, abs=0.01)
        # The same money: a year of the old payments, then the fee and the new ones.
        paid: FloatArray = np.concatenate((now.old[:12], later.new().payment))
        paid[11] += later.fee
        assert worth == pytest.approx(now.worth(now.old) - now.worth(paid), abs=1e-6)
        rise = may_rise([(waited(now, later), later)], now.gain())
        assert rise is not None
        assert rise > 0
        assert waited(now, later) * later.gain(rate + rise) == pytest.approx(now.gain(), abs=0.01)
    assert may_rise([(1.0, PAID)], 1e9) is None


# ------------------------------------------------------------------ the average rates and history

TODAY, TAKEN = date(2026, 12, 20), date(2022, 12, 20)
FIXED = Track(1.0, 288, rate=0.048)
LINKED = Track(1.0, 288, RateKind.VARIABLE, 0.032, linked=True)
PLAN = Plan(FIXED, FIXED, True, TAKEN, 333_000.0, 0.0, 0.0)


def test_the_average_offer_is_by_the_time_its_rate_holds() -> None:
    def published(months: int, linked: bool = False) -> float:
        got = average_rate(TODAY, months, linked=linked)
        assert got is not None
        return nominal(got.rate)

    def offered(track: Track) -> float:
        got = average_offer(track, TODAY, MACRO)
        assert got is not None
        assert got.month == "2026-11"
        return got.rate

    assert effective(published(240)) == pytest.approx(0.0488207)
    assert offered(replace(FIXED, months=240)) == published(240)
    assert offered(LINKED) == published(60, linked=True)
    assert offered(replace(LINKED, months=24)) == published(24, linked=True)
    # Prime is in "up to a year"; the Bank of Israel rate was 3.25% in the month averaged.
    assert offered(Track(1.0, 240, RateKind.PRIME)) == pytest.approx(published(12) - 0.0475)
    assert average_offer(FIXED, date(2013, 4, 10), MACRO) is None


@pytest.mark.parametrize(("years", "in_loan"), [(2, False), (4, False), (6, True)])
def test_a_start_by_hand(years: int, in_loan: bool) -> None:
    """A fixed loan at the average of its day plus a margin: every step from the table's rows."""
    plan = replace(PLAN, loan_margin=0.002, offer_margin=-0.003, costs=1_000.0, in_loan=in_loan)
    starts = sweep(plan, years, TODAY, MACRO)
    got = next(s for s in starts if s.taken == date(2014, 5, 20))
    month, left = 12 * years, 288 - 12 * years
    day = add_months(got.taken, month)

    def published(on: date, months: int) -> float:
        rate = average_rate(on, months, linked=False)
        assert rate is not None
        return rate.rate

    grant, now = published(got.taken, left), published(day, left)
    rate, offered = nominal(published(got.taken, 288)) + 0.002, nominal(now) - 0.003
    payment, monthly = annuity(333_000, rate / 12, left), nominal(now) / 12

    def worth(paid: float, at: float) -> float:
        return sum(paid * (1 + at) ** -k for k in range(1, left + 1))

    discounting = worth(payment, monthly) - max(333_000, worth(payment, nominal(grant) / 12))
    reduction = {2: 0.0, 4: 0.2, 6: 0.3}[years] * max(discounting, 0.0)
    fee = max(60 + discounting - reduction, 0.0)
    new = annuity(333_000 + (fee if in_loan else 0.0), offered / 12, left)
    gain = worth(payment - new, monthly) - 1_000 - (0.0 if in_loan else fee)
    assert (got.day, got.rate, got.offered) == (day, pytest.approx(rate), pytest.approx(offered))
    assert got.moved == pytest.approx(now - grant)
    assert got.fee == pytest.approx(fee, rel=1e-9)
    assert got.gain == pytest.approx(gain, rel=1e-9)


def test_a_start_moves_by_the_averages_of_its_fee() -> None:
    """A rate set again every five years: those until its next change, not until the end."""

    def moved(months: int) -> float:
        now, then = (
            average_rate(date(year, 12, 20), months, linked=False) for year in (2023, 2022)
        )
        assert now is not None
        assert then is not None
        return now.rate - then.rate

    track = replace(FIXED, kind=RateKind.VARIABLE)
    starts = sweep(replace(PLAN, track=track, offer=track), 1, TODAY, MACRO)
    got = next(s for s in starts if s.taken == date(2022, 12, 20))
    assert got.moved == pytest.approx(moved(48))
    assert got.moved < 0 < moved(276)
    assert got.fee > 60  # it has discounting


def test_a_linked_average_hardly_moves_with_the_bank_of_israel_rate() -> None:
    """The number the screens give (``LINKED_MOVE``): every five years since the averages start."""

    def moved(taken: date) -> tuple[float, float]:
        day = add_months(taken, 60)
        now, then = (average_rate(on, 60, linked=True) for on in (day, taken))
        assert now is not None
        assert then is not None
        return boi_rate(day, MACRO) - boi_rate(taken, MACRO), now.rate - then.rate

    first = date(2011, 8, 15)
    boi, average = np.array([moved(add_months(first, k)) for k in range(125)]).T
    assert add_months(first, 124 + 60) == date(2026, 12, 15)
    assert np.polyfit(boi, average, 1)[0] == pytest.approx(0.04, abs=0.005)


def test_every_month_of_the_averages_is_a_start() -> None:
    starts = sweep(PLAN, 1, TODAY, MACRO)
    # The unlinked averages count from 11 April 2013; the last loan is a year old today.
    assert (starts[0].taken, starts[-1].taken) == (date(2013, 4, 20), date(2025, 12, 20))
    assert [s.taken for s in starts] == [add_months(starts[0].taken, k) for k in range(len(starts))]
    # At the average rates nothing is gained before three years: ₪60 are lost, or all the rise.
    assert max(s.gain for s in starts) <= 0
    # On the day a rate changes only ₪60 are paid, whatever the rates did.
    changes = sweep(replace(PLAN, track=LINKED, offer=LINKED), 5, TODAY, MACRO)
    assert changes[0].taken == date(2011, 7, 20)  # its rate is of July 2016
    assert {s.fee for s in changes} == {60.0}
    assert sweep(PLAN, 24, TODAY, MACRO) == []
