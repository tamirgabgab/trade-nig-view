"""``POST /api/backtest`` - run a strategy on a symbol's history (B1, ADR 0037).

The strategy's signals (``/strategies/signals``) go through the engine from ``start`` to
``until``; the answer has the metrics of the strategy, of buy-and-hold over the same bars, and the
hindsight ceiling (decisions made with the future: never achievable), the trades, the decisions
and the equity curves.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Annotated, Literal, Self

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator

from app.analysis.sectors import log_returns
from app.api import trials as tr
from app.api.backtest_runs import save
from app.api.deps import (
    get_backtest_runs,
    get_bar_service,
    get_python_strategies,
    get_spread_profiles,
    get_strategies,
    get_trials,
)
from app.api.realized import RealizedSizing, RealizedUnavailableError
from app.api.strategies import (
    HISTORY_LIMIT,
    Evaluated,
    SignalsRequest,
    Times,
    bar_index,
    bar_times,
    evaluate,
    row_days,
)
from app.backtest import drawdowns as dd
from app.backtest.engine import Settings, Trade
from app.backtest.measured import TableSpread
from app.backtest.metrics import Metrics, TradeStats, bar_returns, excess_returns, trade_stats
from app.backtest.profiles import TraderProfile
from app.backtest.python_loader import PythonStrategies
from app.backtest.research import MonthRow, by_month
from app.backtest.rolling import (
    COIN_SESSIONS,
    SESSIONS,
    padded,
    rolling_sharpe,
    rolling_volatility,
    session_closes,
)
from app.backtest.runs import Traded, hold, plain_metrics, start_of, trade
from app.backtest.strategy import Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadCurve, SpreadProfiles
from app.data.trading_calendar import calendar_for, sessions
from app.errors import ChartLabError
from app.indicators.benchmark import rolling_beta
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.calc import CAPITAL, COST_PCT, DEFAULT_CALC, Calc, SpreadMode
from app.models.symbols import SymbolInfo
from app.storage.backtest_runs import BacktestRuns
from app.storage.documents import DocumentStore

router = APIRouter(tags=["backtest"])


class BacktestSettings(BaseModel):
    capital: float = Field(default=CAPITAL, gt=0, le=1e12, description="Starting equity")
    cost_pct: float = Field(
        default=COST_PCT,
        ge=0,
        le=5,
        description="Commission a fill, % of the traded value",
    )
    per_unit: float = Field(default=0, ge=0, le=1000, description="Commission a unit, each fill")
    per_fill: float = Field(default=0, ge=0, le=1e6, description="Commission a fill")
    slippage_bps: float = Field(
        default=0,
        ge=0,
        le=1000,
        description="Slippage against each fill, basis points of the price",
    )
    slippage_range_pct: float = Field(
        default=0,
        ge=0,
        le=100,
        description="Slippage against each fill, % of the previous bar's high - low",
    )
    borrow_pct: float = Field(
        default=0, ge=0, le=100, description="A short's borrow, % of its value a year"
    )
    spread: SpreadMode = Field(
        default="off",
        description="The measured bid-ask spread (A4b): each fill on an intraday bar pays half of "
        "the symbol's spread at its time of day, scaled to its year, once the symbol's table is "
        "sampled (`/spread/profile`). quoted: the bid-ask gap; paid: what trades paid against the "
        "mid. Until the table is ready, and on daily bars, none is paid",
    )
    auction_fills: bool = Field(
        default=False,
        description="E7: every fill at a session's open takes the listing exchange's official "
        "opening auction price, and every fill at its close the official closing one, with no "
        "half spread (US stocks and ETFs, from 2016, once the backfill has the days); a session "
        "without a stored auction fills at the bar's own price, counted in `auction_note`",
    )
    decide_after: int = Field(
        default=5,
        ge=1,
        le=1000,
        description="Ended reversal windows, and closed trades on each side for a conflict, "
        "before the past decides",
    )
    reversal_window: int | None = Field(
        default=None, ge=1, le=10_000, description="H in decision bars; null = the profile's"
    )
    calc: Calc = Field(
        default=DEFAULT_CALC,
        description="DEF6: how the metrics are annualised and measured (null: today's way)",
    )


class BacktestRequest(SignalsRequest):
    start: date | None = Field(default=None, description="First bar traded (inclusive)")
    settings: BacktestSettings = Field(default_factory=BacktestSettings)
    cursor: date | int | None = Field(
        default=None,
        description="Replay (B6): the last bar shown, as /api/bars gives times: the run as if the "
        "data ended there (not counted among the trials)",
    )


class WholeHistoryRequest(BacktestRequest):
    """A run on the whole history up to ``until`` (a research, a sweep, a walk-forward, a luck
    check): a replay's ``cursor`` is ``/backtest``'s, refused here rather than ignored (V1a-9)."""

    @model_validator(mode="after")
    def _no_cursor(self) -> Self:
        if self.cursor is not None:
            raise ValueError("cursor is for /backtest only: use until to end the bars here")
        return self


class TradeOut(BaseModel):
    side: str = Field(description="long or short")
    entry_time: str | int
    entry_price: float
    exit_time: str | int
    exit_price: float
    reason: str = Field(
        description="exit, time, opposite, stop, break_even, trailing, target, session, ruin or end"
    )
    bars: int
    pnl: float
    ret: float = Field(description="Net return of the trade (both fills' costs in)")
    r_multiple: float | None
    mae: float
    mfe: float


class DecisionsOut(BaseModel):
    skipped_by_cap: int
    unsized: int = Field(
        description="Entries whose size, or whose order's price, could not be computed or was "
        "nothing"
    )
    expired: int = Field(
        default=0, description="Priced entry orders whose time in force ended unfilled (AG1a)"
    )
    cancelled: int = Field(
        default=0, description="Priced entry orders a signal or the session's end cancelled"
    )
    conflicts: int
    conflict_long: int
    conflict_short: int
    conflict_none: int
    opposite: int = Field(description="Opposite entries while in a position (decisions)")
    reversed: int
    closed: int
    held: int
    scores: dict[str, float | None] = Field(
        description="Net annual return of reversing, closing and holding over the ended windows "
        "(null: beyond any number)"
    )


class Sides(BaseModel):
    """The closed trades by side (B2's Performance table)."""

    all: TradeStats
    long: TradeStats
    short: TradeStats


class Hindsight(BaseModel):
    net_profit: float
    total_return: float
    cagr: float | None


class SpreadApplied(BaseModel):
    """The measured spread a run's fills paid."""

    column: Literal["quoted", "paid"]
    sessions: int = Field(description="Recent sessions behind the table's shape of the day")
    as_of: date = Field(description="The newest of them")


class DrawdownPeriod(BaseModel):
    """One period under water (XY1, ``app.backtest.drawdowns``): a point's bar is the one after
    which the equity was read; the capital's is the first bar."""

    start: str | int = Field(description="The peak's bar time")
    trough: str | int = Field(description="The lowest point's bar time")
    recovery: str | int | None = Field(description="The first bar back at the peak; null: not yet")
    start_index: int = Field(description="The peak's index in `equity`")
    trough_index: int
    end_index: int = Field(description="The recovery's index, or the last bar's when not yet")
    depth: float = Field(description="The trough against the peak, minus 1")
    trading_days_down: int = Field(description="Sessions from the peak to the trough")
    trading_days_to_recover: int | None = Field(description="From the trough; null: not yet")
    trading_days: int = Field(description="From the peak to the recovery, or to the last bar")
    calendar_days_down: int
    calendar_days_to_recover: int | None
    calendar_days: int


class Drawdowns(BaseModel):
    strategy: list[DrawdownPeriod] = Field(description="The deepest periods, deepest first")
    buy_and_hold: list[DrawdownPeriod]


class RollingWindow(BaseModel):
    """Each session's statistic over the ``window`` sessions ending there; null in the warm-up
    and where it is not defined (a window with no spread, a beta after a ruin)."""

    window: int = Field(description="Sessions")
    sharpe: list[float | None]
    buy_and_hold_sharpe: list[float | None]
    volatility: list[float | None]
    buy_and_hold_volatility: list[float | None]
    beta: list[float | None] = Field(description="Against the symbol's buy-and-hold")


class RollingStats(BaseModel):
    """XY1: rolling statistics on session returns (``app.backtest.rolling``)."""

    days: list[date] = Field(description="Each session's day (its equity: the session's last bar)")
    periods: int = Field(description="Sessions a year the Sharpe and the volatility are scaled by")
    windows: list[RollingWindow]


class BacktestResponse(BaseModel):
    symbol: str
    interval: Interval
    bars: int = Field(description="Bars traded, from `start`")
    source: str = Field(description="Where the bars came from: 'alpaca' (SIP), 'yahoo', ...")
    history_limit: int = Field(description="The newest decision bars the run saw (DEF5)")
    calc: Calc = Field(description="How its metrics were annualised and measured (DEF6)")
    max_trades: int
    reversal_window: int
    strategy: Metrics
    buy_and_hold: Metrics
    hindsight: Hindsight = Field(
        description="The same run deciding reversals and conflicts with the future: a ceiling"
    )
    decisions: DecisionsOut
    open_at_end: bool
    sides: Sides
    months: list[MonthRow] = Field(description="Net return by calendar month, from the capital")
    days: list[int] = Field(
        description="Each bar's day (days since 1970-01-01) as the months count it: its session's "
        "for intraday bars, a week's last trading day for weekly bars"
    )
    trades: list[TradeOut]
    time: Times
    equity: list[float]
    buy_and_hold_equity: list[float]
    spread: SpreadApplied | None = Field(
        default=None,
        description="The measured spread the fills paid; null: none (off, daily bars, or the "
        "symbol's table is not sampled yet: it is queued)",
    )
    volatility_note: str | None = Field(
        default=None,
        description="Why the HAR-RV forecast the sizing reads has no value on this symbol (its "
        "entries are unsized); null when it has, or when the sizing does not read it",
    )
    auction_note: str | None = Field(
        default=None,
        description="With the auction fills: how many fills at a session's open or close took "
        "the bar's own price for want of its auction, and why; null when none did",
    )
    halt_note: str | None = Field(
        default=None,
        description="How many fills a recorded trading halt moved to the first price after it "
        "(nothing fills during a halt); null when none did",
    )
    drawdowns: Drawdowns = Field(description="XY1: the deepest drawdown periods")
    rolling: RollingStats | None = Field(
        description="XY1: rolling Sharpe, volatility and beta; null for weekly and monthly bars"
    )


#: The rolling windows the tab offers (sessions; the first is Agents' and the tab's default).
ROLLING_WINDOWS = (63, 126, 252)


def outside_sessions(days: IntArray, daily: IntArray) -> IntArray:
    """The sessions a weekly or monthly run counts outside the calendar's known range (XY18): the
    symbol's daily bar days (``daily``), and before the first of them every weekday (Monday to
    Friday, holidays counted: about 261 a year against 252)."""
    first, cut = int(days.min()), int(daily[0]) if daily.size else int(days.max()) + 1
    before = np.arange(first, cut).astype("datetime64[D]")
    weekdays = before[np.is_busday(before)].astype(np.int64)
    return np.concatenate([weekdays, np.unique(daily)])


def daily_days(service: BarService, info: SymbolInfo, until: date | None) -> IntArray:
    """The symbol's daily bar days; none when they cannot be read (``outside_sessions`` then counts
    weekdays): a drawdown's day count never fails the run."""
    try:
        daily = service.get_bars(info.symbol, Interval.D1, until=until, limit=HISTORY_LIMIT)
    except ChartLabError:
        return np.empty(0, dtype=np.int64)
    return daily.frame.time // SECONDS_PER_DAY


def drawdown_periods(
    equity: FloatArray,
    capital: float,
    times: Times,
    days: IntArray,
    info: SymbolInfo,
    outside: IntArray | None = None,
) -> list[DrawdownPeriod]:
    """The deepest periods of ``equity`` (``days``: each bar's session day, as the months').
    A day outside the calendar's known range (the NYSE's starts in 1990) counts ``outside``'s
    sessions instead: the run's own bar days by default, a weekly or monthly run's from
    ``outside_sessions``."""
    calendar, known_from, known_to = sessions(calendar_for(info))
    own = np.unique(days) if outside is None else outside

    def between(a: int, b: int) -> int:
        inside = known_from <= a and b <= known_to
        return dd.trading_days(calendar if inside else own, a, b)

    def bar(point: int) -> int:  # the curve's point 0 is the capital: the first bar
        return max(point - 1, 0)

    out: list[DrawdownPeriod] = []
    for p in dd.deepest(dd.periods(equity, capital)):
        s, t = bar(p.start), bar(p.trough)
        e = bar(p.recovery) if p.recovery is not None else len(equity) - 1
        ds, dt, de = int(days[s]), int(days[t]), int(days[e])
        back = p.recovery is not None
        out.append(
            DrawdownPeriod(
                start=times[s],
                trough=times[t],
                recovery=times[e] if back else None,
                start_index=s,
                trough_index=t,
                end_index=e,
                depth=p.depth,
                trading_days_down=between(ds, dt),
                trading_days_to_recover=between(dt, de) if back else None,
                trading_days=between(ds, de),
                calendar_days_down=dt - ds,
                calendar_days_to_recover=de - dt if back else None,
                calendar_days=de - ds,
            )
        )
    return out


def rolling_stats(
    equity: FloatArray,
    held: FloatArray,
    capital: float,
    days: IntArray,
    calc: Calc,
    info: SymbolInfo,
    interval: Interval,
    idle: FloatArray | None = None,
) -> RollingStats | None:
    """The rolling statistics on session returns (``app.backtest.rolling``), the Sharpe's above
    what idle cash earned (``idle``, BT1); None for weekly and monthly bars (no sessions to roll
    over)."""
    if interval in (Interval.W1, Interval.M1):
        return None
    last = session_closes(days)
    e, h = equity[last], held[last]
    r, rh = bar_returns(e, capital), bar_returns(h, capital)
    grown = None if idle is None else idle[last]
    x, xh = excess_returns(e, capital, grown), excess_returns(h, capital, grown)
    ly, lh = (log_returns(np.concatenate(([capital], x)))[1:] for x in (e, h))
    periods = COIN_SESSIONS if calendar_for(info) == "always" else SESSIONS
    ddof = 1 if calc.sigma == "sample" else 0
    n = len(r)

    def sharpe(x: FloatArray, w: int) -> list[float | None]:
        rf = calc.risk_free_pct if idle is None else 0.0  # else taken off already
        out = rolling_sharpe(x, w, periods=periods, ddof=ddof, risk_free_pct=rf, flat=math.nan)
        return padded(out, n)

    def vol(x: FloatArray, w: int) -> list[float | None]:
        return padded(rolling_volatility(x, w, periods=periods, ddof=ddof), n)

    return RollingStats(
        days=[date(1970, 1, 1) + timedelta(days=int(d)) for d in days[last]],
        periods=periods,
        windows=[
            RollingWindow(
                window=w,
                sharpe=sharpe(x, w),
                buy_and_hold_sharpe=sharpe(xh, w),
                volatility=vol(r, w),
                buy_and_hold_volatility=vol(rh, w),
                beta=padded(rolling_beta(ly, lh, w), n),
            )
            for w in ROLLING_WINDOWS
        ],
    )


def volatility_note(settings: Settings, info: SymbolInfo) -> str | None:
    return None if settings.realized is None else settings.realized.note(info)


def auction_note(fell_back: dict[str, int], info: SymbolInfo) -> str | None:
    """Why fills at a session's open or close took the bar's price (E7); None: none did."""
    n = sum(fell_back.values())
    if not n:
        return None
    fills = f"{n} fill{'s' if n > 1 else ''} at a session's open or close"
    if fell_back.get("market"):
        return (
            f"{info.symbol} has no auction prices (US stocks and ETFs only): its {fills} took "
            "the bar's own price"
        )
    why = {
        "before_2016": "before 2016, where Alpaca's auctions begin",
        "not_downloaded": "on days not downloaded yet (the backfill queue fetches them)",
    }
    parts = [f"{k} {why[reason]}" for reason, k in fell_back.items() if k]
    return f"{fills} took the bar's own price for want of its auction: {'; '.join(parts)}"


def halt_note(halted: int) -> str | None:
    """How many fills a trading halt moved (E8); None: none did."""
    if not halted:
        return None
    fills = f"{halted} fill{'s' if halted > 1 else ''}"
    return f"{fills} moved by a trading halt to the first price after it (none fills during one)"


def require_forecast(
    settings: Settings, strategy: Strategy, info: SymbolInfo, frame: BarFrame, interval: Interval
) -> None:
    """A study around one run (a sweep, a walk-forward, a research, ideas, practice) is refused
    with the reason when the sizing reads the HAR-RV forecast and ``frame`` has none: each of its
    runs would open nothing, and it has no note to say why (ADR 0071)."""
    if strategy.sizing.forecast == "har_rv" and settings.realized is not None:
        settings.realized.variance(info, frame, interval)
        note = settings.realized.note(info)
        if note is not None:
            raise RealizedUnavailableError(note)


def spread_applied(
    settings: Settings, info: SymbolInfo, interval: Interval
) -> SpreadApplied | None:
    """What ``info``'s fills paid of the measured spread; None: nothing (off, daily bars, or no
    table for the symbol yet)."""
    source = settings.spread
    curve = source.curve(info) if isinstance(source, TableSpread) and interval.is_intraday else None
    if curve is None:
        return None
    as_of = date(1970, 1, 1) + timedelta(days=curve.as_of)
    return SpreadApplied(column=curve.column, sessions=curve.sessions, as_of=as_of)


def engine_settings(
    s: BacktestSettings,
    profile: TraderProfile,
    profiles: SpreadProfiles,
    service: BarService | None = None,
    spreads: Mapping[str, SpreadCurve | None] | None = None,
) -> Settings:
    """The engine's settings from the request's (the cost from percent to a fraction);
    ``profiles``: the tables the measured spread is read from, for this request; ``service``:
    where a sizing by the HAR-RV forecast reads the 5m bars (without it such a sizing has no
    forecast: the leaderboard's families size by the OHLC one); ``spreads``: a paper agent's
    frozen curves, by symbol (``TableSpread``)."""
    return Settings(
        spread=None if s.spread == "off" else TableSpread(profiles, s.spread, spreads),
        realized=None if service is None else RealizedSizing(service),
        capital=s.capital,
        cost=s.cost_pct / 100,
        decide_after=s.decide_after,
        reversal_window=s.reversal_window or profile.reversal_window,
        per_unit=s.per_unit,
        per_fill=s.per_fill,
        slippage=s.slippage_bps / 10_000,
        slippage_range=s.slippage_range_pct / 100,
        borrow=s.borrow_pct / 100,
        auction_fills=s.auction_fills,
        calc=s.calc,
    )


def trades_out(trades: list[Trade], times: Times) -> list[TradeOut]:
    """The engine's trades as the API gives them (``times``: every bar's, as /api/bars)."""
    return [
        TradeOut(
            side="long" if t.side == 1 else "short",
            entry_time=times[t.entry_index],
            entry_price=t.entry_price,
            exit_time=times[t.exit_index],
            exit_price=t.exit_price,
            reason=t.reason,
            bars=t.bars,
            pnl=t.pnl,
            ret=t.ret,
            r_multiple=t.r_multiple,
            mae=t.mae,
            mfe=t.mfe,
        )
        for t in trades
    ]


@dataclass(frozen=True, slots=True, eq=False)
class Ran:
    """A strategy run on one symbol, and buy-and-hold over the same bars."""

    ev: Evaluated
    start: int
    traded: Traded
    held_equity: FloatArray
    held: Metrics


def run_on(
    symbol: str,
    strategy: Strategy,
    interval: Interval | None,
    dates: tuple[date | None, date | None],
    settings: Settings,
    service: BarService,
    files: PythonStrategies,
) -> Ran:
    """``strategy`` on ``symbol`` from ``dates`` (start, until), as ``/backtest`` runs it (a
    research's watchlist, C2, and a watchlist run, B5)."""
    start_day, until = dates
    request = SignalsRequest(symbol=symbol, strategy=strategy, interval=interval, until=until)
    ev = evaluate(request, service, files)
    frame = ev.bars.frame
    start = start_of(frame, ev.interval, start_day)
    t = trade(frame, ev.interval, ev.profile, ev.bars.symbol, ev.signals, strategy, settings, start)
    held_equity, held = hold(frame, start, settings, ev.bars.symbol)
    return Ran(ev, start, t, held_equity, held)


@router.post("/backtest", response_model=BacktestResponse)
def backtest(
    body: BacktestRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    runs: Annotated[BacktestRuns, Depends(get_backtest_runs)],
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
) -> BacktestResponse:
    """The run, counted among the trials of its rules on the symbol (B4) and saved (XY2)."""
    ev = evaluate(body, service, files)
    frame, strategy, profile, signals = ev.bars.frame, body.strategy, ev.profile, ev.signals
    if body.cursor is not None:  # the bars after the cursor are not known yet
        n = bar_index(frame.time, body.cursor) + 1
        frame, signals = frame.take(slice(0, n)), signals.head(n)
    start = start_of(frame, ev.interval, body.start)
    settings = engine_settings(body.settings, profile, profiles, service)
    args = (frame, ev.interval, profile, ev.bars.symbol, signals, strategy, settings, start)
    main = trade(*args)
    if body.cursor is None:  # a replay's view is the same configuration, partly
        python = tr.params_of(strategy, files)
        # The trials keep today's Sharpe whatever the run's own (DEF6): the DSR compares them.
        counted = plain_metrics(main, settings.capital)
        tr.record_run(trials, strategy, ev.bars.symbol.symbol, ev.interval, counted, python)
    top = trade(*args, hindsight=True).metrics
    result = main.result
    hold_equity, hold_metrics = hold(frame, start, settings, ev.bars.symbol)
    times = bar_times(frame.time, ev.interval)
    run_times = times[start:]
    days = row_days(ev, body.until, service)[start : len(frame)]
    info = ev.bars.symbol
    outside = None  # a weekly or monthly bar is not a session: count the daily bars' (XY18)
    before_calendar = len(days) and int(days.min()) < sessions(calendar_for(info))[1]
    if ev.interval in (Interval.W1, Interval.M1) and before_calendar:
        outside = outside_sessions(days, daily_days(service, info, body.until))
    d = result.decisions
    response = BacktestResponse(
        symbol=ev.bars.symbol.symbol,
        interval=ev.interval,
        bars=len(frame) - start,
        source=ev.bars.source,
        history_limit=body.history_limit or HISTORY_LIMIT,
        calc=settings.calc,
        max_trades=main.max_trades,
        reversal_window=settings.reversal_window,
        strategy=main.metrics,
        buy_and_hold=hold_metrics,
        hindsight=Hindsight(
            net_profit=top.net_profit, total_return=top.total_return, cagr=top.cagr
        ),
        decisions=DecisionsOut(
            skipped_by_cap=d.skipped_by_cap,
            unsized=d.unsized,
            expired=d.expired,
            cancelled=d.cancelled,
            conflicts=d.conflicts,
            conflict_long=d.conflict_long,
            conflict_short=d.conflict_short,
            conflict_none=d.conflict_none,
            opposite=d.opposite,
            reversed=d.reversed,
            closed=d.closed,
            held=d.held,
            scores={a: v if math.isfinite(v) else None for a, v in d.scores.items()},
        ),
        open_at_end=result.open_at_end,
        sides=Sides(
            all=trade_stats(result.trades),
            long=trade_stats([t for t in result.trades if t.side == 1]),
            short=trade_stats([t for t in result.trades if t.side == -1]),
        ),
        months=by_month(days, result.equity, hold_equity, settings.capital),
        days=days.tolist(),
        trades=trades_out(result.trades, times),
        time=run_times,
        equity=result.equity.tolist(),
        buy_and_hold_equity=hold_equity.tolist(),
        spread=spread_applied(settings, ev.bars.symbol, ev.interval),
        volatility_note=volatility_note(settings, ev.bars.symbol),
        auction_note=auction_note(d.fell_back, ev.bars.symbol),
        halt_note=halt_note(d.halted),
        drawdowns=Drawdowns(
            strategy=drawdown_periods(
                result.equity, settings.capital, run_times, days, info, outside
            ),
            buy_and_hold=drawdown_periods(
                hold_equity, settings.capital, run_times, days, info, outside
            ),
        ),
        rolling=rolling_stats(
            result.equity,
            hold_equity,
            settings.capital,
            days,
            settings.calc,
            info,
            ev.interval,
            result.idle,
        ),
    )
    if body.cursor is None:
        request = body.model_dump(mode="json", exclude={"cursor"})
        save(runs, request, response, strategy, strategies, files)
    return response
