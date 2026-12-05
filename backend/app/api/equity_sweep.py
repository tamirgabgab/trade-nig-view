"""``/api/planner/equity-sweep`` - the Equity compare panel's Sweep tab (ES3c): one or two of
:math:`t_0`, the holding or the sale day, the marginal rate and the vesting stepped over a range,
every case computed by ``app.planner.equity_sweep`` on the symbol's daily bars (always 1D,
whatever the chart's interval), in the background (``/planner/jobs``) or at once."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.analysis.transforms import Transform
from app.api.deps import get_bar_service
from app.api.equity_compare import EquityTermsRequest
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.data.bar_service import BarService
from app.errors import ChartLabError
from app.indicators.catalog import CATALOG
from app.indicators.espp_price import add_months
from app.models.bars import FloatArray, IntArray, Interval
from app.models.layouts import EquitySweepSettings, SweepAxisSettings, SweepMetric, SweepParam
from app.planner.equity_compare import RULE_IDS
from app.planner.equity_rules import RULES
from app.planner.equity_sweep import Axis, Base, Sweep, SweepError, sweep

router = APIRouter(tags=["planner"])

#: The default date range: these months back from the last bar.
DEFAULT_MONTHS_BACK = 60
#: Each parameter's default range when the request leaves it open.
DEFAULT_RANGE: dict[SweepParam, tuple[float, float]] = {
    "holding": (1, 48),
    "marginal": (0.31, 0.50),
    "vesting": (0, 48),
}


class EquitySweepError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "equity_sweep_invalid"


class EquitySweepRequest(EquityTermsRequest):
    time: int | None = Field(
        default=None, ge=0, description="t0 when it is not swept (UTC epoch seconds)"
    )
    sweep: EquitySweepSettings = Field(default_factory=EquitySweepSettings)


class SweepStatsResponse(BaseModel):
    count: int = Field(description="The cases computed")
    skipped: int = Field(description="The cases that could not be (counted, not shown)")
    median: float | None
    mean: float | None
    p10: float | None
    p90: float | None
    worst: int | None = Field(description="The worst case's index")
    best: int | None
    above_zero: float | None = Field(description="The share of the cases above 0, a fraction")
    independent: int | None = Field(
        description="About this many purchase periods do not overlap (t0 swept, H fixed)"
    )


class EquitySweepResponse(BaseModel):
    symbol: str
    metric: SweepMetric
    x_param: SweepParam
    y_param: SweepParam | None
    x: list[float] = Field(description="The x axis's values (dates as the bars' times)")
    y: list[float] = Field(description="The y axis's values; empty with one parameter")
    t0: list[int] = Field(description="Per case (x-major): the purchase bar's time")
    sale: list[int] = Field(description="Per case: the sale bar's time")
    value: list[float | None] = Field(description="Per case: the metric; null: skipped")
    stats: SweepStatsResponse
    edges: list[float] = Field(description="The histogram's bin edges (winner: 0, 0.5, 1)")
    counts: list[int] = Field(description="Its counts (winner: the regular, the ESPP buyer)")
    verified: bool


def _axis(a: SweepAxisSettings, time: IntArray) -> Axis:
    if a.param in ("t0", "sale"):
        last = int(time[-1])
        back = int(add_months(time[-1:], -DEFAULT_MONTHS_BACK)[0])
        start = back if a.start is None else a.start
        return Axis(a.param, start, last if a.stop is None else a.stop, a.step, a.unit)
    lo, hi = DEFAULT_RANGE[a.param]
    start = lo if a.start is None else a.start
    return Axis(a.param, start, hi if a.stop is None else a.stop, a.step, a.unit)


def _values(y: FloatArray) -> list[float | None]:
    return [float(v) if np.isfinite(v) else None for v in y.tolist()]


def _response(body: EquitySweepRequest, symbol: str, r: Sweep) -> EquitySweepResponse:
    return EquitySweepResponse(
        symbol=symbol,
        metric=body.sweep.metric,
        x_param=body.sweep.x.param,
        y_param=None if body.sweep.y is None else body.sweep.y.param,
        x=r.x.tolist(),
        y=r.y.tolist(),
        t0=r.t0.tolist(),
        sale=r.sale.tolist(),
        value=_values(r.value),
        stats=SweepStatsResponse.model_validate(r.stats, from_attributes=True),
        edges=r.edges.tolist(),
        counts=r.counts.tolist(),
        verified=all(rule.verified for rule in RULES if rule.id in RULE_IDS),
    )


def run_sweep(body: EquitySweepRequest, service: BarService, tick: Tick) -> EquitySweepResponse:
    """Load the daily bars, run ``espp_price`` once, and every case on its arrays."""
    symbol = body.sweep.symbol or body.symbol
    frame = service.get_bars(
        symbol,
        Interval.D1,
        adjusted=body.adjusted,
        limit=1_000_000_000,
        transform=Transform.NONE,
        seconds=True,
    ).frame
    if len(frame) == 0:
        raise EquitySweepError(f"No daily bars for {symbol}")
    tick(0.3)
    out = CATALOG["espp_price"].run(frame, body.espp_params())
    tick(0.6)
    s = body.sweep
    try:
        result = sweep(
            frame.time, out["source"], out["price"], out["rsu"], _axis(s.x, frame.time),
            None if s.y is None else _axis(s.y, frame.time),
            Base(t0=body.time, holding_months=s.holding_months, sale=s.sale), body.terms(),
            s.metric,
        )  # fmt: skip
    except SweepError as exc:
        raise EquitySweepError(str(exc)) from exc
    tick(0.9)
    return _response(body, symbol, result)


@router.post(
    "/planner/equity-sweep",
    response_model=EquitySweepResponse,
    responses={422: {"description": "Too many cases, an empty axis, or no purchase day"}},
)
def equity_sweep(
    body: EquitySweepRequest, service: Annotated[BarService, Depends(get_bar_service)]
) -> EquitySweepResponse:
    """Every case at once."""
    return run_sweep(body, service, no_tick)


@router.post("/planner/equity-sweep/job", response_model=JobOut)
def equity_sweep_job(
    body: EquitySweepRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The sweep in the background (``/planner/jobs``)."""
    return job_out(jobs.start("equity_sweep", lambda tick: run_sweep(body, service, tick)))


@router.get("/planner/equity-sweep/jobs/{job_id}", response_model=EquitySweepResponse)
def equity_sweep_job_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> EquitySweepResponse:
    """A background run's result, or its error as ``/planner/equity-sweep`` would give it."""
    return jobs.result(job_id, EquitySweepResponse)
