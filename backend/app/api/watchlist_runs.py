"""``/api/watchlist`` - one strategy over the watchlist open in the app (P4 B5, ADR 0048).

* ``/watchlist/run``: the strategy on each symbol (bars from the cache, the stale ones refreshed
  through the rate limiter), each run counted among its rules' trials on that symbol, with its
  Deflated Sharpe; then the portfolio of the runs on one capital (``app.backtest.portfolio``),
  in equal weight and in risk parity, against buy-and-hold of the symbols in equal weight; and
  the same runs split by sector (E4, ADR 0069): what each sector's allocations added to that
  portfolio (the parts add up to it), and each sector's stocks alone on the full capital, against
  buy-and-hold of the sector's ETF. Nothing runs twice: a symbol's row is the same whatever its
  sector.
* ``/watchlist/screen``: on each symbol's last closed bar, which of the strategy's signals fire and
  how many bars since its last entry, with the market regime and the volatility percentile there;
  the forecast's P(up) for the next bar on request (it tunes a model per symbol: seconds each).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.analysis.regime import LABELS, Label
from app.api import trials as tr
from app.api.backtest import (
    BacktestSettings,
    Ran,
    SpreadApplied,
    auction_note,
    engine_settings,
    halt_note,
    run_on,
    spread_applied,
    volatility_note,
)
from app.api.deps import (
    get_bar_service,
    get_python_strategies,
    get_spread_profiles,
    get_trials,
    get_universe,
)
from app.api.forecast import forecast_cache, forecast_frame
from app.api.ideas import why
from app.api.sectors import NO_SECTOR, placed
from app.api.strategies import SignalsRequest, Times, bar_times, evaluate
from app.backtest.engine import Settings, Trade
from app.backtest.market import US_CASH_HOURS, YEAR_SECONDS
from app.backtest.metrics import Metrics, compute
from app.backtest.portfolio import Combined, Sleeve, combine, held_equally
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import hold
from app.backtest.sizing import har_volatility
from app.backtest.strategy import Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.data.universe import Universe
from app.errors import ChartLabError
from app.models.bars import FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo, parse_session_start
from app.storage.documents import DocumentStore

router = APIRouter(tags=["watchlist"])

Symbols = Annotated[
    list[Annotated[str, Field(min_length=1, max_length=20)]], Field(min_length=1, max_length=200)
]


class NoSymbolRanError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "no_symbol_ran"


# --- Run and portfolio ----------------------------------------------------------------------------


class WatchlistRequest(BaseModel):
    symbols: Symbols = Field(description="The watchlist open in the app, in its order")
    strategy: Strategy
    interval: Interval | None = Field(default=None, description="null = the profile's default")
    start: date | None = None
    until: date | None = None
    settings: BacktestSettings = Field(default_factory=BacktestSettings)
    target_volatility_pct: float = Field(
        default=10, gt=0, le=100, description="Risk parity: the portfolio's volatility a year"
    )


FRIDAY = 4


class SymbolRun(BaseModel):
    symbol: str
    first: str | int | None = Field(default=None, description="The first bar traded, as /api/bars")
    strategy: Metrics | None = None
    buy_and_hold: Metrics | None = None
    trials: int | None = Field(default=None, description="Of these rules on this symbol")
    deflated_sharpe: float | None = None
    note: str | None = Field(default=None, description="Why the symbol was skipped")
    spread: SpreadApplied | None = Field(
        default=None, description="The measured spread its fills paid, as in /backtest"
    )
    volatility_note: str | None = Field(
        default=None, description="Why its sizing's HAR-RV forecast has no value, as in /backtest"
    )
    auction_note: str | None = Field(
        default=None,
        description="Its fills at the bar's price for want of an auction, as in /backtest",
    )
    halt_note: str | None = Field(
        default=None, description="Its fills a trading halt moved, as in /backtest"
    )


Weighting = Literal["equal", "risk_parity"]
WEIGHTINGS: tuple[Weighting, ...] = ("equal", "risk_parity")


class PortfolioOut(BaseModel):
    weighting: Weighting
    strategy: Metrics = Field(description="Its allocations count as its trades")
    buy_and_hold: Metrics = Field(description="The symbols in equal weight, from the start")
    skipped: int = Field(description="Entries not taken: no cash left, or no forecast yet")
    time: Times
    equity: list[float]
    buy_and_hold_equity: list[float]


#: Points of a sector portfolio's curves in the response (its numbers read every bar).
MAX_POINTS = 2000


class AttributionOut(BaseModel):
    share: float = Field(
        description="What the sector's allocations added to the portfolio, over the capital: the "
        "sectors' shares add up to the portfolio's total return"
    )
    allocations: int
    skipped: int = Field(description="Its entries not taken")


class SectorOut(BaseModel):
    sector: str = Field(description=f"The universe's group, or {NO_SECTOR!r}")
    symbols: list[str] = Field(description="Its symbols that ran, its ETF or index included")
    benchmark: str | None = Field(
        description="The sector's ETF (Tel Aviv: its index) its own portfolio is set against: "
        "bought on the portfolio's first bar at the run's costs (cash until its own first bar "
        "when that is later); null when it did not run: against its symbols held in equal weight"
    )
    attribution: list[AttributionOut] = Field(
        description="Of the watchlist's one portfolio: equal weight, then risk parity"
    )
    portfolios: list[PortfolioOut] = Field(
        description="Its symbols alone (without the benchmark) on the full capital: equal weight, "
        f"then risk parity; none when only its benchmark ran. Curves of more than {MAX_POINTS} "
        "bars are thinned (each stretch's low and high kept); the numbers read every bar"
    )


class WatchlistRunResponse(BaseModel):
    interval: Interval
    symbols: list[SymbolRun]
    portfolios: list[PortfolioOut] = Field(description="Equal weight, then risk parity")
    sectors: list[SectorOut] = Field(
        description="The same runs by sector, in the universe's order; no sector last"
    )


@dataclass(frozen=True, slots=True, eq=False)
class _Part:
    """One symbol's run as the portfolio reads it."""

    ran: Ran
    sleeve: Sleeve
    vol: FloatArray  # its volatility forecast a year at each bar's close (risk parity)


def _part(r: Ran) -> _Part:
    sleeve = Sleeve(
        r.ev.bars.frame.time[r.start :],
        r.traded.result.equity,
        [
            replace(t, entry_index=t.entry_index - r.start, exit_index=t.exit_index - r.start)
            for t in r.traded.result.trades
        ],
    )
    vol = r.traded.market.vol  # a volatility sizing has it already (V1a-5)
    if vol is None:
        vol = har_volatility(r.ev.bars.frame, r.traded.market.bars_per_year)
    return _Part(r, sleeve, vol)


def _portfolio(
    parts: list[_Part],
    weighting: Weighting,
    target: float,
    capital: float,
    benchmark: _Part | None = None,
) -> tuple[PortfolioOut, Combined]:
    """``parts`` on one capital, against buy-and-hold of them in equal weight, or of
    ``benchmark`` alone (a sector's ETF, ``_benchmark``)."""
    n = len(parts)

    def weight(i: int, k: int) -> float | None:
        if weighting == "equal":
            return 1 / n
        at = parts[i].ran.start + k - 1  # the close before the entry
        sigma = float(parts[i].vol[at]) if at >= 0 else math.nan
        return target / (n * sigma) if sigma > 0 else None

    c = combine([p.sleeve for p in parts], capital, weight)
    holds = parts if benchmark is None else [benchmark]
    held = held_equally([(p.sleeve.times, p.ran.held_equity) for p in holds], capital, c.times)
    held_trades = [  # each symbol's buy-and-hold, with its share of the capital
        Trade(
            side=1,
            entry_index=0,
            entry_price=float(p.ran.ev.bars.frame.open[p.ran.start]),
            exit_index=len(held) - 1,
            exit_price=float(p.ran.ev.bars.frame.close[-1]),
            reason="end",
            bars=len(p.ran.held_equity),
            pnl=(float(p.ran.held_equity[-1]) - capital) / len(holds),
            ret=float(p.ran.held_equity[-1]) / capital - 1,
            r_multiple=None,
            mae=0.0,
            mfe=0.0,
        )
        for p in holds
    ]
    years = float(c.times[-1] - c.times[0]) / YEAR_SECONDS
    per_year = (len(c.times) - 1) / years if years > 0 else math.nan
    out = PortfolioOut(
        weighting=weighting,
        strategy=compute(c.equity, c.trades, c.in_market, years, per_year, capital),
        buy_and_hold=compute(
            held, held_trades, np.ones(len(held), dtype=np.bool_), years, per_year, capital
        ),
        skipped=int(c.skipped.sum()),
        time=bar_times(c.times, parts[0].ran.ev.interval),
        equity=c.equity.tolist(),
        buy_and_hold_equity=held.tolist(),
    )
    return out, c


def _benchmark(p: _Part, first: int, settings: Settings) -> _Part:
    """``p`` (a sector's ETF) as the benchmark of a portfolio whose first bar is at ``first``:
    bought on its bar there, at the run's costs, when its own run starts earlier; when it starts
    later it is as it ran (the portfolio holds cash until then)."""
    frame = p.ran.ev.bars.frame
    start = int(np.searchsorted(frame.time, first))
    if start <= p.ran.start or start >= len(frame):
        return p
    equity, metrics = hold(frame, start, settings, p.ran.ev.bars.symbol)
    ran = replace(p.ran, start=start, held_equity=equity, held=metrics)
    return _Part(ran, Sleeve(frame.time[start:], equity, []), p.vol)


def _thinned(p: PortfolioOut) -> PortfolioOut:
    """``p`` with at most about ``MAX_POINTS`` points of its curves: the first and the last bar,
    and the low and the high of each curve in every stretch of bars, so the chart draws the same
    peaks, troughs and deepest drawdown as the numbers (which read every bar)."""
    n = len(p.time)
    if n <= MAX_POINTS:
        return p
    size = math.ceil(4 * n / MAX_POINTS)  # four points a stretch at most
    keep = {0, n - 1}
    for curve in (np.array(p.equity), np.array(p.buy_and_hold_equity)):
        for at in range(0, n, size):
            part = curve[at : at + size]
            keep |= {at + int(part.argmin()), at + int(part.argmax())}
    kept = sorted(keep)
    return p.model_copy(
        update={
            "time": [p.time[k] for k in kept],
            "equity": [p.equity[k] for k in kept],
            "buy_and_hold_equity": [p.buy_and_hold_equity[k] for k in kept],
        }
    )


def _sectors(
    parts: list[_Part],
    whole: list[tuple[PortfolioOut, Combined]],
    universe: Universe,
    target: float,
    settings: Settings,
) -> list[SectorOut]:
    """The runs by the universe's sectors (``app.api.sectors.placed``), the rest under
    ``NO_SECTOR``. ``whole`` is the watchlist's portfolio in each weighting, over the same
    ``parts``."""
    titles, place = placed(universe)
    symbols = [p.ran.ev.bars.symbol.symbol for p in parts]
    where = [place.get(s, (NO_SECTOR, False)) for s in symbols]
    out: list[SectorOut] = []
    for title in [*titles, NO_SECTOR]:
        own = [i for i, at in enumerate(where) if at == (title, False)]
        etf = next((i for i, at in enumerate(where) if at == (title, True)), None)
        both = sorted(own if etf is None else [*own, etf])
        if not both:
            continue
        if len(own) == len(parts):  # the whole watchlist is this sector: not combined again
            portfolios = [p for p, _ in whole]
        elif own:
            mine = [parts[i] for i in own]
            first = min(int(p.sleeve.times[0]) for p in mine)
            against = None if etf is None else _benchmark(parts[etf], first, settings)
            portfolios = [
                _portfolio(mine, w, target, settings.capital, against)[0] for w in WEIGHTINGS
            ]
        else:
            portfolios = []
        out.append(
            SectorOut(
                sector=title,
                symbols=[symbols[i] for i in both],
                benchmark=None if etf is None else symbols[etf],
                attribution=[
                    AttributionOut(
                        share=float(c.added[both].sum()) / settings.capital,
                        allocations=int(c.taken[both].sum()),
                        skipped=int(c.skipped[both].sum()),
                    )
                    for _, c in whole
                ],
                portfolios=[_thinned(p) for p in portfolios],
            )
        )
    return out


@router.post("/watchlist/run", response_model=WatchlistRunResponse)
def run_watchlist(
    body: WatchlistRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> WatchlistRunResponse:
    """The strategy on every symbol, then its portfolio (module docstring); seconds."""
    ran: list[Ran] = []
    rows: list[SymbolRun] = []
    python = tr.params_of(body.strategy, files)
    settings = engine_settings(body.settings, PROFILES[body.strategy.profile], profiles, service)
    interval, dates = body.interval, (body.start, body.until)
    seen: set[str] = set()
    for symbol in body.symbols:  # in order, each instrument once (an alias is the same one)
        try:
            if service.resolve(symbol).symbol in seen:
                continue
            r = run_on(symbol, body.strategy, interval, dates, settings, service, files)
        except (ChartLabError, ValueError) as e:
            rows.append(SymbolRun(symbol=symbol, note=why(e)))
            continue
        seen.add(r.ev.bars.symbol.symbol)
        interval = r.ev.interval  # one interval for all: the first symbol's (the profile's)
        info, t = r.ev.bars.symbol, r.traded
        tried = tr.record_run(trials, body.strategy, info.symbol, interval, t.metrics, python)
        dsr = tr.deflated(t.result.equity, body.settings.capital, tried, t.market.bars_per_year)
        rows.append(
            SymbolRun(
                symbol=info.symbol,
                first=bar_times(r.ev.bars.frame.time[r.start : r.start + 1], interval)[0],
                strategy=t.metrics,
                buy_and_hold=r.held,
                trials=tried.count,
                deflated_sharpe=dsr,
                spread=spread_applied(settings, info, interval),
                volatility_note=volatility_note(settings, info),
                auction_note=auction_note(t.result.decisions.fell_back, info),
                halt_note=halt_note(t.result.decisions.halted),
            )
        )
        ran.append(r)
    if not ran:
        raise NoSymbolRanError(f"No symbol of the watchlist could run: {rows[0].note}")
    target, capital = body.target_volatility_pct / 100, body.settings.capital
    parts = [_part(r) for r in ran]
    whole = [_portfolio(parts, w, target, capital) for w in WEIGHTINGS]
    return WatchlistRunResponse(
        interval=ran[0].ev.interval,
        symbols=rows,
        portfolios=[p for p, _ in whole],
        sectors=_sectors(parts, whole, universe, target, settings),
    )


# --- Screener -------------------------------------------------------------------------------------


class ScreenRequest(BaseModel):
    symbols: Symbols
    strategy: Strategy
    interval: Interval | None = None
    forecast: bool = Field(default=False, description="Add P(up) for the next bar (slow)")


class LastEntry(BaseModel):
    side: Literal["long", "short"]
    bars_ago: int = Field(ge=0, description="0: on the last closed bar")


class ScreenRow(BaseModel):
    symbol: str
    time: str | int | None = Field(default=None, description="The last closed bar, as /api/bars")
    long_entry: bool = False
    long_exit: bool = False
    short_entry: bool = False
    short_exit: bool = False
    last_entry: LastEntry | None = None
    regime: Label | None = None
    volatility_percentile: float | None = Field(
        default=None, description="hv_percentile: % of the past year's volatility below today's"
    )
    p_up: float | None = Field(default=None, description="P(the next close is higher)")
    note: str | None = None


class ScreenResponse(BaseModel):
    interval: Interval
    rows: list[ScreenRow]


def _close_minute(info: SymbolInfo, day: date) -> int:
    """The local minute a session of ``day`` ends: its Friday hours on a Friday, else its cash
    hours (the US 09:30-16:00 by default); a session that spans midnight ends where the next one
    starts (CME futures 18:00, forex 17:00: a little late, never early)."""
    if info.session_start is not None:
        return parse_session_start(info.session_start)
    hours = info.friday_hours if day.weekday() == FRIDAY and info.friday_hours else info.cash_hours
    return parse_session_start((hours or US_CASH_HOURS).partition("-")[2])


def last_closed(times: IntArray, interval: Interval, info: SymbolInfo, now: datetime) -> int:
    """The index of the last bar that has closed (-1: none). An intraday bar closes at its end, or
    at its session's close if that comes first; a daily bar dated today (the exchange's day) at
    the session's close; a weekly or monthly bar that holds today is still forming (shortcut: until
    the period ends, not its last session's close)."""
    last = len(times) - 1
    if last < 0:
        return last
    tz = ZoneInfo(info.timezone)
    if interval.is_intraday:
        opened = datetime.fromtimestamp(int(times[last]), tz)
        end = opened.timestamp() + interval.seconds
        if info.session_start is None:  # a session within the day: its close ends its last bar
            m = _close_minute(info, opened.date())
            close = opened.replace(hour=m // 60, minute=m % 60, second=0, microsecond=0)
            end = min(end, close.timestamp()) if close > opened else end
        return last if end <= now.timestamp() else last - 1
    local = now.astimezone(tz)
    day = date(1970, 1, 1) + timedelta(days=int(times[last]) // 86_400)
    today = local.date()
    if interval is Interval.D1:
        forming = day == today and local.hour * 60 + local.minute < _close_minute(info, day)
    elif interval is Interval.W1:
        forming = day.isocalendar()[:2] == today.isocalendar()[:2]
    else:
        forming = (day.year, day.month) == (today.year, today.month)
    return last - 1 if forming else last


@router.post("/watchlist/screen", response_model=ScreenResponse)
def screen_watchlist(
    request: Request,
    body: ScreenRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
) -> ScreenResponse:
    """Each symbol on its last closed bar (module docstring)."""
    now = datetime.now(UTC)
    rows: list[ScreenRow] = []
    interval = body.interval
    seen: set[str] = set()
    for symbol in body.symbols:  # each instrument once
        try:
            if service.resolve(symbol).symbol in seen:
                continue
            ev = evaluate(
                SignalsRequest(symbol=symbol, strategy=body.strategy, interval=interval),
                service,
                files,
            )
            interval = ev.interval
            frame, info, s = ev.bars.frame, ev.bars.symbol, ev.signals
            seen.add(info.symbol)
            at = last_closed(frame.time, interval, info, now)
            if at < 0:
                raise ValueError("no closed bar yet")
            entries = np.flatnonzero((s.long_entry | s.short_entry)[: at + 1])
            last_entry = None
            if len(entries):
                k = int(entries[-1])
                side: Literal["long", "short"] = "long" if s.long_entry[k] else "short"
                last_entry = LastEntry(side=side, bars_ago=at - k)
            regime = float(ev.source("regime", None, {})["regime"][at])
            rank = float(ev.source("hv_percentile", None, {})["rank"][at])
            p_up = None
            if body.forecast:
                closed = frame.take(slice(0, at + 1))
                try:
                    fc = forecast_frame(
                        forecast_cache(request),
                        ("screen",),
                        closed,
                        interval,
                        info.symbol,
                        1,
                        "c",
                        None,
                    )
                    p_up = fc.horizons[0].p_up
                except (ChartLabError, ValueError):
                    p_up = None  # too few bars for a forecast
            rows.append(
                ScreenRow(
                    symbol=info.symbol,
                    time=bar_times(frame.time[at : at + 1], interval)[0],
                    long_entry=bool(s.long_entry[at]),
                    long_exit=bool(s.long_exit[at]),
                    short_entry=bool(s.short_entry[at]),
                    short_exit=bool(s.short_exit[at]),
                    last_entry=last_entry,
                    regime=None if math.isnan(regime) else LABELS.get(float(np.sign(regime))),
                    volatility_percentile=None if math.isnan(rank) else rank,
                    p_up=p_up,
                )
            )
        except (ChartLabError, ValueError) as e:
            rows.append(ScreenRow(symbol=symbol, note=why(e)))
    resolved = interval or PROFILES[body.strategy.profile].decision_intervals[0]
    return ScreenResponse(interval=resolved, rows=rows)
