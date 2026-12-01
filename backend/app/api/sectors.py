"""``/api/sectors``: sector research (E2, ADR 0067).

``/sectors/returns`` is the heatmap: each sector's ETF and members with their returns over the
periods, each against its reference (a member against its sector's ETF, an ETF against the
market, SPY), and the trend of that relative strength. ``/sectors/strength`` is one symbol's
relative strength against a benchmark, bar by bar.

The groups come from the universe (``SymbolInfo.sector``; the Tel Aviv shares are their own group
against the TA-35 index), so the frontend holds no list. Daily bars are read from the cache and
never downloaded here (E1): a symbol without bars is listed as missing and asked of the backfill
queue. The math is ``app.analysis.sectors``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from http import HTTPStatus
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis.sectors import (
    PERIODS,
    TREND_WINDOW,
    Direction,
    Period,
    common_days,
    direction,
    period_return,
    relative_strength,
    trend,
)
from app.api.deps import get_backfill, get_bar_service, get_universe
from app.api.watchlists import sectors_watchlist
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError
from app.models.bars import (
    SECONDS_PER_DAY,
    BarFrame,
    FloatArray,
    IntArray,
    ts_to_date,
    ts_to_iso_dates,
)
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["sectors"])

MARKET = "SPY"
"""The market every sector is set against."""
RATES = {"ILS": "ILS=X"}
"""The symbol quoting a currency per US dollar: a price in it divided by the rate is in dollars."""
HISTORY = timedelta(days=3 * 366 + 45)
"""Read for the heatmap: the longest period (3Y) and a margin for its anchor's base bar."""

Basis = Literal["total", "price"]


class InvalidPairError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_pair"


class ReturnRow(BaseModel):
    symbol: str
    display: str
    name: str
    last: date | None = Field(description="Its last daily bar: the returns are as of it")
    returns: dict[Period, float | None] = Field(
        description="As a fraction; null where its history does not reach the period's start"
    )
    relative: dict[Period, float | None] | None = Field(
        description="Its return less its reference's over the same period; null without one"
    )
    trend: float | None = Field(
        description="The fitted change of its relative strength against its reference over "
        "the window, as a fraction"
    )
    direction: Direction | None


class SectorGroup(BaseModel):
    name: str
    benchmark: ReturnRow | None = Field(
        description="The sector's ETF (against the market), or the group's index"
    )
    members: list[ReturnRow] = Field(description="Its stocks, each against the benchmark")
    price_only: bool = Field(
        description="The benchmark is an index without dividends: members are set against it "
        "by price return on both sides, whatever the basis asked"
    )


class SectorReturns(BaseModel):
    basis: Basis
    periods: list[Period]
    window: int = Field(description="Bars of the relative strength's trend")
    market: ReturnRow | None
    groups: list[SectorGroup]
    missing: list[str] = Field(
        description="Symbols with no daily bars cached yet (they are downloading)"
    )


class StrengthResponse(BaseModel):
    symbol: str
    benchmark: str
    basis: Basis = Field(description="'price' whatever was asked when either is an index")
    window: int
    in_dollars: bool = Field(
        description="The two trade in different currencies: both were converted to US dollars, "
        "so the result carries the exchange rate's move"
    )
    time: list[str] = Field(description="The days both have, 'YYYY-MM-DD'")
    rs: list[float | None] = Field(description="100 at the first day")
    trend: list[float | None] = Field(description="Null during the window's warm-up")
    direction: Direction | None = Field(description="Of the last bar's trend")


@dataclass(frozen=True, slots=True)
class Group:
    name: str
    benchmark: SymbolInfo | None
    members: tuple[SymbolInfo, ...]


def groups(universe: Universe) -> list[Group]:
    """The sectors (each ETF with its US stocks) and the Tel Aviv group (its index with its
    shares), as the Sectors watchlist lists them: from ``SymbolInfo`` alone."""
    out: list[Group] = []
    for section in sectors_watchlist(universe):
        infos = [i for s in section.symbols if (i := universe.resolve(s)) is not None]
        benchmark = next((i for i in infos if i.type in ("etf", "index")), None)
        members = tuple(i for i in infos if i is not benchmark)
        out.append(Group(section.title, benchmark, members))
    return out


class Daily:
    """Daily bars of the request's symbols, each read once and never downloaded: through the
    backfill queue's cached reader (a missing symbol is asked of it), or the fixtures offline."""

    def __init__(self, service: BarService, queue: BackfillQueue, since: date | None) -> None:
        # ``since`` cuts the cached read only: a fixture is small and ends on its own last day.
        self._service, self._queue, self._since = service, queue, since
        self._frames: dict[str, BarFrame | None] = {}
        self.missing: list[str] = []

    def get(self, info: SymbolInfo) -> BarFrame | None:
        if info.symbol not in self._frames:
            frame = self._read(info)
            self._frames[info.symbol] = frame
            if frame is None:
                self.missing.append(info.symbol)
        return self._frames[info.symbol]

    def _read(self, info: SymbolInfo) -> BarFrame | None:
        try:
            if self._queue.live:
                cached = self._queue.daily(info, self._since)
                frame = None if cached is None else cached.frame
            else:
                frame = self._service.daily(info).frame
        except DataUnavailableError:
            return None
        return frame if frame is not None and len(frame) > 0 else None


def _days(frame: BarFrame) -> IntArray:
    return frame.time // SECONDS_PER_DAY


def _prices(frame: BarFrame, basis: Basis) -> FloatArray:
    return frame.adj_close if basis == "total" else frame.close


def _number(x: float) -> float | None:
    return None if np.isnan(x) else float(x)


def _row(
    info: SymbolInfo,
    frame: BarFrame | None,
    basis: Basis,
    reference: BarFrame | None,
    against: Basis,
    window: int,
) -> ReturnRow:
    """``info``'s returns on ``basis``; against ``reference`` (when both have bars) on the basis
    ``against``: the excess return of each period and the relative strength's trend."""
    returns: dict[Period, float | None] = dict.fromkeys(PERIODS)
    relative: dict[Period, float | None] | None = None
    fitted = float("nan")
    if frame is not None:
        days = _days(frame)
        returns = {p: _number(period_return(days, _prices(frame, basis), p)) for p in PERIODS}
        if reference is not None:
            mine, theirs = _prices(frame, against), _prices(reference, against)
            ref_days = _days(reference)
            relative = {
                p: _number(period_return(days, mine, p) - period_return(ref_days, theirs, p))
                for p in PERIODS
            }
            ia, ib = common_days(days, ref_days)
            if len(ia) >= window:
                fitted = float(trend(relative_strength(mine[ia], theirs[ib]), window)[-1])
    return ReturnRow(
        symbol=info.symbol,
        display=info.display,
        name=info.name,
        last=None if frame is None else ts_to_date(int(frame.time[-1])),
        returns=returns,
        relative=relative,
        trend=_number(fitted),
        direction=direction(fitted),
    )


def _same_currency(a: SymbolInfo | None, b: SymbolInfo | None) -> bool:
    return a is not None and b is not None and a.currency == b.currency


@router.get("/sectors/returns", response_model=SectorReturns)
def get_returns(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    basis: Basis = "total",
    window: Annotated[int, Query(ge=5, le=252)] = TREND_WINDOW,
) -> SectorReturns:
    """Returns by sector and period (1W to 3Y, by calendar date from each symbol's last bar),
    total (dividends reinvested) or price; each sector's members against its ETF, each ETF
    against the market."""
    daily = Daily(service, queue, service.today() - HISTORY)
    market_info = universe.resolve(MARKET)
    market = None if market_info is None else daily.get(market_info)
    out: list[SectorGroup] = []
    for group in groups(universe):
        bench = group.benchmark
        bench_frame = None if bench is None else daily.get(bench)
        # An index pays no dividends: against it both sides are price returns.
        price_only = bench is not None and bench.type == "index"
        against: Basis = "price" if price_only else basis
        # A benchmark is set against the market in the market's currency only (an ETF in
        # dollars against SPY; the Tel Aviv index is not).
        reference = market if _same_currency(bench, market_info) else None
        out.append(
            SectorGroup(
                name=group.name,
                benchmark=None
                if bench is None
                else _row(bench, bench_frame, basis, reference, basis, window),
                members=[
                    _row(m, daily.get(m), basis, bench_frame, against, window)
                    for m in group.members
                ],
                price_only=price_only,
            )
        )
    return SectorReturns(
        basis=basis,
        periods=list(PERIODS),
        window=window,
        market=None
        if market_info is None
        else _row(market_info, market, basis, None, basis, window),
        groups=out,
        missing=daily.missing,
    )


def default_benchmark(universe: Universe, info: SymbolInfo) -> SymbolInfo:
    """A member's reference is its group's benchmark; everything else is set against the market."""
    for group in groups(universe):
        if group.benchmark is not None and any(m.symbol == info.symbol for m in group.members):
            return group.benchmark
    market = universe.resolve(MARKET)
    if market is None:
        raise InvalidPairError(f"{MARKET} is not in the universe: name a benchmark")
    return market


def _dollars(
    info: SymbolInfo, frame: BarFrame, basis: Basis, daily: Daily, universe: Universe
) -> tuple[IntArray, FloatArray]:
    """(days, prices) of ``info`` in US dollars: as they are for a dollar symbol; divided by the
    currency's rate of the same day otherwise, on the days both have."""
    days, prices = _days(frame), _prices(frame, basis)
    if info.currency == "USD":
        return days, prices
    rate_info = universe.resolve(RATES.get(info.currency, ""))
    rate = None if rate_info is None else daily.get(rate_info)
    if rate is None:
        raise InvalidPairError(
            f"{info.symbol} trades in {info.currency}: no exchange rate to the dollar is here"
        )
    ia, ib = common_days(days, _days(rate))
    return days[ia], prices[ia] / rate.close[ib]


@router.get("/sectors/strength", response_model=StrengthResponse)
def get_strength(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
    benchmark: Annotated[str | None, Query(min_length=1, max_length=20)] = None,
    basis: Basis = "total",
    window: Annotated[int, Query(ge=5, le=252)] = TREND_WINDOW,
    since: Annotated[
        date | None, Query(description="Rebase to 100 at the first day from it")
    ] = None,
) -> StrengthResponse:
    """The relative strength of ``symbol`` against ``benchmark`` (its sector's ETF or the market
    by default) on the days both have, and its trend. Two currencies are both taken to dollars."""
    info = service.resolve(symbol)
    bench = default_benchmark(universe, info) if benchmark is None else service.resolve(benchmark)
    if bench.symbol == info.symbol:
        raise InvalidPairError(f"{info.symbol} against itself is 100 on every day")
    if "index" in (info.type, bench.type):
        basis = "price"  # an index pays no dividends: price returns on both sides
    daily = Daily(service, queue, None)
    frame, bench_frame = daily.get(info), daily.get(bench)
    if frame is None or bench_frame is None:
        raise DataUnavailableError(
            f"The daily bars of {', '.join(daily.missing)} are not here yet: they are "
            "downloading, try again in a moment"
        )
    in_dollars = info.currency != bench.currency
    if in_dollars:
        days, prices = _dollars(info, frame, basis, daily, universe)
        ref_days, ref = _dollars(bench, bench_frame, basis, daily, universe)
    else:
        days, prices = _days(frame), _prices(frame, basis)
        ref_days, ref = _days(bench_frame), _prices(bench_frame, basis)
    ia, ib = common_days(days, ref_days)
    rs = relative_strength(prices[ia], ref[ib])
    fitted = trend(rs, window)  # over the whole history: no warm-up at the first day shown
    shared = days[ia]
    first = 0 if since is None else int(np.searchsorted(shared, (since - date(1970, 1, 1)).days))
    rs, fitted, shared = rs[first:], fitted[first:], shared[first:]
    if len(rs) > 0:
        rs = 100.0 * rs / rs[0]
    return StrengthResponse(
        symbol=info.symbol,
        benchmark=bench.symbol,
        basis=basis,
        window=window,
        in_dollars=in_dollars,
        time=ts_to_iso_dates(shared * SECONDS_PER_DAY),
        rs=[_number(x) for x in rs],
        trend=[_number(x) for x in fitted],
        direction=direction(float(fitted[-1])) if len(fitted) else None,
    )
