"""``/api/planner/mortgage/refinance``: tracks of a mortgage replaced by new ones (MG4, ADR 0303,
``app.planner.refinance``), and the same on every month in history (``.../refinance/history``).

It is computed and returned, nothing more: no offer of a bank is read, and it is an estimate, not
financial advice (CLAUDE.md §10).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_macro_service
from app.api.mortgage import (
    AFTER_PAYMENT,
    MAX_TRACKS,
    NO_GRANT,
    UNPUBLISHED,
    Asked,
    LoanIn,
    MortgageAverageOut,
    MortgageFeeOut,
    MortgageRequest,
    asked,
    averages_of,
    cost_of,
    fee_out,
    refusal,
)
from app.api.scenario_constant import CurvePointOut
from app.display import fmt
from app.macro.service import MacroService
from app.models.bars import FloatArray
from app.planner.average_rates import average_rate
from app.planner.data import Macro, MacroMemo
from app.planner.deposits import add_months
from app.planner.market import PlanError
from app.planner.mortgage import PRIME_MARGIN, RateKind, Repayment, Track
from app.planner.notes import Assumption, Noted
from app.planner.prepay import (
    REDUCTIONS,
    After,
    FeeWay,
    discounted_months,
    early_fee,
    last_set,
    let_off,
    on_change,
)
from app.planner.prepay_data import index_change
from app.planner.refinance import Switch, back, may_rise, pays_below, waited
from app.planner.refinance_history import Plan, Start, average_offer, nominal, sweep
from app.planner.study import effective_samples

router = APIRouter(tags=["planner"])

#: The path reaches this far past the refinancing: the longest wait, and the longest loan after it.
AHEAD = 120 + 480
#: The new rates of the curve, and how far it goes past the offer and the rate that pays.
CURVE_POINTS, CURVE_PAST = 61, 0.01
#: Measured on ``config/mortgage_rates`` over every five years since 2011 (ADR 0304).
LINKED_MOVE = (
    "over five years its average has moved by about 0.04 points for each point of the Bank of "
    "Israel rate"
)
#: The sweep: a loan refinanced this many years after it was taken.
MOST_YEARS = 10

ASSUMPTIONS = (
    "The gain is what the payments left are worth on the day, the old ones less the new, by the "
    "average rate of new mortgages for the time the old track has left. It is the rate the fee of "
    "a fixed track is discounted by; a variable one's fee takes the average until its next "
    "change. A linked track's is above the rise of prices",
    "The fee is the most the Banking Order of 2002 (as of 2014) allows, for each track as a loan "
    "of its own: ₪60 counted for each, and a track whose rate is below the average does not lower "
    "another's fee; the "
    "bank's own statement decides",
    AFTER_PAYMENT,
    UNPUBLISHED,
)
SWEPT = (
    "Each start is as it was known on the day of its refinancing: the average rates and the Bank "
    "of Israel rate of that day, which then stay, and prices that rise evenly",
    "At each refinancing as much is owed as today",
    "The loan's rate is the average of the day it was set and the offer's the average of the day "
    "of the refinancing, each with today's margin above it",
)

#: What a variable rate does after the refinancing, by whether it is linked.
CHANGES = {
    False: "The rate changes next by the move of the Bank of Israel rate since it was set",
    True: "The linked rate stays as it is, unlike in the answer above, where it moves with the "
    "Bank of Israel rate: a linked rate follows the real yield of bonds",
}


class NewLoanIn(BaseModel):
    """What a track is replaced by."""

    kind: RateKind = RateKind.FIXED
    linked: bool = False
    reset_years: int = Field(default=5, ge=1, le=10, description="Of a variable rate")
    repayment: Literal["spitzer", "equal_principal"] = "spitzer"
    months: int | None = Field(
        default=None,
        ge=1,
        le=480,
        description="From the refinancing; null: as the track has left",
    )
    rate_pct: float | None = Field(
        default=None,
        ge=-5,
        le=30,
        description="As a track's (prime: the spread); null: today's average of such loans",
    )
    average_pct: float | None = Field(
        default=None, ge=0, le=50, description="As the repayment's, of this track"
    )
    granted_pct: float | None = Field(default=None, ge=0, le=50)


class RefinanceRequest(LoanIn):
    """A loan, and the new one offered for each of its tracks."""

    new: list[NewLoanIn | None] = Field(
        min_length=1, max_length=MAX_TRACKS, description="By track; null: it stays"
    )
    fee_in_loan: bool = Field(
        default=False, description="The fee is added to the new loan, not paid on the day"
    )
    costs: float = Field(
        default=0.0, ge=0, le=1e9, description="Every other cost, in shekels, paid on the day"
    )


class RefinancedTrackOut(BaseModel):
    track: int = Field(description="Of the loan's, from 0")
    left: float
    rate_pct: float = Field(description="The old track's yearly rate on the day")
    offer_pct: float = Field(description="The new one's; prime's is a spread")
    average_offer_pct: float | None = Field(description="Today's average of such loans")
    average_offer_month: str | None
    discount_pct: float = Field(description="The gain is discounted by it: effective, a year")
    average: MortgageAverageOut | None = Field(description="The fee's; null: nothing is discounted")
    granted: MortgageAverageOut | None
    fee: MortgageFeeOut
    costs: float = Field(description="Its part of the other costs, by what is left of it")
    payment: tuple[float, float] = Field(description="The next one: as it is, and refinanced")
    ends: dt.date = Field(description="The new loan's last payment")
    above: float = Field(description="What the old payments are worth above what is left")
    below: float = Field(description="What is borrowed above the worth of the new payments")
    gain: float = Field(description="``above`` and ``below`` less the fee and the costs")
    pays_below_pct: float | None = Field(
        description="The offer that gains nothing; null: none gains, at any rate"
    )
    curve: list[CurvePointOut] = Field(description="The gain by the offer's rate, in %")


class RefinanceWaitOut(BaseModel):
    """The same tracks refinanced on a later payment, at the rates of today."""

    day: dt.date
    reduction_pct: float = Field(description="Of the discounting, on the day")
    changes: list[int] = Field(description="The tracks whose rate changes on it, from 0")
    fee: float = Field(description="Of all the tracks, on that day")
    gain: float = Field(description="In the value of today")
    rise_pct: float | None = Field(
        description="How many points today's offers may rise until then before waiting leaves less "
        "than today's gain (below 0: has to fall); null: not at any rate"
    )


class RefinanceOut(Noted):
    day: dt.date
    owed: float = Field(description="Of the whole loan before it")
    payment: tuple[float, float] = Field(description="The whole loan's next: as it is, and after")
    to_pay: tuple[float, float] = Field(
        description="From the day on, of the whole loan; after: with the fee and the costs"
    )
    fee: float
    costs: float
    cash: float = Field(description="Paid on the day")
    gain: float
    back_months: int | None = Field(
        description="From when what is saved, in the value of the day, covers ``cash``; null: never"
    )
    reduction_pct: float = Field(description="Of the discounting, on the day")
    changes: list[int] = Field(description="The refinanced tracks whose rate changes on the day")
    tracks: list[RefinancedTrackOut]
    waits: list[RefinanceWaitOut] = Field(description="Empty: nothing is discounted on a later day")


class RefinanceHistoryRequest(RefinanceRequest):
    track: int = Field(default=0, ge=0, lt=MAX_TRACKS, description="The one swept; it has an offer")


class RefinanceStartOut(BaseModel):
    taken: dt.date
    day: dt.date = Field(description="Of the refinancing")
    rate_pct: float
    offer_pct: float
    moved_pct: float = Field(description="The average rate's move since the loan's was set")
    fee: float
    gain: float


class RefinanceSweepOut(BaseModel):
    years: int = Field(description="From the grant to the refinancing")
    starts: list[RefinanceStartOut]
    separate: float = Field(description="About how many of the starts do not overlap")


class RefinanceHistoryOut(Noted):
    years: int = Field(description="Of the loan itself, whole ones")
    loan_margin_pct: float = Field(description="The loan's rate above the average of its day")
    offer_margin_pct: float = Field(description="The offer's above today's average")
    sweeps: list[RefinanceSweepOut] = Field(description="By years, those with a start")


@dataclass(frozen=True, slots=True)
class _Offer:
    """A marked track with its offer, on the day and on any later payment."""

    new: NewLoanIn
    switch: Switch
    #: The switch after a later payment, by the average rates of today.
    after: Callable[[int], Switch]
    out: RefinancedTrackOut


def _of_track(body: RefinanceRequest, i: int, new: NewLoanIn) -> MortgageRequest:
    """The repayment of all of track ``i``."""
    loan = body.model_dump(include=set(LoanIn.model_fields))
    return MortgageRequest.model_validate(
        {**loan, "track": i, "average_pct": new.average_pct, "granted_pct": new.granted_pct}
    )


def _marked(body: RefinanceRequest) -> list[tuple[int, NewLoanIn]]:
    if len(body.new) != len(body.tracks):
        raise PlanError("Give every track its new loan, or none", "new")
    marked = [(i, new) for i, new in enumerate(body.new) if new is not None]
    if not marked:
        raise PlanError("Mark a track to refinance", "new")
    return marked


def _track_offered(new: NewLoanIn, left: int, day: dt.date, macro: Macro) -> Track:
    offer = Track(
        0.0,
        new.months or left,
        new.kind,
        linked=new.linked,
        reset_months=12 * new.reset_years,
        repayment=Repayment(new.repayment),
    )
    if new.rate_pct is not None:
        return replace(offer, rate=new.rate_pct / 100)
    average = average_offer(offer, day, macro)
    if average is None:
        raise PlanError("The average rate of such loans is not known: type the new rate", "new")
    return replace(offer, rate=average.rate)


def _curve(switch: Switch, pays: float | None) -> list[CurvePointOut]:
    around = [switch.offer.rate, *([] if pays is None else [pays])]
    low, high = min(around) - CURVE_PAST, max(around) + CURVE_PAST
    # A rate is not below 0; prime's spread takes it there where prime itself does.
    prime = switch.offer.kind is RateKind.PRIME
    floor = -(float(switch.path.anchor[switch.month]) + PRIME_MARGIN) if prime else 0.0
    low = min(max(low, floor), switch.offer.rate)
    return [
        CurvePointOut(value=100 * float(rate), difference=switch.gain(float(rate)))
        for rate in np.linspace(low, high, CURVE_POINTS)
    ]


def _offer(
    body: RefinanceRequest, ask: Asked, i: int, new: NewLoanIn, costs: float, macro: Macro
) -> _Offer:
    loan, month = ask.loan, ask.loan.month
    track, path, left = loan.tracks[i], loan.path, loan.balance(i)
    alone = _of_track(body, i, new)
    cost = cost_of(alone, ask, i, left, macro)
    offer = _track_offered(new, track.months - month, ask.day, macro)
    fees = cost.fees[After.LOWER]  # all of the track: both ways are the same

    def yearly(at: int, average: MortgageAverageOut | None) -> float:
        """What the payments left after payment ``at`` are discounted by."""
        if track.kind is RateKind.FIXED and average is not None:
            return average.pct / 100  # also when it is typed
        got = average_rate(ask.day, track.months - at, linked=track.linked)
        assert got is not None  # noqa: S101 - published since before today
        return got.rate

    discount = yearly(month, cost.averages.now)
    switch = Switch(
        track, offer, path, month, discount, fees.share.total, costs, in_loan=body.fee_in_loan
    )

    def after(later: int) -> Switch:
        """The rates do not move: the fee, and an offer at the average, are by today's averages for
        the time left then, and a rate that was set again until then was granted at today's."""
        now, then = averages_of(alone, track, later, ask.day, discounted_months(track, later))
        if cost.averages.now is None or last_set(track, later) != last_set(track, month):
            then = now  # set again, today or until then
        until = replace(
            switch,
            month=later,
            yearly=yearly(later, now),
            offer=_track_offered(new, track.months - later, ask.day, macro),
        )
        fee = early_fee(
            track,
            *path,
            later,
            until.left,
            After.LOWER,
            average=0.0 if now is None else now.pct / 100,
            average_at_grant=None if then is None else then.pct / 100,
            notice=body.notice,
            index_change=index_change(add_months(body.start, later), macro),
        )
        return replace(until, fee=fee.share.total)

    average = average_offer(offer, ask.day, macro)
    pays = pays_below(switch)
    table = switch.new()
    return _Offer(
        new,
        switch,
        after,
        RefinancedTrackOut(
            track=i,
            left=left,
            rate_pct=100 * float(loan.tables[i].rate[month]),
            offer_pct=100 * offer.rate,
            average_offer_pct=None if average is None else 100 * average.rate,
            average_offer_month=None if average is None else average.month,
            discount_pct=100 * discount,
            average=cost.averages.now,
            granted=cost.averages.granted,
            fee=fee_out(fees, FeeWay.SHARE),
            costs=costs,
            payment=(float(switch.old[0]), float(table.payment[0])),
            ends=add_months(body.start, month + offer.months),
            above=switch.above,
            below=switch.below(),
            gain=switch.gain(),
            pays_below_pct=None if pays is None else 100 * pays,
            curve=_curve(switch, pays),
        ),
    )


def _waits(body: RefinanceRequest, offers: Sequence[_Offer], month: int) -> list[RefinanceWaitOut]:
    """The days the law lets the tracks go for less: the reductions, and a change of a rate."""
    discounted = [
        o.switch.track
        for o in offers
        if discounted_months(o.switch.track, month, on_day=False)  # not prime, not every year
    ]
    if not discounted:
        return []
    # Of a track that ends by then the rate does not change.
    changes = {
        later
        for t in discounted
        if t.kind is RateKind.VARIABLE and (later := last_set(t, month) + t.reset_months) < t.months
    }
    days = sorted({m for m, _ in REDUCTIONS} | changes)
    gain = sum(o.switch.gain() for o in offers)
    out: list[RefinanceWaitOut] = []
    for later in days:
        if not month < later < max(t.months for t in discounted):
            continue
        # A track that ends before that day has nothing left to gain; the others pay its costs.
        left = [o for o in offers if later < o.switch.track.months]
        whole = sum(o.out.left for o in left)
        then = [replace(o.after(later), costs=body.costs * o.out.left / whole) for o in left]
        worth = [(waited(o.switch, s), s) for o, s in zip(left, then, strict=True)]
        # From the offers on the screen: on that day one at the average is by a shorter time.
        shown = [
            (d, replace(s, offer=replace(s.offer, rate=o.switch.offer.rate)))
            for o, (d, s) in zip(left, worth, strict=True)
        ]
        rise = may_rise(shown, gain)
        out.append(
            RefinanceWaitOut(
                day=add_months(body.start, later),
                reduction_pct=100 * let_off(later),
                changes=[o.out.track for o in left if on_change(o.switch.track, later)],
                fee=sum(s.fee for s in then),
                gain=sum(d * s.gain() for d, s in worth),
                rise_pct=None if rise is None else 100 * rise,
            )
        )
    return out


def _notes(body: RefinanceRequest, ask: Asked, offers: Sequence[_Offer]) -> list[str]:
    out: list[str] = [Assumption(a) for a in ASSUMPTIONS]
    month = ask.loan.month
    for o in offers:
        name, track = f"Track {o.out.track + 1}", o.switch.track
        if o.out.average is not None and o.out.granted is None:
            out.append(f"{name}: {NO_GRANT}")
        offer = o.switch.offer
        if (offer.kind, offer.linked) != (track.kind, track.linked):
            out.append(
                f"{name} changes its kind: what it gains is for the Bank of Israel rate and the "
                "prices assumed after the refinancing"
            )
        change = last_set(track, month) + track.reset_months
        if track.kind is RateKind.VARIABLE and change < track.months:
            rates = ask.loan.tables[o.out.track].rate
            now, then = float(rates[month]), float(rates[change])
            if abs(then - now) > 5e-5:  # noqa: PLR2004 - half of the last digit shown
                out.append(
                    f"{name}, if it stays, is counted at {fmt(100 * then, 'percent')} and not "
                    f"{fmt(100 * now, 'percent')} from {add_months(body.start, change)}, when its "
                    "rate changes: by the move of the Bank of Israel rate since it was set"
                    + (
                        f". A linked rate follows the real yield of bonds: {LINKED_MOVE}"
                        if track.linked
                        else ""
                    )
                )
    return out


def _offers(body: RefinanceRequest, macro: Macro) -> tuple[Asked, list[_Offer]]:
    marked = _marked(body)
    ask = asked(_of_track(body, *marked[0]), macro, ahead=AHEAD)
    left = {i: ask.loan.balance(i) for i, _ in marked}
    whole = sum(left.values())
    return ask, [
        _offer(body, ask, i, new, body.costs * left[i] / whole, macro) for i, new in marked
    ]


def answer(body: RefinanceRequest, macro: Macro) -> RefinanceOut:
    ask, offers = _offers(body, macro)
    loan, month = ask.loan, ask.loan.month
    marked = {o.out.track for o in offers}
    rest = [t for i, t in enumerate(loan.tables) if i not in marked]
    others = sum(float(np.sum(t.payment[month:])) for t in rest)
    next_other = sum(float(t.payment[month]) for t in rest)
    cash = sum(o.switch.cash for o in offers)
    each = [o.switch.saved() for o in offers]
    saved: FloatArray = np.zeros(max(map(len, each)))
    for line in each:
        saved[: len(line)] += line
    return RefinanceOut(
        day=ask.day,
        owed=sum(loan.balance(i) for i in range(len(loan.tracks))),
        payment=(
            next_other + sum(o.out.payment[0] for o in offers),
            next_other + sum(o.out.payment[1] for o in offers),
        ),
        to_pay=(
            others + sum(float(np.sum(o.switch.old)) for o in offers),
            others + sum(float(np.sum(o.switch.new().payment)) for o in offers) + cash,
        ),
        fee=sum(o.switch.fee for o in offers),
        costs=body.costs,
        cash=cash,
        gain=sum(o.out.gain for o in offers),
        back_months=back(saved, cash),
        reduction_pct=100 * let_off(month),
        changes=[o.out.track for o in offers if ask.on_day and on_change(o.switch.track, month)],
        tracks=[o.out for o in offers],
        waits=_waits(body, offers, month),
        warnings=_notes(body, ask, offers),
    )


def _start_out(start: Start) -> RefinanceStartOut:
    return RefinanceStartOut(
        taken=start.taken,
        day=start.day,
        rate_pct=100 * start.rate,
        offer_pct=100 * start.offered,
        moved_pct=100 * start.moved,
        fee=start.fee,
        gain=start.gain,
    )


def history(body: RefinanceHistoryRequest, macro: Macro) -> RefinanceHistoryOut:
    ask, offers = _offers(body, macro)
    picked = next((o for o in offers if o.out.track == body.track), None)
    if picked is None:
        raise PlanError("Mark the track to look at in history", "new")
    track, month, new = picked.switch.track, ask.loan.month, picked.new
    if not discounted_months(track, month, on_day=False):
        raise PlanError(
            f"Track {body.track + 1}'s rate changes every year or more often, so its fee has no "
            "discounting: every start would gain what today's offer does",
            "new",
        )
    said = (*ASSUMPTIONS[:2], *SWEPT)
    if track.kind is RateKind.VARIABLE:
        said = (*said, CHANGES[track.linked])
    notes: list[str] = [Assumption(a) for a in said]
    was_set = add_months(body.start, last_set(track, month))
    then = average_offer(track, was_set, macro)
    average = then and then.rate
    if average is None and new.granted_pct is not None:  # typed for the fee: of the time left
        average = nominal(new.granted_pct / 100)
    loan_margin = 0.0
    if average is None:
        notes.append(
            "The average rate of the loan's own day is not published: at each start it is taken at "
            "the average rate"
        )
    else:
        loan_margin = picked.out.rate_pct / 100 - average
    offer_margin = (picked.out.offer_pct - (picked.out.average_offer_pct or 0.0)) / 100
    plan = Plan(
        track,
        picked.switch.offer,
        new.months is None,
        body.start,
        picked.out.left,
        loan_margin,
        offer_margin,
        picked.switch.costs,
        body.fee_in_loan,
        body.notice,
        body.inflation_pct / 100,
    )
    found = {y: sweep(plan, y, ask.today, macro) for y in range(1, MOST_YEARS + 1)}
    if not any(found.values()):
        raise PlanError("No loan of this length can be refinanced a year after it was taken", "new")
    return RefinanceHistoryOut(
        years=month // 12,
        loan_margin_pct=100 * loan_margin,
        offer_margin_pct=100 * offer_margin,
        sweeps=[
            RefinanceSweepOut(
                years=years,
                starts=[_start_out(s) for s in starts],
                separate=effective_samples(len(starts) - 1, 12 * years),
            )
            for years, starts in found.items()
            if starts
        ],
        warnings=notes,
    )


@router.post("/planner/mortgage/refinance")
def mortgage_refinance(
    body: RefinanceRequest, macro: Annotated[MacroService, Depends(get_macro_service)]
) -> RefinanceOut:
    """Tracks replaced by new loans: the fee, the gain and the rate from which it pays."""
    try:
        return answer(body, MacroMemo(macro))
    except PlanError as exc:
        raise refusal(exc) from exc


@router.post("/planner/mortgage/refinance/history")
def mortgage_refinance_history(
    body: RefinanceHistoryRequest, macro: Annotated[MacroService, Depends(get_macro_service)]
) -> RefinanceHistoryOut:
    """A loan taken in every month the average rates are published for, refinanced later."""
    try:
        return history(body, MacroMemo(macro))
    except PlanError as exc:
        raise refusal(exc) from exc
