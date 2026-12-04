"""``/api/agents/{id}/evaluation`` and ``/api/recommendations/{profile}/calibration``: honest
evaluation (AG5, ADR 0095; ``app.agent.evaluate``).

Paper only (CLAUDE.md §10). Nothing here writes: a live account's or a forward paper agent's
record at its last run (as ``GET /agents/{id}/run`` shows it) against its models' records, in the
account's shekels or the agent's dollars. A replay has no forward record. The board's line is the
forecast's P(up) on its model's symbols against what followed, since the profile's live account
started (none: before it only).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, time
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, ValidationError

from app.agent.accounts import rates_at, status_of
from app.agent.definition import AgentDefinition, digest
from app.agent.evaluate import (
    BandOut,
    CalibrationOut,
    Candidate,
    EvaluationOut,
    band_of,
    calibration_out,
    evaluate,
    outcomes,
)
from app.agent.record import RecordState
from app.agent.runner import AgentRun, run_agent
from app.api.agents import (
    AgentNotStartedError,
    Desk,
    InvalidAgentError,
    _controls,  # pyright: ignore[reportPrivateUsage]
    _get,  # pyright: ignore[reportPrivateUsage]
    _verify,  # pyright: ignore[reportPrivateUsage]
    clock,
    get_desk,
    started_of,
)
from app.api.deps import get_macro_service, get_practice
from app.api.practice import Session
from app.api.recommendations import models_of
from app.api.strategies import StrategyNotFoundError, source_of
from app.backtest.families import FORECAST
from app.backtest.metrics import Metrics
from app.backtest.profiles import PROFILES, ProfileId
from app.errors import ChartLabError
from app.macro.service import MacroService
from app.models.bars import FloatArray
from app.models.layouts import DocumentName
from app.storage.documents import DocumentStore

router = APIRouter(tags=["evaluation"])


def forward_of(desk: Desk, agent_id: str) -> tuple[AgentDefinition, AgentRun]:
    """``agent_id`` run to its last run's cursor on the bars as they are now (``agent_view``'s)."""
    _, document = _get(desk.store, agent_id)
    started = started_of(document)
    rows = desk.journal.rows(agent_id)
    last = max((r.known_at or 0 for r in rows if r.kind == "run"), default=None)
    if started is None or last is None:
        raise AgentNotStartedError("This agent has not run yet: run it first")
    definition = AgentDefinition.model_validate(document["definition"])
    if definition.mode != "forward":
        raise InvalidAgentError("A replay has no forward record: its band is its backtest")
    _verify(
        digest(definition, started.strategies), started.hash, rows, started.strategies, desk.files
    )
    ran = run_agent(
        definition,
        started.strategies,
        last,
        True,
        desk.service,
        desk.files,
        desk.profiles,
        *_controls(definition, rows),
    )
    return definition, ran


def _rates(definition: AgentDefinition, ran: AgentRun, macro: MacroService) -> FloatArray | None:
    """The shekels a dollar at each point of an account's curve; None: an agent's dollars."""
    shekels = definition.account
    if shekels is None:
        return None
    times = ran.account.times.astype(np.int64)
    try:
        series = macro.get("usd_ils_boi").data
    except ChartLabError:  # no rate yet: its start's
        return np.full(len(times), shekels.rate)
    return rates_at(series, times, shekels.rate)


def _candidates(desk: Desk, agent_id: str) -> list[Candidate]:
    """The other forward records: accounts (any status) and forward paper agents, newest first."""
    out: list[Candidate] = []
    for other, _, _, document in sorted(desk.store.list(), key=lambda r: r[0], reverse=True):
        definition = AgentDefinition.model_validate(document["definition"])
        if other != agent_id and definition.mode == "forward" and started_of(document) is not None:
            out.append(Candidate(id=other, name=str(document["name"])))
    return out


def _practice(store: DocumentStore) -> list[tuple[str, str, Metrics, Metrics, Metrics]]:
    """Each kept practice session's (symbol, interval, you, the strategy, buy-and-hold)."""
    out: list[tuple[str, str, Metrics, Metrics, Metrics]] = []
    for _, _, _, document in store.list():
        try:
            s = Session.model_validate(document)
        except ValidationError:
            continue
        request = s.request
        interval = request.interval or PROFILES[request.strategy.profile].decision_intervals[0]
        out.append((request.symbol, interval, s.you, s.strategy, s.buy_and_hold))
    return out


def _records(desk: Desk) -> Callable[[str], RecordState]:
    if desk.records is None:
        return lambda _: RecordState(status="failed", note="No records here")
    return desk.records.get


@router.get(
    "/agents/{agent_id}/evaluation",
    response_model=EvaluationOut,
    responses={
        409: {"description": "Not started yet (problem+json)"},
        422: {"description": "A replay, or no such record to compare with (problem+json)"},
    },
)
def agent_evaluation(
    agent_id: DocumentName,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    practice: Annotated[DocumentStore, Depends(get_practice)],
    now: Annotated[datetime, Depends(clock)],
    compare: Annotated[
        str | None, Query(description="Another forward record's id, compared over common sessions")
    ] = None,
) -> EvaluationOut:
    """A live account's or a forward paper agent's record against its models' (module
    docstring)."""
    definition, ran = forward_of(desk, agent_id)
    candidates = _candidates(desk, agent_id)
    other = None
    if compare is not None:
        who = next((c for c in candidates if c.id == compare), None)
        if who is None:
            raise InvalidAgentError(f"{compare!r} is not another forward record")
        try:
            other = (who, forward_of(desk, compare)[1])
        except ChartLabError as e:  # not run yet, or changed since it started
            other = (who, str(e))
    return evaluate(
        definition,
        ran,
        now,
        _records(desk),
        _rates(definition, ran, macro),
        _practice(practice),
        candidates,
        other,
    )


def band_state(desk: Desk, agent_id: str, now: datetime) -> BandOut:
    """Only ``agent_id``'s band (the service's daily check: its state is the same in dollars)."""
    return band_of(*forward_of(desk, agent_id), now, _records(desk), None)[0]


class BoardCalibration(BaseModel):
    model: str | None
    symbols: list[str]
    horizon: int = Field(description="Decision bars a forecast looks ahead")
    since: date | None = Field(description="The profile's live account's start; null: none")
    forward: CalibrationOut = Field(description="From ``since``")
    history: CalibrationOut = Field(description="Before it")
    skipped: dict[str, str]


def _since(desk: Desk, profile: ProfileId) -> date | None:
    """The start of the profile's newest live account (not retired)."""
    for agent_id, _, _, document in sorted(desk.store.list(), key=lambda r: r[0], reverse=True):
        definition = AgentDefinition.model_validate(document["definition"])
        if definition.account is None or definition.profile != profile:
            continue
        if started_of(document) and status_of(desk.journal.rows(agent_id)) != "retired":
            return definition.start
    return None


@router.get("/recommendations/{profile}/calibration", response_model=BoardCalibration)
def board_calibration(
    profile: ProfileId,
    desk: Annotated[Desk, Depends(get_desk)],
    model: Annotated[str | None, Query(description="A saved model; null: the newest")] = None,
) -> BoardCalibration:
    """The forecast's P(up) on the model's symbols against whether the close a horizon on was
    higher, from the profile's live account's start and before it (module docstring)."""
    models = models_of(desk.strategies, profile)
    name = model or next(iter(models), None)
    params = FORECAST[profile.value]
    h = int(params["horizon"])
    since = _since(desk, profile)
    empty = calibration_out([])
    if name is None:
        return BoardCalibration(
            model=None, symbols=[], horizon=h, since=since, forward=empty, history=empty, skipped={}
        )
    if name not in models:
        label = PROFILES[profile].label
        raise StrategyNotFoundError(f"{name!r} is not a saved model of the {label} profile")
    symbols = models[name][1].symbols
    cut = None if since is None else int(datetime.combine(since, time(), UTC).timestamp())
    forward: list[tuple[FloatArray, FloatArray, int]] = []
    history: list[tuple[FloatArray, FloatArray, int]] = []
    skipped: dict[str, str] = {}
    for symbol in symbols:
        try:
            bars, source = source_of(symbol, PROFILES[profile], None, None, desk.service)
            p_up = np.asarray(source("forecast", None, params)["p_up"], dtype=np.float64)
        except (ChartLabError, ValueError) as e:
            skipped[symbol] = str(e)
            continue
        close = bars.frame.close
        at = len(close) if cut is None else int(np.searchsorted(bars.frame.time, cut))
        forward.append((*outcomes(p_up[at:], close[at:], h), h))
        history.append((*outcomes(p_up[:at], close[:at], h), h))
    return BoardCalibration(
        model=name,
        symbols=symbols,
        horizon=h,
        since=since,
        forward=calibration_out(forward),
        history=calibration_out(history),
        skipped=skipped,
    )
