"""``/api/planner/equity-worlds`` - the Equity tab's Worlds (ES5, ADR 0116): both plans over every
start of history or over simulated worlds of the stock, the index, the dollar and the CPI, hold
against diversify, and the concentration in the employer's stock (``app.planner.equity_worlds``),
at once or in the background (``/planner/jobs``)."""

from __future__ import annotations

import datetime as dt
import time
from dataclasses import replace
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_universe
from app.api.equity_plan import (
    EquityPlanError,
    EquityPlanRequest,
    boi_rate,
    load_stock,
    utc_start,
)
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.errors import DataUnavailableError
from app.indicators.espp_price import add_months
from app.macro.service import MacroService
from app.models.bars import SECONDS_PER_DAY, FloatArray
from app.planner.data import FxSeries, Macro
from app.planner.equity_lots import EsppPlan, RsuPlan, Salary, verified
from app.planner.equity_worlds import (
    DIVERSIFY,
    HOLD,
    Bars,
    History,
    Outcome,
    PlanTerms,
    Terms,
    every_start,
    model,
    panel,
    proceeds,
    run,
    shifts,
    simulated,
    splice_day,
)
from app.planner.inflation import historical_cpi
from app.planner.market import PlanError

router = APIRouter(tags=["planner"])

QUANTILES = (10, 25, 50, 75, 90)


class EquityWorldsRequest(EquityPlanRequest):
    mode: Literal["history", "simulate"] = Field(
        default="simulate", description="Every start of history, or simulated worlds"
    )
    method: Literal["bootstrap", "model"] = Field(
        default="bootstrap", description="Drawn months: resampled in blocks, or a model"
    )
    runs: int = Field(default=1000, ge=10, le=10_000, description="Simulated worlds")
    seed: int = Field(default=1, ge=0)
    block_months: int = Field(default=12, ge=1, le=60)
    years: int = Field(default=10, ge=1, le=40, description="From the plans' start")
    stock_mean_pct: float | None = Field(
        default=None, ge=-50, le=100, description="The model's; null: the index's"
    )
    stock_sd_pct: float | None = Field(
        default=None, ge=0, le=200, description="The model's; null: estimated"
    )
    savings: float = Field(
        default=0.0, ge=0, le=1e10, description="Other savings today, ₪; grow with the index"
    )


class BandsOut(BaseModel):
    """A value's percentiles at each anniversary."""

    p10: list[float]
    p25: list[float]
    p50: list[float]
    p75: list[float]
    p90: list[float]


class StatsOut(BaseModel):
    median: float
    mean: float
    p10: float
    p90: float


class WayOut(BaseModel):
    """Hold's or diversify's over every realization."""

    wealth: BandsOut
    wealth_real: BandsOut
    concentration: BandsOut
    #: Every realization's wealth at the end, nominal and real.
    end: list[float]
    end_real: list[float]
    stats: StatsOut
    stats_real: StatsOut


class ModelOut(BaseModel):
    """What the drawn months are made of, yearly: each series' mean growth and volatility, and
    their correlations."""

    series: list[str]
    mean_pct: list[float]
    sd_pct: list[float]
    correlation: list[list[float]]


class EquityWorldsResponse(BaseModel):
    mode: Literal["history", "simulate"]
    method: Literal["bootstrap", "model"]
    #: The anniversaries, years from the start.
    years: list[int]
    count: int
    hold: WayOut
    diversify: WayOut
    #: The share of realizations where diversify ended above hold.
    won: float
    won_real: float
    model: ModelOut | None
    history_from: dt.date
    history_to: dt.date
    #: The first drawn day (simulated worlds).
    splice: dt.date | None
    #: The first and the last start (every start).
    first_start: dt.date | None
    last_start: dt.date | None
    index_symbol: str
    seconds: float
    warnings: list[str]
    verified: bool


def _date(day: int) -> dt.date:
    return dt.date(1970, 1, 1) + dt.timedelta(days=day)


def _bands(values: FloatArray) -> BandsOut:
    q = np.percentile(values, QUANTILES, axis=0)
    return BandsOut(**{f"p{p}": row.tolist() for p, row in zip(QUANTILES, q, strict=True)})


def _stats(end: FloatArray) -> StatsOut:
    p10, median, p90 = np.percentile(end, (10, 50, 90)).tolist()
    return StatsOut(median=median, mean=float(end.mean()), p10=p10, p90=p90)


def _way(out: list[Outcome], way: int) -> WayOut:
    wealth = np.array([o.wealth[way] for o in out])
    real = wealth / np.array([o.deflator for o in out])
    return WayOut(
        wealth=_bands(wealth), wealth_real=_bands(real),
        concentration=_bands(np.array([o.concentration[way] for o in out])),
        end=wealth[:, -1].tolist(), end_real=real[:, -1].tolist(),
        stats=_stats(wealth[:, -1]), stats_real=_stats(real[:, -1]),
    )  # fmt: skip


def _label(key: str) -> str:
    return key.removeprefix("stock/") if key.startswith("stock/") else key.upper()


def plans_of(
    body: EquityPlanRequest, service: BarService, macro: Macro, universe: Universe,
    warnings: list[str],
) -> tuple[Terms, dict[str, Bars], FxSeries | None]:  # fmt: skip
    """The plans' terms of ``body``, their stocks' bars and the dollar (the Equity tab's
    loaders)."""
    fx = boi_rate(service, macro, universe, warnings)
    salary = Salary(body.salary, body.growth_pct / 100, body.year, body.points)
    plans: list[PlanTerms] = []
    stocks: dict[str, Bars] = {}

    def stock(symbol: str) -> str:
        b = load_stock(symbol, service, universe, fx)
        stocks[symbol.upper()] = Bars(b.time, b.close, b.rate, b.currency == "USD")
        return symbol.upper()

    if (e := body.espp) is not None:
        plan = EsppPlan(
            utc_start(e.start), e.contribution / 100, e.discount / 100, e.lookback_months, e.limit,
            e.leftover, e.track, e.period_start,
        )  # fmt: skip
        plans.append(PlanTerms(stock(e.symbol), plan, e.sale, e.hold_years))
    if (u := body.rsu) is not None:
        grant = RsuPlan(
            utc_start(u.start), u.grant, u.grant_in, u.grants, u.vest_years, u.cliff_months,
            u.vest_every,
        )  # fmt: skip
        plans.append(PlanTerms(stock(u.symbol), grant, u.sale, u.hold_years))
    return Terms(tuple(plans), salary, 10, insurance=body.insurance), stocks, fx


def history_of(
    body: EquityPlanRequest, service: BarService, macro: Macro, universe: Universe,
    warnings: list[str],
) -> tuple[History, Terms]:  # fmt: skip
    """The real series and the plans' terms of ``body``."""
    terms, stocks, fx = plans_of(body, service, macro, universe, warnings)
    idx = load_stock(body.index_symbol, service, universe, fx)
    try:
        cpi = historical_cpi(macro.get("cpi").data)
    except DataUnavailableError as exc:
        raise EquityPlanError(f"The CPI is unavailable: {exc.detail}") from exc
    dollar = idx.currency == "USD" or any(b.dollar for b in stocks.values())
    history = History(
        stocks,
        Bars(idx.time, idx.close, idx.rate, idx.currency == "USD"),
        (fx.days, fx.values) if fx is not None and dollar else None,
        cpi,
    )
    return history, terms


class EquityDepositOut(BaseModel):
    """Money the Equity tab's plans hand to the Market plan (ES5): a lot's net on its sale day,
    a lot still held sold on the last bar before the plan's end, or an ESPP refund."""

    date: dt.date
    amount: float
    kind: Literal["sold", "end", "refund"]


def equity_deposits(
    body: EquityPlanRequest, end: dt.date, service: BarService, macro: Macro, universe: Universe,
    warnings: list[str],
) -> list[EquityDepositOut]:  # fmt: skip
    """The plans' proceeds on history before ``end``, a deposit each (``proceeds``)."""
    terms, stocks, _ = plans_of(body, service, macro, universe, warnings)
    got = proceeds(stocks, terms, utc_start(end))
    return [
        EquityDepositOut(date=_date(t // SECONDS_PER_DAY), amount=a, kind=k)  # type: ignore[arg-type]
        for t, a, k in zip(got.time.tolist(), got.amount.tolist(), got.kind, strict=True)
        if a > 0
    ]


def run_worlds(
    body: EquityWorldsRequest, service: BarService, macro: MacroService, universe: Universe,
    tick: Tick,
) -> EquityWorldsResponse:  # fmt: skip
    started = time.perf_counter()
    warnings = ["Dividends are not modelled: the prices are split-adjusted only"]
    history, terms = history_of(body, service, macro, universe, warnings)
    terms = replace(terms, years=body.years, savings=body.savings)
    model_out: ModelOut | None = None
    splice: dt.date | None = None
    first_start = last_start = None
    try:
        p = panel(history)
        if body.mode == "history":
            moved = shifts(history, terms)
            if not moved:
                raise PlanError(
                    f"No start in the shared history has {body.years} years of bars after it"
                )
            start = np.array([terms.start], dtype=np.int64)
            first_start, last_start = (
                _date(int(add_months(start, k)[0]) // SECONDS_PER_DAY)
                for k in (moved[0], moved[-1])
            )
            out = run(every_start(history, terms), terms, len(moved), tick)
        else:
            m = None
            if body.method == "model":
                m = model(p, body.stock_mean_pct, body.stock_sd_pct)
                model_out = ModelOut(
                    series=[_label(k) for k in m.keys],
                    mean_pct=(m.yearly_mean * 100).tolist(),
                    sd_pct=(m.yearly_sd * 100).tolist(),
                    correlation=m.correlation.tolist(),
                )
            splice = _date(splice_day(history) + 1)
            realizations = simulated(
                history, terms, p, m, seed=body.seed, block=body.block_months, runs=body.runs
            )
            out = run(realizations, terms, body.runs, tick)
    except PlanError as exc:
        raise EquityPlanError(str(exc)) from exc
    tick(0.99)
    ends = np.array([o.wealth[:, -1] for o in out])
    real = ends / np.array([o.deflator[-1] for o in out])[:, None]
    return EquityWorldsResponse(
        mode=body.mode, method=body.method, years=list(range(1, body.years + 1)),
        count=len(out), hold=_way(out, HOLD), diversify=_way(out, DIVERSIFY),
        won=float((ends[:, DIVERSIFY] > ends[:, HOLD]).mean()),
        won_real=float((real[:, DIVERSIFY] > real[:, HOLD]).mean()), model=model_out,
        history_from=_date(int(p.months[0])), history_to=_date(int(p.months[-1])),
        splice=splice, first_start=first_start, last_start=last_start,
        index_symbol=body.index_symbol.upper(), seconds=time.perf_counter() - started,
        warnings=warnings, verified=verified(),
    )  # fmt: skip


@router.post(
    "/planner/equity-worlds",
    response_model=EquityWorldsResponse,
    responses={422: {"description": "No plan, too little shared history, or no start"}},
)
def equity_worlds(
    body: EquityWorldsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> EquityWorldsResponse:
    """Every realization at once."""
    return run_worlds(body, service, macro, universe, no_tick)


@router.post("/planner/equity-worlds/job", response_model=JobOut)
def equity_worlds_job(
    body: EquityWorldsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The worlds in the background (``/planner/jobs``)."""
    return job_out(
        jobs.start("equity_worlds", lambda tick: run_worlds(body, service, macro, universe, tick))
    )


@router.get("/planner/equity-worlds/jobs/{job_id}", response_model=EquityWorldsResponse)
def equity_worlds_job_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> EquityWorldsResponse:
    """A background run's result, or its error as ``/planner/equity-worlds`` would give it."""
    return jobs.result(job_id, EquityWorldsResponse)
