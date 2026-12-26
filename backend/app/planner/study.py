"""Layer 1 of the comparison metrics: which option is better (``docs/HOME_VS_MARKET_PLAN.md``).

Every function here takes a callable that runs one paired scenario (``app.planner.scenario``)
and raises ``PlanError`` when it cannot, so the same metrics serve rolling history now and
resampled or simulated paths later.

**Rolling windows.** The same plan is started on many dates; each start is one realization.
With :math:`n` windows of end values :math:`X_i, Y_i`:

* :math:`P(X > Y) = \\frac{1}{n} \\sum_i \\big(\\mathbb{1}[X_i > Y_i] + \\tfrac12
  \\mathbb{1}[X_i = Y_i]\\big)`: a tie counts as half, so two identical options score 0.5;
* the median of :math:`X_i - Y_i`, and the median yearly return (XIRR) of each option.

**Overlapping windows are not independent.** Starts spread over a span :math:`S` with a term
:math:`T` cover :math:`S + T` of history, which holds about :math:`(S + T) / T` separate terms:
the effective number of independent samples, far below :math:`n`.

**A breakeven rate** is a value of one input at which the two options end equal. It needs no
forecast: the user compares it with their own expectation. An input can have several (CR1,
ADR 0277): the difference is a sum of flows, each grown at its own rate, so it may cross zero more
than once, and two options may be equal over a whole range (a drawdown of nothing in both).
:func:`leads` reads the difference on a grid and bisects between two points where the leader
changes, so it returns who leads on each stretch of the range; a breakeven is where a lead ends:
the other's starts, or the two are equal for a stretch, whose two ends count (:func:`crossings`).
Two crossings between the same two points of the grid are not seen.

**The win map** runs the plan for every start and every horizon of a grid.

**The objective** (TY0, ``app.planner.objective``) scores an option on its real net worth on
the way (:func:`real_path`), so the same metrics can rank by more than the end value. A breakeven
follows a continuous objective; a goal, met or not, has no crossing and keeps the end value.

**Time-averaged net worth** is :math:`\\frac{1}{n} \\sum_k W(t_k)`: the expected end value when
the exit month is drawn evenly from :math:`t_1 .. t_n`. An apartment loses early, to its
purchase costs.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from itertools import pairwise

import numpy as np

from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH, day_number
from app.planner.inflation import CpiPath
from app.planner.market import PlanError
from app.planner.objective import Objective, score
from app.planner.risk import dietz_returns, max_drawdown
from app.planner.scenario import PairResult, SideResult

BISECTIONS = 100
#: Two options closer than half an agora are equal.
EQUAL = 0.005


@dataclass(frozen=True, slots=True)
class Window:
    #: Months the plan was moved by, and its first day.
    shift: int
    start: date
    result: PairResult


@dataclass(frozen=True, slots=True)
class Summary:
    windows: int
    first: date
    last: date
    #: About how many independent terms the windows hold.
    effective: float
    p_win: float
    median_difference: float
    median_difference_real: float
    #: Median yearly returns (None when no window has one).
    x_xirr: float | None
    y_xirr: float | None
    x_xirr_real: float | None
    y_xirr_real: float | None


@dataclass(frozen=True, slots=True)
class Cell:
    shift: int
    months: int
    #: None: the plan cannot run from this start over this horizon.
    result: PairResult | None


@dataclass(frozen=True, slots=True)
class Point:
    months: int
    end: date
    x: float
    y: float
    result: PairResult


@dataclass(frozen=True, slots=True)
class Average:
    x: float
    y: float
    points: list[Point]
    #: Exit months that could not run, and so are not in the average.
    skipped: int


def win_probability(x: FloatArray, y: FloatArray) -> float:
    """:math:`P(X > Y)` over paired values, a tie counting as half."""
    return float(np.mean(np.where(x > y, 1.0, np.where(x == y, 0.5, 0.0))))


@dataclass(frozen=True, slots=True)
class Ranking:
    best: list[float]
    beats: list[list[float]]
    medians: list[float]


def ranking(scores: FloatArray) -> Ranking:
    """Every option ranked over the rows of ``scores`` (a window or a world each, a column per
    option, TY7): the share of rows each scores highest, a tie of :math:`k` options giving each
    :math:`1/k`, so the shares sum to 1; :math:`P(s_i > s_j)` for every pair, a tie counting half
    (:func:`win_probability`); and each option's median."""
    top = scores == scores.max(axis=1, keepdims=True)
    best = (top / top.sum(axis=1, keepdims=True)).mean(axis=0)
    n = scores.shape[1]
    return Ranking(
        best=[float(b) for b in best],
        beats=[[win_probability(scores[:, i], scores[:, j]) for j in range(n)] for i in range(n)],
        medians=[float(m) for m in np.median(scores, axis=0)],
    )


def best_of(scores: FloatArray) -> int | None:
    """The option that scores highest in one window, None on a tie at the top."""
    top = np.flatnonzero(scores == scores.max())
    return int(top[0]) if len(top) == 1 else None


def effective_samples(span_months: float, term_months: float) -> float:
    """About how many independent terms fit in starts spread over ``span_months``."""
    return (span_months + term_months) / term_months


def rolling(
    run: Callable[[int], PairResult], shifts: Iterable[int]
) -> tuple[list[Window], list[tuple[int, str]]]:
    """Run the plan moved by each shift (in months). Returns the windows that ran, and the
    shifts that could not with the reason."""
    windows: list[Window] = []
    skipped: list[tuple[int, str]] = []
    for shift in shifts:
        try:
            result = run(shift)
        except PlanError as exc:
            skipped.append((shift, str(exc)))
            continue
        windows.append(Window(shift, EPOCH + timedelta(days=int(result.days[0])), result))
    return windows, skipped


def _median(values: Sequence[float | None]) -> float | None:
    known = [v for v in values if v is not None]
    return float(np.median(known)) if known else None


def summarize(windows: Sequence[Window], term_months: int) -> Summary:
    """The layer-1 numbers of a set of windows of a plan that runs ``term_months``."""
    if not windows:
        raise PlanError("No window of the plan can run on this data")
    if term_months < 1:
        raise PlanError("A plan must run for at least a month to be studied over history")
    x = np.array([w.result.x.wealth for w in windows])
    y = np.array([w.result.y.wealth for w in windows])
    real = [w.result.x.wealth_real - w.result.y.wealth_real for w in windows]
    first, last = windows[0].start, windows[-1].start
    span = (last.year - first.year) * 12 + last.month - first.month
    return Summary(
        windows=len(windows),
        first=first,
        last=last,
        effective=effective_samples(span, term_months),
        p_win=win_probability(x, y),
        median_difference=float(np.median(x - y)),
        median_difference_real=float(np.median(real)),
        x_xirr=_median([w.result.x.xirr for w in windows]),
        y_xirr=_median([w.result.y.xirr for w in windows]),
        x_xirr_real=_median([w.result.x.xirr_real for w in windows]),
        y_xirr_real=_median([w.result.y.xirr_real for w in windows]),
    )


def breakeven(
    difference: Callable[[float], float], low: float, high: float, tolerance: float = 1e-10
) -> float | None:
    """The input between ``low`` and ``high`` at which ``difference`` is zero, or None when its
    sign is the same at both ends, it is zero at both, or the plan cannot run there. For a
    difference that crosses zero once; :func:`leads` finds every crossing."""
    try:
        f_low, f_high = difference(low), difference(high)
        if not (np.isfinite(f_low) and np.isfinite(f_high)) or f_low * f_high > 0:
            return None
        if f_low == f_high == 0:
            return None
        for _ in range(BISECTIONS):
            if high - low < tolerance:
                break
            mid = (low + high) / 2.0
            f_mid = difference(mid)
            if f_low * f_mid <= 0:
                high = mid
            else:
                low, f_low = mid, f_mid
    except PlanError:
        return None
    return (low + high) / 2.0


@dataclass(frozen=True, slots=True)
class Lead:
    """A stretch of an input's range with one leader: 1 for x, -1 for y, 0 while they are equal."""

    low: float
    high: float
    leader: int


def leads(
    difference: Callable[[float], float],
    grid: Sequence[float],
    tolerance: float = 1e-10,
    known: Mapping[float, float] | None = None,
) -> list[Lead]:
    """Who leads on each stretch of the rising ``grid`` (see the module docstring), the edges
    between them to ``tolerance``. A point the plan cannot run at is a gap between two stretches.
    ``known`` holds values of ``difference`` already computed."""
    values = dict(known or {})

    def at(v: float) -> float:
        if v not in values:
            try:
                values[v] = difference(v)
            except PlanError:
                values[v] = np.nan
        return values[v]

    def side(v: float) -> int | None:
        f = at(v)
        return None if not np.isfinite(f) else 0 if abs(f) < EQUAL else 1 if f > 0 else -1

    sides = [side(v) for v in grid]
    for k, here in enumerate(sides):
        beside = [s for s in (*sides[max(k - 1, 0) : k], *sides[k + 1 : k + 2]) if s is not None]
        # Equal at one point of the grid alone: a crossing or a touch there, not a stretch.
        if here == 0 and beside and 0 not in beside:
            sides[k] = beside[0]
    once = None not in sides and sum(a != b for a, b in pairwise(sides)) == 1
    out: list[Lead] = []
    for (a, left), (b, right) in pairwise([(grid[0], None), *zip(grid, sides, strict=True)]):
        if right is None:
            continue
        if left is None:
            out.append(Lead(b, b, right))
        elif left == right:
            out[-1] = replace(out[-1], high=b)
        else:
            # A single crossing is the bisection of the whole range: the number is the one the
            # breakeven always had.
            ends = (grid[0], grid[-1]) if once else (a, b)
            edge = breakeven(at, *ends, tolerance) if left and right else None
            if edge is None:
                low, high = a, b
                while high - low > tolerance:
                    mid = (low + high) / 2.0
                    low, high = (mid, high) if side(mid) == left else (low, mid)
                edge = (low + high) / 2.0
            out[-1] = replace(out[-1], high=edge)
            out.append(Lead(edge, b, right))
    return out


def crossings(found: Sequence[Lead]) -> list[float]:
    """The inputs at which the leader changes, the ends of a stretch of equality among them (not
    over a gap)."""
    return [b.low for a, b in pairwise(found) if a.high == b.low]


def win_map(
    run: Callable[[int, int], PairResult], shifts: Iterable[int], horizons: Sequence[int]
) -> list[Cell]:
    """A cell per start (a shift in months) and horizon (in months), starts outermost."""
    cells: list[Cell] = []
    for shift in shifts:
        for months in horizons:
            try:
                cells.append(Cell(shift, months, run(shift, months)))
            except PlanError:
                cells.append(Cell(shift, months, None))
    return cells


def time_average(run: Callable[[int], PairResult], months: Iterable[int]) -> Average:
    """The end values averaged over the exit months that can run."""
    points: list[Point] = []
    skipped = 0
    for held in months:
        try:
            result = run(held)
        except PlanError:
            skipped += 1
            continue
        points.append(Point(held, result.end, result.x.wealth, result.y.wealth, result))
    if not points:
        raise PlanError("The plan cannot run over any of the exit months")
    return Average(
        float(np.mean([p.x for p in points])),
        float(np.mean([p.y for p in points])),
        points,
        skipped,
    )


@dataclass(frozen=True, slots=True)
class SideOutcome:
    """What one realization leaves of an option: its end, and the risks along its path."""

    wealth: float
    wealth_real: float
    xirr: float | None
    xirr_real: float | None
    #: The apartment was worth less than its loan in some month (None: no apartment).
    negative_equity: bool | None
    #: The highest mortgage payment over the income of its month (None: no income given).
    stress: float | None
    #: The share of months the account was worth less than what was put into it.
    under_water: float | None
    drawdown: float
    #: Yearly returns of the net worth, the money put in taken out.
    returns: FloatArray


@dataclass(frozen=True, slots=True)
class Outcome:
    spent: float
    x: SideOutcome
    y: SideOutcome


def worth_path(side: SideResult) -> tuple[IntArray, FloatArray]:
    """An option's net worth on the way, before any exit cost or tax: its apartment's value less
    its loan while it holds it, plus its account's market value. It is followed on the
    apartment's month dates, the account's value on each being that of the last month end (so a
    deposit of the last days is not in it yet); without an apartment, and after one sold before
    the end, on the account's month ends. After such a sale the exit costs it paid (selling
    costs, early repayment fee, betterment tax) are added back, as the apartment held to the end
    pays none on the way: the sale is not a fall in the path."""
    home, market = side.home, side.market
    if home is None:
        if market is None:
            return np.array([], dtype=np.int64), np.array([])
        return np.array(market.path_days, dtype=np.int64), np.array(market.path_value)
    grid = np.array([day_number(d) for d in home.dates], dtype=np.int64)
    worth = home.value - home.balance
    if market is None:
        return grid, worth
    days, values = np.array(market.path_days, dtype=np.int64), np.array(market.path_value)
    month_end = np.searchsorted(days, grid, side="right") - 1
    worth = worth + np.where(month_end >= 0, values[np.maximum(month_end, 0)], 0.0)
    if side.home_held:
        return grid, worth
    after = days > grid[-1]  # the apartment's money is in the account from its sale
    paid = float(home.value[-1] - home.balance[-1] - home.net_worth[-1])
    return np.append(grid, days[after]), np.append(worth, values[after] + paid)


#: Days in a year, for a path's times.
YEAR_DAYS = 365.25


def real_path(result: PairResult, side: SideResult) -> tuple[FloatArray, FloatArray]:
    """An option's real net worth on the way (TY0): :func:`worth_path` in shekels of the first
    day, before any exit cost or tax, from the first day (held flat back from its first point: an
    account's path starts at the month end after its first deposit) to the end day (held flat
    from its last point). Times in years from the first day."""
    first, end = int(result.days[0]), day_number(result.end)
    grid, worth = worth_path(side)
    keep = grid <= end
    grid, worth = grid[keep], worth[keep]
    if len(grid) == 0:
        grid, real = np.array([first]), np.array([side.wealth_real])
    else:
        real = worth * (float(result.cpi.at(first)) / result.cpi.at(grid))
        if grid[0] > first:
            grid, real = np.insert(grid, 0, first), np.insert(real, 0, real[0])
    if grid[-1] < end:
        grid, real = np.append(grid, end), np.append(real, real[-1])
    return (grid - first) / YEAR_DAYS, real


def put_in_real(result: PairResult) -> float:
    """The money both options put in, in shekels of the first day: the goal by default."""
    deflate = float(result.cpi.at(int(result.days[0]))) / result.cpi.at(result.days)
    return float((result.budget * deflate).sum())


def side_objective(result: PairResult, side: SideResult, chosen: Objective) -> float:
    """An option's value under ``chosen`` (an objective without income: Compare has none)."""
    times, worth = real_path(result, side)
    net = np.array(side.wealth_real)
    return float(score(chosen, times, worth, goal=put_in_real(result), end=net))


def _side_outcome(
    side: SideResult, result: PairResult, cpi: CpiPath, income: float | None
) -> SideOutcome:
    """The path risks of one option, on its net worth on the way (:func:`worth_path`). A net
    worth below zero counts as zero in the drawdown: the whole peak is lost. The money put in
    includes the apartment's bills of the last day, which the ledger settles in cash. Yearly
    returns use every twelfth point: a last part of a year is left out."""
    home, market = side.home, side.market
    last = 0.0
    if home is not None and side.home_held:  # bills of the end day, settled in cash
        last = float(home.payment[-1] + home.costs[-1] - home.rent[-1])
    days: IntArray = np.append(result.days, day_number(result.end))
    put_in = np.cumsum(np.append(result.budget, last))
    grid, worth = worth_path(side)
    stress = None
    if home is not None and income is not None and len(home.payment) > 1:
        months = grid[1 : len(home.payment)]
        earned = income * cpi.at(months) / cpi.at(int(days[0]))
        stress = float(np.max(home.payment[1:] / earned))
    yearly = worth[::12].copy()
    paid = np.searchsorted(days, grid[::12], side="right") - 1
    paid_in = np.where(paid >= 0, put_in[np.maximum(paid, 0)], 0.0)
    if len(yearly):
        yearly[0] = paid_in[0]  # the first point is the money put in so far: costs are a loss
    under_water = None
    if market is not None:
        deposited = np.array(market.path_deposited)
        under_water = float(np.mean(np.array(market.path_value) < deposited * (1.0 - 1e-12)))
    return SideOutcome(
        wealth=side.wealth,
        wealth_real=side.wealth_real,
        xirr=side.xirr,
        xirr_real=side.xirr_real,
        negative_equity=None if home is None else bool(np.any(home.value < home.balance)),
        stress=stress,
        under_water=under_water,
        drawdown=max_drawdown(np.maximum(worth, 0.0)) if len(worth) else 0.0,
        returns=dietz_returns(yearly, np.diff(paid_in)) if len(yearly) > 1 else np.array([]),
    )


def outcome(result: PairResult, cpi: CpiPath, income: float | None = None) -> Outcome:
    """One realization reduced to what the layer-2 metrics need. ``income``: the monthly
    income on the scenario's first day, in shekels; it rises with the CPI."""
    return Outcome(
        spent=float(result.budget.sum()),
        x=_side_outcome(result.x, result, cpi, income),
        y=_side_outcome(result.y, result, cpi, income),
    )
