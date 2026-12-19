"""Calling Claude (P4 C1 to C3, ADR 0039, 0041 and 0043): the models the tab offers, the call, its
errors as problem+json, one repair round, and the tokens and estimated cost of an answer.

The key comes from ``Settings.anthropic_api_key`` (the ``.env`` file) only. It is never logged,
never sent to the frontend, and the client is built only when it is set.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Collection
from dataclasses import dataclass
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, Literal, Protocol, cast

from pydantic import BaseModel, Field

from app.config import REPO_ROOT
from app.errors import ChartLabError

if TYPE_CHECKING:  # the SDK itself is imported where it is used: it adds ~1 s to the app's start
    import anthropic
    from anthropic.types.beta import BetaMessage, BetaMessageParam, BetaTextBlockParam

ModelId = Literal["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
Effort = Literal["low", "medium", "high", "xhigh", "max"]
#: The order of the efforts: a model that does not take one is sent the nearest below it.
EFFORTS: tuple[Effort, ...] = ("low", "medium", "high", "xhigh", "max")
#: Every task's model and effort until Settings > Claude names others (DEF7).
DEFAULT_MODEL: ModelId = "claude-opus-5-5"
DEFAULT_EFFORT: Effort = "medium"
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
    #: The efforts it takes (the claude-api skill's model table, 2026-11: all five on each).
    efforts: tuple[Effort, ...] = EFFORTS
    #: Above this many prompt tokens (input and cache), the prices are ``long`` times these.
    long_above: int | None = None
    long: float = 1.0

    def cost(self, tokens: tuple[int, int, int, int]) -> float:
        """US dollars of one answer's (input, output, cache read, cache write) tokens."""
        above = self.long_above is not None and tokens[0] + tokens[2] + tokens[3] > self.long_above
        factor = self.long if above else 1.0
        return factor * sum(t * p for t, p in zip(tokens, self.prices, strict=True)) / 1e6

    def effort(self, asked: Effort) -> Effort:
        """``asked``, or the nearest effort below it the model takes (answer 10 of DEF7)."""
        below: list[Effort] = [e for e in EFFORTS[: EFFORTS.index(asked) + 1] if e in self.efforts]
        return below[-1] if below else self.efforts[0]


#: Anthropic's list prices (2026-11, the claude-api skill's model table); the cost shown is an
#: estimate, the bill is Anthropic's. Haiku costs five times as much above a 100K-token prompt
#: (the cache prices at the same multiple, 0.1 and 1.25 times the input's).
MODELS: dict[ModelId, ClaudeModel] = {
    "claude-opus-5-5": ClaudeModel("Claude Opus 5.5", True, (4.0, 20.0, 0.20, 5.0)),
    "claude-sonnet-5-5": ClaudeModel("Claude Sonnet 5.5", True, (2.0, 10.0, 0.10, 2.5)),
    "claude-haiku-5-5": ClaudeModel(
        "Claude Haiku 5.5", False, (0.10, 0.50, 0.01, 0.125), long_above=100_000, long=5.0
    ),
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


class ClaudeGuardError(ChartLabError):
    """A request held back: it carried what Claude must never read (AG7, ADR 0098)."""

    status = HTTPStatus.INTERNAL_SERVER_ERROR
    code = "claude_guard"


class ClaudeBudgetError(ChartLabError):
    """This month's estimated cost reached Settings > Claude's budget: no call until the next
    month or a higher budget (DEF7, the user's answer 5)."""

    status = HTTPStatus.PAYMENT_REQUIRED
    code = "claude_budget"


class ClaudeAnswerError(ChartLabError):
    """Claude declined, was cut off, or its answer failed the checks twice."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "claude_answer"


#: The problems a route that asks Claude answers with (problem+json), for its API docs.
ERRORS: dict[int | str, dict[str, Any]] = {
    402: {"description": "This month's budget is spent (Settings > Claude; problem+json)"},
    422: {"description": "Claude declined, was cut off, or its answer failed the checks"},
    429: {"description": "Claude's rate limit (problem+json)"},
    502: {"description": "The key was refused, or Claude could not be reached (problem+json)"},
    503: {"description": "No ANTHROPIC_API_KEY in .env (problem+json)"},
}


class ClaudeChoice(BaseModel):
    """The model and the effort chosen in the tab; null: the task's in Settings > Claude."""

    model: ModelId | None = None
    effort: Effort | None = None


class Meter(Protocol):
    """Where a call's cost goes (``app.assistant.meter``): checked before, recorded after."""

    def check(self) -> None: ...

    def record(self, plan: Plan, message: BetaMessage) -> None: ...


@dataclass(frozen=True, slots=True)
class Plan:
    """One task's call: the model, the effort sent (one the model takes), the answer's length,
    and the meter (none: not counted, the tests')."""

    task: str
    model: ModelId = DEFAULT_MODEL
    effort: Effort = DEFAULT_EFFORT
    max_tokens: int = MAX_TOKENS
    meter: Meter | None = None


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    # An answer is at most 21,000 tokens (Settings > Claude; a Python file in one can be long).
    text: Annotated[str, Field(min_length=1, max_length=200_000)]


class Usage(BaseModel):
    model: str = Field(description="The model that answered (a fallback model, if one did)")
    calls: int = Field(description="2 when the first answer was sent back to be corrected")
    input_tokens: int
    output_tokens: int = Field(description="Thinking included")
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None = Field(description="Estimated from list prices; null: unknown model")
    # What the calls used (DEF7); null in an answer stored before.
    task: str | None = None
    effort: Effort | None = Field(default=None, description="The effort sent")
    max_tokens: int | None = None


#: An Anthropic key, whichever one it is.
_ANTHROPIC_KEY = re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}")
#: A path to a ``.env`` file, where the keys live (the app's own anywhere; any in AG7's facts).
_ENV_FILE = re.compile(r"(?<![\w.])\.env\b")
_ENV_PATH = str(REPO_ROOT / ".env")
#: A JSON key that names the holdout (ADR 0043: Claude never sees it).
_HOLDOUT_KEY = re.compile(r'"[^"]*holdout[^"]*"\s*:', re.IGNORECASE)


def guard(text: str, secrets: Collection[str], *, holdout: bool = False) -> None:
    """Hold back a request whose ``text`` (all it sends) carries a key (``secrets``, or any
    Anthropic key) or the app's ``.env`` path; with ``holdout`` (AG7's calls, facts the app
    built, no user text) also any ``.env`` path or a field of the holdout's. A
    ``ClaudeGuardError`` names what was found but never the value."""
    for what, hit in (
        ("a key", any(s and s in text for s in secrets) or _ANTHROPIC_KEY.search(text)),
        ("a .env path", _ENV_PATH in text or (holdout and _ENV_FILE.search(text))),
        ("a holdout field", holdout and _HOLDOUT_KEY.search(text)),
    ):
        if hit:
            raise ClaudeGuardError(f"The request to Claude was held back: it carried {what}")


def call(
    client: anthropic.Anthropic,
    plan: Plan,
    system: list[BetaTextBlockParam],
    turns: list[Turn],
    schema: dict[str, Any] | None,
    secrets: Collection[str],
    *,
    holdout: bool = False,
) -> BetaMessage:
    """One Messages API call of ``plan``: adaptive thinking at its effort, the conversation
    cached, the answer in ``schema`` (structured output; ``None``: plain text), the fallback model
    on a refusal. ``guard`` reads all it sends first (the client's own key is always among
    ``secrets``); the meter refuses it above the budget and records every answer, a refusal or a
    cut-off one included (they are billed)."""
    import anthropic  # noqa: PLC0415 - see TYPE_CHECKING above
    from anthropic import omit  # noqa: PLC0415
    from anthropic.types.beta import BetaAssistantMessageParam, BetaUserMessageParam  # noqa: PLC0415

    sent = json.dumps([system, [t.text for t in turns]], ensure_ascii=False)
    guard(sent, [*secrets, client.api_key or ""], holdout=holdout)
    model, effort = plan.model, plan.effort
    fallback = MODELS[model].fallback
    messages: list[BetaMessageParam] = [
        BetaUserMessageParam(role="user", content=t.text)
        if t.role == "user"
        else BetaAssistantMessageParam(role="assistant", content=t.text)
        for t in turns
    ]
    if plan.meter is not None:
        plan.meter.check()
    try:
        message = client.beta.messages.create(
            model=model,
            max_tokens=plan.max_tokens,
            system=system,
            messages=messages,
            cache_control={"type": "ephemeral"},  # the conversation, read back on a correction
            thinking={"type": "adaptive"},
            output_config={"effort": effort}
            if schema is None
            else {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            betas=[FALLBACK_BETA] if fallback else omit,
            fallbacks="default" if fallback else omit,
        )
    except anthropic.APIError as e:
        raise api_error(e) from None
    if plan.meter is not None:
        plan.meter.record(plan, message)
    return message


def api_error(error: anthropic.APIError) -> ChartLabError:
    """The problem an error of the API is answered with (problem+json, or the chat's error)."""
    import anthropic  # noqa: PLC0415 - see TYPE_CHECKING above

    if isinstance(error, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        return ClaudeKeyRejectedError(
            f"Anthropic refused the API key ({error.status_code}): check ANTHROPIC_API_KEY in .env"
        )
    if isinstance(error, anthropic.RateLimitError):
        return ClaudeRateLimitedError(
            "Claude's rate limit was reached: wait a minute and try again"
        )
    if isinstance(error, anthropic.BadRequestError) and "too long" in error.message.lower():
        return ClaudeUnavailableError(
            "This conversation is longer than Claude can read: start a new conversation"
        )
    if isinstance(error, anthropic.APIStatusError):
        return ClaudeUnavailableError(f"Claude answered {error.status_code}: {error.message}")
    return ClaudeUnavailableError("Claude could not be reached (network or timeout)")


def text_of(message: BetaMessage, max_tokens: int) -> str:
    """The answer's text; a refusal, a cut-off answer or no text is a ``ClaudeAnswerError``."""
    if message.stop_reason == "refusal":
        why = message.stop_details.explanation if message.stop_details is not None else None
        raise ClaudeAnswerError(
            "Claude declined this request" + (f" ({why})" if why else "")
            + ": rephrase it or try another model"
        )  # fmt: skip
    if message.stop_reason == "max_tokens":
        raise ClaudeAnswerError(
            f"The answer was cut off at {max_tokens:,} tokens: try a lower effort, a shorter "
            "text or a longer answer (Settings > Claude)"
        )
    text = "".join(b.text for b in message.content if b.type == "text")
    if not text:
        raise ClaudeAnswerError("Claude answered without any text: try again")
    return text


@dataclass(slots=True)
class Tally:
    """The tokens and the estimated cost of one or more calls."""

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
        cost = cost_of(m.model, tokens)
        self.cost = None if cost is None or self.cost is None else self.cost + cost

    def usage(self, model: str, plan: Plan) -> Usage:
        return Usage(
            model=model,
            calls=self.calls,
            input_tokens=self.input,
            output_tokens=self.output,
            cache_read_tokens=self.read,
            cache_write_tokens=self.write,
            cost_usd=self.cost,
            task=plan.task,
            effort=plan.effort,
            max_tokens=plan.max_tokens,
        )


def cost_of(model: str, tokens: tuple[int, int, int, int]) -> float | None:
    """The estimated US dollars of one answer; None: a model the app does not price."""
    known = MODELS.get(cast("ModelId", model))
    return None if known is None else known.cost(tokens)


def checked[T](
    client: anthropic.Anthropic,
    plan: Plan,
    system: list[BetaTextBlockParam],
    turns: list[Turn],
    schema: dict[str, Any],
    accept: Callable[[str, bool], T],
    secrets: Collection[str],
    *,
    holdout: bool = False,
) -> tuple[T, str, Usage]:
    """Claude's answer to ``turns``, checked by ``accept(text, last)``: a ``ValueError`` sends it
    back once with the error (``last`` is then true); a second one is a ``ClaudeAnswerError``.
    Returns the accepted value, the answer's text and what the calls cost."""
    tally = Tally()

    def ask(convo: list[Turn]) -> tuple[BetaMessage, str]:
        message = call(client, plan, system, convo, schema, secrets, holdout=holdout)
        tally.add(message)
        return message, text_of(message, plan.max_tokens)

    message, text = ask(turns)
    try:
        value = accept(text, False)
    except ValueError as first:
        repair = (
            f"The app rejected this answer:\n{str(first)[:4_000]}\n\n"
            "Answer again with the whole corrected JSON."
        )
        message, text = ask(
            [*turns, Turn(role="assistant", text=text), Turn(role="user", text=repair)]
        )
        try:
            value = accept(text, True)
        except ValueError as second:
            raise ClaudeAnswerError(
                f"Claude's answer failed the app's checks twice: {str(second)[:2_000]}"
            ) from None
    return value, text, tally.usage(message.model, plan)
