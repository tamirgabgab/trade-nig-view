"""The backfill queue (E1, ADR 0066): every symbol's history, downloaded in the background.

One job at a time, in this order (the newest data first):

1. **Asked**: the daily bars of a symbol a reader found missing or stale (``daily``: the quotes
   and the sector views read the cache only and never download), the latest asked first.
2. **Daily**: every market symbol's daily bars, once per run of the app.
3. **Corporate actions**: Alpaca's list against Yahoo's (A4b) for every US stock and ETF, once
   a day; the result is stored, so the table of all symbols reads no provider.
4. **Intraday**, only while running (Start; kept across restarts until Pause): the newest window
   of every US symbol's ``1h`` and ``5m`` series, and of ``1m`` for the symbols marked; then
   older chunks, always of the series that reaches back the least, so every symbol has its last
   year before any has 2016. A series is complete at Alpaca's first day (2016-01-01).

**Resumable.** The depth of a series is what the bar cache's ``coverage`` says, so a restart
continues where the last chunk ended. Only intent is stored (``app.db``, table ``backfill``):
whether it runs, the symbols marked for ``1m``, each symbol's last error and the stored
corporate-actions summaries.

**Rate-limited.** Alpaca's calls run as background calls on the provider's own token bucket:
each page waits while a chart loads. Yahoo's go through its bucket (2 a second).

**Back-off.** A failed job waits :math:`\\min(3600, 60 \\cdot 2^{k-1})` s before its retry
:math:`k` (``scripts/backfill`` gives it up after ``MAX_FAILS``, so the run ends; the app keeps
trying once an hour); after :math:`s` failures in a row the queue itself waits
:math:`w/2 + U(0, w/2)` s, with :math:`w = \\min(600, 10 \\cdot 2^{s-1})`.
While every provider of a job is paused by its circuit breaker the queue waits and runs nothing:
its retries must not keep the chart's provider closed.

**One queue at a time.** The app and ``scripts/backfill`` (this module's ``main``, the same
queue without the app) each hold ``data/backfill.lock`` while they download intraday bars: two
processes have two token buckets, and together they would pass Alpaca's 200 calls a minute.
"""

from __future__ import annotations

import logging
import random
import shutil
import sqlite3
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal, cast

import numpy as np

from app.data.bar_service import BarService, CachedBars
from app.data.cache.bar_cache import Coverage
from app.data.corporate_actions import CorporateActions
from app.data.providers.alpaca import HISTORY_START, AlpacaProvider, serves
from app.data.trading_calendar import sessions
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError, RevisionConflictError
from app.models.bars import Interval, ts_to_date
from app.models.symbols import SymbolInfo
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

logger = logging.getLogger(__name__)

INTRADAY = (Interval.H1, Interval.MIN5, Interval.MIN1)
"""The series backfilled to 2016, longest bars first; ``1m`` only for the symbols marked."""
BYTES_PER_BAR = 100
"""Disk a cached bar takes, index included: the measured 60 to 100 MB of ten years of ``1m``
bars (ADR 0042), rounded up so the estimate shown before ``1m`` starts is not too low."""
MINUTES_PER_SESSION = 390
JOB_WAIT_S, JOB_WAIT_MAX_S = 60.0, 3600.0
WAIT_S, WAIT_MAX_S = 10.0, 600.0
MAX_FAILS = 5
PAUSED_WAIT_S = 30.0
"""Between two looks at a paused provider, or at another process's lock."""
STATE = "state"

Kind = Literal["daily", "actions", "refresh", "extend"]
RowState = Literal["running", "error", "done", "queued", "idle"]


class NotBackfillableError(ChartLabError):
    status = 422
    code = "not_backfillable"


@dataclass(frozen=True, slots=True)
class Job:
    kind: Kind
    symbol: str
    base: Interval = Interval.D1


@dataclass(frozen=True, slots=True)
class Depth:
    """How far back a cached series goes."""

    covered_from: date  # the first date asked of the provider
    first: date | None  # the oldest bar there is (a symbol listed later has none before)
    source: str
    complete: bool


@dataclass(frozen=True, slots=True)
class Row:
    info: SymbolInfo
    daily: Depth | None
    intraday: dict[Interval, Depth | None]  # the series a provider can backfill
    marked: bool
    minute_bytes: int | None  # disk the rest of its 1m series would take
    state: RowState
    error: str | None
    error_series: str | None
    error_at: int | None


@dataclass(frozen=True, slots=True)
class Status:
    available: bool  # a provider backfills intraday bars (Alpaca, not OFFLINE)
    running: bool
    blocked: bool  # another process holds the lock
    current: Job | None
    done_days: int
    total_days: int
    free_bytes: int
    rows: list[Row]


@dataclass(frozen=True, slots=True)
class ActionsSummary:
    info: SymbolInfo
    checked: date | None
    dividends: int
    splits: int
    disagreements: int
    other: int
    error: str | None


class FileLock:
    """A lock between processes that the system drops when its holder dies: an exclusive
    transaction on a SQLite file of its own (the standard library, the same on Windows)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._conn: sqlite3.Connection | None = None

    def acquire(self) -> bool:
        if self._conn is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=0, isolation_level=None, check_same_thread=False)
        try:
            conn.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            conn.close()
            return False
        self._conn = conn
        return True

    def release(self) -> None:
        if self._conn is not None:
            self._conn.close()  # ends the transaction
            self._conn = None


def _utc_today() -> date:
    return datetime.now(UTC).date()


def minute_bars(start: date, end: date) -> int:
    """``1m`` bars of the NYSE sessions from ``start`` to ``end`` (inclusive; a half day counts
    as a whole one, so the estimate is a little high)."""
    days, _, _ = sessions("nyse")
    epoch = date(1970, 1, 1).toordinal()
    first, last = start.toordinal() - epoch, end.toordinal() - epoch
    count = int(np.searchsorted(days, last, side="right") - np.searchsorted(days, first))
    return max(count, 0) * MINUTES_PER_SESSION


class BackfillQueue:
    """The worker and its intent. ``step`` runs one job, so tests drive it without a thread."""

    def __init__(
        self,
        service: BarService,
        universe: Universe,
        store: DocumentStore,
        lock: FileLock,
        *,
        actions: CorporateActions | None = None,
        background: Callable[[], AbstractContextManager[None]] = nullcontext,
        always: bool = False,
        clock: Callable[[], float] = time.time,
        today: Callable[[], date] = _utc_today,
        rng: random.Random | None = None,
        on_job: Callable[[Job, str | None], None] | None = None,
    ) -> None:
        self._service = service
        self._symbols = universe.symbols  # the curated list: synthetic symbols download nothing
        self._by_symbol = {s.symbol: s for s in self._symbols}
        self._store = store
        self._file_lock = lock
        self._actions = actions
        self._background = background
        self._always = always  # scripts/backfill: intraday whatever the stored "running" says
        self._clock = clock
        self._today = today
        self._rng = rng or random.Random()  # noqa: S311 - jitter, not cryptography
        self._on_job = on_job
        self._wake = threading.Condition()
        self._dirty = False  # something was asked since the last step
        self._stop = False
        self._thread: threading.Thread | None = None
        self._asked: dict[str, None] = {}  # an ordered set, the latest asked last
        self._daily_done: set[str] = set()
        self._daily_failed: dict[str, str] = {}  # the reason, until a download succeeds
        self._refreshed: set[Job] = set()
        self._fails: dict[Job, int] = {}
        self._retry_at: dict[Job, float] = {}
        self._streak = 0
        self._current: Job | None = None
        self._blocked = False
        #: The worker thread runs (not with OFFLINE=1): readers leave the downloading to it.
        self.live = False
        #: A provider backfills intraday bars (Alpaca among the providers, not OFFLINE).
        self.available = any(self._targets(info, marked=True) for info in self._symbols)

    # ------------------------------------------------------------------ what readers call

    def daily(self, info: SymbolInfo) -> CachedBars | None:
        """The cached daily bars of ``info`` with no download: None while there are none. Missing
        or past their refresh interval, they are asked of the queue; ``stale`` only once that
        refresh failed. Raises DataUnavailableError when there are none and the download failed
        (the queue keeps trying)."""
        cached = self._service.cached(info, Interval.D1)
        if cached is None or cached.stale:
            self.request(info.symbol)
        failed = self._daily_failed.get(info.symbol)
        if cached is None:
            if failed is not None:
                raise DataUnavailableError(failed)
            return None
        return replace(cached, stale=cached.stale and failed is not None)

    def request(self, symbol: str) -> None:
        """Download or refresh ``symbol``'s daily bars next."""
        if symbol not in self._by_symbol:
            return
        with self._wake:
            self._asked.pop(symbol, None)
            self._asked[symbol] = None
            self._touch()

    def start(self) -> None:
        """Run the intraday backfill (kept across restarts); failed jobs get a new try."""
        self._mutate(lambda d: d.update(running=True))
        with self._wake:
            self._fails.clear()
            self._retry_at.clear()
            self._streak = 0
            self._touch()

    def pause(self) -> None:
        """Stop after the job that is running; daily bars keep refreshing."""
        self._mutate(lambda d: d.update(running=False))
        with self._wake:
            self._touch()

    def mark(self, symbols: Sequence[str]) -> None:
        """The symbols whose ``1m`` bars are backfilled to 2016 (the whole list)."""
        marked: list[str] = []
        for symbol in dict.fromkeys(symbols):
            info = self._by_symbol.get(symbol)
            if info is None or not self._service.backfills(info, Interval.MIN1):
                raise NotBackfillableError(f"No provider has 1m bars of {symbol} back to 2016")
            marked.append(info.symbol)
        self._mutate(lambda d: d.update(minute=marked))
        with self._wake:
            self._touch()

    def status(self) -> Status:
        state = self._state()
        today = self._today()
        marked = set(_strings(state.get("minute")))
        errors = _records(state.get("errors"))
        running = bool(state.get("running"))
        current = self._current
        depths = self._service.depths()
        span = (today - HISTORY_START).days
        done_days = total_days = 0
        rows: list[Row] = []
        for info in self._symbols:
            daily = self._depth(depths.get((info.symbol, Interval.D1.value)), Interval.D1)
            intraday = {
                b: self._depth(depths.get((info.symbol, b.value)), b)
                for b in INTRADAY
                if self._backfills(info, b)
            }
            targets = self._targets(info, marked=info.symbol in marked)
            for base in targets:
                depth = intraday[base]
                total_days += span
                if depth is not None:
                    reached = span if depth.complete else (today - depth.covered_from).days
                    done_days += min(reached, span)
            reached_all = daily is not None and all(
                (d := intraday[b]) is not None and d.complete for b in targets
            )
            error = errors.get(info.symbol)
            row_state: RowState = (
                "running"
                if current is not None and current.symbol == info.symbol
                else "error"
                if error is not None
                else "done"
                if reached_all
                else "queued"
                if self.live and (daily is None or (running and bool(targets)))
                else "idle"
            )
            left: int | None = None
            if Interval.MIN1 in intraday:
                minute = intraday[Interval.MIN1]
                until = today if minute is None else minute.covered_from
                complete = minute is not None and minute.complete
                left = 0 if complete else minute_bars(HISTORY_START, until) * BYTES_PER_BAR
            rows.append(
                Row(
                    info=info,
                    daily=daily,
                    intraday=intraday,
                    marked=info.symbol in marked,
                    minute_bytes=left,
                    state=row_state,
                    error=None if error is None else str(error.get("text", "")),
                    error_series=None if error is None else str(error.get("series", "")),
                    error_at=None if error is None else _int(error.get("at")),
                )
            )
        return Status(
            available=self.available,
            running=running,
            blocked=self._blocked,
            current=current,
            done_days=done_days,
            total_days=total_days,
            free_bytes=shutil.disk_usage(self._file_lock.path.parent).free,
            rows=rows,
        )

    def actions_summary(self) -> list[ActionsSummary]:
        """The stored corporate-actions check of every US stock and ETF (None: not yet)."""
        stored = _records(self._state().get("actions"))
        out: list[ActionsSummary] = []
        for info in self._symbols:
            if not serves(info):
                continue
            row = stored.get(info.symbol, {})
            checked = row.get("checked")
            error = row.get("error")
            out.append(
                ActionsSummary(
                    info=info,
                    checked=date.fromisoformat(checked) if isinstance(checked, str) else None,
                    dividends=_int(row.get("dividends")) or 0,
                    splits=_int(row.get("splits")) or 0,
                    disagreements=_int(row.get("disagreements")) or 0,
                    other=_int(row.get("other")) or 0,
                    error=error if isinstance(error, str) else None,
                )
            )
        return out

    # ------------------------------------------------------------------ the worker

    def open(self) -> None:
        """Start the worker thread (the app; ``run`` is the same loop without one)."""
        self.live = True
        self._thread = threading.Thread(target=self._work, daemon=True, name="backfill")
        self._thread.start()

    def stop(self, timeout: float = 30) -> None:
        with self._wake:
            self._stop = True
            self._wake.notify_all()
        if self._thread is not None:
            self._thread.join(timeout)
        self._file_lock.release()
        if self._thread is None or not self._thread.is_alive():
            self._store.close()  # a chunk still downloading past the timeout writes its end

    def run(self) -> None:
        """Every job until none is left (``scripts/backfill``); Ctrl+C ends it between pages."""
        while (delay := self.step()) is not None:
            time.sleep(delay)

    def _work(self) -> None:
        while True:
            delay = self.step()
            with self._wake:
                if not self._stop and not self._dirty and delay != 0:
                    self._wake.wait(delay)
                if self._stop:
                    return
                self._dirty = False

    def step(self) -> float | None:
        """Run the next job. Returns the seconds to wait before the next step, or None when
        nothing is left until something is asked."""
        now = self._clock()
        job, wake_at = self._next(self._state(), now)
        if job is None:
            return None if wake_at is None else max(wake_at - now, 0.0)
        info = self._by_symbol[job.symbol]
        if self._service.paused(info, job.base):
            return PAUSED_WAIT_S
        self._current = job
        try:
            error = self._run(job, info)
        except Exception as exc:  # the worker outlives a job (a full disk, a bug)
            logger.exception("Backfill job %s failed", job)
            error = str(exc) or type(exc).__name__
        finally:
            self._current = None
        if self._on_job is not None:
            self._on_job(job, error)
        series = "actions" if job.kind == "actions" else job.base.value
        if error is None:
            self._fails.pop(job, None)
            self._retry_at.pop(job, None)
            self._streak = 0
            self._clear_error(job.symbol, series)
            return 0.0
        logger.warning("Backfill of %s %s: %s", job.symbol, series, error)
        at = int(now)
        self._mutate(
            lambda d: _records(d.setdefault("errors", {})).update(
                {job.symbol: {"series": series, "text": error, "at": at}}
            )
        )
        fails = self._fails[job] = self._fails.get(job, 0) + 1
        self._retry_at[job] = now + min(JOB_WAIT_MAX_S, JOB_WAIT_S * 2 ** (fails - 1))
        self._streak += 1
        wait = min(WAIT_MAX_S, WAIT_S * 2 ** (self._streak - 1))
        return wait / 2 + self._rng.uniform(0.0, wait / 2)

    def _next(self, state: Document, now: float) -> tuple[Job | None, float | None]:
        """(the first wanted job that may run now, when the earliest waiting one may)."""
        wake_at: float | None = None
        for job in self._wanted(state):
            if self._always and self._fails.get(job, 0) >= MAX_FAILS:
                continue  # scripts/backfill ends; the app keeps trying, an hour apart
            retry_at = self._retry_at.get(job, 0.0)
            if retry_at <= now:
                return job, None
            wake_at = retry_at if wake_at is None else min(wake_at, retry_at)
        if self._blocked:
            wake_at = now + PAUSED_WAIT_S if wake_at is None else min(wake_at, now + PAUSED_WAIT_S)
        return None, wake_at

    def _wanted(self, state: Document) -> Iterator[Job]:
        """The jobs still to do, in order (see the module's docstring)."""
        with self._wake:
            asked = list(reversed(self._asked))
        yield from (Job("daily", symbol) for symbol in asked)
        yield from (
            Job("daily", s.symbol) for s in self._symbols if s.symbol not in self._daily_done
        )
        if self._actions is not None:
            today = self._today().isoformat()
            stored = _records(state.get("actions"))
            for info in self._symbols:
                if serves(info) and stored.get(info.symbol, {}).get("checked") != today:
                    yield Job("actions", info.symbol)
        wanted = self.available and (self._always or bool(state.get("running")))
        self._blocked = wanted and not self._file_lock.acquire()
        if wanted and not self._blocked:
            yield from self._intraday(set(_strings(state.get("minute"))))
        self._file_lock.release()  # nothing to download now: another process may

    def _intraday(self, marked: set[str]) -> Iterator[Job]:
        """Each series' newest window once a run, then older chunks, the shallowest series first."""
        series = [
            (info, base)
            for base in INTRADAY
            for info in self._symbols
            if base in self._targets(info, marked=info.symbol in marked)
        ]
        for info, base in series:
            job = Job("refresh", info.symbol, base)
            if job not in self._refreshed:
                yield job
        older: list[tuple[int, int, Job]] = []
        depths = self._service.depths()
        for order, (info, base) in enumerate(series):
            coverage, _ = depths.get((info.symbol, base.value), (None, None))
            if coverage is not None and self._service.extendable(coverage):
                older.append((-coverage.start_ts, order, Job("extend", info.symbol, base)))
        yield from (job for _, _, job in sorted(older))

    def _run(self, job: Job, info: SymbolInfo) -> str | None:
        """Do ``job``; the error text when it failed."""
        try:
            if job.kind == "daily":
                return self._refresh_daily(info)
            if job.kind == "actions" and self._actions is not None:
                return self._check_actions(self._actions, info)
            with self._background():
                if job.kind == "refresh":
                    error = _refresh_error(self._service.history(info, job.base))
                    if error is None:
                        self._refreshed.add(job)
                    return error
                # False never comes while a series is extendable: an error, so it is not spun on.
                grew = self._service.extend_back(info, job.base)
                return None if grew else "no older bars came"
        except DataUnavailableError as exc:
            return exc.detail

    def _refresh_daily(self, info: SymbolInfo) -> str | None:
        try:
            cached = self._service.daily(info)
        except DataUnavailableError as exc:
            self._daily_failed[info.symbol] = exc.detail
            raise
        with self._wake:
            self._asked.pop(info.symbol, None)
        error = _refresh_error(cached)
        if error is None:
            self._daily_done.add(info.symbol)
            self._daily_failed.pop(info.symbol, None)
        else:
            self._daily_failed[info.symbol] = error
        return error

    def _check_actions(self, actions: CorporateActions, info: SymbolInfo) -> str | None:
        try:
            check = actions.check(info)
        except DataUnavailableError as exc:
            row: dict[str, object] = {"checked": None, "error": exc.detail}
        else:
            row = {
                "checked": self._today().isoformat(),
                "dividends": sum(r.kind == "dividend" for r in check.rows),
                "splits": sum(r.kind == "split" for r in check.rows),
                "disagreements": check.disagreements,
                "other": len(check.other),
                "error": None,
            }
        self._mutate(lambda d: _records(d.setdefault("actions", {})).update({info.symbol: row}))
        error = row["error"]
        return error if isinstance(error, str) else None

    # ------------------------------------------------------------------ helpers

    def _backfills(self, info: SymbolInfo, base: Interval) -> bool:
        return self._service.backfills(info, base)

    def _targets(self, info: SymbolInfo, *, marked: bool) -> list[Interval]:
        """The intraday series of ``info`` the queue takes back to 2016."""
        return [
            b for b in INTRADAY if (b is not Interval.MIN1 or marked) and self._backfills(info, b)
        ]

    def _depth(self, held: tuple[Coverage, int | None] | None, base: Interval) -> Depth | None:
        if held is None:
            return None
        coverage, first = held
        return Depth(
            covered_from=ts_to_date(coverage.start_ts),
            first=None if first is None else ts_to_date(first),
            source=coverage.source,
            complete=not base.is_intraday
            or (coverage.source == AlpacaProvider.id and not self._service.extendable(coverage)),
        )

    def _touch(self) -> None:
        self._dirty = True
        self._wake.notify_all()

    def _state(self) -> Document:
        found = self._store.get(STATE)
        return {} if found is None else found[1]

    def _mutate(self, change: Callable[[Document], object]) -> None:
        """Read, change and save the stored intent; another process's write in between (the
        app and ``scripts/backfill``) is read again."""
        for _ in range(3):
            found = self._store.get(STATE)
            revision, document = (0, {}) if found is None else (found[0], found[1])
            document.setdefault("schema_version", SCHEMA_VERSION)
            change(document)
            try:
                self._store.put(STATE, revision, document)
            except RevisionConflictError:
                continue
            return

    def _clear_error(self, symbol: str, series: str) -> None:
        error = _records(self._state().get("errors")).get(symbol)
        if error is not None and error.get("series") == series:
            self._mutate(lambda d: _records(d.setdefault("errors", {})).pop(symbol, None))


def _refresh_error(cached: CachedBars) -> str | None:
    """A refresh that failed serves the cache as stale, with the reason."""
    if not cached.stale:
        return None
    return cached.warnings[0] if cached.warnings else "the refresh failed"


def _records(value: object) -> dict[str, dict[str, Any]]:
    return cast("dict[str, dict[str, Any]]", value) if isinstance(value, dict) else {}


def _strings(value: object) -> list[str]:
    return [str(v) for v in cast("list[object]", value)] if isinstance(value, list) else []


def _int(value: object) -> int | None:
    return value if isinstance(value, int) else None


def main(argv: Sequence[str] | None = None) -> int:
    """``python -m app.data.backfill [--minute SYMBOL ...]`` (``scripts/backfill``): the queue
    without the app, until nothing is left. ``--minute`` adds symbols to those marked for 1m."""
    from app.config import get_settings  # noqa: PLC0415 - the app's wiring, only when run
    from app.data.cache.bar_cache import BarCache  # noqa: PLC0415
    from app.main import build_corporate_actions, build_providers  # noqa: PLC0415

    args = list(sys.argv[1:] if argv is None else argv)
    settings = get_settings()
    if settings.offline:
        print("OFFLINE=1 serves fixtures only: nothing to backfill.")
        return 1
    if args and args[0] != "--minute":
        print("Usage: backfill [--minute SYMBOL [SYMBOL ...]]")
        return 2
    universe = Universe.load(settings.universe_file)
    providers = build_providers(settings)
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    service = BarService(
        universe,
        BarCache(settings.chartlab_data_dir / "bars.db"),
        providers,
        refresh_ttl_s=settings.refresh_ttl_s,
    )
    store = DocumentStore(settings.chartlab_data_dir / "app.db", "backfill", ChartLabError)

    def report(job: Job, error: str | None) -> None:
        series = "actions" if job.kind == "actions" else job.base.value
        if error is not None:
            print(f"FAIL {job.symbol:10} {series:7} {error}", flush=True)
            return
        info = universe.resolve(job.symbol)
        since = ""
        if info is not None and job.kind != "actions":
            coverage = service.coverage(info, job.base)
            since = "" if coverage is None else f" back to {ts_to_date(coverage.start_ts)}"
        print(f"OK   {job.symbol:10} {series:7}{since}", flush=True)

    lock = FileLock(settings.chartlab_data_dir / "backfill.lock")
    queue = BackfillQueue(
        service,
        universe,
        store,
        lock,
        actions=build_corporate_actions(providers, service),
        background=nullcontext if alpaca is None else alpaca.background,
        always=True,
        on_job=report,
    )
    try:
        if args:
            marked = [r.info.symbol for r in queue.status().rows if r.marked]
            queue.mark([*marked, *(s.upper() for s in args[1:])])
        if not queue.available:
            print("No intraday backfill: alpaca is not in DATA_PROVIDERS, or its keys are missing.")
        elif not lock.acquire():
            print("Another backfill is running (the app?): pause it there, then run this again.")
            return 1
        queue.run()
        status = queue.status()
    except NotBackfillableError as exc:
        print(exc.detail)
        return 2
    except KeyboardInterrupt:
        print("\nStopped. Run it again to continue where it ended.")
        return 0
    finally:
        queue.stop()
    failed = sum(r.error is not None for r in status.rows)
    days = f"{status.done_days}/{status.total_days} days"
    print(f"\n{len(status.rows)} symbols, {days} of intraday history, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
