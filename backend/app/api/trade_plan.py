"""``GET /api/trade-plan`` - the chances of an entry, a target and a stop over the next h bars
(``app.analysis.trade_plan``): the Trade plan drawing's numbers. A research tool, not advice."""

from __future__ import annotations

import math
from http import HTTPStatus
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis import session_clock as sc
from app.analysis import trade_plan as tp
from app.api.deps import LARGEST, get_bar_service
from app.api.realized import UnitVolatility, realized_variance, shortfall, unit_volatility
from app.data.bar_service import BarService
from app.display import fmt
from app.errors import ChartLabError
from app.models.bars import Interval, ts_to_iso_dates
from app.models.settings import HHMM

router = APIRouter(tags=["trade-plan"])

MAX_HORIZON = 250


class InvalidPlanError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_plan"


class NotEnoughHistoryError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "not_enough_history"


def _num(x: float) -> float | None:
    return x if math.isfinite(x) else None


class PlanSummary(BaseModel):
    paths: int = Field(description="Historical paths simulated")
    p_fill: float = Field(description="P(the entry is reached within h bars); 1 at the close")
    p_target: float = Field(description="P(target first | filled)")
    p_stop: float = Field(description="P(stop first | filled)")
    p_neither: float = Field(description="P(neither by the h-th bar | filled)")
    p_target_bounds: list[float] = Field(
        description="P(target) with every two-level bar given to the stop / to the target"
    )
    bars: float = Field(description="Mean bars from the origin to the exit")
    ev_r: float = Field(description="Expected result in R (planned risk) given the fill")
    ev_return: float = Field(description="Expected result as a fraction of the entry price")
    loss_r: float | None = Field(description="Mean R when stopped (gaps make it below -1)")
    kelly: float | None = Field(description="E[R] / E[R^2]: Kelly's fraction of capital at risk")
    p_flat: float = Field(
        default=0.0, description="P(still open at flat-by | filled); 0 without the session clock"
    )
    flat_fan: list[float] | None = Field(
        default=None,
        description="The price at flat-by of the paths still open then: 5 %, 50 %, 95 %",
    )


class SessionClock(BaseModel):
    """The session clock (DT2): paths from the same time of day, each to its flat-by."""

    k: int = Field(description="Paths start within k bars of the entry's place in its session")
    flat_time: int = Field(description="The entry session's flat-by (UTC epoch seconds)")
    bars_left: int = Field(description="Bars after the entry that end by flat-by")
    recent_from: int = Field(description="The recent window's first time (UTC epoch seconds)")
    recent_paths: int
    recent: PlanSummary | None = Field(description="The recent window's paths (null: why)")
    recent_why: str | None = Field(
        description="No recent numbers: too few paths, or none reached the entry (DT17, A6)"
    )


class Calibration(BaseModel):
    n: int = Field(description="Scored forecasts (36 plans x the last origins)")
    forecast: list[float | None] = Field(description="Per 10% bin: the mean forecast P(target)")
    observed: list[float | None] = Field(description="Per bin: the share that hit the target")
    count: list[int]
    brier: float
    brier_base: float = Field(description="Brier score of the base rate (no model)")


class TradePlanResponse(BaseModel):
    symbol: str
    interval: Interval
    side: Literal["long", "short"]
    h: int
    origin_time: str | int = Field(description="The bar the plan is made at, as in /api/bars")
    origin_close: float
    sigma: float = Field(description="Today's per-bar volatility (Yang-Zhang, a month)")
    summary: PlanSummary | None = Field(description="Null if no path reached the entry")
    multiples: list[float] = Field(description="Heat map distances in sigma x sqrt(h)")
    heat: list[list[float | None]] = Field(
        description="EV in R: rows = stop distance, columns = target distance (multiples)"
    )
    reference: float | None = Field(
        description="Brownian P(target first), drift from the history, no horizon"
    )
    calibration: Calibration | None
    actual: Literal["target", "stop", "both", "neither", "open", "not_filled"] | None = Field(
        description="What the bars after the origin did (null if there are none; 'both': the "
        "deciding bar touched both levels, actual_r is then the bridge's mean)"
    )
    actual_r: float | None
    clock: SessionClock | None = Field(
        default=None, description="The session clock's window and flat-by (null when off)"
    )


def _summary(s: tp.Summary | None, base: float, sign: int) -> PlanSummary | None:
    if s is None:
        return None
    return PlanSummary(
        paths=s.paths,
        p_fill=s.p_fill,
        p_target=s.p_target,
        p_stop=s.p_stop,
        p_neither=s.p_neither,
        p_target_bounds=list(s.p_target_bounds),
        bars=s.bars,
        ev_r=s.ev_r,
        ev_return=s.ev_return,
        loss_r=_num(s.loss_r),
        kelly=_num(s.kelly),
        p_flat=s.p_flat,
        # Prices ascending: a short's oriented quantiles fall as the price rises.
        flat_fan=None
        if s.flat_fan is None
        else sorted(base * math.exp(sign * x) for x in s.flat_fan),
    )


def _recent_why(missing: bool, paths: int) -> str | None:
    """Why the recent window shows no numbers (None: it shows them)."""
    if not missing:
        return None
    if paths < tp.MIN_RECENT:
        return f"too few paths ({fmt(paths, 'count')} of {fmt(tp.MIN_RECENT, 'count')})"
    return "no path reached the entry"


@router.get("/trade-plan", response_model=TradePlanResponse)
def get_trade_plan(
    service: Annotated[BarService, Depends(get_bar_service)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
    time: Annotated[int, Query(description="The entry anchor (UTC epoch seconds)")],
    entry: Annotated[float, Query(gt=0, le=LARGEST)],
    target: Annotated[float, Query(gt=0, le=LARGEST)],
    stop: Annotated[float, Query(gt=0, le=LARGEST)],
    h: Annotated[int, Query(ge=1, le=MAX_HORIZON, description="Bars to hold at most")],
    interval: Interval = Interval.D1,
    adjusted: bool = True,
    cursor: Annotated[
        int | None, Query(description="Replay cursor (a bar's open, UTC seconds): no later bar")
    ] = None,
    volatility: Annotated[
        UnitVolatility, Query(description="What a bar's volatility is measured by")
    ] = "yang_zhang",
    same_time: Annotated[
        bool, Query(description="The session clock: paths from the same time of day (intraday)")
    ] = False,
    k: Annotated[int, Query(ge=0, le=20, description="The session clock's +- bars")] = 2,
    flat_by: Annotated[
        str | None,
        Query(pattern=HHMM, description="Flat-by on the exchange's clock (null: the close)"),
    ] = None,
    recent_days: Annotated[
        int, Query(ge=5, le=3650, description="The session clock's recent window (days)")
    ] = 60,
) -> TradePlanResponse:
    """The plan made at the bar of ``time`` from the history up to it; long when the target is
    above the entry, short when below; the stop must be on the other side.

    ``volatility``: Yang-Zhang over a month, or (daily bars of a symbol with 5m bars) the realized
    volatility of the last month or the HAR-RV forecast of the next day."""
    if not (min(target, stop) < entry < max(target, stop)):
        raise InvalidPlanError("the entry must lie between the target and the stop")
    if same_time and not interval.is_intraday:
        raise InvalidPlanError("the same time of day needs intraday bars")
    result = service.get_bars(symbol, interval, adjusted=adjusted, limit=1_000_000_000)
    frame = result.frame
    if cursor is not None:
        if time > cursor:
            raise InvalidPlanError("the entry is after the replay cursor: step the replay to it")
        frame = frame.take(frame.time <= cursor)
    origin = int((frame.time <= time).sum()) - 1
    if origin < 0:
        raise NotEnoughHistoryError(f"{symbol}: no bar at or before the entry")
    sigma, short = None, f"too few past paths of {h} bars before the entry for a plan"
    if volatility != "yang_zhang":
        # The 5m bars up to the plan's bar only: what was known when the plan was made.
        known = frame.take(slice(0, origin + 1))
        rv = realized_variance(service, result.symbol, known, interval, adjusted)
        sigma = np.full(len(frame), np.nan)
        sigma[: origin + 1] = unit_volatility(rv, known, volatility)
        short = shortfall(rv, known)
    clock = None
    if same_time:
        if not sc.supported(result.symbol):
            raise InvalidPlanError(
                "the same time of day reads the NYSE's sessions or a coin's UTC days, not "
                f"{symbol}'s: turn Same time of day off"
            )
        opens, closes, flats = sc.hours(result.symbol, flat_by)
        recent_from = int(frame.time[origin]) - recent_days * 86_400
        clock = tp.Clock(k, opens, closes, flats, recent_from)
        short = f"fewer than {tp.MIN_PATHS} past paths at this time of day: widen ± k"
    try:
        p = tp.plan(frame, origin, entry, target, stop, h, sigma, clock)
    except tp.EntryAfterFlatError as error:
        raise InvalidPlanError(
            f"{error}: draw the entry earlier, or turn Same time of day off"
        ) from error
    if p is None:
        raise NotEnoughHistoryError(f"{symbol}: {short}")
    s, cal = p.summary, p.calibration
    times = frame.time[origin : origin + 1]
    base = float(frame.close[origin])
    sign = 1 if p.side == "long" else -1
    return TradePlanResponse(
        symbol=result.symbol.symbol,
        interval=interval,
        side=p.side,
        h=p.h,
        origin_time=int(times[0]) if interval.is_intraday else ts_to_iso_dates(times)[0],
        origin_close=float(frame.close[origin]),
        sigma=p.sigma,
        summary=_summary(s, base, sign),
        multiples=list(p.multiples),
        heat=[list(row) for row in p.heat],
        reference=_num(p.reference),
        calibration=None
        if cal is None
        else Calibration(
            n=cal.n,
            forecast=[_num(v) for v in cal.forecast],
            observed=[_num(v) for v in cal.observed],
            count=list(cal.count),
            brier=cal.brier,
            brier_base=cal.brier_base,
        ),
        actual=p.actual,
        actual_r=p.actual_r,
        clock=None
        if p.clock is None or clock is None
        else SessionClock(
            k=k,
            flat_time=p.clock.flat_time,
            bars_left=p.clock.bars_left,
            recent_from=clock.recent_from,
            recent_paths=p.clock.recent_paths,
            recent=_summary(p.clock.recent, base, sign),
            recent_why=_recent_why(p.clock.recent is None, p.clock.recent_paths),
        ),
    )
