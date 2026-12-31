"""``/api/planner/mortgage``: a part of a mortgage repaid today or later, against leaving the money
invested (MG2, ADR 0301; the fee, the bar and their proof are ``app.planner.prepay``'s).

Three ways side by side: repay and shorten, repay and lower the payments, or keep the loan and
invest. All three take the same money out of the household every month until the repaid track would
have ended: what a repayment saves goes into the same account as it is saved. The money is new here,
and a holding's at ``/ledger/repay-mortgage`` (``ledger_mortgage``); ``answer`` serves both.

It is computed and returned, nothing more: an estimate, not financial advice (CLAUDE.md §10).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Annotated, Literal, NamedTuple, Self

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_macro_service, get_planner_settings
from app.api.home import TrackTermsIn
from app.api.ledger_performance import israel_today
from app.api.planner import InvalidPlanError, Percent, WorldsIn, filled
from app.api.scenario_constant import CurvePointOut
from app.display import fmt
from app.macro.service import MacroService
from app.models.bars import FloatArray
from app.models.settings import Planner
from app.models.synthetic import LAST_DAY
from app.planner.average_rates import average_rate
from app.planner.data import Macro, MacroMemo
from app.planner.deposits import add_months, months_between
from app.planner.market import PlanError
from app.planner.mortgage import RateKind, Schedule, Track, amortize
from app.planner.notes import Assumption, Noted
from app.planner.prepay import (
    After,
    Fee,
    Fees,
    FeeWay,
    Lots,
    Repaid,
    breakeven,
    discounted_months,
    early_fee,
    left_after_tax,
    real,
    repay,
)
from app.planner.prepay_data import INFLATION, Path, constant_path, drawn_paths, index_change

router = APIRouter(tags=["planner"])

MAX_TRACKS = 3
#: The returns of the curve: this many, from 0% to 10% at least and past every bar.
CURVE_POINTS = 81
#: The deciles of the bars over the drawn worlds.
DECILES = (0.1, 0.5, 0.9)
#: A payment below half an agora is none.
NOTHING = 0.005

ASSUMPTIONS = (
    "Every way takes the same money out of the household each month: what a repayment saves is "
    "invested as it is saved, until the repaid track would have ended",
    "The tax at the end is one rate on the real gain of all the account; selling it then is "
    "without a fee",
    "The fee is the most the Banking Order of 2002 (as of 2014) allows; the bank's own statement "
    "decides",
    "The repayment is counted right after the last payment before its day: the interest of the "
    "days between is not",
    "Until the repayment, prices that are not published yet rise by 2% a year",
)


class LoanTrackIn(TrackTermsIn):
    amount: float = Field(gt=0, le=1e12, description="Shekels: see ``amounts``")


class MortgageRequest(WorldsIn):
    """A loan of up to three tracks, all from one day, and what is repaid of one of them."""

    start: dt.date = Field(le=LAST_DAY, description="The day the loan was taken")
    day: dt.date | None = Field(
        default=None, le=LAST_DAY, description="The repayment's; null: today"
    )
    tracks: list[LoanTrackIn] = Field(min_length=1, max_length=MAX_TRACKS)
    amounts: Literal["left", "borrowed"] = Field(
        default="left", description="A track's amount: what is left of it today, or was borrowed"
    )
    track: int = Field(default=0, ge=0, lt=MAX_TRACKS, description="The one repaid, from 0")
    amount: float | None = Field(
        default=None, gt=0, le=1e12, description="Repaid of it; null: all that is left"
    )
    fee_way: FeeWay = Field(
        default=FeeWay.DEARER, description="How the bank discounts a shorter term; its choice"
    )
    notice: bool = Field(default=True, description="Ten days' notice was given")
    average_pct: float | None = Field(
        default=None,
        ge=0,
        le=50,
        description="The average rate of new mortgages for the time left, effective yearly; null: "
        "the Bank of Israel's on the day",
    )
    granted_pct: float | None = Field(
        default=None, ge=0, le=50, description="The same on the day of the grant"
    )
    rate_pct: float | None = Field(
        default=None,
        ge=-5,
        le=50,
        description="The Bank of Israel rate after the repayment; null: it stays",
    )
    inflation_pct: float = Field(
        default=INFLATION * 100, gt=-50, le=100, description="A year, after the repayment"
    )
    tax_pct: Percent | None = Field(
        default=None, description="On the account's real gain at the end; null: Settings'"
    )
    return_pct: float = Field(
        default=6.0, ge=-50, le=100, description="The account's, a year, after its fees"
    )
    draw: bool = Field(
        default=False, description="Also the bars over drawn worlds of the rate and the CPI"
    )

    def with_settings(self, p: Planner) -> Self:
        tax = p.gains_tax_pct if self.tax_pct is None else self.tax_pct
        return super().with_settings(p).model_copy(update={"tax_pct": tax})


class MortgageFeeOut(BaseModel):
    """In shekels; ``total`` is the sum of the parts less the reduction, and not below 0."""

    total: float
    operational: float
    no_notice: float
    index: float
    discounting: float = Field(description="Below 0: set off against the other parts")
    reduction: float
    other: float | None = Field(
        description="The total by the bank's other way; null: it has one way only"
    )


class MortgageBarOut(BaseModel):
    """The yearly return of the account, after its fees, from which investing wins."""

    nominal_pct: float
    real_pct: float = Field(description="Above the inflation")
    untaxed_pct: float | None = Field(description="With no tax, now or at the end")


class MortgageDrawnOut(BaseModel):
    """The bar over the drawn worlds: the lowest decile, the median and the highest."""

    nominal_pct: list[float]
    real_pct: list[float]


class MortgageOptionOut(BaseModel):
    after: After
    fee: MortgageFeeOut
    payment: float = Field(description="The next one of the whole loan")
    payments: int = Field(description="Left of the repaid track")
    ends: dt.date = Field(description="The repaid track")
    to_pay: float = Field(description="From the day on: the repayment, its fee and every payment")
    money: float = Field(description="In the account when the track would have ended, after tax")
    money_real: float = Field(description="The same in the money of the repayment's day")
    ahead: float = Field(description="What investing leaves above it")
    bar: MortgageBarOut | None = Field(description="null: no return makes the two equal")
    drawn: MortgageDrawnOut | None
    curve: list[CurvePointOut] = Field(description="``ahead`` by the account's yearly return")


class MortgageAverageOut(BaseModel):
    """An average rate the fee was computed with."""

    pct: float = Field(description="Effective yearly")
    month: str | None = Field(description="Of the loans it averages; null: typed")


class MortgageKeepOut(BaseModel):
    """The loan as it is, and the money invested."""

    payment: float
    payments: int
    ends: dt.date
    to_pay: float
    money: float
    money_real: float


class MortgageOut(Noted):
    day: dt.date
    amount: float = Field(description="Repaid")
    left: float = Field(description="Of the repaid track before it, on the day")
    owed: float = Field(description="Of the whole loan before it, on the day")
    rate_pct: float = Field(description="The repaid track's in the next month")
    discounted: int = Field(description="The payments the fee discounts")
    average: MortgageAverageOut | None = Field(description="null: nothing is discounted")
    granted: MortgageAverageOut | None = Field(description="null: not known, or not needed")
    keep: MortgageKeepOut
    options: list[MortgageOptionOut] = Field(description="Shorter, then lower")
    worlds: int | None = Field(description="Drawn; null: none")


Needs = Mapping[After, float]


class Sides(NamedTuple):
    """What the account holds on the day when the money stays in it, and after each repayment."""

    invest: Sequence[Lots]
    repay: Mapping[After, Sequence[Lots]]


def new_money(needs: Needs) -> Sides:
    """The dearer way's money goes in; after the cheaper one, what it did not take."""
    most = max(needs.values())
    return Sides([Lots.new(most)], {k: [Lots.new(most - need)] for k, need in needs.items()})


@dataclass(frozen=True, slots=True)
class _Loan:
    """The request's loan on its known path and the one assumed."""

    tracks: list[Track]
    tables: list[Schedule]
    month: int
    path: Path

    def balance(self, i: int) -> float:
        return (
            float(self.tables[i].balance[self.month - 1]) if self.month else self.tracks[i].amount
        )


def _loan(body: MortgageRequest, day: dt.date, today: dt.date, macro: Macro) -> _Loan:
    if day < today:
        raise PlanError("The repayment's day has passed: pick today or a later one", "day")
    if body.start > day:
        raise PlanError("The loan starts after the repayment", "start")
    if body.track >= len(body.tracks):
        raise PlanError(f"The loan has no track {body.track + 1}", "track")
    month = months_between(body.start, day)
    tracks = [t.track(t.amount) for t in body.tracks]
    for i, t in enumerate(tracks, 1):
        if t.months <= month:
            ended = add_months(body.start, t.months)
            raise PlanError(f"Track {i} ends on {ended}, before the repayment", "tracks")
    path = constant_path(
        max(tracks, key=lambda t: t.months),
        body.start,
        month,
        macro,
        rate=None if body.rate_pct is None else body.rate_pct / 100,
        inflation=body.inflation_pct / 100,
    )
    # A table is linear in its amount: one known by what is left today is scaled to it.
    paid = months_between(body.start, today) if body.start <= today else 0
    if body.amounts == "left" and paid:
        tracks = [
            replace(t, amount=t.amount**2 / float(amortize(t, *path).balance[paid - 1]))
            for t in tracks
        ]
    return _Loan(tracks, [amortize(t, *path) for t in tracks], month, path)


def _payments(table: Schedule, month: int = 0) -> int:
    """How many payments are left after ``month`` (a grace's zeros before the last count)."""
    paid = np.flatnonzero(table.payment[month:] > NOTHING)
    return int(paid[-1]) + 1 if len(paid) else 0


def _bars(
    sides: Sides, after: After, saved: FloatArray, index: FloatArray, tax: float
) -> tuple[FloatArray, FloatArray]:
    """Nominal and real, in %: one, or one for each world."""
    nominal = breakeven(sides.invest, sides.repay[after], saved, index, tax)
    return 100 * nominal, 100 * real(nominal, index)


class _Averages(NamedTuple):
    now: MortgageAverageOut | None
    granted: MortgageAverageOut | None


def _averages(
    body: MortgageRequest, track: Track, month: int, day: dt.date, discounted: int
) -> _Averages:
    """The published averages the fee needs, or the typed ones."""
    if not discounted:
        return _Averages(None, None)
    # Section 4(4): a rate that changes was granted when it last did.
    since = month - month % track.reset_months if track.kind is RateKind.VARIABLE else 0

    def of(typed: float | None, on: dt.date) -> MortgageAverageOut | None:
        if typed is not None:
            return MortgageAverageOut(pct=typed, month=None)
        got = average_rate(on, discounted, linked=track.linked)
        return None if got is None else MortgageAverageOut(pct=100 * got.rate, month=got.month)

    return _Averages(of(body.average_pct, day), of(body.granted_pct, add_months(body.start, since)))


def _fee_out(fees: Fees, way: FeeWay) -> MortgageFeeOut:
    fee: Fee = fees.by(way)
    other = fees.last if fee is fees.share else fees.share
    return MortgageFeeOut(
        total=fee.total,
        operational=fee.operational,
        no_notice=fee.no_notice,
        index=fee.index,
        discounting=fee.discounting,
        reduction=fee.reduction,
        other=None if fees.last is fees.share else other.total,
    )


def _notes(
    body: MortgageRequest, track: Track, month: int, day: dt.date, averages: _Averages
) -> list[str]:
    out: list[str] = [Assumption(a) for a in ASSUMPTIONS]
    if averages.now is not None and averages.granted is None:
        out.append(
            "The average rate on the day of the grant is not known by the time left (it is "
            "published since July 2011 for linked loans and March 2013 for unlinked ones): the "
            "loan's own rate was used, and typing it may lower the fee"
        )
    if averages.now is not None and track.kind is RateKind.VARIABLE:
        change = add_months(body.start, month - month % track.reset_months + track.reset_months)
        if month - month % track.reset_months + track.reset_months < track.months:
            out.append(
                f"The rate of the track changes on {change}: on that day the fee is "
                f"{fmt(60, 'money', currency='₪')} alone"
            )
    if track.kind is not RateKind.FIXED and not body.draw:
        out.append(
            "The bar is for the Bank of Israel rate assumed after the repayment: draw worlds to "
            "see how far it moves"
        )
    return out


def answer(
    body: MortgageRequest,
    macro: MacroService,
    source: Callable[[Needs], Sides] = new_money,
) -> MortgageOut:
    """The three ways of ``body`` (its settings filled), the money coming from ``source``."""
    today = israel_today()
    day = body.day or today
    memo = MacroMemo(macro)
    loan = _loan(body, day, today, memo)
    i, month = body.track, loan.month
    track, table, path = loan.tracks[i], loan.tables[i], loan.path
    left = loan.balance(i)
    amount = left if body.amount is None else body.amount
    if amount > left:
        raise PlanError(
            f"Track {i + 1} has {fmt(left, 'money', currency='₪')} left on the day: repay up to it",
            "amount",
        )
    on_day = add_months(body.start, month) == day
    discounted = discounted_months(track, month, on_day=on_day)
    averages = _averages(body, track, month, day, discounted)
    if discounted and averages.now is None:
        raise PlanError("The average rate on the day is not known: type it", "average")

    paid: dict[After, Repaid] = {}
    fees: dict[After, Fees] = {}
    for after in After:
        paid[after] = repay(track, table, month, amount, after, path.cpi)
        fees[after] = early_fee(
            track,
            *path,
            month,
            amount,
            after,
            average=averages.now.pct / 100 if averages.now is not None else 0.0,
            average_at_grant=None if averages.granted is None else averages.granted.pct / 100,
            notice=body.notice,
            index_change=index_change(day, memo),
            on_day=on_day,
        )
    needs = {after: amount + f.by(body.fee_way).total for after, f in fees.items()}
    sides = source(needs)

    assert body.tax_pct is not None  # noqa: S101 - filled
    tax, index = body.tax_pct / 100, path.cpi[month : track.months + 1]
    rest = [t for k, t in enumerate(loan.tables) if k != i]
    others = sum(float(np.sum(t.payment[month:])) for t in rest)
    next_other = sum(float(t.payment[month]) for t in rest)
    deflate = float(index[0] / index[-1])
    drawn = _drawn(body, track, month, amount, sides, tax, memo) if body.draw else None

    bars = {k: _bars(sides, k, paid[k].saved, index, tax) for k in After}
    known = [float(b) for b, _ in bars.values() if np.isfinite(b)]
    low = min(0.0, np.floor(min([*known, body.return_pct]) - 1))
    high = max(10.0, np.ceil(max([*known, body.return_pct]) + 2))
    returns = np.linspace(low, high, CURVE_POINTS)
    # The typed return is the last point: its three sums are read off the same function.
    monthly = (1 + np.append(returns, body.return_pct) / 100) ** (1 / 12) - 1
    invested = left_after_tax(sides.invest, np.zeros(track.months - month), index, monthly, tax)

    def option(after: After) -> MortgageOptionOut:
        smaller, saved = paid[after].schedule, paid[after].saved
        money = left_after_tax(sides.repay[after], saved, index, monthly, tax)
        ahead = invested - money
        nominal, above = bars[after]
        untaxed = 100 * breakeven([Lots.new(needs[after])], [], saved, index, 0.0)
        payments = _payments(smaller)
        return MortgageOptionOut(
            after=after,
            fee=_fee_out(fees[after], body.fee_way),
            payment=float(smaller.payment[0]) + next_other,
            payments=payments,
            ends=add_months(body.start, month + payments) if payments else day,
            to_pay=needs[after] + float(np.sum(smaller.payment)) + others,
            money=float(money[-1]),
            money_real=float(money[-1]) * deflate,
            ahead=float(ahead[-1]),
            bar=MortgageBarOut(
                nominal_pct=float(nominal),
                real_pct=float(above),
                untaxed_pct=float(untaxed) if np.isfinite(untaxed) else None,
            )
            if np.isfinite(nominal)
            else None,
            drawn=None if drawn is None else drawn[after],
            curve=[
                CurvePointOut(value=float(r), difference=float(d))
                for r, d in zip(returns, ahead[:-1], strict=True)
            ],
        )

    return MortgageOut(
        day=day,
        amount=amount,
        left=left,
        owed=sum(loan.balance(k) for k in range(len(loan.tracks))),
        rate_pct=100 * float(table.rate[month]),
        discounted=discounted,
        average=averages.now,
        granted=averages.granted,
        keep=MortgageKeepOut(
            payment=float(table.payment[month]) + next_other,
            payments=_payments(table, month),
            ends=add_months(body.start, track.months),
            to_pay=float(np.sum(table.payment[month:])) + others,
            money=float(invested[-1]),
            money_real=float(invested[-1]) * deflate,
        ),
        options=[option(k) for k in After],
        worlds=body.runs if body.draw else None,
        warnings=_notes(body, track, month, day, averages),
    )


def _drawn(
    body: MortgageRequest,
    track: Track,
    month: int,
    amount: float,
    sides: Sides,
    tax: float,
    macro: Macro,
) -> dict[After, MortgageDrawnOut]:
    """Each way's bar on drawn worlds of the rate and the CPI, on the same money and fee."""
    runs, seed, block = body.worlds()
    saved: dict[After, list[FloatArray]] = {k: [] for k in After}
    index: list[FloatArray] = []
    for world in drawn_paths(track, body.start, month, macro, seed=seed, block=block, worlds=runs):
        table = amortize(track, *world)
        index.append(world.cpi[month:])
        for k in After:
            saved[k].append(repay(track, table, month, amount, k, world.cpi).saved)
    out: dict[After, MortgageDrawnOut] = {}
    for k in After:
        nominal, above = _bars(sides, k, np.array(saved[k]), np.array(index), tax)
        out[k] = MortgageDrawnOut(
            nominal_pct=np.nanquantile(nominal, DECILES).tolist(),
            real_pct=np.nanquantile(above, DECILES).tolist(),
        )
    return out


def refusal(exc: PlanError) -> InvalidPlanError:
    """``exc`` with the field of this form (``amortize`` names the apartment's tracks)."""
    field = exc.field and f"mortgage_{exc.field.removeprefix('home_')}"
    return InvalidPlanError(str(exc), field)


@router.post("/planner/mortgage")
def mortgage(
    body: MortgageRequest,
    macro: Annotated[MacroService, Depends(get_macro_service)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> MortgageOut:
    """Repay a part of a mortgage with new money, or invest it."""
    try:
        return answer(filled(body, planner), macro)
    except PlanError as exc:
        raise refusal(exc) from exc
