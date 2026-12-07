"""``/api/assistant`` - a strategy described in words, turned into rules by Claude (P4 C1).

Nothing runs here: the answer goes back to the Strategy tab, which shows it, and the user runs it,
edits it or corrects it in words (ADR 0039).
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Annotated, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.api.deps import get_claude, get_meter, get_secrets, get_universe
from app.assistant.claude import ERRORS, MODELS, Effort, ModelId
from app.assistant.meter import ClaudeMonth, Ledger
from app.assistant.translate import TranslateRequest, TranslateResponse, translate
from app.data.universe import Universe

if TYPE_CHECKING:
    import anthropic

router = APIRouter(tags=["assistant"])


class ModelInfo(BaseModel):
    id: ModelId
    label: str
    efforts: list[Effort]


class AssistantInfo(BaseModel):
    enabled: bool
    models: list[ModelInfo]


@router.get("/assistant", response_model=AssistantInfo)
def assistant_info(request: Request) -> AssistantInfo:
    """Whether a key is set (never the key itself) and the models to choose from."""
    return AssistantInfo(
        enabled=request.app.state.claude is not None,
        models=[ModelInfo(id=k, label=m.label, efforts=list(m.efforts)) for k, m in MODELS.items()],
    )


@router.get("/assistant/usage", response_model=ClaudeMonth)
def claude_usage(meter: Annotated[Ledger, Depends(get_meter)]) -> ClaudeMonth:
    """This month's estimated cost of Claude, by task and by model, and the budget (DEF7)."""
    return meter.month()


@router.post("/assistant/translate", response_model=TranslateResponse, responses=ERRORS)
def translate_text(
    body: TranslateRequest,
    client: Annotated[object, Depends(get_claude)],  # not the SDK's class: FastAPI reads it
    universe: Annotated[Universe, Depends(get_universe)],
    secrets: Annotated[tuple[str, ...], Depends(get_secrets)],
    meter: Annotated[Ledger, Depends(get_meter)],
) -> TranslateResponse:
    """The strategy Claude reads in ``text`` (rules, or a Python file to confirm), with what it
    understood, its assumptions and open questions, and the run it suggests."""
    claude = cast("anthropic.Anthropic", client)
    plan = meter.plan("translate", body)
    return translate(claude, plan, body, universe, date.today(), secrets)
