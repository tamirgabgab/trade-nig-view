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

from dataclasses import dataclass
from datetime import date
from functools import cache
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.conditions import Condition
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.python_loader import MODULE, PythonStrategyError, check_syntax
from app.backtest.strategy import Groups, RulesStrategy, SideRules, StrategyBase
from app.data.universe import Universe
from app.errors import ChartLabError
from app.indicators.registry import ParamValue
from app.models.bars import Interval

from .prompt import guide, symbols

if TYPE_CHECKING:  # the SDK itself is imported where it is used: it adds ~1 s to the app's start
    import anthropic
    from anthropic.types.beta import BetaMessage, BetaMessageParam, BetaTextBlockParam

ModelId = Literal["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
Effort = Literal["low", "medium", "high"]
#: Thinking and the answer together; a non-streaming request stays under the SDK's time limit.
MAX_TOKENS = 16_000
#: When a model's safety check declines, the API answers with another model (Opus and Sonnet).
FALLBACK_BETA = "server-side-fallback-2026-07-01"


@dataclass(frozen=True, slots=True)
class ClaudeModel:
    label: str
    fallback: bool
    #: US dollars per million tokens: input, output, cache read, cache write (5 minutes).
    prices: tuple[float, float, float, float]


#: Anthropic's list prices (2026-11); the cost shown is an estimate, the bill is Anthropic's.
MODELS: dict[ModelId, ClaudeModel] = {
    "claude-opus-5-5": ClaudeModel("Claude Opus 5.5", True, (4.0, 20.0, 0.20, 5.0)),
    "claude-sonnet-5-5": ClaudeModel("Claude Sonnet 5.5", True, (2.0, 10.0, 0.10, 2.5)),
    "claude-haiku-5-5": ClaudeModel("Claude Haiku 5.5", False, (0.10, 0.50, 0.01, 0.125)),
}


class ClaudeNotConfiguredError(ChartLabError):
    status = HTTPStatus.SERVICE_UNAVAILABLE
    code = "claude_not_configured"


class ClaudeKeyRejectedError(ChartLabError):
    status = HTTPStatus.BAD_GATEWAY
    code = "claude_key_rejected"


class ClaudeRateLimitedError(ChartLabError):
    status = HTTPStatus.TOO_MANY_REQUESTS
    code = "claude_rate_limited"


class ClaudeUnavailableError(ChartLabError):
    status = HTTPStatus.BAD_GATEWAY
    code = "claude_unavailable"


class ClaudeAnswerError(ChartLabError):
    """Claude declined, was cut off, or its answer failed the checks twice."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "claude_answer"


# --- What Claude writes (the structured output) -------------------------------------------------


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


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    # An answer is at most MAX_TOKENS tokens of JSON (a Python file in it can be long).
    text: Annotated[str, Field(min_length=1, max_length=200_000)]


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


class Usage(BaseModel):
    model: str = Field(description="The model that answered (a fallback model, if one did)")
    calls: int = Field(description="2 when the first answer was sent back to be corrected")
    input_tokens: int
    output_tokens: int = Field(description="Thinking included")
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None = Field(description="Estimated from list prices; null: unknown model")


class TranslateResponse(BaseModel):
    translation: Translation
    history: list[Turn] = Field(description="Send it back with a correction")
    usage: Usage


# --- The call -----------------------------------------------------------------------------------


def _call(
    client: anthropic.Anthropic,
    body: TranslateRequest,
    system: list[BetaTextBlockParam],
    turns: list[Turn],
) -> BetaMessage:
    import anthropic  # noqa: PLC0415 - see TYPE_CHECKING above
    from anthropic import omit  # noqa: PLC0415
    from anthropic.types.beta import BetaAssistantMessageParam, BetaUserMessageParam  # noqa: PLC0415

    fallback = MODELS[body.model].fallback
    messages: list[BetaMessageParam] = [
        BetaUserMessageParam(role="user", content=t.text)
        if t.role == "user"
        else BetaAssistantMessageParam(role="assistant", content=t.text)
        for t in turns
    ]
    try:
        return client.beta.messages.create(
            model=body.model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=messages,
            cache_control={"type": "ephemeral"},  # the conversation, read back on a correction
            thinking={"type": "adaptive"},
            output_config={
                "effort": body.effort,
                "format": {"type": "json_schema", "schema": draft_schema()},
            },
            betas=[FALLBACK_BETA] if fallback else omit,
            fallbacks="default" if fallback else omit,
        )
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
        raise ClaudeKeyRejectedError(
            f"Anthropic refused the API key ({e.status_code}): check ANTHROPIC_API_KEY in .env"
        ) from None
    except anthropic.RateLimitError:
        raise ClaudeRateLimitedError(
            "Claude's rate limit was reached: wait a minute and try again"
        ) from None
    except anthropic.APIStatusError as e:
        raise ClaudeUnavailableError(f"Claude answered {e.status_code}: {e.message}") from None
    except anthropic.APIConnectionError:
        raise ClaudeUnavailableError("Claude could not be reached (network or timeout)") from None


def _text(message: BetaMessage) -> str:
    if message.stop_reason == "refusal":
        why = message.stop_details.explanation if message.stop_details is not None else None
        raise ClaudeAnswerError(
            "Claude declined this request" + (f" ({why})" if why else "")
            + ": rephrase it or try another model"
        )  # fmt: skip
    if message.stop_reason == "max_tokens":
        raise ClaudeAnswerError(
            f"The answer was cut off at {MAX_TOKENS:,} tokens: try a lower effort or a shorter text"
        )
    text = "".join(b.text for b in message.content if b.type == "text")
    if not text:
        raise ClaudeAnswerError("Claude answered without any text: try again")
    return text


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


@dataclass(slots=True)
class _Tally:
    calls: int = 0
    input: int = 0
    output: int = 0
    read: int = 0
    write: int = 0
    cost: float | None = 0.0

    def add(self, m: BetaMessage) -> None:
        """One call's tokens, priced at the model that answered it (a fallback can differ)."""
        u = m.usage
        tokens = (
            u.input_tokens,
            u.output_tokens,
            u.cache_read_input_tokens or 0,
            u.cache_creation_input_tokens or 0,
        )
        self.calls += 1
        self.input += tokens[0]
        self.output += tokens[1]
        self.read += tokens[2]
        self.write += tokens[3]
        known = MODELS.get(cast("ModelId", m.model))  # a model the app does not price: None
        if known is None or self.cost is None:
            self.cost = None
        else:
            self.cost += sum(t * p for t, p in zip(tokens, known.prices, strict=True)) / 1e6

    def usage(self, model: str) -> Usage:
        return Usage(
            model=model,
            calls=self.calls,
            input_tokens=self.input,
            output_tokens=self.output,
            cache_read_tokens=self.read,
            cache_write_tokens=self.write,
            cost_usd=self.cost,
        )


def translate(
    client: anthropic.Anthropic, body: TranslateRequest, universe: Universe, today: date
) -> TranslateResponse:
    """Claude's strategy for ``body.text`` (after ``body.history``), checked; one repair round."""
    prompt = f"{guide()}\n\n{symbols(universe)}"
    system: list[BetaTextBlockParam] = [
        {"type": "text", "text": prompt, "cache_control": {"type": "ephemeral"}}
    ]
    turns = [*body.history, Turn(role="user", text=_context(body, universe, today))]
    tally = _Tally()

    def ask(convo: list[Turn]) -> tuple[BetaMessage, str]:
        message = _call(client, body, system, convo)
        tally.add(message)
        return message, _text(message)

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
