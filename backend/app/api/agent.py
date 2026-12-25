r"""``/api/research/agent`` - the research agent (NT7, ADR 0170): it searches a closed space of
conditions (``app.analysis.agent_space``) on a set of symbols, tests each as honestly as the
project knows how (``app.analysis.agent_search``) and proposes the few survivors as watchers,
each with the evidence for and against. Paper research: a proposal is a condition to watch,
never an order.

**The run** is a job (``/planner/jobs`` has its progress and Stop): the bars in the job's thread
(NT5's reading of the set: closed daily bars, the research universe point in time), the search
and the holdout in a spawned worker process, so neither the alerts' thread nor the screen waits
for it. The worker gets the **discovery** bars first (every frame cut before the holdout) and
returns the finalists; only then are the whole frames sent, for the finalists alone. A symbol
whose atoms fail is a note on its line, never a stop.

**The space** is the plain one (the templates asked), or Claude's narrowing of it toward a goal
in words (``app.assistant.agent_goal``: the goal and the catalogue are sent, never a symbol, a
date, a bar or a result), plus QB8's features when asked. The budget draws the candidates.

**Counting.** Every candidate is a trial of the set, side and horizon (``trials.record``, its
per-date Sharpe): the Deflated Sharpe's :math:`N` is every candidate ever tried there. The
holdout's **ledger** (one per set, side and horizon) keeps the holdout's first day (later runs
search only before it), every judged candidate's :math:`p` and the runs that looked:
Benjamini-Hochberg's family is all of them, and a dismissed proposal stays counted.

**Approve** makes an NT2 watcher on the run's set with an NT4 follow-up plan (the run's side and
horizon, no stop and no target), linked to the holdout's interval of the mean net (NT5's Watch
this): a live record that falls out of it is flagged on the proposal's card and on the watcher's
follow-up record. **Dismiss** keeps the proposal in the log.

**Nightly** (Settings > Quant, off by default): once a session's close is in the market's bars,
one run on the research universe or the trading universe, long, at Settings > Quant's horizon;
its new proposals go to Telegram when Settings > Quant asks.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import math
import multiprocessing
import queue
import secrets as random_secrets
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import Future, ProcessPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import replace
from datetime import UTC, date, datetime
from functools import lru_cache
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, cast

import numpy as np
from fastapi import APIRouter, Depends, Request

from app.analysis import agent_search as ag
from app.analysis import setup_history as sh
from app.analysis.agent_space import Atom, Candidate, Template, atoms, candidates
from app.analysis.expr_eval import Compiled, Context, Values, compile_expression
from app.analysis.watch import FALSE, TRUE, verdicts
from app.api import failures
from app.api.deps import get_leaderboard, get_leaderboard_jobs
from app.api.evaluate import WALK_STEPS
from app.api.event_research import BYTES_A_BAR, EventResearch
from app.api.jobs import Cancelled, JobOut, Jobs, Tick, job_out
from app.api.leaderboard import BUSY, RESEARCH, add_families
from app.api.leaderboard import Jobs as BoardJobs
from app.api.relations_run import closed_days
from app.api.trials import Trials, counted, record
from app.assistant import agent_goal
from app.assistant.claude import ClaudeNotConfiguredError, Turn, checked
from app.assistant.meter import Ledger
from app.backtest.families import Axis
from app.backtest.families import Family as Rule
from app.backtest.profiles import ProfileId
from app.backtest.research import moved
from app.backtest.signals import IndicatorSource
from app.backtest.strategy import RulesStrategy
from app.data.alerts import AlertIn, AlertService, WatcherRule
from app.data.bar_service import BarService
from app.data.follow_ups import FollowUpService
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.display import fmt, plural
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.models.agent import (
    MAX_PROPOSALS,
    MAX_RUNS,
    AgentLog,
    AgentRequest,
    AgentRun,
    Family,
    Finalist,
    Proposal,
    ProposalDecision,
    ProposalEvidence,
)
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval
from app.models.event_research import StudySet
from app.models.follow_ups import FollowUpPlan, ResearchLink
from app.models.screens import FilterGroup, FilterRow, LeftOut, ScreenOperand
from app.models.settings import AppSettings
from app.models.symbols import SymbolInfo
from app.settings_live import background_seconds
from app.storage.documents import SCHEMA_VERSION, DocumentStore

if TYPE_CHECKING:
    import anthropic
    from anthropic.types.beta import BetaTextBlockParam

    from app.notify.service import Notifier

logger = logging.getLogger(__name__)
router = APIRouter(tags=["research"])

JOB_KIND = "agent"
#: The trials' structure (``trials.record``): one per set, side and horizon.
TRIALS = "agent"
RUN, PROPOSAL, LEDGER, NIGHTLY = "run-", "proposal-", "ledger-", "nightly"
MARKET = "SPY"
EPOCH = date(1970, 1, 1).toordinal()
INTERRUPTED = "Interrupted: ChartLab stopped during the run"


class AgentError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "agent"


class ProposalNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "proposal_not_found"


# --- the worker process -------------------------------------------------------------------------


def _ticker(progress: Any, stopped: Any) -> ag.Progress:  # noqa: ANN401 - a Manager's proxies
    """The stage's progress to the job, and the job's Stop as ``Cancelled`` in the worker."""

    def tick(done: float) -> None:
        if stopped is not None and stopped.is_set():
            raise Cancelled
        if progress is not None:
            progress.put(done)

    return tick


@lru_cache(maxsize=256)
def _compiled(text: str) -> Compiled:
    return compile_expression(text, Interval.D1)


def _no_context(longer: Interval) -> BarFrame:
    raise AgentError(f"The agent's atoms read daily bars only, not {longer}")


def atom_rows(frame: BarFrame, info: SymbolInfo, exprs: Sequence[str]) -> ag.Int8Array:
    """Each atom's verdict at every bar, as a watcher computes it (``watch.verdicts``: one
    expression row each), in the search's order (F, U, T)."""
    source = IndicatorSource(frame, Interval.D1, _no_context, [], info)

    def own(spec_id: str, p: object) -> dict[str, Any]:
        return dict(source(spec_id, None, cast("dict[str, object]", p)))

    compiled = {e: _compiled(e) for e in exprs}
    fields = Values({}, compiled, Context(frame, own, calendar_for(info)))
    groups = [FilterGroup(rows=[FilterRow(left=ScreenOperand(expr=e))]) for e in exprs]
    rows: list[ag.Int8Array] = []
    with np.errstate(all="ignore"):
        verdicts(groups, frame, [fields], rows)
    v = np.stack(rows)
    return np.select([v == TRUE, v == FALSE], [ag.T, ag.F], ag.U).astype(np.int8)


def _verdicts(
    infos: Sequence[SymbolInfo], exprs: Sequence[str], notes: list[str]
) -> ag.AtomVerdicts:
    """Each symbol's atom rows; a symbol whose atoms fail is a note and undecided bars."""

    def get(k: int, frame: BarFrame, used: Sequence[int]) -> ag.Int8Array:
        try:
            return atom_rows(frame, infos[k], [exprs[i] for i in used])
        except (ChartLabError, ValueError, ArithmeticError) as e:
            notes.append(f"{infos[k].symbol}: {e.detail if isinstance(e, ChartLabError) else e}")
            return np.full((len(used), len(frame)), ag.U, dtype=np.int8)

    return get


def discover_stage(
    symbols: list[ag.Symbol],
    infos: list[SymbolInfo],
    exprs: list[str],
    cands: list[Candidate],
    cfg: ag.Config,
    progress: Any = None,  # noqa: ANN401 - a Manager's proxies
    stopped: Any = None,  # noqa: ANN401
) -> tuple[ag.Discovery, list[str]]:
    """The worker's first stage: the search on the discovery bars, and the failed symbols."""
    notes: list[str] = []
    tick = _ticker(progress, stopped)
    return ag.discover(symbols, _verdicts(infos, exprs, notes), cands, cfg, tick), notes


def judge_stage(
    symbols: list[ag.Symbol],
    infos: list[SymbolInfo],
    exprs: list[str],
    finalists: list[Candidate],
    discovery: ag.Discovery,
    cfg: ag.Config,
    prior: list[float],
    trials: tuple[int, float],
    progress: Any = None,  # noqa: ANN401 - a Manager's proxies
    stopped: Any = None,  # noqa: ANN401
) -> tuple[ag.Judged, list[str]]:
    """The worker's second stage: G1's regime at each bar, then the finalists on the holdout,
    and the failed symbols."""
    spec = get_spec("regime")
    with np.errstate(all="ignore"):
        symbols = [replace(s, regime=spec.run(s.frame, {})["regime"]) for s in symbols]
    notes: list[str] = []
    picked = discovery.finalists
    judged = ag.judge(
        symbols,
        _verdicts(infos, exprs, notes),
        finalists,
        [discovery.samples[i] for i in picked],
        [int(discovery.folds_positive[i]) for i in picked],
        cfg,
        prior,
        *trials,
        _ticker(progress, stopped),
    )
    return judged, notes


def _drain(progress: Any) -> float:  # noqa: ANN401 - a Manager's proxy
    """The newest fraction in the queue (0 for none), the queue left empty."""
    done = 0.0
    with contextlib.suppress(queue.Empty):
        while True:
            done = float(progress.get_nowait())
    return done


def _wait[T](future: Future[T], tick: Tick, span: tuple[float, float], progress: Any) -> T:  # noqa: ANN401
    """The stage's result, ticking with the worker's progress (a Stop raises in the worker)."""
    low, high = span
    while True:
        try:
            return future.result(timeout=0.25)
        except FutureTimeout:
            done = _drain(progress)
            tick(low + (high - low) * done if done else low)


# --- the service --------------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def where_of(s: StudySet) -> str:
    """The set's name among the trials (NT5's)."""
    return {
        "research": "research",
        "universe": "universe",
        "watchlist": f"watchlist:{s.watchlist}",
        "symbols": "symbols:" + ",".join(sorted(s.symbols)),
    }[s.kind]


def strategy_of(p: Proposal) -> Rule:
    """A proposal as a family of the Position board (BT4): in while its rule holds, out after its
    horizon, no stop, sized as the board's own rules; its one axis is how long it holds. It is
    walked on its own side only."""
    text = (
        f"The research agent's rule, one of {fmt(p.family.tried, 'count')} it tried on data to "
        f"{p.created[:10]}. This board scores it on days the agent had already seen: only days "
        "after that are new to it."
    )
    strategy = RulesStrategy.model_validate(
        {
            "profile": "position",
            "description": text,
            "indicators": [{"id": "expr", "params": {"expression": p.expression}}],
            p.side: {
                "entry": [
                    [
                        {
                            "left": {"indicator": 0, "output": "value"},
                            "op": "gt",
                            "right": {"value": 0.5},
                        }
                    ]
                ],
            },
            "exits": {"time_stop_bars": p.horizon},
            "sizing": {"kind": "volatility", "value": 15},
        }
    )
    held = {moved(p.horizon, step, True, 1, None) for step in WALK_STEPS}
    axis = Axis("Bars held", ("exits", "time_stop_bars"), tuple(sorted(held)))
    name = f"{p.title[:100]}, {plural(p.horizon, 'day')}"
    return Rule(f"{RESEARCH}{p.id}", ProfileId.POSITION, name, strategy, (axis,))


class ResearchAgent:
    """The runs (jobs), their proposals and the holdout's ledgers in one store, the nightly
    thread."""

    def __init__(
        self,
        store: DocumentStore,
        studies: EventResearch,
        universe: Universe,
        trials: DocumentStore,
        jobs: Jobs,
        settings: Callable[[], AppSettings],
        memory: Callable[[], float],
        *,
        claude: Callable[[], object | None],
        meter: Ledger,
        secrets: Callable[[], tuple[str, ...]],
        notifier: Notifier | None = None,
        market: Callable[[], BarFrame | None] | None = None,
        thread: bool = False,
    ) -> None:
        self._store, self._studies, self._universe = store, studies, universe
        self._trials, self._jobs, self._settings, self._memory = trials, jobs, settings, memory
        self._claude, self._meter, self._secrets = claude, meter, secrets
        self._notifier, self._market = notifier, market
        self._lock = threading.Lock()
        # A decision against the prune and a second click: one watcher, never an orphan.
        self._deciding = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        if thread:
            self._thread = threading.Thread(target=self._loop, daemon=True, name="research-agent")
            self._thread.start()

    # ------------------------------------------------------------ the log

    def log(self, follow_ups: FollowUpService | None = None) -> AgentLog:
        runs: list[AgentRun] = []
        proposals: list[Proposal] = []
        for name, _, _, doc in self._store.list():
            if name.startswith(RUN):
                runs.append(AgentRun.model_validate(doc["run"]))
            elif name.startswith(PROPOSAL):
                proposals.append(Proposal.model_validate(doc["proposal"]))
        links = {
            p.watcher: link
            for p in proposals
            if p.watcher is not None and (link := self._link(p)) is not None
        }
        if links and follow_ups is not None:
            decayed = {
                r.alert_id
                for r in follow_ups.records(links)
                if r.research is not None and r.research.decayed
            }
            proposals = [p.model_copy(update={"flagged": p.watcher in decayed}) for p in proposals]
        runs.sort(key=lambda r: r.started, reverse=True)
        busy = self.running()
        runs = [
            r.model_copy(
                update={
                    "finalists": r.finalists if k == 0 else [],  # the newest run's (light)
                    "error": r.error or (None if r.finished or (busy and k == 0) else INTERRUPTED),
                }
            )
            for k, r in enumerate(runs)
        ]
        proposals.sort(key=lambda p: p.created, reverse=True)
        return AgentLog(runs=runs, proposals=proposals)

    def decide(self, proposal_id: str, body: ProposalDecision, alerts: AlertService) -> Proposal:
        """Approve (a watcher with a follow-up plan, linked to the holdout) or Dismiss (kept in
        the log, and counted); an approved one back to proposed, its watcher deleted (the chat's
        Undo, XY11: it stays counted)."""
        name = PROPOSAL + proposal_id
        with self._deciding:
            found = self._store.get(name)
            if found is None:
                raise ProposalNotFoundError(f"No proposal {proposal_id!r}")
            p = Proposal.model_validate(found[1]["proposal"])
            update: dict[str, object] = {"state": body.state, "decided": _now()}
            if body.state == "proposed":  # Undo (XY11): back from approved, its watcher gone
                if p.state != "approved":
                    raise AgentError(f"Only an approved proposal goes back, not a {p.state} one")
                if p.watcher is not None:
                    with contextlib.suppress(ChartLabError):  # deleted by hand meanwhile
                        alerts.delete(p.watcher)
                update |= {"decided": None, "watcher": None}
            elif p.state != "proposed":
                raise AgentError(f"This proposal is already {p.state}")
            elif body.state == "approved":
                update["watcher"] = self._watch(p, alerts)
            else:
                update["reason"] = body.reason
            p = p.model_copy(update=update)
            self._store.put(
                name, found[0], {"schema_version": SCHEMA_VERSION, "proposal": _dump(p)}
            )
        return p

    def test(self, proposal_id: str, boards: DocumentStore) -> Proposal:
        """Its rule among the Position board's (BT4): the next run walks it. Beside Approve, not
        instead of it: the proposal's state stays."""
        name = PROPOSAL + proposal_id
        with self._deciding:
            found = self._store.get(name)
            if found is None:
                raise ProposalNotFoundError(f"No proposal {proposal_id!r}")
            p = Proposal.model_validate(found[1]["proposal"])
            if p.state == "dismissed" or p.tested is not None:
                raise AgentError(
                    "This proposal was dismissed"
                    if p.tested is None
                    else "Its rule was already added to the Position board"
                )
            rule = strategy_of(p)
            add_families(boards, ProfileId.POSITION, [rule])
            p = p.model_copy(update={"tested": rule.id})
            self._store.put(
                name, found[0], {"schema_version": SCHEMA_VERSION, "proposal": _dump(p)}
            )
        return p

    def untest(self, proposal_id: str) -> None:
        """Its rule was removed from the board (BT6): the proposal is an idea again."""
        name = PROPOSAL + proposal_id
        with self._deciding:
            found = self._store.get(name)
            if found is None:
                return  # pruned from the log meanwhile
            p = Proposal.model_validate(found[1]["proposal"]).model_copy(update={"tested": None})
            self._store.put(
                name, found[0], {"schema_version": SCHEMA_VERSION, "proposal": _dump(p)}
            )

    def _watch(self, p: Proposal, alerts: AlertService) -> str:
        if p.set.kind == "symbols" and len(p.set.symbols) > 1:
            raise AgentError(
                "A watcher watches one symbol, a watchlist or a universe: save these symbols as "
                "a watchlist first"
            )
        link = self._link(p)
        if link is None:
            raise AgentError("The holdout has no interval of the mean net to compare with")
        scope, symbol = self._studies.scope_of(p.set)
        alert = AlertIn(
            symbol=symbol,
            title=f"Agent: {p.title}"[:160],
            trigger="every",
            rule=WatcherRule(kind="watcher", interval=Interval.D1, filters=p.filters, scope=scope),
            follow_up=FollowUpPlan(side=p.side, horizon=p.horizon),
            research=link,
        )
        return alerts.create(alert).id

    @staticmethod
    def _link(p: Proposal) -> ResearchLink | None:
        hold = p.evidence.holdout
        if hold.mean_ci is None or hold.mean_net is None:
            return None
        return ResearchLink(
            study=f"Agent: {p.title}"[:200],
            horizon=p.horizon,
            side=p.side,
            n=hold.n,
            mean_net=hold.mean_net,
            low=hold.mean_ci.low,
            high=hold.mean_ci.high,
        )

    # ------------------------------------------------------------ the run

    def running(self) -> bool:
        job = self._jobs.last.get(JOB_KIND)
        return job is not None and job.ended is None

    def chat_runs_today(self) -> int:
        """Runs started from the chat on this UTC day (XY11's daily limit)."""
        today = _now()[:10]
        runs = [
            cast("dict[str, Any]", doc["run"])
            for name, _, _, doc in self._store.list()
            if name.startswith(RUN)
        ]
        return sum(1 for r in runs if r.get("chat") and str(r["started"]).startswith(today))

    @staticmethod
    def new_id() -> str:
        """A run's id (``start`` takes one, so the chat's card knows it before the run)."""
        stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        return f"{stamp}-{random_secrets.token_hex(3)}"

    def start(
        self,
        req: AgentRequest,
        *,
        nightly: bool = False,
        run_id: str | None = None,
        chat: bool = False,
    ) -> JobOut:
        if req.goal.strip() and self._claude() is None:
            raise ClaudeNotConfiguredError(
                "Claude is off: put ANTHROPIC_API_KEY=<your key> in the .env file at the repo "
                "root and restart the app, or run without a goal"
            )
        with self._lock:
            if self.running():
                raise AgentError("The agent is already running: wait for it, or stop it")
            run_id = run_id or self.new_id()
            job = self._jobs.start(
                JOB_KIND,
                lambda tick: self.run(req, tick, nightly=nightly, run_id=run_id, chat=chat),
            )
        return job_out(job)

    def run(
        self,
        req: AgentRequest,
        tick: Tick,
        *,
        nightly: bool = False,
        run_id: str,
        chat: bool = False,
    ) -> AgentRun:
        s = self._settings()
        q = s.quant
        horizon = req.horizon or q.agent_horizon
        run = AgentRun(
            id=run_id,
            started=_now(),
            nightly=nightly,
            chat=chat,
            request=req,
            horizon=horizon,
            holdout_pct=q.agent_holdout_pct,
            seeded="",
        )
        self._save_run(run)
        try:
            space, seeded = self._space(req)
            run = run.model_copy(update={"seeded": seeded})
            self._save_run(run)
            run = self._run(run, s, space, tick)
        except Cancelled:
            self._save_run(run.model_copy(update={"finished": _now(), "error": "Stopped"}))
            raise
        except Exception as e:
            why = e.detail if isinstance(e, ChartLabError) else str(e)[:500]
            self._save_run(run.model_copy(update={"finished": _now(), "error": why}))
            raise
        self._save_run(run)
        return run

    def _run(self, run: AgentRun, s: AppSettings, space: list[Atom], tick: Tick) -> AgentRun:
        req, q, h = run.request, s.quant, run.horizon
        tick(0.05)
        left: list[LeftOut] = []
        symbols, infos, size, survivorship = self._symbols(req, s, left, tick)
        where = f"{where_of(req.set)}|{req.side}|{h}"
        ledger_name, ledger, runs, held = self._ledger(where)
        # The holdout keeps its first day: bars that judged a finalist are never searched later
        # (new days join the holdout); its share is the one Settings > Quant had then.
        if held is None:
            pct = q.agent_holdout_pct
            held = (ag.holdout_cut([x.frame for x in symbols], pct), pct)
        cut, pct = held
        # Each run on the same holdout draws other pairs and triples (the singles are all of
        # them): rerunning explores, and every draw stays counted.
        cands = candidates(
            space,
            req.budget or q.agent_budget,
            s.calculations.seed + runs,
            q.agent_max_atoms,
            q.agent_pair_share / 100,
        )
        cfg = _config(s, req, h, cut)
        exprs = [a.expr for a in space]
        early = ag.discovery_slice(symbols, cut)  # the search never gets a bar of the holdout
        info_of = {i.symbol: i for i in infos}
        early_infos = [info_of[e.symbol] for e in early]
        context = multiprocessing.get_context("spawn")  # the same on Windows and Linux
        with (
            context.Manager() as manager,
            ProcessPoolExecutor(max_workers=1, mp_context=context) as pool,
        ):
            progress, stopped = manager.Queue(), manager.Event()
            channels = (progress, stopped)
            try:
                stage = pool.submit(
                    discover_stage, early, early_infos, exprs, cands, cfg, *channels
                )
                found, notes = _wait(stage, tick, (0.3, 0.8), progress)
                _drain(progress)  # the first stage's last fraction
                tried = self._count(where, cands, space, found)
                finalists = [cands[i] for i in found.finalists]
                keys = {c.key(space) for c in finalists}
                prior = [p for k, p in ledger.items() if k not in keys]
                trials = (tried.count, tried.variance)
                stage2 = pool.submit(
                    judge_stage, symbols, infos, exprs, finalists, found, cfg, prior, trials,
                    *channels,
                )  # fmt: skip
                judged, held_notes = _wait(stage2, tick, (0.8, 0.97), progress)
            except BaseException:
                stopped.set()
                pool.shutdown(wait=True, cancel_futures=True)
                raise
        ledger.update({c.key(space): p for c, p in zip(finalists, judged.p, strict=True)})
        self._put(ledger_name, {"p": ledger, "runs": runs + 1, "cut": cut, "pct": pct})
        family = Family(
            candidates=len(cands),
            finalists=len(finalists),
            tried=tried.count,
            holdout_family=len(ledger),
            holdout_runs=runs + 1,
        )
        out, others = self._propose(run, space, finalists, judged, family, cut)
        run = run.model_copy(
            update={
                "finished": _now(),
                "holdout_from": cut,
                "holdout_pct": pct,
                "family": family,
                "proposals": [p.id for p in out],
                "finalists": others,
                "set_size": size,
                "studied": len(symbols),
                "notes": [f"{x.symbol}: {x.reason}" for x in left]
                + list(dict.fromkeys(notes + held_notes)),
                "survivorship": survivorship,
            }
        )
        if run.nightly and out and q.agent_telegram and self._notifier is not None:
            self._notifier.enqueue_text(f"agent:{run.id}", telegram_text(run, out))
        tick(1.0)
        return run

    def _propose(
        self,
        run: AgentRun,
        space: list[Atom],
        finalists: list[Candidate],
        judged: ag.Judged,
        family: Family,
        cut: int,
    ) -> tuple[list[Proposal], list[Finalist]]:
        """The run's proposals (a rule already proposed on the set, side and horizon is not
        proposed again), saved; its other finalists with the gate each failed."""
        req = run.request
        known = self._proposed(req.set, req.side, run.horizon)
        picked: list[int] = []
        for c in judged.proposed:
            if finalists[c].key(space) in known:
                why = "survived, but already proposed on this set, side and horizon (the log)"
                judged.evidence[c] = judged.evidence[c].model_copy(update={"why_not": why})
            else:
                picked.append(c)
        out = [
            self._proposal(run, k, finalists[c], space, judged.evidence[c], family, cut)
            for k, c in enumerate(picked)
        ]
        for p in out:
            self._put(PROPOSAL + p.id, {"proposal": _dump(p)})
        self._prune()
        others = [
            Finalist(title=c.words(space), expression=c.key(space), evidence=judged.evidence[k])
            for k, c in enumerate(finalists)
            if k not in picked
        ]
        return out, others

    def _symbols(
        self, req: AgentRequest, s: AppSettings, left: list[LeftOut], tick: Tick
    ) -> tuple[list[ag.Symbol], list[SymbolInfo], int, str]:
        """The set's closed daily bars (NT5's reading), each with its eligible bars and its
        costs; the set's size and its survivorship note."""
        reads, size, survivorship = self._studies.read_set(
            req.set, Interval.D1, left, lambda x: tick(0.05 + 0.2 * x / 0.3)
        )
        need = BYTES_A_BAR * 3 * sum(len(r.frame) for r in reads)
        if need > self._memory():
            raise AgentError(
                f"{fmt(len(reads), 'count')} symbols' bars need about "
                f"{fmt(need / 1e9, 'number')} GB, {fmt(self._memory() / 1e9, 'number')} GB at "
                "most (Settings > Storage): pick fewer symbols"
            )
        symbols: list[ag.Symbol] = []
        for r in reads:
            ok = sh.eligible(r.frame, np.ones(len(r.frame)), None)
            if r.member is not None:
                ok &= r.member
            costs = EventResearch.costs_of(r.info, r.frame, Interval.D1, s, None)
            symbols.append(ag.Symbol(r.info.symbol, r.frame, ok, costs))
        if not symbols:
            reasons = "; ".join(f"{x.symbol}: {x.reason}" for x in left[:5])
            raise AgentError(f"No symbol of the set could be read ({reasons})")
        return symbols, [r.info for r in reads], size, survivorship

    def _space(self, req: AgentRequest) -> tuple[list[Atom], str]:
        """The atoms searched, and how they were chosen, in words."""
        templates: list[Template] = [t for t in req.templates if t != "qb8"]
        space, seeded = atoms(templates), "The plain space of the templates asked"
        goal = req.goal.strip()
        if goal:
            client = self._claude()
            if client is None:
                raise ClaudeNotConfiguredError("Claude is off: run without a goal")
            blocks: list[BetaTextBlockParam] = [
                {
                    "type": "text",
                    "text": agent_goal.system(),
                    "cache_control": {"type": "ephemeral"},
                }
            ]
            draft, _, _ = checked(
                cast("anthropic.Anthropic", client),
                self._meter.plan("research"),
                blocks,
                [Turn(role="user", text=json.dumps({"goal": goal}))],
                agent_goal.space_schema(),
                lambda text, _last: agent_goal.accept(text),
                self._secrets(),
            )
            space = atoms([t for t in draft.templates if t in templates], draft.groups)
            if not space and not req.qb8:
                raise AgentError(
                    "Claude's templates for this goal are all unchecked: check one of them, or "
                    f"change the goal ({', '.join(draft.templates)})"
                )
            seeded = f"Claude narrowed the space toward the goal: {draft.reason}"
        if req.qb8:
            space += atoms(["qb8"])
            seeded += "; with QB8's features"
        if not space:
            raise AgentError("No atom in this space: pick a template (or QB8's features)")
        return space, f"{seeded} ({fmt(len(space), 'count')} atoms)"

    def _count(
        self, where: str, cands: list[Candidate], space: list[Atom], found: ag.Discovery
    ) -> Trials:
        """Every candidate among the trials of the set, side and horizon (its per-date
        Sharpe, 0 for none); all of them so far."""
        values = {
            c.key(space): float(x) if math.isfinite(x) else 0.0
            for c, x in zip(cands, found.sharpe, strict=True)
        }
        record(self._trials, TRIALS, where, values)
        return counted(self._trials, TRIALS, where)

    def _ledger(self, where: str) -> tuple[str, dict[str, float], int, tuple[int, int] | None]:
        """The holdout's ledger, one per set, side and horizon: every judged candidate's p, how
        many runs looked, and the holdout's first day and share (None before the first run)."""
        key = hashlib.sha1(where.encode()).hexdigest()[:24]  # noqa: S324 - a key
        found = self._store.get(LEDGER + key)
        doc = cast("dict[str, Any]", {} if found is None else found[1])
        held = None if doc.get("cut") is None else (int(doc["cut"]), int(doc["pct"]))
        return LEDGER + key, dict(doc.get("p") or {}), int(doc.get("runs") or 0), held

    def _proposed(self, study_set: StudySet, side: str, horizon: int) -> set[str]:
        """The rules already proposed on the set, side and horizon (in any state)."""
        where = where_of(study_set)
        out: set[str] = set()
        for name, _, _, doc in self._store.list():
            if name.startswith(PROPOSAL):
                p = Proposal.model_validate(doc["proposal"])
                if (where_of(p.set), p.side, p.horizon) == (where, side, horizon):
                    out.add(p.expression)
        return out

    def _proposal(
        self,
        run: AgentRun,
        k: int,
        c: Candidate,
        space: list[Atom],
        ev: ProposalEvidence,
        family: Family,
        cut: int,
    ) -> Proposal:
        return Proposal(
            id=f"{run.id}-{k}",
            run=run.id,
            created=_now(),
            title=c.words(space),
            expression=c.key(space),
            filters=c.filters(space),
            set=run.request.set,
            side=run.request.side,
            horizon=run.horizon,
            holdout_from=cut,
            evidence=ev,
            family=family,
            luck=luck(ev, family),
        )

    # ------------------------------------------------------------ the store

    def _put(self, name: str, doc: dict[str, Any]) -> None:
        found = self._store.get(name)
        self._store.put(
            name, 0 if found is None else found[0], {"schema_version": SCHEMA_VERSION, **doc}
        )

    def _save_run(self, run: AgentRun) -> None:
        self._put(RUN + run.id, {"run": _dump(run)})

    def _prune(self) -> None:
        """The oldest runs and proposals past the most kept (they stay counted); an approved
        proposal stays while its watcher may need its flag."""
        names = [
            n
            for n, _, _, doc in self._store.list()
            if not (n.startswith(PROPOSAL) and Proposal.model_validate(doc["proposal"]).watcher)
        ]
        for prefix, most in ((RUN, MAX_RUNS), (PROPOSAL, MAX_PROPOSALS)):
            mine = sorted(n for n in names if n.startswith(prefix))
            for name in mine[: max(len(mine) - most, 0)]:
                with self._deciding:  # a proposal approved meanwhile keeps its watcher
                    found = self._store.get(name)
                    if found is not None and not (
                        name.startswith(PROPOSAL)
                        and Proposal.model_validate(found[1]["proposal"]).watcher
                    ):
                        self._store.delete(name, found[0])

    # ------------------------------------------------------------ nightly

    def due(self) -> str | None:
        """The newest closed session's day when Settings > Quant's nightly run is on and has
        not run for it, else None."""
        if not self._settings().quant.agent_nightly or self.running() or self._market is None:
            return None
        frame = self._market()
        if frame is None or len(frame) == 0:
            return None
        days = closed_days(np.unique(frame.time // SECONDS_PER_DAY))
        if len(days) == 0:
            return None
        newest = date.fromordinal(int(days[-1]) + EPOCH).isoformat()
        found = self._store.get(NIGHTLY)
        return None if found is not None and found[1].get("day") == newest else newest

    def nightly(self) -> JobOut | None:
        day = self.due()
        if day is None:
            return None
        q = self._settings().quant
        self._put(NIGHTLY, {"day": day})  # one attempt a session, even a failed one
        req = AgentRequest(set=StudySet(kind=q.agent_nightly_set), horizon=q.agent_horizon)
        return self.start(req, nightly=True)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(5)

    def _loop(self) -> None:
        self._stop.wait(120)  # not at the start, and after QB5's and QB8's
        while not self._stop.is_set():
            try:
                self.nightly()
            except Exception:
                logger.exception("Starting the research agent's nightly run failed")
            self._stop.wait(background_seconds(self._settings))


def _config(s: AppSettings, req: AgentRequest, horizon: int, cut: int) -> ag.Config:
    q = s.quant
    return ag.Config(
        horizon=horizon,
        cut=cut,
        side=req.side,
        finalists=q.agent_finalists,
        minimum=q.event_minimum,
        proposals=q.agent_proposals,
        draws=s.calculations.draws,
        seed=s.calculations.seed,
        block=q.family_block_days,
        fdr_q=q.fdr_q,
        fdr_method=q.fdr_method,
        alpha=q.family_alpha,
    )


def _dump(model: Proposal | AgentRun) -> dict[str, Any]:
    return model.model_dump(mode="json")


def luck(ev: ProposalEvidence, family: Family) -> list[str]:
    """Why this may be luck, in words (every number through ``fmt``)."""
    hold = ev.holdout
    up = sum((y.mean_net or 0.0) > 0 for y in ev.years)
    out = [
        f"Chosen from {fmt(family.candidates, 'count')} candidates in this run, and "
        f"{fmt(family.tried, 'count')} ever tried on this set, side and horizon: the best of "
        "many tries looks good by chance alone.",
        f"{plural(family.holdout_runs, 'run')} "
        f"{'has' if family.holdout_runs == 1 else 'have'} looked at this holdout; its q counts all "
        f"{fmt(family.holdout_family, 'count')} candidates it has judged.",
        f"The holdout has {fmt(hold.n, 'count')} occurrences on {fmt(hold.dates, 'count')} dates, "
        f"positive in {fmt(up, 'count')} of {fmt(len(ev.years), 'count')} years.",
    ]
    if ev.dsr is not None:
        out.append(
            f"Deflated Sharpe {fmt(ev.dsr, 'stat')}: the probability its Sharpe is above zero "
            "after that many tries (below 0.95 is weak evidence)."
        )
    if ev.spa_p is not None and ev.spa_p > 0.05:  # noqa: PLR2004 - the usual level
        out.append(
            f"Hansen's SPA p {fmt(ev.spa_p, 'stat')}: the run's best finalist may be no better "
            "than no rule."
        )
    out.append(
        "Markets change: a pattern of the past may stop, and the costs here are assumptions."
    )
    return out


def _pct(x: float | None) -> float | None:
    return None if x is None else 100 * x


def telegram_text(run: AgentRun, proposals: Sequence[Proposal]) -> str:
    """The nightly run's new proposals, as one Telegram message."""
    head = (
        f"ChartLab research agent: {plural(len(proposals), 'new proposal')} "
        f"({run.request.side}, {fmt(run.horizon, 'count')} bars)"
    )
    lines = [
        f"- {p.title}: holdout mean net "
        f"{fmt(_pct(p.evidence.holdout.mean_net), 'percent', signed=True)} over "
        f"{fmt(p.evidence.holdout.n, 'count')}, q {fmt(p.evidence.q, 'stat')}"
        for p in proposals
    ]
    return "\n".join([head, *lines, "", "Review them in Agents > Research agent. Paper only."])


def market_bars(service: BarService, universe: Universe) -> Callable[[], BarFrame | None]:
    """The market's cached daily bars (the nightly run's clock): no download."""

    def read() -> BarFrame | None:
        info = universe.resolve(MARKET)
        got = None if info is None else service.cached(info, Interval.D1)
        return None if got is None else got.frame

    return read


# --- the endpoints ------------------------------------------------------------------------------


def get_research_agent(request: Request) -> ResearchAgent:
    return cast("ResearchAgent", request.app.state.research_agent)


Agent = Annotated[ResearchAgent, Depends(get_research_agent)]
Boards = Annotated[DocumentStore, Depends(get_leaderboard)]


@router.post("/research/agent", response_model=JobOut, status_code=202)
def start_agent(body: AgentRequest, agent: Agent) -> JobOut:
    """Start a run (a job: ``/planner/jobs/{id}`` has its progress and Stop)."""
    return agent.start(body)


@router.get("/research/agent/jobs/{job_id}", response_model=AgentRun)
def agent_result(job_id: str, request: Request) -> AgentRun:
    """The run once its job has ended."""
    jobs = cast("Jobs", request.app.state.planner_jobs)
    return jobs.result(job_id, AgentRun)


@router.get("/research/agent/log", response_model=AgentLog)
def agent_log(agent: Agent, request: Request) -> AgentLog:
    """The runs and the proposals, newest first; an approved one whose live record fell out of
    the holdout's interval is flagged."""
    return agent.log(cast("FollowUpService", request.app.state.follow_ups))


@router.put(
    "/research/agent/proposals/{proposal_id}",
    response_model=Proposal,
    responses={404: {"description": "No such proposal (problem+json)"}},
)
def decide_proposal(
    proposal_id: str, body: ProposalDecision, agent: Agent, boards: Boards, request: Request
) -> Proposal:
    """Approve (a watcher with a follow-up plan), Dismiss (kept in the log, and counted, with the
    user's reason in the failure log), or an approved one back to proposed, its watcher deleted
    (the chat's Undo, XY11)."""
    p = agent.decide(proposal_id, body, cast("AlertService", request.app.state.alerts))
    if p.state == "dismissed" and p.reason is not None:
        failures.dismiss(boards, [], "research", p.id, p.title, p.reason, p.side)
    return p


@router.post(
    "/research/agent/proposals/{proposal_id}/test",
    response_model=Proposal,
    responses={**BUSY, 404: {"description": "No such proposal (problem+json)"}},
)
def test_proposal(
    proposal_id: str,
    agent: Agent,
    boards: Boards,
    jobs: Annotated[BoardJobs, Depends(get_leaderboard_jobs)],
) -> Proposal:
    """Test as a strategy (BT4): the proposal's rule among the Position board's, for its next run
    to walk."""
    with jobs.idle():
        return agent.test(proposal_id, boards)
