"""``/api/assistant`` - a strategy described in words, turned into rules by Claude (P4 C1).

Nothing runs here: the answer goes back to the Strategy tab, which shows it, and the user runs it,
edits it or corrects it in words (ADR 0039).
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Annotated, Any, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.api.deps import get_claude, get_universe
from app.assistant.claude import MODELS, ModelId
from app.assistant.translate import TranslateRequest, TranslateResponse, translate
from app.data.universe import Universe

if TYPE_CHECKING:
    import anthropic

router = APIRouter(tags=["assistant"])

_ERRORS: dict[int | str, dict[str, Any]] = {
    422: {"description": "Claude declined, was cut off, or its answer failed the checks twice"},
    429: {"description": "Claude's rate limit (problem+json)"},
    502: {"description": "The key was refused, or Claude could not be reached (problem+json)"},
    503: {"description": "No ANTHROPIC_API_KEY in .env (problem+json)"},
}


class ModelInfo(BaseModel):
    id: ModelId
    label: str


class AssistantInfo(BaseModel):
    enabled: bool
    models: list[ModelInfo]


@router.get("/assistant", response_model=AssistantInfo)
def assistant_info(request: Request) -> AssistantInfo:
    """Whether a key is set (never the key itself) and the models to choose from."""
    return AssistantInfo(
        enabled=request.app.state.claude is not None,
        models=[ModelInfo(id=k, label=m.label) for k, m in MODELS.items()],
    )


@router.post("/assistant/translate", response_model=TranslateResponse, responses=_ERRORS)
def translate_text(
    body: TranslateRequest,
    client: Annotated[object, Depends(get_claude)],  # not the SDK's class: FastAPI reads it
    universe: Annotated[Universe, Depends(get_universe)],
) -> TranslateResponse:
    """The strategy Claude reads in ``text`` (rules, or a Python file to confirm), with what it
    understood, its assumptions and open questions, and the run it suggests."""
    return translate(cast("anthropic.Anthropic", client), body, universe, date.today())
