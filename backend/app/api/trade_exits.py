"""``GET /api/trade-plan/exits`` - a stop from a rule and a target as R for the Trade plan drawing,
on the symbol's tick, with every refusal and its fix (DT3, ``app.analysis.exit_rules``). Only bars
up to the drawing's entry are read. A plan, not a guarantee: a gap fills past the stop."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis import exit_rules as er
from app.analysis import session_clock as sc
from app.api.deps import LARGEST, get_bar_service, get_spread_profiles
from app.api.trade_plan import InvalidPlanError, NotEnoughHistoryError
from app.backtest.measured import TableSpread
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.models.bars import BarFrame, Interval
from app.models.settings import HHMM
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["trade-plan"])


class ExitRefusal(BaseModel):
    code: str = Field(description="What is wrong (wrong_side_stop, inside_spread, ...)")
    reason: str
    fix: str


class SpreadCheck(BaseModel):
    status: Literal["checked", "not_checked"]
    spread: float | None = Field(description="The spread at the entry's time, a fraction")
    floor_stop: float | None = Field(description="The nearest stop the floor lets pass")
    note: str | None = Field(description="Why it is not checked")


class ExitsResponse(BaseModel):
    stop: float = Field(description="The stop, on the tick away from the entry")
    target: float = Field(description="The target, on the nearest tick")
    refusals: list[ExitRefusal] = Field(description="Empty when the plan can be applied")
    spread: SpreadCheck
    range_high: float | None = Field(description="The opening range read (range rules)")
    range_low: float | None
    atr: float | None = Field(description="ATR(14) at the entry (the ATR rule)")
    flat_by_note: str | None = Field(
        description="Why flat-by is not checked (null: checked, or daily bars) (DT17)"
    )


def _spread(
    profiles: SpreadProfiles, info: SymbolInfo, past: BarFrame, interval: Interval
) -> tuple[float | None, str | None]:
    """The full quoted spread at the entry bar's close (A2b), or why there is none."""
    if not interval.is_intraday:
        return None, "daily bars: no spread measured (their fills are the auctions)"
    halves = TableSpread(profiles, "quoted").halves(info, past.time)
    if halves is None:
        return None, "the symbol has no spread table (not sampled yet, or no quotes for it)"
    return 2 * float(halves[1][-1]), None


@router.get("/trade-plan/exits", response_model=ExitsResponse)
def get_trade_plan_exits(
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
    time: Annotated[int, Query(description="The entry anchor (UTC epoch seconds)")],
    entry: Annotated[float, Query(gt=0, le=LARGEST)],
    target: Annotated[float, Query(gt=0, le=LARGEST, description="The drawing's target")],
    stop: Annotated[float, Query(gt=0, le=LARGEST, description="The drawing's stop")],
    rule: Annotated[er.StopRule, Query(description="How the stop is set")] = "manual",
    interval: Interval = Interval.D1,
    adjusted: bool = True,
    cursor: Annotated[int | None, Query(description="Replay cursor (UTC s)")] = None,
    minutes: Annotated[int, Query(ge=1, le=390, description="The opening range")] = 15,
    percent: Annotated[float, Query(gt=0, le=50)] = 1.0,
    k: Annotated[float, Query(gt=0, le=20, description="x ATR(14)")] = 2.0,
    price: Annotated[float | None, Query(gt=0, le=LARGEST, description="The stop's price")] = None,
    target_r: Annotated[float | None, Query(gt=0, le=20, description="The target as R")] = None,
    target_price: Annotated[float | None, Query(gt=0, le=LARGEST)] = None,
    flat_by: Annotated[str | None, Query(pattern=HHMM, description="Null: the close")] = None,
    spread_multiple: Annotated[float, Query(ge=0.5, le=20)] = 3.0,
) -> ExitsResponse:
    """The rule's stop and target for the drawing (long when its target is above the entry),
    rounded to the tick, and the reasons it cannot be applied, if any."""
    if entry == target:
        raise InvalidPlanError("the target must differ from the entry")
    if rule == "price" and price is None:
        raise InvalidPlanError("the price rule needs its price")
    result = service.get_bars(symbol, interval, adjusted=adjusted, limit=1_000_000_000)
    frame = result.frame
    if cursor is not None:
        frame = frame.take(frame.time <= cursor)
    origin = int((frame.time <= time).sum()) - 1
    if origin < 0:
        raise NotEnoughHistoryError(f"{symbol}: no bar at or before the entry")
    past = frame.take(slice(0, origin + 1))
    info = result.symbol
    close = flat = flat_note = None
    if past.session is not None and sc.supported(info):
        opens, closes, flats = sc.hours(info, flat_by)
        day = int(sc.session_index(past.time[-1:], opens)[0])
        close, flat = int(closes[day]), int(flats[day])
    elif past.session is not None:
        flat_note = (
            "Flat-by not checked: the clock reads the NYSE's sessions or a coin's UTC days, "
            f"not {symbol}'s"
        )
    spread, note = _spread(profiles, info, past, interval)
    ctx = er.Context(past, info.decimals, spread, note, spread_multiple, close, flat)
    out = er.exits(
        er.Rule(rule, minutes, percent, k, price, target_r, target_price),
        ctx,
        entry,
        target,
        stop,
        "long" if target > entry else "short",
    )
    return ExitsResponse(
        stop=out.stop,
        target=out.target,
        refusals=[ExitRefusal(code=r.code, reason=r.reason, fix=r.fix) for r in out.refusals],
        spread=SpreadCheck(
            status=out.spread.status,
            spread=out.spread.spread,
            floor_stop=out.spread.floor_stop,
            note=out.spread.note,
        ),
        range_high=out.range_high,
        range_low=out.range_low,
        atr=out.atr,
        flat_by_note=flat_note,
    )
