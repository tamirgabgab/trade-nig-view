"""``/api/relations`` (QB5, ADR 0149): the relationships lab, read from the stored run
(``app.api.relations_run``), so a screen's request answers within 200 ms: the summary, a group's
tree, a stock's rolling correlation against its range; ``POST /run`` starts the job. Factor
exposure (``app.analysis.factors``) of a stock, of a strategy's equity (``POST /factors``) and of
a paper account (``/accounts/{id}/factors``, in ``app.api.accounts``).

**A group** (the map's 50 nodes, the user's answer): ``watchlist:<name>``, ``sector:<GICS
sector>``, ``cluster:<id>`` or ``trading`` (the trading universe's stocks); its members in the
matrix, capped at Settings > Quant's ``map_nodes`` (``app.analysis.relations.group_tree``).
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Self, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, model_validator

from app.analysis import factors, relations
from app.api.deps import get_backfill, get_bar_service, get_universe, get_watchlists
from app.api.jobs import JobOut, Jobs, get_planner_jobs, job_out
from app.api.relations_run import (
    EPOCH,
    Relations,
    RelationsSummary,
    finite,
    on_days,
    scan_q,
    states,
)
from app.api.research_universe import Research
from app.api.sectors import Daily
from app.data.alerts import BreakCheck
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.models.settings import Quant
from app.models.watchlists import WatchlistDocument
from app.settings_live import LiveSettings
from app.storage.documents import DocumentStore

router = APIRouter(tags=["relations"])

TRADING = "trading"
#: The note every factor result carries (QB_PLAN: the learn page says it too).
TILTS = (
    "Long-only factor ETFs less SPY measure tilts, not the academic long-short factors "
    "(Fama-French); no risk-free rate is taken off, so alpha holds the cash rate."
)


class UnknownGroupError(ChartLabError):
    status = 404
    code = "unknown_relations_group"


class NoRelationsError(ChartLabError):
    status = 404
    code = "relations_not_computed"


def get_relations(request: Request) -> Relations:
    return cast("Relations", request.app.state.relations)


Lab = Annotated[Relations, Depends(get_relations)]


class GroupOut(BaseModel):
    id: str = Field(description="watchlist:<name>, sector:<sector>, cluster:<id> or trading")
    label: str
    size: int = Field(description="Its stocks in the matrix")


class RelationsOut(BaseModel):
    result: RelationsSummary | None = Field(description="Null: never computed")
    stale: bool = Field(description="Settings > Quant changed since it was computed")
    job: JobOut | None = Field(description="The run in progress, if one is")
    groups: list[GroupOut]


class MapNode(BaseModel):
    symbol: str
    sector: str | None
    cluster: int


class MapEdge(BaseModel):
    a: int = Field(description="Indices into `nodes`")
    b: int
    rho: float


class RelationsMap(BaseModel):
    group: str
    label: str
    size: int = Field(description="The group's stocks in the matrix")
    nodes: list[MapNode]
    edges: list[MapEdge]


class RelationsSeries(BaseModel):
    symbol: str
    etf: str
    time: list[str]
    rho: list[float | None]
    lower: list[float | None]


class FactorRow(BaseModel):
    factor: str = Field(description="alpha, market, momentum, quality, value, low_volatility, size")
    label: str
    series: str = Field(description="What it regresses on, e.g. MTUM - SPY")
    coef: float = Field(description="Alpha a period, or the beta")
    t: float | None = Field(description="Newey-West t-statistic")
    contribution: float = Field(description="Its part of the mean return a year, a fraction")


class FactorExposure(BaseModel):
    subject: str
    days: int = Field(description="Returns in the regression")
    start: date | None
    end: date | None
    lags: int | None = Field(description="Newey-West's lag")
    r2: float | None
    mean: float | None = Field(description="The mean return a year, a fraction")
    per_year: float | None = Field(description="Its periods a year (252: daily)")
    rows: list[FactorRow]
    sentence: str
    note: str = TILTS
    missing: list[str] = Field(description="Factor ETFs with no daily bars here yet")
    significant: float = Field(description="|t| from which a factor reads as significant")


class EquityIn(BaseModel):
    subject: str = Field(default="this strategy", max_length=80)
    days: list[int] = Field(description="Each value's day (days since 1970-01-01), ascending")
    equity: list[float]

    @model_validator(mode="after")
    def _same_length(self) -> Self:
        if len(self.days) != len(self.equity):
            raise ValueError("days and equity must have the same length")
        return self


def _quant(request: Request) -> Quant:
    return cast("LiveSettings", request.app.state.live).get().quant


def _groups(
    stored: RelationsSummary, universe: Universe, watchlists: DocumentStore
) -> list[GroupOut]:
    inside = {s for c in stored.clusters for s in c.symbols}
    sectors: dict[str, int] = {}
    for row in stored.breaks:
        if row.sector is not None and row.symbol in inside:
            sectors[row.sector] = sectors.get(row.sector, 0) + 1
    trading = sum(1 for s in universe.symbols if s.symbol in inside)
    out = [GroupOut(id=TRADING, label="The trading universe's stocks", size=trading)]
    for name in sorted(row[0] for row in watchlists.list()):
        doc = _watchlist(watchlists, name)
        size = sum(1 for sec in doc.sections for s in sec.symbols if s in inside)
        out.append(GroupOut(id=f"watchlist:{name}", label=f"Watchlist {name}", size=size))
    out += [GroupOut(id=f"sector:{k}", label=k, size=v) for k, v in sorted(sectors.items())]
    out += [
        GroupOut(id=f"cluster:{c.id}", label=f"Cluster {c.id + 1}", size=c.size)
        for c in stored.clusters
    ]
    return out


def _watchlist(store: DocumentStore, name: str) -> WatchlistDocument:
    found = store.get(name)
    if found is None:
        raise UnknownGroupError(f"No watchlist {name!r}")
    revision, document, updated = found
    return WatchlistDocument.model_validate(
        {**document, "name": name, "revision": revision, "updated_at": updated}
    )


def watchlist_breaks(lab: Relations, watchlists: DocumentStore, name: str) -> BreakCheck | None:
    """A watchlist's breaks for its alert (``app.data.alerts``): BH over the watchlist's stocks,
    the alert's own family, not over the scan (one stock's p-value never passes BH over 500).
    None while there is no run; an unknown watchlist raises."""
    mine = {s for sec in _watchlist(watchlists, name).sections for s in sec.symbols}
    stored = lab.summary()
    if stored is None:
        return None
    rows = [r for r in stored.breaks if r.symbol in mine]
    nan = float("nan")

    def column(xs: list[float | None]) -> FloatArray:
        return np.array([nan if x is None else x for x in xs], dtype=np.float64)

    rho, lower = column([r.rho for r in rows]), column([r.lower for r in rows])
    q = scan_q(column([r.p for r in rows]), stored.fdr_method)
    found = states(rho, lower, q, stored.fdr_q)
    broken = {
        r.symbol: f"(rho {fmt(r.rho, 'ratio')}, its range from {fmt(r.lower, 'ratio')}, vs {r.etf})"
        for r, state in zip(rows, found, strict=True)
        if state == "break"
    }
    inside = frozenset(r.symbol for r, state in zip(rows, found, strict=True) if state == "inside")
    return BreakCheck(int(stored.computed_at.timestamp()), broken, inside, frozenset(mine))


@router.get("/relations", response_model=RelationsOut)
def get_lab(
    lab: Lab,
    universe: Annotated[Universe, Depends(get_universe)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
) -> RelationsOut:
    """The stored run (or none), whether the settings moved since, and a run in progress."""
    summary = lab.summary()
    job = lab.running()
    return RelationsOut(
        result=summary,
        stale=summary is not None and lab.stale(summary),
        job=None if job is None else job_out(job),
        groups=[] if summary is None else _groups(summary, universe, watchlists),
    )


@router.post("/relations/run", response_model=JobOut)
def run(lab: Lab) -> JobOut:
    """Compute now (a job in a worker process: ``/planner/jobs`` has its progress and Cancel)."""
    return job_out(lab.start())


@router.get("/relations/jobs/{job_id}", response_model=RelationsSummary)
def run_result(job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]) -> RelationsSummary:
    """A run's result, or its error."""
    return jobs.result(job_id, RelationsSummary)


def members_of(
    group: str, stored: RelationsSummary, universe: Universe, watchlists: DocumentStore
) -> tuple[str, list[str]]:
    """The group's label and its symbols (in no particular order; the matrix filters them)."""
    kind, _, name = group.partition(":")
    if group == TRADING:
        return "The trading universe's stocks", [s.symbol for s in universe.symbols]
    if kind == "watchlist":
        doc = _watchlist(watchlists, name)
        return f"Watchlist {name}", [s for sec in doc.sections for s in sec.symbols]
    if kind == "sector":
        return name, [r.symbol for r in stored.breaks if r.sector == name]
    if kind == "cluster" and name.isdigit() and int(name) < len(stored.clusters):
        return f"Cluster {int(name) + 1}", stored.clusters[int(name)].symbols
    raise UnknownGroupError(f"Unknown group {group!r}")


@router.get("/relations/map", response_model=RelationsMap)
def get_map(
    lab: Lab,
    request: Request,
    universe: Annotated[Universe, Depends(get_universe)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    group: Annotated[str, Query(min_length=1, max_length=120)] = TRADING,
) -> RelationsMap:
    """The group's tree on the stored denoised matrix (module docstring)."""
    stored = lab.stored()
    if stored is None:
        raise NoRelationsError("Not computed yet: press Recompute")
    label, wanted = members_of(group, stored.summary, universe, watchlists)
    where = {s: i for i, s in enumerate(stored.symbols)}
    members = np.array(sorted({where[s] for s in wanted if s in where}), dtype=np.int64)
    sector = {r.symbol: r.sector for r in stored.summary.breaks}
    if len(members) == 0:
        return RelationsMap(group=group, label=label, size=0, nodes=[], edges=[])
    dist = relations.distance(stored.matrix)
    kept, edges = relations.group_tree(dist, members, _quant(request).map_nodes)
    nodes = [
        MapNode(
            symbol=stored.symbols[int(i)],
            sector=sector.get(stored.symbols[int(i)]),
            cluster=int(stored.labels[int(i)]),
        )
        for i in kept
    ]
    return RelationsMap(
        group=group,
        label=label,
        size=len(members),
        nodes=nodes,
        edges=[
            MapEdge(a=int(a), b=int(b), rho=float(stored.matrix[kept[a], kept[b]]))
            for a, b in edges.tolist()
        ],
    )


@router.get("/relations/series", response_model=RelationsSeries)
def get_series(
    lab: Lab, symbol: Annotated[str, Query(min_length=1, max_length=20)]
) -> RelationsSeries:
    """A scanned stock's rolling correlation with its ETF and its range's lower bound over the
    last year."""
    stored = lab.stored()
    if stored is None:
        raise NoRelationsError("Not computed yet: press Recompute")
    etf = next((r.etf for r in stored.summary.breaks if r.symbol == symbol), None)
    if etf is None or symbol not in stored.scanned:
        raise UnknownGroupError(f"{symbol} was not scanned (no sector ETF, or no bars)")
    k = stored.scanned.index(symbol)
    days = stored.days_tail
    return RelationsSeries(
        symbol=symbol,
        etf=etf,
        time=[date.fromordinal(int(d) + EPOCH).isoformat() for d in days],
        rho=_numbers(stored.rho_tail[k, -len(days) :]),
        lower=_numbers(stored.lower_tail[k, -len(days) :]),
    )


# ---------------------------------------------------------------- factor exposure


def exposure(
    days: IntArray,
    values: FloatArray,
    daily: Daily,
    universe: Universe,
    subject: str,
    q: Quant,
    last: int | None = None,
) -> FactorExposure:
    """The factor regression of the series ``values`` on its ``days`` (the last ``last``
    returns; all: None): returns over the days every series has (``app.analysis.factors``)."""
    names = list(factors.ETFS)
    closes: list[FloatArray] = []
    missing: list[str] = []
    for name in names:
        info = universe.resolve(factors.ETFS[name])
        frame = None if info is None else daily.get(info)
        if frame is None:
            missing.append(factors.ETFS[name])
            closes.append(np.full(len(days), np.nan))
        else:
            closes.append(on_days(days, frame))
    stacked = np.column_stack([values, *closes])
    ok = np.isfinite(stacked).all(axis=1) & (stacked > 0).all(axis=1)
    kept_days, prices = days[ok], stacked[ok]
    ret = prices[1:] / prices[:-1] - 1
    if last is not None:
        ret, kept_days = ret[-last:], kept_days[-(last + 1) :]
    y, spy = ret[:, 0], ret[:, 1]
    f = np.column_stack([spy, *(ret[:, k] - spy for k in range(2, ret.shape[1]))])
    fit = factors.regress(y, f, min_days=q.factor_min_days) if not missing else None
    years = (int(kept_days[-1]) - int(kept_days[0])) / 365.25 if len(kept_days) > 1 else 0.0
    per_year = len(y) / years if years > 0 else factors.BARS_A_YEAR
    parts = None if fit is None else factors.contributions(fit, y, f, per_year)
    rows: list[FactorRow] = []
    if fit is not None and parts is not None:
        rows.append(
            FactorRow(
                factor="alpha",
                label="Alpha",
                series="the intercept",
                coef=float(fit.coef[0]),
                t=finite(fit.t[0]),
                contribution=float(parts[0]),
            )
        )
        for k, name in enumerate(names, start=1):
            etf = factors.ETFS[name]
            rows.append(
                FactorRow(
                    factor=name,
                    label=factors.NAMES[name].capitalize(),
                    series=etf if name == "market" else f"{etf} - SPY",
                    coef=float(fit.coef[k]),
                    t=finite(fit.t[k]),
                    contribution=float(parts[k]),
                )
            )
    text = (
        f"No daily bars of {', '.join(missing)} here yet: they are downloading."
        if missing
        else factors.sentence(
            fit, parts, names, subject, per_year, len(y), q.factor_min_days, q.factor_t
        )
    )
    return FactorExposure(
        subject=subject,
        days=0 if fit is None else fit.days,
        start=None if len(kept_days) < 2 else _date(int(kept_days[0])),  # noqa: PLR2004
        end=None if len(kept_days) < 2 else _date(int(kept_days[-1])),  # noqa: PLR2004
        lags=None if fit is None else fit.lags,
        r2=None if fit is None else finite(fit.r2),
        mean=None if fit is None else fit.mean * per_year,
        per_year=None if fit is None else per_year,
        rows=rows,
        sentence=text,
        missing=missing,
        significant=q.factor_t,
    )


def last_per_day(days: IntArray, values: FloatArray) -> tuple[IntArray, FloatArray]:
    """The last value of each day (days ascending)."""
    if len(days) == 0:
        return days, values
    last = np.r_[days[1:] != days[:-1], True]
    return days[last], values[last]


@router.get("/relations/factors", response_model=FactorExposure)
def stock_factors(
    request: Request,
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    research: Research,
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
) -> FactorExposure:
    """A stock's daily returns over Settings > Quant's ``factor_window`` days; a stock of the
    research universe only (the breaks table's) resolves there (QB-D9)."""
    q = _quant(request)
    window = q.factor_window
    member = research.member(symbol)
    info = service.resolve(symbol) if member is None else member.info
    daily = Daily(service, queue, window + window // 5 + 10)
    frame = daily.get(info)
    if frame is None:
        raise daily.waiting()
    return exposure(
        frame.time // SECONDS_PER_DAY, frame.adj_close, daily, universe, info.symbol, q, window
    )


@router.post("/factors", response_model=FactorExposure)
def equity_factors(
    request: Request,
    body: EquityIn,
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> FactorExposure:
    """A strategy's equity (a backtest's ``days`` and ``equity``), its last value each day."""
    days, values = last_per_day(
        np.asarray(body.days, dtype=np.int64), np.asarray(body.equity, dtype=np.float64)
    )
    daily = Daily(service, queue, None)
    return exposure(days, values, daily, universe, body.subject, _quant(request))


def _date(day: int) -> date:
    return date.fromordinal(day + EPOCH)


def _numbers(a: FloatArray) -> list[float | None]:
    return [None if not np.isfinite(x) else float(x) for x in a.tolist()]
