"""DH4 (ADR 0294): what is owned and owed outside the accounts, by day."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger.worth import on_days, repaid
from app.planner.deposits import add_months
from app.planner.mortgage import RateKind, Repayment, Track, amortize

START = date(2024, 1, 15)


def test_a_value_holds_until_the_next_one_and_is_nothing_before_its_first() -> None:
    steps = [(date(2026, 1, 2), 100.0), (date(2026, 1, 4), 0.0)]
    days = [date(2026, 1, d) for d in range(1, 6)]
    assert on_days(steps, days).tolist() == [0, 100, 100, 0, 0]
    assert on_days([], days).tolist() == [0] * 5


def test_a_pace_runs_from_the_last_typed_value() -> None:
    steps = [(date(2024, 1, 1), 100_000.0), (date(2025, 7, 1), 80_000.0)]
    days = [date(2024, 1, 1), date(2025, 6, 30), date(2025, 7, 1), date(2026, 7, 1)]
    got = on_days(steps, days, -0.12)
    # By hand: 546 days at -12% a year; then the typed value; then 365 days from it.
    assert got == pytest.approx(
        [100_000, 100_000 * 0.88 ** (546 / 365.25), 80_000, 80_000 * 0.88 ** (365 / 365.25)],
        rel=1e-12,
    )


def test_the_banks_balance_replaces_the_schedules_and_goes_on_from_it() -> None:
    schedule = [(date(2026, 1, 1), 100.0), (date(2026, 2, 1), 80.0), (date(2026, 3, 1), 40.0)]
    got = repaid(schedule, [(date(2026, 2, 10), 60.0)])
    assert got == [*schedule[:2], (date(2026, 2, 10), 60.0), (date(2026, 3, 1), 30.0)]
    # On a payment's day it is the balance after that payment.
    assert repaid(schedule, [(date(2026, 2, 1), 60.0)])[-2:] == [
        (date(2026, 2, 1), 60.0),
        (date(2026, 3, 1), 30.0),
    ]
    assert on_days(repaid(schedule, [(date(2026, 2, 1), 60.0)]), [date(2026, 2, 1)]).tolist() == [
        60.0
    ]


def test_a_loan_repaid_early_and_one_that_outlived_its_schedule() -> None:
    schedule = [(date(2026, 1, 1), 100.0), (date(2026, 2, 1), 50.0), (date(2026, 3, 1), 0.0)]
    early = repaid(schedule, [(date(2026, 1, 20), 0.0)])
    assert [b for _, b in early] == [100, 0, 0, 0]
    # The bank still says 7 after the last payment: it stands until the next typed one, over the
    # zeros an apartment's path goes on with.
    late = repaid(
        [*schedule, (date(2026, 4, 1), 0.0)], [(date(2026, 3, 5), 7.0), (date(2026, 5, 1), 0.0)]
    )
    days = [date(2026, 3, 1), date(2026, 3, 5), date(2026, 4, 2), date(2026, 5, 1)]
    assert on_days(late, days).tolist() == [0, 7, 7, 0]


def test_a_balance_from_before_the_loan_is_not_used() -> None:
    schedule = [(date(2026, 1, 1), 100.0), (date(2026, 2, 1), 80.0)]
    assert repaid(schedule, [(date(2025, 12, 1), 5.0)]) == schedule


@given(
    months=st.integers(2, 60),
    paid=st.integers(0, 58),
    typed=st.floats(1.0, 1e6),
    rate=st.floats(0.0, 0.2),
    kind=st.sampled_from([RateKind.FIXED, RateKind.PRIME]),
    repayment=st.sampled_from([Repayment.SPITZER, Repayment.EQUAL_PRINCIPAL, Repayment.BALLOON]),
    linked=st.booleans(),
    seed=st.integers(0, 2**32 - 1),
)
def test_going_on_from_a_balance_is_a_new_loan_of_it_over_the_months_left(
    months: int,
    paid: int,
    typed: float,
    rate: float,
    kind: RateKind,
    repayment: Repayment,
    linked: bool,
    seed: int,
) -> None:
    """The golden model: the loan taken again on the day, with the balance and the months left."""
    paid = min(paid, months - 1)
    rng = np.random.default_rng(seed)
    anchor = rng.uniform(0, 0.1, months + 1)
    index = np.cumprod(rng.uniform(0.99, 1.02, months + 1))
    dates = [add_months(START, k) for k in range(months + 1)]

    def balances(amount: float, first: int) -> list[float]:
        track = Track(amount, months - first, kind, rate, linked, repayment=repayment)
        table = amortize(track, anchor[first:], index[first:])
        return [amount, *table.balance.tolist()]

    schedule = list(zip(dates, balances(100_000.0, 0), strict=True))
    day = dates[paid] + timedelta(days=3)
    got = repaid(schedule, [(day, typed)])
    assert [b for d, b in got if d <= day][:-1] == [b for _, b in schedule[: paid + 1]]
    assert [b for d, b in got if d >= day] == pytest.approx(balances(typed, paid), rel=1e-7, abs=1)
