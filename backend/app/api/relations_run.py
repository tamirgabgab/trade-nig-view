r"""The relationships lab's run (QB5, ADR 0149): the panel read from the bars cache, the math in
a worker process, the result stored for the screen and the alerts.

**The panel.** The days are the market's (SPY's daily bars) up to the last session closed by
now, the last ``Params.rows`` of them. The stocks are the members of the S&P 500 on that day
(``ResearchUniverse.on``: point in time) and the trading universe's US stocks; the sector ETFs
and SPY beside them. Each symbol's newest daily bars are read from the cache, one symbol at a time
(nothing downloads here: the backfill queue does that; offline, the fixtures); a member
missing from the research universe (``research_missing``: bars not its own, or none) is left
out. Live, the reads go through the backfill queue, which asks for a stale trading symbol (a
research member is read again after each NYSE close, QB-D8).

**The run** (Performance rules 1 to 5, QB_PLAN): the panel is read in the job's thread, then the
math runs in one worker process (spawned, the same on Windows and Linux), in stages a Cancel
can stop between: the matrix, its denoising and clusters (``app.analysis.relations``), then the
breaks in chunks of ``CHUNK`` stocks (``app.analysis.breaks``), then Benjamini-Hochberg over every
stock scanned (``app.backtest.evaluation.fdr``). The result is stored with ``computed_at``, a
hash of the panel and the settings' key: a summary in ``app.db`` (the screen reads it in a few
milliseconds) and the arrays (the matrix, the breaks' last year) in ``relations.npz``. A run whose
memory would pass Settings > Storage's limit is refused.

**By itself** (the user's answer, 2026-12-12): a thread looks every Settings > Market data's
background minutes (15; DEF12) and starts the job when the market has a session closed after the
stored one (once most stocks' bars have it), or Settings > Quant changed; an attempt that failed
or was cancelled waits for a new session or new settings (Recompute still runs it).
"""

from __future__ import annotations

import hashlib
import json
import logging
import multiprocessing
import threading
from collections.abc import Callable
from concurrent.futures import Future, ProcessPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import astuple, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.analysis import beta, breaks, relations
from app.analysis.sectors import log_returns
from app.api.jobs import Job, Jobs, Tick
from app.backtest.evaluation import FdrMethod, fdr
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.research import ResearchUniverse
from app.data.trading_calendar import calendar_for, nyse_hours
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError
from app.indicators.residual_mr import MARKET, SECTOR_ETFS, benchmark_of
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.models.settings import AppSettings
from app.models.symbols import Sector, SymbolInfo
from app.settings_live import background_seconds
from app.storage.documents import SCHEMA_VERSION, DocumentStore

logger = logging.getLogger(__name__)

JOB_KIND = "relations"
DOCUMENT = "latest"
ARRAYS = "relations.npz"
#: A stock in the matrix has bars on at least this share of the window's days.
MIN_COVERED = 0.95
#: Stocks per stage of the breaks (a Cancel waits for one stage at most).
CHUNK = 100
#: Bytes a cell of the panel may take over the run (the panel, its returns, the breaks' sorted
#: calibrations of one stock, the matrix): a bound for the memory check.
BYTES_A_CELL = 64

State = Literal["break", "outside", "inside", "no_range"]


class RelationsRunError(ChartLabError):
    status = 422
    code = "relations_unavailable"


@dataclass(frozen=True, slots=True)
class Params:
    """Settings > Quant's part the run reads (its key is stored with the result)."""

    source: Literal["returns", "residuals"]
    window: int
    break_window: int
    coverage: float
    history: int
    fdr_q: float
    fdr_method: FdrMethod
    regression: int  # the residuals' regression window (Settings > Quant's, as Residuals reads)
    min_rows: int  # a break's fewest calibration rows (DEF13)

    @classmethod
    def of(cls, s: AppSettings) -> Params:
        q = s.quant
        return cls(
            q.relations_source,
            q.relations_window,
            q.break_window,
            q.break_coverage,
            q.break_history,
            q.fdr_q,
            q.fdr_method,
            q.window,
            q.break_min_rows,
        )

    def key(self) -> str:
        return hashlib.sha1(repr(astuple(self)).encode()).hexdigest()[:12]  # noqa: S324 - a key

    @property
    def rows(self) -> int:
        """Days the run needs: the matrix's window (and QB1's before it), or the breaks' last
        year with the calibration and the two windows before it."""
        extra = self.regression if self.source == "residuals" else 0
        need = breaks.MEASURED + 2 * self.break_window + self.history
        return max(self.window + 1 + extra, need)


@dataclass(slots=True)
class Panel:
    days: IntArray  # days since 1970-01-01, ascending
    symbols: list[str]
    etf: list[str | None]  # each stock's sector ETF
    close: FloatArray  # days x stocks (adjusted; NaN: no bar)
    benchmarks: list[str]  # SPY first
    bench_close: FloatArray  # days x benchmarks
    left_out: dict[str, list[str]] = field(default_factory=dict[str, list[str]])

    def digest(self) -> str:
        h = hashlib.sha1(usedforsecurity=False)
        for a in (self.days, self.close, self.bench_close):
            h.update(np.ascontiguousarray(a).tobytes())
        h.update(json.dumps([self.symbols, self.etf, self.benchmarks]).encode())
        return h.hexdigest()[:16]


# ---------------------------------------------------------------- the worker's stages


@dataclass(slots=True)
class Matrix:
    kept: IntArray  # stocks in the matrix (indices into the panel's)
    left_out: dict[str, list[int]]
    matrix: FloatArray
    eigenvalues: FloatArray
    edge: float
    sigma2: float
    signals: int
    labels: IntArray


def matrix_stage(panel: Panel, p: Params) -> Matrix:
    """The matrix over the last ``p.window`` days (module docstring of ``relations``)."""
    r = log_returns(panel.close)[-p.window :]
    left: dict[str, list[int]] = {}
    if p.source == "residuals":
        rb = log_returns(panel.bench_close)
        market = rb[:, 0]
        series = np.full_like(r, np.nan)
        for i, etf in enumerate(panel.etf):
            if etf is None:
                left.setdefault("no sector: no residual", []).append(i)
                continue
            y = log_returns(panel.close[:, i])
            s = rb[:, panel.benchmarks.index(etf)]
            series[:, i] = beta.rolling_fit(y, market, s, p.regression).resid[-p.window :]
        r = series
    have = np.isfinite(r).sum(axis=0)
    # Bars present out of the window's trading days (QB-D7): a missing bar costs one day here,
    # not the two returns (or the window of residuals) it blanks. Residuals also need the
    # regression's days before the window: a stock listed inside them is short of residuals.
    span = p.window + (p.regression if p.source == "residuals" else 0)
    bars = np.isfinite(panel.close[-span:]).sum(axis=0)
    thin = bars < MIN_COVERED * span
    for i in np.flatnonzero(thin):
        if not any(i in v for v in left.values()):
            reason = f"bars on under {fmt(MIN_COVERED, 'fraction')} of the window's days"
            left.setdefault(reason, []).append(int(i))
    z = relations.standardise(r)
    flat = (np.abs(z).sum(axis=0) == 0) & ~thin
    for i in np.flatnonzero(flat):
        if not any(i in v for v in left.values()):
            left.setdefault("no spread in the window", []).append(int(i))
    kept = np.flatnonzero(~thin & ~flat & (have > 0))
    if len(kept) < 2:  # noqa: PLR2004 - a correlation needs two
        empty = np.zeros((0, 0))
        return Matrix(kept, left, empty, np.zeros(0), np.nan, np.nan, 0, np.zeros(0, np.int64))
    d = relations.denoise(relations.correlation(z[:, kept]), p.window)
    labels = relations.clusters(relations.distance(d.matrix), max(d.signals, 2))
    return Matrix(kept, left, d.matrix, d.eigenvalues, d.edge, d.sigma2, d.signals, labels)


@dataclass(slots=True)
class Breaks:
    rho: FloatArray
    lower: FloatArray  # on the correlation's scale
    p: FloatArray
    n: IntArray
    covered: IntArray
    measured: IntArray
    rho_tail: FloatArray  # stocks x MEASURED
    lower_tail: FloatArray


def _empty(m: int) -> Breaks:
    rows = breaks.MEASURED
    return Breaks(
        rho=np.full(m, np.nan),
        lower=np.full(m, np.nan),
        p=np.full(m, np.nan),
        n=np.zeros(m, np.int64),
        covered=np.zeros(m, np.int64),
        measured=np.zeros(m, np.int64),
        rho_tail=np.full((m, rows), np.nan),
        lower_tail=np.full((m, rows), np.nan),
    )


def breaks_stage(close: FloatArray, etf_close: FloatArray, p: Params) -> Breaks:
    """The breaks of a chunk of stocks (columns), each against its own ETF's column."""
    m = close.shape[1]
    rows = breaks.MEASURED
    out = _empty(m)
    r, rb = log_returns(close), log_returns(etf_close)
    for i in range(m):
        z = breaks.rolling_z(r[:, i], rb[:, i], p.break_window)
        w = breaks.walk(z, p.break_window, p.coverage, p.history, p.min_rows, rows)
        out.rho[i], out.lower[i] = np.tanh(z[-1]), np.tanh(w.lower[-1])
        out.p[i], out.n[i] = w.p[-1], w.n[-1]
        out.covered[i], out.measured[i] = breaks.measured(w, rows)
        tail = slice(len(z) - min(rows, len(z)), len(z))
        out.rho_tail[i, rows - (tail.stop - tail.start) :] = np.tanh(z[tail])
        out.lower_tail[i, rows - (tail.stop - tail.start) :] = np.tanh(w.lower[tail])
    return out


def states(rho: FloatArray, lower: FloatArray, q: FloatArray, fdr_q: float) -> list[State]:
    """Each stock's state: no range, inside, outside (below the range but not past BH), break."""
    out: list[State] = []
    for x, lo, qq in zip(rho.tolist(), lower.tolist(), q.tolist(), strict=True):
        if not (np.isfinite(x) and np.isfinite(lo)):
            out.append("no_range")
        elif x >= lo:
            out.append("inside")
        else:
            out.append("break" if qq <= fdr_q else "outside")
    return out


def scan_q(pvals: FloatArray, method: FdrMethod) -> FloatArray:
    """BH (or BY) q-values over the finite p-values; NaN elsewhere."""
    q = np.full(len(pvals), np.nan)
    ok = np.isfinite(pvals)
    q[ok] = fdr(pvals[ok], method)
    return q


# ---------------------------------------------------------------- what is stored


class SectorShare(BaseModel):
    sector: str
    count: int


class ClusterOut(BaseModel):
    id: int = Field(description="0 the largest")
    size: int
    symbols: list[str]
    sectors: list[SectorShare] = Field(description="Its members by sector, the most first")
    mean_rho: float | None = Field(description="The mean denoised correlation between members")


class BreakRow(BaseModel):
    symbol: str
    name: str
    sector: str | None
    etf: str
    cluster: int | None
    rho: float | None = Field(description="Its correlation with the ETF over the break window")
    lower: float | None = Field(description="The range's lower bound (one-sided)")
    p: float | None = Field(description="Its conformal p-value")
    q: float | None = Field(description="Its BH (or BY) q-value over every stock scanned")
    state: State
    calibration: int = Field(description="The calibration days behind the range")
    covered: int = Field(description="Days of its last year inside their own range")
    measured: int = Field(description="Days of its last year with a range")


class RelationsLeftOut(BaseModel):
    reason: str
    count: int
    symbols: list[str]


class RelationsSummary(BaseModel):
    computed_at: datetime
    as_of: date = Field(description="The last closed session the run saw")
    inputs: str = Field(description="A hash of the panel (the bars and the symbols)")
    settings: str = Field(description="The key of Settings > Quant's part it read")
    source: Literal["returns", "residuals"]
    window: int
    break_window: int
    coverage: float
    fdr_q: float
    fdr_method: FdrMethod
    stocks: int = Field(description="Stocks in the matrix")
    members: int = Field(description="Members of the S&P 500 on `as_of` (point in time)")
    left_out: list[RelationsLeftOut]
    signals: int = Field(description="Eigenvalues above lambda+: the clusters' count")
    edge: float | None = Field(description="Marchenko-Pastur's lambda+")
    sigma2: float | None
    eigenvalues: list[float] = Field(description="The largest (at most 20), descending")
    clusters: list[ClusterOut]
    breaks: list[BreakRow]
    covered: int = Field(description="Days inside their range over every stock's last year")
    measured: int


@dataclass(slots=True)
class Stored:
    summary: RelationsSummary
    symbols: list[str]  # the matrix's, in its order
    matrix: FloatArray
    labels: IntArray
    scanned: list[str]
    rho_tail: FloatArray
    lower_tail: FloatArray
    days_tail: IntArray


# ---------------------------------------------------------------- the service


class Relations:
    """The stored result, the job that makes it and the thread that starts it by itself."""

    def __init__(
        self,
        store: DocumentStore,
        folder: Path,
        service: BarService,
        queue: BackfillQueue,
        research: ResearchUniverse,
        universe: Universe,
        jobs: Jobs,
        settings: Callable[[], AppSettings],
        memory: Callable[[], float],
        *,
        thread: bool,
    ) -> None:
        self._store, self._folder = store, folder
        self._service, self._queue = service, queue
        self._research, self._universe, self._jobs = research, universe, jobs
        self._settings, self._memory = settings, memory
        self._lock = threading.Lock()
        self._cached: Stored | None = None
        self._tried: tuple[str, date] | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        if thread:
            self._thread = threading.Thread(target=self._loop, daemon=True, name="relations")
            self._thread.start()

    # ------------------------------------------------------------ reading

    def summary(self) -> RelationsSummary | None:
        found = self._store.get(DOCUMENT)
        if found is None:
            return None
        return RelationsSummary.model_validate(found[1]["summary"])

    def stored(self) -> Stored | None:
        """The summary and its arrays (read once per run, then kept)."""
        summary = self.summary()
        if summary is None:
            return None
        with self._lock:
            if self._cached is not None and self._cached.summary == summary:
                return self._cached
            path = self._folder / ARRAYS
            if not path.exists():
                return None
            with np.load(path, allow_pickle=False) as a:
                if str(a["computed_at"]) != summary.computed_at.isoformat():
                    return None  # a run between saving its arrays and its summary
                self._cached = Stored(
                    summary,
                    a["symbols"].tolist(),
                    a["matrix"],
                    a["labels"],
                    a["scanned"].tolist(),
                    a["rho_tail"],
                    a["lower_tail"],
                    a["days_tail"],
                )
            return self._cached

    def running(self) -> Job | None:
        job = self._jobs.last.get(JOB_KIND)
        return job if job is not None and job.ended is None else None

    def stale(self, summary: RelationsSummary) -> bool:
        """Settings > Quant changed since the stored run."""
        return summary.settings != Params.of(self._settings()).key()

    # ------------------------------------------------------------ the run

    def start(self) -> Job:
        """A new run, or the one already running (a click during the nightly run joins it)."""
        with self._lock:
            return self.running() or self._jobs.start(JOB_KIND, self.run)

    def run(self, tick: Tick) -> RelationsSummary:
        p = Params.of(self._settings())
        panel, members = self._panel(p, tick)
        need = BYTES_A_CELL * panel.close.size + 8 * len(panel.symbols) ** 2
        if need > self._memory():
            raise RelationsRunError(
                f"{fmt(len(panel.symbols), 'count')} stocks over {fmt(len(panel.days), 'count')} "
                f"days need about {fmt(need / 1e9, 'number')} GB, "
                f"{fmt(self._memory() / 1e9, 'number')} GB at most (Settings > Storage)"
            )
        scanned = [i for i, e in enumerate(panel.etf) if e is not None]
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=1, mp_context=context) as pool:
            try:
                matrix = wait_for(pool.submit(matrix_stage, panel, p), tick, 0.3)
                tick(0.5)
                parts: list[Breaks] = []
                chunks = [scanned[k : k + CHUNK] for k in range(0, len(scanned), CHUNK)]
                for c, chunk in enumerate(chunks):
                    cols = [panel.benchmarks.index(str(panel.etf[i])) for i in chunk]
                    job = pool.submit(
                        breaks_stage, panel.close[:, chunk], panel.bench_close[:, cols], p
                    )
                    parts.append(wait_for(job, tick, 0.5 + 0.45 * c / max(len(chunks), 1)))
                    tick(0.5 + 0.45 * (c + 1) / max(len(chunks), 1))
            except BaseException:
                pool.shutdown(wait=False, cancel_futures=True)
                raise
        found = _joined(parts, len(scanned))
        q = scan_q(found.p, p.fdr_method)
        summary = self._summary(panel, members, p, matrix, scanned, found, q)
        self._save(summary, panel, matrix, scanned, found)
        tick(1.0)
        return summary

    def due(self) -> tuple[str, date] | None:
        """The attempt to start by itself (the settings' key and the newest closed session), or
        None: no job running, a session closed after the stored one or the settings moved, the
        stocks' bars have caught up with that session, and this attempt has not already failed
        or been cancelled."""
        if self.running() is not None:
            return None
        market = self._universe.resolve(MARKET)
        frame = None if market is None else self._frame(market, 5)
        last = (
            np.zeros(0, np.int64) if frame is None else closed_days(frame.time // SECONDS_PER_DAY)
        )
        if len(last) == 0:
            return None
        newest = date.fromordinal(int(last[-1]) + EPOCH)
        attempt = (Params.of(self._settings()).key(), newest)
        summary = self.summary()
        if attempt == self._tried or (
            summary is not None and newest <= summary.as_of and not self.stale(summary)
        ):
            return None
        if (summary is None or newest > summary.as_of) and not self._caught_up(newest):
            return None
        return attempt

    def _caught_up(self, newest: date) -> bool:
        """95% of the stocks with bars (those ``_panel`` keeps) have one on ``newest``, so a run
        after the close does not see yesterday's bars. Reading through the queue asks it for a
        stale trading symbol; a research member is read again after each close (after Load,
        QB-D8), so after the close the run waits for the members' new day. Before Load, the
        trading stocks alone."""
        missing = self._queue.research_missing()
        stocks = self._stocks(set(self._research.on(newest)))
        frames = [self._frame(info, 1) for s, info in stocks.items() if s not in missing]
        have = [f for f in frames if f is not None]
        day = newest.toordinal() - EPOCH
        fresh = sum(int(f.time[-1]) // SECONDS_PER_DAY >= day for f in have)
        return len(have) > 0 and fresh >= MIN_COVERED * len(have)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(5)

    def _loop(self) -> None:
        self._stop.wait(60)  # not at the start: the app opens first
        while not self._stop.is_set():
            try:
                attempt = self.due()
                if attempt is not None:
                    self._tried = attempt  # a failed or cancelled attempt waits for a new one
                    self.start()
            except Exception:  # the thread outlives anything (a locked app.db)
                logger.exception("Starting the relationships run failed")
            self._stop.wait(background_seconds(self._settings))

    # ------------------------------------------------------------ the panel

    def _frame(self, info: SymbolInfo, tail: int) -> BarFrame | None:
        try:
            if self._queue.live:  # through the queue: it refreshes a stale symbol
                cached = self._queue.daily(info, tail)
                return None if cached is None or len(cached.frame) == 0 else cached.frame
            frame = self._service.daily(info).frame
            return frame.take(slice(-tail, None)) if len(frame) else None
        except ChartLabError:
            return None

    def _panel(self, p: Params, tick: Tick) -> tuple[Panel, int]:
        market = self._universe.resolve(MARKET)
        if market is None:
            raise RelationsRunError(f"{MARKET} is not in the universe: no market days")
        slack = p.rows + p.rows // 10 + 10  # a symbol's own tail: its holidays and gaps
        spy = self._frame(market, slack)
        if spy is None:
            raise RelationsRunError(f"No daily bars of {MARKET} yet: they are downloading")
        days = closed_days(spy.time // SECONDS_PER_DAY)[-p.rows :]
        if len(days) < p.window + 1:
            raise RelationsRunError(
                f"{MARKET} has {fmt(len(days), 'count')} closed sessions, "
                f"the window needs {fmt(p.window + 1, 'count')}"
            )
        end = date.fromordinal(int(days[-1]) + EPOCH)
        missing = self._queue.research_missing()
        on = set(self._research.on(end))
        infos = self._stocks(on)
        bench = [MARKET, *sorted(set(SECTOR_ETFS.values()))]
        bench_close = np.full((len(days), len(bench)), np.nan)
        for j, symbol in enumerate(bench):
            info = self._universe.resolve(symbol)
            frame = None if info is None else self._frame(info, slack)
            if frame is not None:
                bench_close[:, j] = on_days(days, frame)
        symbols: list[str] = []
        etfs: list[str | None] = []
        columns: list[FloatArray] = []
        left: dict[str, list[str]] = {}
        for k, (symbol, info) in enumerate(infos.items()):
            if k % 50 == 0:
                tick(0.3 * k / max(len(infos), 1))
            if symbol in missing:
                left.setdefault("missing from the research universe (QB4)", []).append(symbol)
                continue
            frame = self._frame(info, slack)
            if frame is None:
                left.setdefault("no daily bars yet", []).append(symbol)
                continue
            etf = benchmark_of(info)
            if etf is not None and np.isnan(bench_close[:, bench.index(etf)]).all():
                etf = None
            symbols.append(symbol)
            etfs.append(etf)
            columns.append(on_days(days, frame))
        close = np.column_stack(columns) if columns else np.zeros((len(days), 0))
        panel = Panel(days, symbols, etfs, close, bench, bench_close, left)
        return panel, len(on)

    def _stocks(self, on: set[str]) -> dict[str, SymbolInfo]:
        """The research universe's members on the end day, then the trading universe's US stocks."""
        infos = {m.info.symbol: m.info for m in self._research.members if m.info.symbol in on}
        for info in self._universe.symbols:
            if info.type == "stock" and info.currency == "USD" and calendar_for(info) == "nyse":
                infos.setdefault(info.symbol, info)
        return infos

    # ------------------------------------------------------------ storing

    def _summary(
        self,
        panel: Panel,
        members: int,
        p: Params,
        m: Matrix,
        scanned: list[int],
        b: Breaks,
        q: FloatArray,
    ) -> RelationsSummary:
        names = {s.symbol: s for s in (*self._research.etfs, *self._universe.symbols)}
        for member in self._research.members:
            names.setdefault(member.info.symbol, member.info)
        sector_of = {s: _sector(names.get(s)) for s in panel.symbols}
        cluster_of = {panel.symbols[int(i)]: int(c) for i, c in zip(m.kept, m.labels, strict=True)}
        clusters: list[ClusterOut] = []
        for c in range(int(m.labels.max()) + 1 if len(m.labels) else 0):
            idx = np.flatnonzero(m.labels == c)
            members_ = [panel.symbols[int(m.kept[i])] for i in idx]
            counts: dict[str, int] = {}
            for s in members_:
                key = sector_of[s] or "No sector"
                counts[key] = counts.get(key, 0) + 1
            sub = m.matrix[np.ix_(idx, idx)]
            off = sub[~np.eye(len(idx), dtype=bool)]
            clusters.append(
                ClusterOut(
                    id=c,
                    size=len(idx),
                    symbols=members_,
                    sectors=[
                        SectorShare(sector=k, count=v)
                        for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
                    ],
                    mean_rho=float(off.mean()) if len(off) else None,
                )
            )
        found = states(b.rho, b.lower, q, p.fdr_q)
        rows = [
            BreakRow(
                symbol=panel.symbols[i],
                name=names[panel.symbols[i]].name if panel.symbols[i] in names else "",
                sector=sector_of[panel.symbols[i]],
                etf=str(panel.etf[i]),
                cluster=cluster_of.get(panel.symbols[i]),
                rho=finite(b.rho[k]),
                lower=finite(b.lower[k]),
                p=finite(b.p[k]),
                q=finite(q[k]),
                state=found[k],
                calibration=int(b.n[k]),
                covered=int(b.covered[k]),
                measured=int(b.measured[k]),
            )
            for k, i in enumerate(scanned)
        ]
        left = {**panel.left_out}
        for reason, idx in m.left_out.items():
            left.setdefault(reason, []).extend(panel.symbols[i] for i in idx)
        return RelationsSummary(
            computed_at=datetime.now(UTC),
            as_of=date.fromordinal(int(panel.days[-1]) + EPOCH),
            inputs=panel.digest(),
            settings=p.key(),
            source=p.source,
            window=p.window,
            break_window=p.break_window,
            coverage=p.coverage,
            fdr_q=p.fdr_q,
            fdr_method=p.fdr_method,
            stocks=len(m.kept),
            members=members,
            left_out=[
                RelationsLeftOut(reason=k, count=len(v), symbols=v[:50]) for k, v in left.items()
            ],
            signals=m.signals,
            edge=finite(m.edge),
            sigma2=finite(m.sigma2),
            eigenvalues=[float(x) for x in m.eigenvalues[:20]],
            clusters=clusters,
            breaks=rows,
            covered=int(b.covered.sum()),
            measured=int(b.measured.sum()),
        )

    def _save(
        self, summary: RelationsSummary, panel: Panel, m: Matrix, scanned: list[int], b: Breaks
    ) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        part = self._folder / f"{ARRAYS}.part"
        with part.open("wb") as handle:
            np.savez(
                handle,
                computed_at=np.array(summary.computed_at.isoformat()),
                symbols=np.array([panel.symbols[int(i)] for i in m.kept], dtype=str),
                matrix=m.matrix,
                labels=m.labels,
                scanned=np.array([panel.symbols[i] for i in scanned], dtype=str),
                rho_tail=b.rho_tail,
                lower_tail=b.lower_tail,
                days_tail=panel.days[-breaks.MEASURED :],
            )
        part.replace(self._folder / ARRAYS)
        found = self._store.get(DOCUMENT)
        self._store.put(
            DOCUMENT,
            0 if found is None else found[0],
            {"schema_version": SCHEMA_VERSION, "summary": summary.model_dump(mode="json")},
        )


EPOCH = date(1970, 1, 1).toordinal()


def wait_for[T](future: Future[T], tick: Tick, done: float) -> T:
    """The stage's result, ticking (so a Cancel stops the run) while it runs."""
    while True:
        try:
            return future.result(timeout=0.25)
        except FutureTimeout:
            tick(done)


def _joined(parts: list[Breaks], m: int) -> Breaks:
    if not parts:
        return _empty(m)
    return Breaks(**{f: np.concatenate([getattr(x, f) for x in parts]) for f in Breaks.__slots__})


def closed_days(days: IntArray) -> IntArray:
    """The days whose NYSE session closed by now (a day the calendar does not know stays: the
    fixtures' synthetic days)."""
    session_day, _, closes = nyse_hours()
    now = datetime.now(UTC).timestamp()
    i = np.searchsorted(session_day, days)
    known = (i < len(session_day)) & (session_day[np.minimum(i, len(session_day) - 1)] == days)
    open_ = np.zeros(len(days), dtype=bool)
    open_[known] = closes[i[known]] > now
    return days[~open_]


def on_days(days: IntArray, frame: BarFrame) -> FloatArray:
    """The frame's adjusted closes on ``days`` (NaN where it has no bar)."""
    out = np.full(len(days), np.nan)
    own = frame.time // SECONDS_PER_DAY
    if len(own) == 0:
        return out
    i = np.minimum(np.searchsorted(own, days), len(own) - 1)
    hit = own[i] == days
    out[hit] = frame.adj_close[i[hit]]
    return out


def _sector(info: SymbolInfo | None) -> Sector | None:
    return None if info is None else info.sector


def finite(x: float) -> float | None:
    x = float(x)
    return x if np.isfinite(x) else None
