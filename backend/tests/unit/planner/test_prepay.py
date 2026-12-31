"""Early repayment (MG1, ADR 0300): the loan after it, the fee of the 2002 order and the bar,
against numbers worked out by hand and scalar models written apart from the engine."""

from __future__ import annotations

from dataclasses import astuple, replace
from datetime import date
from itertools import pairwise
from types import SimpleNamespace
from typing import cast

import numpy as np
import pytest

from app.config import REPO_ROOT
from app.macro.fixtures import read_macro_fixture
from app.macro.service import CachedSeries
from app.models.bars import FloatArray
from app.planner.average_rates import average_rate
from app.planner.market import PlanError
from app.planner.mortgage import RateKind, Repayment, Schedule, Track, amortize
from app.planner.prepay import (
    After,
    Fee,
    Fees,
    FeeWay,
    Lots,
    breakeven,
    discounted_months,
    early_fee,
    left_after_tax,
    real,
    repay,
)
from app.planner.prepay_data import constant_path, drawn_paths, index_change
from tests.unit.planner.test_scenario_data import MACRO

N, LOAN, PART, RATE = 240, 500_000.0, 100_000.0, 0.048
EXAMPLE = Track(LOAN, N, rate=RATE)
ZERO, FLAT = np.zeros(N + 1), np.ones(N + 1)
TWO_PCT = 1.02 ** (np.arange(N + 1) / 12)


def effective(nominal: float) -> float:
    return (1 + nominal / 12) ** 12 - 1


def fees(
    track: Track = EXAMPLE,
    month: int = 0,
    after: After = After.LOWER,
    average: float = effective(0.04),
    average_at_grant: float | None = None,
    notice: bool = True,
    index_change: float | None = None,
    on_day: bool = True,
) -> Fees:
    return early_fee(
        track,
        ZERO + 0.03,
        TWO_PCT,
        month,
        PART,
        after,
        average=average,
        average_at_grant=average_at_grant,
        notice=notice,
        index_change=index_change,
        on_day=on_day,
    )


# ------------------------------------------------------------------ the loan after a repayment


def test_a_loan_of_three_payments_by_hand() -> None:
    """₪300 at 12% a year (1% a month) in three equal principals: 103, 102, 101. After the first
    one ₪200 are left. Repay ₪101 of them."""
    track = Track(300.0, 3, rate=0.12, repayment=Repayment.EQUAL_PRINCIPAL)
    table = amortize(track, np.zeros(4), np.ones(4))
    np.testing.assert_allclose(table.payment, [103, 102, 101], rtol=1e-12)
    # Lower: 99 / 200 of each payment that was left.
    lower = repay(track, table, 1, 101.0, After.LOWER, np.ones(4))
    np.testing.assert_allclose(lower.schedule.payment, [50.49, 49.995], rtol=1e-12)
    np.testing.assert_allclose(lower.saved, [51.51, 51.005], rtol=1e-12)
    # Shorter: 99 owed grow to 99.99, less than the 102 that were due: the loan ends there.
    shorter = repay(track, table, 1, 101.0, After.SHORTER, np.ones(4))
    np.testing.assert_allclose(shorter.schedule.payment, [99.99, 0], rtol=1e-12, atol=1e-10)
    np.testing.assert_allclose(shorter.saved, [2.01, 101], rtol=1e-12)
    np.testing.assert_allclose(shorter.schedule.balance, 0, atol=1e-10)


def scalar_after(
    track: Track, anchor: FloatArray, index: FloatArray, month: int, amount: float, after: After
) -> list[tuple[float, ...]]:
    """The contract month by month in plain floats, the debt cut after payment ``month``."""
    n, grace = track.months, 0
    if track.repayment is Repayment.GRACE:
        grace = track.grace_months
    elif track.repayment is Repayment.BALLOON:
        grace = n - 1

    def rate(k: int) -> float:
        if track.kind is RateKind.FIXED:
            return track.rate
        if track.kind is RateKind.PRIME:
            return max(anchor[k - 1] + 0.015 + track.rate, 0.0)
        reset = (k - 1) // track.reset_months * track.reset_months
        return max(track.rate + anchor[reset] - anchor[0], 0.0)

    def due(balance: float, k: int) -> float:
        r, left = rate(k) / 12, n - k + 1
        if k <= grace:
            return 0.0 if track.grace_full else balance * r
        if track.repayment is Repayment.EQUAL_PRINCIPAL:
            return balance / left + balance * r
        if r == 0:
            return balance / left
        return balance * r / (1 - (1 + r) ** -left)

    whole = mine = track.amount
    rows: list[tuple[float, ...]] = []
    for k in range(1, n + 1):
        if k == month + 1:
            mine = whole - amount
        up = index[k] / index[k - 1] if track.linked else 1.0
        linkage = mine * (up - 1)
        whole *= up
        mine *= up
        r = rate(k) / 12
        asked = due(whole, k)
        paid = due(mine, k) if after is After.LOWER else min(asked, mine * (1 + r))
        interest = mine * r
        whole += whole * r - asked
        mine += interest - paid
        if k > month:
            rows.append((paid, interest, paid - interest, linkage, mine, rate(k), asked - paid))
    return rows


KINDS = {
    "fixed": Track(LOAN, 60, rate=RATE),
    "zero rate": Track(LOAN, 60, rate=0.0),
    "prime": Track(LOAN, 60, RateKind.PRIME, -0.005),
    "variable": Track(LOAN, 60, RateKind.VARIABLE, 0.04, reset_months=24),
    "linked": Track(LOAN, 60, rate=0.03, linked=True),
    "linked variable": Track(LOAN, 60, RateKind.VARIABLE, 0.03, linked=True, reset_months=12),
    "equal principal": Track(LOAN, 60, rate=RATE, repayment=Repayment.EQUAL_PRINCIPAL),
    "grace": Track(LOAN, 60, rate=RATE, repayment=Repayment.GRACE, grace_months=30),
    "full grace": Track(
        LOAN, 60, rate=RATE, repayment=Repayment.GRACE, grace_months=30, grace_full=True
    ),
    "balloon": Track(LOAN, 60, rate=RATE, repayment=Repayment.BALLOON),
}
MOVES = 0.03 + 0.02 * np.sin(np.arange(61) / 7)
PRICES = np.exp(np.cumsum(0.002 + 0.004 * np.sin(np.arange(61))))


@pytest.mark.parametrize("track", KINDS.values(), ids=KINDS)
@pytest.mark.parametrize("after", After)
@pytest.mark.parametrize("month", [0, 1, 17, 24, 59])
@pytest.mark.parametrize("share", [0.0, 0.2, 0.9, 1.0])
def test_every_kind_against_the_scalar_model(
    track: Track, after: After, month: int, share: float
) -> None:
    table = amortize(track, MOVES, PRICES)
    balance = table.balance[month - 1] if month else track.amount
    got = repay(track, table, month, balance * share, after, PRICES)
    want = np.array(scalar_after(track, MOVES, PRICES, month, balance * share, after)).T
    for column, expected in zip((*astuple(got.schedule), got.saved), want, strict=True):
        np.testing.assert_allclose(column, expected, rtol=1e-9, atol=1e-6)
    if share == 0:  # nothing repaid: the same table, bit for bit
        for name in Schedule.__dataclass_fields__:
            np.testing.assert_array_equal(
                getattr(got.schedule, name), getattr(table, name)[month:], err_msg=name
            )
        assert not got.saved.any()


def test_the_shorter_loan_ends_sooner_on_the_same_payment() -> None:
    table = amortize(EXAMPLE, ZERO, FLAT)
    got = repay(EXAMPLE, table, 0, PART, After.SHORTER, FLAT)
    # 400,000 at 0.4% a month and the old payment take 170.2 payments (the textbook's NPER).
    needed = -np.log(1 - (LOAN - PART) * 0.004 / table.payment[0]) / np.log(1.004)
    assert needed == pytest.approx(170.2, abs=0.01)
    np.testing.assert_array_equal(got.schedule.payment[:170], table.payment[:170])
    assert 0 < got.schedule.payment[170] < table.payment[170]
    assert not got.schedule.payment[171:].any()  # and nothing after it, to the last agora
    assert not got.schedule.balance[170:].any()


@pytest.mark.parametrize(
    ("month", "amount", "message"),
    [
        (-1, 1.0, "before the last"),
        (N, 1.0, "before the last"),
        (0, LOAN + 1, "balance"),
        (0, -1.0, "balance"),
    ],
)
def test_refusals(month: int, amount: float, message: str) -> None:
    table = amortize(EXAMPLE, ZERO, FLAT)
    with pytest.raises(PlanError, match=message):
        repay(EXAMPLE, table, month, amount, After.LOWER, FLAT)


# --------------------------------------------------------------------------------- the fee


def test_the_example_of_a_part_that_shortens_the_loan() -> None:
    """The plan's example: an average rate of 4.00% a year over 12, 4.07% as it is published."""
    got = fees(after=After.SHORTER)
    assert got.share.discounting == pytest.approx(7_092.17, abs=0.01)
    assert got.last.discounting == pytest.approx(14_519.97, abs=0.01)
    assert got.by() is got.last
    assert got.by(FeeWay.SHARE) is got.share
    assert got.by(FeeWay.LAST).total == pytest.approx(14_579.97, abs=0.01)
    # Published as 4.00% it is a lower monthly rate, and a higher fee.
    got = fees(after=After.SHORTER, average=0.04)
    assert got.share.discounting == pytest.approx(7_761.09, abs=0.01)
    assert got.last.discounting == pytest.approx(15_917.85, abs=0.01)


def test_with_lower_payments_the_bank_has_no_choice() -> None:
    got = fees()
    assert got.share is got.last
    assert got.share == fees(after=After.SHORTER).share


def schedule_two(
    payments: list[float], h: int, a: float, r: float, c: float
) -> tuple[float, float]:
    """The two formulas of schedule 2 as they are written: ``payments`` to the end at the present
    rate, ``h`` of them before the rate changes."""

    def pv(rate: float) -> float:
        first = sum(b / (1 + rate) ** (i + 1) for i, b in enumerate(payments[:h]))
        rest = sum(b / (1 + r) ** (i + 1) for i, b in enumerate(payments[h:]))
        return first + rest / (1 + rate) ** h

    return pv(a) - pv(r), pv(a) - pv(c)


@pytest.mark.parametrize("granted", [None, 0.030, 0.045, 0.060])
@pytest.mark.parametrize("average", [0.02, 0.041, 0.07])
@pytest.mark.parametrize("name", ["fixed", "linked", "variable", "equal principal", "balloon"])
def test_the_discounting_is_schedule_two(name: str, average: float, granted: float | None) -> None:
    track, month = KINDS[name], 7
    table = amortize(track, MOVES, PRICES)
    # The whole loan at the rate and the prices of the repayment's day.
    left = replace(
        track,
        amount=float(table.balance[month - 1]),
        months=60 - month,
        linked=False,
        kind=RateKind.FIXED,
        rate=float(table.rate[month]),
    )
    payments = amortize(left, MOVES, np.ones(61)).payment.tolist()
    r = table.rate[month] / 12
    a = (1 + average) ** (1 / 12) - 1
    c = r if granted is None else (1 + granted) ** (1 / 12) - 1
    h = discounted_months(track, month)
    assert h == (17 if name == "variable" else 53)
    third, fourth = schedule_two(payments, h, a, r, c)
    want = min(third, fourth) if c < r else third
    got = early_fee(
        track,
        MOVES,
        PRICES,
        month,
        left.amount,
        After.SHORTER,
        average=average,
        average_at_grant=granted,
    )
    # All of it repaid: both ways are the whole loan's fee.
    assert got.share.discounting == pytest.approx(want, rel=1e-9, abs=1e-6)
    assert got.last.discounting == pytest.approx(want, rel=1e-9, abs=1e-6)


@pytest.mark.parametrize(("month", "part"), [(35, 0.0), (36, 0.2), (59, 0.2), (60, 0.3)])
def test_the_reduction_by_the_years_since_the_grant(month: int, part: float) -> None:
    fee = fees(month=month).share
    assert fee.discounting > 0
    assert fee.reduction == pytest.approx(part * fee.discounting)
    assert fee.total == pytest.approx(60 + (1 - part) * fee.discounting)


def test_no_notice_and_the_first_half_of_the_month() -> None:
    linked = replace(EXAMPLE, rate=0.03, linked=True)
    fee = fees(linked, notice=False, index_change=0.002, average=effective(0.03)).share
    assert astuple(fee) == pytest.approx((60, 100, 100, 0, 0), abs=1e-8)
    assert fee.total == pytest.approx(260)
    assert fees(linked, index_change=-0.002).share.index == 0  # prices fell: nothing to add
    assert fees(index_change=0.002).share.index == 0  # not linked


def test_rates_that_rose_are_set_off_against_the_other_parts() -> None:
    """Sections 7(b) and 7(c): never below nothing, and not reduced."""
    fee = fees(month=60, average=0.06, notice=False).share
    assert fee.discounting < 0
    assert (fee.reduction, fee.total) == (0, 0)
    # Barely higher rates take off only a part of it.
    little = fees(average=effective(RATE) + 1e-5, notice=False).share
    assert -160 < little.discounting < 0
    assert little.total == pytest.approx(160 + little.discounting)
    # By the average at the grant too: 4.8% against 4.5% now, granted when the average was 4%.
    assert fees(average=0.045).share.discounting > 0
    assert fees(average=0.045, average_at_grant=0.04).share.discounting < 0


def test_a_rate_that_changes() -> None:
    prime = Track(LOAN, N, RateKind.PRIME, 0.0)
    yearly = Track(LOAN, N, RateKind.VARIABLE, RATE, reset_months=12)
    five = Track(LOAN, N, RateKind.VARIABLE, RATE, reset_months=60)
    assert [discounted_months(t, 7) for t in (prime, yearly, five, EXAMPLE)] == [0, 0, 53, 233]
    assert [discounted_months(five, m) for m in (0, 59, 60, 61, 239)] == [60, 1, 0, 59, 1]
    for track in (prime, yearly):
        assert fees(track, 7, average=0.01).share.total == 60
        assert fees(track, 7, average=0.01, notice=False).share.total == 160
    # On the day of a change: the first part alone, also without notice.
    assert fees(five, 60, average=0.01, notice=False).by() == Fee(60, 0, 0, 0, 0)
    assert fees(five, 59, average=0.01).share.discounting > 0
    # A day after it: the whole of the next period is discounted.
    assert [discounted_months(five, m, on_day=False) for m in (59, 60, 61)] == [1, 60, 59]
    late = fees(five, 60, average=0.01, on_day=False).by()
    assert late.discounting > fees(five, 61, average=0.01).by().discounting > 0


# --------------------------------------------------------------------------------- the bar


@pytest.mark.parametrize(
    ("after", "fee", "tax", "index", "pct"),
    [
        (After.LOWER, 0.0, 0.0, FLAT, 4.9070),
        (After.LOWER, 0.0, 0.25, FLAT, 5.7045),
        (After.LOWER, 0.0, 0.25, TWO_PCT, 5.5268),
        (After.LOWER, 0.03, 0.25, TWO_PCT, 5.1150),
        (After.LOWER, 0.03, 0.0, FLAT, 4.5439),
        (After.SHORTER, 0.0, 0.0, FLAT, 4.9070),
        (After.SHORTER, 0.0, 0.25, FLAT, 5.8148),
        (After.SHORTER, 0.0, 0.25, TWO_PCT, 5.5784),
        (After.SHORTER, 0.03, 0.25, TWO_PCT, 5.3673),
    ],
)
def test_the_bar_of_the_example(
    after: After, fee: float, tax: float, index: FloatArray, pct: float
) -> None:
    """The numbers of a separate model in 40-digit decimals (docs/MG_PLAN.md's table)."""
    saved = repay(EXAMPLE, amortize(EXAMPLE, ZERO, FLAT), 0, PART, after, FLAT).saved
    got = breakeven([Lots.new(PART * (1 + fee))], [], saved, index, tax)
    assert 100 * got == pytest.approx(pct, abs=5e-5)


def test_the_account_against_a_scalar_model() -> None:
    """Deposit by deposit, on prices that rise and fall; one of them ends in a loss."""
    deposits = np.array([1000.0, 0.0, 300.0, 50.0, 800.0])
    index = np.array([100.0, 103.0, 99.0, 90.0, 101.0])
    for monthly in (-0.02, 0.0, 0.003, 0.02):
        value = gain = 0.0
        for k, paid in enumerate(deposits):
            worth = paid * (1 + monthly) ** (4 - k)
            rise = max(paid * index[4] / index[k] - paid, 0.0)
            made = worth - paid
            value += worth
            if made >= 0:
                gain += made - min(rise, made)
            else:
                gain += min(made + max(paid - paid * index[4] / index[k], 0.0), 0.0)
        want = value - 0.25 * max(gain, 0.0)
        got = left_after_tax(
            [Lots.new(deposits[0])], deposits[1:], index, np.asarray(monthly), 0.25
        )
        assert got == pytest.approx(want, rel=1e-12)


def test_real_lots_against_a_scalar_model() -> None:
    """Three lots kept (a real gain, a gain under the inflation, a loss) against what is left of
    them after a sale, its money and the payments saved, on prices that rise and fall."""
    kept = [(900.0, 400.0, 520.0), (500.0, 480.0, 510.0), (300.0, 450.0, 470.0)]
    left = [(0.0, 0.0, 0.0), (125.0, 120.0, 127.5), (300.0, 450.0, 470.0)]
    cash, saved = 40.0, [0.0, 300.0, 50.0, 800.0]
    index = [100.0, 103.0, 99.0, 90.0, 101.0]

    def account(
        lots: list[tuple[float, float, float]], money: list[float], monthly: float
    ) -> float:
        rows = [(v, c, x, 0) for v, c, x in lots]
        rows += [(paid, paid, paid, k) for k, paid in enumerate(money)]
        value = gain = 0.0
        for start, cost, linked, k in rows:
            worth = start
            for _ in range(k, 4):
                worth *= 1 + monthly
            now = linked * index[4] / index[k]
            value += worth
            if worth >= cost:
                gain += worth - min(max(now, cost), worth)
            else:
                gain -= max(min(now, cost) - worth, 0.0)
        return value - 0.25 * max(gain, 0.0)

    def lots(rows: list[tuple[float, float, float]]) -> Lots:
        return Lots(*np.array(rows).T)

    sides = [lots(kept)], [lots(left), Lots.new(cash)]
    no_payments, payments = np.zeros(4), np.array(saved)
    monthly = np.array([-0.02, 0.0, 0.003, 0.02, 0.3])
    invest = left_after_tax(sides[0], no_payments, np.array(index), monthly, 0.25)
    repaid = left_after_tax(sides[1], payments, np.array(index), monthly, 0.25)
    for k, m in enumerate(monthly):
        assert invest[k] == pytest.approx(account(kept, [0.0], m), rel=1e-12)
        assert repaid[k] == pytest.approx(account(left, [cash, *saved], m), rel=1e-12)
    bar = float(breakeven(*sides, payments, np.array(index), 0.25))
    m = (1 + bar) ** (1 / 12) - 1
    assert account(kept, [0.0], m) == pytest.approx(account(left, [cash, *saved], m), rel=1e-9)


def test_an_exempt_account_pays_no_tax_on_its_lots_alone() -> None:
    lot = np.array([1000.0]), np.array([200.0]), np.array([250.0])
    index, saved, monthly = np.ones(13), np.full(12, 50.0), np.array(0.01)
    grown = 1000 * 1.01**12
    taxed = left_after_tax([Lots(*lot)], 0 * saved, index, monthly, 0.25)
    assert taxed == pytest.approx(grown - 0.25 * (grown - 250), rel=1e-12)
    free = Lots(*lot, exempt=True)
    assert left_after_tax([free], 0 * saved, index, monthly, 0.25) == pytest.approx(grown)
    new = left_after_tax([], saved, index, monthly, 0.25)
    assert left_after_tax([free], saved, index, monthly, 0.25) == pytest.approx(grown + new)


def test_no_return_makes_nothing_equal_to_nothing() -> None:
    assert np.isnan(breakeven([], [], np.zeros(12), np.ones(13), 0.25))


def test_the_real_return() -> None:
    assert real(0.05, TWO_PCT) == pytest.approx(1.05 / 1.02 - 1, rel=1e-12)


# -------------------------------------------------------------------------- the average rates


@pytest.mark.parametrize(
    ("day", "months", "linked", "pct", "month"),
    [
        (date(2026, 12, 20), 1, False, 4.39018, "2026-11"),
        (date(2026, 12, 20), 12, False, 4.39018, "2026-11"),
        (date(2026, 12, 20), 13, False, 4.5527, "2026-11"),
        (date(2026, 12, 20), 300, False, 4.94761, "2026-11"),
        (date(2026, 12, 20), 301, False, 5.063, "2026-11"),
        (date(2026, 12, 20), 60, True, 3.40728, "2026-11"),
        (date(2026, 12, 20), 61, True, 3.50012, "2026-11"),
        # A rate counts from its own day.
        (date(2026, 12, 13), 1, False, 4.36805, "2026-10"),
        (date(2026, 12, 14), 1, False, 4.39018, "2026-11"),
        # The Bank's file dates August's rates 2026-10-31: mended from its linked file.
        (date(2026, 9, 15), 1, False, 4.53753, "2026-08"),
        (date(2026, 10, 20), 1, False, 4.3505, "2026-09"),
        (date(2013, 4, 11), 1, False, 2.93, "2013-03"),
        (date(2011, 8, 11), 60, True, 3.01, "2011-07"),
    ],
)
def test_the_published_averages(
    day: date, months: int, linked: bool, pct: float, month: str
) -> None:
    got = average_rate(day, months, linked=linked)
    assert got is not None
    assert (100 * got.rate, got.month) == (pytest.approx(pct, abs=1e-4), month)


def test_there_is_no_average_before_the_tables() -> None:
    assert average_rate(date(2013, 4, 10), 100, linked=False) is None
    assert average_rate(date(2011, 8, 10), 100, linked=True) is None


# ------------------------------------------------------------------------------- the data


START = date(2015, 3, 10)


def test_the_known_past_and_an_assumed_future() -> None:
    track = Track(LOAN, 120, RateKind.PRIME, 0.0)
    stays = constant_path(track, START, 24, MACRO)
    typed = constant_path(track, START, 24, MACRO, rate=0.06, inflation=0.03)
    np.testing.assert_array_equal(typed.anchor[:25], stays.anchor[:25])
    np.testing.assert_array_equal(typed.cpi[:25], stays.cpi[:25])
    np.testing.assert_array_equal(stays.anchor[25:], stays.anchor[24])
    np.testing.assert_array_equal(typed.anchor[25:], 0.06)
    np.testing.assert_allclose(typed.cpi[24:] / typed.cpi[24], 1.03 ** (np.arange(97) / 12))


def test_drawn_worlds_keep_what_is_known_and_repeat_by_seed() -> None:
    track = Track(LOAN, 120, RateKind.PRIME, 0.0)
    known = constant_path(track, START, 24, MACRO)
    worlds = drawn_paths(track, START, 24, MACRO, worlds=3)
    for world in worlds:
        assert len(world.anchor) == len(world.cpi) == 121
        np.testing.assert_array_equal(world.anchor[:25], known.anchor[:25])
        np.testing.assert_allclose(world.cpi[:25], known.cpi[:25], rtol=1e-12)
    again = drawn_paths(track, START, 24, MACRO, worlds=3)
    np.testing.assert_array_equal(worlds[2].anchor, again[2].anchor)
    other = drawn_paths(track, START, 24, MACRO, worlds=3, seed=2)
    assert not np.array_equal(worlds[2].anchor, other[2].anchor)


def test_the_bar_of_a_drawn_world_is_its_own() -> None:
    track = Track(LOAN, 120, RateKind.PRIME, 0.0)
    worlds = drawn_paths(track, START, 24, MACRO, worlds=5)
    saved = [repay(track, amortize(track, *w), 24, PART, After.LOWER, w.cpi).saved for w in worlds]
    index = [w.cpi[24:] for w in worlds]
    invest = [Lots.new(PART)]
    bars = breakeven(invest, [], np.array(saved), np.array(index), 0.25)
    assert len(set(bars.tolist())) == 5
    for got, s, i in zip(bars, saved, index, strict=True):
        assert got == pytest.approx(breakeven(invest, [], s, i, 0.25), rel=1e-12)


@pytest.mark.parametrize("start", [date(2026, 12, 31), date(2030, 1, 1)])
def test_a_loan_that_starts_after_the_last_published_rate(start: date) -> None:
    track = Track(LOAN, 60, RateKind.PRIME, 0.0)
    path = constant_path(track, start, 0, Snapshot(), rate=0.05)
    assert path.anchor[0] == Snapshot().get("boi_rate").data.values[-1] / 100
    np.testing.assert_array_equal(path.anchor[1:], 0.05)
    for world in drawn_paths(track, start, 0, Snapshot(), worlds=3):
        assert len(world.anchor) == len(world.cpi) == 61
        assert np.all(np.isfinite([*world.anchor, *world.cpi]))


def test_the_assumed_future_does_not_reach_the_day_of_the_repayment() -> None:
    """A repayment three years after the last rate: what is owed on it and the fee do not depend on
    the rate or the inflation assumed after it, typed or drawn; prices rise 2% a year until then."""
    track = Track(LOAN, 240, RateKind.VARIABLE, 0.04, linked=True)
    start, month, macro = date(2021, 11, 27), 97, Snapshot()
    paths = [
        constant_path(track, start, month, macro, rate=r, inflation=i)
        for r, i in ((0.02, 0.0), (0.08, 0.05), (None, 0.02))
    ]
    paths += drawn_paths(track, start, month, macro, worlds=3)
    owed = {float(amortize(track, *path).balance[month - 1]) for path in paths}
    fee = {
        early_fee(track, *path, month, PART, After.SHORTER, average=0.03).by().total
        for path in paths
    }
    assert max(owed) == pytest.approx(min(owed), rel=1e-12)
    assert max(fee) == pytest.approx(min(fee), rel=1e-9)
    for path in paths:
        assert path.cpi[month] / path.cpi[month - 12] == pytest.approx(1.02, rel=1e-3)
    assert paths[1].cpi[month + 12] / paths[1].cpi[month] == pytest.approx(1.05, rel=1e-12)


@pytest.mark.parametrize("month", [-1, 60, 61])
def test_a_month_outside_the_loan_is_refused(month: int) -> None:
    track = Track(LOAN, 60, RateKind.PRIME, 0.0)
    with pytest.raises(PlanError, match="before the last"):
        constant_path(track, START, month, MACRO)
    with pytest.raises(PlanError, match="before the last"):
        drawn_paths(track, START, month, MACRO, worlds=1)


def test_a_loan_from_before_the_rates_is_refused() -> None:
    with pytest.raises(PlanError, match="1994"):
        constant_path(EXAMPLE, date(1980, 1, 1), 0, MACRO)


class Snapshot:
    """The committed Bank of Israel files."""

    def get(self, series: str) -> CachedSeries:
        path = REPO_ROOT / "backend" / "fixtures" / "macro" / f"{series}.csv"
        return cast("CachedSeries", SimpleNamespace(data=read_macro_fixture(path)))


def test_the_index_change_of_the_first_half_of_a_month() -> None:
    """On 10 December 2026 the last index out is October's: the mean of the twelve monthly changes
    from October 2025."""
    macro = Snapshot()
    cpi = read_macro_fixture(REPO_ROOT / "backend" / "fixtures" / "macro" / "cpi.csv")
    at = {str(np.datetime64(int(d), "D"))[:7]: v for d, v in zip(cpi.days, cpi.values, strict=True)}
    months = [f"2025-{m}" for m in (10, 11, 12)] + [f"2026-{m:02}" for m in range(1, 11)]
    want = sum(at[b] / at[a] - 1 for a, b in pairwise(months)) / 12
    assert index_change(date(2026, 12, 10), macro) == pytest.approx(want, rel=1e-12)
    assert index_change(date(2026, 12, 15), macro) is not None
    assert index_change(date(2026, 12, 16), macro) is None
    # Further ahead than the data: the last twelve changes that are known.
    newest = [b / a - 1 for a, b in pairwise(cpi.values[-13:])]
    assert index_change(date(2030, 1, 1), macro) == pytest.approx(sum(newest) / 12, rel=1e-12)
