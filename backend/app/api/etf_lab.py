"""``/api/sectors/etf-lab`` (QB2b, ADR 0145): an ETF against the optimum of its parts, walked
forward net of costs, with its style analysis and the returns its weights imply; the math is
``app.analysis.etf_lab``.

The sets (the user's answer before QB2b): SPY against the sector ETFs, each sector ETF against
its stocks and QQQ against its members in the universe (the TA-35 against the Tel Aviv shares is
gone: the index is its price only, the shares earn their dividends, QB-D17);
each against **today's** members only (the survivorship warning), a part of the index (the style
analysis's :math:`R^2` says how much of it they explain).

The screen's request computes the current settings only, over the last ``SCREEN_WALK`` days
after its window. **Every setting** (each method, window
and :math:`\\lambda`) is a job started by a click: its walks run in a worker process (a pure-Python
loop in the API's thread would hold every request), each one is a trial in the registry
(``app.api.trials``, under ``STRUCTURE`` and the ETF), judged with the deflated Sharpe, and the
result is kept with ``computed_at`` for the screen to read.
"""

from __future__ import annotations

import hashlib
import math
import multiprocessing
import statistics
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from typing import Annotated, Any, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.analysis import constrained, covariance, etf_lab, optimal
from app.analysis.covariance import Estimator, Grid
from app.api import trials as tr
from app.api.deps import get_backfill, get_bar_service, get_etf_lab, get_trials, get_universe
from app.api.family import FamilyParams, FamilyTests, family
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.optimal import (
    LAB_BORROW,
    NO_MOVE_IN_A_WINDOW,
    PortfolioRecord,
    beats,
    finite,
    lab_cost,
    prepare,
    record_of,
)
from app.api.sectors import MARKET, Daily, Named, groups
from app.backtest.evaluation import deflated_sharpe, moments
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.errors import ChartLabError
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray, ts_to_date
from app.models.symbols import SymbolInfo
from app.storage.documents import SCHEMA_VERSION, DocumentStore

router = APIRouter(tags=["sectors"])

#: Daily bars read for each symbol: ten years, for the longest window and the walks after it.
LAB_TAIL = 2520
#: The days the screen walks after its window (three years; Every setting walks ``LAB_TAIL``):
#: its request stays inside the 200 ms budget.
SCREEN_WALK = 756
SECTORS, NASDAQ = "sectors", "nasdaq100"
#: The Nasdaq-100's members today among the universe's stocks (checked by hand on 2026-12-11;
#: the universe holds no list of an index's members).
NASDAQ_100 = (
    "AAPL",
    "NVDA",
    "MSFT",
    "AMZN",
    "GOOGL",
    "META",
    "TSLA",
    "AVGO",
    "NFLX",
    "AMD",
    "COST",
    "PEP",
    "TMUS",
    "LIN",
    "HON",
    "CEG",
    "AEP",
    "EQIX",
)
#: The grid of every setting: windows (in days) and risk aversions (inf: minimum variance).
WINDOWS = (126, 252, 504)
LAMBDAS = (1.0, 3.0, 10.0, math.inf)
#: The trials' rules, under the ETF's symbol.
STRUCTURE = "etf-lab"


class GridUnavailableError(ChartLabError):
    """Every setting's job cannot walk this set (no data, or a singular window): a problem the
    screen shows, not a 500."""

    status = 422
    code = "etf_lab_unavailable"


class UnknownLabError(ChartLabError):
    status = 404
    code = "unknown_etf_set"


@dataclass(frozen=True, slots=True)
class Lab:
    id: str
    label: str
    etf: SymbolInfo
    members: tuple[SymbolInfo, ...]


def labs(universe: Universe) -> list[Lab]:
    """The sets whose ETF and at least two members are in the universe (module docstring)."""
    out: list[Lab] = []
    market = universe.resolve(MARKET)
    found = groups(universe)
    sector_etfs = tuple(
        g.benchmark for g in found if g.benchmark is not None and g.benchmark.type == "etf"
    )
    if market is not None and len(sector_etfs) >= 2:  # noqa: PLR2004 - a choice needs two
        out.append(Lab(SECTORS, f"{market.display} against the sector ETFs", market, sector_etfs))
    out += [
        Lab(g.name, f"{g.benchmark.display} against {g.name}", g.benchmark, g.members)
        for g in found
        if g.benchmark is not None
        and g.benchmark.type != "index"  # QB-D17: an index's price only, members with dividends
        and len(g.members) >= 2  # noqa: PLR2004
    ]
    qqq = universe.resolve("QQQ")
    members = tuple(i for s in NASDAQ_100 if (i := universe.resolve(s)) is not None)
    if qqq is not None and len(members) >= 2:  # noqa: PLR2004
        out.append(Lab(NASDAQ, f"{qqq.display} against its members", qqq, members))
    return out


class LabParams(BaseModel):
    """The set and Settings > Quant's portfolio fields."""

    set: str | None = Field(
        default=None, min_length=1, max_length=60, description="Null: the first"
    )
    window: int = Field(default=covariance.WINDOW, ge=60, le=1000)
    estimator: Estimator = "ledoit_wolf"
    ewma_lambda: float = Field(default=covariance.EWMA_LAMBDA, ge=0.5, le=0.999)
    risk_aversion: float = Field(default=3.0, ge=0.1, le=100)
    mean: optimal.Mean = "bayes_stein"
    cap: float = Field(default=etf_lab.DEFAULTS.cap, gt=0, le=1)
    l1_limit: float = Field(default=etf_lab.DEFAULTS.delta, ge=1, le=5)
    l2: float = Field(default=etf_lab.DEFAULTS.eta, ge=0, le=100)
    turnover_cost: float = Field(default=etf_lab.DEFAULTS.tau, ge=0, le=100)

    def limits(self) -> etf_lab.Limits:
        return etf_lab.Limits(self.cap, self.l1_limit, self.l2, self.turnover_cost)

    def settings_key(self, cost: float) -> str:
        """Every setting the Every setting run reads (it walks each window and lambda itself)."""
        text = (
            f"{self.estimator}|{self.ewma_lambda}|{self.mean}|{self.cap}|{self.l1_limit}|"
            f"{self.l2}|{self.turnover_cost}|{cost}|borrow {LAB_BORROW}"
        )
        return hashlib.sha1(text.encode()).hexdigest()[:12]  # noqa: S324 - a key

    def trial_key(self, method: etf_lab.Method, window: int, lam: float, cost: float) -> str:
        """Only what ``method`` reads, so a setting it ignores never counts as a new trial."""
        cov = self.estimator + (f"{self.ewma_lambda}" if self.estimator == "ewma" else "")
        mean = f"{lam}|{self.mean}" if math.isfinite(lam) else "inf"  # q = mu / lambda = 0
        reads = {
            "equal": "",
            "min_variance": f"{window}|{cov}",
            "optimum": f"{window}|{cov}|{mean}",
            "capped": f"{window}|{cov}|{mean}|{self.cap}",
            "l1": f"{window}|{cov}|{mean}|{self.l1_limit}",
            "l2": f"{window}|{cov}|{mean}|{self.l2}",
            "turnover": f"{window}|{cov}|{mean}|{self.cap}|{self.turnover_cost}",
            "mad": f"{window}|{self.cap}",
            "style": f"{window}",
        }[method]
        return f"{method}:{reads}|{cost}|borrow {LAB_BORROW}"


class LabSet(BaseModel):
    id: str
    label: str


class LabRow(PortfolioRecord):
    method: etf_lab.Method
    weights: list[float] | None = Field(description="Estimated on the last window; by member")
    walked: bool = Field(description="False: MAD, walked only in the Every setting run")
    turnover: float | None = Field(description="Traded a year, sum |w - held|")
    cost: float | None = Field(description="Paid a year, a fraction of the equity")
    ruined: bool = Field(default=False, description="Its value reached zero: -100%, flat after")
    holdings: float | None = Field(description="The effective number of holdings, on average")
    tracking_error: float | None = Field(description="Against the ETF, a year")
    active_share: float | None = Field(description="Against the ETF's style weights, on average")
    beats_equal: bool | None = Field(description="Its Sharpe ratio above 1/N's; null for 1/N")
    beats_etf: bool | None = Field(description="Its Sharpe ratio above the ETF's")
    deflated: float | None = Field(description="The deflated Sharpe among the trials so far")


class LabStyle(BaseModel):
    weights: list[float] = Field(description="The ETF's effective weights (Sharpe 1992)")
    r2: float | None = Field(description="The share of the ETF's variance its members explain")
    implied: list[float] = Field(description="pi = lambda Sigma w, a year, centred on the mean")
    mean: list[float] = Field(description="The window's mean, a year")


class GridRow(BaseModel):
    method: etf_lab.Method
    window: int
    risk_aversion: float | None = Field(description="Null: no lambda, or infinite (min variance)")
    mean: float | None
    vol: float | None
    sharpe: float | None
    deflated: float | None
    beats_equal: bool | None
    beats_etf: bool | None
    ruined: bool = Field(default=False, description="Its value reached zero: -100%, flat after")
    screen_sharpe: float | None = Field(
        default=None,
        description="Its Sharpe a year over the screen's span (the last SCREEN_WALK days): the "
        "variance the screen's deflated Sharpe reads (QB-D19); null: kept before QB10",
    )


class LabGrid(BaseModel):
    computed_at: datetime
    as_of: date | None
    start: date | None = Field(description="The first day walked, the same for every row")
    trials: int = Field(description="The ETF's trials in the registry, every run's")
    settings: str = Field(description="The settings it ran with (``LabParams.settings_key``)")
    etf: PortfolioRecord
    rows: list[GridRow]
    vs_etf: FamilyTests | None = Field(
        default=None,
        description="Every row against the ETF, one entry a row (QB3); null: kept before QB3",
    )
    vs_equal: FamilyTests | None = Field(
        default=None, description="Every row but 1/N against 1/N (its own entry is null)"
    )


class GridParams(LabParams):
    """The Every setting run's: the lab's settings and the tests on its family (QB3)."""

    family: FamilyParams = Field(default_factory=FamilyParams)


class EtfLabResponse(BaseModel):
    sets: list[LabSet]
    set: str
    etf: Named | None
    members: list[Named]
    grid: Grid
    periods: int = Field(description="Returns in each estimate's window")
    as_of: date | None
    start: date | None = Field(description="The first day walked")
    cost: float = Field(
        description="A side's cost on each trade's value, a fraction (Settings > Backtests' "
        "commission and slippage)"
    )
    borrow: float = Field(default=LAB_BORROW, description="The short legs' borrow, a year")
    rows: list[LabRow]
    etf_record: PortfolioRecord | None = Field(description="The ETF over the same days")
    style: LabStyle | None
    trials: int = Field(description="The ETF's trials in the registry so far")
    deflated_note: str | None = Field(
        default=None, description="Why the deflated Sharpe is missing (no matching grid run)"
    )
    saved: LabGrid | None = Field(description="The last Every setting run of this set")
    saved_matches: bool = Field(description="False: the saved run used other settings")
    survivorship: bool = Field(description="Today's members only: the past looks better")
    note: str | None
    missing: list[str]
    failed: list[str]


def _lab(universe: Universe, name: str | None) -> tuple[list[Lab], Lab]:
    all_labs = labs(universe)
    found = next((lab for lab in all_labs if name in (None, lab.id)), None)
    if found is None:
        raise UnknownLabError(f"No ETF set named {name!r}" if name else "No ETF set")
    return all_labs, found


@dataclass(frozen=True, slots=True)
class Data:
    """A set's returns: the ETF's (``bench``) and its members' (``r``), each member's
    Yang-Zhang volatility, the inputs, and the walk's grid."""

    bench: FloatArray
    r: FloatArray
    x: optimal.Inputs
    kind: Grid
    ends: IntArray
    last_day: int
    per_year: int
    span: int
    hold: int


def _data(lab: Lab, daily: Daily, p: LabParams, window: int, answer: EtfLabResponse) -> Data | None:
    """The set's returns (None with ``answer.note`` set)."""
    held = [(i, f) for i in (lab.etf, *lab.members) if (f := daily.get(i)) is not None]
    answer.missing, answer.failed = daily.missing, daily.failed
    if not held or held[0][0] is not lab.etf:
        answer.note = f"No daily bars of {lab.etf.display}"
        return None
    answer.etf = Named(symbol=lab.etf.symbol, display=lab.etf.display)
    answer.members = [Named(symbol=i.symbol, display=i.display) for i, _ in held[1:]]
    kind: Grid = "weekly" if len({calendar_for(i) for i, _ in held}) > 1 else "daily"
    answer.grid = kind
    if len(held) < 3:  # noqa: PLR2004 - the ETF and two members
        answer.note = "The set needs two members with daily bars"
        return None
    ready = prepare(held, kind, window)
    if isinstance(ready, str):
        answer.note = ready
        return None
    hold = optimal.HOLD[kind]
    if len(ready.returns) <= ready.span + hold:
        answer.note = f"Too few common {kind} returns to walk forward: {len(ready.returns)}"
        return None
    names = [i.symbol for i, _ in held[1:]]
    x = optimal.Inputs(
        names, p.estimator, p.ewma_lambda, p.risk_aversion, p.mean, ready.sigma[:, 1:]
    )
    return Data(
        ready.returns[:, 0],
        ready.returns[:, 1:],
        x,
        kind,
        ready.ends,
        ready.last_day,
        ready.per_year,
        ready.span,
        hold,
    )


def _day(ends: IntArray, kind: Grid, row: int) -> date:
    """The day (a week's Monday on the weekly grid: ``covariance.week_of`` inverted) of return
    ``row``."""
    day = int(ends[row]) * 7 - 3 if kind == "weekly" else int(ends[row])
    return ts_to_date(day * SECONDS_PER_DAY)


def _deflated(returns: FloatArray, count: int, variance: float, per_year: int) -> float | None:
    """The deflated Sharpe of ``returns`` among ``count`` trials whose annual Sharpes have the
    ``variance``."""
    if count < 2 or len(returns) < 3:  # noqa: PLR2004 - a spread needs two
        return None
    value = deflated_sharpe(moments(returns), count, variance / per_year)
    return value if math.isfinite(value) else None


def _sharpe(returns: FloatArray, per_year: int) -> float:
    sd = float(returns.std())
    return float(returns.mean()) / sd * math.sqrt(per_year) if sd > 0 else math.nan


def screen_variance(saved: LabGrid | None) -> float | None:
    """The variance of the Every setting run's Sharpes over the screen's span (QB-D19): what the
    screen's deflated Sharpe reads, over the settings that have one there (a ruined or flat book
    has none); None without two (no run, or one kept before QB10)."""
    rows = saved.rows if saved is not None else []
    values = [r.screen_sharpe for r in rows if r.screen_sharpe is not None]
    return statistics.pvariance(values) if len(values) > 1 else None


def _empty(all_labs: list[Lab], lab: Lab, cost: float) -> EtfLabResponse:
    return EtfLabResponse(
        sets=[LabSet(id=x.id, label=x.label) for x in all_labs],
        set=lab.id,
        etf=None,
        members=[],
        grid="daily",
        periods=0,
        as_of=None,
        start=None,
        cost=cost,
        rows=[],
        etf_record=None,
        style=None,
        trials=0,
        saved=None,
        saved_matches=False,
        survivorship=lab.id != SECTORS,  # the sector ETFs do not drop out
        note=None,
        missing=[],
        failed=[],
    )


def _saved(store: DocumentStore, lab: Lab) -> LabGrid | None:
    found = store.get(lab.id)
    if found is None:
        return None
    return LabGrid.model_validate(cast("dict[str, Any]", found[1])["grid"])


@router.get("/sectors/etf-lab", response_model=EtfLabResponse)
def get_lab(
    request: Request,
    p: Annotated[LabParams, Query()],
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    store: Annotated[DocumentStore, Depends(get_etf_lab)],
) -> EtfLabResponse:
    """The set's ETF against its members' portfolios under the current settings (module
    docstring), and its last Every setting run."""
    all_labs, lab = _lab(universe, p.set)
    cost = lab_cost(request)
    answer = _empty(all_labs, lab, cost)
    answer.saved = _saved(store, lab)
    answer.saved_matches = answer.saved is not None and answer.saved.settings == p.settings_key(
        cost
    )
    data = _data(lab, Daily(service, queue, p.window + SCREEN_WALK), p, p.window, answer)
    if data is None:
        return answer
    limits = p.limits()
    count = tr.counted(trials, STRUCTURE, lab.etf.symbol)
    answer.trials = count.count
    walking: list[etf_lab.Method] = [m for m in etf_lab.AGAINST if m != "mad"]
    try:
        walked = etf_lab.walk(
            data.r,
            walking,
            data.span,
            data.hold,
            data.span,
            data.per_year,
            data.x,
            limits,
            cost,
            data.bench,
            LAB_BORROW,
        )
    except np.linalg.LinAlgError:
        answer.note = NO_MOVE_IN_A_WINDOW
        return answer
    oos = data.bench[data.span :]
    etf_mean, etf_vol = (
        float(oos.mean()) * data.per_year,
        float(oos.std()) * math.sqrt(data.per_year),
    )
    answer.etf_record = record_of(etf_mean, etf_vol)
    etf_sharpe = etf_mean / etf_vol if etf_vol > 0 else math.nan
    answer.periods = data.span
    answer.as_of = ts_to_date(data.last_day * SECONDS_PER_DAY)
    answer.start = _day(data.ends, data.kind, data.span)
    recent, bench = data.r[-data.span :], data.bench[-data.span :]
    fitted = etf_lab.moments(recent, len(data.r) - 1, data.x)
    style, r2 = etf_lab.style_weights(recent, bench)
    implied = constrained.implied_returns(fitted.cov, style, p.risk_aversion)
    implied += fitted.mu.mean() - implied.mean()  # centred on the mean (the budget's constant)
    answer.style = LabStyle(
        weights=style.tolist(),
        r2=finite(r2),
        implied=(implied * data.per_year).tolist(),
        mean=(fitted.mu * data.per_year).tolist(),
    )
    equal = walked["equal"].sharpe
    # The deflated Sharpe's variance: the Every setting run's, over this span (QB-D19).
    variance = screen_variance(answer.saved) if answer.saved_matches else None
    if variance is None:
        answer.deflated_note = (
            "Run Every setting with these settings for the deflated Sharpe: its variance is "
            "that run's Sharpes over these days"
        )
    for m in etf_lab.AGAINST:
        w = etf_lab.weights(m, recent, fitted, limits, p.risk_aversion, None, bench)
        rec = walked.get(m)
        row = LabRow(
            method=m,
            weights=None if w is None else w.tolist(),
            walked=rec is not None,
            mean=None,
            vol=None,
            sharpe=None,
            turnover=None,
            cost=None,
            holdings=None,
            tracking_error=None,
            active_share=None,
            beats_equal=None,
            beats_etf=None,
            deflated=None,
        )
        if rec is not None:
            row.mean, row.vol, row.sharpe = finite(rec.mean), finite(rec.vol), finite(rec.sharpe)
            row.turnover, row.cost, row.holdings = rec.turnover, rec.cost, rec.holdings
            row.ruined = rec.ruined
            row.tracking_error, row.active_share = rec.tracking_error, rec.active_share
            row.beats_equal = None if m == "equal" else beats(rec.sharpe, equal)
            row.beats_etf = beats(rec.sharpe, etf_sharpe)
            if variance is not None:
                row.deflated = _deflated(rec.returns, count.count, variance, data.per_year)
        answer.rows.append(row)
    return answer


@dataclass(frozen=True, slots=True)
class Config:
    method: etf_lab.Method
    window: int
    risk_aversion: float  # inf: minimum variance; the settings' for a method without one


def configs(risk_aversion: float) -> list[Config]:
    """Every setting of the grid: 1/N once (it reads no window), each method without a lambda
    by window, each with one by window and lambda (the optimum's infinite lambda is the minimum
    variance, already walked)."""
    out = [Config("equal", WINDOWS[0], risk_aversion)]
    for m in etf_lab.AGAINST:
        if m == "equal":
            continue
        lams = LAMBDAS if m in etf_lab.WITH_LAMBDA else (risk_aversion,)
        if m == "optimum":
            lams = tuple(x for x in lams if math.isfinite(x))
        out += [Config(m, w, lam) for w in WINDOWS for lam in lams]
    return out


def run_grid(
    p: GridParams,
    lab: Lab,
    daily: Daily,
    trials: DocumentStore,
    store: DocumentStore,
    tick: Tick,
    cost: float,
) -> LabGrid:
    """Every setting walked from the same day (after the longest window), in a worker process;
    each a trial; the result kept for the screen. ``cost``: a side's (``lab_cost``)."""
    answer = _empty([lab], lab, cost)
    datas: dict[int, Data] = {}
    for w in sorted(WINDOWS, reverse=True):  # the longest first: it sets the start
        found = _data(lab, daily, p, w, answer)
        if found is None:
            raise GridUnavailableError(answer.note or "No data")
        datas[w] = found
    data = datas[max(WINDOWS)]
    tick(0.05)
    start = data.span
    grid = configs(p.risk_aversion)
    limits = p.limits()
    done: dict[Config, etf_lab.Walked] = {}
    context = multiprocessing.get_context("spawn")  # the same on Windows and Linux
    with ProcessPoolExecutor(max_workers=1, mp_context=context) as pool:
        futures = {
            pool.submit(
                etf_lab.walk_one,
                data.r,
                c.method,
                datas[c.window].span,
                data.hold,
                start,
                data.per_year,
                # each window's own Yang-Zhang volatility (the hybrid's D)
                replace(datas[c.window].x, risk_aversion=c.risk_aversion),
                limits,
                cost,
                data.bench,
                LAB_BORROW,
            ): c
            for c in grid
        }
        try:
            for k, future in enumerate(as_completed(futures)):
                done[futures[future]] = future.result()
                tick(0.05 + 0.9 * (k + 1) / len(futures))
        except BaseException as error:
            pool.shutdown(wait=False, cancel_futures=True)
            if isinstance(error, np.linalg.LinAlgError):
                raise GridUnavailableError(NO_MOVE_IN_A_WINDOW) from error
            raise
    oos = data.bench[start:]
    etf_mean = float(oos.mean()) * data.per_year
    etf_vol = float(oos.std()) * math.sqrt(data.per_year)
    etf_sharpe = etf_mean / etf_vol if etf_vol > 0 else math.nan
    counted = tr.record(
        trials,
        STRUCTURE,
        lab.etf.symbol,
        {
            p.trial_key(c.method, c.window, c.risk_aversion, cost): w.sharpe
            if math.isfinite(w.sharpe)
            else 0.0
            for c, w in done.items()
        },
    )
    equal = done[grid[0]].sharpe
    screen = round(SCREEN_WALK * data.per_year / 252)  # the screen's span, in this grid's rows
    walked = np.column_stack([done[c].returns for c in grid])
    vs_etf = family(walked - oos[:, None], p.family, data.per_year, "etf")
    vs_equal = family(
        walked[:, 1:] - walked[:, :1],
        p.family,
        data.per_year,
        "equal",
        [False] + [True] * (len(grid) - 1),
    )
    rows = [
        GridRow(
            method=c.method,
            window=c.window,
            risk_aversion=c.risk_aversion
            if c.method in etf_lab.WITH_LAMBDA and math.isfinite(c.risk_aversion)
            else None,
            mean=finite(done[c].mean),
            vol=finite(done[c].vol),
            sharpe=finite(done[c].sharpe),
            deflated=_deflated(done[c].returns, counted.count, counted.variance, data.per_year),
            beats_equal=None if c.method == "equal" else beats(done[c].sharpe, equal),
            beats_etf=beats(done[c].sharpe, etf_sharpe),
            ruined=done[c].ruined,
            screen_sharpe=finite(_sharpe(done[c].returns[-screen:], data.per_year)),
        )
        for c in grid
    ]
    result = LabGrid(
        computed_at=datetime.now(UTC),
        as_of=ts_to_date(data.last_day * SECONDS_PER_DAY),
        start=_day(data.ends, data.kind, start),
        trials=counted.count,
        settings=p.settings_key(cost),
        etf=record_of(etf_mean, etf_vol),
        rows=rows,
        vs_etf=vs_etf,
        vs_equal=vs_equal,
    )
    found = store.get(lab.id)
    store.put(
        lab.id,
        0 if found is None else found[0],
        {"schema_version": SCHEMA_VERSION, "grid": result.model_dump(mode="json")},
    )
    return result


@router.post("/sectors/etf-lab/grid", response_model=LabGrid)
def etf_lab_grid(
    request: Request,
    body: GridParams,
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    store: Annotated[DocumentStore, Depends(get_etf_lab)],
) -> LabGrid:
    """Every setting at once (for scripts and tests; the screen starts the job)."""
    lab = _lab(universe, body.set)[1]
    daily = Daily(service, queue, LAB_TAIL)
    return run_grid(body, lab, daily, trials, store, no_tick, lab_cost(request))


@router.post("/sectors/etf-lab/grid/job", response_model=JobOut)
def etf_lab_grid_job(
    request: Request,
    body: GridParams,
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    store: Annotated[DocumentStore, Depends(get_etf_lab)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """Every setting in the background (``/planner/jobs``)."""
    lab = _lab(universe, body.set)[1]
    daily, cost = Daily(service, queue, LAB_TAIL), lab_cost(request)
    return job_out(
        jobs.start("etf_lab", lambda tick: run_grid(body, lab, daily, trials, store, tick, cost))
    )


@router.get("/sectors/etf-lab/grid/jobs/{job_id}", response_model=LabGrid)
def etf_lab_grid_result(job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]) -> LabGrid:
    """A background run's result, or its error as ``/sectors/etf-lab/grid`` would give it."""
    return jobs.result(job_id, LabGrid)
