"""Repaying a track early against investing the money, on the months as they were (MG3, ADR 0302).

**The sweep.** The loan is moved to every start there is history for, and all of it runs there: the
same balance :math:`B` on the start's day, the same :math:`P` of it repaid, the same months left
:math:`n` and the same age (what is left is a part of a loan that was taken before it). Every loan
of a sweep has one length; only its start moves. A start is refused unless the rate and the index
are known from the day the loan was taken, and the prices from the repayment, to the last payment.

**The rates of a start.** With :math:`a` the Bank of Israel rate, :math:`g` the day the loan was
taken, :math:`c` the day the rate was last set (a variable one's; else :math:`g`), :math:`d` the
day of the repayment, and a prime for the same days in the moved loan:

* a rate that is not linked, fixed or variable, moves by :math:`a(g') - a(g)`; prime follows
  :math:`a` by itself (``app.planner.mortgage``); a linked rate is real, and stays as it is today
  to the end, a variable one's too: a fall of ten points of :math:`a` is not one of a real rate;
* the average rates of the fee, not of linked loans: the one of the repayment by
  :math:`a(d') - a(d)`, the one of the grant by :math:`a(c') - a(c)`.

Each moves with the day it was set on, so a loan taken before a fall of the rates pays the fee of
one, and one taken before a rise next to none. None is below 0 in any month. A point of the Bank of
Israel rate is a point of a mortgage's here, which is too much for a long fixed rate: an estimate.
With ``follow`` off, the loan and the averages start at today's; an unlinked variable rate still
changes with :math:`a` after its start, by its contract.

**The money.** Investing puts :math:`P + c` (that start's fee) into the account; repaying puts in
the payments saved, each on its day, the last one on the day everything is sold. The account is the
Planner's (``app.planner.market``): its mix, its fees and the tax on dividends, and at the end one
rate on the real gain by the law. What investing leaves above repaying is in the money of the
start's day.

**The return.** What the money made a year after the account's fees, against the bar of the same
months (``prepay.breakeven``), which is a constant return. The payments saved go in later, at the
prices of their own months, so the money may pass its bar and still leave less than they do (and
the other way round), by much: what is left is ``ahead``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import NamedTuple

import numpy as np

from app.models.bars import FloatArray
from app.planner.data import InflationSpec, Macro, cpi_path
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import MarketResult, PlanError, TaxBase, TaxTiming, run_market
from app.planner.mortgage import RateKind, Track, amortize
from app.planner.prepay import After, FeeWay, Lots, breakeven, early_fee, repay
from app.planner.prepay_data import index_change, known_path
from app.planner.scenario import Account


@dataclass(frozen=True, slots=True)
class Averages:
    """The average rates the fee is computed with today; None: not needed, or not known."""

    now: float | None
    granted: float | None
    #: The payment after which the rate was last set.
    since: int = 0


@dataclass(frozen=True, slots=True)
class Loan:
    """The track as it is today, and what is repaid of it."""

    #: Its amount is not read: ``left`` is what is owed after ``month`` payments.
    track: Track
    start: date
    #: The repayment's day; it is counted right after payment ``month``.
    day: date
    month: int
    left: float
    amount: float
    #: The Bank of Israel rate on its payment dates.
    anchor: FloatArray
    averages: Averages
    fee_way: FeeWay = FeeWay.DEARER
    notice: bool = True
    on_day: bool = True


class Way(NamedTuple):
    fee: float
    #: What investing leaves above it, in the money of the start's day.
    ahead: float
    #: Yearly: what the money made after the account's fees, and what it needed (NaN: no return
    #: makes the two equal).
    earned: float
    bar: float


class Window(NamedTuple):
    #: The months the loan was moved by, and the day of its repayment.
    shift: int
    day: date
    #: The Bank of Israel rate on the day.
    rate: float
    ways: dict[After, Way]


class _Run(NamedTuple):
    """One way of a window, before its bar."""

    fee: float
    need: float
    saved: FloatArray
    cpi: FloatArray
    ahead: float
    earned: float


def invested(
    account: Account, deposits: Sequence[Deposit], end: date, cpi: CpiPath, tax: float
) -> MarketResult:
    """The account from its deposits to the day all of it is sold."""
    taxes = replace(
        account.taxes, gains=tax, base=TaxBase.LAW, timing=TaxTiming.END, rebalance=False,
        shield=False,
    )  # fmt: skip
    return run_market(
        account.assets, deposits, end, fees=account.fees, taxes=taxes, fill=account.fill, cpi=cpi
    )


def _window(
    loan: Loan,
    shift: int,
    account: Account,
    tax: float,
    macro: Macro,
    *,
    follow: bool,
    seed: int | None,
) -> tuple[date, float, dict[After, _Run]]:
    month, start = loan.month, add_months(loan.start, shift)
    path = known_path(loan.track, start, month, macro, whole=True)
    boi = float(path.anchor[month])

    def moved(rate: float, at: int) -> float:
        """``rate``, set on the day of payment ``at``."""
        by = path.anchor[at] - loan.anchor[at] if follow and not loan.track.linked else 0.0
        return rate + float(by)

    track = replace(loan.track, amount=loan.left)
    if track.kind is RateKind.VARIABLE and track.linked:
        # A real rate: today's to the end, no Bank of Israel point of another time in it.
        since = loan.averages.since
        track = replace(track, rate=track.rate + float(loan.anchor[since] - loan.anchor[0]))
        path = path._replace(anchor=np.zeros(len(path.anchor)))
    elif track.kind is RateKind.VARIABLE and not follow:
        # Today's rate on the start's day, whatever its changes until then were.
        since = loan.averages.since
        was, then = (a[since] - a[0] for a in (loan.anchor, path.anchor))
        track = replace(track, rate=track.rate + float(was - then))
    elif track.kind is not RateKind.PRIME:
        # May be below 0: a later change of it is counted from here, and no month's rate is.
        track = replace(track, rate=moved(track.rate, 0))
    table = amortize(track, *path)
    if month:  # as much is owed on the day as today
        track = replace(track, amount=loan.left**2 / float(table.balance[month - 1]))
        table = amortize(track, *path)
    owed = float(table.balance[month - 1]) if month else track.amount
    amount = min(loan.amount, owed)  # all of it, but for the rounding
    now, granted = loan.averages.now, loan.averages.granted
    change = index_change(add_months(loan.day, shift), macro)

    days = [add_months(start, month + k) for k in range(track.months - month + 1)]
    index = path.cpi[month:]
    cpi = cpi_path(InflationSpec(mode="historical"), day_number(start), day_number(days[-1]), macro)
    runs: dict[After, _Run] = {}
    for after in After:
        saved = repay(track, table, month, amount, after, path.cpi).saved
        fee = (
            early_fee(
                track,
                *path,
                month,
                amount,
                after,
                average=0.0 if now is None else max(moved(now, month), 0.0),
                average_at_grant=None
                if granted is None
                else max(moved(granted, loan.averages.since), 0.0),
                notice=loan.notice,
                index_change=change,
                on_day=loan.on_day,
            )
            .by(loan.fee_way)
            .total
        )
        need = amount + fee
        # Random fills are the start's own: the same for both ways, whatever other starts ran.
        rng = None if seed is None else np.random.default_rng([seed, days[0].toordinal()])
        into = replace(account, fill=replace(account.fill, rng=rng))
        kept = invested(into, [Deposit(days[0], need)], days[-1], cpi, tax)
        later = [
            Deposit(day, float(s)) for day, s in zip(days[1:-1], saved[:-1], strict=True) if s > 0
        ]
        put_in = invested(into, later, days[-1], cpi, tax).net_value if later else 0.0
        runs[after] = _Run(
            fee,
            need,
            saved,
            index,
            (kept.net_value - put_in - float(saved[-1])) * float(index[0] / index[-1]),
            (kept.proceeds / need) ** (12.0 / len(saved)) - 1.0,
        )
    return days[0], boi, runs


def sweep(
    loan: Loan,
    shifts: Iterable[int],
    account: Account,
    tax: float,
    macro: Macro,
    *,
    follow: bool = True,
    seed: int | None = None,
    tick: Callable[[], None] = lambda: None,
) -> tuple[list[Window], dict[int, str]]:
    """The loan started ``shifts`` months later (or earlier) than it was: the starts that ran, and
    why the others did not. ``seed`` is of the account's random fills; ``tick`` is called after
    each start."""
    found: list[tuple[int, date, float, dict[After, _Run]]] = []
    skipped: dict[int, str] = {}
    for shift in shifts:
        try:
            found.append(
                (shift, *_window(loan, shift, account, tax, macro, follow=follow, seed=seed))
            )
        except PlanError as exc:
            skipped[shift] = str(exc)
        tick()
    if not found:
        return [], skipped
    bars: dict[After, FloatArray] = {}
    for after in After:
        runs = [ways[after] for *_, ways in found]
        needs = np.array([[r.need] for r in runs])
        bars[after] = breakeven(
            [Lots(needs, needs, needs)],
            [],
            np.array([r.saved for r in runs]),
            np.array([r.cpi for r in runs]),
            tax,
        )
    return [
        Window(
            shift,
            day,
            rate,
            {k: Way(r.fee, r.ahead, r.earned, float(bars[k][i])) for k, r in runs.items()},
        )
        for i, (shift, day, rate, runs) in enumerate(found)
    ], skipped
