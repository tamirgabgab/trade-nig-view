"""``/api/accounts`` - the live paper accounts in shekels, one a profile (AG2, ADR 0090).

Paper only (CLAUDE.md §10): an account is a forward agent (AG0) on a saved model's symbols at
:math:`1/N` each, run by ``app.agent.service`` on the real clock; nothing here sends an order
anywhere. The user starts it (a side, a model of that side, the shekels): it starts flat at the
next session, its dollars the shekels at the Bank of Israel's rate before (``app.agent.accounts``).
Pause, Resume and Retire are journal rows; a reset is a retire and a new account (the old one stays
in the history). The view is the account at its last run, in shekels, with a **provisional layer**
during a session: positions marked at the newest minute's price, and a market order due at the
open shown filled at the session's first minute's open (a close of a position held: that position
marked there). The layer does not size a new entry: its units come with the engine's next run.

**Limits and portfolios (AG4, ADR 0094).** A new account starts with its profile's limits (Settings
> Agents', ``app.models.agents.LIMITS`` by default) unless the start sets others. A **portfolio**
(the Portfolio card's: several, each named) trades several saved models, of one profile or several,
at equal, fixed or risk parity weights, under the strictest of their profiles' limits by default, at
the costs of the costliest model (the highest slippage), and decides at the cursor of its quickest
profile (a Day or Swing model: at each close, on the newest bars, its Position models' too).

**Costs and interest (ADR 0271).** An account trades at its model's own run's, the ones its band
is computed at; on a model saved before a run was kept with it, at the profile's costs and
Settings' interest.

**A trend portfolio (BT4, ADR 0264)** opens on a row of the leaderboard's Portfolio board as it
stands: its choices, its assets, its costs and its interest are frozen with the account, and its
daily returns (out of sample, and the holdout's when the row had one) are its band's record.

**The stop rule (BT4, ADR 0265)** is set before an account opens (on unless turned off) or added
later (``rule``, a dated journal row); once set it stays. ``app.agent.service`` checks it.
"""

from __future__ import annotations

import contextlib
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from http import HTTPStatus
from statistics import NormalDist
from typing import Annotated, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, ValidationError

from app.agent.accounts import (
    Status,
    VersionChange,
    cursor_now,
    first_session,
    killed_at,
    late,
    next_open,
    parts,
    paused_by_rule,
    pauses,
    rate_at,
    rate_before,
    rates_at,
    retired_at,
    retired_why,
    rule_since,
    sessions_since,
    status_of,
    strictest,
    version_changes,
    wait_of,
)
from app.agent.definition import (
    MAX_SLEEVES,
    AgentDefinition,
    AgentStrategy,
    Frozen,
    Shekels,
    TrendPlan,
    Weighting,
)
from app.agent.evaluate import MIN_RETURNS
from app.agent.journal import JournalRow
from app.agent.runner import AgentRun, run_agent
from app.agent.service import AgentService, Notes, StepOut, StoredBoard
from app.analysis import lessons as ls
from app.api import failures
from app.api.agents import (
    AgentNotFoundError,
    AgentStartedError,
    AgentTradeOut,
    Desk,
    InvalidAgentError,
    PendingOut,
    PositionOut,
    RiskOut,
    Started,
    TrendNow,
    advance,
    clock,
    get_desk,
    run_response,
    start_agent,
    started_of,
)
from app.api.backtest import BacktestSettings
from app.api.deps import (
    get_agent_service,
    get_agent_settings,
    get_backfill,
    get_interest,
    get_leaderboard,
    get_leaderboard_jobs,
    get_macro_service,
    get_universe,
)
from app.api.leaderboard import (
    BUSY,
    DEFAULTS,
    NO_EDGE,
    Jobs,
    LeaderboardConfig,
    RowNotFoundError,
    families,
    saved_models,
)
from app.api.recommendations import ModelChoice, choices, models_of
from app.api.relations import FactorExposure, exposure, last_per_day
from app.api.sectors import Daily
from app.api.strategies import SavedModel, StrategyNotFoundError, model_of
from app.api.trend_portfolio import NAME as PORTFOLIO
from app.api.trend_portfolio import NAMES as WAYS
from app.api.trend_portfolio import read_run as read_portfolio
from app.api.trend_portfolio import rows_of as portfolio_rows
from app.api.trend_portfolio import trend_plan
from app.backtest.account import Role
from app.backtest.families import Side, side_of
from app.backtest.passport import Passport
from app.backtest.portfolio import Limits
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.runs import TooFewBarsError
from app.backtest.strategy import RulesStrategy
from app.backtest.trend_portfolio import Way
from app.data.backfill import BackfillQueue
from app.data.sessions import local_wall_seconds
from app.data.trading_calendar import nyse_session_at
from app.data.universe import Universe
from app.errors import ChartLabError
from app.macro.series import MacroSeries
from app.macro.service import MacroService
from app.models.agent import Reason
from app.models.bars import SECONDS_PER_DAY, BarFrame, IntArray, Interval
from app.models.calc import Calc
from app.models.layouts import DocumentName
from app.models.lessons import PaperLessons, PaperLessonsQuery, StrategyLesson
from app.models.settings import Agents
from app.planner.data import USD_ILS_BOI
from app.settings_live import LiveSettings
from app.storage.documents import DocumentStore

router = APIRouter(tags=["accounts"])

NEW_YORK = "America/New_York"


class AccountExistsError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "account_exists"


class AccountStateError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "account_state"


class NoEdgeError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "no_edge"


class AccountModel(ModelChoice):
    """A saved model an account may start on, with what its robustness tests found."""

    passport: Passport | None = Field(description="Its robustness tests (BT3); null: not run")


STOP_RULE = Field(
    default=True,
    description="The stop rule (BT4): its record under its band, from 60 sessions on, pauses it",
)


class PaperAccountIn(BaseModel):
    profile: ProfileId
    model: DocumentName = Field(description="A saved model of the profile (its side is its own)")
    capital: float | None = Field(
        default=None, gt=0, le=1e12, description="Shekels; null: Settings > Agents'"
    )
    limits: Limits | None = Field(default=None, description="null: the profile's (AG4)")
    stop_below_band: bool = STOP_RULE


class PortfolioModel(BaseModel):
    profile: ProfileId
    model: DocumentName = Field(description="A saved model of the profile")
    weight: float | None = Field(
        default=None, gt=0, le=100, description="Fixed weights: its % of the equity"
    )


class PortfolioIn(BaseModel):
    """A portfolio account (AG4): several models on one capital."""

    name: DocumentName
    models: list[PortfolioModel] = Field(min_length=1, max_length=MAX_SLEEVES)
    capital: float | None = Field(
        default=None, gt=0, le=1e12, description="Shekels; null: Settings > Agents'"
    )
    weighting: Weighting = "equal"
    target_volatility_pct: float | None = Field(
        default=None, gt=0, le=100, description="Risk parity's; null: Settings > Agents'"
    )
    limits: Limits | None = Field(
        default=None, description="null: the strictest of its models' profiles'"
    )
    stop_below_band: bool = STOP_RULE


class TrendAccountIn(BaseModel):
    """An account on a row of the Portfolio board (BT4), as its last run left it."""

    name: DocumentName
    way: Way
    capital: float | None = Field(
        default=None, gt=0, le=1e12, description="Shekels; null: Settings > Agents'"
    )
    stop_below_band: bool = STOP_RULE


class RetireIn(BaseModel):
    reason: Reason


class StopRule(BaseModel):
    since: str = Field(description="When it was set (UTC, ISO 8601)")
    added: bool = Field(description="To an account that was already running")
    sessions: int = Field(description="Sessions its record has")
    need: int = Field(default=MIN_RETURNS, description="Those it is checked from")


class PaperAccountOut(BaseModel):
    id: str
    name: str
    profile: ProfileId = Field(
        description="A portfolio's: its quickest profile, whose cursor it has"
    )
    portfolio: bool = Field(description="The Portfolio card's (AG4), not the profile's account")
    model: str = Field(description="Its first model")
    models: list[str]
    side: Side = Field(description="Its first model's")
    symbols: list[str] = Field(description="Every model's, each once")
    weighting: Weighting
    limits: Limits | None
    status: Status
    start: date = Field(description="Its first session: it starts flat")
    created: str = Field(description="When it was started (UTC, ISO 8601)")
    capital: float = Field(description="Shekels at the start")
    rate0: float = Field(description="X_0: shekels per dollar, the BoI rate before the start")
    rate0_day: date
    dollars: float = Field(description="E_0: the dollar sleeve, capital / X_0")
    cursor: int | None = Field(description="Its last run's (UTC epoch s); null: none yet")
    retired: int | None = Field(description="When it was retired (its cursor then)")
    rate: float | None = Field(description="X_t: the BoI rate now (a retired one's: then)")
    rate_day: date | None
    equity: float | None = Field(description="Shekels at its last run: E_t X_t")
    profit: float | None = Field(description="Shekels since the start: E_t X_t - E_0 X_0")
    trading: float | None = Field(description="What the trading made: (E_t - E_0) X_t")
    dollar: float | None = Field(description="What the dollar's move made: E_0 (X_t - X_0)")
    trend: TrendPlan | None = Field(description="A trend portfolio's (BT4): its models' place")
    stop_rule: StopRule | None = Field(description="null: it has none (BT4)")
    paused_by_rule: bool = Field(description="Paused now, by its stop rule")
    retired_why: str | None = Field(description="The user's words (BT4); null: none were asked")
    changes: list[VersionChange] = Field(
        description="What it is computed with that changed while it ran (ADR 0332), oldest first"
    )


class LivePosition(PositionOut):
    mark: float | None = Field(
        description="The newest minute's price in this session (provisional)"
    )
    profit: float = Field(description="Shekels, at the mark (else the last close), by its side")


class LivePending(PendingOut):
    filled: float | None = Field(
        description="A market order due at an open that has come: the session's first price "
        "(provisional)"
    )


class PaperAccountView(PaperAccountOut):
    time: list[int] = Field(description="When each point of the curve closed (UTC epoch s)")
    curve: list[float] = Field(description="Shekels at each point: E X")
    held: list[float] = Field(description="The same shekels bought and held from its start")
    today: float | None = Field(description="Shekels since the last session's close")
    provisional: bool = Field(description="A session is open: the marks are provisional")
    live_equity: float | None = Field(description="Shekels with the provisional marks")
    positions: list[LivePosition]
    pending: list[LivePending]
    trades: list[AgentTradeOut]
    journal: list[JournalRow]
    late: list[int] = Field(description="Journal rows (seq) written after the open they were for")
    risk: RiskOut | None = Field(description="Its limits now (AG4); null: none")
    now: TrendNow | None = Field(description="A trend portfolio's assets and next rebalance (BT4)")


def _usd_ils(macro: MacroService) -> MacroSeries:
    return macro.get(USD_ILS_BOI).data


Account = tuple[str, AgentDefinition, Shekels, list[JournalRow], list[Frozen], Started]


def _account(desk: Desk, agent_id: str) -> Account:
    """Its name, definition, shekels, journal, frozen strategies and the rest of its frozen block
    (its spread curves and first bars)."""
    found = desk.store.get(agent_id)
    definition = None if found is None else AgentDefinition.model_validate(found[1]["definition"])
    started = None if found is None else started_of(found[1])
    if found is None or definition is None or definition.account is None or started is None:
        raise AgentNotFoundError(f"No account {agent_id!r}")
    rows = desk.journal.rows(agent_id)
    name = str(found[1]["name"])
    return name, definition, definition.account, rows, started.strategies, started


def _summary(
    desk: Desk, agent_id: str, series: MacroSeries | None, now: datetime
) -> PaperAccountOut:
    """The account at its last run; its rate is the one at ``now`` (a retired one's: at its
    retirement), never a rate the clock has not reached."""
    name, definition, shekels, rows, frozen, _ = _account(desk, agent_id)
    strategy = frozen[0].strategy if frozen else None
    trend, status = definition.trend, status_of(rows)
    models = [s.strategy for s in definition.strategies] if trend is None else [trend.name]
    runs = [r for r in rows if r.kind == "run"]
    e0 = definition.settings.capital
    et = float((runs[-1].detail or {})["equity"]) if runs else None  # type: ignore[arg-type]
    retired = retired_at(rows)
    moment = int(now.timestamp()) if retired is None else retired
    xt, rate_day = (None, None) if series is None else rate_at(series, moment) or (None, None)
    split = None if et is None or xt is None else parts(e0, shekels.rate, et, xt)
    return PaperAccountOut(
        id=agent_id,
        name=name,
        profile=definition.profile,
        portfolio=shekels.portfolio,
        model=models[0],
        models=models,
        side=side_of(strategy) if isinstance(strategy, RulesStrategy) else "long",
        symbols=definition.symbols,
        weighting=definition.weighting,
        limits=definition.limits,
        status=status,
        start=definition.start,
        created=rows[0].wall if rows else "",
        capital=shekels.capital,
        rate0=shekels.rate,
        rate0_day=shekels.rate_day,
        dollars=e0,
        cursor=runs[-1].known_at if runs else None,
        retired=retired,
        rate=xt,
        rate_day=rate_day,
        equity=None if et is None or xt is None else et * xt,
        profit=None if split is None else sum(split),
        trading=None if split is None else split[0],
        dollar=None if split is None else split[1],
        trend=trend,
        stop_rule=_stop_rule(definition, rows, runs[-1].known_at if runs else None),
        paused_by_rule=status == "paused" and paused_by_rule(rows),
        retired_why=retired_why(rows),
        changes=version_changes(rows),
    )


def _stop_rule(
    definition: AgentDefinition, rows: list[JournalRow], cursor: int | None
) -> StopRule | None:
    since = rule_since(definition, rows)
    if since is None:
        return None
    return StopRule(
        since=since,
        added=not definition.stop_below_band,
        sessions=0 if cursor is None else sessions_since(definition.start, cursor),
    )


def _accounts(desk: Desk) -> list[str]:
    """The accounts' ids, newest first."""
    ids = [
        agent_id
        for agent_id, _, _, document in desk.store.list()
        if AgentDefinition.model_validate(document["definition"]).account is not None
    ]
    return sorted(ids, reverse=True)


def _series(macro: MacroService) -> MacroSeries | None:
    try:
        return _usd_ils(macro)
    except ChartLabError:  # no rate yet: the shekels wait for it
        return None


@router.get("/accounts", response_model=list[PaperAccountOut])
def list_accounts(
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    now: Annotated[datetime, Depends(clock)],
) -> list[PaperAccountOut]:
    """Every account, newest first: a profile's live one is its newest not retired."""
    series = _series(macro)
    return [_summary(desk, agent_id, series, now) for agent_id in _accounts(desk)]


@router.post("/accounts", response_model=PaperAccountOut)
def start_account(
    body: PaperAccountIn,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    service: Annotated[AgentService, Depends(get_agent_service)],
    now: Annotated[datetime, Depends(clock)],
    agents: Annotated[Agents, Depends(get_agent_settings)],
    interest: Annotated[Calc, Depends(get_interest)],
) -> PaperAccountOut:
    """A new account of the profile on one of its saved models, flat until the next session."""
    with service.lock:  # two starts at once: one account
        agent_id = _start(body, desk, macro, now, agents, interest)
    _judged(desk, [body.model])
    return _summary(desk, agent_id, _series(macro), now)


def _judged(desk: Desk, models: list[str]) -> None:
    """Start each model's record now, while its rule is still on the board: what the account's band
    and its stop rule read."""
    if desk.records is not None:
        for model in models:
            desk.records.get(model)


def _start(
    body: PaperAccountIn,
    desk: Desk,
    macro: MacroService,
    now: datetime,
    agents: Agents,
    interest: Calc,
) -> str:
    label = PROFILES[body.profile].label
    for agent_id in _accounts(desk):
        _, definition, shekels, rows, _, _ = _account(desk, agent_id)
        live = status_of(rows) != "retired"
        if live and definition.profile == body.profile and not shekels.portfolio:
            raise AccountExistsError(f"The {label} profile has an account: retire it first")
    symbols, run = _validated(desk, body.profile, body.model)
    limits = agents.limits_of()[body.profile] if body.limits is None else body.limits
    capital = agents.account_capital if body.capital is None else body.capital
    strategies = [AgentStrategy(strategy=body.model, symbols=symbols)]
    definition = _definition(
        macro, now, body.profile, run or _today(body.profile, interest), capital,
        strategies=strategies, limits=limits, stop_below_band=body.stop_below_band,
    )  # fmt: skip
    return start_agent(desk, f"{label} account", definition, now).id


def _today(profile: ProfileId, interest: Calc) -> BacktestSettings:
    """The costs and interest of an account on a model saved before its run's were kept (AG5)."""
    return DEFAULTS[profile].settings.model_copy(update={"calc": interest})


def _validated(
    desk: Desk, profile: ProfileId, model: str
) -> tuple[list[str], BacktestSettings | None]:
    """A saved model of ``profile`` that beats buy-and-hold: the symbols it was validated on, and
    its run's costs and interest, which its band is computed at too (ADR 0271)."""
    label = PROFILES[profile].label
    if model not in [n for _, n in saved_models(desk.strategies, profile)]:
        raise StrategyNotFoundError(f"{model!r} is not a saved model of the {label} profile")
    if model.endswith(NO_EDGE):
        raise NoEdgeError(f"{model}: no account starts on it, the plan is to hold the index")
    found = desk.strategies.get(model)
    data = None if found is None else model_of(model, found[1])
    if data is None or not data.symbols:
        raise StrategyNotFoundError(f"{model!r} has no symbols it was validated on")
    walk = data.walk
    run = None if walk is None else LeaderboardConfig.model_validate(walk.config).settings
    return data.symbols, run


def _definition(
    macro: MacroService,
    now: datetime,
    profile: ProfileId,
    costs: BacktestSettings,
    capital: float,
    portfolio: bool = False,
    **rest: object,
) -> AgentDefinition:
    """A live account flat until the next session, its shekels in dollars at the BoI's rate
    before it, at ``costs`` (its idle cash's interest too); one the definition refuses
    (fixed weights over 100%, too many sleeves) is a 422."""
    start = first_session(now)
    rate, day = rate_before(_usd_ils(macro), start)
    settings = costs.model_copy(update={"capital": capital / rate})
    try:
        return AgentDefinition.model_validate(
            {
                "profile": profile,
                "settings": settings,
                "start": start,
                "mode": "forward",
                "account": Shekels(capital=capital, rate=rate, rate_day=day, portfolio=portfolio),
                **rest,
            }
        )
    except ValidationError as e:
        raise InvalidAgentError("; ".join(str(x["msg"]) for x in e.errors())) from e


def _name_free(desk: Desk, wanted: str) -> None:
    """No live portfolio has the name (409)."""
    for agent_id in _accounts(desk):
        name, _, shekels, rows, _, _ = _account(desk, agent_id)
        if shekels.portfolio and name == wanted and status_of(rows) != "retired":
            raise AccountExistsError(f"A portfolio named {wanted!r} runs: name it anew")


@router.post("/accounts/portfolio", response_model=PaperAccountOut)
def start_portfolio(
    body: PortfolioIn,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    service: Annotated[AgentService, Depends(get_agent_service)],
    now: Annotated[datetime, Depends(clock)],
    agents: Annotated[Agents, Depends(get_agent_settings)],
    interest: Annotated[Calc, Depends(get_interest)],
) -> PaperAccountOut:
    """A new portfolio account (module docstring), flat until the next session."""
    with service.lock:
        _name_free(desk, body.name)
        names = [m.model for m in body.models]
        if len(set(names)) < len(names):
            raise InvalidAgentError("A model twice: each model once")
        validated = [_validated(desk, m.profile, m.model) for m in body.models]
        strategies = [
            AgentStrategy(
                strategy=m.model,
                symbols=symbols,
                weight=m.weight if body.weighting == "fixed" else None,
            )
            for m, (symbols, _) in zip(body.models, validated, strict=True)
        ]
        costliest = max(
            (
                run or _today(m.profile, interest)
                for m, (_, run) in zip(body.models, validated, strict=True)
            ),
            key=lambda s: (s.slippage_bps, s.cost_pct),
        )
        profiles = list(dict.fromkeys(m.profile for m in body.models))
        quickest = min(profiles, key=lambda p: (wait_of(p), list(ProfileId).index(p)))
        limits = strictest(profiles, agents.limits_of()) if body.limits is None else body.limits
        definition = _definition(
            macro, now, quickest, costliest,
            agents.account_capital if body.capital is None else body.capital, True,
            strategies=strategies, limits=limits, stop_below_band=body.stop_below_band,
            weighting=body.weighting,
            target_volatility_pct=agents.target_volatility_pct
            if body.target_volatility_pct is None else body.target_volatility_pct,
        )  # fmt: skip
        agent_id = start_agent(desk, body.name, definition, now).id
    _judged(desk, names)
    return _summary(desk, agent_id, _series(macro), now)


@router.post(
    "/accounts/trend",
    response_model=PaperAccountOut,
    responses={**BUSY, 404: {"description": "The Portfolio board has no such row (problem+json)"}},
)
def start_trend(
    body: TrendAccountIn,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    service: Annotated[AgentService, Depends(get_agent_service)],
    now: Annotated[datetime, Depends(clock)],
    agents: Annotated[Agents, Depends(get_agent_settings)],
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
) -> PaperAccountOut:
    """A new account on a row of the Portfolio board (module docstring): it decides at the last
    close before the next session, and buys at that session's open. Any row may be tried on
    paper; what its evidence lacks is the page's warning."""
    with jobs.idle():  # no Run replaces the row while it is read
        run = read_portfolio(store)[1]
        row = {} if run is None else portfolio_rows(run)
        if run is None or body.way not in row:
            raise RowNotFoundError(f"No {body.way} row in the Portfolio board's last run")
        config, plan, record = trend_plan(run, row[body.way], desk.service)
    costs = DEFAULTS[ProfileId.POSITION].settings.model_copy(
        update={
            "cost_pct": config.cost_pct,
            "slippage_bps": config.slippage_bps,
            "calc": config.calc,
        }
    )
    capital = agents.account_capital if body.capital is None else body.capital
    definition = _definition(
        macro, now, ProfileId.POSITION, costs, capital, True,
        strategies=[], trend=plan, stop_below_band=body.stop_below_band,
    )  # fmt: skip
    if desk.records is not None:
        desk.records.keep(plan.record, record)
    with service.lock:
        _name_free(desk, body.name)
        agent_id = start_agent(desk, body.name, definition, now).id
    return _summary(desk, agent_id, _series(macro), now)


@router.get("/accounts/limits", response_model=Limits)
def default_limits(
    profile: Annotated[list[ProfileId], Query(min_length=1, description="One or several")],
    agents: Annotated[Agents, Depends(get_agent_settings)],
) -> Limits:
    """A new account's limits (Settings > Agents'): a profile's, or the strictest of several
    (a portfolio's)."""
    return strictest(profile, agents.limits_of())


@router.post("/accounts/update", response_model=StepOut)
def update_now(service: Annotated[AgentService, Depends(get_agent_service)]) -> StepOut:
    """Every account and board that is due, now: the automatic run's code (closed bars only,
    nothing twice)."""
    return service.step()


@router.get("/accounts/notes", response_model=Notes)
def account_notes(
    service: Annotated[AgentService, Depends(get_agent_service)],
    since: Annotated[int, Query(ge=0, description="The last note's seq already shown")] = 0,
) -> Notes:
    return service.notes(since)


@router.get("/accounts/boards/{profile}", response_model=StoredBoard | None)
def stored_board(
    profile: ProfileId, service: Annotated[AgentService, Depends(get_agent_service)]
) -> StoredBoard | None:
    """The profile's board as the service last made it (null: not yet)."""
    return service.board(profile)


@router.get("/accounts/models/{profile}", response_model=list[AccountModel])
def account_models(
    profile: ProfileId, desk: Annotated[Desk, Depends(get_desk)]
) -> list[AccountModel]:
    """The profile's saved models with their side, newest first: an account's choice."""
    models = models_of(desk.strategies, profile)
    evidence = {name: data.evidence for name, (_, data) in models.items()}
    return [
        AccountModel(**c.model_dump(), passport=e.passport if (e := evidence[c.name]) else None)
        for c in choices(models)
    ]


class PaperFill(BaseModel):
    """An entry or an exit of a paper account (LP2's markers on the chart)."""

    account: str
    name: str = Field(description="The account's")
    seq: int = Field(description="Its row in the account's journal")
    action: Literal["entry", "exit"]
    time: int = Field(description="Its bar's time (UTC epoch s; a daily bar's: its day's midnight)")
    interval: str | None = Field(description="Its bars' interval")
    price: float
    side: int = Field(description="1 long, -1 short")
    strategy: str | None
    win: bool | None = Field(description="An exit's, against its entry's price; null otherwise")


@dataclass(frozen=True, slots=True)
class _Fill:
    seq: int
    action: Literal["entry", "exit"]
    time: int
    price: float
    side: int
    strategy: str | None
    symbol: str | None
    interval: str | None
    part: bool  # a trend portfolio's rebalance: a part of a position, not a trade (BT4)


#: What a fill does to a position; a trend portfolio buys and sells parts of one (BT4).
FILLS: dict[str | None, Literal["entry", "exit"]] = {
    "entry": "entry", "exit": "exit", "buy": "entry", "sell": "exit",
}  # fmt: skip


def _taken(rows: list[JournalRow]) -> list[_Fill]:
    """A journal's fills by bar (a late row in its place), without a fill not taken (no units)
    or one a later run found gone (``detail['gone']`` of a run row)."""
    gone = {
        s
        for r in rows
        if r.kind == "run"
        for s in cast(list[int], (r.detail or {}).get("gone", []))
    }
    return [
        _Fill(
            r.seq,
            FILLS[r.action],
            r.bar_time,
            r.price,
            r.side,
            r.strategy,
            r.symbol,
            r.interval,
            r.action in ("buy", "sell"),
        )
        for r in sorted(rows, key=lambda r: (r.bar_time or 0, r.seq))
        if r.kind == "fill"
        and r.seq not in gone
        and r.action in FILLS
        and r.units
        and r.price is not None
        and r.bar_time is not None
        and r.side is not None
    ]


def paper_fills(
    rows: list[JournalRow], symbol: str, account: str = "", name: str = ""
) -> list[PaperFill]:
    """``symbol``'s fills in a journal (``_taken``). An exit wins when it is on the right side
    of the strategy's last entry's price (a part of a position: neither)."""
    entries: dict[str | None, tuple[int, float]] = {}
    out: list[PaperFill] = []
    for f in _taken(rows):
        if f.symbol != symbol:
            continue
        win = None
        if f.part:
            pass
        elif f.action == "entry":
            entries[f.strategy] = (f.side, f.price)
        elif (entry := entries.pop(f.strategy, None)) is not None:
            win = entry[0] * (f.price - entry[1]) > 0
        out.append(PaperFill(account=account, name=name, seq=f.seq, action=f.action, time=f.time,
                             interval=f.interval, price=f.price, side=f.side,
                             strategy=f.strategy, win=win))  # fmt: skip
    return out


@dataclass(frozen=True, slots=True)
class PaperTrade:
    strategy: str
    symbol: str
    side: int
    entry_time: int
    exit_time: int
    ret: float  # side * (exit / entry - 1)
    win: bool  # the exit on the right side of the entry (LP2's)


def paper_trades(rows: list[JournalRow]) -> list[PaperTrade]:
    """A journal's closed entry-exit pairs, one strategy on one symbol at a time (LP4)."""
    entries: dict[tuple[str, str], _Fill] = {}
    out: list[PaperTrade] = []
    for f in _taken(rows):
        if f.strategy is None or f.symbol is None or f.part:
            continue
        key = (f.strategy, f.symbol)
        if f.action == "entry":
            entries[key] = f
        elif (e := entries.pop(key, None)) is not None:
            ret, win = e.side * (f.price / e.price - 1), e.side * (f.price - e.price) > 0
            out.append(PaperTrade(f.strategy, f.symbol, e.side, e.time, f.time, ret, win))
    return out


def paper_lessons(journals: list[list[JournalRow]], query: PaperLessonsQuery) -> PaperLessons:
    """Each strategy's paper trades against the other strategies' (``app.analysis.lessons``):
    the same trade in two accounts running the same model counts once."""
    seen: dict[tuple[str, str, int, int, int], PaperTrade] = {}
    for rows in journals:
        for t in paper_trades(rows):
            seen.setdefault((t.strategy, t.symbol, t.side, t.entry_time, t.exit_time), t)
    trades = list(seen.values())
    names = sorted({t.strategy for t in trades})
    x = np.array([t.ret for t in trades], dtype=np.float64)
    hit = np.array([int(t.win) for t in trades], dtype=np.int64)
    members = np.array([[t.strategy == s for t in trades] for s in names], dtype=np.bool_)
    z = NormalDist().inv_cdf(1 - (1 - query.confidence) / 2)
    compared = ls.compare(
        x, hit, members.reshape(len(names), len(trades)), query.min_tag, z, query.q,
        query.method, query.draws, query.seed,
    )  # fmt: skip
    return PaperLessons(
        trades=len(trades),
        strategies=[
            StrategyLesson(strategy=s, **asdict(c)) for s, c in zip(names, compared, strict=True)
        ],
    )


@router.get("/accounts/lessons", response_model=PaperLessons)
def account_lessons(
    desk: Annotated[Desk, Depends(get_desk)],
    query: Annotated[PaperLessonsQuery, Query()],
) -> PaperLessons:
    """The journal's lessons of the paper trades, by strategy (LP4): every account's journal."""
    return paper_lessons([_account(desk, a)[3] for a in _accounts(desk)], query)


@router.get("/accounts/fills", response_model=list[PaperFill])
def account_fills(
    desk: Annotated[Desk, Depends(get_desk)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
) -> list[PaperFill]:
    """Every account's entries and exits of ``symbol`` from its journal (no run: cheap)."""
    out: list[PaperFill] = []
    for agent_id in _accounts(desk):
        name, _, _, rows, _, _ = _account(desk, agent_id)
        out += paper_fills(rows, symbol, agent_id, name)
    return out


@router.get("/accounts/{agent_id}", response_model=PaperAccountView)
def get_account(
    agent_id: DocumentName,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    now: Annotated[datetime, Depends(clock)],
) -> PaperAccountView:
    """The account at its last run, in shekels, with the session's provisional layer."""
    series = _series(macro)
    summary = _summary(desk, agent_id, series, now)
    _, definition, shekels, rows, frozen, started = _account(desk, agent_id)
    seqs = [r.seq for r in rows if r.kind in ("order", "fill") and late(r, _wall(r))]
    empty = PaperAccountView(
        **summary.model_dump(),
        time=[],
        curve=[],
        held=[],
        today=None,
        provisional=False,
        live_equity=summary.equity,
        positions=[],
        pending=[],
        trades=[],
        journal=rows,
        late=seqs,
        risk=None,
        now=None,
    )
    xt = summary.rate
    if summary.cursor is None or series is None or xt is None:
        return empty
    ran = run_agent(
        definition,
        frozen,
        summary.cursor,
        True,
        desk.service,
        desk.files,
        desk.profiles,
        pauses(rows),
        killed_at(rows),
        started.spreads,
        started.firsts,
    )
    out = run_response(ran, [], diverged=False)
    retired = summary.status == "retired"
    if retired:  # sold at its retire run: nothing held or waiting, every trade closed
        closed = [t.model_copy(update={"open": False}) for t in out.trades]
        out = out.model_copy(
            update={"positions": [], "pending": [], "trades": closed, "trend": None}
        )
    times = np.asarray(out.time, dtype=np.int64)
    rates = rates_at(series, times, shekels.rate)
    curve = np.asarray(out.equity) * rates
    held = np.asarray(out.buy_and_hold_equity) * rates
    session = None if retired else nyse_session_at(now.timestamp())
    marks = {} if session is None else _marks(desk, ran, session[0])
    pending = [
        LivePending(**p.model_dump(), filled=marks.get((p.strategy, p.symbol), _NONE)[0])
        for p in out.pending
    ]
    positions, gain = _positions(out.positions, pending, marks, xt)
    live = float(out.equity[-1]) * xt + gain
    days = local_wall_seconds(times, NEW_YORK) // SECONDS_PER_DAY
    today_day = local_wall_seconds(np.array([int(now.timestamp())]), NEW_YORK)[0] // SECONDS_PER_DAY
    before = np.flatnonzero(days < today_day)
    return empty.model_copy(
        update={
            "time": out.time,
            "curve": curve.tolist(),
            "held": held.tolist(),
            "today": None if not len(before) else live - float(curve[before[-1]]),
            "provisional": bool(marks),
            "live_equity": live,
            "positions": positions,
            "pending": pending,
            "trades": out.trades,
            "risk": out.risk,
            "now": out.trend,
        }
    )


@router.get("/accounts/{agent_id}/factors", response_model=FactorExposure)
def account_factors(
    request: Request,
    agent_id: DocumentName,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    now: Annotated[datetime, Depends(clock)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> FactorExposure:
    """The account's factor exposure (QB5, ``app.api.relations.exposure``): its equity in
    dollars (before the shekel's rate, which is not a factor), its last value each New York day."""
    summary = _summary(desk, agent_id, _series(macro), now)
    _, definition, _, rows, frozen, started = _account(desk, agent_id)
    if summary.cursor is None:
        raise AccountStateError(f"{agent_id} has not run yet")
    ran = run_agent(
        definition,
        frozen,
        summary.cursor,
        True,
        desk.service,
        desk.files,
        desk.profiles,
        pauses(rows),
        killed_at(rows),
        started.spreads,
        started.firsts,
    )
    out = run_response(ran, [], diverged=False)
    times = np.asarray(out.time, dtype=np.int64)
    days, values = last_per_day(
        local_wall_seconds(times, NEW_YORK) // SECONDS_PER_DAY, np.asarray(out.equity, float)
    )
    q = cast("LiveSettings", request.app.state.live).get().quant
    return exposure(days, values, Daily(desk.service, queue, None), universe, "this account", q)


def _wall(row: JournalRow) -> datetime:
    return datetime.fromisoformat(row.wall) if row.wall else datetime.now(UTC)


#: (strategy, symbol): (a market order's provisional fill, the newest minute's close); a
#: portfolio's two models may trade one symbol
Marks = dict[tuple[str, str], tuple[float | None, float]]
_NONE: tuple[float | None, float] = (None, float("nan"))


def _marks(desk: Desk, ran: AgentRun, opened: int) -> Marks:
    """Each sleeve's newest price in the session that opened at ``opened`` and, when its last
    close ordered at market, the open of the first minute from the open it was due at; from its
    minute bars (Yahoo's provisional tail, IEX's live minutes)."""
    out: Marks = {}

    def minutes(symbol: str) -> tuple[BarFrame, IntArray] | None:
        """The symbol's newest minutes, and those of the session (None: none yet)."""
        try:
            frame = desk.service.get_bars(symbol, Interval.MIN1, limit=500).frame
        except (ChartLabError, ValueError):
            return None
        today = np.flatnonzero(frame.time >= opened)
        return (frame, today) if len(today) else None

    if ran.trend is not None:  # what it holds; an open's purchases come with its next run
        for x in ran.trend.legs:
            if x.units and (found := minutes(x.info.symbol)) is not None:
                last = float(found[0].close[found[1][-1]])
                out[ran.trend.plan.name, x.info.symbol] = (None, last)
        return out
    for r in ran.sleeves:
        found = minutes(r.info.symbol)
        if found is None:
            continue
        frame, today = found
        order = r.traded.result.waiting
        due = next_open(int(r.closes[-1]))
        at = today[frame.time[today] >= due]
        market = order is not None and order.price is None and len(at) > 0
        out[r.frozen.name, r.info.symbol] = (
            (float(frame.open[at[0]]) if market else None),
            float(frame.close[today[-1]]),
        )
    return out


def _positions(
    held: list[PositionOut], pending: list[LivePending], marks: Marks, xt: float
) -> tuple[list[LivePosition], float]:
    """The positions at their marks (one a close has filled: at its fill), and the shekels the
    marks add to the last run's equity."""
    out: list[LivePosition] = []
    gain = 0.0
    fills = {(p.strategy, p.symbol): p.filled for p in pending if p.filled is not None}
    for p in held:
        sign = 1 if p.side == "long" else -1
        newest = marks.get((p.strategy, p.symbol), _NONE)[1]
        price = fills.get((p.strategy, p.symbol)) or (None if np.isnan(newest) else newest)
        at = p.price if price is None else price
        gain += sign * p.units * (at - p.price) * xt
        profit = sign * p.units * (at - p.entry_price) * xt
        out.append(LivePosition(**p.model_dump(), mark=price, profit=profit))
    return out, gain


def _control(
    desk: Desk,
    agent_id: str,
    kind: Literal["pause", "resume", "retire", "rule"],
    now: datetime,
    detail: dict[str, object] | None = None,
) -> None:
    _, definition, _, rows, _, _ = _account(desk, agent_id)
    status = status_of(rows)
    if kind == "rule" and rule_since(definition, rows) is not None:
        raise AccountStateError("The account has its stop rule: it stays as it was set")
    allowed = {"pause": "live", "resume": "paused"}.get(kind)
    if status == "retired" or (allowed is not None and status != allowed):
        verb = "take a stop rule" if kind == "rule" else kind
        raise AccountStateError(f"The account is {status}: it cannot {verb}")
    if kind == "retire":  # its last number: sold at this moment
        with contextlib.suppress(TooFewBarsError, AgentStartedError):
            advance(desk, agent_id, None, now)
        rows = desk.journal.rows(agent_id)
    row = JournalRow(
        kind=kind,
        known_at=cursor_now(definition.profile, now),
        wall=now.astimezone(UTC).isoformat(timespec="seconds"),
        detail=detail,
    )
    desk.journal.append(agent_id, [row], len(rows))


def _controlled(kind: Literal["pause", "resume", "rule"], doc: str) -> None:
    def endpoint(
        agent_id: DocumentName,
        desk: Annotated[Desk, Depends(get_desk)],
        macro: Annotated[MacroService, Depends(get_macro_service)],
        now: Annotated[datetime, Depends(clock)],
    ) -> PaperAccountOut:
        _control(desk, agent_id, kind, now)
        return _summary(desk, agent_id, _series(macro), now)

    endpoint.__doc__ = doc
    endpoint.__name__ = f"{kind}_account"
    router.post(f"/accounts/{{agent_id}}/{kind}", response_model=PaperAccountOut)(endpoint)


_controlled("pause", "No new entry from now; the exits go on (a journal row).")
_controlled("resume", "Entries again from the next close (a journal row).")
_controlled("rule", "The stop rule from now on (BT4), dated in the journal; it stays.")


@router.post("/accounts/{agent_id}/retire", response_model=PaperAccountOut)
def retire_account(
    agent_id: DocumentName,
    body: RetireIn,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    now: Annotated[datetime, Depends(clock)],
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
) -> PaperAccountOut:
    """Sold at this moment and stopped for good; it stays in the history with why (BT4), and its
    rule in the failure log."""
    _control(desk, agent_id, "retire", now, {"reason": body.reason})
    out = _summary(desk, agent_id, _series(macro), now)
    at = now.isoformat(timespec="seconds")
    rule = rule_of(desk, store, out)
    seen = rule.model_copy(update={"stage": "paper", "why": body.reason, "at": at})
    failures.keep(store, [seen])
    return out


def rule_of(desk: Desk, store: DocumentStore, account: PaperAccountOut) -> failures.Seen:
    """The rule an account runs, as the failure log knows it: its board's row; the account itself
    when it has several models, or one saved without its row."""
    if account.trend is not None:
        t = account.trend
        return _rule(PORTFOLIO, t.way, WAYS[t.way], account.side, t.role)
    if len(account.models) == 1:
        found = desk.strategies.get(account.model)
        data = None if found is None else model_of(account.model, found[1])
        rule = None if data is None else rule_of_model(store, account.profile, account.model, data)
        if rule is not None:
            return rule
    return _rule("account", account.id, account.name, account.side, None)


def rule_of_model(
    store: DocumentStore, profile: ProfileId, name: str, data: SavedModel
) -> failures.Seen | None:
    """The board's row a saved model comes from (None: saved before its row was kept)."""
    if data.walk is None or data.evidence is None:
        return None
    family, side = data.walk.family, data.evidence.side
    named = next((f.name for f in families(store, profile) if f.id == family), name)
    return _rule(profile, f"{family}:{side}", named, side, data.evidence.role)


def _rule(board: str, row: str, name: str, side: str, role: Role | None) -> failures.Seen:
    key = failures.key_of(board, row, role)
    return failures.Seen(key=key, board=board, name=name, side=side, role=role, at="", tried=0)


@dataclass(frozen=True, slots=True)
class BookPosition:
    """A position an account holds at its last run (DT5): its units in the account, its engine
    stop (None: the model has none) and its entry's bar."""

    symbol: str
    side: int
    units: float
    entry_price: float
    stop: float | None
    entry_time: int
    price: float


@dataclass(frozen=True, slots=True)
class BookClosed:
    """A trade the account closed in its last days (DT5): it counts in the day's trades, its
    loss in the day's risk."""

    symbol: str
    side: int
    entry_price: float
    entry_time: int
    loss: float  # its realised loss in the account's dollars (0 for a gain)


@dataclass(frozen=True, slots=True)
class Book:
    """An account as sizing reads it (DT4, DT5, ADR 0126): dollars at its last run, read only."""

    name: str
    equity: float
    cash: float
    positions: list[BookPosition]
    closed: list[BookClosed]


RECENT_S = 4 * 86_400  # the closed trades a book keeps: today's, wherever its calendar


def account_book(desk: Desk, agent_id: str) -> Book | None:
    """The account's dollars and positions at its last run (nothing written); None before its
    first run or once retired."""
    name, definition, _, rows, frozen, started = _account(desk, agent_id)
    runs = [r for r in rows if r.kind == "run"]
    if not runs or runs[-1].known_at is None or retired_at(rows) is not None:
        return None
    ran = run_agent(
        definition,
        frozen,
        runs[-1].known_at,
        True,
        desk.service,
        desk.files,
        desk.profiles,
        pauses(rows),
        killed_at(rows),
        started.spreads,
        started.firsts,
    )
    equity = float(ran.account.equity[-1])
    held: list[BookPosition] = []
    closed: list[BookClosed] = []
    if ran.trend is not None:
        held = [
            BookPosition(x.info.symbol, 1, x.units, x.basis, None, x.since, x.price)
            for x in ran.trend.legs
            if x.since is not None
        ]
        worth = sum(x.units * x.price for x in held)
        return Book(name, equity, ran.trend.worth - worth, held, closed)
    for i, r in enumerate(ran.sleeves):
        result, scale = r.traded.result, float(ran.account.scale[i][-1])
        since = int(r.frame.time[-1]) - RECENT_S
        done = result.trades[:-1] if result.open_at_end else result.trades
        # shortcut: a closed trade's pnl at the sleeve's last scale; exact enough for one day.
        closed += [
            BookClosed(r.info.symbol, t.side, t.entry_price, int(r.frame.time[t.entry_index]),
                       max(-t.pnl * scale, 0.0))
            for t in done
            if int(r.frame.time[t.entry_index]) >= since
        ]  # fmt: skip
        position = result.held
        if position is None or scale <= 0:
            continue
        held.append(
            BookPosition(
                symbol=r.info.symbol,
                side=position.side,
                units=position.units * scale,
                entry_price=position.entry_price,
                stop=position.stop,
                entry_time=int(r.frame.time[position.entry_index]),
                price=float(r.frame.close[-1]),
            )
        )
    return Book(name, equity, equity - float(ran.account.values.sum()), held, closed)
