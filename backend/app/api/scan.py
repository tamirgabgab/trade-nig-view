"""``/api/scan/orb`` - the opening-range scan of a watchlist or the universe (DT6, ADR 0127).

Each symbol's today's 5m bars (unadjusted, regular hours) come through ``BarService``: its cache,
and for a stale tail the provider behind its token bucket, backoff and circuit breaker; the scan
asks one symbol at a time. Only bars closed by ``now`` count. Stage 1 (closes) and stage 2 (highs
and lows) are ``app.analysis.orb_scan``'s. The daily bars give the liquidity filter (the mean
daily dollar volume of the sessions before today). Rows are most traded first (relative volume or
today's dollar volume, a setting); a symbol whose bars could not be read is a "no data" row, and
the answer says how many: a partial scan says how partial.

Wording kept from the pack: a row *matched a rule*, never "a buy"; every price shows its age; the
universe holds today's listed symbols only (survivorship bias), stated with every answer.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.analysis import orb_scan as orb
from app.analysis.pre_trade import session_window
from app.api.agents import clock
from app.api.deps import get_bar_service, get_universe
from app.data.bar_service import BarService
from app.data.trading_calendar import TIMEZONES, calendar_for, nyse_hours
from app.data.universe import Universe
from app.errors import ChartLabError
from app.models.bars import Interval
from app.models.settings import CheckSettings, ScanSettings
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["scan"])

SURVIVORSHIP = (
    "Today's listed symbols only: stocks delisted or bankrupt since are missing from the "
    "universe, so a setup looks better on it than it was."
)
#: 5m bars a day (a regular session); the request reads this many days more than the ranking.
BARS_A_DAY = 78

Symbols = Annotated[list[Annotated[str, Field(min_length=1, max_length=20)]], Field(max_length=200)]


class ScanRequest(BaseModel):
    symbols: Symbols = Field(
        default_factory=list, description="The open watchlist (ignored with scan.universe)"
    )
    scan: ScanSettings = Field(default_factory=ScanSettings)
    check: CheckSettings = Field(
        default_factory=CheckSettings, description="Its entry window: a state expires at its end"
    )


class ScanRow(BaseModel):
    symbol: str
    display: str
    side: orb.Side
    state: orb.State
    candidate: bool = Field(description="Stage 1: a close after the range at or beyond its closes")
    level: float | None = Field(description="The range's high (long) or low (short)")
    last: float | None = Field(description="The last closed 5m bar's close")
    last_time: int | None = Field(description="That bar's open (UTC s)")
    age_s: float | None = Field(description="Seconds since that bar closed")
    distance_pct: float | None = Field(description="The move from the last close to the level")
    trigger_time: int | None = Field(description="The trigger bar's open (UTC s)")
    trigger_price: float | None = Field(description="The trigger bar's close")
    volume_low: bool = Field(description="Closed beyond the range, but its volume fell short")
    relative_volume: float | None
    dollar_volume: float | None = Field(description="Today's, to the last closed bar")
    note: str | None = None


class LeftOut(BaseModel):
    symbol: str
    reason: str


class ScanResponse(BaseModel):
    as_of: float = Field(description="When the scan ran (UTC s)")
    session_open: int = Field(description="The session scanned (UTC s)")
    window_end: int = Field(description="Its entry window's end: no trigger counts after it")
    rows: list[ScanRow] = Field(description="Most traded first")
    left_out: list[LeftOut] = Field(description="Not a US stock or ETF, or under the liquidity")
    candidates: int = Field(description="Rows past stage 1 (closes)")
    no_data: int = Field(description="Rows whose bars could not be read: the scan is partial")
    survivorship: str = SURVIVORSHIP


def _session(now: float) -> tuple[int, int]:
    """The NYSE session the scan is about: today's (before its open too), else the last one."""
    _, opens, closes = nyse_hours()
    zone = ZoneInfo(TIMEZONES["nyse"])
    today = datetime.fromtimestamp(now, zone).date()
    i = int(np.searchsorted(opens, now, side="right"))  # the next session
    if i < len(opens) and datetime.fromtimestamp(float(opens[i]), zone).date() == today:
        return int(opens[i]), int(closes[i])
    return int(opens[i - 1]), int(closes[i - 1])


def _scannable(info: SymbolInfo) -> str | None:
    """Why ``info`` is not scanned (None: it is): US stocks and ETFs only."""
    if info.type not in ("stock", "etf") or calendar_for(info) != "nyse":
        return "not a US stock or ETF"
    if not info.has_volume:
        return "no traded volume"
    return None


def _avg_dollar_volume(
    service: BarService, info: SymbolInfo, opens: float, days: int
) -> float | None:
    daily = service.get_bars(info.symbol, Interval.D1, adjusted=False, limit=days + 3).frame
    before = daily.time < opens - opens % 86_400  # the sessions before today's date
    c, v = daily.close[before][-days:], daily.volume[before][-days:]
    return float((c * v).mean()) if len(c) == days else None


@router.post("/scan/orb", response_model=ScanResponse)
def scan_orb(
    body: ScanRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    now_at: Annotated[datetime, Depends(clock)],
) -> ScanResponse:
    """Each symbol's ORB state today (module docstring): matched a rule, not advice."""
    s = body.scan
    now = now_at.astimezone(UTC).timestamp()
    opens, closes = _session(now)
    window_end = session_window(opens, closes, body.check)[1]
    sides: tuple[orb.Side, ...] = ("long", "short") if s.side == "both" else (s.side,)
    names = [i.symbol for i in universe.symbols] if s.universe else body.symbols
    calendar_opens = nyse_hours()[1]
    rows: list[ScanRow] = []
    left: list[LeftOut] = []
    seen: set[str] = set()
    for name in names:
        try:
            info = service.resolve(name)
        except ChartLabError as e:
            left.append(LeftOut(symbol=name, reason=e.detail))
            continue
        if info.symbol in seen:
            continue
        seen.add(info.symbol)
        why = _scannable(info)
        if why is not None:
            left.append(LeftOut(symbol=info.symbol, reason=why))
            continue
        rows.extend(_rows(service, info, s, sides, opens, window_end, now, calendar_opens, left))

    def rank(r: ScanRow) -> float | None:
        return r.relative_volume if s.rank == "relative_volume" else r.dollar_volume

    rows.sort(key=lambda r: (rank(r) is None, -(rank(r) or 0.0), r.symbol, r.side))
    return ScanResponse(
        as_of=now,
        session_open=opens,
        window_end=int(window_end),
        rows=rows,
        left_out=left,
        candidates=sum(r.candidate for r in rows),
        no_data=sum(r.state == "no_data" for r in rows),
    )


def _rows(  # noqa: PLR0913 - one symbol's rows: the scan's every input
    service: BarService,
    info: SymbolInfo,
    s: ScanSettings,
    sides: tuple[orb.Side, ...],
    opens: int,
    window_end: float,
    now: float,
    calendar_opens: np.ndarray,
    left: list[LeftOut],
) -> list[ScanRow]:
    def empty(side: orb.Side, note: str) -> ScanRow:
        return ScanRow(symbol=info.symbol, display=info.display, side=side, state="no_data",
                       candidate=False, level=None, last=None, last_time=None, age_s=None,
                       distance_pct=None, trigger_time=None, trigger_price=None, volume_low=False,
                       relative_volume=None, dollar_volume=None, note=note)  # fmt: skip

    try:
        if s.min_dollar_volume is not None:
            avg = _avg_dollar_volume(service, info, opens, s.rank_days)
            if avg is not None and avg < s.min_dollar_volume:
                left.append(LeftOut(symbol=info.symbol, reason="under the liquidity minimum"))
                return []
        frame = service.get_bars(
            info.symbol, Interval.MIN5, adjusted=False, limit=BARS_A_DAY * (s.rank_days + 2)
        ).frame
    except ChartLabError as e:  # a partial scan: the row says why
        return [empty(side, e.detail) for side in sides]
    closed = frame.take(slice(0, int(np.searchsorted(frame.time + orb.STEP, now, side="right"))))
    closed = closed.take(slice(0, int(np.searchsorted(closed.time, opens + 86_400))))
    rv = orb.relative_volume(closed, calendar_opens, opens, s.rank_days)
    dv = orb.dollar_volume(closed, opens) if (closed.time >= opens).any() else None
    out: list[ScanRow] = []
    for side in sides:
        st = orb.orb_state(closed, opens=opens, window_end=window_end, now=now,
                           minutes=s.minutes, side=side, volume_x=s.volume_x)  # fmt: skip
        age = None if st.last_time is None else max(now - (st.last_time + orb.STEP), 0.0)
        note = (
            "No bar today: a halt, a thin stock or no data yet" if st.state == "no_data" else None
        )
        out.append(ScanRow(symbol=info.symbol, display=info.display, side=side, state=st.state,
                           candidate=st.candidate, level=st.level, last=st.last,
                           last_time=st.last_time, age_s=age, distance_pct=st.distance_pct,
                           trigger_time=st.trigger_time, trigger_price=st.trigger_price,
                           volume_low=st.volume_low, relative_volume=rv, dollar_volume=dv,
                           note=note))  # fmt: skip
    return out
