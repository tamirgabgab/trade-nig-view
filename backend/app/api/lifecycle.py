"""``/api/lifecycle`` (BT4, ADR 0266): every bot by its stage (an idea, tested, a paper account,
retired), what it lacks to move on, and the failure log (``app.api.failures``).

No stage is stored: each is read from the boards' last runs, the saved models, the research
agent's proposals and the accounts' journals, so it cannot disagree with them. A rule that fell is
in no stage: the log has it.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from itertools import chain
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.agent.accounts import sessions_since
from app.agent.definition import TrendLine, TrendPlan
from app.agent.evaluate import MIN_RETURNS
from app.api import trend_portfolio as portfolio
from app.api.accounts import PaperAccountOut, clock, list_accounts, rule_of, rule_of_model
from app.api.agent import Agent
from app.api.agents import Desk, get_desk
from app.api.deps import get_leaderboard, get_macro_service
from app.api.failures import Fall, Seen, fold
from app.api.failures import read as read_lines
from app.api.leaderboard import (
    NO_EDGE,
    added_families,
    read_run,
    rows_of,
    saved_models,
    seen_in,
)
from app.api.passport import same_walk
from app.api.strategies import Evidence, SavedModel, model_of
from app.backtest.account import Role
from app.backtest.families import side_of
from app.backtest.passport import Passport, passed
from app.backtest.profiles import PROFILES, ProfileId
from app.display import plural
from app.macro.service import MacroService
from app.models.agent import Proposal
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["accounts"])

CHECK = "Run the robustness check"
SAVE = "Save the model: its holdout is run then"
OPEN = "Open a paper account"
#: What a rule needs in place of OPEN while its profile's one account runs another (ADR 0090).
RETIRE = "Retire its profile's paper account, then open one on it"

Board = ProfileId | Literal["portfolio"]


class Bot(BaseModel):
    stage: Literal["idea", "tested", "paper", "retired"]
    kind: Literal["proposal", "rule", "model", "account"]
    id: str = Field(
        description="The proposal's or the account's; a rule's row on its board; a model's name"
    )
    board: Board | None = Field(description="Where its rule is run")
    name: str
    side: str
    role: Role | None
    needs: list[str] = Field(description="What it lacks to move on, in words")
    since: str | None = Field(default=None, description="When it was found, opened or retired")
    why: str | None = Field(default=None, description="Why it was retired, in the user's words")
    waiting: bool = Field(
        default=False,
        description="It waits for the user (BT5): a proposal not decided, a rule that passed its "
        "robustness check and has no account, an account its stop rule or kill switch stopped",
    )
    left: int | None = Field(
        default=None,
        description="A running account's: sessions until its record can be judged",
    )


class Lifecycle(BaseModel):
    bots: list[Bot]
    failures: list[Fall] = Field(description="Every rule that fell, the newest first")


@router.get("/lifecycle", response_model=Lifecycle)
def get_lifecycle(
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    agent: Agent,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    now: Annotated[datetime, Depends(clock)],
) -> Lifecycle:
    accounts = list_accounts(desk, macro, now)
    runs = {profile: read_run(store, profile)[1] for profile in ProfileId}
    trend = portfolio.read_run(store)[1]
    seen = {p: [] if d is None else seen_in(p, d) for p, d in runs.items()}
    ways = [] if trend is None else portfolio.seen_in(trend)
    way_rows = {} if trend is None else portfolio.rows_of(trend)
    lines = fold(read_lines(store)[1], [*chain(*seen.values()), *ways])
    # The rules past their boards: a live account runs them, whatever role they were judged by, or
    # they fell and passed no run since.
    live = [a for a in accounts if a.status != "retired"]
    traded = {name for a in live for name in a.models}
    busy = {a.profile for a in live if not a.portfolio}
    running = {_row(rule_of(desk, store, a).key) for a in live if a.trend is not None}
    fell = {k for k, v in lines.items() if v.stage is not None and v.passed is None}

    def past(key: str) -> bool:
        return key in fell or _row(key) in running

    bots = [_proposal(p) for p in agent.log().proposals if p.state != "dismissed" and not p.tested]
    for profile, run in runs.items():
        rows = {} if run is None else rows_of(run)
        bots += _waiting(store, profile, {r.family for r in rows.values() if r.passes is not None})
        saved = _saved(desk, store, profile)
        running |= {_row(key) for key, name, _ in saved if name in traded}
        models: dict[str, tuple[str, SavedModel]] = {}  # the newest of each rule
        for key, name, data in saved:
            if not name.endswith(NO_EDGE):
                models.setdefault(key, (name, data))
        opens = RETIRE if profile in busy else OPEN
        for s in seen[profile]:
            row = rows[s.row]
            model = models.pop(s.key, None)
            if past(s.key):
                continue
            needs = _checks(row.passport, opens)
            saved_as = None
            if model is not None and run is not None and same_walk(model[1], row, run):
                saved_as = model[0]
            else:
                needs = [SAVE, *needs]
            needs = needs if row.note is None else [row.note]
            bot = _rule(s, profile, needs, row.passport)
            if saved_as is not None and needs == [opens]:  # nothing is left to do on the board
                bot = bot.model_copy(update={"kind": "model", "id": saved_as})
            bots.append(bot)
        for key, (name, data) in models.items():
            if not past(key):
                bots.append(_model(profile, name, data, opens))
    by_way = {s.row: s for s in ways}
    for way, row in way_rows.items():
        if not past(by_way[way].key):
            bots.append(_rule(by_way[way], portfolio.NAME, _checks(row.passport), row.passport))
    bots += [_account(desk, a, trend) for a in accounts]
    failures = [f for f in lines.values() if f.stage is not None]
    return Lifecycle(bots=bots, failures=sorted(failures, key=lambda f: f.at, reverse=True))


def _row(key: str) -> str:
    """A rule's key without the role; a model's saved without its row, its own name, as it is."""
    return key.rpartition("/")[0] or key


def _checks(passport: Passport | None, opens: str = OPEN) -> list[str]:
    """What a rule that passed lacks before an account."""
    return [opens] if passport is not None else [CHECK, opens]


def _proposal(p: Proposal) -> Bot:
    alert = p.state == "approved"
    return Bot(
        stage="idea", kind="proposal", id=p.id, board=None, name=p.title, side=p.side, role=None,
        needs=["Test it as a strategy" + (": only an alert watches it" if alert else "")],
        since=p.created, waiting=p.state == "proposed",
    )  # fmt: skip


def _waiting(store: DocumentStore, profile: ProfileId, walked: set[str]) -> Iterator[Bot]:
    """The rules added to a board that its last run did not judge."""
    for f in added_families(store, profile):
        if f.id not in walked:
            yield Bot(
                stage="idea", kind="rule", id=f.id, board=profile, name=f.name,
                side=side_of(f.strategy), role=None,
                needs=[f"Run the {PROFILES[profile].label} leaderboard"],
            )  # fmt: skip


def _ready(needs: list[str], passport: Passport | None) -> bool:
    """All it lacks is an account."""
    return needs == [OPEN] and passport is not None and passed(passport)


def _rule(s: Seen, board: Board, needs: list[str], passport: Passport | None) -> Bot:
    return Bot(
        stage="tested", kind="rule", id=s.row, board=board, name=s.name, side=s.side or "long",
        role=s.role, needs=needs, since=s.at, waiting=_ready(needs, passport),
    )  # fmt: skip


def _saved(
    desk: Desk, store: DocumentStore, profile: ProfileId
) -> list[tuple[str, str, SavedModel]]:
    """The profile's saved models, the newest first: the key of each one's rule (its own name: one
    saved before its row was kept), its name and itself."""
    out: list[tuple[str, str, SavedModel]] = []
    for _, name in saved_models(desk.strategies, profile):
        found = desk.strategies.get(name)
        data = None if found is None else model_of(name, found[1])
        if data is not None:
            rule = rule_of_model(store, profile, name, data)
            out.append((name if rule is None else rule.key, name, data))
    return out


def _model(profile: ProfileId, name: str, data: SavedModel, opens: str) -> Bot:
    e = data.evidence
    passport = None if e is None else e.passport
    needs = _checks(passport, opens)
    return Bot(
        stage="tested", kind="model", id=name, board=profile, name=name,
        side="long" if e is None else e.side, role=None if e is None else e.role,
        needs=needs, since=data.data_until.isoformat(), waiting=_ready(needs, passport),
    )  # fmt: skip


def _account(desk: Desk, a: PaperAccountOut, board: Document | None) -> Bot:
    needs: list[str] = []
    left = None
    evidence = _evidence(desk, a)
    roles: set[Role | None] = {None if e is None else e.role for e in evidence}
    if a.trend is not None:
        roles = {a.trend.role}
    if a.status == "stopped":
        needs.append("Stopped by its kill switch: retire it, or reset it")
    elif a.status != "retired":
        left = max(MIN_RETURNS - (0 if a.cursor is None else sessions_since(a.start, a.cursor)), 0)
        if left > 0:
            needs.append(f"{plural(left, 'more session')} before its record can be judged")
        if a.stop_rule is None:
            needs.append("Add the stop rule")
        if not (_trend_robust(a.trend, board) if a.trend else _robust(evidence)):
            needs.append("Its rule has not passed a robustness check")
        if a.status == "paused":
            by = "its stop rule" if a.paused_by_rule else "you"
            needs.append(f"Paused by {by}: resume it or retire it")
    retired = None if a.retired is None else datetime.fromtimestamp(a.retired, UTC).isoformat()
    return Bot(
        stage="retired" if a.status == "retired" else "paper", kind="account", id=a.id,
        board=portfolio.NAME if a.trend is not None else a.profile, name=a.name, side=a.side,
        role=roles.pop() if len(roles) == 1 else None, needs=needs, since=retired or a.created,
        why=a.retired_why, waiting=a.status == "stopped" or a.paused_by_rule, left=left,
    )  # fmt: skip


def _evidence(desk: Desk, a: PaperAccountOut) -> list[Evidence | None]:
    """What each of its models was saved with (None: deleted since, or saved without)."""
    found = [(m, desk.strategies.get(m)) for m in a.models]
    data = [None if d is None else model_of(m, d[1]) for m, d in found]
    return [None if d is None else d.evidence for d in data]


def _robust(evidence: list[Evidence | None]) -> bool:
    """Every rule it runs passed its robustness check."""
    checks = [None if e is None else e.passport for e in evidence]
    return all(c is not None and passed(c) for c in checks)


def _trend_robust(plan: TrendPlan, board: Document | None) -> bool:
    """Its row passed its check: before it opened, or since, while it is still what it trades."""
    if plan.robust or board is None:
        return plan.robust is True
    row = portfolio.rows_of(board).get(plan.way)
    lines = [] if row is None else [TrendLine(times=p.times, rhythm=p.rhythm) for p in row.model]
    same = lines == plan.lines and board.get("loaded") == plan.symbols
    return bool(same and row and row.passport and passed(row.passport))
