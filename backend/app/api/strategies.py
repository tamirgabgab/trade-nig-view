"""``/api/strategies`` - trader profiles, saved strategies, Python strategy files and signals (B0).

The engine that turns signals into trades is B1; here a strategy only says, per bar, where it
would enter and leave (long and short), shown as markers on the chart.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from http import HTTPStatus
from typing import Annotated, Any, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field, TypeAdapter

from app.api.deps import get_bar_service, get_python_strategies, get_running, get_strategies
from app.backtest.account import AgainstHolding, Role
from app.backtest.examples import EXAMPLES
from app.backtest.passport import Passport
from app.backtest.profiles import PROFILES, TraderProfile
from app.backtest.python_loader import MODULE, PythonStrategies, python_signals
from app.backtest.research import last_days
from app.backtest.signals import IndicatorSource, Signals, bar_days, rule_signals
from app.backtest.strategy import PythonStrategy, RulesStrategy, Strategy
from app.data.bar_service import ALL_BARS, BarService, BarsResult
from app.errors import ChartLabError
from app.indicators.registry import ParamValue
from app.models.bars import SECONDS_PER_DAY, IntArray, Interval, ts_to_iso_dates
from app.models.layouts import DocumentName
from app.models.settings import HISTORY_BARS, HISTORY_BARS_RANGE
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

router = APIRouter(tags=["strategies"])

#: Bars loaded per interval: the whole history, so a bar's signal does not depend on where a window
#: would start (warm-up). 250,000 bars hold a century of days and Alpaca's 5m bars since 2016 (about
#: 19,700 a year, so to mid-2028; then the newest 250,000); the cap bounds a leaderboard's memory
#: (V1a-1, ADR 0053).
HISTORY_LIMIT = HISTORY_BARS
#: A run's own limit, Settings > Storage's (DEF5, ADR 0129); null: 250,000, a run saved before.
HistoryLimit = Annotated[
    int | None,
    Field(
        ge=HISTORY_BARS_RANGE[0],
        le=HISTORY_BARS_RANGE[1],
        description="The newest decision bars a run sees; null: 250,000 (a run saved before)",
    ),
]
_STRATEGY: TypeAdapter[RulesStrategy | PythonStrategy] = TypeAdapter(Strategy)
_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere: reload (problem+json)"}
}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No strategy with this name (problem+json)"}
}


class StrategyNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "strategy_not_found"


class ModelInUseError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "model_in_use"


class InvalidStrategyError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_strategy"


class StrategySummary(BaseModel):
    name: str
    revision: int
    updated_at: str
    kind: str
    profile: str
    model: bool = Field(
        default=False, description="Saved from a leaderboard (a model), not written by hand"
    )


class SymbolEvidence(BaseModel):
    """A saved model's result on one symbol, as its leaderboard row had it."""

    symbol: str
    deflated_sharpe: float | None = Field(description="Out of sample, among `trials`")
    trials: int
    beat: bool | None = Field(description="Out of sample: its net annual return above holding")
    track_bars: int | None = Field(description="Its out-of-sample record, in bars")
    min_track_bars: float | None = Field(
        description="MinTRL: the bars its Sharpe needs to stand above its trials' best at 95%; "
        "null: no record is long enough (the Sharpe is not above it)"
    )
    bars_per_year: float | None
    holdout_return: float | None = Field(description="Its net annual return on the holdout")
    holdout_hold_return: float | None = Field(description="Buy-and-hold's, over the same bars")
    survives: bool | None = Field(
        default=None,
        description="Survived its family on this symbol (StepM against buy-and-hold, QB3); "
        "null: not tested (saved before QB3, or its run had not finished)",
    )


class Evidence(BaseModel):
    """What the leaderboard knew of a model when it was saved (AG1b)."""

    family: str
    side: str
    median_dsr: float | None
    beat: int = Field(description="Symbols that beat buy-and-hold out of sample")
    scored: int
    trades: int = Field(description="Out-of-sample trades, over the symbols")
    holdout_beat: int = Field(description="Symbols that beat buy-and-hold on the holdout")
    holdout_symbols: int
    symbols: list[SymbolEvidence]
    role: Role | None = Field(
        default=None,
        description="What it was chosen for (BT1): beat the index, or cut risk; null: a run "
        "before roles, judged by the symbols it beat",
    )
    account: AgainstHolding | None = Field(
        default=None, description="Its symbols on one account, out of sample (BT1)"
    )
    holdout_account: AgainstHolding | None = Field(
        default=None, description="The same on the holdout"
    )
    passport: Passport | None = Field(
        default=None, description="Its robustness tests (BT3); null: they were not run"
    )


class WalkOf(BaseModel):
    """How a model's family was walked (AG5): what its record's walk again needs."""

    family: str = Field(description="The family's id")
    symbols: list[str] = Field(description="The run's symbols, as they loaded")
    config: dict[str, object] = Field(description="The leaderboard run's config")
    holdout: int = Field(description="The holdout's first moment (UTC epoch s)")


class SavedModel(BaseModel):
    """Where a leaderboard model comes from (AG0, ADR 0086): the data it was chosen on."""

    data_until: date = Field(
        description="The last day of the data the model was chosen and checked on: a window up "
        "to it is in-sample"
    )
    symbols: list[str] = Field(
        default_factory=list[str],
        description="The symbols it was walked forward on (empty: saved before AG0)",
    )
    holdout_from: date | None = Field(default=None, description="Its holdout's first day")
    evidence: Evidence | None = Field(
        default=None, description="Its leaderboard row's results (null: saved before AG1b)"
    )
    walk: WalkOf | None = Field(
        default=None, description="How its family was walked (null: saved before AG5)"
    )


class StrategyDocument(BaseModel):
    name: str
    revision: int
    updated_at: str
    strategy: Strategy
    model: SavedModel | None = Field(
        default=None, description="A leaderboard model's data; null for a strategy of the user's"
    )


class StrategyUpdate(BaseModel):
    revision: int = Field(ge=0, description="Revision the client last read; 0 = create")
    strategy: Strategy


class StrategyExample(BaseModel):
    name: str
    strategy: Strategy


class PythonParam(BaseModel):
    name: str
    type: str
    default: ParamValue
    label: str
    min: float | None
    max: float | None


class PythonFile(BaseModel):
    module: str = Field(description="File stem in strategies/")
    description: str
    params: list[PythonParam]
    error: str | None = Field(description="Why the file cannot be used (import or SPEC error)")
    builtin: bool = Field(
        default=False,
        description="A built-in rule (DT6, app/setups): read only, not in strategies/",
    )


class PythonSave(BaseModel):
    module: str = Field(pattern=MODULE, description="File stem: strategies/<module>.py")
    code: Annotated[str, Field(min_length=1, max_length=200_000)]
    confirmed: Literal[True] = Field(
        description="The user read the code: it runs inside the app without a sandbox"
    )


class StrategyCatalog(BaseModel):
    saved: list[StrategySummary] = Field(description="Newest first")
    examples: list[StrategyExample]
    python: list[PythonFile]


class SignalsRequest(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    strategy: Strategy
    interval: Interval | None = Field(
        default=None, description="A decision interval of the profile; null = its default"
    )
    until: date | None = Field(default=None, description="Replay cursor (inclusive)")
    history_limit: HistoryLimit = None


Times = list[str] | list[int]


class SignalsResponse(BaseModel):
    symbol: str
    interval: Interval
    bars: int = Field(description="Decision bars evaluated (the whole history up to `until`)")
    long_entry: Times = Field(description="Bar times, as in /api/bars")
    long_exit: Times
    short_entry: Times
    short_exit: Times
    conflict: Times = Field(description="Both entries fire: the engine settles it (ADR 0036)")


#: A model saved before AG0 states its data's last day only in its description (ADR 0050).
_SAVED_NAME = re.compile(r"^.+ — v\d+")
_DATA_TO = re.compile(r"Data to (\d{4}-\d{2}-\d{2})\.")


def model_of(name: str, document: Document) -> SavedModel | None:
    """The saved model's data (its ``model`` block, or the description of one saved earlier);
    None for a strategy of the user's."""
    if "model" in document:  # null: other rules were saved under a model's name
        block = document["model"]
        return None if block is None else SavedModel.model_validate(block)
    found = _DATA_TO.search(_field(document, "description")) if _SAVED_NAME.match(name) else None
    return None if found is None else SavedModel(data_until=date.fromisoformat(found.group(1)))


def _field(document: Document, key: str) -> str:
    strategy = document.get("strategy")
    return (
        str(cast("dict[str, object]", strategy).get(key, "")) if isinstance(strategy, dict) else ""
    )


@router.get("/strategy-profiles", response_model=list[TraderProfile])
def list_profiles() -> list[TraderProfile]:
    """The four trader profiles."""
    return list(PROFILES.values())


@router.get("/strategies", response_model=StrategyCatalog)
def strategy_catalog(
    store: Annotated[DocumentStore, Depends(get_strategies)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
) -> StrategyCatalog:
    """Saved strategies (without their rules), the built-in examples and the Python files."""
    saved = [
        StrategySummary(
            name=name,
            revision=revision,
            updated_at=updated_at,
            kind=_field(doc, "kind"),
            profile=_field(doc, "profile"),
            model=isinstance(doc.get("model"), dict),
        )
        for name, revision, updated_at, doc in store.list()
    ]
    python: list[PythonFile] = []
    for name in files.names():
        try:
            m = files.load(name)
        except ChartLabError as e:
            python.append(
                PythonFile(
                    module=name,
                    description="",
                    params=[],
                    error=e.detail,
                    builtin=files.is_builtin(name),
                )
            )
            continue
        params = [
            PythonParam(
                name=p.name, type=p.type, default=p.default, label=p.label, min=p.min, max=p.max
            )
            for p in m.params
        ]
        python.append(
            PythonFile(
                module=name,
                description=m.description
                + (
                    f" Built in: your strategies/{name}.py is hidden by it, rename that file."
                    if files.shadowed(name)
                    else ""
                ),
                params=params,
                error=None,
                builtin=files.is_builtin(name),
            )
        )
    return StrategyCatalog(
        saved=saved,
        examples=[StrategyExample(name=n, strategy=s) for n, s in EXAMPLES.items()],
        python=python,
    )


@router.get("/strategies/{name}", response_model=StrategyDocument, responses=_NOT_FOUND)
def get_strategy(
    name: DocumentName, store: Annotated[DocumentStore, Depends(get_strategies)]
) -> StrategyDocument:
    found = store.get(name)
    if found is None:
        raise StrategyNotFoundError(f"No strategy named {name!r}")
    revision, document, updated_at = found
    return StrategyDocument(
        name=name,
        revision=revision,
        updated_at=updated_at,
        strategy=_STRATEGY.validate_python(document["strategy"]),
        model=model_of(name, document),
    )


@router.put("/strategies/{name}", response_model=StrategyDocument, responses=_CONFLICT)
def put_strategy(
    name: DocumentName,
    body: StrategyUpdate,
    store: Annotated[DocumentStore, Depends(get_strategies)],
    running: Annotated[Callable[[str], str | None], Depends(get_running)],
) -> StrategyDocument:
    """Create (``revision`` 0) or replace a strategy; a stale ``revision`` is a 409. A saved
    model keeps its data while only its description changes: other rules are another model, and
    are refused while an account trades the first."""
    document: Document = {
        "schema_version": SCHEMA_VERSION,
        "strategy": body.strategy.model_dump(mode="json"),
    }
    found = store.get(name)
    model = None if found is None else model_of(name, found[1])
    if model is not None and found is not None and _rules(found[1]) != _rules(document):
        _free(name, running)
        model = None
    document["model"] = None if model is None else model.model_dump(mode="json")
    revision, updated_at = store.put(name, body.revision, document)
    return StrategyDocument(
        name=name, revision=revision, updated_at=updated_at, strategy=body.strategy, model=model
    )


def _free(name: str, running: Callable[[str], str | None]) -> None:
    """No account not retired trades ``name``: its band and its stop rule read the model (BT6)."""
    account = running(name)
    if account is not None:
        raise ModelInUseError(f"{account} trades {name}: retire the account first")


def _rules(document: Document) -> Strategy:
    """A stored strategy without its description (read again: a field added since has its
    default)."""
    strategy = _STRATEGY.validate_python(document["strategy"])
    return strategy.model_copy(update={"description": ""})


@router.delete(
    "/strategies/{name}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_strategy(
    name: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_strategies)],
    running: Annotated[Callable[[str], str | None], Depends(get_running)],
) -> None:
    _free(name, running)
    store.delete(name, revision)


@router.post(
    "/strategies/python",
    status_code=HTTPStatus.CREATED,
    response_class=Response,
    responses={409: {"description": "The file exists (problem+json)"}},
)
def save_python(
    body: PythonSave, files: Annotated[PythonStrategies, Depends(get_python_strategies)]
) -> None:
    """Save a proposed Python strategy as a new file (never replaces one); it is not run here."""
    files.save(body.module, body.code)


@dataclass(frozen=True, slots=True, eq=False)
class Evaluated:
    """A strategy's signals on a symbol's decision bars (the whole history up to ``until``)."""

    bars: BarsResult
    interval: Interval
    profile: TraderProfile
    signals: Signals
    source: IndicatorSource  # reused by a research's variations (C2): its context bars are kept


def signals_of(strategy: Strategy, source: IndicatorSource, files: PythonStrategies) -> Signals:
    """A rules strategy's or a Python file's signals on ``source``'s decision bars."""
    if isinstance(strategy, RulesStrategy):
        return rule_signals(strategy, source)
    return python_signals(files.load(strategy.module), strategy.params, source)


def source_of(
    symbol: str,
    profile: TraderProfile,
    interval: Interval | None,
    until: date | None,
    service: BarService,
    limit: int = HISTORY_LIMIT,
    firsts: dict[str, int] | None = None,
) -> tuple[BarsResult, IndicatorSource]:
    """``profile``'s newest ``limit`` decision bars of ``symbol`` (``interval``, null: the
    profile's first) up to ``until``, and the indicator source on them. ``firsts``: an agent's
    series, each (``"SYMBOL interval"``) from its first bar's time on, whatever its count; a
    series not in it yet is read by ``limit`` and added."""
    interval = interval or profile.decision_intervals[0]
    if interval not in profile.decision_intervals:
        allowed = ", ".join(profile.decision_intervals)
        raise InvalidStrategyError(
            f"{interval} is not a decision interval of the {profile.label} profile ({allowed})"
        )
    # A rules strategy's context intervals are the profile's (validated), each longer than or equal
    # to its decision intervals (tested); an equal one is the decision bars (1M context, 1M bars).
    context = profile.context_for(interval)

    def bars(name: str, iv: Interval) -> BarsResult:
        if firsts is None:
            return service.get_bars(name, iv, until=until, limit=limit)
        key = f"{service.resolve(name).symbol} {iv}"
        read = service.get_bars(name, iv, until=until, limit=ALL_BARS if key in firsts else limit)
        if key not in firsts:
            if len(read.frame):
                firsts[key] = int(read.frame.time[0])
            return read
        at = int(np.searchsorted(read.frame.time, firsts[key]))
        return replace(read, frame=read.frame.take(slice(at, None)))

    result = bars(symbol, interval)
    return result, IndicatorSource(
        result.frame,
        interval,
        lambda iv: bars(symbol, iv).frame,
        context,
        result.symbol,
        lambda other, iv: bars(other, iv).frame,
    )


def row_days(ev: Evaluated, until: date | None, service: BarService) -> IntArray:
    """The day of each decision bar a year or month row counts it in: ``bar_days``, but a week's
    last trading day (its daily bars, V1a-11); a month's first and last days share a month."""
    days = bar_days(ev.bars.frame, ev.interval)
    if ev.interval is not Interval.W1:
        return days
    daily = service.get_bars(ev.bars.symbol.symbol, Interval.D1, until=until, limit=HISTORY_LIMIT)
    return last_days(days, daily.frame.time // SECONDS_PER_DAY)


def evaluate(body: SignalsRequest, service: BarService, files: PythonStrategies) -> Evaluated:
    """The signals of ``body.strategy`` on ``body.symbol`` (shared with ``/backtest``)."""
    profile = PROFILES[body.strategy.profile]
    limit = body.history_limit or HISTORY_LIMIT
    bars, source = source_of(body.symbol, profile, body.interval, body.until, service, limit)
    signals = signals_of(body.strategy, source, files)
    return Evaluated(bars, source.interval, profile, signals, source)


def bar_index(times: IntArray, time: date | int) -> int:
    """The last bar at or before ``time`` (as ``/api/bars`` gives times: a day or epoch seconds);
    -1: none."""
    ts = time if isinstance(time, int) else (time - date(1970, 1, 1)).days * 86_400
    return int(np.searchsorted(times, ts, side="right")) - 1


def bar_times(times: IntArray, interval: Interval) -> Times:
    """Bar times as ``/api/bars`` gives them ('YYYY-MM-DD' daily and longer, epoch intraday)."""
    return [int(t) for t in times] if interval.is_intraday else ts_to_iso_dates(times)


@router.post("/strategies/signals", response_model=SignalsResponse)
def strategy_signals(
    body: SignalsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
) -> SignalsResponse:
    """Where the strategy enters and leaves, long and short, on the symbol's decision bars."""
    ev = evaluate(body, service, files)
    frame = ev.bars.frame

    def times(name: str) -> Times:
        return bar_times(frame.time[getattr(ev.signals, name)], ev.interval)

    return SignalsResponse(
        symbol=ev.bars.symbol.symbol,
        interval=ev.interval,
        bars=len(frame),
        long_entry=times("long_entry"),
        long_exit=times("long_exit"),
        short_entry=times("short_entry"),
        short_exit=times("short_exit"),
        conflict=times("conflict"),
    )
