"""``/api/ideas`` - the Research area's ideas (P4 C3, ADR 0043).

Claude proposes 3 to 5 ideas toward a goal (``app.assistant.ideas``) from in-sample results only.
Each idea is backtested on the in-sample bars (the first 70% of the run, ``app.backtest.holdout``)
and on the out-of-sample bars (the last 30%, never sent to Claude), against buy-and-hold on each,
and saved at once, a failed idea too. The count of the ideas tried, by goal and symbol, includes
the failed, the deleted and the replaced ones: deleting an idea hides it. The Evaluate section
saves the point a sweep or a walk-forward chose as an idea too (B4, ADR 0047), with the trials of
its rules.
"""

from __future__ import annotations

import json
import re
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, Literal, NamedTuple, Self, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field, ValidationError, model_validator

from app.api import trials as tr
from app.api.backtest import BacktestSettings, engine_settings, require_forecast
from app.api.deps import (
    get_bar_service,
    get_claude,
    get_ideas,
    get_meter,
    get_python_strategies,
    get_secrets,
    get_spread_profiles,
    get_trials,
)
from app.api.strategies import HISTORY_LIMIT, HistoryLimit, signals_of, source_of
from app.assistant.claude import ERRORS, ClaudeChoice, Turn, Usage, checked
from app.assistant.ideas import DraftIdea, DraftIdeas, ideas_schema, system
from app.assistant.meter import Ledger
from app.backtest import holdout
from app.backtest.metrics import Metrics
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import Traded, hold, plain_metrics, start_of, trade
from app.backtest.signals import bar_days
from app.backtest.strategy import RulesStrategy, Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.errors import ChartLabError
from app.models.bars import IntArray, Interval
from app.models.calc import HOLDOUT_PCT, HoldoutPct
from app.models.layouts import DocumentName, saveable_name
from app.models.symbols import SymbolInfo
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

if TYPE_CHECKING:
    import anthropic
    from anthropic.types.beta import BetaTextBlockParam

router = APIRouter(tags=["ideas"])


class IdeaNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "idea_not_found"


class IdeasRequest(ClaudeChoice):
    goal: Annotated[str, Field(min_length=1, max_length=2_000)]
    count: int = Field(default=3, ge=3, le=5, description="How many ideas")
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    profile: ProfileId
    interval: Interval | None = Field(
        default=None, description="A decision interval of the profile; null = its default"
    )
    start: date | None = Field(default=None, description="First bar traded (inclusive)")
    until: date | None = Field(default=None, description="Last bar (inclusive)")
    settings: BacktestSettings = Field(default_factory=BacktestSettings)
    base: Strategy | None = Field(default=None, description="The strategy in the tab, if any")
    history_limit: HistoryLimit = None
    holdout_pct: HoldoutPct = Field(
        default=HOLDOUT_PCT, description="The share of the bars held out, % (DEF6)"
    )

    @model_validator(mode="after")
    def _same_profile(self) -> Self:
        if self.base is not None and self.base.profile != self.profile:
            raise ValueError("base: the strategy in the tab is of another profile")
        return self


class Split(BaseModel):
    first: date = Field(description="The first bar traded")
    in_sample_until: date = Field(description="The in-sample run's last day (inclusive)")
    split: date = Field(description="The first out-of-sample bar's day")
    last: date
    in_sample_bars: int
    out_of_sample_bars: int
    holdout_pct: int = Field(default=HOLDOUT_PCT, description="The share held out, % (DEF6)")


class Outcome(BaseModel):
    strategy: Metrics
    buy_and_hold: Metrics


class Idea(BaseModel):
    goal: str
    symbol: str
    interval: Interval
    settings: BacktestSettings
    split: Split | None = Field(description="Null: a sweep's (every point ran on the same bars)")
    name: str
    summary: str
    why: str
    risks: list[str]
    strategy: Strategy | None = Field(description="Null: the idea could not be tested")
    error: str | None = Field(description="Why the idea could not be tested")
    in_sample: Outcome | None = Field(description="A sweep's: the whole run")
    out_of_sample: Outcome | None = Field(description="A walk-forward's: its windows stitched")
    warnings: list[str]
    model: str = Field(description="The model that proposed it ('' for B4's)")
    source: Literal["claude", "sweep", "walk_forward", "review"] = "claude"
    first: date | None = Field(default=None, description="A sweep's first bar traded")
    last: date | None = Field(default=None, description="A sweep's last bar")
    trials: int | None = Field(
        default=None, description="Configurations of its rules tried on its symbol (B4's)"
    )
    deflated_sharpe: float | None = Field(default=None, description="Among those trials")


class IdeaOut(BaseModel):
    id: str
    revision: int
    tried: int = Field(
        description="Ideas tried for this goal on this symbol, failed and deleted ones included"
    )
    idea: Idea


class IdeasResponse(BaseModel):
    ideas: list[IdeaOut]
    usage: Usage


class _Tested(NamedTuple):
    draft: DraftIdea
    strategy: RulesStrategy | None  # None: it could not be tested (``error`` says why)
    inner: Traded | None
    error: str | None = None


#: The error of an idea of Claude's first answer that its corrected answer dropped (saved hidden,
#: and counted).
REPLACED = "Replaced when Claude corrected its answer"
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def why(e: Exception) -> str:
    """Why a run failed, as the user reads it (B4's grid points too)."""
    return e.detail if isinstance(e, ChartLabError) else str(e)[:1_000]


def _scrub(text: str, info: SymbolInfo) -> str:
    """An error as Claude may read it: without the symbol or a date."""
    for name in {info.symbol, info.display}:
        text = re.sub(re.escape(name), "<symbol>", text, flags=re.IGNORECASE)
    return _DATE.sub("<date>", text)


def day_of(number: int) -> date:
    """A day number's date (as ``bar_days`` gives them)."""
    return date(1970, 1, 1) + timedelta(days=number)


def _split(days: IntArray, start: int, holdout_pct: int) -> tuple[int, Split]:
    """The first out-of-sample bar, and the split's days (``days``: each bar's day number)."""
    cut = holdout.split(days, start, holdout_pct)
    return cut, Split(
        first=day_of(int(days[start])),
        in_sample_until=day_of(int(days[cut]) - 1),
        split=day_of(int(days[cut])),
        last=day_of(int(days[-1])),
        in_sample_bars=cut - start,
        out_of_sample_bars=len(days) - cut,
        holdout_pct=holdout_pct,
    )


def _idea(
    body: IdeasRequest,
    where: tuple[str, Interval, Split, str],
    t: _Tested,
    outer: Traded | None,
    held: tuple[Metrics, Metrics],
) -> Idea:
    """An idea as saved (``where``: its symbol, interval, split and the model that proposed it);
    tested when both runs exist, else with ``t.error``."""
    symbol, interval, split, model = where
    held_in, held_out = held
    inner = t.inner
    results: tuple[Outcome | None, Outcome | None, list[str]] = (None, None, [])
    if inner is not None and outer is not None:
        results = (
            Outcome(strategy=inner.metrics, buy_and_hold=held_in),
            Outcome(strategy=outer.metrics, buy_and_hold=held_out),
            holdout.warnings(inner.metrics, outer.metrics, held_out),
        )
    return Idea(
        goal=body.goal,
        symbol=symbol,
        interval=interval,
        settings=body.settings,
        split=split,
        name=saveable_name(t.draft.name, "Idea"),
        summary=t.draft.summary,
        why=t.draft.why,
        risks=t.draft.risks,
        strategy=t.strategy if results[0] is not None else None,
        error=t.error,
        in_sample=results[0],
        out_of_sample=results[1],
        warnings=results[2],
        model=model,
    )


def _save(store: DocumentStore, name: str, idea: Idea, *, hidden: bool = False) -> int:
    document: Document = {"schema_version": SCHEMA_VERSION, "idea": idea.model_dump(mode="json")}
    if hidden:
        document["hidden"] = True
    return store.put(name, 0, document)[0]


def _group(goal: str, symbol: str) -> tuple[str, str]:
    """Ideas count together when their goals differ only in case and spacing."""
    return " ".join(goal.split()).casefold(), symbol


def _tried(rows: Sequence[tuple[str, int, str, Document]]) -> Counter[tuple[str, str]]:
    """The ideas saved, hidden ones included (deleted, or replaced in a repair round)."""
    counts: Counter[tuple[str, str]] = Counter()
    for *_, document in rows:
        idea = cast("dict[str, Any]", document.get("idea") or {})
        counts[_group(str(idea.get("goal", "")), str(idea.get("symbol", "")))] += 1
    return counts


def save(store: DocumentStore, idea: Idea) -> IdeaOut:
    """One idea saved now (a sweep's or a walk-forward's), with the count tried for its goal."""
    name = f"{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}-0-{uuid.uuid4().hex[:6]}"
    revision = _save(store, name, idea)
    tried = _tried(store.list())[_group(idea.goal, idea.symbol)]
    return IdeaOut(id=name, revision=revision, tried=tried, idea=idea)


def _order(name: str) -> tuple[int, int]:
    """Newest request first, then Claude's order (an idea is named ``stamp-index-random``)."""
    stamp, index, _ = name.split("-")
    return -int(stamp), int(index)


@router.post("/ideas/propose", response_model=IdeasResponse, responses=ERRORS)
def propose_ideas(  # noqa: PLR0915 - one request's steps in order: load, split, ask, test, save
    body: IdeasRequest,
    client: Annotated[object, Depends(get_claude)],
    meter: Annotated[Ledger, Depends(get_meter)],
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    store: Annotated[DocumentStore, Depends(get_ideas)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    secrets: Annotated[tuple[str, ...], Depends(get_secrets)],
) -> IdeasResponse:
    """Claude's ideas toward ``body.goal``, each tested in and out of sample, and saved; each
    in-sample run is counted among the trials of its rules on the symbol (B4)."""
    profile = PROFILES[body.profile]
    limit = body.history_limit or HISTORY_LIMIT  # both loads: the same bars in and out
    full, full_source = source_of(body.symbol, profile, body.interval, body.until, service, limit)
    frame, interval, info = full.frame, full_source.interval, full.symbol
    start = start_of(frame, interval, body.start)
    cut, split = _split(bar_days(frame, interval), start, body.holdout_pct)
    # Loaded up to the day before the split: no out-of-sample bar reaches the in-sample runs.
    inside, in_source = source_of(
        info.symbol, profile, interval, split.in_sample_until, service, limit
    )
    # Each load keeps its newest bars (HISTORY_LIMIT): the first bar traded is found by its time.
    in_start = int(np.searchsorted(inside.frame.time, int(frame.time[start])))
    assert len(inside.frame) - in_start == split.in_sample_bars  # noqa: S101 - the same bars twice
    settings = engine_settings(body.settings, profile, profiles, service)
    _, held_in = hold(inside.frame, in_start, settings, info)
    _, held_out = hold(frame, cut, settings, info)

    def run_in(strategy: Strategy) -> Traded:
        # An idea sized by a forecast the symbol does not have fails with the reason, as any
        # idea that cannot run (it is saved with its error).
        require_forecast(settings, strategy, info, inside.frame, interval)
        signals = signals_of(strategy, in_source, files)
        t = trade(inside.frame, interval, profile, info, signals, strategy, settings, in_start)
        plain = plain_metrics(t, settings.capital)
        tr.record_run(trials, strategy, info.symbol, interval, plain, tr.params_of(strategy, files))
        return t

    def test(draft: DraftIdea) -> _Tested:
        try:
            strategy = draft.rules.strategy()
            if strategy.profile != body.profile:
                raise ValueError(f"rules.profile is {strategy.profile}: give {body.profile}")
            return _Tested(draft, strategy, run_in(strategy))
        except Exception as e:  # whatever fails, the idea is saved with its error
            return _Tested(draft, None, None, error=why(e))

    replaced: list[DraftIdea] = []  # the first answer's ideas, when the repair round replaces them

    def accept(text: str, last: bool) -> list[_Tested]:
        drafts = DraftIdeas.model_validate_json(text).ideas
        if not last:
            replaced[:] = drafts
        if len(drafts) != body.count and not (last and drafts):
            raise ValueError(f"ideas: give exactly {body.count} (there were {len(drafts)})")
        tested = [test(d) for d in drafts]
        problems = [
            f"ideas[{i}] ({t.draft.name}): {_scrub(t.error, info)}"
            for i, t in enumerate(tested)
            if t.error
        ]
        if problems and not last:  # after the repair round, an idea that fails is saved as failed
            raise ValueError("\n".join(problems))
        replaced[:] = [d for d in replaced if all(d.rules != t.draft.rules for t in tested)]
        return tested

    base = body.base
    facts = {
        "goal": body.goal,
        "ideas": body.count,
        "profile": body.profile,
        "interval": interval,
        "in_sample_bars": split.in_sample_bars,
        "buy_and_hold_in_sample": asdict(held_in),
        # Without its description or file name: either may name the market.
        "strategy": None
        if base is None
        else base.model_dump(mode="json", exclude={"description", "module"}),
        "strategy_in_sample": None if base is None else asdict(run_in(base).metrics),
    }
    blocks: list[BetaTextBlockParam] = [
        {"type": "text", "text": system(split.holdout_pct), "cache_control": {"type": "ephemeral"}}
    ]
    turns = [Turn(role="user", text=json.dumps(facts))]
    claude = cast("anthropic.Anthropic", client)
    plan = meter.plan("ideas", body)
    tested, _, usage = checked(claude, plan, blocks, turns, ideas_schema(), accept, secrets)
    where = (info.symbol, interval, split, usage.model)
    held = (held_in, held_out)

    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    saved: list[tuple[str, int, Idea]] = []
    for i, t in enumerate(tested):
        outer = None
        if t.strategy is not None:
            try:
                signals = signals_of(t.strategy, full_source, files)
                outer = trade(frame, interval, profile, info, signals, t.strategy, settings, cut)
            except Exception as e:  # whatever fails, the idea is saved with its error
                t = t._replace(error=why(e))  # noqa: PLW2901 - the idea, now with its error
        idea = _idea(body, where, t, outer, held)
        name = f"{stamp}-{i}-{uuid.uuid4().hex[:6]}"
        saved.append((name, _save(store, name, idea), idea))
    for i, draft in enumerate(replaced, len(tested)):
        idea = _idea(body, where, _Tested(draft, None, None, REPLACED), None, held)
        _save(store, f"{stamp}-{i}-{uuid.uuid4().hex[:6]}", idea, hidden=True)
    tried = _tried(store.list())
    return IdeasResponse(
        ideas=[
            IdeaOut(id=n, revision=r, tried=tried[_group(d.goal, d.symbol)], idea=d)
            for n, r, d in saved
        ],
        usage=usage,
    )


@router.get("/ideas", response_model=list[IdeaOut])
def list_ideas(store: Annotated[DocumentStore, Depends(get_ideas)]) -> list[IdeaOut]:
    """The ideas not hidden, newest request first in Claude's order, each with the count tried for
    its goal and symbol."""
    rows = store.list()
    tried = _tried(rows)
    out: list[IdeaOut] = []
    for name, revision, _, document in sorted(rows, key=lambda row: _order(row[0])):
        if document.get("hidden"):
            continue
        try:
            idea = Idea.model_validate(document["idea"])
        except (KeyError, ValidationError):
            continue  # a document this version cannot read hides no other
        group = tried[_group(idea.goal, idea.symbol)]
        out.append(IdeaOut(id=name, revision=revision, tried=group, idea=idea))
    return out


@router.delete(
    "/ideas/{idea_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={
        404: {"description": "No idea with this id (problem+json)"},
        409: {"description": "Changed meanwhile elsewhere: reload (problem+json)"},
    },
)
def delete_idea(
    idea_id: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_ideas)],
) -> None:
    """Hide an idea: it stays stored, and counted among the ideas tried."""
    found = store.get(idea_id)
    if found is None or found[1].get("hidden"):
        raise IdeaNotFoundError(f"No idea {idea_id!r}")
    store.put(idea_id, revision, {**found[1], "hidden": True})
