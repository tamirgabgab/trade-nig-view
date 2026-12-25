"""``/api/reviews`` - Claude reviews a profile's paper records (AG7, ADR 0098).

On demand: the facts (``app.assistant.review``'s docstring says what is sent) since the previous
review of the profile, then Claude's summary, observations and one to three hypotheses. Each
hypothesis is saved as an Idea (C3, ``source="review"``) and added to the profile's leaderboard as
a family, walked now or once the run going on ends; its configurations count as the profile's
trials (B7b). Nothing here changes an account, an agent, a board or a saved model.
"""

from __future__ import annotations

import json
import string
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Any, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, ValidationError

from app.agent.accounts import status_of
from app.agent.definition import AgentDefinition
from app.agent.evaluate import forward_from
from app.agent.reconcile import Report
from app.agent.service import AgentService
from app.api.agents import Desk, clock, get_desk, started_of
from app.api.deps import (
    get_agent_service,
    get_claude,
    get_ideas,
    get_leaderboard,
    get_leaderboard_jobs,
    get_macro_service,
    get_meter,
    get_practice,
    get_reviews,
    get_secrets,
)
from app.api.evaluation import board_calibration, evaluation_of
from app.api.ideas import Idea, save
from app.api.leaderboard import (
    DEFAULTS,
    Jobs,
    LeaderboardConfig,
    RowOut,
    add_families,
    families,
    family_of,
    read_run,
    rows_of,
)
from app.api.recommendations import models_of
from app.assistant.claude import ERRORS, ClaudeChoice, Turn, Usage, checked
from app.assistant.meter import Ledger
from app.assistant.review import DraftReview, render, review_schema, system
from app.assistant.why import Fact, check_placeholders
from app.backtest.families import Family
from app.backtest.portfolio import drawdown
from app.backtest.profiles import PROFILES, ProfileId
from app.errors import ChartLabError
from app.macro.service import MacroService
from app.storage.documents import SCHEMA_VERSION, DocumentStore

if TYPE_CHECKING:
    import anthropic
    from anthropic.types.beta import BetaTextBlockParam

router = APIRouter(tags=["reviews"])

HypothesisStatus = Literal["walked", "walking", "waiting", "stopped", "needs_run"]


class HypothesisOut(BaseModel):
    name: str
    why: str = Field(description="Claude's words, each fact filled in")
    family: str = Field(description="Its family on the profile's leaderboard")
    idea: str = Field(description="Its Idea (C3)")
    status: HypothesisStatus = Field(
        description="walked: on the last run's board; walking or waiting: its run now or next; "
        "stopped: Run on the leaderboard walks it; needs_run: the profile's leaderboard never ran"
    )
    median_dsr: float | None = Field(default=None, description="Out of sample, its best side")
    beat: int | None = None
    scored: int | None = None


class ReviewOut(BaseModel):
    id: str
    profile: ProfileId
    made_at: str = Field(description="UTC, ISO 8601")
    since: str | None = Field(description="The previous review's made_at; null: the first")
    summary: str = Field(description="Claude's words, each fact filled in")
    observations: list[str]
    hypotheses: list[HypothesisOut]
    symbols: dict[str, str] = Field(description="Each letter Claude read, and its symbol")
    records: dict[str, str] = Field(description="Each letter Claude read, and its record's name")
    usage: Usage


def letter(i: int) -> str:
    """a, b, ... z, aa, ab, ...: a name without a digit (a digit is never Claude's to write)."""
    out = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        out = string.ascii_lowercase[r] + out
    return out


def _belongs(definition: AgentDefinition, profile: ProfileId, models: set[str]) -> bool:
    if definition.trend is not None:  # none of the profile's rules
        return False
    return definition.profile == profile or any(s.strategy in models for s in definition.strategies)


def _kind(definition: AgentDefinition) -> str:
    if definition.account is None:
        return "agent"
    return "portfolio" if definition.account.portfolio else "account"


def _record_facts(
    desk: Desk,
    agent_id: str,
    key: str,
    cut: int | None,
    macro: MacroService,
    practice: DocumentStore,
    now: datetime,
    sym: dict[str, str],
) -> dict[str, Fact | None]:
    """A record's facts (``rec_<letter>_``): since ``cut`` and in all, its forward part only (a
    forward agent started on its strategies' data: from the first session after it,
    ``forward_from``)."""
    ran, ev = evaluation_of(desk, agent_id, macro, practice, now)
    times, equity, held = ran.account.times.astype(np.int64), ran.account.equity, ran.held
    after = forward_from(ran)
    k = int(np.searchsorted(times, after, side="right"))  # the points in-sample
    out: dict[str, Fact | None] = {
        "sessions": ev.sessions,
        "band": ev.band.state,
        "own_min_track_sessions": ev.track.own,
    }
    if k < len(times):
        base, held_base = (
            (ran.capital,) * 2 if k == 0 else (float(equity[k - 1]), float(held[k - 1]))
        )
        out |= {
            "return_pct": 100 * (float(equity[-1]) / base - 1),
            "hold_return_pct": 100 * (float(held[-1]) / held_base - 1),
            "max_drawdown_pct": 100 * float(drawdown(equity[k:], base).min()),
        }
    if cut is not None and k < len(times):
        at = int(np.searchsorted(times, max(cut, after), side="right")) - 1
        base = ran.capital if at < 0 else float(equity[at])
        closed = [
            t
            for t in ran.account.trades
            if int(times[t.exit_index]) > cut and int(times[t.entry_index]) > after
        ]
        out |= {
            "period_return_pct": 100 * (float(equity[-1]) / base - 1),
            "period_trades": len(closed),
            "period_wins": sum(t.ret > 0 for t in closed),
        }
    if ev.forward.enough.ok:
        out |= {"forward_dsr": ev.forward.psr, "excess_dsr": ev.excess.psr}
    if ev.rolling:
        out["rolling_sharpe"] = ev.rolling[-1]
    if ev.trades.enough.ok and ev.trades.hit_rate is not None:
        out |= {
            "hit_rate_pct": 100 * ev.trades.hit_rate,
            "average_win_pct": ev.trades.average_win,
            "average_loss_pct": ev.trades.average_loss,
        }
    if ev.calibration.enough.ok:
        out |= {"brier": ev.calibration.brier, "brier_base": ev.calibration.brier_base}
    for s in ev.by_symbol:
        k = f"sym_{sym.setdefault(s.symbol, letter(len(sym)))}"
        out[f"{k}_trades"] = cast("int", out.get(f"{k}_trades") or 0) + s.trades
        out[f"{k}_hits"] = cast("int", out.get(f"{k}_hits") or 0) + s.hits
        net = cast("float", out.get(f"{k}_net_pct") or 0.0)
        out[f"{k}_net_pct"] = 100 * ((1 + net / 100) * (1 + s.net / 100) - 1)
    held = desk.journal.report(agent_id)
    try:
        report = None if held is None else Report.model_validate_json(held)
    except ValidationError:  # a report of an older shape: the review goes on without it
        report = None
    if report is not None:
        out |= {"same": report.same, "unexplained": report.unexplained}
        for d in report.differences:
            out[f"diff_{d.reason}"] = cast("int", out.get(f"diff_{d.reason}") or 0) + 1
        for row in report.costs.rows:
            out[f"slippage_{row.kind}_fills"] = row.fills
            out[f"slippage_{row.kind}_assumed_bps"] = row.assumed
            out[f"slippage_{row.kind}_measured_bps"] = row.measured
    return {f"rec_{key}_{k}": v for k, v in out.items()}


def review_facts(
    profile: ProfileId,
    cut: int | None,
    desk: Desk,
    service: AgentService,
    macro: MacroService,
    practice: DocumentStore,
    now: datetime,
) -> tuple[dict[str, Fact], dict[str, str], dict[str, str]]:
    """(the facts, each symbol's letter, each record's letter): ``app.assistant.review``."""
    models = set(models_of(desk.strategies, profile))
    out: dict[str, Fact | None] = {}
    sym: dict[str, str] = {}
    rec: dict[str, str] = {}
    for agent_id, _, _, document in sorted(desk.store.list(), key=lambda r: r[0]):
        definition = AgentDefinition.model_validate(document["definition"])
        if definition.mode != "forward" or started_of(document) is None:
            continue
        if not _belongs(definition, profile, models):
            continue
        key = letter(len(rec))
        try:
            facts = _record_facts(desk, agent_id, key, cut, macro, practice, now, sym)
        except ChartLabError:  # not run yet, or changed since it started
            continue
        rec[key] = str(document["name"])
        out |= facts
        out[f"rec_{key}_kind"] = _kind(definition)
        out[f"rec_{key}_status"] = status_of(desk.journal.rows(agent_id))
    stored = service.board(profile)
    if stored is not None:
        out["board_edge"] = stored.board.edge
        for t in stored.board.tickets:
            k = f"sym_{sym.setdefault(t.symbol, letter(len(sym)))}"
            out |= {
                f"{k}_action": t.action,
                f"{k}_regime": t.regime,
                f"{k}_volatility_percentile": t.volatility_percentile,
                f"{k}_expected_value_pct": t.expected_value,
            }
            if t.forecast is not None:
                out[f"{k}_p_up_pct"] = t.forecast.p_up
    try:
        calibration = board_calibration(profile, desk)
    except ChartLabError:
        calibration = None
    if calibration is not None and calibration.forward.enough.ok:
        out |= {
            "board_forecasts": calibration.forward.n,
            "board_brier": calibration.forward.brier,
            "board_brier_base": calibration.forward.brier_base,
        }
    if cut is not None:
        out["period_days"] = (int(now.timestamp()) - cut) // 86_400
    facts = {k: v for k, v in out.items() if v is not None}
    return facts, {v: k for k, v in sym.items()}, rec


def _reviews(store: DocumentStore, profile: ProfileId) -> list[tuple[str, dict[str, Any]]]:
    """The profile's reviews, the newest first."""
    found = [
        (name, cast("dict[str, Any]", document["review"]))
        for name, _, _, document in store.list()
        if name.startswith(f"{profile.value}-")
    ]
    # Two reviews in one second: the later one's `since` is the earlier one's made_at.
    return sorted(
        found, key=lambda r: (str(r[1]["made_at"]), str(r[1]["since"] or "")), reverse=True
    )


def _status(
    family: str, document: dict[str, Any] | None, profile: ProfileId, jobs: Jobs
) -> tuple[HypothesisStatus, RowOut | None]:
    rows = [] if document is None else [r for r in rows_of(document).values() if r.family == family]
    if rows:
        return "walked", max(rows, key=lambda r: -1.0 if r.median_dsr is None else r.median_dsr)
    if jobs.queued(profile):  # queued while its own run went on: that run does not walk it
        return "waiting", None
    if jobs.running() == profile:
        return "walking", None
    return ("needs_run" if document is None else "stopped"), None


def _out(name: str, review: dict[str, Any], leaderboard: DocumentStore, jobs: Jobs) -> ReviewOut:
    profile = ProfileId(review["profile"])
    facts = cast("dict[str, Fact]", review["facts"])
    run = read_run(leaderboard, profile)[1]
    hypotheses: list[HypothesisOut] = []
    for h in cast("list[dict[str, Any]]", review["hypotheses"]):
        status, row = _status(str(h["family"]), run, profile, jobs)
        hypotheses.append(
            HypothesisOut(
                name=h["name"],
                why=render(h["why"], facts),
                family=h["family"],
                idea=h["idea"],
                status=status,
                median_dsr=None if row is None else row.median_dsr,
                beat=None if row is None else row.beat,
                scored=None if row is None else row.scored,
            )
        )
    return ReviewOut(
        id=name,
        profile=profile,
        made_at=review["made_at"],
        since=review["since"],
        summary=render(review["summary"], facts),
        observations=[render(o, facts) for o in review["observations"]],
        hypotheses=hypotheses,
        symbols=review["symbols"],
        records=review["records"],
        usage=Usage.model_validate(review["usage"]),
    )


@router.get("/reviews", response_model=list[ReviewOut])
def list_reviews(
    profile: Annotated[ProfileId, Query()],
    store: Annotated[DocumentStore, Depends(get_reviews)],
    leaderboard: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
) -> list[ReviewOut]:
    """The profile's reviews, the newest first, each hypothesis with its walk's status."""
    return [_out(name, r, leaderboard, jobs) for name, r in _reviews(store, profile)]


@router.post("/reviews/{profile}", response_model=ReviewOut, responses=ERRORS)
def make_review(
    profile: ProfileId,
    body: ClaudeChoice,
    client: Annotated[object, Depends(get_claude)],
    meter: Annotated[Ledger, Depends(get_meter)],
    store: Annotated[DocumentStore, Depends(get_reviews)],
    ideas: Annotated[DocumentStore, Depends(get_ideas)],
    leaderboard: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    desk: Annotated[Desk, Depends(get_desk)],
    service: Annotated[AgentService, Depends(get_agent_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    practice: Annotated[DocumentStore, Depends(get_practice)],
    secrets: Annotated[tuple[str, ...], Depends(get_secrets)],
    now: Annotated[datetime, Depends(clock)],
) -> ReviewOut:
    """Claude's review of the profile since its previous one (module docstring)."""
    previous = _reviews(store, profile)
    since = str(previous[0][1]["made_at"]) if previous else None
    cut = None if since is None else int(datetime.fromisoformat(since).timestamp())
    facts, symbols, records = review_facts(profile, cut, desk, service, macro, practice, now)
    known = families(leaderboard, profile)
    sent = {
        "profile": profile.value,
        "interval": PROFILES[profile].decision_intervals[0],
        "facts": facts,
        "previous_hypotheses": [
            {"name": h["name"], "rules": h["strategy"]}
            for _, r in previous
            for h in cast("list[dict[str, Any]]", r["hypotheses"])
        ],
    }

    def accept(text: str, last: bool) -> tuple[DraftReview, list[Family]]:
        del last
        draft = DraftReview.model_validate_json(text)
        check_placeholders(draft.summary, facts, 1_500, "summary")
        for i, o in enumerate(draft.observations):
            check_placeholders(o, facts, 400, f"observations[{i}]")
        new: list[Family] = []
        for i, h in enumerate(draft.hypotheses):
            where = f"hypotheses[{i}]"
            check_placeholders(h.why, facts, 600, f"{where}.why")
            check_placeholders(h.name, {}, 40, f"{where}.name")  # no digit, no fact
            why = render(h.why, facts)
            new.append(family_of(where, h.name, why, h.rules, profile, [*known, *new]))
        return draft, new

    blocks: list[BetaTextBlockParam] = [
        {"type": "text", "text": system(), "cache_control": {"type": "ephemeral"}}
    ]
    turns = [Turn(role="user", text=json.dumps(sent))]
    claude = cast("anthropic.Anthropic", client)
    (draft, new), _, usage = checked(
        claude,
        meter.plan("reviews", body),
        blocks,
        turns,
        review_schema(),
        accept,
        secrets,
        holdout=True,
    )
    run = read_run(leaderboard, profile)[1]
    config = DEFAULTS[profile] if run is None else LeaderboardConfig.model_validate(run["config"])
    goal = f"Review: {PROFILES[profile].label}"
    saved: list[dict[str, Any]] = []
    for h, family in zip(draft.hypotheses, new, strict=True):
        idea = save(
            ideas,
            Idea(
                goal=goal,
                symbol=config.symbols[0],
                interval=PROFILES[profile].decision_intervals[0],
                settings=config.settings,
                split=None,
                name=family.name,
                summary=family.strategy.description,
                why=family.strategy.description,
                risks=[],
                strategy=family.strategy,
                error=None,
                in_sample=None,
                out_of_sample=None,
                warnings=[],
                model=usage.model,
                source="review",
            ),
        )
        saved.append(
            {
                "name": family.name,
                "why": h.why,
                "family": family.id,
                "idea": idea.id,
                "strategy": family.strategy.model_dump(mode="json"),
            }
        )
    add_families(leaderboard, profile, new)
    if run is not None:
        jobs.walk(profile)
    review = {
        "profile": profile.value,
        "made_at": now.isoformat(),
        "since": since,
        "summary": draft.summary,
        "observations": draft.observations,
        "hypotheses": saved,
        "symbols": symbols,
        "records": records,
        "facts": facts,
        "usage": usage.model_dump(mode="json"),
    }
    name = f"{profile.value}-{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    store.put(name, 0, {"schema_version": SCHEMA_VERSION, "review": review})
    return _out(name, review, leaderboard, jobs)
