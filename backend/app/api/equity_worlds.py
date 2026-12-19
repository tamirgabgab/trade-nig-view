"""``/api/planner/equity-worlds`` - the Equity tab's Worlds (ES5, ADR 0116): both plans over every
start of history or over simulated worlds of the stock, the index, the dollar and the CPI, hold
against diversify, and the concentration in the employer's stock (``app.planner.equity_worlds``),
at once or in the background (``/planner/jobs``)."""

from __future__ import annotations

import datetime as dt
import time
from dataclasses import replace
from typing import Annotated, Literal, Self

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_equity_settings, get_macro_service, get_universe
from app.api.equity_plan import (
    EquityPlanError,
    EquityPlanRequest,
    EquityUsed,
    boi_rate,
    espp_plan,
    load_stock,
    rsu_plan,
    salary_of,
)
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.display import fmt
from app.errors import DataUnavailableError
from app.indicators.espp_price import add_months
from app.macro.service import MacroService
from app.models import equity as eq
from app.models.bars import SECONDS_PER_DAY, FloatArray, date_to_ts, ts_to_date
from app.models.planner import BLOCK_MAX, WORLDS_MAX, WORLDS_MIN
from app.models.settings import Equity
from app.planner.data import FxSeries, Macro
from app.planner.equity_lots import verified
from app.planner.equity_worlds import (
    DIVERSIFY,
    HOLD,
    Bars,
    DepositKind,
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
from app.planner.notes import Assumption, Noted

router = APIRouter(tags=["planner"])

QUANTILES = (10, 25, 50, 75, 90)


class EquityWorldsRequest(EquityPlanRequest):
    mode: eq.WorldsMode = Field(
        default=eq.WORLDS_MODE, description="Every start of history, or simulated worlds"
    )
    method: eq.WorldsMethod = Field(
        default=eq.WORLDS_METHOD, description="Drawn months: resampled in blocks, or a model"
    )
    runs: int | None = Field(
        default=None, ge=WORLDS_MIN, le=WORLDS_MAX, description="Simulated worlds; null: Settings'"
    )
    seed: int | None = Field(default=None, ge=0, description="Null: Settings > Equity's")
    block_months: int | None = Field(
        default=None, ge=1, le=BLOCK_MAX, description="Null: Settings > Equity's"
    )
    years: int = Field(default=eq.WORLDS_YEARS, ge=1, le=40, description="From the plans' start")
    stock_mean_pct: float | None = Field(
        default=None, ge=-50, le=100, description="The model's; null: the index's"
    )
    stock_sd_pct: float | None = Field(
        default=None, ge=0, le=200, description="The model's; null: estimated"
    )
    savings: float = Field(
        default=0.0, ge=0, le=1e10, description="Other savings today, ₪; grow with the index"
    )

    def worlds(self, e: Equity) -> tuple[int, int, int]:
        """The worlds, the seed and the block: the request's, or Settings > Equity's (DEF9)."""
        w = e.worlds
        return (
            w.runs if self.runs is None else self.runs,
            w.seed if self.seed is None else self.seed,
            w.block_months if self.block_months is None else self.block_months,
        )

    def with_settings(self, e: Equity) -> Self:
        runs, seed, block = self.worlds(e)
        return (
            super()
            .with_settings(e)
            .model_copy(update={"runs": runs, "seed": seed, "block_months": block})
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


class EquityWorldsResponse(Noted):
    mode: eq.WorldsMode
    method: eq.WorldsMethod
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
    verified: bool
    #: Where the dollar came from (DEF5, ADR 0129); null: no dollar.
    fx_source: Literal["boi", "yahoo", "official"] | None = None
    used: EquityUsed | None = None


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
    fx = boi_rate(body, service, macro, universe, warnings)
    plans: list[PlanTerms] = []
    stocks: dict[str, Bars] = {}

    def stock(symbol: str) -> str:
        b = load_stock(symbol, service, universe, fx)
        stocks[symbol.upper()] = Bars(b.time, b.close, b.rate, b.currency == "USD")
        return symbol.upper()

    if (e := body.espp) is not None:
        plans.append(PlanTerms(stock(e.symbol), espp_plan(e), e.sale, e.hold_years))
    if (u := body.rsu) is not None:
        plans.append(PlanTerms(stock(u.symbol), rsu_plan(u), u.sale, u.hold_years))
    return Terms(tuple(plans), salary_of(body), insurance=body.insurance), stocks, fx


def history_of(
    body: EquityPlanRequest, service: BarService, macro: Macro, universe: Universe,
    warnings: list[str],
) -> tuple[History, Terms, FxSeries | None]:  # fmt: skip
    """The real series, the plans' terms of ``body`` and the dollar."""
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
    return history, terms, fx


class EquityDepositOut(BaseModel):
    """Money the Equity tab's plans hand to the Market plan (ES5): a lot's net on its sale day,
    a lot still held sold on the last bar before the plan's end, or an ESPP refund."""

    date: dt.date
    amount: float
    kind: DepositKind


def equity_deposits(
    body: EquityPlanRequest, end: dt.date, service: BarService, macro: Macro, universe: Universe,
    warnings: list[str],
) -> list[EquityDepositOut]:  # fmt: skip
    """The plans' proceeds on history before ``end``, a deposit each (``proceeds``)."""
    terms, stocks, _ = plans_of(body, service, macro, universe, warnings)
    got = proceeds(stocks, terms, date_to_ts(end))
    return [
        EquityDepositOut(date=ts_to_date(t), amount=a, kind=k)
        for t, a, k in zip(got.time.tolist(), got.amount.tolist(), got.kind, strict=True)
        if a > 0
    ]


def run_worlds(
    body: EquityWorldsRequest, service: BarService, macro: MacroService, universe: Universe,
    tick: Tick, equity: Equity,
) -> EquityWorldsResponse:  # fmt: skip
    started = time.perf_counter()
    runs, seed, block = body.worlds(equity)
    body = body.with_settings(equity)
    warnings: list[str] = [
        Assumption("Dividends are not modelled: the prices are split-adjusted only")
    ]
    history, terms, fx = history_of(body, service, macro, universe, warnings)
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
                    f"No start in the shared history has {fmt(body.years, 'count')} years of bars "
                    "after it"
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
            realizations = simulated(history, terms, p, m, seed=seed, block=block, runs=runs)
            out = run(realizations, terms, runs, tick)
    except PlanError as exc:
        raise EquityPlanError(str(exc)) from exc
    tick(0.99)
    hold, diversify = _way(out, HOLD), _way(out, DIVERSIFY)

    def won(a: list[float], b: list[float]) -> float:
        return float((np.array(b) > np.array(a)).mean())

    return EquityWorldsResponse(
        mode=body.mode, method=body.method, years=list(range(1, body.years + 1)),
        count=len(out), hold=hold, diversify=diversify, won=won(hold.end, diversify.end),
        won_real=won(hold.end_real, diversify.end_real), model=model_out,
        history_from=_date(int(p.months[0])), history_to=_date(int(p.months[-1])),
        splice=splice, first_start=first_start, last_start=last_start,
        index_symbol=body.index_symbol.upper(), seconds=time.perf_counter() - started,
        warnings=warnings, verified=verified(), fx_source=None if fx is None else fx.source,
        used=EquityUsed(runs=runs, seed=seed, block_months=block),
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
    equity: Annotated[Equity, Depends(get_equity_settings)],
) -> EquityWorldsResponse:
    """Every realization at once."""
    return run_worlds(body, service, macro, universe, no_tick, equity)


@router.post("/planner/equity-worlds/job", response_model=JobOut)
def equity_worlds_job(
    body: EquityWorldsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
    equity: Annotated[Equity, Depends(get_equity_settings)],
) -> JobOut:
    """The worlds in the background (``/planner/jobs``)."""
    return job_out(
        jobs.start(
            "equity_worlds", lambda tick: run_worlds(body, service, macro, universe, tick, equity)
        )
    )


@router.get("/planner/equity-worlds/jobs/{job_id}", response_model=EquityWorldsResponse)
def equity_worlds_job_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> EquityWorldsResponse:
    """A background run's result, or its error as ``/planner/equity-worlds`` would give it."""
    return jobs.result(job_id, EquityWorldsResponse)
