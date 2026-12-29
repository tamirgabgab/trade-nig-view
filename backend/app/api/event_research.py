r"""``/api/research/events`` - the first research (NT5, ADR 0168): "what happened after X?" on a set
of symbols, the arithmetic in ``app.analysis.event_research``.

**X** is the request's filters (LP9's groups, NT3's expressions), its time window (written as
expression rows on the ``calendar`` indicator's ``weekday``, ``month`` and ``hour``) and a window
around a calendar event, all of them together. Each bar's verdict is a watcher's
(``watch.verdicts`` over ``IndicatorSource``, ``Fields`` on daily bars, the price alone intraday),
checked as a watcher's (``alerts.readable``): whatever is studied can be watched. An
**occurrence** is a bar where X *becomes* true: a watcher's firing with trigger ``every``
(``watch.step``), so the study counts what Watch this's watcher fires on. Bar :math:`t`'s verdict
reads bars :math:`\le t` only.

**Around an event** (LP1's calendar): bar 0 is the first bar that closes after the instant the
event was known (``event_research.around_mask``): an earnings report before the open at that
day's open, after the close (or at an unknown time) at its close; a dividend at its ex date's
open; a holiday at the next session's open, an early close at its day's open; a Bank of Israel
decision at its publication (16:00 Israel time). Holidays and early closes are the NYSE's: a
symbol on another calendar is left out of such a study. A symbol with no dates of the kind held is
left out and asked of the calendar's refresher ("N symbols have no events yet").

**The set.** Symbols by name, a watchlist, the trading universe, or QB4's research universe
(daily bars from the cache only): every member since 2016, an occurrence and a baseline bar only
while the symbol was in the index on that day (point in time); the past members without bars here
are counted (survivorship). Each symbol's closed bars, and a benchmark's, adjusted for dividends,
as the watcher Watch this makes reads them. One symbol's failure is its note.

**Costs**: Settings > Backtests' commission (a coin's own) and slippage, and
a half spread a side: the measured one at each bar where a spread table exists (intraday, in the
regular hours), else Settings > Notifications' assumption for its market.

**The run** is a job (``/planner/jobs`` has its progress and Stop): the bars and the signals in
the job's thread, the regime and the study in a worker process (spawned; a Stop waits for the
study it is in). The result is kept by a hash of the inputs (the request, the settings it reads,
each symbol's bars, membership, spreads and events): the last ``CACHED`` in memory, a saved one
by name in ``app.db``.
Every run is recorded among the trials of its set (``trials.record``: each condition, value and
horizon once), and the result says how many conditions were tried on the set. Paper only.
"""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import threading
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time
from http import HTTPStatus
from typing import Annotated, cast
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from app.analysis import event_research as er
from app.analysis import setup_history as sh
from app.analysis.watch import FALSE, WatchState, rule_inputs, step, verdicts
from app.api.jobs import JobOut, Jobs, Tick, job_out
from app.api.relations_run import wait_for
from app.api.screens import sector_index, symbols_of
from app.api.trials import record
from app.backtest.market import close_times, last_closed, session_hours
from app.backtest.measured import TableSpread
from app.backtest.signals import IndicatorSource
from app.data.adjust import dividend_adjust
from app.data.alerts import Alert, AlertIn, AlertService, WatcherRule, WatchScope
from app.data.backfill import BackfillQueue
from app.data.bar_service import AFTER_HOURS_S, PRE_MARKET_S, BarService, BarsResult
from app.data.calendar_events import CalendarEvent, CalendarRefresher, CalendarStore
from app.data.follow_ups import assumed_spread_pct, market_of
from app.data.research import ResearchUniverse
from app.data.spread_profile import SpreadProfiles
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval
from app.models.event_research import (
    AHEAD_KINDS,
    MAX_SAVED,
    EventStudyRequest,
    HorizonStats,
    Occurrence,
    Side,
    StudySet,
    TimeWindow,
    Variant,
)
from app.models.follow_ups import FollowUpPlan, ResearchLink
from app.models.layouts import DocumentName
from app.models.screens import (
    FilterGroup,
    FilterRow,
    LeftOut,
    ScreenFilters,
    ScreenOperand,
    ScreenSource,
)
from app.models.settings import AppSettings
from app.models.symbols import SymbolInfo
from app.storage.documents import SCHEMA_VERSION, DocumentStore

router = APIRouter(tags=["research"])

JOB_KIND = "events"
#: Results kept in memory by their hash.
CACHED = 20
#: The trials' structure (``trials.record``): one per set.
TRIALS = "event-study"
#: Bytes a bar of the set takes over the run (its frame, signals, forward returns per horizon,
#: the pickled copy for the worker): a bound for the memory check.
BYTES_A_BAR = 400
BOI_ZONE = ZoneInfo("Asia/Jerusalem")
EPOCH = date(1970, 1, 1).toordinal()
EVERYTHING = 10**9


class EventStudyError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "event_study"


class StudyNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "study_not_found"


class StudyResult(BaseModel):
    """A study's answer: one ``Variant`` per swept value (one without a sweep), the newest
    occurrences and how the run was made."""

    id: str = Field(description="The hash of its inputs")
    computed_at: str
    request: EventStudyRequest
    horizons: list[int]
    variants: list[Variant]
    occurrences: list[Occurrence] = Field(description="The newest, at most 2000")
    occurrences_total: int
    family: int = Field(description="The p-values FDR was taken over")
    fdr_q: float
    fdr_method: str
    minimum: int
    draws: int
    block: int
    costs: str = Field(description="The costs in words")
    set_size: int
    studied: int
    left_out: list[LeftOut]
    survivorship: str
    events_pending: int = Field(description="Symbols whose calendar is being read")
    tried: int = Field(description="Conditions tried on this set so far (the trials)")
    watch_why: str | None = Field(description="Why Watch this is off (null: it is on)")


class SavedStudy(BaseModel):
    name: str
    title: str
    computed_at: str
    id: str


class SaveStudy(BaseModel):
    id: str = Field(min_length=1, max_length=100, description="A result still kept")


class WatchStudy(BaseModel):
    id: str = Field(min_length=1, max_length=100, description="A kept or saved result")
    variant: int = Field(default=0, ge=0)
    horizon: int = Field(ge=1)


# --- X: the condition --------------------------------------------------------------------------


def window_rows(window: TimeWindow) -> list[FilterRow]:
    """The time window as expression rows (``weekday == 1 or weekday == 5``, ...), one per
    dimension asked: the watcher's own language, so Watch this watches the same bars."""
    rows: list[FilterRow] = []
    asked = (("weekday", window.weekdays), ("month", window.months), ("hour", window.hours))
    for name, values in asked:
        if values:
            text = " or ".join(f"{name} == {v}" for v in sorted(set(values)))
            rows.append(FilterRow(left=ScreenOperand(expr=text)))
    return rows


def variants_of(req: EventStudyRequest) -> list[tuple[float | None, ScreenFilters]]:
    """(swept value, the filters with it and the time window's rows), one per variant."""
    window = window_rows(req.window)
    extra = [FilterGroup(rows=window)] if window else []
    sweep = req.sweep
    values: list[float | None] = [None] if sweep is None else list(sweep.values)
    out: list[tuple[float | None, ScreenFilters]] = []
    for value in values:
        filters = req.filters.model_copy(deep=True)
        if sweep is not None and value is not None:
            right = filters.groups[sweep.group].rows[sweep.row].right
            assert right is not None  # noqa: S101 - EventStudyRequest's validator
            right.value = value
        filters.groups = [*filters.groups, *extra]
        out.append((value, filters))
    return out


def signals_of(
    frame: BarFrame,
    interval: Interval,
    info: SymbolInfo,
    variants: Sequence[ScreenFilters],
    source: IndicatorSource,
    sector: int,
    around: er.Bools | None,
) -> tuple[er.Bools, ...]:
    """Each variant's occurrences: the bars where its verdict (and the event window) becomes
    true, a watcher's firings with trigger ``every``. The variants differ by one number, so the
    indicators and the expressions are computed once."""
    n = len(frame)
    # the run's clock is 0: Age (days) is refused (EventStudyRequest)
    closes = close_times(frame.time, interval, info)
    read = rule_inputs(variants[0], frame, interval, info, source, closes, 0.0, sector)
    with np.errstate(all="ignore"):
        out: list[er.Bools] = []
        for filters in variants:
            if filters.groups:
                v = verdicts(filters.groups, frame, read.outputs)
            else:
                v = np.ones(n, dtype=np.int8)
            if around is not None:
                v = np.where(around, v, FALSE).astype(np.int8)
            _, fired = step(v, WatchState(checked=0), trigger="every", rearm_bars=1, cooldown=0)
            mask = np.zeros(n, dtype=np.bool_)
            mask[fired] = True
            out.append(mask)
    return tuple(out)


Hours = tuple[er.IntArray, er.IntArray, er.IntArray] | None


def known_at(event: CalendarEvent, hours: Hours) -> int:
    """The instant (UTC s) ``event`` was known (module docstring): bar 0 is the first bar that
    closes after it."""
    if event.kind == "boi_rate":
        hh, mm = (event.time or "16:00").split(":")
        at = datetime.combine(event.day, time(int(hh), int(mm)), BOI_ZONE)
        return int(at.timestamp())
    d = event.day.toordinal() - EPOCH
    after_close = event.kind == "earnings" and event.when != "before_open"
    if hours is None:  # a market that never closes: its UTC day
        return (d + int(after_close)) * SECONDS_PER_DAY
    days, opens, closes = hours
    i = int(np.searchsorted(days, d))
    if i >= len(days):
        return EVERYTHING * SECONDS_PER_DAY  # past the calendar: never in the bars
    if after_close and int(days[i]) == d:
        return int(closes[i])
    return int(opens[i])  # its day's open, or the next session's (a holiday, a weekend)


# --- The service --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SetRead:
    """One symbol of a set."""

    info: SymbolInfo
    frame: BarFrame
    member: er.Bools | None  # research: in the index on each bar's day
    extended: bool = False  # its bars are the extended hours' too (a state machine's, LK15)

    def enterable(self, interval: Interval) -> er.Bools:
        """The bars an entry may follow: another in the same session, while it was a member."""
        hours = session_hours(self.info) if interval.is_intraday else None
        frame, sessions = self.frame, None
        if hours is not None:
            before, after = (PRE_MARKET_S, AFTER_HOURS_S) if self.extended else (0, 0)
            sessions = sh.session_closes(frame, hours[1] - before, hours[2] + after)
        ok = sh.eligible(frame, np.ones(len(frame)), sessions)
        return ok if self.member is None else ok & self.member


def compute(inputs: list[er.SymbolInput], cfg: er.Config, regime: bool) -> er.Result:
    """The worker's stage: G1's regime at each bar (when asked), then the study."""
    if regime:
        spec = get_spec("regime")
        with np.errstate(all="ignore"):
            inputs = [replace(s, regime=spec.run(s.frame, {})["regime"]) for s in inputs]
    return er.study(inputs, cfg)


class EventResearch:
    """The studies: runs as jobs, the last ``CACHED`` results by hash, the saved ones by name."""

    def __init__(
        self,
        saved: DocumentStore,
        service: BarService,
        universe: Universe,
        watchlists: DocumentStore,
        research: ResearchUniverse | None,
        queue: BackfillQueue,
        calendar: CalendarStore,
        refresher: CalendarRefresher | None,
        spreads: SpreadProfiles | None,
        trials: DocumentStore,
        jobs: Jobs,
        settings: Callable[[], AppSettings],
        memory: Callable[[], float],
    ) -> None:
        self._saved, self._service, self._universe = saved, service, universe
        self._watchlists, self._research, self._queue = watchlists, research, queue
        self._calendar, self._refresher, self._spreads = calendar, refresher, spreads
        self._trials, self._jobs, self._settings, self._memory = trials, jobs, settings, memory
        self._lock = threading.Lock()
        self._cache: OrderedDict[str, StudyResult] = OrderedDict()
        self._sector = sector_index(universe)

    # ------------------------------------------------------------ results

    def start(self, req: EventStudyRequest) -> JobOut:
        return job_out(self._jobs.start(JOB_KIND, lambda tick: self.run(req, tick)))

    def kept(self, study_id: str) -> StudyResult:
        with self._lock:
            found = self._cache.get(study_id)
        if found is not None:
            return found
        for _, _, _, doc in self._saved.list():
            if doc["id"] == study_id:
                return StudyResult.model_validate(doc["result"])
        raise StudyNotFoundError("This study is no longer kept: run it again")

    def _keep(self, result: StudyResult) -> StudyResult:
        with self._lock:
            self._cache[result.id] = result
            self._cache.move_to_end(result.id)
            while len(self._cache) > CACHED:
                self._cache.popitem(last=False)
        return result

    # ------------------------------------------------------------ saved

    def saved(self) -> list[SavedStudy]:
        out = [
            SavedStudy.model_validate({**doc, "name": name})
            for name, _, _, doc in self._saved.list()
        ]
        return sorted(out, key=lambda s: s.name.casefold())

    def save(self, name: str, study_id: str) -> SavedStudy:
        result = self.kept(study_id)
        found = self._saved.get(name)
        if found is None and len(self._saved.list()) >= MAX_SAVED:
            raise EventStudyError(
                f"At most {fmt(MAX_SAVED, 'count')} saved studies: delete one first"
            )
        out = SavedStudy(
            name=name, title=result.request.title, computed_at=result.computed_at, id=result.id
        )
        doc: dict[str, object] = {
            **out.model_dump(exclude={"name"}),
            "schema_version": SCHEMA_VERSION,
            "result": result.model_dump(mode="json"),
        }
        self._saved.put(name, 0 if found is None else found[0], doc)
        return out

    def load(self, name: str) -> StudyResult:
        found = self._saved.get(name)
        if found is None:
            raise StudyNotFoundError(f"No saved study named {name!r}")
        return StudyResult.model_validate(found[1]["result"])

    def delete(self, name: str) -> None:
        found = self._saved.get(name)
        if found is None:
            raise StudyNotFoundError(f"No saved study named {name!r}")
        self._saved.delete(name, found[0])

    # ------------------------------------------------------------ Watch this

    def watch(self, body: WatchStudy, alerts: AlertService) -> Alert:
        """The studied condition as an NT2 watcher whose NT4 follow-up trades as the study did,
        linked to the study's interval of the mean net at the chosen horizon."""
        result = self.kept(body.id)
        req = result.request
        if result.watch_why is not None:
            raise EventStudyError(result.watch_why)
        if body.variant >= len(result.variants) or body.horizon not in result.horizons:
            raise EventStudyError("No such variant or horizon in this study")
        stats = result.variants[body.variant].horizons[result.horizons.index(body.horizon)]
        if stats.too_few or stats.mean_ci is None or stats.mean_net is None:
            raise EventStudyError(
                f"Too few occurrences at {fmt(body.horizon, 'count')} bars: nothing to compare "
                "the watcher with"
            )
        value, filters = variants_of(req)[body.variant]
        scope, symbol = self.scope_of(req.set)
        title = req.title if value is None else f"{req.title} ({fmt(value, 'number')})"
        link = ResearchLink(
            study=title[:200],
            horizon=body.horizon,
            side=req.side,
            n=stats.n,
            mean_net=stats.mean_net,
            low=stats.mean_ci.low,
            high=stats.mean_ci.high,
        )
        alert = AlertIn(
            symbol=symbol,
            title=title[:160],
            trigger="every",
            rule=WatcherRule(
                kind="watcher", interval=req.bar_interval, filters=filters, scope=scope
            ),
            follow_up=FollowUpPlan(side=req.side, horizon=body.horizon),
            research=link,
        )
        return alerts.create(alert)

    def scope_of(self, study_set: StudySet) -> tuple[WatchScope, str]:
        """A watcher's scope of the set, and the symbol it is filed under."""
        s = study_set
        if s.kind == "research":
            return WatchScope(universe="research"), "SPY"
        if s.kind == "universe":
            return WatchScope(universe="trading"), self._universe.symbols[0].symbol
        if s.kind == "watchlist":
            listed = self.listed(s)
            return WatchScope(watchlist=s.watchlist), listed[0] if listed else "SPY"
        return WatchScope(), s.symbols[0]

    # ------------------------------------------------------------ the run

    def listed(self, study_set: StudySet) -> list[str]:
        s = study_set
        if s.kind == "symbols":
            listed = s.symbols
        else:
            source = ScreenSource(
                watchlist=s.watchlist, universe="trading" if s.kind == "universe" else None
            )
            listed = symbols_of(source, self._universe, self._watchlists)
        resolved = (i.symbol if (i := self._universe.resolve(x)) else x for x in listed)
        return list(dict.fromkeys(resolved))

    def run(self, req: EventStudyRequest, tick: Tick) -> StudyResult:
        s = self._settings()
        cfg = self.config(req.side, req.horizons)
        horizons = cfg.horizons
        left: list[LeftOut] = []
        reads, size, survivorship = self.read_set(req.set, req.bar_interval, left, tick)
        known, pending = self._events(req, reads, left)
        variants = variants_of(req)
        costs = self.costs(reads, req.bar_interval, cfg)
        key = self._key(req, horizons, s, reads, known, costs)
        with self._lock:
            cached = self._cache.get(key)
        if cached is not None:
            return self._keep(cached)
        inputs = self._inputs(req, reads, known, [f for _, f in variants], costs, left, tick)
        found = self.study(inputs, cfg, left, tick, regime=req.regime)
        values = [v for v, _ in variants]
        out = [v.model_copy(update={"value": values[i]}) for i, v in enumerate(found.variants)]
        tried = self._tried(req, horizons, out)
        result = StudyResult(
            id=key,
            computed_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            request=req,
            horizons=list(horizons),
            variants=out,
            occurrences=found.occurrences,
            occurrences_total=found.occurrences_total,
            family=found.family,
            fdr_q=cfg.fdr_q,
            fdr_method=cfg.fdr_method,
            minimum=cfg.minimum,
            draws=cfg.draws,
            block=cfg.block,
            costs=self.costs_text(),
            set_size=size,
            studied=len(inputs),
            left_out=left,
            survivorship=survivorship,
            events_pending=pending,
            tried=tried,
            watch_why=self._watch_why(req),
        )
        tick(1.0)
        return self._keep(result)

    # ------------------------------------------------------------ its parts (LK15 studies too)

    def config(self, side: Side, horizons: Sequence[int] | None = None) -> er.Config:
        """Settings' study of ``side`` (``horizons`` missing: Settings' too)."""
        s = self._settings()
        q = s.quant
        return er.Config(
            horizons=tuple(horizons or q.event_horizons),
            side=side,
            minimum=q.event_minimum,
            draws=s.calculations.draws,
            seed=s.calculations.seed,
            block=q.family_block_days,
            fdr_q=q.fdr_q,
            fdr_method=q.fdr_method,
        )

    def costs(
        self, reads: Sequence[SetRead], interval: Interval, cfg: er.Config
    ) -> dict[str, sh.Costs]:
        """Each symbol's costs, once the set is known to fit in the memory."""
        need = BYTES_A_BAR * (1 + len(cfg.horizons)) * sum(len(r.frame) for r in reads)
        if need > self._memory():
            raise EventStudyError(
                f"{fmt(len(reads), 'count')} symbols' bars need about "
                f"{fmt(need / 1e9, 'number')} GB, {fmt(self._memory() / 1e9, 'number')} GB at "
                "most (Settings > Storage): pick fewer symbols or a longer interval"
            )
        s = self._settings()
        spread = None if self._spreads is None else TableSpread(self._spreads, "quoted")
        return {r.info.symbol: self.costs_of(r.info, r.frame, interval, s, spread) for r in reads}

    @staticmethod
    def study(
        inputs: list[er.SymbolInput],
        cfg: er.Config,
        left: Sequence[LeftOut],
        tick: Tick,
        *,
        regime: bool = False,
    ) -> er.Result:
        """The study in a worker process (``left``: why there are no inputs)."""
        if not inputs:
            reasons = "; ".join(f"{x.symbol}: {x.reason}" for x in left[:5])
            raise EventStudyError(f"No symbol of the set could be studied ({reasons})")
        tick(0.5)
        context = multiprocessing.get_context("spawn")  # the same on Windows and Linux
        with ProcessPoolExecutor(max_workers=1, mp_context=context) as pool:
            try:
                return wait_for(pool.submit(compute, inputs, cfg, regime), tick, 0.5)
            except BaseException:
                pool.shutdown(wait=False, cancel_futures=True)
                raise

    def read_set(
        self, study_set: StudySet, interval: Interval, left: list[LeftOut], tick: Tick,
        read: Callable[[str], BarsResult] | None = None,
    ) -> tuple[list[SetRead], int, str]:  # fmt: skip
        """Each symbol's closed bars (research: cached daily bars, its membership mask), the
        set's size and its survivorship note. ``read``: another way to a symbol's bars."""
        if study_set.kind == "research":
            return self._read_members(left, tick, read)
        now = datetime.now(UTC)
        out: list[SetRead] = []
        listed = self.listed(study_set)
        for k, symbol in enumerate(listed):
            tick(0.3 * k / max(len(listed), 1))
            try:
                got = read(symbol) if read is not None else self._service.get_bars(
                    symbol, interval, limit=EVERYTHING, seconds=True, positive=False
                )  # fmt: skip
            except (ChartLabError, ValueError) as e:
                left.append(LeftOut(symbol=symbol, reason=f"no data: {_why(e)}"))
                continue
            at = last_closed(got.frame.time, interval, got.symbol, now)
            if at < 1:
                left.append(LeftOut(symbol=symbol, reason="no closed bars yet"))
                continue
            frame, extended = got.frame.take(slice(0, at + 1)), got.regular_hours is not None
            out.append(SetRead(got.symbol, frame, None, extended))
        note = (
            "Today's symbols: a list chosen now leaves out the ones that were dropped or failed "
            "(survivorship)"
        )
        return out, len(listed), note

    def _read_members(
        self, left: list[LeftOut], tick: Tick, read: Callable[[str], BarsResult] | None
    ) -> tuple[list[SetRead], int, str]:
        """``read_set`` of the research universe."""
        now = datetime.now(UTC)
        out: list[SetRead] = []
        research = self._research
        if research is None or not self._queue.research_loading:
            raise EventStudyError("Load the research universe first (Sectors > Universe > Load)")
        missing = self._queue.research_missing()
        members = research.members
        past = [m for m in members if not m.current]
        lost = 0
        for k, m in enumerate(members):
            if k % 50 == 0:
                tick(0.3 * k / max(len(members), 1))
            why = None
            frame = None
            if m.info.symbol in missing:
                why = "missing from the research universe (QB4)"
            else:
                cached = self._service.cached(m.info, Interval.D1)
                frame = None if cached is None or len(cached.frame) == 0 else cached.frame
                why = "no daily bars yet" if frame is None else None
            if frame is None:
                lost += not m.current
                left.append(LeftOut(symbol=m.info.symbol, reason=str(why)))
                continue
            if read is not None:
                try:
                    frame = read(m.info.symbol).frame
                except (ChartLabError, ValueError) as e:
                    left.append(LeftOut(symbol=m.info.symbol, reason=f"no data: {_why(e)}"))
                    continue
            else:
                frame = dividend_adjust(frame)
            at = last_closed(frame.time, Interval.D1, m.info, now)
            if at < 1:  # an entry needs a next bar
                left.append(LeftOut(symbol=m.info.symbol, reason="no closed bars yet"))
                continue
            frame = frame.take(slice(0, at + 1))
            days = frame.time // SECONDS_PER_DAY + EPOCH
            member = np.zeros(len(frame), dtype=np.bool_)
            for stay in m.stays:
                last = (stay.last or date.max).toordinal()
                member |= (days >= stay.first.toordinal()) & (days <= last)
            out.append(SetRead(m.info, frame, member))
        share = lost / len(past) if past else 0.0
        note = (
            "Point in time: each day's S&P 500 members since 2016; "
            f"{fmt(100 * share, 'percent')} of the past members have no bars here and are "
            "left out (survivorship)"
        )
        return out, len(members), note

    def _events(
        self, req: EventStudyRequest, reads: list[SetRead], left: list[LeftOut]
    ) -> tuple[dict[str, er.IntArray], int]:
        """Each symbol's instants its events were known (``known_at``), oldest first; the
        symbols without any are left out (and asked of the refresher)."""
        around = req.around
        if around is None or not reads:
            return {}, 0
        start = min(_day(int(r.frame.time[0])) for r in reads)
        end = datetime.now(UTC).date()
        symbols = [r.info.symbol for r in reads]
        events = self._calendar.events(start, end, symbols, [around.kind])
        market = around.kind in AHEAD_KINDS  # the market's dates, not a symbol's
        out: dict[str, er.IntArray] = {}
        without: list[SymbolInfo] = []
        for r in reads:
            if around.kind in {"holiday", "early_close"} and calendar_for(r.info) != "nyse":
                left.append(LeftOut(symbol=r.info.symbol, reason="holidays are the NYSE's"))
                continue
            mine = [
                e
                for e in events
                if (e.symbol is None if market else e.symbol == r.info.symbol)
                and e.source != "tase"  # the holidays are the NYSE's (above)
            ]
            if not mine:
                without.append(r.info)
                kind = around.kind.replace("_", " ")
                left.append(LeftOut(symbol=r.info.symbol, reason=f"no {kind} dates held yet"))
                continue
            hours = session_hours(r.info)
            out[r.info.symbol] = np.array(sorted(known_at(e, hours) for e in mine), np.int64)
        pending: list[str] = []
        if without and self._refresher is not None and not market:
            pending = self._refresher.pending(without)
            if pending:
                names = set(pending)
                self._refresher.ask([i for i in without if i.symbol in names])
        return out, len(pending)

    def _inputs(
        self,
        req: EventStudyRequest,
        reads: list[SetRead],
        known: dict[str, er.IntArray],
        variants: list[ScreenFilters],
        costs: dict[str, sh.Costs],
        left: list[LeftOut],
        tick: Tick,
    ) -> list[er.SymbolInput]:
        interval = req.bar_interval
        out: list[er.SymbolInput] = []
        for k, r in enumerate(reads):
            tick(0.3 + 0.2 * k / max(len(reads), 1))
            if req.around is not None and r.info.symbol not in known:
                continue
            frame, info = r.frame, r.info
            try:
                longer = [i.interval for i in req.filters.indicators if i.interval is not None]
                source = IndicatorSource(
                    frame, interval, self._context(r), longer, info, self._peers(req)
                )
                closes = close_times(frame.time, interval, info)
                around = None
                if req.around is not None:
                    a = req.around
                    around = er.around_mask(closes, known[info.symbol], a.start, a.end)
                sigs = signals_of(
                    frame, interval, info, variants, source, self._sector(info.symbol), around
                )
            except (ChartLabError, ValueError) as e:
                left.append(LeftOut(symbol=info.symbol, reason=f"no data: {_why(e)}"))
                continue
            out.append(
                er.SymbolInput(info.symbol, frame, sigs, r.enterable(interval), costs[info.symbol])
            )
        return out

    def _context(self, r: SetRead) -> Callable[[Interval], BarFrame]:
        """An indicator's own longer interval (LP8): closed bars by now."""

        def context(longer: Interval) -> BarFrame:
            got = self._service.get_bars(r.info.symbol, longer, limit=EVERYTHING, positive=False)
            now = datetime.now(UTC).timestamp()
            return got.frame.take(close_times(got.frame.time, longer, got.symbol) <= now)

        return context

    def _peers(self, req: EventStudyRequest) -> Callable[[str, Interval], BarFrame]:
        """Another symbol's bars (an indicator's benchmark): research reads the cache only."""

        def peers(symbol: str, interval: Interval) -> BarFrame:
            if req.set.kind == "research":
                info = self._service.resolve(symbol)
                cached = self._service.cached(info, interval)
                if cached is None:
                    raise EventStudyError(f"No cached bars of {symbol}")
                return dividend_adjust(cached.frame)
            return self._service.get_bars(
                symbol, interval, limit=EVERYTHING, seconds=True, positive=False
            ).frame

        return peers

    @staticmethod
    def costs_of(
        info: SymbolInfo,
        frame: BarFrame,
        interval: Interval,
        s: AppSettings,
        spread: TableSpread | None,
    ) -> sh.Costs:
        b, market = s.backtests, market_of(info)
        half = np.full(len(frame), assumed_spread_pct(market, s.notifications.follow_up) / 100)
        h_open, h_close = half, half
        if spread is not None and interval.is_intraday:
            halves = spread.halves(info, frame.time)
            if halves is not None:  # 0 outside the regular hours: nothing is sampled there
                h_open = np.where(halves[0] > 0, halves[0], half)
                h_close = np.where(halves[1] > 0, halves[1], half)
        cost = b.crypto_cost_pct if market == "coin" else b.cost_pct
        return sh.Costs(cost / 100, b.slippage_bps / 10_000, h_open, h_close)

    def costs_text(self) -> str:
        s = self._settings()
        b, f = s.backtests, s.notifications.follow_up
        return (
            f"Commission {fmt(b.cost_pct, 'percent')} a fill (coins "
            f"{fmt(b.crypto_cost_pct, 'percent')}), slippage {fmt(b.slippage_bps, 'number')} bps, "
            f"half a spread a side: measured where sampled, else US "
            f"{fmt(f.spread_us_pct, 'percent')}, TASE {fmt(f.spread_tase_pct, 'percent')}, coins "
            f"{fmt(f.spread_coin_pct, 'percent')}"
        )

    @staticmethod
    def _key(
        req: EventStudyRequest,
        horizons: tuple[int, ...],
        s: AppSettings,
        reads: list[SetRead],
        known: dict[str, er.IntArray],
        costs: dict[str, sh.Costs],
    ) -> str:
        """The hash of the inputs: the request, the settings it reads, each symbol's bars, its
        membership (research), its spreads and its events."""
        q = s.quant
        parts = {
            "request": req.model_dump(mode="json"),
            "horizons": horizons,
            "settings": [
                q.event_minimum, q.family_block_days, q.fdr_q, q.fdr_method,
                s.calculations.draws, s.calculations.seed, s.backtests.model_dump(mode="json"),
                s.notifications.follow_up.model_dump(mode="json"),
            ],
            "bars": [
                (r.info.symbol, _digest(
                    r.frame.time, r.frame.open, r.frame.high, r.frame.low, r.frame.close,
                    r.member, costs[r.info.symbol].half_open, costs[r.info.symbol].half_close,
                ))
                for r in reads
            ],
            "events": {k: v.tolist() for k, v in known.items()},
        }  # fmt: skip
        text = json.dumps(parts, sort_keys=True, default=str)
        return hashlib.sha256(text.encode()).hexdigest()[:32]

    def _tried(
        self, req: EventStudyRequest, horizons: tuple[int, ...], variants: list[Variant]
    ) -> int:
        """The study's conditions among its set's trials; how many the set has had."""
        asked = {"interval", "filters", "window", "around", "side"}
        return self.tried(
            req.set, req.model_dump(mode="json", include=asked), horizons,
            {str(v.value): v.horizons for v in variants},
        )  # fmt: skip

    def tried(
        self,
        s: StudySet,
        asked: Mapping[str, object],
        horizons: Sequence[int],
        found: Mapping[str, Sequence[HorizonStats]],
    ) -> int:
        """Record each condition (``asked`` with each name of ``found``) and horizon among the
        set's trials (its edge, 0 for none); how many the set has had."""
        where = {
            "research": "research",
            "universe": "universe",
            "watchlist": f"watchlist:{s.watchlist}",
            "symbols": "symbols:" + ",".join(sorted(s.symbols)),
        }[s.kind]
        condition = json.dumps(asked, sort_keys=True)
        base = hashlib.sha1(condition.encode()).hexdigest()  # noqa: S324 - a key
        values = {
            f"{base}|{name}|{h}": stats.edge or 0.0
            for name, each in found.items()
            for h, stats in zip(horizons, each, strict=True)
        }
        return record(self._trials, TRIALS, where, values).count

    @staticmethod
    def _watch_why(req: EventStudyRequest) -> str | None:
        if req.around is not None:
            return "A window around an event is not a watcher's condition: study without it"
        if req.set.kind == "symbols" and len(req.set.symbols) > 1:
            return (
                "A watcher watches one symbol, a watchlist or a universe: save these symbols as "
                "a watchlist first"
            )
        return None


def _digest(*arrays: object) -> str:
    h = hashlib.sha256()
    for a in arrays:
        if a is not None:
            h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def _day(t: int) -> date:
    return date.fromordinal(t // SECONDS_PER_DAY + EPOCH)


def _why(e: Exception) -> str:
    return e.detail if isinstance(e, ChartLabError) else str(e)


# --- The endpoints ------------------------------------------------------------------------------


def get_event_research(request: Request) -> EventResearch:
    return cast("EventResearch", request.app.state.event_research)


Studies = Annotated[EventResearch, Depends(get_event_research)]
_MISSING: dict[int | str, dict[str, str]] = {
    404: {"description": "Not kept, or no such saved study (problem+json)"}
}


@router.post("/research/events", response_model=JobOut, status_code=202)
def start_study(body: EventStudyRequest, studies: Studies) -> JobOut:
    """Start a study (a job: ``/planner/jobs/{id}`` has its progress and Stop)."""
    return studies.start(body)


@router.get("/research/events/jobs/{job_id}", response_model=StudyResult)
def study_result(job_id: str, request: Request) -> StudyResult:
    """The study's result once its job has ended."""
    jobs = cast("Jobs", request.app.state.planner_jobs)
    return jobs.result(job_id, StudyResult)


@router.get("/research/events/saved", response_model=list[SavedStudy])
def list_saved(studies: Studies) -> list[SavedStudy]:
    return studies.saved()


@router.put("/research/events/saved/{name}", response_model=SavedStudy, responses=_MISSING)
def save_study(name: DocumentName, body: SaveStudy, studies: Studies) -> SavedStudy:
    """Save a kept result by name (a name taken is replaced; at most 50)."""
    return studies.save(name, body.id)


@router.get("/research/events/saved/{name}", response_model=StudyResult, responses=_MISSING)
def load_study(name: DocumentName, studies: Studies) -> StudyResult:
    return studies.load(name)


@router.delete("/research/events/saved/{name}", status_code=204, responses=_MISSING)
def delete_study(name: DocumentName, studies: Studies) -> Response:
    studies.delete(name)
    return Response(status_code=204)


@router.post("/research/events/watch", response_model=Alert, status_code=201, responses=_MISSING)
def watch_study(body: WatchStudy, studies: Studies, request: Request) -> Alert:
    """Watch this: the studied condition as a watcher with a follow-up plan, linked to the
    study (NT4's record is compared with it)."""
    return studies.watch(body, cast("AlertService", request.app.state.alerts))
