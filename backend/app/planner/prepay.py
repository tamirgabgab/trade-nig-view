"""Repaying a mortgage track early: the loan after it, the fee the law allows and the return from
which investing the money wins (MG1, ADR 0300; the plan and the proof are in ``docs/MG_PLAN.md``).

**The repayment.** After payment :math:`m` the balance is :math:`B`, and :math:`P \\le B` of it is
repaid. With :math:`q_k` the month's growth of a debt (its linkage and its rate, :math:`q_k =
(1 + r_k) I_k / I_{k-1}`), the loan is smaller than it would have been by :math:`d_k`:

* ``lower``: the same months, every column times :math:`1 - P/B` (a table is linear in its
  balance);
* ``shorter``: the household goes on paying what it paid, :math:`d_k = d_{k-1} q_k` from
  :math:`d_0 = P`, until the loan ends: the last payments are the ones repaid.

The payments saved :math:`s_k` are worth :math:`P` at the loan's own rate, in both.

**The fee** of the Banking Order (Early Repayment of a Housing Loan), 2002, as amended in 2014
(sections in brackets): the most the law allows, an estimate.

* up to ₪60 [3(1)]; 0.1% of :math:`P` with less than ten days' notice [3(2)]; on the 1st to the
  15th, a linked loan pays :math:`P` times half the average monthly change of the last twelve
  indices [5];
* **discounting**: with :math:`f_i` the payments repaid, up to the rate's next change (the balance
  counts as a payment on that day) [4(1), 7(a)],

  .. math:: x = \\sum_i \\frac{f_i}{(1+A)^i} - \\max\\Big(
      \\sum_i \\frac{f_i}{(1+R)^i},\\; \\sum_i \\frac{f_i}{(1+C)^i}\\Big)

  the lower of 3(3) and 3(4) [3(5)]: :math:`R` the loan's monthly rate, :math:`A` and :math:`C` the
  average ones at the repayment and at the grant (the last change of the rate, when it changes
  [4(4)]), both for the time left [7(a)]. They are published as effective yearly rates, so the
  monthly one is :math:`(1 + e)^{1/12} - 1`; the loan's is its yearly one over 12. :math:`C`
  unknown is :math:`R` [3(4)];
* :math:`x > 0` is reduced by 20% from three years after the grant and by 30% from five [8(b)].
  :math:`x < 0` (the rates rose) is set off, whole, against the other parts [7(b), 7(c)]; the fee
  does not go below 0, as the order gives the borrower nothing beyond it;
* a rate that changes at least once a year, or on days not known ahead (prime), has no discounting
  [4(2)]; on the day of a change only the first part is paid [4(3)];
* a part of the loan with ``lower`` payments pays its share of the whole loan's :math:`x`
  [schedule 2, 3(2)]. With a ``shorter`` term the bank chooses: that share, or the formula on the
  last payments themselves [3(1)], which are far away and cost more. Both are given.

Two readings of the order that are ours: 3(4)'s condition (the average rate at the grant was below
the loan's) is the maximum above, also for a rate that changed since; and the monthly payments are
the periods. The supervisor's own instructions on the discounting [9(a)] are not published.

**The bar.** Investing puts :math:`P + c` (:math:`c` the fee) into an account now; repaying puts
:math:`s_k` into the same account as it is saved. The bar is the constant yearly return at which
both leave the same when the loan would have ended, after the tax on the **real** gain of each
deposit (``capital_gains.taxable``; the losses of some are set off against the gains of others).
A fee lowers the bar. A tax raises it when prices rise evenly; when they jump, the tax on the real
gain may move it a little either way.

**Money that is invested already** (MG2, ADR 0301). A lot (``Lots``) is worth :math:`v` on the
day of the repayment and cost :math:`c`, which is :math:`x` after its linkage; new money is a lot
with :math:`v = c = x`. By the end it grows to :math:`v (1+g)^n`, and its tax is on
:math:`v (1+g)^n` against :math:`c` and :math:`x I_n / I_0`. Investing keeps the lots the
repayment would have sold; repaying has those a smaller sale left, what the sale brought above
:math:`P + c`, and the :math:`s_k`.

Next to new money, keeping a lot sold for :math:`P + c` after a tax :math:`\\tau (v - x)` leaves
:math:`\\tau (1 - \\tau)(v - x)\\big((1+g)^n - I_n / I_0\\big)` more: what the tax not paid yet
earns above the index. So a lot with a real gain has a lower bar, as long as that bar is above
the index.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from app.models.bars import FloatArray
from app.planner.capital_gains import taxable
from app.planner.market import PlanError
from app.planner.mortgage import RateKind, Schedule, Track, amortize

OPERATIONAL = 60.0
NO_NOTICE = 0.001
#: Section 8(b): months since the grant, and the part of the discounting that is let off.
REDUCTIONS = ((60, 0.30), (36, 0.20))
#: The bar is looked for between these monthly returns.
LOWEST, HIGHEST = -0.5, 1.0


class After(StrEnum):
    SHORTER = "shorter"
    LOWER = "lower"


class FeeWay(StrEnum):
    """How the bank discounts a part of the loan that shortens the term; its choice."""

    DEARER = "dearer"
    SHARE = "share"
    LAST = "last"


@dataclass(frozen=True, slots=True)
class Repaid:
    #: The loan after the repayment, a row per month from the one after it.
    schedule: Schedule
    #: What each of those months pays less.
    saved: FloatArray


@dataclass(frozen=True, slots=True)
class Fee:
    operational: float
    no_notice: float
    index: float
    #: Before its reduction; below 0 it is set off against the parts above.
    discounting: float
    reduction: float

    @property
    def total(self) -> float:
        other = self.operational + self.no_notice + self.index
        return max(other + self.discounting - self.reduction, 0.0)


@dataclass(frozen=True, slots=True)
class Fees:
    """The fee by each way the bank may take; the same one twice when it has no choice."""

    share: Fee
    last: Fee

    def by(self, way: FeeWay = FeeWay.DEARER) -> Fee:
        if way is FeeWay.DEARER:
            return max(self.share, self.last, key=lambda fee: fee.total)
        return self.share if way is FeeWay.SHARE else self.last


def check_month(track: Track, month: int) -> None:
    if not 0 <= month < track.months:
        raise PlanError(f"The loan has {track.months} payments: repay before the last of them")


def _balance(track: Track, schedule: Schedule, month: int, amount: float) -> float:
    check_month(track, month)
    balance = float(schedule.balance[month - 1]) if month else track.amount
    if not 0 <= amount <= balance:
        raise PlanError("Repay between nothing and the balance that is left")
    return balance


def repay(
    track: Track, schedule: Schedule, month: int, amount: float, after: After, index: FloatArray
) -> Repaid:
    """``schedule`` (``amortize``'s, on ``index``) with ``amount`` repaid right after payment
    ``month`` (0: on the first day)."""
    balance = _balance(track, schedule, month, amount)
    old = Schedule(
        **{name: getattr(schedule, name)[month:] for name in Schedule.__dataclass_fields__}
    )
    if after is After.LOWER:
        share = amount / balance if balance else 0.0
        saved, less = old.payment * share, old.balance * share
    else:
        growth = 1.0 + old.rate / 12.0
        if track.linked:
            growth = growth * (index[month + 1 : track.months + 1] / index[month : track.months])
        # From its last payment on the smaller loan owes nothing: all of the old one is saved.
        saved, less = old.payment.copy(), old.balance.copy()
        gap = amount
        for k, (g, left) in enumerate(zip(growth, old.balance, strict=True)):
            if gap >= (old.balance[k - 1] if k else balance):
                break
            gap *= g
            saved[k] = max(gap - left, 0.0)
            less[k] = gap = min(gap, left)
    # Interest and linkage run on what was owed when the month started.
    before = np.concatenate(([balance], old.balance[:-1]))
    owed = before - np.concatenate(([amount], less[:-1]))
    part = np.divide(owed, before, out=np.zeros(len(owed)), where=before > 0)
    payment, interest = old.payment - saved, old.interest * part
    left = Schedule(
        payment=payment,
        interest=interest,
        principal=payment - interest,
        linkage=old.linkage * part,
        balance=old.balance - less,
        rate=old.rate,
    )
    return Repaid(left, saved)


def discounted_months(track: Track, month: int, *, on_day: bool = True) -> int:
    """How many payments after ``month`` the fee discounts: all of them, or those up to the
    rate's next change (none on the day of one, or when it changes at least once a year).
    ``on_day``: whether the repayment is on the payment's own day, or on one after it."""
    left = track.months - month
    if track.kind is RateKind.FIXED:
        return left
    if track.kind is RateKind.PRIME or track.reset_months <= 12:  # noqa: PLR2004
        return 0
    if on_day and on_change(track, month):
        return 0
    return min(track.reset_months - month % track.reset_months, left)


def on_change(track: Track, month: int) -> bool:
    """Whether the rate changes on the day of payment ``month``."""
    return track.kind is RateKind.VARIABLE and month > 0 and month % track.reset_months == 0


def last_set(track: Track, month: int) -> int:
    """The payment after which the rate was granted: section 4(4), when it last changed."""
    return month - month % track.reset_months if track.kind is RateKind.VARIABLE else 0


def let_off(month: int) -> float:
    """The part of the discounting that is not paid after payment ``month``."""
    return next((part for months, part in REDUCTIONS if month >= months), 0.0)


def _worth(flows: FloatArray, monthly: float) -> float:
    return float(np.sum(flows * (1.0 + monthly) ** -np.arange(1.0, len(flows) + 1.0)))


def early_fee(
    track: Track,
    anchor: FloatArray,
    index: FloatArray,
    month: int,
    amount: float,
    after: After,
    *,
    average: float,
    average_at_grant: float | None = None,
    notice: bool = True,
    index_change: float | None = None,
    on_day: bool = True,
) -> Fees:
    """The most the law lets the bank take for repaying ``amount`` after payment ``month``.

    ``average`` and ``average_at_grant`` are the published effective yearly rates for
    ``discounted_months`` (not read where there are none); ``index_change`` is the average monthly
    change of the last twelve indices, given when the day is the 1st to the 15th; ``on_day`` is
    ``discounted_months``'."""
    # The order discounts the payments of the contract: no index and no rate of the future.
    known = index.copy()
    known[month:] = index[month]
    schedule = amortize(track, anchor, known)
    left = _balance(track, schedule, month, amount)  # refuses an amount that is not owed
    if on_day and on_change(track, month):
        only = Fee(OPERATIONAL, 0.0, 0.0, 0.0, 0.0)
        return Fees(only, only)
    h = discounted_months(track, month, on_day=on_day)
    loan = float(schedule.rate[month]) / 12.0

    def fee(how: After) -> Fee:
        paid = repay(track, schedule, month, amount, how, known)
        x = 0.0
        if h:
            flows = paid.saved[:h].copy()
            flows[-1] += schedule.balance[month + h - 1] - paid.schedule.balance[h - 1]
            granted = loan if average_at_grant is None else _monthly(average_at_grant)
            x = _worth(flows, _monthly(average)) - _worth(flows, min(loan, granted))
        return Fee(
            operational=OPERATIONAL,
            no_notice=0.0 if notice else NO_NOTICE * amount,
            index=amount * max(index_change or 0.0, 0.0) / 2.0 if track.linked else 0.0,
            discounting=x,
            reduction=max(x, 0.0) * let_off(month),
        )

    # A share of the whole loan's payments is what lower payments save.
    share = fee(After.LOWER)
    # Schedule 2(C) gives the bank a choice only where a part is repaid.
    return Fees(share, share if after is After.LOWER or amount >= left else fee(After.SHORTER))


def _monthly(effective: float) -> float:
    return (1.0 + effective) ** (1.0 / 12.0) - 1.0


@dataclass(frozen=True, slots=True)
class Lots:
    """What an account holds on the day of the repayment, a value per lot (module docstring)."""

    value: FloatArray
    cost: FloatArray
    linked: FloatArray
    #: Of an account that pays no tax on gains.
    exempt: bool = False

    @classmethod
    def new(cls, amount: float) -> Lots:
        """Money that goes in on the day."""
        lot = np.array([amount])
        return cls(lot, lot, lot)


def left_after_tax(
    held: Sequence[Lots], saved: FloatArray, index: FloatArray, monthly: FloatArray, tax: float
) -> FloatArray:
    """What an account holds on the last of the dates ``0..n``, all sold on it: ``held`` on date 0
    and ``saved[k - 1]`` put in on date ``k``, growing by ``monthly``. ``index`` is the CPI on the
    dates. The last axis is the dates'; the others (worlds, returns) broadcast."""
    growth, rise = 1.0 + np.asarray(monthly)[..., None], index[..., -1:] / index
    value = saved * growth ** np.arange(saved.shape[-1] - 1.0, -1.0, -1.0)
    gain: FloatArray = taxable(value, saved, saved * rise[..., 1:]).sum(axis=-1)
    total: FloatArray = value.sum(axis=-1)
    for lots in held:
        value = lots.value * growth ** saved.shape[-1]
        total = total + value.sum(axis=-1)
        if not lots.exempt:
            gain = gain + taxable(value, lots.cost, lots.linked * rise[..., :1]).sum(axis=-1)
    return total - tax * np.maximum(gain, 0.0)


def breakeven(
    invest: Sequence[Lots],
    repay: Sequence[Lots],
    saved: FloatArray,
    index: FloatArray,
    tax: float,
) -> FloatArray:
    """The constant yearly return at which ``invest`` leaves what ``repay`` leaves with ``saved``
    added month by month; above it investing wins. ``index`` is the CPI from the repayment's day to
    the loan's last. A value for each world of ``saved`` and ``index``; NaN where no return is."""
    nothing = np.zeros_like(saved)

    def ahead(monthly: FloatArray) -> FloatArray:
        return left_after_tax(invest, nothing, index, monthly, tax) - left_after_tax(
            repay, saved, index, monthly, tax
        )

    low = np.full(saved.shape[:-1], LOWEST)
    high = np.full(saved.shape[:-1], HIGHEST)
    known = (ahead(low) < 0.0) & (ahead(high) > 0.0)
    while np.max(high - low) > 1e-13:  # noqa: PLR2004
        middle = (low + high) / 2.0
        below = ahead(middle) < 0.0
        low, high = np.where(below, middle, low), np.where(below, high, middle)
    return np.where(known, (1.0 + (low + high) / 2.0) ** 12 - 1.0, np.nan)


def real(nominal: FloatArray | float, index: FloatArray) -> FloatArray:
    """A yearly return after the average yearly growth of ``index`` (monthly dates)."""
    years = (index.shape[-1] - 1) / 12.0
    return (1.0 + nominal) / (index[..., -1] / index[..., 0]) ** (1.0 / years) - 1.0
