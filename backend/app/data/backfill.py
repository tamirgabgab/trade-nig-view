"""The backfill queue (E1, ADR 0066): every symbol's history, downloaded in the background.

One job at a time, in this order (the newest data first):

1. **Asked**: the daily bars of a symbol a reader found missing or stale (``daily``: the quotes
   and the sector views read the cache only and never download), the latest asked first.
2. **Daily**: every market symbol's daily bars, once per run of the app.
3. **Research** (QB4, ADR 0148), once the user has pressed Load (kept across restarts): the daily
   bars of every member of the research universe that is not in the trading universe, from
   Settings > Quant's first year, one current member of each sector in turn, then the past members
   (``app.data.research``). A member no provider has, or whose bars are another company's, is
   stored as missing (with the reason) and not asked again until the membership file changes:
   it is not a failure, so it neither waits nor slows the queue.
4. **Corporate actions**: Alpaca's list against Yahoo's (A4b) for every US stock and ETF, once
   a day; the result is stored, so the table of all symbols reads no provider.
5. **Intraday**, only while running (Start; kept across restarts until Pause): the newest window
   of every US symbol's ``1h`` and ``5m`` series, and of ``1m`` for the symbols marked; then
   older chunks, always of the series that reaches back the least, so every symbol has its last
   year before any has 2016. A series is complete at Alpaca's first day (2016-01-01).
6. **Order flow** (E10, ADR 0072), while running, after every bar job: for the symbols marked
   for it, the next five-minute chunk of trades and quotes of their recent sessions
   (``app.data.flow_service``), one chunk a job.

**Auctions** (E7, ADR 0077) come after the corporate actions, whether or not the intraday
backfill runs, as the daily bars do: every US stock's and ETF's official opening and closing
auctions back to 2016 and each new session's (``app.data.auction_service``), a year a job.
**News** (E9, ADR 0080) come after them, the same way: every US stock's and ETF's headlines back
to 2015, a year of a symbol a job, every symbol's newest year before any older one
(``app.data.news_service``; the app's poll keeps them current).

**Resumable.** The depth of a series is what the bar cache's ``coverage`` says, so a restart
continues where the last chunk ended. Only intent is stored (``app.db``, table ``backfill``):
whether it runs, the symbols marked for ``1m`` and for the order flow, each symbol's last error
and the stored corporate-actions summaries.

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

from app.data.auction_service import AuctionService
from app.data.bar_service import BarService, CachedBars
from app.data.cache.bar_cache import Coverage
from app.data.cache.news_cache import NewsCache
from app.data.corporate_actions import CorporateActions
from app.data.flow_service import BYTES_PER_MINUTE, FlowService, next_session
from app.data.news_service import NewsService
from app.data.providers.alpaca import (
    CRYPTO_HISTORY_START,
    HISTORY_START,
    AlpacaProvider,
    serves,
)
from app.data.providers.base import ProviderError
from app.data.research import ResearchUniverse
from app.data.trading_calendar import nyse_last_close, sessions
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError, NoDataError, RevisionConflictError
from app.models.bars import BarFrame, Interval, ts_to_date
from app.models.symbols import MINUTES_PER_DAY, SymbolInfo
from app.pulse import Pulse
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

Kind = Literal["daily", "research", "actions", "auctions", "news", "refresh", "extend", "flow"]
#: The jobs that download from Alpaca under the lock that keeps two processes apart.
LOCKED: frozenset[Kind] = frozenset({"auctions", "news", "refresh", "extend", "flow"})
#: The jobs about something stored beside the bars, named by their kind.
BESIDE: frozenset[Kind] = frozenset({"actions", "auctions", "news", "flow"})
RowState = Literal["running", "error", "done", "queued", "idle"]


class NotBackfillableError(ChartLabError):
    status = 422
    code = "not_backfillable"


@dataclass(frozen=True, slots=True)
class Job:
    kind: Kind
    symbol: str
    base: Interval = Interval.D1

    @property
    def series(self) -> str:
        """What the job is about, as the table and the log name it."""
        return self.kind if self.kind in BESIDE else self.base.value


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
    flow_marked: bool
    flow_done: int | None  # recent sessions of order flow stored whole; None: not offered
    flow_bytes: int | None  # disk the rest of its order flow would take
    auctions: Depth | None  # None: not offered, or nothing asked yet
    news: Depth | None  # the same
    state: RowState
    error: str | None
    error_series: str | None


@dataclass(frozen=True, slots=True)
class Status:
    available: bool  # a provider backfills intraday bars (Alpaca, not OFFLINE)
    running: bool
    blocked: bool  # another process holds the lock
    current: Job | None
    done_days: int
    total_days: int
    free_bytes: int
    failing: int  # the symbols still wanted that none answered for since a job last worked
    failing_since: float | None  # when the first of them did
    last_error: str | None  # the last of them
    current_since: float | None  # when ``current`` started
    retry_at: float | None  # the wait after a failure ends then; None: no wait
    rows: list[Row]


@dataclass(frozen=True, slots=True)
class ActionsSummary:
    info: SymbolInfo
    checked: date | None
    dividends: int
    splits: int
    disagreements: int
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


def flow_bytes(sessions: int) -> int:
    """Disk the order flow of ``sessions`` sessions takes: a row a minute (an estimate, as the
    one of the ``1m`` bars)."""
    return sessions * MINUTES_PER_SESSION * BYTES_PER_MINUTE


def minute_bars(info: SymbolInfo, start: date, end: date) -> int:
    """``1m`` bars of ``info`` from ``start`` to ``end`` (inclusive): 390 a NYSE session (a half
    day counts as a whole one, so the estimate is a little high), or (crypto) 1,440 a UTC day from
    Alpaca's first crypto day (2021-01-01), the days before it having none."""
    if info.always_open:
        start = max(start, CRYPTO_HISTORY_START)
        return max((end - start).days + 1, 0) * MINUTES_PER_DAY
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
        flow: FlowService | None = None,
        auctions: AuctionService | None = None,
        news: NewsService | None = None,
        background: Callable[[], AbstractContextManager[None]] = nullcontext,
        back_to: Callable[[Interval], date] = lambda _: HISTORY_START,
        research: ResearchUniverse | None = None,
        research_since: Callable[[], date] = lambda: HISTORY_START,
        research_fallback: Callable[[SymbolInfo, date, date], BarFrame] | None = None,
        always: bool = False,
        clock: Callable[[], float] = time.time,
        today: Callable[[], date] = _utc_today,
        rng: random.Random | None = None,
        on_job: Callable[[Job, str | None], None] | None = None,
    ) -> None:
        self._service = service
        self._universe = universe
        self._store = store
        self._file_lock = lock
        self._actions = actions
        self._flow = flow
        self._auctions = auctions
        self._news = news
        self._background = background
        # Settings > Market data's backfill depth (DEF5): the day each intraday series is taken
        # back to, read at each plan; a chart's scroll still reaches 2016.
        self._back_to = back_to
        # The research universe's members outside the trading universe, in their load order.
        self._research = research
        self._research_by = {
            i.symbol: i
            for i in (research.order() if research else [])
            if i.symbol not in self._by_symbol
        }
        self._research_since = research_since
        self._research_fallback = research_fallback  # Alpaca's adjusted daily bars, when on
        # Each member's first day and the NYSE close it was loaded after (QB-D8: a member of the
        # index is read again after each close; a past member's bars before it left do not change).
        self._research_done: dict[str, tuple[date, int]] = {}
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
        self._last_error: str | None = None
        #: The symbols no provider answered for since a job last worked.
        self._failing: set[str] = set()
        self._failing_since = 0.0
        self._current_since = 0.0
        self.pulse = Pulse()
        self._current: Job | None = None
        self._blocked = False
        self._not_before = 0.0  # no job before this time: the wait after a failure
        #: A provider backfills intraday bars (Alpaca among the providers, not OFFLINE).
        self.available = any(self._targets(info, marked=True) for info in self._symbols)

    @property
    def _symbols(self) -> tuple[SymbolInfo, ...]:
        """The curated list and the added symbols, as they are now (XY11b: one added since the
        start is downloaded too); synthetic symbols download nothing."""
        return self._universe.downloaded()

    @property
    def _by_symbol(self) -> dict[str, SymbolInfo]:
        return {s.symbol: s for s in self._symbols}

    # ------------------------------------------------------------------ what readers call

    @property
    def live(self) -> bool:
        """The worker thread runs (not with OFFLINE=1): readers leave the downloading to it."""
        return self._thread is not None and self._thread.is_alive()

    def daily(self, info: SymbolInfo, tail: int | None = None) -> CachedBars | None:
        """The cached daily bars of ``info`` (its newest ``tail``, when given) with no download:
        None while there are none. Missing
        or past their refresh interval, they are asked of the queue; ``stale`` only once that
        refresh failed. Raises DataUnavailableError when there are none and the download failed
        (the queue keeps trying)."""
        cached = self._service.cached(info, Interval.D1, tail)
        if cached is None or cached.stale:
            self.request(info.symbol)
        failed = self._daily_failed.get(info.symbol)
        if cached is None:
            if failed is None and self._service.paused(info, Interval.D1):
                failed = f"No daily data for {info.symbol}: paused after repeated failures"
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
            self._failing = set()
            self._touch()

    def load_research(self) -> None:
        """The research universe's daily bars join the queue, now and on every later run."""
        self._mutate(lambda d: d.update(research=True))
        with self._wake:
            self._touch()

    def research_missing(self, state: Document | None = None) -> dict[str, str]:
        """The research members stored as missing with the reason, for this membership file,
        first year and fallback (a change of any asks them again)."""
        state = self._state() if state is None else state
        if self._research is None or state.get("research_of") != self._research_of(self._research):
            return {}
        return {
            k: str(v.get("reason", "")) for k, v in _records(state.get("research_missing")).items()
        }

    def research_failing(self) -> set[str]:
        """The research members whose download failed in this run (retried with the back-off):
        neither loaded nor missing, and not waiting their turn either."""
        fails = list(self._fails.items())  # a copy: the worker thread changes it
        return {j.symbol for j, n in fails if j.kind == "research" and n > 0}

    @property
    def research_loading(self) -> bool:
        """Load was pressed (kept across restarts)."""
        return bool(self._state().get("research"))

    def pause(self) -> None:
        """Stop after the job that is running; daily bars keep refreshing."""
        self._mutate(lambda d: d.update(running=False))
        with self._wake:
            self._touch()

    def mark(self, symbol: str, on: bool) -> None:
        """Whether ``symbol``'s ``1m`` bars are backfilled to 2016 too. One symbol a call, so
        two changes at once (two clicks, the app and ``scripts/backfill``) both hold."""
        info = self._by_symbol.get(symbol)
        if on and (info is None or not self._service.backfills(info, Interval.MIN1)):
            raise NotBackfillableError(f"No provider has 1m bars of {symbol} back to 2016")

        def change(document: Document) -> None:
            marked = [s for s in _strings(document.get("minute")) if s != symbol]
            document["minute"] = [*marked, symbol] if on else marked

        self._mutate(change)
        with self._wake:
            self._touch()

    def mark_flow(self, symbol: str, on: bool) -> None:
        """Whether ``symbol``'s order flow is downloaded (its recent sessions' trades and
        quotes, E10). One symbol a call, as ``mark``."""
        info = self._by_symbol.get(symbol)
        if on and (info is None or self._flow is None or not self._flow.offered(info)):
            raise NotBackfillableError(f"No provider has the trades and quotes of {symbol}")

        def change(document: Document) -> None:
            marked = [s for s in _strings(document.get("flow")) if s != symbol]
            document["flow"] = [*marked, symbol] if on else marked

        self._mutate(change)
        with self._wake:
            self._touch()

    def status(self) -> Status:
        state = self._state()
        today = self._today()
        marked = set(_strings(state.get("minute")))
        flows = set(_strings(state.get("flow")))
        errors = _records(state.get("errors"))
        running = bool(state.get("running"))
        current = self._current
        depths = self._service.depths()
        done_days = total_days = 0
        flow_whole, flow_sessions = ({}, 0) if self._flow is None else self._flow.progress()
        auction_depths = {} if self._auctions is None else self._auctions.depths()
        news_depths = {} if self._news is None else self._news.depths()
        rows: list[Row] = []
        for info in self._symbols:
            daily = self._depth(depths.get((info.symbol, Interval.D1.value)), Interval.D1)
            intraday = {
                b: self._depth(depths.get((info.symbol, b.value)), b)
                for b in INTRADAY
                if self._service.backfills(info, b)
            }
            targets = self._targets(info, marked=info.symbol in marked)
            for base in targets:
                depth = intraday[base]
                span = (today - self._back_to(base)).days
                total_days += span
                if depth is not None:
                    reached = span if depth.complete else (today - depth.covered_from).days
                    done_days += min(reached, span)
            auctions, auctions_left = _beside(
                self._auctions is not None and self._auctions.offered(info),
                auction_depths.get(info.symbol),
            )
            news, news_left = _beside(
                self._news is not None and self._news.offered(info), news_depths.get(info.symbol)
            )
            reached_all = (
                daily is not None
                and not auctions_left
                and not news_left
                and all((d := intraday[b]) is not None and d.complete for b in targets)
            )
            # An error of a series no longer wanted (unmarked, or complete since) is not shown.
            offered = self._flow is not None and self._flow.offered(info)
            flow_done = flow_whole.get(info.symbol, 0) if offered else None
            wanted_flow = info.symbol in flows and flow_done is not None
            flow_left = wanted_flow and flow_done != flow_sessions
            open_series = {
                "1D",
                "actions",
                "auctions",
                "news",
                *(["flow"] if wanted_flow else []),
            } | {b.value for b in targets if not ((d := intraday[b]) is not None and d.complete)}
            error = errors.get(info.symbol)
            if error is not None and error.get("series") not in open_series:
                error = None
            row_state: RowState = (
                "running"
                if current is not None and current.symbol == info.symbol
                else "error"
                if error is not None
                else "done"
                if reached_all and not flow_left
                else "queued"
                if self.live
                and (
                    daily is None
                    or auctions_left
                    or news_left
                    or (running and (bool(targets) or flow_left))
                )
                else "idle"
            )
            left: int | None = None
            if Interval.MIN1 in intraday:
                minute = intraday[Interval.MIN1]
                until = today if minute is None else minute.covered_from
                complete = minute is not None and minute.complete
                start = self._back_to(Interval.MIN1)
                left = 0 if complete else minute_bars(info, start, until) * BYTES_PER_BAR
            rows.append(
                Row(
                    info=info,
                    daily=daily,
                    intraday=intraday,
                    marked=info.symbol in marked,
                    minute_bytes=left,
                    flow_marked=info.symbol in flows,
                    flow_done=flow_done,
                    flow_bytes=None if flow_done is None else flow_bytes(flow_sessions - flow_done),
                    auctions=auctions,
                    news=news,
                    state=row_state,
                    error=None if error is None else str(error.get("text", "")),
                    error_series=None if error is None else str(error.get("series", "")),
                )
            )
        # A symbol removed or unmarked since is wanted no more, and shows no error above.
        failing = self._failing & {r.info.symbol for r in rows if r.error is not None}
        if self._research is not None and state.get("research"):
            shown = {r.info.symbol for r in rows}
            failing |= {s for s in self._failing - shown if self._research.member(s) is not None}
        return Status(
            available=self.available,
            running=running,
            blocked=self._blocked,
            current=current,
            done_days=done_days,
            total_days=total_days,
            free_bytes=shutil.disk_usage(self._file_lock.path.parent).free,
            rows=rows,
            failing=len(failing),
            failing_since=self._failing_since if failing else None,
            last_error=self._last_error,
            current_since=None if current is None else self._current_since,
            retry_at=self._not_before if self._not_before > self._clock() else None,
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
                    error=error if isinstance(error, str) else None,
                )
            )
        return out

    # ------------------------------------------------------------------ the worker

    def open(self) -> None:
        """Start the worker thread (the app; ``run`` is the same loop without one)."""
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
        self.pulse.begin()
        while True:
            try:
                delay = self.step()
            except Exception as exc:  # the thread outlives anything (a full disk, a locked app.db)
                logger.exception("The backfill queue's step failed")
                self.pulse.end(exc)
                delay = PAUSED_WAIT_S
                self._not_before = self._clock() + delay
            else:
                self.pulse.end()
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
        if now < self._not_before:  # a wait after a failure holds, whatever is asked meanwhile
            return self._not_before - now
        state = self._state()
        job, wake_at = self._next(state, now)
        # The lock is held only while intraday bars download: asked, daily and actions jobs
        # need none, and a paused or finished queue lets the other process in.
        if job is None or job.kind not in LOCKED:
            self._file_lock.release()
            self._blocked = False
        else:
            self._blocked = not self._file_lock.acquire()
            if self._blocked:
                return PAUSED_WAIT_S
        if job is None:
            # Nothing to do now: until a waiting job may run, or the next session's auctions, or
            # order flow, can be downloaded, or a news span the poll left behind brought forward
            # (the app; the script ends when nothing is left).
            flows = self._flow is not None and bool(state.get("running"))
            if not self._always and (
                self._auctions is not None
                or self._news is not None
                or (flows and _strings(state.get("flow")))
            ):
                due = next_session(now)
                wake_at = due if wake_at is None else min(wake_at, due)
            return None if wake_at is None else max(wake_at - now, 0.0)
        info = self._info(job.symbol)
        if info is None:  # removed since it was planned
            return 0.0
        self._current_since = now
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
        if error is None:
            self._fails.pop(job, None)
            self._retry_at.pop(job, None)
            self._streak = 0
            self._failing = set()
            self._clear_error(job.symbol, job.series)
            return 0.0
        logger.warning("Backfill of %s %s: %s", job.symbol, job.series, error)
        self._mutate(
            lambda d: _records(d.setdefault("errors", {})).update(
                {job.symbol: {"series": job.series, "text": error}}
            )
        )
        fails = self._fails[job] = self._fails.get(job, 0) + 1
        self._retry_at[job] = now + min(JOB_WAIT_MAX_S, JOB_WAIT_S * 2 ** (fails - 1))
        self._streak += 1
        self._note_failing(job.symbol, error, now)
        wait = min(WAIT_MAX_S, WAIT_S * 2 ** (self._streak - 1))
        self._not_before = now + wait / 2 + self._rng.uniform(0.0, wait / 2)
        return self._not_before - now

    def _note_failing(self, symbol: str, error: str, now: float) -> None:
        """A job of ``symbol`` failed: for the Status page, unless the reason is its own."""
        if _answered(error):
            return
        self._last_error = error
        if not self._failing:
            self._failing_since = now
        self._failing = self._failing | {symbol}

    def _next(self, state: Document, now: float) -> tuple[Job | None, float | None]:
        """(the first wanted job that may run now, when the earliest waiting one may). A job
        whose every provider is paused waits, and the jobs of a working provider go on."""
        wake_at: float | None = None
        known = self._by_symbol  # one snapshot for the whole plan
        for job in self._wanted(state):
            if self._always and self._fails.get(job, 0) >= MAX_FAILS:
                continue  # scripts/backfill ends; the app keeps trying, an hour apart
            info = self._info(job.symbol, known)
            if info is None:
                continue
            retry_at = self._retry_at.get(job, 0.0)
            if retry_at <= now and self._service.paused(info, job.base):
                retry_at = now + PAUSED_WAIT_S
            if retry_at <= now:
                return job, None
            wake_at = retry_at if wake_at is None else min(wake_at, retry_at)
        return None, wake_at

    def _wanted(self, state: Document) -> Iterator[Job]:
        """The jobs still to do, in order (see the module's docstring)."""
        with self._wake:
            asked = list(reversed(self._asked))
        known = self._by_symbol  # a symbol removed since it was asked (XY11b) is skipped
        yield from (Job("daily", symbol) for symbol in asked if symbol in known)
        yield from (
            Job("daily", s.symbol) for s in self._symbols if s.symbol not in self._daily_done
        )
        yield from self._research_jobs(state)
        if self._actions is not None:
            today = self._today().isoformat()
            stored = _records(state.get("actions"))
            for info in self._symbols:
                if serves(info) and stored.get(info.symbol, {}).get("checked") != today:
                    yield Job("actions", info.symbol)
        if self._auctions is not None:
            for info in self._symbols:
                if self._auctions.offered(info) and self._auctions.pending(info.symbol):
                    yield Job("auctions", info.symbol, Interval.MIN1)
        if self._news is not None:
            yield from (Job("news", s, Interval.MIN1) for s in self._news.due(self._symbols))
        if self.available and (self._always or state.get("running")):
            yield from self._intraday(set(_strings(state.get("minute"))))
            if self._flow is not None:
                for symbol in _strings(state.get("flow")):
                    info = self._by_symbol.get(symbol)  # (still in the universe, still served)
                    offered = info is not None and self._flow.offered(info)
                    if offered and self._flow.pending(symbol) is not None:
                        yield Job("flow", symbol, Interval.MIN1)

    def _research_jobs(self, state: Document) -> Iterator[Job]:
        """Once Load was pressed: each research member not loaded in this run, nor missing."""
        if self._research is None or not state.get("research"):
            return
        missing = self.research_missing(state)
        since, close = self._research_since(), nyse_last_close(self._clock())
        for symbol in self._research_by:
            member = self._research.member(symbol)
            last = None if member is None else member.stays[-1].last
            left = last is not None and last < since  # out of the index before the first year
            loaded = self._research_done.get(symbol)
            done = loaded is not None and loaded[0] == since and (loaded[1] == close or bool(last))
            if not left and not done and symbol not in missing:
                yield Job("research", symbol)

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
            if coverage is not None and self._older(coverage, base):
                older.append((-coverage.start_ts, order, Job("extend", info.symbol, base)))
        yield from (job for _, _, job in sorted(older))

    def _run(self, job: Job, info: SymbolInfo) -> str | None:
        """Do ``job``; the error text when it failed."""
        try:
            if job.kind in ("daily", "research"):
                return (self._refresh_daily if job.kind == "daily" else self._load_research)(info)
            if job.kind == "actions" and self._actions is not None:
                return self._check_actions(self._actions, info)
            with self._background():
                stepped = {"auctions": self._auctions, "news": self._news, "flow": self._flow}.get(
                    job.kind
                )
                if stepped is not None:
                    # A job that downloads nothing is an error, so the queue does not spin on it.
                    what = "chunk of order flow" if job.kind == "flow" else job.kind
                    return None if stepped.step(info) else f"no {what} came"
                if job.kind == "refresh":
                    return self._refresh(job, info)
                # Not grown and still extendable never comes: an error, so it is not spun on.
                # (Not extendable any more: a chart's scroll reached 2016 since the plan.)
                grew = self._service.extend_back(info, job.base)
                left = self._older(self._service.coverage(info, job.base), job.base)
                return "no older bars came" if left and not grew else None
        except (DataUnavailableError, ProviderError) as exc:
            return str(exc)  # (the order flow's calls go to the provider directly)

    def _refresh(self, job: Job, info: SymbolInfo) -> str | None:
        """The newest window of an intraday series, from the provider that can take it back to
        2016: one another provider filled first (Yahoo ahead of Alpaca in ``DATA_PROVIDERS``) is
        replaced now, or the job fails and says so, never counted as done."""
        cached = self._service.history(info, job.base)
        error = _refresh_error(cached)
        if error is not None:
            return error
        if cached.source != AlpacaProvider.id and not self._service.take_from_backfilled(
            info, job.base
        ):
            return (
                f"its {job.base} bars came from {cached.source} and Alpaca could not replace "
                "them: put alpaca before it in DATA_PROVIDERS"
            )
        self._refreshed.add(job)
        return None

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

    def _load_research(self, info: SymbolInfo) -> str | None:
        """A research member's daily bars, from Settings > Quant's first year; Alpaca's (the
        background calls) for one the daily providers no longer have. No bars, or bars that are
        not its own, store it as missing: done, not an error."""
        if self._research is None:
            return None
        since, close = self._research_since(), nyse_last_close(self._clock())
        reason: str | None
        try:
            with self._background():
                cached = self._service.research_daily(
                    info, since, self._research_fallback, after=close
                )
        except NoDataError as exc:
            reason = exc.detail
        else:
            error = _refresh_error(cached)
            if error is not None:
                return error
            reason = self._research.uncovered(info.symbol, cached.frame.time, since)
        if reason is not None:
            of = self._research_of(self._research)

            def change(document: Document) -> None:
                if document.get("research_of") != of:
                    document["research_of"], document["research_missing"] = of, {}
                _records(document.setdefault("research_missing", {})).update(
                    {info.symbol: {"reason": reason}}
                )

            self._mutate(change)
        self._research_done[info.symbol] = (since, close)
        return None

    def _research_of(self, research: ResearchUniverse) -> str:
        """What the stored missing members hold for: the membership file, the first year and
        whether Alpaca's bars were asked."""
        fallback = "alpaca" if self._research_fallback is not None else "no fallback"
        return f"{research.as_of}|{self._research_since()}|{fallback}"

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
                "error": None,
            }
        self._mutate(lambda d: _records(d.setdefault("actions", {})).update({info.symbol: row}))
        error = row["error"]
        return error if isinstance(error, str) else None

    # ------------------------------------------------------------------ helpers

    def _targets(self, info: SymbolInfo, *, marked: bool) -> list[Interval]:
        """The intraday series of ``info`` the queue takes back to 2016."""
        return [
            b
            for b in INTRADAY
            if (b is not Interval.MIN1 or marked) and self._service.backfills(info, b)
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
            or (coverage.source == AlpacaProvider.id and not self._older(coverage, base)),
        )

    def _older(self, coverage: Coverage | None, base: Interval) -> bool:
        """Whether the queue still takes a series further back: it can be, and it has not reached
        the depth set for ``base``."""
        return (
            coverage is not None
            and self._service.extendable(coverage)
            and ts_to_date(coverage.start_ts) > self._back_to(base)
        )

    def _info(self, symbol: str, known: dict[str, SymbolInfo] | None = None) -> SymbolInfo | None:
        """``symbol``'s info (from ``known``, a snapshot, when given); None for one removed since
        its job was planned (an added symbol, XY11b)."""
        return (self._by_symbol if known is None else known).get(symbol) or self._research_by.get(
            symbol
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


def _beside(
    offered: bool, held: tuple[date, date | None, bool] | None
) -> tuple[Depth | None, bool]:
    """(the depth of a series stored beside the bars, from its service's ``depths``; whether some
    of it is still to download)."""
    if not offered:
        return None, False
    depth = None if held is None else Depth(held[0], held[1], AlpacaProvider.id, held[2])
    return depth, depth is None or not depth.complete


def _refresh_error(cached: CachedBars) -> str | None:
    """A refresh that failed serves the cache as stale, with the reason."""
    if not cached.stale:
        return None
    return cached.warnings[0] if cached.warnings else "the refresh failed"


def _answered(error: str) -> bool:
    """Whether ``error`` is the symbol's own: every provider asked answered, and had nothing of it
    (a delisted one). ``_run``'s "no news came", or each provider's "returned no data"."""
    said = error.rsplit("refresh failed: ", 1)[-1]
    return said.startswith("no ") or all("returned no data" in part for part in said.split("; "))


def _records(value: object) -> dict[str, dict[str, Any]]:
    return cast("dict[str, dict[str, Any]]", value) if isinstance(value, dict) else {}


def _strings(value: object) -> list[str]:
    return [str(v) for v in cast("list[object]", value)] if isinstance(value, list) else []


def _int(value: object) -> int | None:
    return value if isinstance(value, int) else None


def script_marks(args: Sequence[str]) -> dict[str, list[str]] | None:
    """The symbols after each of ``--minute`` and ``--flow``; None when ``args`` start otherwise."""
    marks: dict[str, list[str]] = {"--minute": [], "--flow": []}
    if args and args[0] not in marks:
        return None
    option = ""
    for arg in args:
        option = arg if arg in marks else option
        if arg not in marks:
            marks[option].append(arg.upper())
    return marks


def announce_flow(queue: BackfillQueue) -> None:
    """What the marked symbols' order flow takes, before any of it downloads (the app's dialog
    says the same)."""
    for row in queue.status().rows:
        if row.flow_marked and row.flow_bytes:
            left = row.flow_bytes // flow_bytes(1)
            print(
                f"Order flow of {row.info.symbol}: {left} sessions to download, about "
                f"{row.flow_bytes / 1e6:.1f} MB on disk (sums a minute, never the trades); "
                "roughly 2 to 10 minutes of Alpaca calls a session (an estimate), after the bars.",
                flush=True,
            )


def main(argv: Sequence[str] | None = None) -> int:  # noqa: PLR0915 - the wiring, a line each
    """``python -m app.data.backfill [--minute SYMBOL ...] [--flow SYMBOL ...]``
    (``scripts/backfill``): the queue without the app, until nothing is left. ``--minute`` adds
    symbols to those marked for 1m, ``--flow`` to those marked for the order flow."""
    from app.config import get_settings  # noqa: PLC0415 - the app's wiring, only when run
    from app.data.cache.auction_cache import AuctionCache  # noqa: PLC0415
    from app.data.cache.bar_cache import BarCache  # noqa: PLC0415
    from app.data.cache.flow_cache import FlowCache  # noqa: PLC0415
    from app.main import build_corporate_actions, build_providers  # noqa: PLC0415
    from app.settings_live import started  # noqa: PLC0415
    from app.storage.added_symbols import script_universe  # noqa: PLC0415

    args = list(sys.argv[1:] if argv is None else argv)
    live, settings = started(get_settings())  # Settings > Market data, as the app's (DEF5)
    if settings.offline:
        print("OFFLINE=1 serves fixtures only: nothing to backfill.")
        return 1
    marks = script_marks(args)
    if marks is None:
        print("Usage: backfill [--minute SYMBOL [SYMBOL ...]] [--flow SYMBOL [SYMBOL ...]]")
        return 2
    universe = script_universe(settings.universe_file, settings.chartlab_data_dir / "app.db")
    providers = build_providers(settings)
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    service = BarService(
        universe,
        BarCache(settings.chartlab_data_dir / "bars.db"),
        providers,
        refresh_ttl_s=live.refresh_ttl_s,
        minute_ttl_s=live.minute_ttl_s,
    )
    store = DocumentStore(settings.chartlab_data_dir / "app.db", "backfill", ChartLabError)

    def report(job: Job, error: str | None) -> None:
        if error is not None:
            print(f"FAIL {job.symbol:10} {job.series:7} {error}", flush=True)
            return
        info = universe.resolve(job.symbol)
        since = ""
        if info is not None and job.kind not in BESIDE:
            coverage = service.coverage(info, job.base)
            since = "" if coverage is None else f" back to {ts_to_date(coverage.start_ts)}"
        print(f"OK   {job.symbol:10} {job.series:7}{since}", flush=True)

    lock = FileLock(settings.chartlab_data_dir / "backfill.lock")
    queue = BackfillQueue(
        service,
        universe,
        store,
        lock,
        actions=build_corporate_actions(providers, service),
        flow=FlowService(providers, FlowCache(settings.chartlab_data_dir / "bars.db")),
        auctions=AuctionService(providers, AuctionCache(settings.chartlab_data_dir / "bars.db")),
        news=NewsService(providers, NewsCache(settings.chartlab_data_dir / "bars.db")),
        background=nullcontext if alpaca is None else alpaca.background,
        back_to=live.back_to,
        always=True,
        on_job=report,
    )
    try:
        for symbol in marks["--minute"]:
            queue.mark(symbol, True)
        for symbol in marks["--flow"]:
            queue.mark_flow(symbol, True)
        if not queue.available:
            print("No intraday backfill: alpaca is not in DATA_PROVIDERS, or its keys are missing.")
        elif not lock.acquire():
            print("Another backfill is running (the app?): pause it there, then run this again.")
            return 1
        announce_flow(queue)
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
