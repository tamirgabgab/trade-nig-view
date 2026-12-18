"""The chat's proposals (XY10, ADR 0183): Claude proposes, the user applies.

Six tools, the chat's only (the MCP server and the read-only catalogue never list them): a
drawing, an indicator, an alert, a screen's rows, a strategy draft and a page to open. A call
checks its input with the models the screen itself uses and returns a card; it writes nothing
(``app.db`` unchanged, the catalogue's rule). The frontend applies a card on the user's Apply,
through the stores and endpoints the screen already uses.

The checks, one per kind:

- **drawing:** a closed list of types, the ``Drawing`` model (``author: "claude"``, dashed), each
  anchor on a real bar's open of the symbol and interval (LP5's rule: anchors in data space); a
  ``YYYY-MM-DD`` names a daily bar, epoch seconds the bar that time falls in;
- **indicator:** the registry (``get_spec``, ``resolve_params``: names and ranges); past twenty on
  the chart (the screen's context) it is refused;
- **alert:** price, indicator and % move rules only (no watcher, follow-up or channel: the user's
  answers 7 and 10), ``AlertIn`` and the alert service's own check of its symbol and bars;
- **screen:** ``ScreenFilters`` and the screener's ``check`` (indicators, outputs, expressions);
- **strategy:** rules only (no Python, answer 9), ``DraftRules.strategy`` (``RulesStrategy``) and
  the translate's ``check_run``;
- **page:** a view, or a learn page whose section exists;
- **research** (XY11): NT7's ``AgentRequest``; a valid one **starts** NT7's research run as a job
  (its progress and Stop on the card, its survivors proposed as watchers there). The job writes
  what every run writes (the run, its proposals, the trials and the holdout's ledger): the tool
  itself writes nothing, and a run from the chat is counted as every run is;
- **watcher** (XY11): a watcher Claude wrote outside a run, ``AlertIn`` with a ``WatcherRule``
  and the alert service's own check; marked untested (its title starts "Untested:", no
  ``ResearchLink``);
- **agent** (XY11): a variant of a paper agent: its models (saved models, on the symbols each was
  validated on) and equal or fixed weights, ``AgentDefinition`` and the agents' own check, then
  the walk-forward and holdout of both on the models' records (``app.agent.variant``); no record,
  no card (its computing starts, as the Evaluation tab starts it). A live account is never
  changed: the variant is a forward paper agent beside it (no ``account``). Paper only.

**Evidence:** each number a card rests on names the tool it came from; it is kept only when that
tool was called in the conversation and its answer holds the number (to the decimals Claude wrote),
else the card says it is not from a tool.
"""

from __future__ import annotations

import logging
import math
import re
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, Literal, Self, cast

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.agent.definition import AgentDefinition, AgentStrategy
from app.agent.record import RecordState
from app.agent.variant import NotReadyError, compare
from app.assistant.translate import DraftRules, DraftRun, check_run
from app.data.alerts import (
    AlertIn,
    IndicatorRule,
    MoveRule,
    PriceRule,
    Trigger,
    WatcherRule,
    WatchScope,
)
from app.data.universe import Universe
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.indicators.registry import resolve_params
from app.learn_links import heading_anchors
from app.models.agent import AgentRequest
from app.models.bars import Interval, date_to_ts
from app.models.drawings import Drawing, HexColor
from app.models.layouts import DocumentName, saveable_name
from app.models.screens import ScreenFilters

Json = Any
logger = logging.getLogger(__name__)
UNCHECKED = "it could not be checked inside ChartLab (see the backend's log)"
MAX_PROPOSALS = 5
#: Research runs an answer may start, and agent variants it may propose (XY11's answer 6).
MAX_RESEARCH = 1
MAX_AGENT = 3
#: Research runs the chat may start on one UTC day.
RESEARCH_A_DAY = 10
UNTESTED = "Untested: "
#: Indicators a chart holds (the frontend's ``MAX_INSTANCES``).
MAX_INDICATORS = 20
Kind = Literal[
    "drawing", "indicator", "alert", "screen", "strategy", "page", "research", "watcher", "agent"
]
State = Literal["proposed", "applied", "dismissed", "refused"]
DrawingKind = Literal[
    "horizontal_line",
    "horizontal_ray",
    "trend_line",
    "ray",
    "vertical_line",
    "rectangle",
    "fib_retracement",
]
View = Literal["chart", "markets", "research", "planner", "agents", "calendar", "screener", "board"]
#: Claude's drawings are dashed, the tool's default colour unless it names one.
CLAUDE_STYLE = {"line_color": "#2962FF", "line_width": 2, "line_style": "dashed"}

Symbol = Annotated[str, Field(min_length=1, max_length=40, description="e.g. 'AAPL'")]


class ProposalError(ValueError):
    """Why a proposal is refused, in one line (shown on its card and sent to Claude)."""


class Basis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Annotated[str, Field(min_length=1, max_length=60, description="e.g. '52-week high'")]
    value: float = Field(allow_inf_nan=False, description="As the tool's answer wrote it")
    tool: Annotated[str | None, Field(max_length=40)] = Field(
        default=None, description="The tool of this conversation whose answer holds the number"
    )


class _Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Annotated[str, Field(min_length=1, max_length=300)] = Field(
        description="Why, in one line, in the language of the user's question"
    )
    basis: Annotated[list[Basis], Field(max_length=6)] = Field(
        default_factory=list[Basis], description="The numbers it rests on, each with its tool"
    )


class AnchorIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time: int | str = Field(
        description="A bar: 'YYYY-MM-DD' (daily) or UTC epoch seconds, as the bars tool gives them"
    )
    price: float = Field(allow_inf_nan=False)


class DrawingInput(_Proposal):
    symbol: Symbol
    interval: Interval = Field(default=Interval.D1, description="The bars the anchors are on")
    type: DrawingKind
    points: Annotated[list[AnchorIn], Field(min_length=1, max_length=3)] = Field(
        description="1 point for horizontal and vertical lines, 2 for the others"
    )
    color: HexColor | None = Field(default=None, description="'#RRGGBB'; null: the default")


class IndicatorInput(_Proposal):
    id: Annotated[str, Field(min_length=1, max_length=40)] = Field(
        description="An indicator id of the chart's catalogue, e.g. 'rsi'"
    )
    params: dict[str, float | int | str | bool] = Field(
        default_factory=dict[str, float | int | str | bool],
        description="Only the parameters that differ from the defaults",
    )


class AlertInput(_Proposal):
    symbol: Symbol
    title: Annotated[str, Field(min_length=1, max_length=160)] = Field(
        description="The alert in words"
    )
    rule: PriceRule | IndicatorRule | MoveRule = Field(discriminator="kind")
    trigger: Trigger = "once"
    date: str | None = Field(default=None, description="'YYYY-MM-DD': watched that day only")


class ScreenInput(_Proposal):
    filters: ScreenFilters
    watchlist: Annotated[str | None, Field(max_length=60)] = Field(
        default=None, description="A watchlist's name; null: the trading universe"
    )


class StrategyInput(_Proposal):
    name: Annotated[str, Field(min_length=1, max_length=60)]
    rules: DraftRules
    run: DraftRun


class ResearchInput(_Proposal):
    request: AgentRequest = Field(
        description="NT7's run: the set, the side, the horizon, a goal in words (sent to Claude "
        "to narrow the space, never data), the templates, the budget"
    )


class WatcherInput(_Proposal):
    symbol: Symbol = Field(description="The symbol it is filed under (its own, with no scope)")
    title: Annotated[str, Field(min_length=1, max_length=140)] = Field(
        description="The condition in words"
    )
    filters: ScreenFilters = Field(description="Its rows, as the screen_fields tool's fields")
    interval: Interval = Interval.D1
    scope: WatchScope = Field(default_factory=WatchScope, description="Null both: its symbol")


class ModelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy: DocumentName = Field(description="A saved model's name, as the agents tool gives it")
    weight: float | None = Field(default=None, gt=0, le=100, description="Fixed weights: its %")


class AgentChangeInput(_Proposal):
    agent: DocumentName = Field(description="The paper agent's id, as the agents tool gives it")
    models: Annotated[list[ModelIn], Field(min_length=1, max_length=10)] = Field(
        description="All its models after the change"
    )
    weighting: Literal["equal", "fixed"] = "equal"


class PageInput(_Proposal):
    view: View | None = Field(default=None, description="A view of the app")
    learn: Annotated[str | None, Field(max_length=120)] = Field(
        default=None, description="A learn page or guide chapter: '<slug>' or '<slug>#<anchor>'"
    )

    @model_validator(mode="after")
    def _one(self) -> Self:
        if (self.view is None) == (self.learn is None):
            raise ValueError("give exactly one of view and learn")
        return self


_NOTE = (
    " It only shows the user a card: nothing changes until the user clicks Apply, so never say "
    "it is done. Give the numbers it rests on in basis, each with the tool of this conversation "
    "whose answer holds it."
)


@dataclass(frozen=True, slots=True)
class Spec:
    kind: Kind
    params: type[_Proposal]
    description: str

    def schema(self) -> dict[str, Any]:
        return self.params.model_json_schema()


TOOLS: dict[str, Spec] = {
    "propose_drawing": Spec(
        "drawing",
        DrawingInput,
        "Propose a level or a line on a symbol's chart (drawn dashed, marked as yours)." + _NOTE,
    ),
    "propose_indicator": Spec(
        "indicator",
        IndicatorInput,
        "Propose an indicator with its parameters on the chart (at most 20 there)." + _NOTE,
    ),
    "propose_alert": Spec(
        "alert",
        AlertInput,
        "Propose a price, indicator or % move alert; its channels stay the user's settings."
        + _NOTE,
    ),
    "propose_screen": Spec(
        "screen",
        ScreenInput,
        "Propose screener rows (as the screen_fields tool's fields) to run in the Screener."
        + _NOTE,
    ),
    "propose_strategy": Spec(
        "strategy",
        StrategyInput,
        "Propose a rules strategy (no Python) to open in the Strategy tab." + _NOTE,
    ),
    "propose_page": Spec(
        "page",
        PageInput,
        "Propose a view or a learn page to open (it changes nothing)." + _NOTE,
    ),
    "propose_research_run": Spec(
        "research",
        ResearchInput,
        "Start the research agent (NT7) to find a condition for a goal: it searches a closed "
        "space, tests the best on a holdout it never saw, and its survivors come back on the "
        "card as watcher proposals the user may apply. It runs in the background (one an "
        "answer); you learn its result with the user's next question. Use it for 'find me a "
        "condition for...'. Never describe a survivor before it is reported.",
    ),
    "propose_watcher": Spec(
        "watcher",
        WatcherInput,
        "Propose a watcher you wrote yourself (rows on closed bars): it is marked untested, as "
        "no research run tested it; prefer propose_research_run to find one." + _NOTE,
    ),
    "propose_agent_change": Spec(
        "agent",
        AgentChangeInput,
        "Propose a variant of a paper agent: its saved models and equal or fixed weights (never "
        "its limits, capital or profile). The card shows the walk-forward and holdout of both; "
        "Apply creates the variant as a new paper agent beside it (a live account is never "
        "changed). Paper only." + _NOTE,
    ),
}


class ShownBasis(BaseModel):
    label: str
    value: float
    tool: str | None = Field(description="Null: no tool of the conversation returned it")


class ChatProposal(BaseModel):
    """A card of the conversation: what Claude proposed, checked, and what became of it."""

    id: str = Field(description="Its tool call's id")
    kind: Kind
    state: State
    reason: str = Field(description="Claude's reason, in the language of the question")
    symbol: str | None = None
    basis: list[ShownBasis] = Field(default_factory=list[ShownBasis])
    body: dict[str, Any] | None = Field(
        default=None, description="What Apply sends or sets, by kind (null: refused)"
    )
    error: str | None = Field(default=None, description="Why it was refused")


@dataclass(frozen=True, slots=True)
class Checks:
    """What the checks read, from the app (in a worker thread): nothing here writes."""

    universe: Universe
    #: The bars' open times of a symbol and interval (UTC epoch seconds).
    bar_times: Callable[[str, Interval], npt.NDArray[np.int64]]
    #: The alert service's check of a new alert (its symbol and bars), not stored.
    alert: Callable[[AlertIn], None]
    #: The screener's check (``app.api.screens.check``).
    screen: Callable[[ScreenFilters], object]
    #: A learn page's Markdown, or None.
    learn: Callable[[str], str | None]
    watchlists: Callable[[], Sequence[str]]
    #: Indicators on the chart (the screen's context), or None when it is off.
    indicators: int | None = None
    #: XY11. Starts NT7's run (the daily limit and NT7's own checks): (run id, job id).
    research: Callable[[AgentRequest], tuple[str, str]] | None = None
    #: A paper agent's (name, definition), or None.
    agent: Callable[[str], tuple[str, AgentDefinition] | None] | None = None
    #: A saved model's validated symbols, or None (not a saved model).
    model_symbols: Callable[[str], list[str] | None] | None = None
    #: The agents' own check of a definition (``agents.check_definition``).
    check_agent: Callable[[AgentDefinition], None] | None = None
    #: A model's record: ready, or its computing started.
    records: Callable[[str], RecordState] | None = None
    #: An agent's variants so far (key: annual Sharpe).
    variants: Callable[[str], Mapping[str, float]] | None = None
    #: The key of a variant among them (``agents.variant_key``).
    variant_key: Callable[[AgentDefinition], str] | None = None


def _resolve(universe: Universe, symbol: str) -> str:
    info = universe.resolve(symbol)
    if info is None:
        raise ProposalError(f"{symbol!r} is not a symbol of the universe")
    return info.symbol


def _bar(times: npt.NDArray[np.int64], at: int | str) -> int:
    """The bar ``at`` names: a daily date's, or the last bar opened by an epoch second."""
    if len(times) == 0:
        raise ProposalError("there are no bars to anchor on")
    if isinstance(at, str):
        try:
            t = date_to_ts(date.fromisoformat(at))
        except ValueError:
            raise ProposalError(f"time {at!r} is not 'YYYY-MM-DD' or epoch seconds") from None
        if t not in times:
            raise ProposalError(f"{at} is not a bar of these bars")
        return t
    i = int(np.searchsorted(times, at, side="right")) - 1
    if i < 0 or at > times[-1] + (times[-1] - times[-2] if len(times) > 1 else 0):
        raise ProposalError(f"time {at} is outside the bars")
    return int(times[i])


def _drawing(p: DrawingInput, checks: Checks) -> tuple[str, Json]:
    symbol = _resolve(checks.universe, p.symbol)
    times = checks.bar_times(symbol, p.interval)
    points = [{"time": _bar(times, a.time), "price": a.price} for a in p.points]
    style = {**CLAUDE_STYLE, **({"line_color": p.color} if p.color else {})}
    drawing = Drawing.model_validate(
        {
            "id": f"claude-{uuid.uuid4().hex[:12]}",
            "type": p.type,
            "points": points,
            "style": style,
            "author": "claude",
        }
    )
    if p.type in ("trend_line", "ray") and points[0]["time"] == points[1]["time"]:
        raise ProposalError("its two points are on one bar: it has no slope")
    return symbol, {"symbol": symbol, "drawing": drawing.model_dump(mode="json")}


def _indicator(p: IndicatorInput, checks: Checks) -> tuple[None, Json]:
    spec = get_spec(p.id)
    resolved = resolve_params(spec, p.params)
    if checks.indicators is not None and checks.indicators >= MAX_INDICATORS:
        raise ProposalError(
            f"the chart has {MAX_INDICATORS} indicators, the maximum: remove one first"
        )
    return None, {"id": spec.id, "params": {k: resolved[k] for k in p.params}}


def _alert(p: AlertInput, checks: Checks) -> tuple[str, Json]:
    symbol = _resolve(checks.universe, p.symbol)
    body = AlertIn(symbol=symbol, title=p.title, rule=p.rule, trigger=p.trigger, date=p.date)
    checks.alert(body)
    return symbol, body.model_dump(mode="json", exclude_none=True)


def _screen(p: ScreenInput, checks: Checks) -> tuple[None, Json]:
    if not any(g.rows for g in p.filters.groups):
        raise ProposalError("filters: a screen needs at least one row")
    checks.screen(p.filters)
    if p.watchlist is not None and p.watchlist not in checks.watchlists():
        raise ProposalError(f"there is no watchlist named {p.watchlist!r}")
    source = {"watchlist": p.watchlist} if p.watchlist else {"universe": "trading"}
    return None, {"filters": p.filters.model_dump(mode="json", exclude_none=True), "source": source}


def _strategy(p: StrategyInput, checks: Checks) -> tuple[str | None, Json]:
    strategy = p.rules.strategy()
    run = check_run(p.run, strategy.profile, checks.universe)
    return run.symbol, {
        "name": saveable_name(p.name, "Strategy"),
        "strategy": strategy.model_dump(mode="json"),
        "run": run.model_dump(mode="json"),
    }


def _page(p: PageInput, checks: Checks) -> tuple[None, Json]:
    if p.view is not None:
        return None, {"view": p.view}
    assert p.learn is not None  # noqa: S101 - PageInput._one
    slug, _, anchor = p.learn.partition("#")
    markdown = checks.learn(slug)
    if markdown is None:
        raise ProposalError(f"there is no learn page {slug!r}")
    if anchor and anchor not in heading_anchors(markdown):
        raise ProposalError(f"the page {slug!r} has no section #{anchor}")
    return None, {"learn": p.learn}


def _need[T](value: T | None) -> T:
    if value is None:
        raise ProposalError("it cannot be checked here")
    return value


def _research(p: ResearchInput, checks: Checks) -> tuple[None, Json]:
    run_id, job_id = _need(checks.research)(p.request)
    return None, {"run": run_id, "job": job_id, "request": p.request.model_dump(mode="json")}


def _watcher(p: WatcherInput, checks: Checks) -> tuple[str, Json]:
    symbol = _resolve(checks.universe, p.symbol)
    rule = WatcherRule(kind="watcher", filters=p.filters, interval=p.interval, scope=p.scope)
    body = AlertIn(symbol=symbol, title=(UNTESTED + p.title)[:160], trigger="every", rule=rule)
    checks.alert(body)
    return symbol, body.model_dump(mode="json", exclude_none=True)


def _agent(p: AgentChangeInput, checks: Checks, call_id: str) -> tuple[None, Json]:
    found = _need(checks.agent)(p.agent)
    if found is None:
        raise ProposalError(f"there is no paper agent {p.agent!r}")
    name, current = found
    strategies: list[AgentStrategy] = []
    for m in p.models:
        symbols = _need(checks.model_symbols)(m.strategy)
        if not symbols:
            raise ProposalError(
                f"{m.strategy!r} is not a saved model with symbols it was validated on"
            )
        weight = m.weight if p.weighting == "fixed" else None
        strategies.append(AgentStrategy(strategy=m.strategy, symbols=symbols, weight=weight))
    # A live account is never changed (answer 7): the variant is a forward paper agent beside it.
    proposed = AgentDefinition.model_validate(
        current.model_dump() | {"strategies": strategies, "weighting": p.weighting, "account": None}
    )
    key = _need(checks.variant_key)
    if key(proposed) == key(current):
        raise ProposalError("it is the agent as it is: change a model or a weight")
    _need(checks.check_agent)(proposed)
    try:
        compared = compare(
            current,
            proposed,
            _need(checks.records),
            _need(checks.variants)(p.agent),
            key(proposed),
        )
    except NotReadyError as e:
        raise ProposalError(str(e)) from None
    return None, {
        "agent": p.agent,
        "agent_name": name,
        "live": current.account is not None,
        "name": f"{name} · variant"[:80],
        "definition": proposed.model_dump(mode="json"),
        "origin": {"agent": p.agent, "proposal": call_id, "sharpe": compared.sharpe},
        "current": [s.strategy for s in current.strategies],
        "weighting": [current.weighting, p.weighting],
        "compared": compared.model_dump(mode="json"),
    }


_CHECK: dict[Kind, Callable[[Any, Checks], tuple[str | None, Json]]] = {
    "drawing": _drawing,
    "indicator": _indicator,
    "alert": _alert,
    "screen": _screen,
    "strategy": _strategy,
    "page": _page,
    "research": _research,
    "watcher": _watcher,
}

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def _decimals(value: float) -> int:
    text = repr(value)
    return 0 if "e" in text or "." not in text else len(text.split(".")[1].rstrip("0"))


def _holds(texts: Sequence[str], value: float) -> bool:
    """A number of the texts that rounds to ``value`` at the decimals Claude wrote."""
    tol = 0.5 * 10 ** -_decimals(value) + 1e-12 * abs(value)
    return any(
        math.isfinite(n := float(m)) and abs(n - value) <= tol
        for text in texts
        for m in _NUMBER.findall(text)
    )


def shown_basis(basis: Sequence[Basis], results: Mapping[str, Sequence[str]]) -> list[ShownBasis]:
    """Each number with its tool when that tool's answers in the conversation hold it."""
    return [
        ShownBasis(
            label=b.label,
            value=b.value,
            tool=b.tool if b.tool and _holds(results.get(b.tool, ()), b.value) else None,
        )
        for b in basis
    ]


def check(
    name: str,
    arguments: Json,
    call_id: str,
    checks: Checks,
    results: Mapping[str, Sequence[str]],
) -> ChatProposal:
    """``arguments`` of the tool ``name`` as a card: proposed, or refused with the reason."""
    spec = TOOLS[name]
    args = cast("dict[str, Any]", arguments) if isinstance(arguments, dict) else {}
    reason = str(args.get("reason") or "")[:300]
    try:
        p = spec.params.model_validate(args)
        if spec.kind == "agent":
            symbol, body = _agent(cast("AgentChangeInput", p), checks, call_id)
        else:
            symbol, body = _CHECK[spec.kind](p, checks)
    except ValidationError as e:
        errors = "; ".join(
            f"{'.'.join(map(str, err['loc'])) or 'input'}: {err['msg']}" for err in e.errors()[:3]
        )
        return refused(call_id, spec.kind, reason, errors)
    except (ValueError, ChartLabError) as e:  # ProposalError, check_run, a model's own check
        return refused(call_id, spec.kind, reason, str(e))
    except Exception:  # a bug or a provider's failure: this card is refused, the answer goes on
        logger.exception("The chat's proposal %s could not be checked", name)
        return refused(call_id, spec.kind, reason, UNCHECKED)
    return ChatProposal(
        id=call_id,
        kind=spec.kind,
        state="proposed",
        reason=p.reason,
        symbol=symbol,
        basis=shown_basis(p.basis, results),
        body=body,
    )


def refused(call_id: str, kind: Kind, reason: str, error: str) -> ChatProposal:
    return ChatProposal(id=call_id, kind=kind, state="refused", reason=reason, error=error)
