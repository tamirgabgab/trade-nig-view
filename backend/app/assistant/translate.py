"""Claude turns a trader's text into a strategy (P4 C1, ADR 0039).

One call to the Messages API: the system prompt (``app.assistant.prompt``, cached by the API), the
conversation so far, structured output in the shape of ``Draft`` and adaptive thinking at the
effort the user chose. The answer is checked like any strategy (``RulesStrategy``) plus its run
(the symbol, interval and dates); an answer that fails is sent back once with the error. Nothing
runs here: the tab shows the answer, and the user runs it or corrects it.

The key comes from ``Settings.anthropic_api_key`` (the ``.env`` file) only. It is never logged,
never sent to the frontend, and the client is built only when it is set.
"""

from __future__ import annotations

from datetime import date
from functools import cache
from typing import TYPE_CHECKING, Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.conditions import Condition
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.python_loader import MODULE, PythonStrategyError, check_syntax
from app.backtest.strategy import Groups, RulesStrategy, SideRules, StrategyBase
from app.data.universe import Universe
from app.indicators.registry import ParamValue
from app.models.bars import Interval

from .claude import (
    ClaudeAnswerError,
    Effort,
    ModelId,
    Tally,
    Turn,
    Usage,
    call,
    text_of,
)
from .prompt import guide, symbols

if TYPE_CHECKING:
    import anthropic
    from anthropic.types.beta import BetaMessage, BetaTextBlockParam


class ParamPair(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    value: ParamValue


class DraftIndicator(BaseModel):
    """``StrategyIndicator`` with its parameters as pairs: structured output allows no free-form
    object (a ``dict`` field would always come back empty)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="An indicator id from the list")
    params: list[ParamPair] = Field(
        default_factory=list[ParamPair], description="Only those that differ from the defaults"
    )
    interval: Interval | None = Field(
        default=None, description="Null: the decision bars; else a context interval of the profile"
    )


class DraftRules(StrategyBase):
    indicators: list[DraftIndicator] = Field(default_factory=list[DraftIndicator], max_length=12)
    long: SideRules = Field(default_factory=SideRules)
    short: SideRules = Field(default_factory=SideRules)
    filters: Groups = Field(
        default_factory=list[list[Condition]], description="Gate both sides' entries"
    )

    def strategy(self) -> RulesStrategy:
        data = self.model_dump()
        data["indicators"] = [
            {"id": i.id, "params": {p.name: p.value for p in i.params}, "interval": i.interval}
            for i in self.indicators
        ]
        return RulesStrategy.model_validate(data)


class DraftPython(BaseModel):
    model_config = ConfigDict(extra="forbid")

    module: str = Field(pattern=MODULE, description="The file's stem, snake_case")
    profile: ProfileId
    code: str = Field(description="The whole file, following the contract")


class DraftRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str | None = Field(description="A symbol from the list; null: the chart's")
    interval: Interval | None = Field(
        description="A decision interval of the profile; null: its default"
    )
    start: date | None = Field(description="The first bar traded; null: the first bar")
    end: date | None = Field(description="The last bar (inclusive); null: the last bar")


class Draft(BaseModel):
    """Claude's answer, as the schema it must follow."""

    model_config = ConfigDict(extra="forbid")

    understood: str = Field(description="In the user's language")
    assumptions: list[str]
    questions: list[str]
    name: str
    rules: DraftRules | None
    python: DraftPython | None
    run: DraftRun

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        if (self.rules is None) == (self.python is None):
            raise ValueError("give exactly one of `rules` and `python`")
        return self


@cache
def draft_schema() -> dict[str, Any]:
    """``Draft`` as structured output takes it (the SDK moves unsupported limits to text)."""
    from anthropic import transform_schema  # noqa: PLC0415 - see TYPE_CHECKING above

    return transform_schema(Draft)


# --- The request and the answer the tab gets ---------------------------------------------------


class TranslateRequest(BaseModel):
    text: Annotated[str, Field(min_length=1, max_length=4_000)]
    model: ModelId = "claude-opus-5-5"
    effort: Effort = "medium"
    history: list[Turn] = Field(
        default_factory=list[Turn],
        max_length=40,
        description="The conversation so far, as the last answer returned it",
    )
    symbol: str | None = Field(default=None, description="The chart's symbol")
    interval: Interval | None = Field(default=None, description="The chart's interval")
    profile: ProfileId | None = Field(default=None, description="The profile chosen in the tab")

    @model_validator(mode="after")
    def _alternating(self) -> Self:
        roles = [t.role for t in self.history]
        if roles != ["user", "assistant"] * (len(roles) // 2):
            raise ValueError("history alternates user and assistant turns, from user to assistant")
        return self


class Translation(BaseModel):
    understood: str
    assumptions: list[str]
    questions: list[str]
    name: str
    strategy: RulesStrategy | None = Field(description="Null when a Python file is proposed")
    python: DraftPython | None = Field(description="Saved only after the user confirms")
    run: DraftRun


class TranslateResponse(BaseModel):
    translation: Translation
    history: list[Turn] = Field(description="Send it back with a correction")
    usage: Usage


# --- The call -----------------------------------------------------------------------------------


def _accept(text: str, universe: Universe) -> Translation:
    """Claude's answer, checked as the tab would check it; a ``ValueError`` says what is wrong."""
    draft = Draft.model_validate_json(text)
    strategy = draft.rules.strategy() if draft.rules is not None else None
    source = strategy if strategy is not None else draft.python
    assert source is not None  # noqa: S101 - Draft._one_kind
    profile = source.profile
    run = draft.run
    if run.symbol is not None:
        info = universe.resolve(run.symbol)
        if info is None:
            raise ValueError(f"run.symbol: {run.symbol!r} is not in the list of symbols")
        run = run.model_copy(update={"symbol": info.symbol})
    allowed = PROFILES[profile].decision_intervals
    if run.interval is not None and run.interval not in allowed:
        raise ValueError(
            f"run.interval: {run.interval} is not a decision interval of the {profile} profile "
            f"({', '.join(allowed)})"
        )
    if run.start is not None and run.end is not None and run.start > run.end:
        raise ValueError("run: start is after end")
    if draft.python is not None:
        try:
            check_syntax(draft.python.module, draft.python.code)
        except PythonStrategyError as e:
            raise ValueError(f"python.code: {e.detail}") from None
    return Translation(
        understood=draft.understood,
        assumptions=draft.assumptions,
        questions=draft.questions,
        name=draft.name,
        strategy=strategy,
        python=draft.python,
        run=run,
    )


def _context(body: TranslateRequest, universe: Universe, today: date) -> str:
    """The user's text with what the tab shows (not cached: it changes)."""
    facts = [f"Today is {today.isoformat()}."]
    info = universe.resolve(body.symbol) if body.symbol is not None else None
    if info is not None:
        bars = f", on {body.interval} bars" if body.interval is not None else ""
        facts.append(f"The chart shows {info.symbol} ({info.display}, {info.name}){bars}.")
    if body.profile is not None:
        facts.append(f"The profile chosen in the tab is {body.profile}.")
    return f"{body.text}\n\n[Context: {' '.join(facts)}]"


def translate(
    client: anthropic.Anthropic, body: TranslateRequest, universe: Universe, today: date
) -> TranslateResponse:
    """Claude's strategy for ``body.text`` (after ``body.history``), checked; one repair round."""
    prompt = f"{guide()}\n\n{symbols(universe)}"
    system: list[BetaTextBlockParam] = [
        {"type": "text", "text": prompt, "cache_control": {"type": "ephemeral"}}
    ]
    turns = [*body.history, Turn(role="user", text=_context(body, universe, today))]
    tally = Tally()

    def ask(convo: list[Turn]) -> tuple[BetaMessage, str]:
        message = call(client, body.model, body.effort, system, convo, draft_schema())
        tally.add(message)
        return message, text_of(message)

    message, text = ask(turns)
    try:
        translation = _accept(text, universe)
    except ValueError as first:
        repair = (
            f"The app rejected this answer:\n{str(first)[:4_000]}\n\n"
            "Answer again with the whole corrected JSON."
        )
        message, text = ask(
            [*turns, Turn(role="assistant", text=text), Turn(role="user", text=repair)]
        )
        try:
            translation = _accept(text, universe)
        except ValueError as second:
            raise ClaudeAnswerError(
                f"Claude's answer failed the app's checks twice: {str(second)[:2_000]}"
            ) from None
    return TranslateResponse(
        translation=translation,
        history=[*turns, Turn(role="assistant", text=text)],
        usage=tally.usage(message.model),
    )
