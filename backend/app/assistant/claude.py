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
from typing import TYPE_CHECKING, Annotated, Any, Literal, cast

from pydantic import BaseModel, Field

from app.config import REPO_ROOT
from app.errors import ChartLabError

if TYPE_CHECKING:  # the SDK itself is imported where it is used: it adds ~1 s to the app's start
    import anthropic
    from anthropic.types.beta import BetaMessage, BetaMessageParam, BetaTextBlockParam

ModelId = Literal["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
Effort = Literal["low", "medium", "high"]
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


class ClaudeGuardError(ChartLabError):
    """A request held back: it carried what Claude must never read (AG7, ADR 0098)."""

    status = HTTPStatus.INTERNAL_SERVER_ERROR
    code = "claude_guard"


class ClaudeAnswerError(ChartLabError):
    """Claude declined, was cut off, or its answer failed the checks twice."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "claude_answer"


#: The problems a route that asks Claude answers with (problem+json), for its API docs.
ERRORS: dict[int | str, dict[str, Any]] = {
    422: {"description": "Claude declined, was cut off, or its answer failed the checks"},
    429: {"description": "Claude's rate limit (problem+json)"},
    502: {"description": "The key was refused, or Claude could not be reached (problem+json)"},
    503: {"description": "No ANTHROPIC_API_KEY in .env (problem+json)"},
}


class ClaudeChoice(BaseModel):
    """The model and the effort chosen in the tab."""

    model: ModelId = DEFAULT_MODEL
    effort: Effort = DEFAULT_EFFORT


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    # An answer is at most MAX_TOKENS tokens (a Python file in one can be long).
    text: Annotated[str, Field(min_length=1, max_length=200_000)]


class Usage(BaseModel):
    model: str = Field(description="The model that answered (a fallback model, if one did)")
    calls: int = Field(description="2 when the first answer was sent back to be corrected")
    input_tokens: int
    output_tokens: int = Field(description="Thinking included")
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None = Field(description="Estimated from list prices; null: unknown model")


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
    model: ModelId,
    effort: Effort,
    system: list[BetaTextBlockParam],
    turns: list[Turn],
    schema: dict[str, Any] | None,
    secrets: Collection[str],
    *,
    holdout: bool = False,
) -> BetaMessage:
    """One Messages API call: adaptive thinking at ``effort``, the conversation cached, the answer
    in ``schema`` (structured output; ``None``: plain text), the fallback model on a refusal.
    ``guard`` reads all it sends first (the client's own key is always among ``secrets``)."""
    import anthropic  # noqa: PLC0415 - see TYPE_CHECKING above
    from anthropic import omit  # noqa: PLC0415
    from anthropic.types.beta import BetaAssistantMessageParam, BetaUserMessageParam  # noqa: PLC0415

    sent = json.dumps([system, [t.text for t in turns]], ensure_ascii=False)
    guard(sent, [*secrets, client.api_key or ""], holdout=holdout)
    fallback = MODELS[model].fallback
    messages: list[BetaMessageParam] = [
        BetaUserMessageParam(role="user", content=t.text)
        if t.role == "user"
        else BetaAssistantMessageParam(role="assistant", content=t.text)
        for t in turns
    ]
    try:
        return client.beta.messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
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


def text_of(message: BetaMessage) -> str:
    """The answer's text; a refusal, a cut-off answer or no text is a ``ClaudeAnswerError``."""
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


def checked[T](
    client: anthropic.Anthropic,
    choice: ClaudeChoice,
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
        message = call(
            client, choice.model, choice.effort, system, convo, schema, secrets, holdout=holdout
        )
        tally.add(message)
        return message, text_of(message)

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
    return value, text, tally.usage(message.model)
