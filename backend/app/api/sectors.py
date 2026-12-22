"""``/api/sectors``: sector research (E2 and E3, ADR 0067 and 0068).

``/sectors/returns`` is the heatmap: each sector's ETF and members with their returns over the
periods, each against its reference (a member against its sector's ETF, an ETF against the
market, SPY), and the trend of that relative strength. ``/sectors/strength`` is one symbol's
relative strength against a benchmark, bar by bar. ``/sectors/correlation`` is the matrix of
daily log returns of a set (the sector ETFs, or one sector's members) and one pair's rolling
value; ``/sectors/rotation`` each one's relative strength and momentum against the benchmark
with its recent trail, a watchlist's symbols against the market too (LK5, ADR 0214);
``/sectors/breadth`` the share of a group's members above their 50- and 200-day averages and
their advance/decline line; ``/sectors/residuals`` (QB1, ADR 0142) each US stock's betas
to SPY and its sector's ETF, its residual and the residual's s-score.

The groups come from the universe (``SymbolInfo.sector``; the Tel Aviv shares are their own group
against the TA-35 index), so the frontend holds no list. Daily bars are read from the cache and
never downloaded here (E1): a symbol without bars is listed as missing and asked of the backfill
queue. The math is ``app.analysis.sectors``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from http import HTTPStatus
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis import beta
from app.analysis.sectors import (
    MOMENTUM_LENGTH,
    PERIODS,
    STRENGTH_LENGTH,
    TREND_WINDOW,
    Direction,
    Period,
    Quadrant,
    advance_decline,
    breadth_above,
    common_all,
    common_days,
    correlation,
    direction,
    log_returns,
    months_back,
    period_return,
    quadrant,
    rebased,
    relative_strength,
    rolling_correlation,
    rotation,
    trail,
    trend,
)
from app.api.deps import get_backfill, get_bar_service, get_universe, get_watchlists
from app.api.watchlists import list_watchlists, sectors_watchlist
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError
from app.indicators.registry import InvalidParamsError
from app.indicators.residual_mr import benchmark_of
from app.models.bars import (
    SECONDS_PER_DAY,
    BarFrame,
    FloatArray,
    IntArray,
    ts_to_date,
    ts_to_iso_dates,
)
from app.models.layouts import DocumentName
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

router = APIRouter(tags=["sectors"])

MARKET = "SPY"
"""The market every sector is set against."""
RATES = {"ILS": "ILS=X"}
"""The symbol quoting a currency per US dollar: a price in it divided by the rate is in dollars."""
TAIL = 1200
"""Bars read of each symbol for the heatmap, from its own last one: the longest period (3Y) is
about 760 sessions, and about 1,100 days of a market that never closes."""
STALE_DAYS = 10
"""A symbol whose last day shared with the benchmark is further behind the benchmark's than this
(calendar days, more than any holiday week) stopped trading or updating: it has no place today."""

Basis = Literal["total", "price"]


class InvalidPairError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_pair"


class UnknownGroupError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "unknown_group"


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
    failed: list[str] = Field(
        description="Symbols with no daily bars and none coming (the download failed)"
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


NO_SECTOR = "No sector"


def placed(universe: Universe) -> tuple[list[str], dict[str, tuple[str, bool]]]:
    """The sectors' names in the universe's order, and for each of their symbols (its sector,
    whether it is the sector's ETF or index). A Tel Aviv share belongs to Tel Aviv, not to its
    GICS sector; a symbol that is not here has no sector (``NO_SECTOR``)."""
    names: list[str] = []
    place: dict[str, tuple[str, bool]] = {}
    for g in groups(universe):
        names.append(g.name)
        place |= {m.symbol: (g.name, False) for m in g.members}
        if g.benchmark is not None:
            place[g.benchmark.symbol] = (g.name, True)
    return names, place


class Daily:
    """Daily bars of the request's symbols, each read once and never downloaded: through the
    backfill queue's cached reader (a symbol without bars is asked of it), or the fixtures
    offline. ``tail`` reads each symbol's newest bars only, counted from its own last one."""

    def __init__(self, service: BarService, queue: BackfillQueue, tail: int | None) -> None:
        self._service, self._queue, self._tail = service, queue, tail
        self._frames: dict[str, BarFrame | None] = {}
        self.missing: list[str] = []  # no bars yet: the queue is downloading them
        self.failed: list[str] = []  # no bars and none coming: the download failed, no fixture

    def get(self, info: SymbolInfo) -> BarFrame | None:
        if info.symbol not in self._frames:
            self._frames[info.symbol] = self._read(info)
        return self._frames[info.symbol]

    def _read(self, info: SymbolInfo) -> BarFrame | None:
        try:
            if self._queue.live:
                cached = self._service.read_daily(info, lambda i: self._queue.daily(i, self._tail))
                if cached is None:
                    self.missing.append(info.symbol)
                    return None
                frame = cached.frame
            else:
                frame = self._service.daily(info).frame
            if self._tail is not None:
                frame = frame.take(slice(-self._tail, None))
        except ChartLabError:  # also a pair's leg gone from the universe
            frame = BarFrame.empty()
        if len(frame) == 0:
            self.failed.append(info.symbol)
            return None
        return frame

    def waiting(self) -> DataUnavailableError:
        """The error of a request that cannot be answered without the symbols not here."""
        if self.missing:
            return DataUnavailableError(
                f"The daily bars of {', '.join(self.missing)} are not here yet: they are "
                "downloading, try again in a moment"
            )
        return DataUnavailableError(f"No daily bars of {', '.join(self.failed)} could be loaded")


def _days(frame: BarFrame) -> IntArray:
    return frame.time // SECONDS_PER_DAY


def _prices(frame: BarFrame, basis: Basis) -> FloatArray:
    return frame.adj_close if basis == "total" else frame.close


def _number(x: float) -> float | None:
    return None if np.isnan(x) else float(x)


def return_row(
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
            # On the days both have, so the two returns of a period span the same dates even
            # when one side's last bar is newer (refreshed first, or the other is halted).
            ia, ib = common_days(days, _days(reference))
            shared, mine = days[ia], _prices(frame, against)[ia]
            theirs = _prices(reference, against)[ib]
            relative = {
                p: _number(period_return(shared, mine, p) - period_return(shared, theirs, p))
                for p in PERIODS
            }
            if len(ia) >= window:
                fitted = float(trend(relative_strength(mine, theirs), window)[-1])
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
    daily = Daily(service, queue, TAIL)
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
                else return_row(bench, bench_frame, basis, reference, basis, window),
                members=[
                    return_row(m, daily.get(m), basis, bench_frame, against, window)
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
        else return_row(market_info, market, basis, None, basis, window),
        groups=out,
        missing=daily.missing,
        failed=daily.failed,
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
    if rate_info is None:
        raise InvalidPairError(
            f"{info.symbol} trades in {info.currency}: no exchange rate to the dollar is here"
        )
    rate = daily.get(rate_info)
    if rate is None:  # in the universe, its bars not here (yet)
        raise daily.waiting()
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
        raise daily.waiting()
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
    start, rs = rebased(rs, first)
    fitted, shared = fitted[start:], shared[start:]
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


# ------------------------------------------------- E3: correlation, rotation, breadth


class Named(BaseModel):
    symbol: str
    display: str


class PairSeries(BaseModel):
    a: str
    b: str
    time: list[str] = Field(description="The days every symbol of the set has, 'YYYY-MM-DD'")
    rho: list[float | None] = Field(description="Null during the window's warm-up")


class CorrelationResponse(BaseModel):
    window: int
    basis: Basis = Field(description="'price' whatever was asked when the set holds an index")
    symbols: list[Named] = Field(description="The rows and columns, in order")
    days: int = Field(description="Days every symbol has, of those read: the returns' rows")
    as_of: date | None = Field(description="The last of those days")
    matrix: list[list[float | None]] = Field(
        description="Null without a full window, or for a series that did not move in it"
    )
    asynchronous: bool = Field(
        description="The set mixes exchanges whose closes are hours apart (Tel Aviv with New "
        "York): a daily correlation between them reads low"
    )
    survivorship: bool = Field(
        description="The set holds members chosen today: their past looks better than it was"
    )
    pair: PairSeries | None
    missing: list[str]
    failed: list[str]


class TrailPoint(BaseModel):
    time: str
    x: float
    y: float


class RotationPoint(BaseModel):
    symbol: str
    display: str
    x: float | None = Field(description="Relative strength, around 100")
    y: float | None = Field(description="Relative momentum, around 100")
    quadrant: Quadrant | None
    trail: list[TrailPoint] = Field(description="Oldest first, ending at the last bar")
    stopped: str | None = Field(
        default=None,
        description="Its last day, when that is long before the benchmark's: no place on the map",
    )


class RotationResponse(BaseModel):
    benchmark: Named | None
    basis: Basis = Field(description="'price' whatever was asked against an index")
    strength: int
    momentum: int
    step: int = Field(description="Bars between two points of a trail")
    trail: int = Field(description="Points of a full trail")
    points: list[RotationPoint]
    normalized: bool = Field(
        description="Distances from 100 are in each symbol's own typical one-day moves"
    )
    converted: list[str] = Field(
        description="Symbols in another currency, by display name: taken to dollars, so their "
        "moves carry the exchange rate's"
    )
    survivorship: bool
    missing: list[str]
    failed: list[str]


class BreadthResponse(BaseModel):
    members: int = Field(description="Members with bars")
    counted50: int = Field(
        description="Members with a bar and a 50-day average on the last day: what its share "
        "is a share of"
    )
    counted200: int
    time: list[str]
    above50: list[float | None] = Field(description="Percent of the counted members above it")
    above200: list[float | None]
    advance_decline: list[float] = Field(description="0 on the first day shown")
    missing: list[str]
    failed: list[str]


def _group(universe: Universe, name: str) -> Group:
    found = next((g for g in groups(universe) if g.name == name), None)
    if found is None:
        raise UnknownGroupError(f"No group named {name!r}")
    return found


def _watchlist(universe: Universe, store: DocumentStore, name: str) -> Group:
    """A saved watchlist's symbols (never an account's holdings) against the market; the market
    itself is the map's centre, not a point on it."""
    lists = list_watchlists(universe, store).watchlists
    found = next((w for w in lists if w.name == name), None)
    if found is None:
        raise UnknownGroupError(f"No watchlist named {name!r}")
    infos = [universe.resolve(s) for section in found.sections for s in section.symbols]
    members = tuple(i for i in infos if i is not None and i.symbol != MARKET)
    return Group(name, universe.resolve(MARKET), members)


def _market_groups(universe: Universe) -> tuple[SymbolInfo | None, list[Group], list[Group]]:
    """(the market, the groups whose benchmark trades in its currency, the other groups)."""
    market = universe.resolve(MARKET)
    home: list[Group] = []
    away: list[Group] = []
    for g in groups(universe):
        (home if _same_currency(g.benchmark, market) else away).append(g)
    return market, home, away


def _iso(days: IntArray) -> list[str]:
    return ts_to_iso_dates(days * SECONDS_PER_DAY)


def _numbers(values: FloatArray) -> list[float | None]:
    return [_number(v) for v in values]


def correlation_set(universe: Universe, group: str | None, tel_aviv: bool) -> list[SymbolInfo]:
    """The sector ETFs with the market (and, with ``tel_aviv``, the other markets' indices), or
    one group's benchmark with its members."""
    if group is None:
        market, home, away = _market_groups(universe)
        chosen = [market, *(g.benchmark for g in home)]
        if tel_aviv:
            chosen += [g.benchmark for g in away]
        return [i for i in chosen if i is not None]
    picked = _group(universe, group)
    return [i for i in (picked.benchmark, *picked.members) if i is not None]


GroupName = Annotated[str | None, Query(min_length=1, max_length=60)]
Window = Annotated[int, Query(ge=5, le=252)]


@router.get("/sectors/correlation", response_model=CorrelationResponse)
def get_correlation(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    group: GroupName = None,
    window: Window = TREND_WINDOW,
    basis: Basis = "total",
    tel_aviv: Annotated[bool, Query(description="Add the other markets' indices")] = False,
    a: Annotated[str | None, Query(max_length=20)] = None,
    b: Annotated[str | None, Query(max_length=20)] = None,
) -> CorrelationResponse:
    """The correlation of daily log returns over the last ``window`` days every symbol has: the
    sector ETFs with the market (and, on request, the other markets' indices), or one group's
    benchmark with its members; with ``a`` and ``b``, that pair's value at every day."""
    infos = correlation_set(universe, group, tel_aviv)
    if any(i.type == "index" for i in infos):
        basis = "price"  # an index pays no dividends: price returns for every series
    daily = Daily(service, queue, TAIL)
    held = [(i, f) for i in infos if (f := daily.get(i)) is not None]
    symbols = [Named(symbol=i.symbol, display=i.display) for i, _ in held]
    answer = CorrelationResponse(
        window=window,
        basis=basis,
        symbols=symbols,
        days=0,
        as_of=None,
        matrix=[[None] * len(held) for _ in held],
        asynchronous=len({calendar_for(i) for i, _ in held}) > 1,
        survivorship=group is not None,
        pair=None,
        missing=daily.missing,
        failed=daily.failed,
    )
    if len(held) < 2:  # noqa: PLR2004 - a correlation needs two
        return answer
    days = [_days(f) for _, f in held]
    indices = common_all(days)
    shared = days[0][indices[0]]
    if len(shared) == 0:
        return answer
    prices = np.column_stack(
        [_prices(f, basis)[i] for (_, f), i in zip(held, indices, strict=True)]
    )
    returns = log_returns(prices)
    answer.days = len(shared)
    answer.as_of = ts_to_date(int(shared[-1]) * SECONDS_PER_DAY)
    answer.matrix = [_numbers(row) for row in correlation(returns, window)]
    if a is not None and b is not None:
        names = [s.symbol for s in symbols]
        first, second = service.resolve(a).symbol, service.resolve(b).symbol
        if first not in names or second not in names or first == second:
            raise InvalidPairError(f"{a} and {b} are not two symbols of this set")
        rho = rolling_correlation(
            returns[:, names.index(first)], returns[:, names.index(second)], window
        )
        answer.pair = PairSeries(a=first, b=second, time=_iso(shared), rho=_numbers(rho))
    return answer


@router.get("/sectors/rotation", response_model=RotationResponse)
def get_rotation(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    store: Annotated[DocumentStore, Depends(get_watchlists)],
    group: GroupName = None,
    watchlist: Annotated[DocumentName | None, Query(description="Instead of a group")] = None,
    strength: Annotated[int, Query(ge=5, le=252)] = STRENGTH_LENGTH,
    momentum: Annotated[int, Query(ge=2, le=126)] = MOMENTUM_LENGTH,
    points: Annotated[int, Query(ge=1, le=26)] = 8,
    step: Annotated[int, Query(ge=1, le=21)] = 5,
    basis: Basis = "total",
    normalized: Annotated[
        bool, Query(description="Distances from 100 in each symbol's own typical moves")
    ] = False,
) -> RotationResponse:
    """Where each sector's ETF stands against the market (or each member of ``group`` against
    its benchmark, or each symbol of ``watchlist`` against the market): relative strength
    :math:`X` and relative momentum :math:`Y` around 100, with a trail of its last ``points``
    positions, ``step`` bars apart."""
    if watchlist is not None:
        picked = _watchlist(universe, store, watchlist)
        bench, infos = picked.benchmark, list(picked.members)
    elif group is None:
        bench, home, _ = _market_groups(universe)
        infos = [g.benchmark for g in home if g.benchmark is not None]
    else:
        picked = _group(universe, group)
        bench, infos = picked.benchmark, list(picked.members)
    if bench is not None and bench.type == "index":
        basis = "price"  # an index pays no dividends
    daily = Daily(service, queue, TAIL)
    reference = None if bench is None else daily.get(bench)
    out: list[RotationPoint] = []
    converted: list[str] = []
    for info in infos:
        frame = daily.get(info)
        point = RotationPoint(
            symbol=info.symbol, display=info.display, x=None, y=None, quadrant=None, trail=[]
        )
        out.append(point)
        if frame is None or bench is None or reference is None:
            continue
        against: Basis = "price" if info.type == "index" else basis
        days, prices = _days(frame), _prices(frame, against)
        # An exchange rate is itself a price: only what trades in another currency is converted.
        if info.currency != bench.currency and info.type != "forex":
            try:
                days, prices = _dollars(info, frame, against, daily, universe)
            except (DataUnavailableError, InvalidPairError):  # no rate, or not its bars yet
                continue
            converted.append(info.display)
        ia, ib = common_days(days, _days(reference))
        if len(ia) == 0:
            continue
        if _days(reference)[-1] - days[ia[-1]] > STALE_DAYS:
            point.stopped = _iso(days[ia[-1:]])[0]
            continue
        x, y = rotation(prices[ia], _prices(reference, against)[ib], strength, momentum, normalized)
        shared = _iso(days[ia])
        point.x, point.y = _number(float(x[-1])), _number(float(y[-1]))
        point.quadrant = quadrant(float(x[-1]), float(y[-1]))
        point.trail = [
            TrailPoint(time=shared[k], x=float(x[k]), y=float(y[k]))
            for k in (int(i) for i in trail(len(x), points, step))
            if not np.isnan(y[k])
        ]
    return RotationResponse(
        benchmark=None if bench is None else Named(symbol=bench.symbol, display=bench.display),
        basis=basis,
        strength=strength,
        momentum=momentum,
        step=step,
        trail=points,
        points=out,
        normalized=normalized,
        converted=converted,
        survivorship=group is not None and watchlist is None,
        missing=daily.missing,
        failed=daily.failed,
    )


@router.get("/sectors/breadth", response_model=BreadthResponse)
def get_breadth(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    group: GroupName = None,
    years: Annotated[int, Query(ge=1, le=3, description="Back from the group's last day")] = 1,
) -> BreadthResponse:
    """The breadth of a group's members (every US stock of the sectors by default): the percent
    above their own 50- and 200-day averages and the advance/decline line, on their closes. The
    members are today's: over past years this looks better than it was."""
    if group is None:
        _, home, _ = _market_groups(universe)
        infos = [m for g in home for m in g.members]
    else:
        infos = list(_group(universe, group).members)
    daily = Daily(service, queue, TAIL)
    frames = [f for i in infos if (f := daily.get(i)) is not None]
    return breadth_of(frames, years, daily.missing, daily.failed)


def breadth_of(
    frames: list[BarFrame], years: int, missing: list[str], failed: list[str]
) -> BreadthResponse:
    """The breadth of the members whose daily bars are ``frames``, over the last ``years``."""
    answer = BreadthResponse(
        members=len(frames),
        counted50=0,
        counted200=0,
        time=[],
        above50=[],
        above200=[],
        advance_decline=[],
        missing=missing,
        failed=failed,
    )
    if not frames:
        return answer
    # One calendar for the group: the days at least half of its members traded. A day only a
    # few have (the queue refreshes them one at a time; a stray bar on a holiday) is not a
    # session of the group: its share would be those few members'.
    days = [_days(f) for f in frames]
    union = np.unique(np.concatenate(days))
    closes = np.full((len(union), len(frames)), np.nan)
    for k, (frame, own) in enumerate(zip(frames, days, strict=True)):
        closes[np.searchsorted(union, own), k] = frame.close
    session = 2 * (~np.isnan(closes)).sum(axis=1) >= len(frames)
    union, closes = union[session], closes[session]
    if len(union) == 0:
        return answer
    start = months_back(ts_to_date(int(union[-1]) * SECONDS_PER_DAY), 12 * years)
    first = int(np.searchsorted(union, (start - date(1970, 1, 1)).days))
    above50, counted50 = breadth_above(closes, 50)
    above200, counted200 = breadth_above(closes, 200)
    line = advance_decline(closes)[first:]
    answer.counted50, answer.counted200 = int(counted50[-1]), int(counted200[-1])
    answer.time = _iso(union[first:])
    answer.above50, answer.above200 = _numbers(above50[first:]), _numbers(above200[first:])
    answer.advance_decline = [float(v) for v in line - line[:1]]
    return answer


# ------------------------------------------------- QB1: beta, residuals and the s-score


class ResidualRow(BaseModel):
    symbol: str
    display: str
    name: str
    sector: str
    benchmark: str = Field(description="Its sector's ETF (the market is SPY)")
    last: date | None = Field(description="Its last daily bar: the values are as of it")
    beta_market: float | None = Field(description="Its whole market beta over the window")
    beta_sector: float | None = Field(description="Its beta to the sector beyond the market")
    r2: float | None = Field(description="The share of its variance the two explain")
    resid_vol: float | None = Field(description="The residual's volatility a year, a fraction")
    s: float | None = Field(description="The s-score; null: the residual does not mean-revert")
    half_life: float | None = Field(description="The residual's half-life, days (0 < b < 1)")
    kappa: float | None = Field(description="The speed of mean reversion a year, -ln(b) * 252")


class ResidualSeries(BaseModel):
    symbol: str
    benchmark: str
    time: list[str]
    s: list[float | None]
    cumulative: list[float | None] = Field(
        description="Its move beyond SPY and the ETF since the first day, a fraction "
        "(each day's residual from the window ending that day, summed; None: a day without "
        "one, a gap the sum carries on after)"
    )


def cumulative_residual(resid: FloatArray) -> FloatArray:
    r""":math:`e^{\sum_{u \le t} \epsilon_u} - 1` over the days with a residual (QB-D12): a day
    without one is a gap (NaN), and the sum carries on after it from its last value."""
    return np.where(np.isfinite(resid), np.expm1(np.cumsum(np.nan_to_num(resid))), np.nan)


class ResidualsResponse(BaseModel):
    market: str
    window: int
    min_half_life: float
    max_half_life: float
    rows: list[ResidualRow]
    series: ResidualSeries | None
    survivorship: bool = Field(description="Today's members only: the past looks better")
    missing: list[str]
    failed: list[str]


@router.get("/sectors/residuals", response_model=ResidualsResponse)
def get_residuals(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    window: Annotated[int, Query(ge=20, le=500)] = beta.WINDOW,
    min_half_life: Annotated[float, Query(ge=1, le=500)] = beta.HALF_LIFE[0],
    max_half_life: Annotated[float, Query(ge=1, le=500)] = beta.HALF_LIFE[1],
    symbol: Annotated[str | None, Query(min_length=1, max_length=20)] = None,
) -> ResidualsResponse:
    """Each US stock of the sectors against SPY and its sector's ETF (``app.analysis.beta``):
    its betas, R², the residual's volatility, the s-score and the half-life as of its last
    day; with ``symbol``, its s-score and cumulative residual at every day."""
    if min_half_life > max_half_life:
        raise InvalidParamsError("min_half_life must not be above max_half_life")
    band = (min_half_life, max_half_life)
    _, home, _ = _market_groups(universe)
    daily = Daily(service, queue, TAIL)
    market_info = universe.resolve(MARKET)
    if market_info is None:
        raise InvalidPairError(f"{MARKET} is not in the universe: no residual has a market")
    market = daily.get(market_info)
    wanted = None if symbol is None else service.resolve(symbol).symbol
    rows: list[ResidualRow] = []
    series = None
    for group in home:
        bench = group.benchmark
        reference = None if bench is None else daily.get(bench)
        for info in group.members:
            etf = benchmark_of(info)
            if etf is None or bench is None or bench.symbol != etf:
                continue
            frame = daily.get(info)
            row = ResidualRow(
                symbol=info.symbol,
                display=info.display,
                name=info.name,
                sector=group.name,
                benchmark=etf,
                last=None if frame is None else ts_to_date(int(frame.time[-1])),
                beta_market=None,
                beta_sector=None,
                r2=None,
                resid_vol=None,
                s=None,
                half_life=None,
                kappa=None,
            )
            rows.append(row)
            if frame is None or market is None or reference is None:
                continue
            fit = beta.fit_closes(
                frame.adj_close,
                beta.align(frame.time, market.time, market.adj_close),
                beta.align(frame.time, reference.time, reference.adj_close),
                window,
                band,
            )
            row.beta_market, row.beta_sector = _number(fit.beta_m[-1]), _number(fit.beta_s[-1])
            row.r2, row.s = _number(fit.r2[-1]), _number(fit.s[-1])
            row.resid_vol = _number(fit.resid_vol[-1] * math.sqrt(beta.BARS_A_YEAR))
            row.half_life = _number(fit.half_life[-1])
            row.kappa = _number(beta.kappa(float(fit.b[-1])))
            if info.symbol == wanted:
                first = (
                    int(np.argmax(np.isfinite(fit.resid))) if np.isfinite(fit.resid).any() else 0
                )
                series = ResidualSeries(
                    symbol=info.symbol,
                    benchmark=etf,
                    time=ts_to_iso_dates(frame.time[first:]),
                    s=_numbers(fit.s[first:]),
                    cumulative=_numbers(cumulative_residual(fit.resid[first:])),
                )
    if wanted is not None and series is None:
        if any(r.symbol == wanted for r in rows):
            raise daily.waiting()
        raise InvalidPairError(f"{wanted} is not a US stock of a sector here")
    return ResidualsResponse(
        market=MARKET,
        window=window,
        min_half_life=min_half_life,
        max_half_life=max_half_life,
        rows=rows,
        series=series,
        survivorship=True,
        missing=daily.missing,
        failed=daily.failed,
    )
