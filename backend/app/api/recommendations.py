"""``/api/recommendations`` - a profile's board: what its saved model would do now, as order
tickets (AG1b, ADR 0089; ``app.agent.recommend``).

Paper only (CLAUDE.md §10): a board is a model's output, not financial advice, and nothing here
sends an order anywhere. A board reads one of the profile's saved models (the newest unless
asked), only on the symbols that model was walked forward on, on the profile's decision bars
closed by the cursor: now, or the end of a past day (``as_of``: the board as it would have been;
a bar within the model's data is marked in-sample). A model that does not beat buy-and-hold has no
ticket: its board says so and shows the evidence. The five first tickets are the board
(``recommend.ranked``); the symbols with nothing to do are counted.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, TypeAdapter

from app.agent.definition import Frozen
from app.agent.recommend import TOP, Ticket, ranked, ticket_of
from app.agent.runner import cursor_of, run_sleeve
from app.api.agents import clock
from app.api.backtest import BacktestSettings
from app.api.deps import (
    get_bar_service,
    get_python_strategies,
    get_spread_profiles,
    get_strategies,
)
from app.api.ideas import why
from app.api.leaderboard import NO_EDGE, saved_models
from app.api.strategies import Evidence, SavedModel, StrategyNotFoundError, model_of
from app.backtest.families import Side, side_of
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.python_loader import PythonStrategies
from app.backtest.strategy import RulesStrategy, Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.errors import ChartLabError
from app.models.bars import Interval
from app.storage.documents import DocumentStore

router = APIRouter(tags=["recommendations"])

_STRATEGY: TypeAdapter[Strategy] = TypeAdapter(Strategy)
#: A sleeve trades from its symbol's first bar: what the model would hold today.
_FIRST = date(1970, 1, 1)


class ModelChoice(BaseModel):
    name: str
    edge: bool = Field(description="False: it does not beat buy-and-hold (no ticket)")
    side: Side = Field(description="The side its rules trade (AG2)")


class BoardOut(BaseModel):
    profile: ProfileId
    interval: Interval = Field(description="The profile's decision bars")
    models: list[ModelChoice] = Field(description="The profile's saved models, the newest first")
    model: str | None = Field(description="The one read; null: the profile has none saved")
    edge: bool | None = Field(description="False: no ticket, only the evidence")
    strategy: RulesStrategy | None = Field(description="The model: its rules, exits and sizing")
    data_until: date | None = Field(description="The last day of the data it was chosen on")
    evidence: Evidence | None = Field(description="Null: saved before AG1b")
    capital: float = Field(description="Each ticket is sized on a fifth of it")
    cursor: int = Field(description="UTC epoch s: the bars closed by it are read")
    tickets: list[Ticket] = Field(description="At most five, in the board's order")
    more: int = Field(description="Tickets beyond the five")
    quiet: int = Field(description="Symbols with nothing to do: flat, no order")
    skipped: dict[str, str] = Field(description="Symbols that could not be read, and why")


def _read(strategies: DocumentStore, name: str) -> tuple[RulesStrategy, SavedModel] | None:
    """A saved model's rules and data; None when its name no longer holds a rules model."""
    found = strategies.get(name)
    document = None if found is None else found[1]
    data = None if document is None else model_of(name, document)
    if document is None or data is None:
        return None
    strategy = _STRATEGY.validate_python(document["strategy"])
    return (strategy, data) if isinstance(strategy, RulesStrategy) else None


def models_of(
    strategies: DocumentStore, profile: ProfileId
) -> dict[str, tuple[RulesStrategy, SavedModel]]:
    """The profile's saved models, newest first; a name whose rules were saved over (no data) or
    are Python's is not a model."""
    return {n: m for _, n in saved_models(strategies, profile) if (m := _read(strategies, n))}


def choices(models: dict[str, tuple[RulesStrategy, SavedModel]]) -> list[ModelChoice]:
    return [
        ModelChoice(name=n, edge=not n.endswith(NO_EDGE), side=side_of(m[0]))
        for n, m in models.items()
    ]


@router.get("/recommendations/{profile}", response_model=BoardOut)
def get_recommendations(
    profile: ProfileId,
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    now: Annotated[datetime, Depends(clock)],
    model: Annotated[str | None, Query(description="A saved model; null: the newest")] = None,
    capital: Annotated[float, Query(gt=0, le=1e12)] = 100_000,
    as_of: Annotated[
        date | None, Query(description="A past day (all of it); null: the last closed bar now")
    ] = None,
) -> BoardOut:
    """The profile's board (module docstring)."""
    models = models_of(strategies, profile)
    names = list(models)
    name = model or (names[0] if names else None)
    board = BoardOut(
        profile=profile,
        interval=PROFILES[profile].decision_intervals[0],
        models=choices(models),
        model=name,
        edge=None,
        strategy=None,
        data_until=None,
        evidence=None,
        capital=capital,
        cursor=int(now.timestamp()) if as_of is None else cursor_of(as_of),
        tickets=[],
        more=0,
        quiet=0,
        skipped={},
    )
    if name is None:
        return board
    if name not in models:
        label = PROFILES[profile].label
        raise StrategyNotFoundError(f"{name!r} is not a saved model of the {label} profile")
    strategy, data = models[name]
    board = board.model_copy(
        update={
            "edge": not name.endswith(NO_EDGE),
            "strategy": strategy,
            "data_until": data.data_until,
            "evidence": data.evidence,
        }
    )
    if not board.edge:
        return board
    frozen = Frozen(name=name, strategy=strategy, data_until=data.data_until)
    account = _FIRST, BacktestSettings(capital=capital / TOP)
    by_symbol = {} if data.evidence is None else {s.symbol: s for s in data.evidence.symbols}
    deps = service, files, profiles
    tickets: list[Ticket] = []
    quiet, skipped = 0, dict[str, str]()
    for symbol in data.symbols:
        try:
            run = run_sleeve(frozen, symbol, None, account, board.cursor, as_of is None, deps)
            ticket = None if run is None else ticket_of(run, by_symbol.get(run.info.symbol))
        except (ChartLabError, ValueError) as e:
            skipped[symbol] = why(e)
            continue
        if run is None:
            skipped[symbol] = "No bar had closed yet"
            continue
        if ticket is None:
            quiet += 1
        else:
            tickets.append(ticket)
    tickets = ranked(tickets)
    return board.model_copy(
        update={
            "tickets": tickets[:TOP],
            "more": max(len(tickets) - TOP, 0),
            "quiet": quiet,
            "skipped": skipped,
        }
    )
