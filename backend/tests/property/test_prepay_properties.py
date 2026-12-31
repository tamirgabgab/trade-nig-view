"""Early repayment on random loans (MG1, ADR 0300): what the plan proves must hold for all."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.models.bars import FloatArray
from app.planner.mortgage import RateKind, Repayment, Track, amortize
from app.planner.prepay import (
    After,
    Lots,
    breakeven,
    early_fee,
    left_after_tax,
    repay,
)

#: A loan, the payment it is repaid after, how much, the anchor and the index.
Case = tuple[Track, int, float, FloatArray, FloatArray]

after = st.sampled_from(After)
rates = st.floats(0.005, 0.12)


@st.composite
def loans(draw: st.DrawFn, *, kind: RateKind | None = None, linked: bool | None = None) -> Track:
    months = draw(st.integers(2, 360))
    return Track(
        amount=draw(st.floats(1e4, 5e6)),
        months=months,
        kind=draw(st.sampled_from(RateKind)) if kind is None else kind,
        rate=draw(rates),
        linked=draw(st.booleans()) if linked is None else linked,
        reset_months=draw(st.sampled_from([12, 24, 60])),
        repayment=draw(st.sampled_from(Repayment)),
        grace_months=draw(st.integers(0, months - 1)),
        grace_full=draw(st.booleans()),
    )


@st.composite
def cases(draw: st.DrawFn, *, kind: RateKind | None = None, linked: bool | None = None) -> Case:
    track = draw(loans(kind=kind, linked=linked))
    seed = draw(st.integers(0, 2**32 - 1))
    rng = np.random.default_rng(seed)
    anchor = np.clip(0.04 + np.cumsum(rng.normal(0, 0.003, track.months + 1)), 0, 0.2)
    index = np.exp(np.cumsum(rng.normal(0.002, 0.004, track.months + 1)))
    month = draw(st.integers(0, track.months - 1))
    table = amortize(track, anchor, index)
    balance = float(table.balance[month - 1]) if month else track.amount
    return track, month, balance * draw(st.floats(0.001, 1.0)), anchor, index


@given(cases(), after)
def test_what_is_saved_is_worth_what_was_repaid(case: Case, how: After) -> None:
    track, month, amount, anchor, index = case
    table = amortize(track, anchor, index)
    got = repay(track, table, month, amount, how, index)
    growth = 1 + table.rate[month:] / 12
    if track.linked:
        growth = growth * index[month + 1 :] / index[month:-1]
    assert np.sum(got.saved / np.cumprod(growth)) == pytest.approx(amount, rel=1e-8)
    assert np.all(got.saved >= -1e-7 * track.amount)
    assert np.all(got.schedule.payment >= -1e-7 * track.amount)
    assert got.schedule.balance[-1] == pytest.approx(0, abs=1e-6 * track.amount)


@given(cases(kind=RateKind.FIXED, linked=False), after)
def test_with_no_tax_and_no_fee_the_bar_is_the_effective_rate(case: Case, how: After) -> None:
    track, month, amount, anchor, index = case
    saved = repay(track, amortize(track, anchor, index), month, amount, how, index).saved
    got = breakeven([Lots.new(amount)], [], saved, index[month:], 0.0)
    assert got == pytest.approx((1 + track.rate / 12) ** 12 - 1, abs=1e-8)


@given(cases(kind=RateKind.FIXED, linked=True), after, st.floats(0.0, 0.08))
def test_a_linked_loans_bar_is_its_rate_above_the_index(
    case: Case, how: After, inflation: float
) -> None:
    track, month, amount, anchor, _ = case
    index = (1 + inflation) ** (np.arange(track.months + 1) / 12)
    table = amortize(track, anchor, index)
    amount = min(amount, float(table.balance[month - 1]) if month else track.amount)
    saved = repay(track, table, month, amount, how, index).saved
    got = breakeven([Lots.new(amount)], [], saved, index[month:], 0.0)
    assert (1 + got) / (1 + inflation) == pytest.approx((1 + track.rate / 12) ** 12, abs=1e-8)


@given(cases(), after, st.floats(0.0, 0.1), st.floats(0.001, 0.1), st.floats(0.0, 0.3))
def test_a_fee_lowers_the_bar_a_tax_raises_it_and_at_it_both_end_equal(
    case: Case, how: After, fee: float, more: float, tax: float
) -> None:
    track, month, amount, anchor, index = case
    saved = repay(track, amortize(track, anchor, index), month, amount, how, index).saved
    dates = index[month:]
    paid = [Lots.new(amount * (1 + fee))]
    got = breakeven(paid, [], saved, dates, tax)
    dearer = breakeven([Lots.new(amount * (1 + fee + more))], [], saved, dates, tax)
    untaxed = breakeven(paid, [], saved, dates, 0.0)
    assert dearer < got
    if fee == 0:
        # On an even index only: one that jumps gives each deposit a real gain of its own.
        even = np.ones(len(dates))
        taxed = breakeven(paid, [], saved, even, tax)
        assert taxed >= untaxed - 1e-9
    monthly = float((1 + got) ** (1 / 12) - 1)

    def ahead(at: float) -> tuple[float, float]:
        invested = left_after_tax(paid, 0 * saved, dates, np.asarray(at), tax)
        return float(invested), float(left_after_tax([], saved, dates, np.asarray(at), tax))

    invested, repaid = ahead(monthly)
    assert invested == pytest.approx(repaid, rel=1e-6)
    # One bar: below it repaying is ahead all the way down, above it investing all the way up.
    for step in (-0.05, -0.01, -0.002, 0.002, 0.01, 0.05):
        invested, repaid = ahead(monthly + step)
        assert np.sign(invested - repaid) == np.sign(step)


@given(
    cases(),
    after,
    st.floats(0.05, 1.0),
    st.floats(0.0, 0.3),
    st.floats(0.0, 0.05),
    st.floats(-0.02, 0.15),
)
def test_money_that_is_invested_already(
    case: Case, how: After, basis: float, tax: float, inflation: float, yearly: float
) -> None:
    """A lot sold for the repayment, whose linked cost is ``basis`` of its value: with no real gain
    it is new money; with one, keeping it is ahead of new money by what the tax not paid yet earns
    above the index (``app.planner.prepay``'s formula), and its bar is lower above the index."""
    track, month, amount, anchor, _ = case
    index = (1 + inflation) ** (np.arange(track.months + 1) / 12)
    table = amortize(track, anchor, index)
    amount = min(amount, float(table.balance[month - 1]) if month else track.amount)
    saved = repay(track, table, month, amount, how, index).saved
    dates, n = index[month:], len(saved)
    value = amount / (1 - tax * (1 - basis))  # what is left of it after the tax is the amount
    lot = np.array([value]), np.array([basis * value]), np.array([basis * value])
    new = breakeven([Lots.new(amount)], [], saved, dates, tax)
    kept = breakeven([Lots(*lot)], [], saved, dates, tax)
    if basis == 1 or tax == 0:
        assert kept == pytest.approx(new, abs=1e-9)
    elif min(kept, new) > inflation:
        assert kept <= new + 1e-9
    growth, rise = (1 + yearly) ** (n / 12), (1 + inflation) ** (n / 12)
    if growth > rise:  # else the gains are not real, and no tax is paid
        monthly = np.asarray((1 + yearly) ** (1 / 12) - 1)
        got = left_after_tax([Lots(*lot)], 0 * saved, dates, monthly, tax) - left_after_tax(
            [Lots.new(amount)], 0 * saved, dates, monthly, tax
        )
        want = tax * (1 - tax) * value * (1 - basis) * (growth - rise)
        assert got == pytest.approx(want, rel=1e-6, abs=1e-6 * amount)


@given(cases(), after, st.floats(0.0, 0.3), st.floats(0.0, 0.5))
def test_money_the_cheaper_way_leaves_moves_no_bar(
    case: Case, how: After, tax: float, spare: float
) -> None:
    """The same money on both sides cancels out (gains above the index)."""
    track, month, amount, anchor, _ = case
    index = np.ones(track.months + 1)
    table = amortize(track, anchor, index)
    amount = min(amount, float(table.balance[month - 1]) if month else track.amount)
    saved = repay(track, table, month, amount, how, index).saved
    alone = breakeven([Lots.new(amount)], [], saved, index[month:], tax)
    both = breakeven(
        [Lots.new(amount * (1 + spare))], [Lots.new(amount * spare)], saved, index[month:], tax
    )
    if alone > 1e-6:  # below it no tax is paid on either
        assert both == pytest.approx(alone, abs=1e-9)


@given(cases(), after, st.floats(0.001, 0.15), st.none() | st.floats(0.001, 0.15), st.booleans())
def test_the_fee_is_never_below_nothing(
    case: Case, how: After, average: float, granted: float | None, notice: bool
) -> None:
    track, month, amount, anchor, index = case
    got = early_fee(
        track,
        anchor,
        index,
        month,
        amount,
        how,
        average=average,
        average_at_grant=granted,
        notice=notice,
    )
    for fee in (got.share, got.last):
        assert fee.total >= 0
        assert 0 <= fee.reduction <= 0.3 * max(fee.discounting, 0) + 1e-9
    assert got.by().total == max(got.share.total, got.last.total)
    if track.kind is RateKind.PRIME:
        assert got.share.discounting == got.last.discounting == 0
    elif average > (1 + track.rate / 12) ** 12 - 1 and track.kind is RateKind.FIXED:
        assert got.share.discounting <= 0
        assert got.last.discounting <= 0
