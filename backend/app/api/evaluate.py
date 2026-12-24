"""``/api/evaluate`` - the Evaluate section: luck against skill (B4, ADR 0047).

* ``/evaluate/numbers``: the numbers of a strategy a sweep may move (C2's variations' own).
* ``/evaluate/sweep``: one or two numbers over a grid (``MAX_SWEEP`` points at most), every point
  run on the same bars: each point's metrics, the best by the chosen metric, its neighbours' mean,
  the probability of backtest overfitting (CSCV) and the best point's Deflated Sharpe.
* ``/evaluate/walk-forward``: windows by time. In each, the point with the best metric over the
  ``in_sample_years`` before it (every year before it, anchored) trades the next
  ``out_of_sample_years``, from the equity the windows before it left; a position still open at a
  window's end closes there. The out-of-sample windows stitched, against buy-and-hold from the
  first of them; the efficiency (their annual return over the chosen points' mean in-sample one)
  and the Deflated Sharpe.
* ``/evaluate/luck``: the run's trades and its bar returns bootstrapped, its Probabilistic Sharpe
  against 0 and its Deflated Sharpe.

Every point of a sweep, and of each walk-forward window, counts among the trials of the rules on
the symbol (``app.api.trials``); the point a sweep or a walk-forward chose is saved as an idea.
"""

from __future__ import annotations

import itertools
import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from http import HTTPStatus
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api import trials as tr
from app.api.backtest import WholeHistoryRequest, engine_settings, require_forecast
from app.api.deps import (
    get_bar_service,
    get_ideas,
    get_memory,
    get_python_strategies,
    get_spread_profiles,
    get_trials,
)
from app.api.family import FamilyParams, FamilyTests, family
from app.api.ideas import Idea, IdeaOut, Outcome, Split, day_of, save, why
from app.api.strategies import HISTORY_LIMIT, Evaluated, Times, bar_times, evaluate, signals_of
from app.backtest import evaluation as stats
from app.backtest.cash import idle
from app.backtest.engine import Trade
from app.backtest.holdout import MIN_TRADES, annual_return, decided, pct
from app.backtest.market import YEAR_SECONDS
from app.backtest.metrics import (
    Metrics,
    bar_returns,
    compute,
    excess_returns,
    metric_bars,
    span_years,
)
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.backtest.research import moved, numbers, with_number
from app.backtest.runs import TooFewBarsError, Traded, hold, plain_metrics, start_of, trade
from app.backtest.signals import Signals, bar_days, session_opening
from app.backtest.strategy import Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.errors import ChartLabError
from app.models.bars import FloatArray, IntArray, Interval
from app.models.calc import DRAWS, SEED, Calc, Draws, Seed
from app.storage.documents import DocumentStore

router = APIRouter(tags=["evaluate"])

MAX_SWEEP = 400
MAX_WALK = 100
MAX_WINDOWS = 200
#: A walk-forward without axes moves the first two numbers (not the trade cap) by these.
WALK_STEPS = (-0.5, -0.25, 0.0, 0.25, 0.5)
#: Below this Deflated Sharpe, the best of the trials may be luck.
CONFIDENT = 0.95

Metric = Literal["sharpe", "cagr", "calmar", "net_profit"]
_LABELS: dict[Metric, str] = {
    "sharpe": "Sharpe",
    "cagr": "net annual return",
    "calmar": "Calmar",
    "net_profit": "net profit",
}


class EvaluationError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_evaluation"


def score(m: Metrics, metric: Metric) -> float:
    """The metric to maximise; an undefined one is -inf (a CAGR beyond any number +inf)."""
    if metric == "cagr":
        return annual_return(m)
    value: float | None = getattr(m, metric)
    return -math.inf if value is None else value


# --- The numbers and the grid ---------------------------------------------------------------------


class NumbersRequest(BaseModel):
    strategy: Strategy


class NumberOut(BaseModel):
    path: list[str | int] = Field(description="Where it is in the strategy's JSON")
    what: str
    base: float
    integer: bool
    min: float | None
    max: float | None


def _numbers(strategy: Strategy, files: PythonStrategies) -> list[NumberOut]:
    cap = PROFILES[strategy.profile].default_max_trades
    return [
        NumberOut(path=list(path), what=what, base=base, integer=integer, min=low, max=high)
        for what, base, integer, low, high, path in numbers(
            strategy, cap, tr.params_of(strategy, files)
        )
    ]


@router.post("/evaluate/numbers", response_model=list[NumberOut])
def strategy_numbers(
    body: NumbersRequest, files: Annotated[PythonStrategies, Depends(get_python_strategies)]
) -> list[NumberOut]:
    """The numbers of the strategy a sweep or a walk-forward may move."""
    return _numbers(body.strategy, files)


class Axis(BaseModel):
    path: list[str | int] = Field(min_length=1, max_length=8, description="/evaluate/numbers'")
    min: float
    max: float
    step: float = Field(gt=0)


class AxisOut(BaseModel):
    what: str
    path: list[str | int]
    base: float
    integer: bool
    values: list[float]


def _axes(axes: Sequence[Axis], known: Sequence[NumberOut], limit: int) -> list[AxisOut]:
    """Each axis's values, from its min by its step to its max; at most ``limit`` points."""
    out: list[AxisOut] = []
    for axis in axes:
        n = next((k for k in known if k.path == axis.path), None)
        if n is None:
            raise EvaluationError(f"No number of the strategy at {axis.path}")
        if any(a.path == n.path for a in out):
            raise EvaluationError(f"{n.what}: on both axes")
        lo, hi = -math.inf if n.min is None else n.min, math.inf if n.max is None else n.max
        if not lo <= axis.min <= axis.max <= hi:
            raise EvaluationError(f"{n.what}: from {axis.min:g} to {axis.max:g}, in {lo:g}..{hi:g}")
        steps = (axis.max - axis.min) / axis.step + 1e-9  # inf for a step too small for a float
        if steps >= limit:
            raise EvaluationError(f"{n.what}: {steps + 1:.4g} values, {limit} points at most")
        count = math.floor(steps) + 1
        values = [round(axis.min + k * axis.step, 12) for k in range(count)]
        if n.integer:
            values = sorted({float(round(v)) for v in values})
        out.append(AxisOut(what=n.what, path=n.path, base=n.base, integer=n.integer, values=values))
    points = math.prod(len(a.values) for a in out)
    if points > limit:
        raise EvaluationError(f"{points} points: {limit} at most")
    return out


def _default_axes(known: Sequence[NumberOut]) -> list[AxisOut]:
    """The first two numbers that ``WALK_STEPS`` move (not the trade cap), each moved by them."""
    out: list[AxisOut] = []
    for n in known:
        values = sorted({moved(n.base, s, n.integer, n.min, n.max) for s in WALK_STEPS})
        if n.path != ["max_trades"] and len(values) > 1 and len(out) < 2:  # noqa: PLR2004
            out.append(
                AxisOut(what=n.what, path=n.path, base=n.base, integer=n.integer, values=values)
            )
    return out


@dataclass(frozen=True, slots=True, eq=False)
class _Point:
    values: list[float]
    strategy: Strategy
    signals: Signals | None  # None: it cannot run (``error``)
    error: str | None = None


def _points(
    base: Strategy, axes: Sequence[AxisOut], ev: Evaluated, files: PythonStrategies
) -> list[_Point]:
    """Every point of the grid (the first axis outer) with its signals on the run's bars."""
    out: list[_Point] = []
    for values in itertools.product(*(a.values for a in axes)):
        try:
            strategy = base
            for a, v in zip(axes, values, strict=True):
                strategy = with_number(strategy, a.path, v, a.integer)
            out.append(_Point(list(values), strategy, signals_of(strategy, ev.source, files)))
        except (ChartLabError, ValueError) as e:
            out.append(_Point(list(values), base, None, why(e)))
    return out


def _point_text(axes: Sequence[AxisOut], values: Sequence[float]) -> str:
    parts = [f"{a.what} {v:g} (was {a.base:g})" for a, v in zip(axes, values, strict=True)]
    return "; ".join(parts) or "the strategy as it is"


# --- Sweep ----------------------------------------------------------------------------------------


class SweepRequest(WholeHistoryRequest):
    axes: list[Axis] = Field(min_length=1, max_length=2)
    metric: Metric = "sharpe"
    name: str = Field(default="Strategy", min_length=1, max_length=60, description="For its idea")
    family: FamilyParams = Field(
        default_factory=FamilyParams, description="The tests on its points (QB3)"
    )


class Cell(BaseModel):
    values: list[float] = Field(description="One an axis")
    metrics: Metrics | None = Field(description="Null: this point cannot run (`error`)")
    error: str | None


class SweepResponse(BaseModel):
    symbol: str
    interval: Interval
    history_limit: int = Field(description="The newest decision bars the run saw (DEF5)")
    calc: Calc = Field(description="How its metrics were annualised and measured (DEF6)")
    first: date
    last: date
    bars: int
    metric: Metric
    axes: list[AxisOut]
    cells: list[Cell] = Field(description="The first axis's values outer, the second's inner")
    best: int | None = Field(
        description="The cell with the best metric; null: none ran, or none has the metric"
    )
    neighbors: float | None = Field(description="The best cell's neighbours' mean metric")
    pbo: float | None = Field(description="Probability of backtest overfitting (CSCV)")
    buy_and_hold: Metrics
    trials: int = Field(description="Configurations of these rules tried on this symbol")
    deflated_sharpe: float | None = Field(description="The best cell's, among the trials")
    idea: IdeaOut | None = Field(description="The best cell, saved as an idea")
    family: FamilyTests | None = Field(
        default=None,
        description="The points against buy-and-hold on the same bars, one row a cell (QB3); "
        "null: under 30 bars or no point ran",
    )


def _neighbors(best: int, shape: tuple[int, int], scores: Sequence[float]) -> float | None:
    """The mean metric of the cells next to ``best`` on the grid (the defined ones)."""
    rows, cols = shape
    i, j = divmod(best, cols)
    near = [(i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)]
    values = [scores[a * cols + b] for a, b in near if 0 <= a < rows and 0 <= b < cols]
    finite = [v for v in values if math.isfinite(v)]
    return statistics.fmean(finite) if finite else None


def sweep_warnings(
    points: int, dsr: float | None, trials: int, pbo: float | None, best: float, near: float | None
) -> list[str]:
    """What to know before trusting a sweep's best point (a fixed template)."""
    out = [f"All {points} points ran on the same bars, none held out: run a walk-forward."]
    if dsr is not None and dsr < CONFIDENT:
        out.append(
            f"Its Deflated Sharpe is {pct(dsr)} after {trials} trials of these rules on this "
            "symbol: the best of so many may be luck."
        )
    if pbo is not None and pbo > 0.5:  # noqa: PLR2004 - a coin
        out.append(
            f"PBO {pct(pbo)}: in that share of the splits of the bars in two, the best point of "
            "one half did no better than the median in the other."
        )
    if near is not None and 0 < best < math.inf and near < best / 2:
        out.append("Its neighbours on the grid did less than half as well: a peak, not a plateau.")
    return out


def _family(
    runs: Sequence[Traded | None], held: FloatArray, capital: float, body: SweepRequest
) -> FamilyTests | None:
    """The points that ran against buy-and-hold on the same bars (QB3), one row a cell."""
    ran = [t for t in runs if t is not None]
    if not ran:
        return None
    excess = np.column_stack([bar_returns(t.result.equity, capital) - held for t in ran])
    alive = [t is not None for t in runs]
    return family(excess, body.family, ran[0].market.bars_per_year, "buy_and_hold", alive)


@router.post("/evaluate/sweep", response_model=SweepResponse)
def sweep(
    body: SweepRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    ideas: Annotated[DocumentStore, Depends(get_ideas)],
    memory: Annotated[float, Depends(get_memory)],
) -> SweepResponse:
    """Every point of the grid on the run's bars (module docstring); seconds."""
    ev = evaluate(body, service, files)
    frame, info, interval = ev.bars.frame, ev.bars.symbol, ev.interval
    start = start_of(frame, interval, body.start)
    settings = engine_settings(body.settings, ev.profile, profiles, service)
    require_forecast(settings, body.strategy, info, frame, interval)
    axes = _axes(body.axes, _numbers(body.strategy, files), MAX_SWEEP)
    count = math.prod(len(a.values) for a in axes)
    need = count * len(frame) * 70  # the points' runs and returns (tracemalloc, V4-7)
    if need > memory:
        raise EvaluationError(
            f"{count} points on {len(frame):,} bars need about {need / 1e9:.2g} GB of memory, "
            f"{memory / 1e9:g} GB at most: fewer points or a shorter history"
        )
    points = _points(body.strategy, axes, ev, files)
    runs: list[Traded | None] = []
    cells: list[Cell] = []
    for p in points:
        t, error = None, p.error
        if p.signals is not None:
            try:
                t = trade(frame, interval, ev.profile, info, p.signals, p.strategy, settings, start)
            except (ChartLabError, ValueError) as e:
                error = why(e)
        runs.append(t)
        cells.append(Cell(values=p.values, metrics=None if t is None else t.metrics, error=error))
    python = tr.params_of(body.strategy, files)
    ran = [i for i, t in enumerate(runs) if t is not None]
    sharpes = {
        tr.config(p.strategy, interval, python)[1]: plain_metrics(t, settings.capital).sharpe or 0.0
        for p, t in zip(points, runs, strict=True)
        if t is not None
    }
    structure = tr.config(body.strategy, interval, python)[0]
    tried = tr.record(trials, structure, info.symbol, sharpes)
    scores = [-math.inf if t is None else score(t.metrics, body.metric) for t in runs]
    # No best when no point has the metric (a run that never traded): no idea saved (V1a-12).
    best = max(ran, key=lambda i: scores[i]) if any(scores[i] > -math.inf for i in ran) else None
    shape = (len(axes[0].values), len(axes[1].values) if len(axes) > 1 else 1)
    near = None if best is None else _neighbors(best, shape, scores)
    pbo = None
    # Points that traded alike are one configuration to CSCV.
    matrix = (
        np.unique(
            np.column_stack(
                [
                    excess_returns(t.result.equity, settings.capital, t.result.idle)
                    for t in runs
                    if t
                ]
            ),
            axis=1,
        )
        if ran
        else np.empty((0, 0))
    )
    if matrix.shape[1] > 1 and len(frame) - start >= 4 * stats.BLOCKS:  # some bars a block
        pbo = stats.pbo(matrix)[0]
    held_equity, held = hold(frame, start, settings, info)
    tested = _family(runs, bar_returns(held_equity, settings.capital), settings.capital, body)
    days = bar_days(frame, interval)
    first, last = day_of(int(days[start])), day_of(int(days[-1]))
    dsr, idea = None, None
    if best is not None:
        t, p = runs[best], points[best]
        assert t is not None  # noqa: S101 - ``ran``
        dsr = tr.deflated(
            t.result.equity, settings.capital, tried, t.market.bars_per_year, t.result.idle
        )
        metric = _LABELS[body.metric]
        idea = save(
            ideas,
            Idea(
                goal=f"Sweep of {' x '.join(a.what for a in axes)}",
                symbol=info.symbol,
                interval=interval,
                settings=body.settings,
                split=None,
                name=f"{body.name}, swept"[:60],
                summary=_point_text(axes, p.values),
                why=f"The best {metric} of the {len(ran)} points that ran, on {first} to {last}.",
                risks=[],
                strategy=p.strategy,
                error=None,
                in_sample=Outcome(strategy=t.metrics, buy_and_hold=held),
                out_of_sample=None,
                warnings=sweep_warnings(len(ran), dsr, tried.count, pbo, scores[best], near),
                model="",
                source="sweep",
                first=first,
                last=last,
                trials=tried.count,
                deflated_sharpe=dsr,
            ),
        )
    return SweepResponse(
        symbol=info.symbol,
        interval=interval,
        history_limit=body.history_limit or HISTORY_LIMIT,
        calc=body.settings.calc,
        first=first,
        last=last,
        bars=len(frame) - start,
        metric=body.metric,
        axes=axes,
        cells=cells,
        best=best,
        neighbors=near,
        pbo=pbo,
        buy_and_hold=held,
        trials=tried.count,
        deflated_sharpe=dsr,
        idea=idea,
        family=tested,
    )


# --- Walk-forward ---------------------------------------------------------------------------------


class WalkRequest(WholeHistoryRequest):
    axes: list[Axis] = Field(
        default_factory=list[Axis],
        max_length=2,
        description="Empty: the first two numbers (not the trade cap) moved by -50% to +50%",
    )
    metric: Metric = "sharpe"
    in_sample_years: float = Field(default=3, ge=0.25, le=50)
    out_of_sample_years: float = Field(default=1, ge=0.1, le=20)
    anchored: bool = Field(default=False, description="Every in-sample span starts at the start")
    name: str = Field(default="Strategy", min_length=1, max_length=60, description="For its idea")


class Window(BaseModel):
    in_sample_first: date
    first: date = Field(description="Its first out-of-sample bar's day")
    last: date
    values: list[float] = Field(description="The point chosen in sample, one value an axis")
    in_sample: Metrics = Field(description="The chosen point's, from the capital")
    out_of_sample: Metrics | None = Field(
        description="From the equity the windows before it left; null: nothing left after a ruin"
    )
    buy_and_hold: Metrics = Field(description="Over its out-of-sample bars, from the capital")


class WalkResponse(BaseModel):
    symbol: str
    interval: Interval
    history_limit: int = Field(description="The newest decision bars the run saw (DEF5)")
    calc: Calc = Field(description="How its metrics were annualised and measured (DEF6)")
    metric: Metric
    anchored: bool
    axes: list[AxisOut]
    points: int = Field(description="Points tried in each window")
    windows: list[Window]
    strategy: Metrics = Field(description="The out-of-sample windows stitched")
    buy_and_hold: Metrics = Field(description="From the first out-of-sample bar")
    efficiency: float | None = Field(
        description="Out-of-sample annual return over the chosen points' mean in-sample one"
    )
    trials: int = Field(description="Configurations of these rules tried on this symbol")
    deflated_sharpe: float | None
    time: Times
    equity: list[float]
    buy_and_hold_equity: list[float]
    idea: IdeaOut = Field(description="The last window's point, saved as an idea")


def windows(
    times: IntArray,
    start: int,
    inside: float,
    outside: float,
    anchored: bool,
    session: IntArray | None = None,
) -> list[tuple[int, int, int]]:
    """(in-sample start, out-of-sample start, end) bar indexes of each window, by time: the
    out-of-sample spans follow each other from ``inside`` years after bar ``start``, two bars at
    least each (a shorter one joins the one before it), the last up to the last bar. With
    intraday ``session`` days, an out-of-sample span starts on a session's first bar."""
    t0, n = float(times[start]), len(times)
    splits: list[tuple[float, int]] = []  # (the split's time, its first bar)
    for k in itertools.count():
        at = t0 + (inside + k * outside) * YEAR_SECONDS
        begin = session_opening(session, int(np.searchsorted(times, at)))
        if begin > n - 2:
            break
        if not splits or begin >= splits[-1][1] + 2:
            splits.append((at, begin))
        if len(splits) > MAX_WINDOWS:
            raise EvaluationError(f"More than {MAX_WINDOWS} windows: lengthen the out-of-sample")
    if not splits or splits[0][1] - start < 2:  # noqa: PLR2004
        raise TooFewBarsError(
            f"Fewer bars than {inside:g} years in sample and two out of sample, from the start"
        )
    ends = [b for _, b in splits[1:]] + [n]
    return [
        (
            start
            if anchored
            # two bars at least, after a gap in the bars too
            else min(
                max(int(np.searchsorted(times, at - inside * YEAR_SECONDS)), start), begin - 2
            ),
            begin,
            end,
        )
        for (at, begin), end in zip(splits, ends, strict=True)
    ]


def walk_warnings(
    stitched: Metrics,
    held: Metrics,
    efficiency: float | None,
    dsr: float | None,
    trials: int,
    trades: int,
) -> list[str]:
    """What to know before trusting a walk-forward (a fixed template); ``trades``: the ones the
    strategy closed (``holdout.decided``)."""
    out: list[str] = []
    if trades < MIN_TRADES:
        out.append(f"Only {trades} trades out of sample: too few to judge it.")
    o, h = annual_return(stitched), annual_return(held)
    if o < h:
        out.append(f"Out of sample it trailed buy-and-hold ({pct(o)} against {pct(h)} a year).")
    if efficiency is not None and efficiency < 0.5:  # noqa: PLR2004 - half
        out.append(
            f"Out of sample it kept {pct(efficiency)} of its in-sample annual return: the "
            "choice of numbers did not carry over."
        )
    if dsr is not None and dsr < CONFIDENT:
        out.append(
            f"Its Deflated Sharpe is {pct(dsr)} after {trials} trials of these rules on this "
            "symbol: it may be luck."
        )
    return out


@router.post("/evaluate/walk-forward", response_model=WalkResponse)
def walk_forward(  # noqa: PLR0915 - the windows in order: choose in sample, trade out of sample
    body: WalkRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    ideas: Annotated[DocumentStore, Depends(get_ideas)],
) -> WalkResponse:
    """The windows (module docstring): each point of the grid in each in-sample span; seconds
    to a minute (``MAX_WALK`` points)."""
    ev = evaluate(body, service, files)
    frame, info, interval, profile = ev.bars.frame, ev.bars.symbol, ev.interval, ev.profile
    start = start_of(frame, interval, body.start)
    settings = engine_settings(body.settings, profile, profiles, service)
    require_forecast(settings, body.strategy, info, frame, interval)
    known = _numbers(body.strategy, files)
    axes = _axes(body.axes, known, MAX_WALK) if body.axes else _default_axes(known)
    grid = _points(body.strategy, axes, ev, files)
    points = [(p, p.signals) for p in grid if p.signals is not None]
    if not points:
        raise EvaluationError(f"No point of the grid can run: {grid[0].error}")
    spans = windows(
        frame.time,
        start,
        body.in_sample_years,
        body.out_of_sample_years,
        body.anchored,
        frame.session,
    )
    python = tr.params_of(body.strategy, files)
    days = bar_days(frame, interval)
    sharpes: dict[str, float] = {}
    rows: list[Window] = []
    stitched_equity: list[float] = []
    in_market: list[bool] = []
    traded: list[Trade] = []
    chosen, signals = points[0]
    equity = settings.capital
    o: Traded | None = None  # the last window's run
    for first, begin, end in spans:
        inside = frame.take(slice(0, begin))  # no later bar reaches the choice
        best: tuple[float, _Point, Signals, Traded] | None = None
        for p, s in points:
            try:
                t = trade(
                    inside, interval, profile, info, s.head(begin), p.strategy, settings, first
                )
            except (ChartLabError, ValueError):
                continue  # this point cannot run on these bars: not tried here
            key = tr.config(p.strategy, interval, python)[1]
            plain = plain_metrics(t, settings.capital).sharpe or 0.0
            sharpes[f"{key}:{int(days[first])}-{int(days[begin])}"] = plain
            value = score(t.metrics, body.metric)
            if best is None or value > best[0]:
                best = (value, p, s, t)
        if best is None:
            raise EvaluationError(f"No point of the grid can run before {day_of(int(days[begin]))}")
        _, chosen, signals, chosen_in = best
        part = frame if end == len(frame) else frame.take(slice(0, end))
        o = None
        if equity > 0:  # else ruined in an earlier window: nothing left to trade
            try:
                o = trade(
                    part,
                    interval,
                    profile,
                    info,
                    signals.head(end),
                    chosen.strategy,
                    replace(settings, capital=equity),
                    begin,
                )
            except (ChartLabError, ValueError) as e:
                raise EvaluationError(f"From {day_of(int(days[begin]))}: {why(e)}") from e
        if o is None:
            stitched_equity += [equity] * (end - begin)
            in_market += [False] * (end - begin)
        else:
            stitched_equity += o.result.equity.tolist()
            in_market += o.result.in_market.tolist()
            traded += o.result.trades
            equity = float(o.result.equity[-1])
        rows.append(
            Window(
                in_sample_first=day_of(int(days[first])),
                first=day_of(int(days[begin])),
                last=day_of(int(days[end - 1])),
                values=chosen.values,
                in_sample=chosen_in.metrics,
                out_of_sample=None if o is None else o.metrics,
                buy_and_hold=hold(part, begin, settings, info)[1],
            )
        )
    tried = tr.record(trials, tr.config(body.strategy, interval, python)[0], info.symbol, sharpes)
    begin0 = spans[0][1]
    years = float(frame.time[-1] - frame.time[begin0]) / YEAR_SECONDS
    per_year = (len(frame) - begin0 - 1) / years if years > 0 else math.nan
    curve, grown = np.asarray(stitched_equity), idle(frame.time, begin0, settings.calc)
    stitched = compute(
        curve,
        traded,
        np.asarray(in_market, dtype=np.bool_),
        years,
        metric_bars(settings.calc, per_year, frame, begin0, info.always_open),
        settings.capital,
        settings.calc,
        grown,
    )
    held_equity, held = hold(frame, begin0, settings, info)
    # The last window ends at the last bar: a position open there counts, as in a backtest.
    counted = decided(traded) + int(o is not None and o.result.open_at_end)
    inner = [annual_return(w.in_sample) for w in rows]
    mean_in = statistics.fmean(inner) if inner and all(map(math.isfinite, inner)) else math.nan
    outer = annual_return(stitched)
    efficiency = outer / mean_in if mean_in > 0 and math.isfinite(outer) else None
    dsr = tr.deflated(curve, settings.capital, tried, per_year, grown)
    span = (
        "every year before it" if body.anchored else f"the {body.in_sample_years:g} years before it"
    )
    idea = save(
        ideas,
        Idea(
            goal=f"Walk-forward of {' x '.join(a.what for a in axes) or 'the strategy'}",
            symbol=info.symbol,
            interval=interval,
            settings=body.settings,
            split=Split(
                first=day_of(int(days[start])),
                in_sample_until=day_of(int(days[begin0 - 1])),
                split=day_of(int(days[begin0])),
                last=day_of(int(days[-1])),
                in_sample_bars=begin0 - start,
                out_of_sample_bars=len(frame) - begin0,
            ),
            name=f"{body.name}, walk-forward"[:60],
            summary=f"The last window chose {_point_text(axes, chosen.values)}.",
            why=(
                f"Each {body.out_of_sample_years:g}-year window traded the point with the best "
                f"{_LABELS[body.metric]} over {span}, of {len(points)} points: "
                f"{len(rows)} windows stitched, never seen when choosing."
            ),
            risks=[],
            strategy=chosen.strategy,
            error=None,
            in_sample=None,
            out_of_sample=Outcome(strategy=stitched, buy_and_hold=held),
            warnings=walk_warnings(stitched, held, efficiency, dsr, tried.count, counted),
            model="",
            source="walk_forward",
            trials=tried.count,
            deflated_sharpe=dsr,
        ),
    )
    return WalkResponse(
        symbol=info.symbol,
        interval=interval,
        history_limit=body.history_limit or HISTORY_LIMIT,
        calc=body.settings.calc,
        metric=body.metric,
        anchored=body.anchored,
        axes=axes,
        points=len(points),
        windows=rows,
        strategy=stitched,
        buy_and_hold=held,
        efficiency=efficiency,
        trials=tried.count,
        deflated_sharpe=dsr,
        time=bar_times(frame.time, interval)[begin0:],
        equity=stitched_equity,
        buy_and_hold_equity=held_equity.tolist(),
        idea=idea,
    )


# --- Luck -----------------------------------------------------------------------------------------


class LuckRequest(WholeHistoryRequest):
    draws: Draws = Field(default=DRAWS, description="The resamples of each bootstrap (DEF6)")
    seed: Seed = Field(default=SEED, description="Their random generator's seed (DEF6)")
    family: FamilyParams = Field(
        default_factory=FamilyParams,
        description="Its test against buy-and-hold (QB3); the draws and seed are the request's",
    )


class LuckResponse(BaseModel):
    symbol: str
    interval: Interval
    bars: int
    seed: int = Field(description="The bootstraps' seed (DEF6)")
    by_trade: stats.Resampled | None = Field(
        description="The trades' returns on the equity, redrawn, without the interest on idle "
        "cash; null: no trades"
    )
    by_bar: stats.Resampled | None = Field(
        description="The bar returns in blocks of `block_bars` on average, redrawn"
    )
    block_bars: int
    probabilistic_sharpe: float | None = Field(
        description="P(the true Sharpe is above 0), above the interest on idle cash (BT1)"
    )
    deflated_sharpe: float | None
    trials: int = Field(description="Configurations of these rules tried on this symbol")
    against_hold: FamilyTests | None = Field(
        default=None,
        description="The run alone against buy-and-hold on the same bars (QB3); null: under 30 "
        "bars",
    )


@router.post("/evaluate/luck", response_model=LuckResponse)
def luck(
    body: LuckRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
) -> LuckResponse:
    """The backtest, then its luck (module docstring); a second or two."""
    ev = evaluate(body, service, files)
    frame, info = ev.bars.frame, ev.bars.symbol
    start = start_of(frame, ev.interval, body.start)
    settings = engine_settings(body.settings, ev.profile, profiles, service)
    require_forecast(settings, body.strategy, info, frame, ev.interval)
    t = trade(frame, ev.interval, ev.profile, info, ev.signals, body.strategy, settings, start)
    python = tr.params_of(body.strategy, files)
    capital = settings.capital
    tried = tr.record_run(
        trials, body.strategy, info.symbol, ev.interval, plain_metrics(t, capital), python
    )
    equity = t.result.equity
    # Each trade on the equity at the close before its entry (the capital for the first bar).
    before = [
        capital if x.entry_index <= start else float(equity[x.entry_index - start - 1])
        for x in t.result.trades
    ]
    rets = np.array([x.pnl / b for x, b in zip(t.result.trades, before, strict=True) if b > 0])
    per_year = t.market.bars_per_year
    block = max(1, round(per_year / 12)) if math.isfinite(per_year) else 1  # a month of bars
    r = bar_returns(equity, capital)
    psr = stats.psr(stats.moments(excess_returns(equity, capital, t.result.idle)), 0.0)
    held = bar_returns(hold(frame, start, settings, info)[0], capital)
    params = body.family.model_copy(update={"draws": body.draws, "seed": body.seed})
    alone = family((r - held)[:, None], params, per_year, "buy_and_hold")
    return LuckResponse(
        symbol=info.symbol,
        interval=ev.interval,
        bars=len(frame) - start,
        seed=body.seed,
        by_trade=stats.bootstrap_trades(rets, span_years(t.years, len(r)), body.draws, body.seed),
        by_bar=stats.bootstrap_bars(r, span_years(t.years, len(r)), block, body.draws, body.seed),
        block_bars=block,
        probabilistic_sharpe=psr if math.isfinite(psr) else None,
        deflated_sharpe=tr.deflated(equity, capital, tried, per_year, t.result.idle),
        trials=tried.count,
        against_hold=alone,
    )
