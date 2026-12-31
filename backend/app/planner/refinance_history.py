"""The average rates an offer starts from, and a refinancing on every month they are published for
(MG4, ADR 0303).

**The average offer.** The Bank of Israel publishes the average of new mortgages by the time until
they are repaid or their rate may change (``app.planner.average_rates``): the term of a fixed rate,
the period of a variable one, and "up to a year" for prime, whose changes are not known ahead. They
are effective, and a loan's rate is a nominal one: :math:`12\\,((1 + e)^{1/12} - 1)`. Prime's is
given as a spread, against the prime rate of the month that was averaged.

**The sweep.** A loan like today's is taken on every month there are averages for and replaced
some years later. Its rate is the average of the day it was set plus today's margin above the
average, and the offer's is the average of the day of the refinancing plus today's margin of the
offer. As much is owed on the day as today. The gain is ``app.planner.refinance``'s, of what is
known on that day: the Bank of Israel rate stays and prices rise evenly after it, so a start does
not have to have ended. An unlinked variable rate still changes next, by the move of the Bank of
Israel rate since it was set, so the start of the loan's own day is today's answer; a linked one is
real and stays (ADR 0302, 0304).

**An offer at the average.** The discounting takes all that a fixed loan would gain, unless its rate
was above the average of its day for the time that is left: the reduction less ₪60 is gained, and
nothing before three years. A variable rate's discounting ends at its next change, while the gain
goes on to the last payment, so either may be the larger.

A rate that changes every year or more often pays no discounting, so there is nothing to sweep.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from app.planner.average_rates import average_rate
from app.planner.deposits import add_months, day_number, months_between
from app.planner.mortgage import PRIME_MARGIN, RateKind, Track, amortize
from app.planner.prepay import After, discounted_months, early_fee, last_set
from app.planner.prepay_data import Path, index_change
from app.planner.refinance import Switch

if TYPE_CHECKING:
    from app.planner.data import Macro

#: The first month of the average rates (the linked ones').
FIRST = date(2011, 7, 1)


class Average(NamedTuple):
    #: Nominal yearly, or a spread above prime; a fraction.
    rate: float
    #: The month of the loans it averages.
    month: str


def nominal(effective: float) -> float:
    """The yearly rate over 12 of a loan that costs ``effective`` a year."""
    return 12.0 * ((1.0 + effective) ** (1.0 / 12.0) - 1.0)


def boi_rate(day: date, macro: Macro) -> float:
    series = macro.get("boi_rate").data
    at = int(np.searchsorted(series.days, day_number(day), side="right")) - 1
    return float(series.values[max(at, 0)]) / 100.0


def average_offer(track: Track, day: date, macro: Macro) -> Average | None:
    """The average rate of new loans like ``track`` that was known on ``day``."""
    prime = track.kind is RateKind.PRIME
    until = 12 if prime else track.months
    if track.kind is RateKind.VARIABLE:
        until = min(track.reset_months, until)
    got = average_rate(day, until, linked=track.linked)
    if got is None:
        return None
    rate = nominal(got.rate)
    if prime:
        rate -= boi_rate(date.fromisoformat(f"{got.month}-15"), macro) + PRIME_MARGIN
    return Average(rate, got.month)


@dataclass(frozen=True, slots=True)
class Plan:
    """What is swept: today's track and its offer, and their margins above the average ones."""

    track: Track
    offer: Track
    #: The offer is for as long as the track has left, whatever its months are.
    whole_term: bool
    taken: date
    left: float
    loan_margin: float
    offer_margin: float
    costs: float = 0.0
    in_loan: bool = False
    notice: bool = True
    inflation: float = 0.02


class Start(NamedTuple):
    taken: date
    #: The day of the refinancing.
    day: date
    rate: float
    offered: float
    #: The average rate the fee is discounted by, from the day the rate was set to this one.
    moved: float
    fee: float
    gain: float


def _start(plan: Plan, taken: date, month: int, macro: Macro) -> Start | None:
    """None: an average rate of one of the days is not known."""
    day, left = add_months(taken, month), plan.track.months - month
    was_set = add_months(taken, last_set(plan.track, month))
    offer = replace(plan.offer, months=left) if plan.whole_term else plan.offer
    linked = plan.track.linked
    then, now = average_offer(plan.track, was_set, macro), average_offer(offer, day, macro)
    after = average_rate(day, left, linked=linked)
    h = discounted_months(plan.track, month)
    a, c = (average_rate(on, h or left, linked=linked) for on in (day, was_set))
    if then is None or now is None or after is None or a is None or c is None:
        return None
    track = replace(plan.track, amount=1.0, rate=max(then.rate + plan.loan_margin, 0.0))
    offer = replace(offer, rate=now.rate + plan.offer_margin)
    ahead, boi = np.arange(max(left, offer.months) + 1.0), boi_rate(day, macro)
    path = Path(
        # Until the day, the one the rate was set by: its next change is by the move since. A
        # linked rate is real, and has none (ADR 0302).
        np.repeat([boi_rate(day if linked else was_set, macro), boi], [month, len(ahead)]),
        np.concatenate((np.ones(month), (1.0 + plan.inflation) ** (ahead / 12.0))),
    )
    track = replace(track, amount=plan.left / float(amortize(track, *path).balance[month - 1]))
    switch = Switch(track, offer, path, month, after.rate, 0.0, plan.costs, plan.in_loan)
    fee = early_fee(
        track,
        *path,
        month,
        switch.left,
        After.LOWER,
        average=a.rate,
        average_at_grant=c.rate,
        notice=plan.notice,
        index_change=index_change(day, macro),
    ).share.total
    return Start(
        taken,
        day,
        track.rate,
        offer.rate,
        a.rate - c.rate,
        fee,
        replace(switch, fee=fee).gain(),
    )


def sweep(plan: Plan, years: int, today: date, macro: Macro) -> list[Start]:
    """The loan taken in every month there are averages for, replaced ``years`` later."""
    month = 12 * years
    if month >= plan.track.months:
        return []
    found = (
        _start(plan, add_months(plan.taken, k), month, macro)
        for k in range(
            -months_between(FIRST, plan.taken), months_between(plan.taken, today) - month + 1
        )
    )
    return [start for start in found if start is not None]
