"""``/api/recommendations/{profile}/why`` - a ticket explained in words by Claude (AG7, ADR 0098).

Claude reads the ticket's facts only (``app.assistant.why``: no symbol, date, holdout or filter
line) and writes every number as a placeholder the Agents view fills from the card. An
explanation of a final bar is kept by its ticket (the board's model, the symbol, the bar and the
action), so the same ticket read again costs nothing; a provisional bar's is not kept, and a kept
one whose facts have changed since is made again. Nothing here changes a board, an account or a
model.
"""

from __future__ import annotations

import hashlib
import json
from contextlib import suppress
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Annotated, cast

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.agent.recommend import Ticket
from app.api.deps import get_claude, get_explanations, get_meter, get_secrets
from app.api.evaluation import BoardCalibration
from app.assistant.claude import ERRORS, ClaudeChoice, Turn, Usage, checked
from app.assistant.meter import Ledger
from app.assistant.why import DraftText, Fact, check_placeholders, facts, system, text_schema
from app.backtest.profiles import ProfileId
from app.errors import RevisionConflictError
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

if TYPE_CHECKING:
    import anthropic
    from anthropic.types.beta import BetaTextBlockParam

router = APIRouter(tags=["recommendations"])


class WhyRequest(ClaudeChoice):
    board_model: str = Field(description="The board's saved model")
    ticket: Ticket = Field(description="The ticket as the board gave it")
    calibration: BoardCalibration | None = Field(
        default=None, description="The calibration line under the board (AG5), if shown"
    )


class WhyOut(BaseModel):
    text: str = Field(description="Claude's words; each {fact} is filled from the card")
    facts: dict[str, Fact] = Field(description="What was sent: the card's facts by name")
    made_at: str = Field(description="UTC, ISO 8601")
    usage: Usage


def _key(profile: ProfileId, board_model: str, symbol: str, time: str, action: str) -> str:
    """A ticket's name: its board's model, symbol, bar and action."""
    raw = json.dumps([profile.value, board_model, symbol, time, action])
    return hashlib.sha1(raw.encode()).hexdigest()  # noqa: S324 - a key


@router.get("/recommendations/{profile}/why", response_model=WhyOut | None)
def saved_why(
    profile: ProfileId,
    board_model: Annotated[str, Query(min_length=1)],
    symbol: Annotated[str, Query(min_length=1)],
    time: Annotated[str, Query(min_length=1, description="The ticket's bar, as /api/bars")],
    action: Annotated[str, Query(min_length=1)],
    store: Annotated[DocumentStore, Depends(get_explanations)],
) -> WhyOut | None:
    """The ticket's explanation if one was made (null: none yet)."""
    found = store.get(_key(profile, board_model, symbol, time, action))
    return None if found is None else WhyOut.model_validate(found[1]["why"])


@router.post("/recommendations/{profile}/why", response_model=WhyOut, responses=ERRORS)
def explain_ticket(
    profile: ProfileId,
    body: WhyRequest,
    client: Annotated[object, Depends(get_claude)],
    meter: Annotated[Ledger, Depends(get_meter)],
    store: Annotated[DocumentStore, Depends(get_explanations)],
    secrets: Annotated[tuple[str, ...], Depends(get_secrets)],
) -> WhyOut:
    """Claude's explanation of ``body.ticket`` (kept: the same ticket again is read back)."""
    t = body.ticket
    key = _key(profile, body.board_model, t.symbol, str(t.time), t.action)
    known = facts(t, body.calibration)
    found = store.get(key)
    kept = None if found is None else WhyOut.model_validate(found[1]["why"])
    if kept is not None and kept.facts == known:
        return kept
    blocks: list[BetaTextBlockParam] = [
        {"type": "text", "text": system(), "cache_control": {"type": "ephemeral"}}
    ]
    turns = [Turn(role="user", text=json.dumps(known))]

    def accept(text: str, last: bool) -> str:
        del last
        return check_placeholders(DraftText.model_validate_json(text).text, known)

    claude = cast("anthropic.Anthropic", client)
    text, _, usage = checked(
        claude, meter.plan("why", body), blocks, turns, text_schema(), accept, secrets, holdout=True
    )
    out = WhyOut(text=text, facts=known, made_at=datetime.now(UTC).isoformat(), usage=usage)
    if not t.provisional:  # that bar may still change: its card with it
        document: Document = {"schema_version": SCHEMA_VERSION, "why": out.model_dump(mode="json")}
        with suppress(RevisionConflictError):  # explained twice at once: the first is kept
            store.put(key, 0 if found is None else found[0], document)
    return out
