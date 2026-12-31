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
from app.errors import ChartLabError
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
    OPERATIONAL,
    After,
    Fee,
    Fees,
    FeeWay,
    Lots,
    Repaid,
    breakeven,
    discounted_months,
    early_fee,
    last_set,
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
#: The tracks are compared at the Bank of Israel rate assumed, and a point below and above it.
RATE_MOVES = (-0.01, 0.0, 0.01)

AFTER_PAYMENT = (
    "The repayment is counted right after the last payment before its day: the interest of the "
    "days between is not"
)
UNPUBLISHED = "Until the repayment, prices that are not published yet rise by 2% a year"
NO_GRANT = (
    "The average rate on the day of the grant is not known by the time left (it is published since "
    "July 2011 for linked loans and March 2013 for unlinked ones): the loan's own rate was used, "
    "and typing it may lower the fee"
)

ASSUMPTIONS = (
    "Every way takes the same money out of the household each month: what a repayment saves is "
    "invested as it is saved, until the repaid track would have ended",
    "The tax at the end is one rate on the real gain of all the account; selling it then is "
    "without a fee",
    "The fee is the most the Banking Order of 2002 (as of 2014) allows; the bank's own statement "
    "decides",
    AFTER_PAYMENT,
    UNPUBLISHED,
)


class LoanTrackIn(TrackTermsIn):
    amount: float = Field(gt=0, le=1e12, description="Shekels: see ``amounts``")


class LoanIn(BaseModel):
    """A loan of up to three tracks, all from one day, repaid early, and the years ahead."""

    start: dt.date = Field(le=LAST_DAY, description="The day the loan was taken")
    day: dt.date | None = Field(
        default=None, le=LAST_DAY, description="The repayment's; null: today"
    )
    tracks: list[LoanTrackIn] = Field(min_length=1, max_length=MAX_TRACKS)
    amounts: Literal["left", "borrowed"] = Field(
        default="left", description="A track's amount: what is left of it today, or was borrowed"
    )
    notice: bool = Field(default=True, description="Ten days' notice was given")
    rate_pct: float | None = Field(
        default=None,
        ge=-5,
        le=50,
        description="The Bank of Israel rate after the repayment; null: it stays",
    )
    inflation_pct: float = Field(
        default=INFLATION * 100, gt=-50, le=100, description="A year, after the repayment"
    )


class MortgageRequest(LoanIn, WorldsIn):
    """What is repaid of one of the loan's tracks."""

    track: int = Field(default=0, ge=0, lt=MAX_TRACKS, description="The one repaid, from 0")
    amount: float | None = Field(
        default=None, gt=0, le=1e12, description="Repaid of it; null: all that is left"
    )
    fee_way: FeeWay = Field(
        default=FeeWay.DEARER, description="How the bank discounts a shorter term; its choice"
    )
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
    drawn: list[float] | None = Field(
        description="``nominal_pct`` on drawn worlds: the lowest decile, the median, the highest"
    )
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


class MortgageTrackWayOut(BaseModel):
    after: After
    fee: float
    bars: list[float | None] = Field(
        description="``nominal_pct`` at each of ``rates_pct``; null: no return makes the two "
        "equal, or the holding is not enough"
    )


class MortgageTrackOut(BaseModel):
    """The same money taken to one of the loan's tracks alone."""

    amount: float = Field(description="Repaid: the request's, or all that is left when it is less")
    ways: list[MortgageTrackWayOut] = Field(description="As ``options``")


class MortgageOut(Noted):
    day: dt.date
    amount: float = Field(description="Repaid")
    left: float = Field(description="Of the repaid track before it, on the day")
    owed: float = Field(description="Of the whole loan before it, on the day")
    discounted: int = Field(description="The payments the fee discounts")
    average: MortgageAverageOut | None = Field(description="null: nothing is discounted")
    granted: MortgageAverageOut | None = Field(description="null: not known, or not needed")
    keep: MortgageKeepOut
    options: list[MortgageOptionOut] = Field(description="Shorter, then lower")
    worlds: int | None = Field(description="Drawn; null: none")
    rates_pct: list[float] = Field(
        description="The Bank of Israel rate after the repayment: a point down, as assumed, a "
        "point up"
    )
    tracks: list[MortgageTrackOut] = Field(description="Each of the loan's, in its order")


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


def _loan(body: LoanIn, day: dt.date, today: dt.date, macro: Macro, ahead: int) -> _Loan:
    if day < today:
        raise PlanError("The repayment's day has passed: pick today or a later one", "day")
    if body.start > day:
        raise PlanError("The loan starts after the repayment", "start")
    month = months_between(body.start, day)
    tracks = [t.track(t.amount) for t in body.tracks]
    for i, t in enumerate(tracks, 1):
        if t.months <= month:
            ended = add_months(body.start, t.months)
            raise PlanError(f"Track {i} ends on {ended}, by the repayment: remove it", "tracks")
    path = constant_path(
        replace(tracks[0], months=max(*(t.months for t in tracks), month + ahead)),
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


class Averages(NamedTuple):
    now: MortgageAverageOut | None
    granted: MortgageAverageOut | None


def averages_of(
    body: MortgageRequest, track: Track, month: int, day: dt.date, discounted: int
) -> Averages:
    """The published averages the fee needs, or the typed ones."""
    if not discounted:
        return Averages(None, None)
    since = last_set(track, month)

    def of(typed: float | None, on: dt.date) -> MortgageAverageOut | None:
        if typed is not None:
            return MortgageAverageOut(pct=typed, month=None)
        got = average_rate(on, discounted, linked=track.linked)
        return None if got is None else MortgageAverageOut(pct=100 * got.rate, month=got.month)

    return Averages(of(body.average_pct, day), of(body.granted_pct, add_months(body.start, since)))


def fee_out(fees: Fees, way: FeeWay) -> MortgageFeeOut:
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
    body: MortgageRequest, track: Track, month: int, day: dt.date, averages: Averages
) -> list[str]:
    out: list[str] = [Assumption(a) for a in ASSUMPTIONS]
    if averages.now is not None and averages.granted is None:
        out.append(NO_GRANT)
    if averages.now is not None and track.kind is RateKind.VARIABLE:
        change = month - month % track.reset_months + track.reset_months
        if change < track.months:
            out.append(
                f"The rate of the track changes on {add_months(body.start, change)}: on that day "
                f"the fee is {fmt(OPERATIONAL, 'money', currency='₪')} alone"
            )
    if (track.kind is not RateKind.FIXED or track.linked) and not body.draw:
        out.append(
            "The return that decides is for the Bank of Israel rate and the prices assumed after "
            "the repayment: draw worlds to see how far it moves"
        )
    return out


@dataclass(frozen=True, slots=True)
class Asked:
    """What a request repays, and when."""

    loan: _Loan
    today: dt.date
    day: dt.date
    amount: float
    left: float
    #: The repayment is on a payment's own day.
    on_day: bool


def asked(body: MortgageRequest, macro: Macro, *, ahead: int = 0) -> Asked:
    """``ahead``: the months after the repayment its path has to reach, past the loan's own."""
    if body.track >= len(body.tracks):
        raise PlanError(f"The loan has no track {body.track + 1}", "track")
    today = israel_today()
    day = body.day or today
    loan = _loan(body, day, today, macro, ahead)
    left = loan.balance(body.track)
    amount = left if body.amount is None else body.amount
    if amount > left + NOTHING:
        raise PlanError(
            f"Track {body.track + 1} has {fmt(left, 'money', currency='₪')} left on the day: "
            "repay up to it",
            "amount",
        )
    amount = min(amount, left)  # typed to the agora, or a scaled track's rounding
    return Asked(loan, today, day, amount, left, add_months(body.start, loan.month) == day)


@dataclass(frozen=True, slots=True)
class Cost:
    """A repayment of one track: what is left of it, and its fee."""

    paid: dict[After, Repaid]
    fees: dict[After, Fees]
    needs: Needs
    discounted: int
    averages: Averages


def cost_of(body: MortgageRequest, ask: Asked, i: int, amount: float, macro: Macro) -> Cost:
    """``amount`` repaid of track ``i``; the averages typed are the picked one's."""
    loan, month = ask.loan, ask.loan.month
    track, path = loan.tracks[i], loan.path
    if i != body.track:
        body = body.model_copy(update={"average_pct": None, "granted_pct": None})
    discounted = discounted_months(track, month, on_day=ask.on_day)
    averages = averages_of(body, track, month, ask.day, discounted)
    if discounted and averages.now is None:
        raise PlanError("The average rate on the day is not known: type it", "average")
    paid: dict[After, Repaid] = {}
    fees: dict[After, Fees] = {}
    for after in After:
        paid[after] = repay(track, loan.tables[i], month, amount, after, path.cpi)
        fees[after] = early_fee(
            track,
            *path,
            month,
            amount,
            after,
            average=averages.now.pct / 100 if averages.now is not None else 0.0,
            average_at_grant=None if averages.granted is None else averages.granted.pct / 100,
            notice=body.notice,
            index_change=index_change(ask.day, macro),
            on_day=ask.on_day,
        )
    needs = {after: amount + f.by(body.fee_way).total for after, f in fees.items()}
    return Cost(paid, fees, needs, discounted, averages)


def _track(
    body: MortgageRequest,
    ask: Asked,
    i: int,
    macro: Macro,
    source: Callable[[Needs], Sides],
    tax: float,
) -> MortgageTrackOut:
    """The money taken to track ``i`` alone: its fee, and its bar at each rate."""
    loan, month = ask.loan, ask.loan.month
    amount = min(ask.amount, loan.balance(i))
    cost = cost_of(body, ask, i, amount, macro)
    try:
        sides = source(cost.needs)
    except ChartLabError:  # a holding that is not enough for this track's fee
        sides = None
    tables: list[Schedule] = []
    for move in RATE_MOVES:
        anchor = loan.path.anchor.copy()
        anchor[month + 1 :] += move
        tables.append(amortize(loan.tracks[i], anchor, loan.path.cpi))

    def way(after: After) -> MortgageTrackWayOut:
        bars = [np.nan] * len(RATE_MOVES)
        if sides is not None:
            saved = [
                repay(loan.tracks[i], table, month, amount, after, loan.path.cpi).saved
                for table in tables
            ]
            index = loan.path.cpi[month : loan.tracks[i].months + 1]
            bars = breakeven(sides.invest, sides.repay[after], np.array(saved), index, tax)
        return MortgageTrackWayOut(
            after=after,
            fee=cost.fees[after].by(body.fee_way).total,
            bars=[100 * float(b) if np.isfinite(b) else None for b in bars],
        )

    return MortgageTrackOut(amount=amount, ways=[way(k) for k in After])


def answer(
    body: MortgageRequest,
    macro: MacroService,
    source: Callable[[Needs], Sides] = new_money,
) -> MortgageOut:
    """The three ways of ``body`` (its settings filled), the money coming from ``source``."""
    memo = MacroMemo(macro)
    ask = asked(body, memo)
    loan, day, amount, left = ask.loan, ask.day, ask.amount, ask.left
    i, month = body.track, loan.month
    track, table, path = loan.tracks[i], loan.tables[i], loan.path
    cost = cost_of(body, ask, i, amount, memo)
    paid, fees, needs, averages = cost.paid, cost.fees, cost.needs, cost.averages
    sides = source(needs)

    assert body.tax_pct is not None  # noqa: S101 - filled
    tax, index = body.tax_pct / 100, path.cpi[month : track.months + 1]
    rest = [t for k, t in enumerate(loan.tables) if k != i]
    others = sum(float(np.sum(t.payment[month:])) for t in rest)
    next_other = sum(float(t.payment[month]) for t in rest)
    deflate = float(index[0] / index[-1])
    notes = _notes(body, track, month, day, averages)
    drawn: dict[After, list[float]] = {}
    if body.draw:
        drawn, without = _drawn(body, track, month, amount, sides, tax, memo)
        if without:
            notes.append(
                f"In {fmt(without, 'count')} of the {fmt(body.runs, 'count')} drawn worlds no "
                "return makes the ways equal: the range is of the others"
            )

    bars = {
        k: float(breakeven(sides.invest, sides.repay[k], paid[k].saved, index, tax)) for k in After
    }
    known = [100 * b for b in bars.values() if np.isfinite(b)]
    low = max(-100.0, min(0.0, np.floor(min([*known, body.return_pct]) - 1)))
    high = max(10.0, np.ceil(max([*known, body.return_pct]) + 2))
    returns = np.linspace(low, high, CURVE_POINTS)
    # The typed return is the last point: its three sums are read off the same function.
    monthly = (1 + np.append(returns, body.return_pct) / 100) ** (1 / 12) - 1
    invested = left_after_tax(sides.invest, np.zeros(track.months - month), index, monthly, tax)

    def option(after: After) -> MortgageOptionOut:
        smaller, saved = paid[after].schedule, paid[after].saved
        money = left_after_tax(sides.repay[after], saved, index, monthly, tax)
        ahead = invested - money
        bar = bars[after]
        untaxed = 100 * breakeven([Lots.new(needs[after])], [], saved, index, 0.0)
        payments = _payments(smaller)
        return MortgageOptionOut(
            after=after,
            fee=fee_out(fees[after], body.fee_way),
            payment=float(smaller.payment[0]) + next_other,
            payments=payments,
            ends=add_months(body.start, month + payments) if payments else day,
            to_pay=needs[after] + float(np.sum(smaller.payment)) + others,
            money=float(money[-1]),
            money_real=float(money[-1]) * deflate,
            ahead=float(ahead[-1]),
            bar=MortgageBarOut(
                nominal_pct=100 * bar,
                real_pct=100 * float(real(bar, index)),
                untaxed_pct=float(untaxed) if np.isfinite(untaxed) else None,
            )
            if np.isfinite(bar)
            else None,
            drawn=drawn.get(after),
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
        discounted=cost.discounted,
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
        rates_pct=[100 * (float(path.anchor[month + 1]) + move) for move in RATE_MOVES],
        tracks=[_track(body, ask, k, memo, source, tax) for k in range(len(loan.tracks))],
        warnings=notes,
    )


def _drawn(
    body: MortgageRequest,
    track: Track,
    month: int,
    amount: float,
    sides: Sides,
    tax: float,
    macro: Macro,
) -> tuple[dict[After, list[float]], int]:
    """Each way's bar on drawn worlds of the rate and the CPI, on the same money and fee, and in how
    many worlds a way has none (a way with none in any world is left out)."""
    runs, seed, block = body.worlds()
    saved: dict[After, list[FloatArray]] = {k: [] for k in After}
    index: list[FloatArray] = []
    for world in drawn_paths(track, body.start, month, macro, seed=seed, block=block, worlds=runs):
        table = amortize(track, *world)
        index.append(world.cpi[month:])
        for k in After:
            saved[k].append(repay(track, table, month, amount, k, world.cpi).saved)
    bars = {
        k: breakeven(sides.invest, sides.repay[k], np.array(saved[k]), np.array(index), tax)
        for k in After
    }
    known = {k: bar[np.isfinite(bar)] for k, bar in bars.items()}
    ranges = {k: (100 * np.quantile(bar, DECILES)).tolist() for k, bar in known.items() if len(bar)}
    return ranges, runs - min(len(bar) for bar in known.values())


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
