"""``/api/planner/mortgage/history``: a part of a mortgage repaid, against the money invested, from
every start there is history for (MG3, ADR 0302, ``app.planner.prepay_history``).

A sweep per length: the loan's own time left, and loans of 5, 10, 15 and 20 years. The money goes
into the Market tab's mix here, and into today's portfolio at ``/ledger/mortgage-history``
(``ledger_mortgage``); ``run_history`` serves both. It takes seconds, so the page runs it as a job.

It is computed and returned, nothing more: an estimate, not financial advice (CLAUDE.md §10).
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.mortgage import Asked, MortgageRequest, asked, averages_of, refusal
from app.api.planner import MarketOptionIn, fees_of, filled, load_mix, taxes_of
from app.api.scenario import month_shifts
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.models.settings import Planner
from app.planner.data import Macro, MacroMemo
from app.planner.deposits import EPOCH, add_months
from app.planner.inflation import HISTORICAL_FROM
from app.planner.market import FillSpec, PlanError
from app.planner.notes import Assumption, Noted
from app.planner.prepay import After, discounted_months, last_set
from app.planner.prepay_history import Averages, Loan, Window, sweep
from app.planner.scenario import Account
from app.planner.study import effective_samples

router = APIRouter(tags=["planner"])

#: The job's kind: a new sweep stops the one before, whatever its money goes into.
JOB = "mortgage-history"
#: Beside the loan's own time left.
LENGTHS = (60, 120, 180, 240)

ASSUMPTIONS = (
    "Each start runs on the months as they were: the Bank of Israel rate, the consumer price "
    "index, the prices and the dollar",
    "At each start as much is owed as today, for as long, on a loan of the same age",
    "The money is new, also where the tab takes it from a holding: the tax of selling one today is "
    "not counted",
    "The tax at the end is one rate on the real gain, by the law: of a dollar asset, above the "
    "dollar's own rise",
)
FOLLOW = (
    "A rate that is not linked to prices moves with the Bank of Israel rate of the day it was set, "
    "a point for a point, and so do the average rates of the fee; prime follows by itself, and a "
    "linked rate stays as it is today to the end"
)
STAY = (
    "Every loan starts at today's rates, and its fee has today's averages; prime, and a variable "
    "rate that is not linked when it changes, follow the Bank of Israel rate"
)
TYPED = "An average rate typed for the fee is used for every length"
BOUGHT = "The mix is bought by its weights and not brought back to them"


class MortgageSweepRequest(MortgageRequest):
    """A loan and its repayment, to start at every month of the past."""

    first_start: dt.date | None = Field(
        default=None, description="Of the repayments; null: the first there is history for"
    )
    last_start: dt.date | None = None
    step_months: int = Field(default=1, ge=1, le=12)
    follow_rates: bool = Field(
        default=True, description="Move the rates with the Bank of Israel rate of the start's time"
    )


class MortgageHistoryRequest(MortgageSweepRequest):
    market: MarketOptionIn = Field(description="Its mix and its fees; its deposits are not read")


class MortgageSweepWayOut(BaseModel):
    after: After
    fee: float
    ahead: float = Field(
        description="What investing leaves above it, in the money of the start's day"
    )
    earned_pct: float = Field(description="What the money made a year, after the account's fees")
    bar_pct: float | None = Field(
        description="What it needed on the same months; null: no return makes the two equal"
    )


class MortgageSweepWindowOut(BaseModel):
    start: dt.date
    rate_pct: float = Field(description="The Bank of Israel rate on the day")
    ways: list[MortgageSweepWayOut] = Field(description="Shorter, then lower")


class MortgageSweepOut(BaseModel):
    months: int = Field(description="Left of each of its loans")
    windows: list[MortgageSweepWindowOut]
    separate: float | None = Field(description="About how many of the starts do not overlap")
    before: str | None = Field(description="Why no earlier start runs; null: none was asked for")
    after: str | None = Field(description="Why no later start does")


class MortgageHistoryOut(Noted):
    own: int = Field(description="The months left of the loan itself")
    sweeps: list[MortgageSweepOut] = Field(description="By length, the shortest first")


def _loan(body: MortgageSweepRequest, ask: Asked, months: int) -> Loan:
    """The repaid track with ``months`` left, and the averages of that long."""
    month = ask.loan.month
    track = replace(ask.loan.tracks[body.track], months=month + months)
    discounted = discounted_months(track, month, on_day=ask.on_day)
    got = averages_of(body, track, month, ask.day, discounted)
    return Loan(
        track,
        body.start,
        ask.day,
        month,
        ask.left,
        ask.amount,
        ask.loan.path.anchor,
        Averages(
            None if got.now is None else got.now.pct / 100,
            None if got.granted is None else got.granted.pct / 100,
            last_set(track, month),
        ),
        fee_way=body.fee_way,
        notice=body.notice,
        on_day=ask.on_day,
    )


def _sweep_out(
    months: int, step: int, found: Sequence[Window], skipped: dict[int, str]
) -> MortgageSweepOut:
    if not found:
        # The reason of most: the first starts are before the rate's data whatever the money is in.
        why = Counter(skipped.values()).most_common(1)
        before = why[0][0] if why else "No start is this long before today"
        return MortgageSweepOut(months=months, windows=[], separate=None, before=before, after=None)
    first, last = found[0].shift, found[-1].shift
    return MortgageSweepOut(
        months=months,
        windows=[
            MortgageSweepWindowOut(
                start=w.day,
                rate_pct=100 * w.rate,
                ways=[
                    MortgageSweepWayOut(
                        after=after,
                        fee=way.fee,
                        ahead=way.ahead,
                        earned_pct=100 * way.earned,
                        bar_pct=100 * way.bar if np.isfinite(way.bar) else None,
                    )
                    for after, way in w.ways.items()
                ],
            )
            for w in found
        ],
        separate=effective_samples(last - first, months),
        before=skipped.get(first - step),
        after=skipped.get(last + step),
    )


def run_history(
    body: MortgageSweepRequest,
    ask: Asked,
    account: Account,
    macro: Macro,
    tick: Tick,
    notes: list[str],
    *,
    seed: int | None = None,
) -> MortgageHistoryOut:
    """The sweeps of ``body`` (its settings filled), the money going into ``account``, which
    ``notes`` are about."""
    month = ask.loan.month
    own = ask.loan.tracks[body.track].months - month
    base = add_months(body.start, month)
    first = max(body.first_start or dt.date.min, EPOCH + dt.timedelta(days=HISTORICAL_FROM))
    last = min(body.last_start or dt.date.max, ask.today)
    if last < first:
        raise PlanError("The last start is before the first", "last_start")
    shifts = month_shifts(base, first, last, body.step_months)
    lengths = {
        months: [k for k in shifts if add_months(base, k + months) <= ask.today]
        for months in sorted({*LENGTHS, own})
    }
    total, done = max(sum(map(len, lengths.values())), 1), 0

    def step() -> None:
        nonlocal done
        done += 1
        tick(done / total)

    assert body.tax_pct is not None  # noqa: S101 - filled
    sweeps: list[MortgageSweepOut] = []
    for months, ran in lengths.items():
        found, skipped = sweep(
            _loan(body, ask, months), ran, account, body.tax_pct / 100, macro,
            follow=body.follow_rates, seed=seed, tick=step,
        )  # fmt: skip
        sweeps.append(_sweep_out(months, body.step_months, found, skipped))
    if not any(s.windows for s in sweeps):
        # Of the shortest one the loan can have: its grace may be longer than five years.
        grace = ask.loan.tracks[body.track].grace_months
        fits = next(s for s in sweeps if s.months == own or month + s.months > grace)
        raise PlanError(f"No start can run: {fits.before}")
    return MortgageHistoryOut(
        own=own,
        sweeps=sweeps,
        warnings=[
            *notes,
            *(Assumption(a) for a in (*ASSUMPTIONS, FOLLOW if body.follow_rates else STAY)),
            *([Assumption(TYPED)] if (body.average_pct, body.granted_pct) != (None, None) else []),
        ],
    )


def mix_history(
    body: MortgageHistoryRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
    tick: Tick = no_tick,
) -> MortgageHistoryOut:
    try:
        ask = asked(body, macro)
        assets, _, warnings = load_mix(body.market, service, macro, universe, HISTORICAL_FROM)
        fill = body.market.fill
        account = Account(
            [a.data for a in assets],
            fees_of(body.market),
            taxes_of(body.market),
            FillSpec(fill.mode, fill.granularity),
        )
        notes = [*warnings, Assumption(BOUGHT)]
        return run_history(body, ask, account, macro, tick, notes, seed=fill.seed)
    except PlanError as exc:
        raise refusal(exc) from exc


@router.post("/planner/mortgage/history")
def mortgage_history(
    body: MortgageHistoryRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> MortgageHistoryOut:
    """The repayment against the Market tab's mix, from every start."""
    return mix_history(filled(body, planner), service, MacroMemo(macro), universe)


@router.post("/planner/mortgage/history/job")
def mortgage_history_job(
    body: MortgageHistoryRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The same in the background (``/planner/jobs``)."""
    of = filled(body, planner)
    return job_out(
        jobs.start(JOB, lambda tick: mix_history(of, service, MacroMemo(macro), universe, tick))
    )


@router.get("/planner/mortgage/history/jobs/{job_id}")
def mortgage_history_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> MortgageHistoryOut:
    """A background sweep's result, or its error as the endpoint would give it."""
    return jobs.result(job_id, MortgageHistoryOut)
