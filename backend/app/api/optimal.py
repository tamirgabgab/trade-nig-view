"""``/api/sectors/portfolio`` (QB2a, ADR 0143): a group's covariance, its six portfolios (1/N,
minimum variance, the mean-variance optimum, tangency, ERC, HRP) with their weights, their
in-sample point against the efficient frontier, their record walked forward against 1/N, and
each one's VaR and ES with each holding's part. The math is ``app.analysis.optimal``.

The set is the Correlation tab's: the sector ETFs with the market (and, on request, the other
markets' indices), or one group's benchmark with its members. Daily bars from the cache only
(``app.api.sectors.Daily``); a set across markets is on weekly returns.

A group whose benchmark is an index (TA35: its price only) is its members alone: they earn their
dividends and the index does not (QB-D17). A set that mixes currencies is in dollars: each bar of a
shekel series divided by the app's rate (DEF5) last published before its day (QB-D22, as LP7's
pairs, ``app.data.pairs.in_dollars``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Annotated, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.analysis import constrained, covariance, etf_lab, frontier, optimal, portfolio_risk
from app.analysis.covariance import Estimator, Grid
from app.api.deps import get_backfill, get_bar_service, get_universe
from app.api.sectors import TAIL, Daily, GroupName, Named, correlation_set
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.pairs import Rate, in_dollars
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.errors import ChartLabError
from app.indicators import hv
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, ts_to_date
from app.models.symbols import SymbolInfo
from app.planner.data import usd_ils

if TYPE_CHECKING:
    from collections.abc import Callable

    from app.macro.service import MacroService
    from app.settings_live import LiveSettings

router = APIRouter(tags=["sectors"])


#: The short legs' borrow in the labs, a year (QB-D21, as the leaderboard's shorts).
LAB_BORROW = 0.01


def lab_cost(request: Request) -> float:
    """A side's cost in the labs (QB-D21): Settings > Backtests' commission and slippage, a
    fraction of the value traded."""
    b = cast("LiveSettings", request.app.state.live).get().backtests
    return b.cost_pct / 100 + b.slippage_bps / 10_000


def beats(sharpe: float, other: float) -> bool | None:
    """Whether ``sharpe`` is above ``other``; None when either is not a number (QB-D24: "Not
    enough data", not "Does not beat")."""
    return bool(sharpe > other) if math.isfinite(sharpe) and math.isfinite(other) else None


class PortfolioRecord(BaseModel):
    mean: float | None = Field(description="Its return a year, a fraction")
    vol: float | None = Field(description="Its volatility a year, a fraction")
    sharpe: float | None = Field(description="Mean over volatility (no risk-free rate)")


class PortfolioWalk(PortfolioRecord):
    periods: int = Field(description="Out-of-sample returns behind it")
    undefined: int = Field(description="Estimates where it was not defined: held in cash")
    beats_equal: bool | None = Field(description="Its Sharpe ratio above 1/N's; null for 1/N")


class PortfolioTail(BaseModel):
    var: float = Field(description="A period's loss at the level, a fraction of the portfolio")
    es: float
    component: list[float] = Field(description="Each holding's part of the VaR: sums to it")
    component_es: list[float] = Field(description="Each holding's part of the ES: sums to it")


class PortfolioPoint(BaseModel):
    name: optimal.Name
    weights: list[float] | None = Field(description="By symbol, summing to 1; null: undefined")
    in_sample: PortfolioRecord | None
    walked: PortfolioWalk | None = Field(description="Null without one full window and more")
    normal: PortfolioTail | None
    historical: PortfolioTail | None = Field(description="Filtered historical simulation")


class ConstrainedWalk(PortfolioRecord):
    """Walked forward net of costs, held a month as the weights drift."""

    turnover: float = Field(description="Traded a year, sum |w - held|, a fraction of the book")
    cost: float = Field(description="Paid a year, a fraction of the equity")
    ruined: bool = Field(default=False, description="Its value reached zero: -100%, flat after")
    beats_equal: bool | None = Field(description="Its Sharpe ratio above 1/N's here; null: 1/N")


class ConstrainedPoint(BaseModel):
    """A portfolio under constraints (QB2b, ADR 0145)."""

    name: etf_lab.Method
    weights: list[float] = Field(description="By symbol, summing to 1")
    in_sample: PortfolioRecord
    holdings: float = Field(description="The effective number of holdings 1/sum w^2")
    walked: ConstrainedWalk | None = Field(
        description="Null without a full window and more, and for MAD (the ETF tab's grid)"
    )


class PortfolioResponse(BaseModel):
    symbols: list[Named]
    grid: Grid = Field(description="Weekly when the set mixes markets")
    periods: int = Field(description="Returns in the window used")
    as_of: date | None
    estimator: Estimator
    shrinkage: float | None = Field(description="Ledoit-Wolf's delta (the hybrid's too)")
    condition: float | None = Field(description="The covariance's condition number")
    ill_conditioned: bool = Field(description="Above 10,000: the optimal weights are unstable")
    mean: optimal.Mean
    mean_shrinkage: float | None = Field(description="Bayes-Stein's phi; null: the sample mean")
    frontier_mean: list[float] = Field(description="The efficient branch, a year")
    frontier_vol: list[float]
    sharpe_max: float | None = Field(description="Tangency's in-sample Sharpe ratio a year")
    sharpe_unbiased: float | None = Field(
        description="Kan and Zhou's unbiased value of the same; null when it is below zero"
    )
    level: float
    points: list[PortfolioPoint]
    constrained: list[ConstrainedPoint] = Field(
        description="QB2b: 1/N and the portfolios under constraints, walked net of costs"
    )
    cost: float = Field(
        description="A side's cost on each trade's value, a fraction (Settings > Backtests' "
        "commission and slippage)"
    )
    borrow: float = Field(default=LAB_BORROW, description="The short legs' borrow, a year")
    survivorship: bool = Field(description="Today's members only: the past looks better")
    note: str | None = Field(description="Why there are no points")
    missing: list[str]
    failed: list[str]


def finite(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def record_of(mean: float, vol: float) -> PortfolioRecord:
    sharpe = finite(mean / vol) if vol > 0 else None
    return PortfolioRecord(mean=finite(mean), vol=finite(vol), sharpe=sharpe)


def _tail(r: portfolio_risk.Risk) -> PortfolioTail:
    return PortfolioTail(
        var=r.var, es=r.es, component=r.component.tolist(), component_es=r.component_es.tolist()
    )


@dataclass(frozen=True, slots=True)
class Prepared:
    """A set's common returns (a gap left out), each symbol's Yang-Zhang volatility at each
    return's close (daily grid only; NaN elsewhere), the last common day, and the window in
    periods."""

    returns: FloatArray
    ends: IntArray
    sigma: FloatArray
    last_day: int
    per_year: int
    span: int


#: The note when a walk window's covariance is singular: a symbol that did not move over it (a
#: long suspension, stale prices) or two that move as one (QB9's review).
NO_MOVE_IN_A_WINDOW = (
    "A window of the walk has a singular covariance: a symbol did not move over it (a suspension"
    " or stale prices), or two symbols move as one"
)


def in_one_currency(
    held: list[tuple[SymbolInfo, BarFrame]], rate_of: Callable[[], Rate]
) -> list[tuple[SymbolInfo, BarFrame]] | str:
    """``held`` in dollars when it mixes currencies (QB-D22), or why it cannot be (the note).
    shortcut: the one rate is shekels per dollar (the universe's only other currency); a third
    currency needs its own rate."""
    if len({i.currency for i, _ in held}) < 2:  # noqa: PLR2004 - one currency: as it is
        return held
    try:
        rate = rate_of()
    except ChartLabError:
        return "No shekels-per-dollar rate here to put the set in dollars"
    return [
        (i, f if i.currency == "USD" else in_dollars(f, f.time // SECONDS_PER_DAY, rate))
        for i, f in held
    ]


def cached_rate(request: Request, service: BarService, universe: Universe) -> Rate:
    """The app's one shekels-per-dollar rate (DEF5, Settings > Market data's source), its bars
    from the cache only, never a download (as Settings > Data's rate)."""
    source = cast("LiveSettings", request.app.state.live).get().market_data.fx_source
    macro = cast("MacroService", request.app.state.macro_service)
    fx = usd_ils(service.cache_only(), macro, universe, source)
    return Rate(fx.days, fx.values)


def prepare(held: list[tuple[SymbolInfo, BarFrame]], kind: Grid, window: int) -> Prepared | str:
    """The set's returns on its grid, or why there are none (the note)."""
    n = len(held)
    if n < 2:  # noqa: PLR2004 - a portfolio of one is no choice
        return "A portfolio needs two symbols with daily bars"
    days = [f.time // SECONDS_PER_DAY for _, f in held]
    periods, prices = covariance.grid(days, [f.adj_close for _, f in held], kind)
    returns = covariance.simple_returns(prices)
    keep = np.isfinite(returns).all(axis=1)  # a return over a bad price is left out, as a gap
    returns, ends = returns[keep], periods[1:][keep]
    per_year = covariance.PERIODS_A_YEAR[kind]
    span = window if kind == "daily" else max(window // covariance.DAYS_A_WEEK, 1)
    t = min(span, len(returns))
    if t < max(n + 3, 20):  # T > N + 2: Bayes-Stein's and Kan and Zhou's least
        return f"Too few common {kind} returns: {t} in the window for {n} symbols"
    flat = [i.symbol for (i, _), sd in zip(held, returns[-t:].std(axis=0), strict=True) if sd <= 0]
    if flat:
        return f"No move in the window: {', '.join(flat)}"
    # Each symbol's Yang-Zhang volatility a day at each return's close (the hybrid's D). A week's
    # close is not one bar's: on the weekly grid, and where it is not known yet, the window's
    # close-to-close volatility stands in (``covariance.estimate``).
    sigma = np.full(returns.shape, np.nan)
    if kind == "daily":
        for j, ((_, f), d) in enumerate(zip(held, days, strict=True)):
            yz = hv.rolling_variance(f, "yang_zhang", window)
            sigma[:, j] = np.sqrt(yz[np.searchsorted(d, ends)])
    # The last common day: on the weekly grid, the earliest of the symbols' last days that week.
    last_day = (
        int(ends[-1])
        if kind == "daily"
        else min(
            int(d[np.searchsorted(covariance.week_of(d), ends[-1], "right") - 1]) for d in days
        )
    )
    return Prepared(returns, ends, sigma, last_day, per_year, span)


@router.get("/sectors/portfolio", response_model=PortfolioResponse)
def get_portfolio(
    request: Request,
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    group: GroupName = None,
    tel_aviv: Annotated[bool, Query(description="Add the other markets' indices")] = False,
    window: Annotated[int, Query(ge=60, le=1000)] = covariance.WINDOW,
    estimator: Estimator = "ledoit_wolf",
    ewma_lambda: Annotated[float, Query(ge=0.5, le=0.999)] = covariance.EWMA_LAMBDA,
    risk_aversion: Annotated[float, Query(ge=0.1, le=100)] = 3.0,
    mean: optimal.Mean = "bayes_stein",
    level: Annotated[float, Query(gt=0.5, lt=1)] = 0.95,
    cap: Annotated[float, Query(gt=0, le=1)] = etf_lab.DEFAULTS.cap,
    l1_limit: Annotated[float, Query(ge=1, le=5)] = etf_lab.DEFAULTS.delta,
    l2: Annotated[float, Query(ge=0, le=100)] = etf_lab.DEFAULTS.eta,
    turnover_cost: Annotated[float, Query(ge=0, le=100)] = etf_lab.DEFAULTS.tau,
) -> PortfolioResponse:
    """The set's six portfolios (module docstring) as of its last common day."""
    daily = Daily(service, queue, TAIL)
    infos = correlation_set(universe, group, tel_aviv)
    if group is not None:  # QB-D17: an index's price only beside members earning their dividends
        infos = [i for i in infos if i.type != "index"]
    held = [(i, f) for i in infos if (f := daily.get(i)) is not None]
    dollars = in_one_currency(held, lambda: cached_rate(request, service, universe))
    kind: Grid = "weekly" if len({calendar_for(i) for i, _ in held}) > 1 else "daily"
    answer = PortfolioResponse(
        symbols=[Named(symbol=i.symbol, display=i.display) for i, _ in held],
        grid=kind,
        periods=0,
        as_of=None,
        estimator=estimator,
        shrinkage=None,
        condition=None,
        ill_conditioned=False,
        mean=mean,
        mean_shrinkage=None,
        frontier_mean=[],
        frontier_vol=[],
        sharpe_max=None,
        sharpe_unbiased=None,
        level=level,
        points=[],
        constrained=[],
        cost=lab_cost(request),
        survivorship=group is not None,
        note=None,
        missing=daily.missing,
        failed=daily.failed,
    )
    ready = dollars if isinstance(dollars, str) else prepare(dollars, kind, window)
    if isinstance(ready, str):
        answer.note = ready
        return answer
    returns, sigma, last_day, per_year, span = (
        ready.returns,
        ready.sigma,
        ready.last_day,
        ready.per_year,
        ready.span,
    )
    x = optimal.Inputs(
        [i.symbol for i, _ in held], estimator, ewma_lambda, risk_aversion, mean, sigma
    )
    recent = returns[-span:]
    last = len(returns) - 1
    fitted = optimal.fit(recent, last, x)
    try:
        walked = optimal.walk_forward(returns, span, optimal.HOLD[kind], per_year, x)
    except np.linalg.LinAlgError:
        answer.note = NO_MOVE_IN_A_WINDOW
        return answer
    scenario = portfolio_risk.scenarios(recent, ewma_lambda)
    cov, mu = fitted.cov.cov, fitted.mu
    answer.periods, answer.as_of = len(recent), ts_to_date(last_day * SECONDS_PER_DAY)
    answer.shrinkage, answer.condition = fitted.cov.shrinkage, finite(fitted.cov.condition)
    answer.ill_conditioned = fitted.cov.ill_conditioned
    answer.mean_shrinkage = fitted.shrinkage
    _frontier(answer, fitted, len(recent), per_year)
    equal = math.nan if walked is None else walked["equal"].sharpe
    for name in optimal.NAMES:
        rec = None if walked is None else walked[name]
        w = fitted.weights[name]
        point = _point(name, w, mu, cov, per_year)
        if w is not None:
            point.normal = _tail(portfolio_risk.normal(w, mu, cov, level))
            point.historical = _tail(portfolio_risk.historical(w, scenario, level))
        if rec is not None:
            point.walked = PortfolioWalk(
                mean=finite(rec.mean),
                vol=finite(rec.vol),
                sharpe=finite(rec.sharpe),
                periods=rec.periods,
                undefined=rec.undefined,
                beats_equal=None if name == "equal" else beats(rec.sharpe, equal),
            )
        answer.points.append(point)
    limits = etf_lab.Limits(cap, l1_limit, l2, turnover_cost)
    try:
        _constrained(answer, returns, span, optimal.HOLD[kind], per_year, x, limits)
    except np.linalg.LinAlgError:
        answer.points, answer.constrained, answer.note = [], [], NO_MOVE_IN_A_WINDOW
    return answer


def _constrained(
    answer: PortfolioResponse,
    returns: FloatArray,
    span: int,
    hold: int,
    per_year: int,
    x: optimal.Inputs,
    limits: etf_lab.Limits,
) -> None:
    """1/N and the constrained portfolios (``etf_lab.CONSTRAINED``) in sample and walked forward
    net of costs (MAD in sample only: its walk is the ETF tab's grid run, too slow for here)."""
    recent = returns[-span:]
    fitted = etf_lab.moments(recent, len(returns) - 1, x)
    walking: list[etf_lab.Method] = [m for m in etf_lab.CONSTRAINED if m != "mad"]
    walked = (
        etf_lab.walk(
            returns, walking, span, hold, span, per_year, x, limits, answer.cost, None, LAB_BORROW
        )
        if len(returns) > span
        else {}
    )
    equal = walked["equal"].sharpe if "equal" in walked else math.nan
    for m in etf_lab.CONSTRAINED:
        w = etf_lab.weights(m, recent, fitted, limits, x.risk_aversion, None)
        if w is None:  # only the style replica, which needs an ETF
            continue
        rec = walked.get(m)
        answer.constrained.append(
            ConstrainedPoint(
                name=m,
                weights=w.tolist(),
                in_sample=record_of(
                    float(fitted.mu @ w) * per_year,
                    math.sqrt(float(w @ fitted.cov @ w) * per_year),
                ),
                holdings=constrained.effective_count(w),
                walked=None
                if rec is None
                else ConstrainedWalk(
                    mean=finite(rec.mean),
                    vol=finite(rec.vol),
                    sharpe=finite(rec.sharpe),
                    turnover=rec.turnover,
                    cost=rec.cost,
                    ruined=rec.ruined,
                    beats_equal=None if m == "equal" else beats(rec.sharpe, equal),
                ),
            )
        )


def _frontier(answer: PortfolioResponse, fitted: optimal.Fitted, t: int, per_year: int) -> None:
    """The efficient branch up to the highest mean of a point or a symbol, and tangency's
    in-sample Sharpe ratio with Kan and Zhou's unbiased value, each a year."""
    s, mu = fitted.scalars, fitted.mu
    tops = [float(mu @ w) for w in fitted.weights.values() if w is not None]
    m, sd = frontier.frontier(s, max([*tops, float(mu.max())]))
    answer.frontier_mean = (m * per_year).tolist()
    answer.frontier_vol = (sd * math.sqrt(per_year)).tolist()
    if s.b > 0:
        answer.sharpe_max = math.sqrt(s.c * per_year)
        u = frontier.unbiased(s.c, len(mu), t)
        answer.sharpe_unbiased = math.sqrt(u * per_year) if u >= 0 else None


def _point(
    name: optimal.Name, w: FloatArray | None, mu: FloatArray, cov: FloatArray, per_year: int
) -> PortfolioPoint:
    """Its weights and in-sample point (its tails and record: the caller's)."""
    point = PortfolioPoint(
        name=name, weights=None, in_sample=None, walked=None, normal=None, historical=None
    )
    if w is not None:
        point.weights = w.tolist()
        point.in_sample = record_of(
            float(mu @ w) * per_year, math.sqrt(float(w @ cov @ w) * per_year)
        )
    return point
