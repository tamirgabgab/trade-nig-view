"""One run of a strategy on bars (B1, ADR 0037), shared by ``/api/backtest`` and the research of
C2 (ADR 0041): the engine from a first bar, then the metrics of the strategy and of buy-and-hold
over the same bars."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from http import HTTPStatus

import numpy as np

from app.analysis.conditions import operand_series
from app.data.auctions import CLOSE_PRICE, OPEN_PRICE
from app.errors import ChartLabError
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.symbols import SymbolInfo

from .cash import idle
from .engine import Entry, Fills, Run, Settings, Trade, run
from .market import YEAR_SECONDS, Market, build_market, first_bar, whole_units
from .metrics import Metrics, buy_and_hold, compute, metric_bars
from .profiles import TraderProfile
from .signals import Signals
from .strategy import Level, RulesStrategy, Strategy


class TooFewBarsError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "too_few_bars"


def start_of(frame: BarFrame, interval: Interval, day: date | None) -> int:
    """The first bar traded (``day`` or the first bar); two bars at least must follow from it."""
    start = 0 if day is None else first_bar(frame, interval, day)
    if len(frame) - start < 2:  # noqa: PLR2004 - a return needs two bars
        raise TooFewBarsError(f"Fewer than two {interval} bars to trade from {day or 'the start'}")
    return start


def fills_of(strategy: Strategy) -> Fills | None:
    """A rules strategy's fills (C0); a Python strategy's signals fill at the next open."""
    if not isinstance(strategy, RulesStrategy):
        return None
    return Fills(
        long_entry=strategy.long.entry_fill,
        long_exit=strategy.long.exit_fill,
        short_entry=strategy.short.entry_fill,
        short_exit=strategy.short.exit_fill,
    )


def entry_of(
    strategy: Strategy, frame: BarFrame, atr: FloatArray, signals: Signals
) -> Entry | None:
    """The strategy's priced entry order on ``frame`` (``app.backtest.strategy``): the price an
    order made at each bar's close would have, by side; None for a market order. NaN where there
    is no price yet (the ATR's or the base's warm-up) or it is not above zero."""
    order = strategy.entry
    if order.kind == "market":
        return None

    def away(level: Level | None, base: FloatArray) -> FloatArray | float:
        if level is None:
            return 0.0
        return base * level.value / 100 if level.kind == "percent" else atr * level.value

    # A limit lies on the better side of its base (a buy below it), a stop on the worse one.
    better = -1 if order.kind in ("limit", "limit_on_open", "limit_on_close") else 1
    prices: list[FloatArray] = []
    limits: list[FloatArray | None] = []
    sides = ((1, signals.long_at, order.long_at), (-1, signals.short_at, order.short_at))
    for side, series, at in sides:
        if series is not None:
            base = series
        else:  # the close, or a Python strategy's base: a price field
            base = frame.close if at is None else operand_series(at, frame, ())
        price = base + side * better * away(order.offset, base)
        price = np.where(price > 0, price, np.nan)
        prices.append(price)
        limits.append(None if order.limit is None else price + side * away(order.limit, price))
    return Entry(
        order.kind,
        prices[0],
        prices[1],
        limits[0],
        limits[1],
        order.bars,
        order.time_in_force == "day",
    )


@dataclass(frozen=True, slots=True, eq=False)
class Traded:
    """A run and its metrics, with what a caller needs to read it."""

    result: Run
    metrics: Metrics
    market: Market
    max_trades: int
    years: float


def trade(
    frame: BarFrame,
    interval: Interval,
    profile: TraderProfile,
    info: SymbolInfo,
    signals: Signals,
    strategy: Strategy,
    settings: Settings,
    start: int,
    *,
    hindsight: bool = False,
    stops: FloatArray | None = None,
    decide_last: bool = False,
    bars_per_year: float | None = None,
) -> Traded:
    """``strategy``'s ``signals`` traded on ``frame`` from bar ``start`` (``stops``: an entry's own
    stop %, by the bar it fills at: B6's practice; ``decide_last``: the last close orders for the
    next open too, AG0's agent; ``bars_per_year``: a fixed one, a live account's, AG2)."""
    exits, sizing = strategy.exits, strategy.sizing
    halves = None if settings.spread is None else settings.spread.halves(info, frame.time)
    forecast = None
    if sizing.forecast == "har_rv" and settings.realized is not None:
        forecast = settings.realized.variance(info, frame, interval)
    market = build_market(
        frame,
        interval,
        profile,
        info,
        exits.atr_length,
        start,
        sizing,
        halves,
        forecast,
        auctions=settings.auction_fills,
        bars_per_year=bars_per_year,
    )
    max_trades = strategy.max_trades or profile.default_max_trades
    result = run(
        market,
        signals,
        strategy.exits,
        max_trades,
        settings,
        start,
        fills=fills_of(strategy),
        hindsight=hindsight,
        sizing=sizing,
        stops=stops,
        decide_last=decide_last,
        entry=entry_of(strategy, frame, market.atr, signals),
    )
    years = _years(frame, start)
    metrics = compute(
        result.equity,
        result.trades,
        result.in_market,
        years,
        metric_bars(settings.calc, market.bars_per_year, frame, start, info.always_open),
        settings.capital,
        settings.calc,
        result.idle,
    )
    return Traded(result, metrics, market, max_trades, years)


def plain_metrics(traded: Traded, capital: float) -> Metrics:
    """``traded``'s metrics the way they were before DEF6 (the measured bars a year, the sample
    deviation, no risk-free rate but the interest its idle cash earned, BT1): what the trials and
    the Deflated Sharpe count, whatever the run's own."""
    r = traded.result
    return compute(
        r.equity,
        r.trades,
        r.in_market,
        traded.years,
        traded.market.bars_per_year,
        capital,
        idle=r.idle,
    )


def _years(frame: BarFrame, start: int) -> float:
    return float(frame.time[-1] - frame.time[start]) / YEAR_SECONDS


def hold(
    frame: BarFrame, start: int, settings: Settings, info: SymbolInfo
) -> tuple[FloatArray, Metrics]:
    """Buy-and-hold over the bars from ``start``: bought with all the capital at the first open,
    sold at the last close, each fill at the engine's costs; its equity and metrics (one trade).
    With the auction fills, a session's official open and close where the bars carry them."""
    spread = frame.high - frame.low
    # The bar before the last; the last itself when there is one bar.
    spreads = (
        float(spread[start - 1]) if start > 0 else 0.0,
        float(spread[max(len(spread) - 2, 0)]),
    )
    measured = None if settings.spread is None else settings.spread.halves(info, frame.time)
    # The measured spread at the first open and at the last close.
    halves = (0.0, 0.0) if measured is None else (float(measured[0][start]), float(measured[1][-1]))
    opens, closes = frame.open, frame.close
    if settings.auction_fills and frame.auction is not None:
        official = frame.auction[:, OPEN_PRICE], frame.auction[:, CLOSE_PRICE]
        opens = np.where(np.isfinite(official[0]), official[0], opens)
        closes = np.where(np.isfinite(official[1]), official[1], closes)
        halves = (
            0.0 if np.isfinite(official[0][start]) else halves[0],
            0.0 if np.isfinite(official[1][-1]) else halves[1],
        )
    grown = idle(frame.time, start, settings.calc)
    equity, units, buy, sell = buy_and_hold(
        opens[start:],
        closes[start:],
        settings,
        whole_units=whole_units(info),
        spreads=spreads,
        halves=halves,
        idle=grown,
    )
    pnl = float(equity[-1] - settings.capital)
    held = Trade(
        side=1,
        entry_index=start,
        entry_price=buy,
        exit_index=len(frame) - 1,
        exit_price=sell,
        reason="end",
        bars=len(frame) - start,
        pnl=pnl,
        ret=pnl / (units * buy) if units > 0 else 0.0,  # as the engine's: over the traded value
        r_multiple=None,
        mae=float(frame.low[start:].min() / frame.open[start] - 1),
        mfe=float(frame.high[start:].max() / frame.open[start] - 1),
    )
    in_market = np.ones(len(equity), dtype=np.bool_)
    years = _years(frame, start)
    per_year = (len(frame) - start - 1) / years if years > 0 else float("nan")  # as build_market
    per_year = metric_bars(settings.calc, per_year, frame, start, info.always_open)
    metrics = compute(
        equity, [held], in_market, years, per_year, settings.capital, settings.calc, grown
    )
    return equity, metrics
